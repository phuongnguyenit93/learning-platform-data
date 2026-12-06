# Designing Post-Configuration Service Functional Verification in Ansible

An Ansible playbook can finish cleanly, write configuration files to the right place, and report a service as `running`, yet users still cannot reach the application. The firewall port may remain closed; the reverse proxy may return an error page; the application may fail to connect to its database; or the running process may still be serving the previous release. Therefore, **post-configuration functional verification** must evaluate the actual behavior of the service rather than relying solely on task status.

This lesson belongs to the **Testing** chapter in the Ansible infrastructure configuration automation track. You will combine inventories, connections, playbooks, modules, Jinja2 variables, roles, collections, and Ansible Vault with pre-run change verification so multiple machines satisfy a clear operational contract.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish checks for **configuration**, **process/service**, **port**, **protocol**, **functionality**, and **external dependencies**.
- Write test criteria with explicit inputs, expected results, timeouts, observation points, and stop conditions.
- Use `ansible.builtin.service_facts`, `wait_for`, `uri`, `assert`, `register`, and `retries/until` in post-verification playbooks.
- Design checks from the managed node itself, from the control node, and along the user traffic path; understand what each vantage point proves.
- Integrate post-verification with handlers, rolling deployments, error handling, rollbacks, and operational evidence.
- Recognize the limits of `--syntax-check`, `--check`, `--diff`, and overly simplistic probes such as ping or bare HTTP 200.

## 2. Why Can a Valid Configuration Still Fail to Work?

Consider a web service on Linux:

~~~yaml
- name: Ensure nginx is running
  ansible.builtin.systemd_service:
    name: nginx
    state: started
    enabled: true
~~~

Task success proves only that the service control action succeeded as defined by the module. It **does not prove**:

- Nginx is listening on the expected port and bind address.
- The reverse proxy points to the right upstream.
- TLS certificates are trusted by clients.
- The user traffic path through firewalls and load balancers reaches the service.
- Endpoints return expected payloads, data formats, and business status.
- The application can reach required databases, caches, or external APIs.

Consequently, you need a **layered chain of evidence**, progressing from host-level configuration checks to functional verification from the consumer vantage point.

| Check layer | Question | Examples | Limitation |
|---|---|---|---|
| **Configuration** | Are files/parameters correct? | Checking Nginx config, templates, and vars | Does not prove the process is serving |
| **Service/process** | Is the service running? | `service_facts`, `systemd_service` | Running process may not accept requests |
| **Socket** | Is the port listening? | `wait_for` targeting `127.0.0.1:8080` | TCP connect does not prove valid HTTP |
| **Protocol** | Does the endpoint return expected codes/headers? | `uri` checking HTTP 200, JSON, TLS | HTTP 200 can still carry wrong content |
| **Functional** | Does application behavior meet contract? | `/ready`, JSON payload, version, read smoke check | One endpoint does not represent all flows |
| **End-to-end** | Can external users/systems traverse network and dependencies? | Probes from controller, LB, or monitoring vantage points | Results depend on vantage point and access rights |

**Rule:** Conclude only what your evidence actually proves. `HTTP 200` on `127.0.0.1` does not prove external users can reach HTTPS; a passing external probe does not prove every business workflow works.

## 3. Writing the Verification Contract Before the Playbook

A solid post-verification suite defines **which service**, **what acceptable state looks like**, **where to probe from**, and **what to do on failure**.

Example using an illustrative service named `Widget API`:

| Check | Precondition | Expectation | Where it runs | On failure |
|---|---|---|---|---|
| Service `widget` | Linux/systemd host has software installed | Service exists, `running` | Managed node | Stop to inspect installation/logs |
| Port 8080 | Process started | TCP connects within 30 seconds | Managed node | Report startup/bind failure |
| `GET /health` | HTTP listener ready | Status 200, body `ready` | Managed node | Stop or retry within timeout |
| `GET /ready` | Internal dependencies initialized | JSON with `status: ok` | Managed node | Stop rollout, check dependencies |
| `GET /version` | Artifact activated | Version matches release manifest | Managed node or external path | Stop: may still be running old release |
| HTTPS access | DNS, LB, CA, firewall configured | Valid TLS, status 200, expected response | External vantage point | Halt traffic shift or roll back |
| Business smoke flow | Test data and least-privilege creds ready | Returned value matches contract | Dedicated test runner | Investigate and decide recovery |

Example verification variables managed per environment:

~~~yaml
# group_vars/widget_servers.yml - illustrative data
widget_service_name: widget
widget_local_host: "127.0.0.1"
widget_http_port: 8080
widget_health_path: /health
widget_expected_health_body: ready
widget_expected_version: "2.4.1"
widget_startup_timeout: 30
~~~

The values above represent a **hypothetical verification contract** that must match the real system. Never "make tests green" by altering expectations to match failing output without verifying the design or release manifest.

### 3.1. Distinguishing Liveness, Readiness, and Business Functionality

- **Liveness** answers whether the process is alive and minimally responsive. Liveness should not necessarily depend on the database to avoid cascading restarts during database issues.
- **Readiness** answers whether this instance is ready to serve traffic. The endpoint can verify essential dependencies and return an error when unready.
- **Business smoke test** exercises a representative business flow using test data. It may require authentication, permissions, and seed data.

Do not assume every system exposes `/health`, `/ready`, or `/version`. Design and document them as an **observability API** for the application, including status semantics, timeouts, and sensitive-data rules.

### 3.2. Timeouts and Stability

Applications may take several seconds to load configuration, connect to caches, or finish safe migrations. Post-checks should use **bounded timeouts and retries** instead of failing immediately on the very first attempt.

For example: allow up to six attempts spaced five seconds apart. If still unmet, the playbook must fail and clearly identify the host/endpoint. Never retry indefinitely; doing so masks real faults and prolongs outages.

## 4. Execution Location Determines What a Check Means

Ansible typically runs on a **control node** and executes modules on **managed nodes** over SSH, WinRM/PSRP, or platform connections. You must specify where each check executes.

~~~text
                 Control node / Execution Environment
                       |                 |
                  SSH/WinRM           HTTP probe
                       |                 |
                       v                 v
                Managed node A      LB / public endpoint
                [app process]             |
                       |                  v
                  127.0.0.1:8080      Managed nodes A/B
                       |
                  database/cache
~~~

| Check vantage point | Good at detecting | Does not represent |
|---|---|---|
| `127.0.0.1` on managed node | Process, local bind, internal health | Host ingress firewall, DNS, LB, client path |
| Control node/EE via `delegate_to: localhost` | Connectivity from Ansible runner to host/LB | End-user path from external networks |
| Monitoring probe in user network | DNS/TLS/LB/network and endpoint behavior from that region | All features or all regions if only one vantage point exists |
| Authenticated API smoke test | Authentication and key functional flows | Every edge case or production load |

For example, `ansible.builtin.uri` without `delegate_to` in a Linux SSH play runs on the **managed node**. Adding `delegate_to: localhost` runs the request on the **controller or inside the Execution Environment (EE)**. An EE's `localhost` may sit on a different network from your laptop.

On Windows, use `ansible.windows.win_uri` and corresponding Windows modules on managed nodes. On network devices, verifying routing, interfaces, or protocols relies on platform collections and telemetry APIs; never assume a device has Python or runs `uri` like Linux.

## 5. Hands-On Example: Verifying a Web Service After Configuration

To keep the example self-contained, we use Nginx on Linux with `systemd`. The goal is to illustrate post-verification using a `/health` endpoint returning `ready`. This is a **sample web service**; in real applications, readiness endpoints must check the application's actual critical dependencies.

Assumptions:

- Test hosts are reachable via SSH and the Ansible account has `become` privileges.
- Package repositories provide Nginx; the OS uses `systemd`, and `/etc/nginx/conf.d/*.conf` is included by the main Nginx configuration.
- Port 8080 is free and opening a listener on the test hosts is permitted.
- Never use example hostnames/addresses against production environments.

### 5.1. Inventory

~~~yaml
# inventories/lab/hosts.yml
---
all:
  children:
    web_servers:
      hosts:
        web01.example.invalid:
          ansible_host: 192.0.2.21
        web02.example.invalid:
          ansible_host: 192.0.2.22
~~~

`192.0.2.0/24` addresses and `.invalid` domains are for documentation only. Replace them with lab hosts you are authorized to manage.

### 5.2. Configuration Template

Create `playbooks/templates/health.conf.j2`:

~~~nginx
server {
    listen 8080;
    server_name _;

    location = /health {
        default_type text/plain;
        add_header Cache-Control "no-store" always;
        return 200 "ready";
    }
}
~~~

Nginx returns a static body to demonstrate verifying both status **and** content. It **does not yet prove** a real application works, because it neither queries a database nor handles business requests.

### 5.3. Configuration and Local Post-Verification Playbook

Create `playbooks/configure-and-verify.yml`:

~~~yaml
---
- name: Configure Nginx and verify service after changes
  hosts: web_servers
  become: true
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    health_port: 8080
    expected_health_body: ready

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure Nginx is started
      ansible.builtin.systemd_service:
        name: nginx
        enabled: true
        state: started

    - name: Deploy health endpoint configuration
      ansible.builtin.template:
        src: templates/health.conf.j2
        dest: /etc/nginx/conf.d/ansible-health.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
      notify: Reload nginx

    - name: Validate current Nginx configuration syntax
      ansible.builtin.command: nginx -t
      changed_when: false

    - name: Apply notified reload before post-verification
      ansible.builtin.meta: flush_handlers

    - name: Gather service facts
      ansible.builtin.service_facts:

    - name: Verify Nginx service is running
      ansible.builtin.assert:
        that:
          - "'nginx.service' in ansible_facts.services"
          - "ansible_facts.services['nginx.service'].state == 'running'"
        fail_msg: "Nginx service is not in running state"

    - name: Wait for HTTP listener on local port
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: "{{ health_port }}"
        state: started
        timeout: 30

    - name: Check HTTP status and health endpoint content
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ health_port }}/health"
        method: GET
        return_content: true
        status_code: 200
        timeout: 5
      register: local_health
      changed_when: false
      retries: 6
      delay: 5
      until: >-
        (local_health.status | default(0)) == 200 and
        (local_health.content | default('') | trim) == expected_health_body

  handlers:
    - name: Reload nginx
      ansible.builtin.systemd_service:
        name: nginx
        state: reloaded
~~~

On a machine already running the desired config, state-declarative modules usually report `ok` instead of `changed`. When the template changes, the handler is notified; `meta: flush_handlers` guarantees the reload happens **before** listener and HTTP checks. Without flushing, the handler may run only at the end of the play, causing post-checks to test the old configuration.

**Role of each check:**

1. `nginx -t` catches many syntax errors prior to reload; it does not replace functional testing.
2. `service_facts` returns service metadata, and `assert` checks the `nginx.service` key and `running` state on the assumed systemd host.
3. `wait_for` waits up to 30 seconds for the TCP listener, separating startup issues from HTTP errors.
4. `uri` checks HTTP reachability, status 200, and body `ready`. `retries`/`until` allow bounded convergence.
5. `serial: 1` handles one host at a time; on failure, the playbook stops per `any_errors_fatal`, though it **does not automatically roll back** the configured host.

**Example limitations:** Nginx's main config must actually include `conf.d`, and `listen 8080` must not conflict with existing servers. Installation is included for lab convenience; in production, separate baseline/package roles from verification roles, validate candidate configs **before overwriting live configs**, and maintain a tested recovery plan. Plaintext HTTP on port 8080 is for lab use only; public endpoints require TLS, firewalls, and proper authentication.

### 5.4. Running and Preliminary Checks

~~~bash
# Check host scope
ansible-inventory -i inventories/lab/hosts.yml --graph

# Check syntax and how Ansible parses the playbook
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/configure-and-verify.yml --syntax-check

# Apply in an authorized lab
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/configure-and-verify.yml
~~~

Running `--check --diff` can help preview config changes, yet some modules/handlers lack full check-mode support and uncreated files can prevent downstream post-checks from running. Thus a `--check` run **does not prove** fresh installation or startup/reload will succeed. Run real tests in an isolated, recoverable environment.

## 6. Separating Post-Verification into a Standalone Playbook

In larger systems, you often need to re-run post-verification **without mutating configuration**: after maintenance, during incident investigation, or right before expanding a rollout. You can extract a read-only verification playbook:

~~~yaml
# playbooks/verify-web.yml
---
- name: Post-verify configured web service
  hosts: web_servers
  gather_facts: false
  serial: 1

  vars:
    health_port: 8080
    expected_body: ready

  tasks:
    - name: Verify local listener
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: "{{ health_port }}"
        timeout: 30

    - name: Test HTTP functionality within time limit
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ health_port }}/health"
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      register: probe
      changed_when: false
      retries: 6
      delay: 5
      until: >-
        (probe.status | default(0)) == 200 and
        (probe.content | default('') | trim) == expected_body
~~~

This playbook neither installs packages, writes files, nor restarts services. Even so, it still needs **access rights to the hosts** and matching tools/collections. Ensure probes do not mutate business data (e.g., use non-mutating GETs); with real endpoints, never assume an arbitrary HTTP GET is side-effect-free.

Re-run command after deployment:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml playbooks/verify-web.yml
~~~

Separating verification from configuration also gives pipelines a clearer signal: **configuration succeeded** and **service behavior meets requirements** are two distinct conditions.

## 7. Checking from Outside the Host and Over TLS

Checking `127.0.0.1` proves only the local path. When users arrive via DNS, load balancers, firewalls, and HTTPS, add a check from a vantage point with an **equivalent network path**:

~~~yaml
- name: Check HTTPS from control node to supplied endpoint
  ansible.builtin.uri:
    url: "{{ public_health_url }}"
    method: GET
    status_code: 200
    validate_certs: true
    timeout: 10
    return_content: true
  register: public_probe
  changed_when: false
  delegate_to: localhost
  become: false
  retries: 3
  delay: 5
  until: (public_probe.status | default(0)) == 200
~~~

`public_health_url` must come from verified environment config, such as `https://api.staging.example.invalid/health`. Use `https` URLs with validated certificates. Avoid `validate_certs: false` in operational environments because it masks certificate errors and endpoint spoofing risks.

If the task above runs in a multi-host play, it is **delegated** to the controller for each host. Probing a **shared load-balancer URL** repeatedly may hit the same pool of backends without proving the newly updated host itself was verified. To test each backend directly, target a host-appropriate endpoint while keeping HTTPS/SNI/certificates valid; to test the real user path, probe through the LB while inspecting returned identity/version/backend metadata.

**Avoid false precision:** a probe from the controller reflects only the controller/EE's network path. If that differs from user networks, add synthetic monitoring or test runners in key user regions.

## 8. Checking JSON Payloads and Application Version

A well-designed health endpoint can return structured JSON:

~~~json
{
  "status": "ok",
  "version": "2.4.1",
  "dependencies": {
    "database": "ok",
    "cache": "ok"
  }
}
~~~

Assuming the real API adheres to this data contract, you can assert:

~~~yaml
- name: Read readiness status
  ansible.builtin.uri:
    url: "http://127.0.0.1:8080/ready"
    method: GET
    status_code: 200
    return_content: true
    timeout: 5
  register: readiness
  changed_when: false
  retries: 6
  delay: 5
  until: >-
    (readiness.status | default(0)) == 200 and
    (readiness.json.status | default('')) == 'ok'

- name: Verify version and critical dependencies
  ansible.builtin.assert:
    that:
      - readiness.json.version == expected_release_version
      - readiness.json.dependencies.database == 'ok'
      - readiness.json.dependencies.cache == 'ok'
    fail_msg: "Readiness/version or dependencies did not match expectations"
~~~

`uri` populates `readiness.json` when the response is valid JSON with an appropriate content type. If the API returns HTML, plaintext, HTTP 401, or lacks expected keys, post-verification must fail clearly; never coerce arbitrary responses into "healthy".

`expected_release_version` must come from the **manifest of the exact artifact deployed**. An updated symlink or a `running` process does not prove the application loaded the new release if reload/restart was skipped. Checking the version via API or a trusted runtime source catches this bug.

For authenticated endpoints, supply tokens via Vault or a secret manager, set `no_log: true` on tasks handling credentials/sensitive responses, and use a least-privilege test account. Never expose secrets or personal data in `fail_msg`, debug output, or CI artifacts.

## 9. Integrating Post-Verification into Multi-Host Rollout Strategies

A typical rolling deployment flow:

~~~text
Build/test verified artifact
             |
             v
Select canary or first host
             |
             v
Pre-check baseline and reachability
             |
             v
Drain host from load balancer (if applicable)
             |
             v
Apply configuration / activate release
             |
             v
Conditional reload/restart
             |
             v
Local post-check + readiness + version
             |
             v
External post-check
          /       \
       Pass       Fail
        |          |
        v          v
Rejoin traffic   Halt rollout
        |        Recover if safe
        v          |
Monitor metrics  Re-verify recovery
        |
        v
Next host/batch
~~~

`serial: 1` or a batch percentage limits how many hosts change at once. However, `serial` **does not automatically manage load balancers**, preserve sessions, or guarantee remaining capacity can serve user traffic.

In Ansible, you can combine:

- `notify` and handlers to reload/restart only when configuration actually changes.
- `meta: flush_handlers` to ensure the service applies changes before testing.
- `register` to capture per-host probe results and `assert` to enforce validity criteria.
- `retries`, `delay`, and `until` to wait for converging states with bounded timeouts.
- `serial`, `any_errors_fatal`, and error policies to halt rollout; `block/rescue/always` to structure recovery while execution access remains intact.

### 9.1. Illustrative `rescue` for Recovery

~~~yaml
# Illustrative task block; requires separate baseline and restore conditions
- name: Deploy and verify with error-handling branch
  block:
    - name: Activate prepared configuration
      ansible.builtin.command: /usr/local/sbin/activate-config
      changed_when: true

    - name: Verify API returns healthy status
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        return_content: true
      register: health_after_change
      changed_when: false

    - name: Check response body
      ansible.builtin.assert:
        that:
          - (health_after_change.content | trim) == 'ready'

  rescue:
    - name: Fail to halt rollout and trigger recovery runbook
      ansible.builtin.fail:
        msg: "Post-verification failed; recover according to tested runbook"
~~~

`activate-config` above is a **placeholder, not a standard pre-installed program**. This snippet illustrates only the error branch and **does not perform an automatic rollback**. Real recovery requires saving pre-change state, keeping previous snapshots/artifacts, verifying restore mechanics, and re-checking after recovery. `rescue` cannot handle unreachable hosts or failures outside normal task failures.

### 9.2. Rollback Is More Than Just Restarting

For stateful services, reverting binaries or config files may not suffice. Database migrations, API versions, credentials, or queue formats may have changed such that the older release is incompatible. Your post-verification plan must link to **viable rollback conditions**, escalation triggers for manual intervention, and on-call paging thresholds.

## 10. Post-Verification Must Avoid Side Effects

A poorly designed functional test can itself cause incidents:

| Check practice | Risk | Better approach |
|---|---|---|
| `GET /health` always returns static 200 | "False green" while app or DB is broken | Separate liveness and readiness; check vital dependencies |
| Running tests that create/delete real data | Mutates production data or duplicates transactions | Use test accounts/data with cleanup; prefer read-only flows |
| Testing with broad admin privileges | Can modify or delete out-of-scope resources | Use least-privilege test accounts |
| Sending excessive concurrent requests | Self-inflicted load skewing measurements | Rate-limit, batch small, use deliberate timeouts |
| Printing responses or headers containing tokens | Leaks secrets in CI/logs | Use `no_log`, filter sensitive fields |
| Retrying forever | Prolongs incidents and delays rollout halt | Bounded retries/timeouts and clear stop criteria |
| Treating body `ok` as sufficient | Cannot tell which backend/version answered | Verify version, identity, and a representative business flow |
| Disabling TLS certificate validation | Hides security/routing misconfigurations | Use proper trust stores and `validate_certs: true` |

Avoid hitting real endpoints requiring sensitive data just for a "quick check". For deeper verification, build dedicated **synthetic transactions** with synthetic data, quotas, isolated accounts, and safe cleanup.

## 11. Diagnosing Failed Post-Verification

| Symptom | Possible cause | Where to inspect |
|---|---|---|
| Service missing from `service_facts` | Not installed, wrong unit name, different service manager | Check packages, unit files, and service name |
| Service `running` but `wait_for` times out | Not bound to port, wrong interface, crash loop, local firewall | Logs, listener config, `ss`/`netstat` |
| TCP connects, HTTP returns 502/503 | Reverse proxy/upstream or dependency failure | Nginx/app logs, upstream health, DB/cache |
| HTTP 200 yet wrong body/version | Old config, process not reloaded, routed to wrong backend | Handlers, endpoint identity, release manifest |
| Local health passes, external check fails | Firewall, LB, DNS, TLS, routing, network policy | Probe from target vantage point, LB backends, certificates |
| All hosts pass yet customers still fail | End-to-end path or business flow untested | Synthetic transactions, logs, metrics, traces |
| Intermittent failures | Startup race, timeout, resource contention, uneven LB | Bounded retries, per-host/zone error analysis |
| `--check` fails to run probe | Module lacks check-mode support or expected state does not exist yet | Run real post-checks in an authorized environment |
| `assert` fails with `undefined` | Response lacked expected JSON/keys | Inspect status, content type, and schema without exposing secrets |
| CI results differ from dev laptop | Different EE, inventory, proxy, DNS, CA, permissions | Compare execution environments and vantage points |

A solid investigation workflow records **hostname**, **expected version**, **running version**, **endpoint**, **timestamp**, **error code**, **attempt count**, and **vantage point**. For sensitive logs, record only required metadata and route secret-bearing details to secured logging systems per policy.

## 12. Pre-Check and Post-Check Are Distinct Jobs

**Pre-check** confirms the starting environment is safe to modify: right hosts, valid current baseline/service, viable backups, available rollback path, and no active critical incidents.

**Post-check** confirms state **after** changes complete and handlers/restarts have run. Compare against the **new version's expectations**, rather than blindly reusing pre-change expectations.

Example:

| Timing | Assumption / expectation |
|---|---|
| Pre-deployment | `/version` returns `2.4.0`; port 8080 serves normally |
| Post-deployment | `/version` returns `2.4.1`; `/ready` passes, HTTP/TLS and dependencies normal |
| Post-rollback | `/version` returns to `2.4.0`; readiness and user path still pass |

Verifying the old version after rollback is essential: a file-restore task can report success while the running process still holds the newer version in memory if a restart was missed.

## 13. Integrating Post-Verification into CI/CD and Long-Term Operations

A pipeline can separate stages as follows:

1. **Build and test artifacts:** unit tests, integration tests, scanning, version/digest verification.
2. **Static review:** `ansible-lint`, `--syntax-check`, inventory and input variable review.
3. **Environment pre-check:** validate baseline, connectivity, backups, and deployment prerequisites.
4. **Controlled apply:** configure/deploy via canary or batches rather than all hosts at once.
5. **Automated post-check:** local health, readiness, version, end-to-end probes, and metrics.
6. **Release decision:** return host to traffic / expand batch only if passing; otherwise halt and run recovery.

Post-deployment, you can schedule periodic verification playbooks or use dedicated monitoring to detect runtime drift and incidents. **Ansible does not replace continuous monitoring**: a passing check at deploy time does not guarantee the service remains healthy hours later.

When reusing across applications, build a `service_verification` role taking parameters such as service name, port, endpoint, expected status/body/version, and timeout. Document the variable contract with `meta/argument_specs.yml` where suitable while keeping app-specific checks in dedicated tasks/plugins. Avoid trying to cram every protocol and service type into a single rigid check.

## 14. Practical Scenario

A team operates 12 application servers behind an Nginx load balancer. Previously, their pipeline checked only `systemctl is-active` and marked deployments successful. One update pointed the reverse proxy to the wrong upstream. Nginx remained `running` on all hosts, yet users received HTTP 502.

The team updated their workflow:

- Pre-deployment: confirm baseline, running version, and health from both hosts and LB.
- Update one canary, reload config, probe internal `/health` and app endpoints, and verify the expected version.
- From a network path matching users, send HTTPS requests through the LB; verify TLS certificates, HTTP status, payload, and error-rate metrics.
- Only rejoin the canary and proceed to the next batch on pass; on failure, halt rollout, inspect config/routes, and restore the known-good release per runbook.
- Record results per host alongside release digests for troubleshooting and auditing.

With this approach, a `changed: true` task or `running` service is only **one signal** in the verification suite. Release decisions rest on actual observed behavior from the right vantage points.

## 15. Hands-On Exercises

1. **Design a test matrix:** for an HTTP service across three hosts, define preconditions, expected status/body/version, timeouts, vantage points, stop criteria, and evidence storage.
2. **Layered checks:** run `service_facts`, `wait_for`, and `uri` in a lab and record which layer catches each injected fault: stopped service, wrong port, 404 endpoint, wrong body.
3. **Extract verify-only:** build a standalone post-verification playbook, run it twice, and confirm it never modifies configuration or restarts processes.
4. **Test convergence:** configure a sample service to respond slowly at startup, apply bounded `retries` and `delay`. Compare timeout failures, HTTP status failures, and business-contract failures.
5. **External probing:** compare managed-node probes with `delegate_to: localhost`; apply a lab firewall rule so local passes while external fails, and explain the evidence.
6. **Rollout integration:** deploy one host at a time using `serial: 1`, proceeding only when post-verification passes. Discuss why `serial` does not automatically drain or rejoin a load balancer.
7. **Design rollback:** capture the release manifest before changes; describe how to confirm rollback truly restores the old version and functionality, including database-related constraints.

## 16. Self-Check Questions

**Q:** Are a `running` service and open port 8080 enough to conclude an application works?

**A:** No. That proves only the process and TCP layers. You still need protocol, response content, version, and critical dependency/functional flow checks.

**Q:** Why use `meta: flush_handlers` before post-verification?

**A:** Because reload/restart handlers may otherwise be deferred until the end of the play. Flushing ensures post-checks measure the **newly applied** state rather than the old process/config.

**Q:** Can passing `--check --diff` replace real post-checks?

**A:** No. Check mode previews only partial changes and not every module runs fully in check mode; it does not prove the service actually reloaded, started, or serves new requests.

**Q:** What if local HTTP 200 passes while probing through the HTTPS load balancer fails?

**A:** Investigate the path from that vantage point: DNS, TLS, firewall, LB, backend routing, and access rules. Local success proves only the local path.

**Q:** If a post-check fails, can we let the remaining hosts proceed to "see if the error repeats"?

**A:** In normal deployments, halt rollout per policy and investigate the failed host before widening the blast radius. Deliberate fault testing requires a separate approved environment and risk budget.

**Key takeaway:** Post-configuration functional verification must prove that **the service delivers expected behavior from the right vantage points**, within defined timeouts and under explicit failure criteria. Combining `service_facts`, `wait_for`, `uri`, `assert`, `register`, `until`, handlers, batched rollouts, and recovery plans enables Ansible to operate multi-host fleets consistently.
