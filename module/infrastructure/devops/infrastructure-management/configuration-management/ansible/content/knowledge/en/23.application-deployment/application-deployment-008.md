# Orchestrating Load Balancer Drain and Rejoin with Ansible

In a multi-server web system, updating software simultaneously across every host easily causes user errors or dropped connections. A rolling deployment (*rolling deployment*) normally **stops sending new requests to one host, waits for active requests to finish, updates the application, verifies readiness, and only then returns the host to the load balancer**. The process then repeats for the next host.

This lesson belongs to the **Application Deployment** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. It combines inventories, playbooks, modules, Jinja2 variables, and Ansible task delegation to orchestrate consistent multi-host changes. The examples use HAProxy, though the same principles apply to reverse proxies, cloud load balancers, or other service orchestrators using their corresponding APIs and health mechanisms.

After this lesson, you will be able to:

- Distinguish **drain**, **disable**, **health check**, and **enable** on a backend member.
- Build the flow `drain → wait for connections → deploy → readiness → enable → verify`.
- Use `serial`, `delegate_to`, `block`/`rescue`, `until`, and `wait_for` for safe orchestration.
- Understand risks involving multiple load balancers, long-lived connections, sticky sessions, and concurrent deployments.
- Choose failure behavior that keeps unready hosts out of live traffic.

## 1. The Problem: Updating One Server While Others Keep Serving

Suppose a system has a `web_backend` pool consisting of three application servers and two HAProxy instances:

```mermaid
flowchart TD
    U["Users"] --> L1["HAProxy lb01"]
    U --> L2["HAProxy lb02"]
    L1 --> A["app01"]
    L1 --> B["app02"]
    L1 --> C["app03"]
    L2 --> A
    L2 --> B
    L2 --> C
```

When upgrading `app02`, the goal is for `app01` and `app03` to keep serving requests while `app02` stops receiving new sessions. Once the new release on `app02` is healthy, both HAProxy instances allow `app02` back into rotation. Then we continue with `app01` or `app03`.

```mermaid
flowchart TD
    A["Verify capacity and backend health"] --> B["Select 1 host: app02"]
    B --> C["Put app02 into drain on ALL HAProxy instances"]
    C --> D{"In-flight connections drained<br/>or timeout policy reached?"}
    D -->|No| W["Wait, monitor, or abort"]
    W --> D
    D -->|Yes| E["Update artifact/config, controlled restart"]
    E --> F{"app02 readiness<br/>and LB → app02 path pass?"}
    F -->|No| X["Keep app02 out of load balancer<br/>Halt rollout and investigate"]
    F -->|Yes| G["Enable app02 on ALL HAProxy instances"]
    G --> H{"Backend status<br/>and live traffic healthy?"}
    H -->|No| X
    H -->|Yes| I{"More hosts to update?"}
    I -->|Yes| B
    I -->|No| J["Complete deployment"]
```

**Key point:** re-enabling a backend is conditional. A started process does not prove the application is ready for traffic, and an HTTP 200 on the shared load balancer frontend does not prove **the newly updated host** is healthy.

## 2. Understanding Drain, Disable, and Readiness Properly

Load balancers implement slightly different mechanisms; check documentation for your specific appliance. Operationally:

| State / Action | Purpose | What to Verify |
| --- | --- | --- |
| **Drain** | Stop assigning most new requests/sessions to a member so active connections finish per LB policy. | Remaining sessions/connections, sticky sessions, wait timeout. |
| **Disable / maintenance** | Remove member from service per device-specific behavior. | Impact on active connections may differ from drain. |
| **Readiness check** | Application confirms it can accept work, e.g., critical dependencies connected. | Check directly against the target host, not only the shared VIP. |
| **Enable / ready** | Allow load balancer to route traffic to the member again. | LB-side health check status and actual routing path. |

In HAProxy, **drain** state may still permit certain connections due to persistence/stickiness. Thus, do not assume drain simply means "zero new requests ever" in every config. With WebSockets, gRPC streams, HTTP keep-alives, or long-running jobs, waiting for connections to drop to zero can take a long time; teams need explicit timeouts and session handling policies.

A **health check** measures responsiveness, whereas **drain** is a traffic-control command. Never fake a drain by deliberately breaking a health endpoint: the load balancer may take several check intervals to react, and operators cannot easily distinguish planned maintenance from real outages.

### Every Drain Batch Must Preserve Sufficient Capacity

If three hosts exist and two are already unhealthy, `serial: 1` can still drain the last healthy server. Before each batch, verify **the number of healthy backends**, live load, traffic volume, latency, queues, and capacity with one host removed. Counting hosts in the inventory **is not enough** to verify that.

An example policy is: "Drain only if removing the selected host leaves at least two healthy backends with sufficient headroom." Real thresholds depend on SLOs, traffic patterns, and application criticality.

## 3. Preparing Inventory, Member Mapping, and Access

Assume application servers run Linux with systemd, each serving HTTP on port `8080`, exposing `GET /ready` returning `200` **only when** truly ready. Both HAProxy instances share backend `web_backend`, and server names in HAProxy config match `lb_member_name` in the inventory.

**`inventories/prod/hosts.yml`**

```yaml
---
all:
  children:
    app:
      hosts:
        app01:
          ansible_host: 192.0.2.11
          lb_member_name: app01
        app02:
          ansible_host: 192.0.2.12
          lb_member_name: app02
        app03:
          ansible_host: 192.0.2.13
          lb_member_name: app03

    load_balancers:
      hosts:
        lb01:
          ansible_host: 198.51.100.11
        lb02:
          ansible_host: 198.51.100.12
```

These IPs lie in documentation ranges; replace them with authorized test environment addresses during practice.

Prerequisites:

1. **HAProxy** exposes an admin socket on each load balancer, such as `/run/haproxy/admin.sock`, and the execution user has permission to control it.
2. **Ansible controller** can reach both app servers and load balancers with appropriate identities. `become` rules on the two groups may differ.
3. **HAProxy config verification** confirms backend names, server names, drain behavior, and health checks; if multiple HAProxy instances exist, control **all** instances receiving traffic.
4. **Application artifact** is pre-built and tested with an immutable version identifier, e.g., `files/example-app-2026.12.01.jar`.
5. **Clear rollback path:** previous release preserved, symlink-revert and restart steps known, and post-rollback checks ready.

### Choosing a Load Balancer Adapter

There is no single built-in Ansible module for every LB vendor. This lesson uses **`community.general.haproxy`** via HAProxy's runtime socket. This module belongs to the `community.general` collection, **not `ansible.builtin`**. Install a collection version compatible with `ansible-core` on the controller:

```bash
ansible-galaxy collection install community.general
```

In real projects, pin tested collection versions in `collections/requirements.yml` and install from it in CI so runners never pull drifting versions. When using cloud load balancers, ingress controllers, or other vendor APIs, swap the HAProxy calls for the matching adapter/API; the orchestration principles remain identical.

## 4. Why Use `serial: 1` and `delegate_to`?

These two features solve two distinct needs:

```yaml
- name: Rolling deploy application
  hosts: app
  serial: 1
  strategy: linear
  any_errors_fatal: true
```

- `serial: 1` splits target hosts into batches of **one machine**, avoiding updating all app servers simultaneously.
- `strategy: linear` keeps hosts in the current batch advancing through tasks together; with `serial: 1`, each batch holds one host.
- `any_errors_fatal: true` halts subsequent batches on unhandled failure; in our example, `rescue` re-raises failure via `fail`.
- `delegate_to: lb01` or `delegate_to: "{{ item }}"` executes LB control commands **on the load balancer** while the play's active host remains `app02`.

Running a delegated drain task while processing `app02` does not switch the play's target to `lb01` for subsequent tasks. After the delegated task, deployment steps continue on `app02`.

Note: `serial: 1` **does not lock out** independent playbook runs. If two pipelines execute concurrently, each can drain a different host and wipe out reserve capacity. Enforce rollout locking/mutexes at the orchestration layer or permit only a single deployment controller.

## 5. Example Playbook: drain → deploy → ready → enable

The playbook below serves as a **conditional deployment framework**, not a turnkey production script. It assumes systemd service `example-app` is already installed, listens on `8080`, runs `/opt/example-app/current/app.jar`, and a valid JAR artifact sits in `files/` alongside the playbook. Real capacity gates and post-enable HAProxy state queries must also be integrated with your monitoring stack.

**`site.yml`**

```yaml
---
- name: Rolling deployment per app node via HAProxy
  hosts: app
  gather_facts: false
  become: true
  serial: 1
  strategy: linear
  any_errors_fatal: true

  vars:
    lb_backend: web_backend
    lb_admin_socket: /run/haproxy/admin.sock
    app_root: /opt/example-app
    app_port: 8080
    app_ready_path: /ready

  pre_tasks:
    - name: Validate minimum rollout inputs
      ansible.builtin.assert:
        that:
          - groups['app'] | length >= 2
          - groups['load_balancers'] | default([]) | length >= 1
          - hostvars[inventory_hostname].lb_member_name is defined
          - app_version | default('') is match('^[A-Za-z0-9._-]+$')
        fail_msg: >-
          Missing backends, member mapping, or valid app_version.
          Inventory host count does not replace checking actual capacity
          and health on the load balancer.

  tasks:
    - name: Deploy safely on each host
      block:
        - name: Drain member on all HAProxy instances
          community.general.haproxy:
            state: drain
            backend: "{{ lb_backend }}"
            host: "{{ hostvars[inventory_hostname].lb_member_name }}"
            socket: "{{ lb_admin_socket }}"
            wait: true
            wait_interval: 3
            wait_retries: 20
          delegate_to: "{{ item }}"
          loop: "{{ groups['load_balancers'] }}"

        - name: Create directory for new release
          ansible.builtin.file:
            path: "{{ app_root }}/releases/{{ app_version }}"
            state: directory
            owner: root
            group: root
            mode: "0755"

        - name: Copy new version artifact
          ansible.builtin.copy:
            src: "files/example-app-{{ app_version }}.jar"
            dest: "{{ app_root }}/releases/{{ app_version }}/app.jar"
            owner: root
            group: root
            mode: "0644"

        - name: Point current to new release
          ansible.builtin.file:
            path: "{{ app_root }}/current"
            src: "{{ app_root }}/releases/{{ app_version }}"
            state: link
            force: true

        - name: Restart service for new release
          ansible.builtin.systemd_service:
            name: example-app
            state: restarted

        - name: Wait for application port on deployed host
          ansible.builtin.wait_for:
            host: 127.0.0.1
            port: "{{ app_port }}"
            state: started
            delay: 2
            timeout: 90

        - name: Check readiness from app node itself
          ansible.builtin.uri:
            url: "http://127.0.0.1:{{ app_port }}{{ app_ready_path }}"
            status_code: 200
            return_content: false
            timeout: 5
          register: app_readiness
          retries: 20
          delay: 3
          until: >-
            app_readiness.status is defined
            and app_readiness.status == 200

        - name: Check connectivity from each HAProxy to node
          ansible.builtin.uri:
            url: "http://{{ hostvars[inventory_hostname].ansible_host }}:{{ app_port }}{{ app_ready_path }}"
            status_code: 200
            return_content: false
            timeout: 5
            use_proxy: false
          delegate_to: "{{ item }}"
          loop: "{{ groups['load_balancers'] }}"
          register: lb_to_app_readiness
          retries: 10
          delay: 3
          until: >-
            lb_to_app_readiness.status is defined
            and lb_to_app_readiness.status == 200

        - name: Re-enable member for traffic on all HAProxy instances
          community.general.haproxy:
            state: enabled
            backend: "{{ lb_backend }}"
            host: "{{ hostvars[inventory_hostname].lb_member_name }}"
            socket: "{{ lb_admin_socket }}"
          delegate_to: "{{ item }}"
          loop: "{{ groups['load_balancers'] }}"

      rescue:
        - name: Attempt to keep member drained on failure
          community.general.haproxy:
            state: drain
            backend: "{{ lb_backend }}"
            host: "{{ hostvars[inventory_hostname].lb_member_name }}"
            socket: "{{ lb_admin_socket }}"
          delegate_to: "{{ item }}"
          loop: "{{ groups['load_balancers'] }}"
          register: rescue_drain
          ignore_errors: true

        - name: Halt rollout to inspect node and each LB state
          ansible.builtin.fail:
            msg: >-
              Rollout failed on {{ inventory_hostname }}.
              Attempted to leave member drained on all load balancers.
              Inspect actual state on every LB, application logs,
              release files, and rollback readiness before continuing.
```

In the HAProxy-to-node check, the URL stays on one line to avoid accidental whitespace. `ansible_host` assumes an address reachable directly by HAProxy. If HAProxy connects over a different address/port (TLS, containers, internal proxy), adjust the probe to match your infrastructure path.

### Why Does `rescue` Only "Attempt" to Drain?

When a task fails, Ansible cannot guarantee every load balancer is still reachable and accepting commands. For example, `lb01` might drain while `lb02` loses connectivity, leaving inconsistent state. Setting `ignore_errors: true` strictly on the **recovery step** ensures the final failure message still fires instead of masking the problem. The `fail` task makes the batch fail and stops the rollout.

Never put `enable` in an `always` block: `always` runs even when deployment or readiness fails. Automatically re-enabling there risks routing live traffic to a broken node. On failure, **keeping the host out of rotation, investigating, and recovering deliberately** is far safer.

## 6. Step-by-Step Explanation and State Transition Gates

### Step 1 — Verify Backends Before Draining

Before sending a drain command, confirm:

- The target member exists in the right backend and inventory-to-HAProxy name mapping matches.
- All LBs receiving traffic are controllable.
- Remaining members are **healthy** and can carry the load while one host is offline.
- No other rolling deployment is currently running.
- Minimum capacity thresholds and timeout policies are defined.

These checks generally require **runtime stats/metrics** from the load balancer or monitoring; checking `groups['app'] | length` in the example only catches absurd test configs and **does not replace production capacity gates**. If your LB exposes an API for UP server counts, active connections, and error rates, turn them into real `assert`/`fail` gates before draining.

### Step 2 — Drain Across All Ingress Points

Applications may sit behind multiple load balancers or multiple backend pools. Draining on `lb01` while `lb02` still routes new requests to the upgrading node breaks maintenance isolation.

In the example:

```yaml
delegate_to: "{{ item }}"
loop: "{{ groups['load_balancers'] }}"
```

applies commands across every declared LB. However, the inventory itself must list **every active ingress point**, including cross-zone appliances or external ingresses if applicable.

Larger designs should wrap `drain`, `wait_for_drain`, `enable`, and `query_member_state` into provider-specific role/collection tasks. Switching from HAProxy to a cloud LB then swaps only the adapter layer while the orchestration contract enforces the same safety gates.

### Step 3 — Wait for Existing Traffic to Drain from the Node

`wait: true` in the HAProxy example waits for active connections to clear per module/runtime socket behavior. `wait_interval` and `wait_retries` cap the wait; check your collection version and real traffic characteristics.

Never use `ansible.builtin.pause` for a fixed number of seconds as **proof** that draining finished. Ten seconds might suffice for short HTTP calls yet fail for uploads, WebSockets, gRPC streams, or long transactions. Rely on real connection counts or provider signals with clear timeouts. On timeout, follow application policy on whether to abort, extend waiting, or close sessions.

Also avoid treating `ansible.builtin.wait_for: state=drained` as universal proof that the **load balancer** has zero sessions. `wait_for` inspects TCP sockets from the host where it runs, whereas LB draining is a routing/distribution state on the appliance; the two views can differ.

### Step 4 — Install the New Release While Isolated from Traffic

The playbook creates the new release directory, copies the JAR, updates the `current` symlink, and restarts the systemd service. Versioned release names preserve the previous release for rollback.

Still, verify artifact checksums/signatures, permissions, and data compatibility. If the new release applies an irreversible database schema change, reverting the symlink alone does not achieve a complete rollback. Real systems plan backward-compatible migrations or separate data transition steps.

**Do not rely on an end-of-play restart handler** when you must verify the new version before re-enabling. Normal handlers run at handler flush points; if restart is delayed until after `enable`, traffic could resume against the old code. The example invokes `systemd_service: state: restarted` directly to keep the sequence explicit. If using handlers, control `meta: flush_handlers` and error handling carefully.

### Step 5 — Verify Readiness from Multiple Perspectives

The two checks in the example serve different roles:

| Check | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `wait_for` port `8080` | Process/TCP port is listening | Application logic or dependencies are ready |
| `uri` to `127.0.0.1:8080/ready` on app | App self-reports ready | Network path from LB to app, LB member status |
| `uri` from each LB to app IP | LB → backend path and readiness endpoint work | Member is enabled in LB pool and serving frontend traffic |
| Querying HAProxy runtime stats after enable | Member state from LB perspective | All complex business flows succeed |
| Smoke test via LB frontend | End-user frontend path works | Request might be answered by **a different backend** |

The `/ready` endpoint should test real prerequisites for serving—loaded config, critical dependency connections, and ability to accept requests—rather than returning `200` just because the process is alive. Separate `/live` (liveness) from `/ready` (readiness) if the application provides both.

### Step 6 — Enable and Re-Verify LB Status

Once all readiness checks pass, Ansible enables the member on each LB. However, **a successful `enable` command does not prove the member is UP**: HAProxy might still keep it DOWN if health checks haven't passed yet, or maintenance flags/weights/runtime state might interfere. Query member status from runtime stats/API and confirm expected state before advancing to the next host.

For instance, via HAProxy's admin socket, operators can query `show stat` or a monitoring API to check status, session count, and health. Test exact syntax and output parsing against your HAProxy version rather than assuming uniform output across versions.

Then run a frontend smoke test or real transaction check. **One HTTP 200 from the frontend does not prove the newly enabled host is taking traffic** because the LB may pick a peer. To confirm a specific node, check per-member stats or controlled tracing.

## 7. Failure Handling and Recovery

In rolling deployments, always establish **the exact machine state** at the failure point:

| Where Failure Occurred | Expected State | Appropriate Action |
| --- | --- | --- |
| Input/capacity check failed before drain | Host still serving as before | Stop, fix condition, or postpone rollout. |
| Failed to drain one of the LBs | Partially drained; another LB still sends traffic | **Do not deploy**; inspect and sync member state on all LBs. |
| Drain timed out waiting for connections | Active connections remain | Stop/delay per policy; never force-restart unless approved. |
| Artifact copy or symlink switch failed after drain | Host out of pool, app may still be old version | Check artifact/permissions, restore release if needed; verify before enable. |
| Restart or readiness failed | Host not ready for traffic | Keep drained, collect logs, roll back or fix app and re-verify. |
| Enable succeeded on only some LBs | Inconsistent pool state | Re-drain where possible, halt rollout, follow recovery runbook. |
| Enable finished but smoke test/metrics degraded | Host may serve bad responses | Re-drain promptly, halt rollout, investigate and roll back if needed. |

**Never auto-enable in an error handler** just to "clean up" state. Operating temporarily with one fewer healthy backend is usually safer than routing traffic to a broken release. If remaining capacity is insufficient, rely on capacity contingencies, traffic shifting, or verified rollback.

### Rolling Back via Previous Release

If the new release fails readiness after deployment, typical rollback steps are:

1. Keep the node drained across all LBs.
2. Identify the last working release and data state to preserve.
3. Point `current` back, restart the service, or use the app's rollback procedure.
4. Check readiness on the node and from every LB path.
5. Inspect LB member status and re-enable only after all checks pass.

Switching a symlink is an **implementation detail**, not a full rollback guarantee: database migrations, cache schemas, secrets, protocol versions, and queue messages can also break compatibility. If rollback is unsafe, leave the node out of the pool and follow an explicit data/service recovery plan.

### Recovery When One HAProxy Rejects Commands

For example, `lb01` drained `app02` while `lb02` failed to connect. Never assume `rescue` reliably leaves all LBs synchronized. Inspect each LB independently, especially if the playbook lost connectivity mid-run. Once you verify whether the host is receiving live traffic, either restore the pre-rollout state across all LBs or complete maintenance under controlled manual steps.

## 8. Factors That Make Rolling Deployments Harder

### 8.1. Multiple Load Balancers and Regions

If DNS, CDNs, cloud LBs, regional HAProxy pairs, or service meshes sit upstream, the `load_balancers` group may not cover the entire traffic path. Check direct connections, pool health, internal ingresses, and canary routes. In distributed systems, state changes propagate asynchronously; poll actual state afterward rather than trusting a single API response.

### 8.2. Sticky Sessions and Long-Lived Connections

Session affinity can keep returning the same user to a draining member in certain modes. WebSocket/gRPC streams, long downloads, or synchronous jobs may not finish quickly. Define explicit timeouts, graceful shutdowns, and handling for in-flight work. If sessions live in node-local memory, plan shared session storage or migration before maintenance.

### 8.3. Capacity and Rollout Speed

`serial: 1` is a safe starting point, though potentially slow for hundreds of nodes. You can adopt `serial: 10%` or staged batch sizes once capacity metrics and rollout limits are proven. Even with percentage batches, ensure active members never drop below minimum capacity. Concurrent rollouts or oversized batches can overload surviving servers.

### 8.4. HAProxy Runtime State Has Its Own Lifecycle

Commands modifying server state over the admin socket generally mutate **runtime state**. Reloading/restarting HAProxy, Git-managed configs, or another orchestrator can overwrite runtime changes. Know your source of truth, how desired state syncs, and what happens if an LB restarts while a node is under maintenance.

Never assume a playbook `drain` lasts indefinitely. Large setups may store maintenance state in an orchestration database or provider API depending on tooling.

### 8.5. Access Control and Secrets

Controlling backend pool membership directly affects production availability. Automation accounts need scoped permissions on LB sockets/APIs, and credentials/tokens must be isolated per environment. Use Ansible Vault for encrypted secrets on disk, remembering Vault does not mask decrypted values in logs; set `no_log: true` and restrict logs/diffs on tasks using tokens or API keys.

## 9. Pre-Deployment Verification

Recommended workflow:

```bash
# 1. Syntax check
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  -e app_version=2026.12.01 --syntax-check

# 2. Preview targeted hosts
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  -e app_version=2026.12.01 --list-hosts

# 3. Preview planned tasks
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  -e app_version=2026.12.01 --list-tasks

# 4. Deploy one canary after checking capacity and permissions
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  -e app_version=2026.12.01 --limit app02

# 5. Execute rolling batches (serial: 1)
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  -e app_version=2026.12.01
```

These commands use `\` for Unix shell line continuation; in PowerShell, write the command on a single line. **Never run directly against production** before replacing placeholder hosts/IPs, verifying permissions, preparing artifacts, testing on staging, and adding the capacity/LB status gates discussed above.

For playbooks controlling LBs and restarting services, `--check` **cannot fully reproduce what will happen**. Some modules/APIs do not simulate check mode accurately, and several steps require real execution to verify. Never treat `--check` as proof that drain and enable work end to end.

### Recommended Staging Test Suite

| Test | Expected Outcome |
| --- | --- |
| Drain a healthy backend | Backend stops taking most new sessions per LB policy; existing sessions are tracked. |
| User loads page during drain | Service remains available via surviving backends. |
| Active long-lived connection | Handled per timeout/graceful policy rather than silently dropped. |
| Deploy new version and pass readiness | Node is re-enabled and healthy in LB stats and app metrics. |
| Bad artifact or failing service | Node remains out of pool, playbook fails, remaining nodes are untouched. |
| One LB rejects command | Release is not switched while drain is unsafe; inconsistent state is surfaced. |
| Smoke test after enable fails | Node re-drained if possible, rollout stops for investigation. |
| Two concurrent pipelines | Only one pipeline can mutate the same backend at a time. |
| Re-deploy same release | Minimal redundant changes outside explicitly designed restarts. |

Note that `systemd_service: state: restarted` in the example **always restarts** when reached, even if the artifact did not change. For strict idempotency, register copy/symlink changes and restart only when changes or service policy require it, while preserving the restart → readiness → enable ordering. Do not claim the illustrative playbook is fully idempotent as written.

## 10. Common Pitfalls

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Using `serial: 1` without draining | Node keeps receiving traffic during restart. | Add LB drain and wait for active connections before updating. |
| Draining on only one HAProxy | Other LBs keep routing requests to the upgrading host. | Control and verify every active LB. |
| Fixed `sleep 10` wait | Long requests may still be running. | Track real session/connection counts with timeouts. |
| Checking only open TCP port | App may still be initializing or missing dependencies. | Check business/dependency readiness. |
| Smoke testing only the shared VIP | Another backend may answer the request. | Add per-member status/health checks. |
| Always enabling inside `always` | Broken hosts get pushed back into traffic. | Enable only when readiness/health checks succeed. |
| Rolling out when capacity is tight | Surviving nodes overload even without deploy errors. | Add health/capacity gates before every batch. |
| No concurrent rollout lock | Two rollouts drain multiple nodes at once. | Enforce mutexes/exclusive orchestration locks. |
| Treating runtime state as permanent | LB reloads can reset runtime overrides. | Sync desired state and verify after reloads. |
| Ignoring LB module errors and deploying | You may update a node still receiving live traffic. | Fail fast, verify LB state, and halt rollout. |
| Re-enabling based solely on service `started` | Service can be running yet unable to serve traffic. | Require readiness and LB-to-backend checks. |
| Not keeping the previous release | Hard to roll back when deployment fails. | Immutable artifacts, versioned releases, rollback runbook. |

## 11. Self-Check Exercises

**Q1.** You have three app servers. Is `serial: 1` alone enough to prevent user disruption when restarting one machine at a time?

> **Answer:** No. You must drain the backend member before restarting, verify traffic leaves the node, confirm remaining hosts have sufficient capacity, and enable only when the new version is ready. `serial` only limits how many hosts Ansible processes per batch.

**Q2.** Why is draining on `lb01` without draining on `lb02` a bug?

> **Answer:** `lb02` can keep sending requests to the machine being updated. You must update and verify state across every ingress point.

**Q3.** A `uri` task calling `https://app.example.org/ready` returns `200` after enabling `app02`. Can you conclude `app02` is healthy in HAProxy?

> **Answer:** No. `app01` might have answered the request. Verify `app02` directly via its own endpoint and inspect its member status in HAProxy.

**Q4.** A deployment task fails after draining. Should an `always` block re-enable the server?

> **Answer:** Never auto-enable when health is unknown. Keep the node out of rotation, stop the rollout, fix or roll back, and re-verify before enabling.

**Q5.** Thousands of WebSocket connections are active. Why is a fixed 30-second wait insufficient proof of safety?

> **Answer:** Long-lived connections may remain open; session affinity and LB behavior also apply. Observe real connections/sessions and enforce drain timeouts and graceful shutdown policies.

**Q6.** If one pipeline can deploy to production, should HAProxy control credentials still be protected separately?

> **Answer:** Yes. Pipelines must enforce per-environment permissions and edit/execution controls, and HAProxy socket/API accounts need least-privilege scope. Never treat inventory names or tags as security boundaries.

## 12. Key Points to Remember

1. **Draining changes traffic routing**, not merely stopping a local service.
2. **Process hosts incrementally with `serial`**, control LBs with `delegate_to`, and verify live capacity before every batch.
3. **Minimum sequence:** drain on all LBs → verify/wait for connections → deploy → node and LB-to-node readiness → enable → verify LB status and smoke test.
4. **Fail safely:** if deployment or health fails, never auto-enable; keep the node out of rotation, fail the run, and follow a rollback runbook.
5. **Respect infrastructure differences:** HAProxy, cloud LBs, and ingresses have distinct APIs and health semantics; swap adapters only after verifying exact behavior.
6. **Orchestration needs external guardrails:** concurrency locks, environment isolation, monitoring, and capacity gates.

Further reading: [Ansible — Delegating tasks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_delegation.html), [Ansible — Blocks and error handling](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_blocks.html), [Ansible — Strategies and rolling execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html), [Ansible — community.general.haproxy](https://docs.ansible.com/ansible/latest/collections/community/general/haproxy_module.html), [HAProxy — Runtime API](https://www.haproxy.com/documentation/haproxy-runtime-api/).
