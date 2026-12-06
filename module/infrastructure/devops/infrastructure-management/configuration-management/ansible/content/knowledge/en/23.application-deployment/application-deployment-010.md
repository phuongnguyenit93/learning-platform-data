# Post-Deployment Verification and Recording Release Version or Config Commit

An Ansible playbook returning **PLAY RECAP** with successful tasks does not prove the application is ready to serve users. A service may be running without listening on its port, HTTP may return 503, the app may still run the previous build, or on-host configuration may have drifted outside process. Every deployment therefore needs two paired activities:

1. **Post-deployment verification:** checking the application's actual runtime state, connectivity, critical behavior, running version, and configuration constraints.
2. **Recording deployment provenance:** capturing which application release shipped, which config commit or version was used, which hosts received the change, and verification evidence for auditing or rollback.

This lesson belongs to the **Application Deployment** chapter in the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module. The steps apply inventories, Ansible connections, playbooks, modules, Jinja2 variables, roles, Vault, and pre-run checks to operate multiple machines consistently.

## 1. Distinguishing "Finished Running" from "Deployed Successfully"

An Ansible run generally confirms modules attempted to bring resources into their desired state and executed tasks reported no errors. That is necessary, yet insufficient.

| Verification Layer | Question | Tool or Evidence |
| --- | --- | --- |
| Playbook | Did install/config tasks finish? | Exit code, recap, module errors |
| Process/service | Is the service running? | systemd service facts, process state |
| Connectivity | Are ports and endpoints responding? | `wait_for`, `uri`, network checks |
| Application | Do health/readiness or core functions pass? | HTTP status, JSON health response, smoke tests |
| Version | Is the running build the requested release? | Version endpoint, binary version, digest |
| Configuration | Does live config match expected config? | SHA-256 checksum, schema check, functional tests |
| Traceability | Can we answer "what version, from which commit, on which host"? | Manifest, CI/CD logs, Git commit, artifact digest |
| Operational safety | Are new errors, latency, or failure rates within thresholds? | Monitoring, metrics, canary, post-deploy checks |

**Post-deployment verification** is a decision gate. If key criteria fail, automation must neither declare the rollout successful nor advance to additional machines.

### Why Is Exit Code 0 Not Enough?

Suppose a role deploys a config file and restarts a service. The **ansible.builtin.service** task can succeed as soon as the service starts, while the application takes several seconds longer to connect to its database. The service reports running while HTTP health is still failing. Conversely, an endpoint returning 200 is insufficient if answered by the old release or a proxy pointing at a different backend.

Define **measurable readiness criteria** rather than relying on a single signal.

## 2. Three Types of Version Provenance Not to Confuse

One deployment carries multiple identifiers:

| Attribute | Illustrative Example | What It Proves |
| --- | --- | --- |
| **app_release** | 1.8.3 | Which application version was selected for deployment |
| **app_artifact_digest** | SHA-256 of package/image | Exactly which immutable artifact was distributed |
| **config_commit** | Git commit of configuration repo | Which revision of code/playbooks/inventory was used |
| **config_file_sha256** | Checksum of rendered file on host | Actual configuration bytes on disk at measurement time |
| **inventory_revision** | Commit of separate inventory repo | Host list and inventory sources at that revision |
| **deployment_id** | Pipeline or release job ID | Which specific deployment run produced the state |
| **host/environment** | app-prod-01 / prod | Target of verification and execution |

**The configuration Git commit is not the same as the config file checksum on the host.** A single commit can render different files across hosts due to **group_vars**, **host_vars**, facts, Vault, and Jinja2 templates. Conversely, a target file checksum proves exact bytes on the host without explaining why those bytes were produced unless paired with the commit and deployment inputs.

A version label passed into the pipeline does not prove that version is actually running either. Cross-check against an independent source on the host or application, such as a health endpoint reporting version, binary version output, package version, or container image digest.

## 3. Defining the Verification Contract Before Deployment

Suppose an operations team runs **example-app** on Ubuntu with **systemd**, serving HTTP on port **8080** and exposing two endpoints:

- **GET /health** returning JSON with status and version, as shown below.
- **GET /ready** returning success only when the app can serve traffic, including critical dependencies.

~~~json
{
  "status": "ok",
  "version": "1.8.3"
}
~~~

The endpoints, service name, and values here are **illustrative system assumptions**. In practice, inspect the application's actual API and SLAs before encoding checks in a playbook.

Example acceptance criteria matrix:

| Check | PASS Condition | Action on FAIL |
| --- | --- | --- |
| systemd | **example-app.service** exists and state is **running** | Halt rollout, inspect service logs |
| Local TCP | Port 8080 opens within allowed timeout | Do not advance to next step |
| HTTP health | Status 200, JSON **status=ok** | Bounded retries, then fail |
| Version | JSON **version** matches approved **app_release** | Do not record success; inspect artifact |
| Config | File exists, is a regular file, and has SHA-256 checksum | Record failure; check template and path |
| Config checksum (if baseline exists) | SHA-256 matches approved per-host checksum | Halt rollout, identify drift |
| Readiness | `/ready` passes if required to serve traffic | Keep host out of load balancer |
| Record | Manifest records release, config commit, checksum, host | Write verified status only after all checks pass |

Not every application exposes a version or readiness endpoint. Where missing, choose **equivalent reliable evidence** and document measurement limits. Never equate "health returns 200" with "every feature works" without suitable smoke tests.

## 4. Preparing Inventory and Deployment Metadata

Example Ansible project layout:

~~~text
ansible-project/
├── inventories/
│   └── prod/
│       ├── hosts.yml
│       └── group_vars/
│           └── app.yml
├── release-metadata.yml
├── deploy.yml
└── verify-and-record.yml
~~~

Production inventory:

~~~yaml
# inventories/prod/hosts.yml
---
all:
  children:
    app:
      hosts:
        app-prod-01:
          ansible_host: 192.0.2.21
          ansible_user: deploy
        app-prod-02:
          ansible_host: 192.0.2.22
          ansible_user: deploy
~~~

Shared environment variables:

~~~yaml
# inventories/prod/group_vars/app.yml
---
app_environment: prod
app_port: 8080
app_health_path: /health
app_config_path: /etc/example-app/app.conf
app_manifest_path: /var/lib/example-app/deployment.json
~~~

The **192.0.2.0/24** range is for documentation examples. Substitute real hosts, connection methods, and **become** privileges.

Release metadata:

~~~yaml
# release-metadata.yml — public example data, contains no secrets
---
app_release: "1.8.3"
config_commit: "0123456789abcdef0123456789abcdef01234567"
deployment_id: "pipeline-1042"
~~~

The 40-character hash above is a **placeholder**, not a verified Git commit. In real pipelines, populate these fields from trusted build/release sources. **Never fabricate `config_commit` from environment names or timestamps.**

### Collecting the Configuration Commit Properly

Inside the **configuration repository on the control node or in CI**:

~~~bash
# Confirm you are inside the repository used for deployment
git rev-parse --show-toplevel

# Print exact commit of current checkout
git rev-parse --verify HEAD

# Check for uncommitted modifications
git status --porcelain
~~~

`git rev-parse --verify HEAD` returns the checked-out commit, **excluding uncommitted local edits**. If a pipeline permits a dirty working tree, recording only `HEAD` misrepresents the actual source. Enforce a clean working tree or explicitly record identifiers/diffs for permitted out-of-commit changes.

Also distinguish repositories: **config_commit** must come from the repo supplying playbooks/templates/inventories. If application code, configuration, and inventory live in three separate repositories, record each commit independently rather than letting one SHA represent all sources.

## 5. Post-Deployment Verification and Manifest Recording Playbook

The example below assumes **`deploy.yml` has already deployed `example-app`**. It performs verification and writes a manifest to the managed node; **it does not install or release the application itself**. Adapt paths, service names, and health conventions to match your real system.

~~~yaml
# verify-and-record.yml
---
- name: Verify deployment and record deployment provenance
  hosts: app
  become: true
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  tasks:
    - name: Validate release inputs
      ansible.builtin.assert:
        that:
          - app_release is defined
          - app_release is string
          - app_release | length > 0
          - config_commit is defined
          - config_commit is string
          - config_commit is match('^[0-9a-fA-F]{40}$|^[0-9a-fA-F]{64}$')
          - deployment_id is defined
          - deployment_id | length > 0
        fail_msg: Missing release metadata or invalid config_commit.

    - name: Gather service facts
      ansible.builtin.service_facts:

    - name: Confirm systemd service is running
      ansible.builtin.assert:
        that:
          - "'example-app.service' in ansible_facts.services"
          - "ansible_facts.services['example-app.service'].state == 'running'"
        fail_msg: example-app.service is not running.

    - name: Wait for application port to listen on host
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: "{{ app_port }}"
        state: started
        timeout: 30

    - name: Check HTTP health with bounded retries
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}{{ app_health_path }}"
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      register: app_health
      until: app_health.status | default(0) == 200
      retries: 10
      delay: 3
      changed_when: false

    - name: Verify health payload and exact release version
      ansible.builtin.assert:
        that:
          - app_health.json is defined
          - app_health.json.status | default('') == 'ok'
          - app_health.json.version | default('') == app_release
        fail_msg: Application unhealthy or running wrong version.

    - name: Compute checksum of deployed configuration
      ansible.builtin.stat:
        path: "{{ app_config_path }}"
        checksum_algorithm: sha256
        get_checksum: true
      register: app_config_stat

    - name: Confirm config file exists with checksum
      ansible.builtin.assert:
        that:
          - app_config_stat.stat.exists
          - app_config_stat.stat.isreg
          - app_config_stat.stat.checksum is defined
        fail_msg: Managed configuration file not found.

    - name: Compare against expected checksum when supplied
      ansible.builtin.assert:
        that:
          - app_config_stat.stat.checksum == expected_config_sha256
        fail_msg: Config file on host differs from approved checksum.
      when: expected_config_sha256 is defined

    - name: Ensure manifest directory exists
      ansible.builtin.file:
        path: /var/lib/example-app
        state: directory
        owner: root
        group: root
        mode: '0750'

    - name: Write manifest of verified deployment
      ansible.builtin.copy:
        dest: "{{ app_manifest_path }}"
        owner: root
        group: root
        mode: '0640'
        content: "{{ deployment_manifest | to_nice_json }}\n"
      vars:
        deployment_manifest:
          schema_version: 1
          deployment_id: "{{ deployment_id }}"
          environment: "{{ app_environment }}"
          host: "{{ inventory_hostname }}"
          app_release: "{{ app_release }}"
          config_commit: "{{ config_commit }}"
          config_file_sha256: "{{ app_config_stat.stat.checksum }}"
          verification: passed

    - name: Print secret-free deployment summary
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          release: "{{ app_release }}"
          config_commit: "{{ config_commit }}"
          config_sha256: "{{ app_config_stat.stat.checksum }}"
          deployment_id: "{{ deployment_id }}"
          verification: passed
~~~

### Why Are Steps Ordered This Way?

- **Assert inputs first:** do not proceed without validly formatted release and commit metadata. A well-formed SHA **does not prove** the commit exists; the pipeline must obtain it from an authentic Git checkout.
- **service_facts:** inspects state instead of calling the `service` module with **state: started**, which would start a crashed service and mask a real failure. This example assumes systemd; verification differs on Windows, containers, or other init systems.
- **wait_for:** waits for local TCP availability with an explicit timeout. An open port is an initial signal, not a substitute for HTTP health.
- **uri:** checks HTTP per policy with bounded retries. It probes localhost on the managed node. To verify reachability from a load balancer or external network, add checks from those vantage points.
- **assert version:** the app must report the right **app_release**; if the port opened yet the old release is still answering, the check FAILS.
- **stat:** computes the SHA-256 of the deployed config file. When an approved per-host checksum is available, compare directly instead of merely storing the hash.
- **copy manifest:** runs **after all PASS conditions**. A failed health check halts the play before writing **verification: passed**.

Because the manifest is built from deterministic inputs, re-running with the same release and config contents does not force file changes. Avoid injecting dynamic timestamps into the manifest file on every run if you want **idempotency**. Execution timestamps can be logged separately by the pipeline or fixed once per deployment ID.

### What Does an Actual Manifest Look Like?

~~~json
{
  "app_release": "1.8.3",
  "config_commit": "0123456789abcdef0123456789abcdef01234567",
  "config_file_sha256": "<actual-sha256-on-host>",
  "deployment_id": "pipeline-1042",
  "environment": "prod",
  "host": "app-prod-01",
  "schema_version": 1,
  "verification": "passed"
}
~~~

The checksum line above is a **placeholder illustrating the structure**; Ansible writes the hex value computed by **stat** on the managed node. Manifests should contain only traceability metadata; never store credentials, tokens, decrypted Vault variables, or debug dumps containing secrets.

## 6. Running in the Right Sequence: Check, Deploy, Verify, Then Expand

Assume **deploy.yml** is the project's deployment playbook and **release-metadata.yml** was generated by the pipeline from an approved release.

~~~bash
# Check scope before modifying systems
ansible-playbook -i inventories/prod/hosts.yml \
  deploy.yml --limit app-prod-01 --list-hosts

# Syntax check
ansible-playbook -i inventories/prod/hosts.yml \
  deploy.yml --syntax-check

# Preview changes on canary (where supported by modules)
ansible-playbook -i inventories/prod/hosts.yml \
  deploy.yml --limit app-prod-01 --check --diff \
  --extra-vars @release-metadata.yml

# Perform actual deployment on canary host
ansible-playbook -i inventories/prod/hosts.yml \
  deploy.yml --limit app-prod-01 \
  --extra-vars @release-metadata.yml

# Verify and record manifest for that newly deployed host
ansible-playbook -i inventories/prod/hosts.yml \
  verify-and-record.yml --limit app-prod-01 \
  --extra-vars @release-metadata.yml
~~~

Only after the canary satisfies acceptance criteria, continue to remaining hosts or batches:

~~~bash
ansible-playbook -i inventories/prod/hosts.yml \
  deploy.yml --limit app-prod-02 \
  --extra-vars @release-metadata.yml

ansible-playbook -i inventories/prod/hosts.yml \
  verify-and-record.yml --limit app-prod-02 \
  --extra-vars @release-metadata.yml
~~~

**Note:** these example commands do not define **deploy.yml**; it must exist with suitable installation and deployment logic. Never run against live systems without dependencies, networking, permissions, a rollback plan, and acceptance gates prepared.

In larger setups, checks can be placed in **post_tasks** of the deployment playbook alongside **serial** to process batches. When structured that way, ensure verification runs only after deployment roles and required handlers finish; use **meta: flush_handlers** where appropriate if health depends on a reload/restart handler. By default handlers execute at play flush points, so placing health checks too early may probe stale configuration.

Running **--check/--diff** before deploying remains valuable, though check mode only simulates supported modules and diff can expose sensitive config values. For resources handling passwords, apply **no_log** and control outputs accordingly.

## 7. Checking Both Readiness and User Traffic Paths

Local health checks confirm each host operates, yet a service can be healthy on localhost while unreachable through a load balancer, firewall, or external TLS termination.

When an application exposes a dedicated readiness endpoint, add:

~~~yaml
- name: Confirm readiness endpoint on host
  ansible.builtin.uri:
    url: "http://127.0.0.1:{{ app_port }}/ready"
    method: GET
    status_code: 200
    timeout: 5
  register: readiness
  until: readiness.status | default(0) == 200
  retries: 10
  delay: 3
  changed_when: false
~~~

**Readiness** conditions may cover databases, caches, queues, or dependencies. However, avoid making a liveness/health endpoint fail across an entire fleet because of a single external dependency unless intended; align liveness and readiness semantics with the application team.

To test from a vantage point representing user traffic, run **ansible.builtin.uri** on the control node with **delegate_to: localhost** against the public or canary endpoint:

~~~yaml
- name: Check access path from control node
  ansible.builtin.uri:
    url: "https://app.example.invalid/ready"
    method: GET
    status_code: 200
    timeout: 10
  delegate_to: localhost
  become: false
  register: external_ready
  changed_when: false
~~~

`example.invalid` is a placeholder and must be replaced with a real endpoint. Before treating this check as per-host proof, understand where the load balancer routes requests: hitting a shared URL can return 200 from another backend and hide a broken canary.

Smoke tests can verify critical API behavior, read operations, or a non-destructive synthetic request. When test data is needed, provide cleanup or isolated test datasets and avoid logging secrets.

## 8. Tying Provenance to Commits, Artifacts, and Observed Results

An investigation-ready record should answer:

1. **Who/what initiated the deployment?** Pipeline ID, change request, approver, or automation trigger.
2. **Where was it deployed?** Environment, inventory source, hosts, and groups.
3. **What was deployed?** App release, artifact digest, and source commit if applicable.
4. **Where did the configuration come from?** Config repository commit, inventory revision, role/collection versions, and approved variable set.
5. **What was observed?** Runtime version, health/readiness status, file checksums, smoke test results.
6. **When and with what evidence?** Pipeline timestamp, job URL, and secret-scrubbed logs/reports.

For containerized apps, immutable image digests are far more reliable than mutable tags. For package releases, store package versions and checksums. A Git commit points to source code yet does not prove the binary on disk came from that commit; maintain a trusted artifact supply chain.

### Collecting Manifests as Pipeline Evidence

After writing the manifest on target hosts, fetch copies into an artifact directory on the control node:

~~~yaml
- name: Collect deployment manifest from each host
  ansible.builtin.fetch:
    src: /var/lib/example-app/deployment.json
    dest: ./artifacts/
    flat: false
~~~

**fetch** with **flat: false** organizes collected files by hostname and source path so hosts never overwrite each other. Run this only after the host has written its manifest and store artifacts securely. If a deployment fails, never label a record **passed** based on a leftover manifest from an earlier run.

A manifest on a host records state at verification time, **not permanent proof the host remained unchanged**. Drift can occur later via manual edits, other automation, or runtime changes. Re-verify checksums and runtime versions during audits or before the next rollout.

### Controlling Changes Outside Git

Two common sources of confusion:

- **Dirty working tree:** **config_commit** reflects only `HEAD`, omitting uncommitted changes. CI should deploy solely from locked revisions and verify repository cleanliness.
- **Configs derived from external inputs:** Vault, secret managers, dynamic inventories, or lookups can change values while the Git commit stays identical. Records should capture external source versions/IDs or approved output checksums, without placing plaintext secrets in manifests.

If you need to confirm a sensitive file has exact expected contents without exposing it, report only PASS/FAIL from a verified comparison or use hashing/identifiers designed under security policy; even exposing a raw hash of a low-entropy secret creates offline guessing risks.

## 9. Failure Handling, Bounded Retries, and Rollback

### Bounded Retries

Applications often take a few seconds to initialize, making **until**, **retries**, and **delay** essential in health checks. However, never retry indefinitely:

- Too few retries cause false failures while the app warms up.
- Too many retries stall rollouts or mask real errors.
- Retrying solely on status 200 without verifying version can accept the old release.
- Repeated HTTP 500 responses should surface clear errors pointing to application logs.

If criteria still fail after the retry budget, the task must **FAIL** so the pipeline halts.

### Failures Must Never Produce Fake Success Records

Never write **verification: passed** before health, version, and config checks finish. A **rescue** block can gather redacted logs or write a separate failure record, never accidentally mark a failed deployment as successful.

Example failure reporting using `block`/`rescue`:

~~~yaml
- name: Verify with failure handling
  block:
    - name: Confirm a critical condition
      ansible.builtin.assert:
        that:
          - deployment_verified | default(false) | bool
        fail_msg: Deployment criteria not met.

  rescue:
    - name: Record failure in controlled log
      ansible.builtin.debug:
        msg: "Deployment verification FAILED on {{ inventory_hostname }}"

    - name: Keep playbook status as failed
      ansible.builtin.fail:
        msg: Halting rollout for investigation or rollback.
~~~

This snippet illustrates error handling only, not rollback logic. **Never** assume Ansible automatically reverts to an old release when a task fails.

### What Data Does Rollback Require?

Controlled rollbacks require retaining metadata from the **previous known-good deployment**:

| Data | Reason |
| --- | --- |
| Previous app release / artifact digest | Ensures the exact binary/package/image to restore |
| Previous config commit and inventory revision | Reproduces the approved configuration |
| Previous rendered config or controlled backup | Restores files when needed and authorized |
| Database schema / migration state | Assesses whether old app code can still read current data |
| Deployment ID and prior verification results | Identifies a trustworthy rollback target |
| Traffic-shifting plan | Prevents routing traffic to unhealthy hosts |

Rolling back configuration is safe only when compatible with current data state. Not every database migration is reversible. After rolling back, run **the same health, version, and config verification** and record a manifest for the restored state.

## 10. Controlling Secrets and Evidence Trustworthiness

In real infrastructure, application templates may consume secrets encrypted with **Ansible Vault**. Those variables decrypt only when Ansible receives the right key; release manifests and debug messages must never include decrypted values.

Core rules:

- Set **no_log: true** on tasks handling credentials or sensitive outputs. Never dump full **hostvars** or templates containing passwords.
- Protect target config files via **owner/group/mode**, CI permissions, and pipeline log access controls.
- Never place Vault passwords, tokens, or SSH private keys in committed **release-metadata.yml**. Keep only version IDs and non-sensitive metadata there.
- Never treat **--check --diff** as an absolute safety guarantee: some tasks cannot be simulated, and diffs can expose sensitive contents.
- If a verification endpoint requires an `Authorization` header, fetch the token from a secret manager/Vault, apply **no_log** on the API task, and keep headers out of logs.
- Never dump full check responses if health APIs return private metadata or customer data.

A manifest's trustworthiness depends on **write permissions**, metadata origin, and cross-checking processes. If arbitrary accounts can edit the manifest on the host, it is not tamper-evident proof. For strict audit requirements, store verification evidence in CI/CD or an isolated audit store with proper permissions and retention, linked to job IDs and artifact provenance.

## 11. Common Operational Pitfalls

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Playbook passes yet HTTP returns 503 | Service started while dependencies are unready | Add readiness checks with bounded retries |
| Health returns 200 yet version stays old | Load balancer hit another host, artifact unchanged, or cache | Check version directly on canary/host and verify routing |
| Right version yet wrong config | Host vars, templates, Vault, or manual edits caused drift | Check per-host file checksums and baseline |
| Same commit yet hosts have different files | Config rendered from host-specific vars or facts | Record per-host checksums; do not equate commit with file hash |
| Every verify run reports `changed` | Manifest includes dynamic timestamps or non-idempotent writes | Pin metadata per deployment; write only when contents change |
| System reports passed despite failed health | Manifest written too early or `rescue` swallowed failure | Verify first then record; preserve non-zero failure exit |
| Evidence contains passwords | Debug, diff, or API logs exposed secrets | Apply `no_log` and filter data written to artifacts |
| Wrong inventory discovered after deploy | Skipped `--list-hosts` and matrix check | Verify inventory, limit, and variables before applying |
| Canary PASSES while other hosts FAIL | Hosts differ in config, networking, or permissions | Verify on every host and halt per batch |
| Rolled back binary yet app still fails | Database/schema or config incompatible | Review full-system rollback plan and re-verify |
| Stale record mistaken for live state | Manifest not updated after later drift | Re-verify runtime/checksums when needed and record timestamp |

## 12. Hands-On Exercises

**Exercise 1 — Design acceptance criteria.** An API service opens port 8080, yet requires a database before handling requests. Propose four verification checks: systemd, TCP connectivity, readiness, and version. Explain what failure each check catches.

**Exercise 2 — Catch a wrong release.** The pipeline requests `app_release` **1.8.3**, yet the endpoint returns JSON version **1.8.2** with status **ok**. Predict what happens in **verify-and-record.yml** and why a `passed` manifest must not be written.

**Exercise 3 — Trace configuration differences.** Two hosts run the same `app_release` and `config_commit`, yet their `app.conf` checksums differ. Name at least three possible causes and how to determine whether the difference is intentional.

**Exercise 4 — Test idempotency.** Re-run `verify-and-record.yml` with the same release and unchanged config file. Identify which tasks should report **ok**, which may report **changed** on the first run, and why a fresh timestamp should not be generated on every manifest write.

**Exercise 5 — Canary integration.** With 10 hosts behind a load balancer, design rollout batches, readiness checks, version verification, and stop conditions. Explain why an HTTP 200 from the shared URL does not prove all 10 hosts run the new version.

**Exercise 6 — Rollback planning.** An application update includes a database migration. List the metadata to store in the manifest, backward-compatibility checks, and post-rollback verification steps.

**Exercise 7 — Secrets audit.** A configuration file holds a database password. Propose how to verify checksums, store provenance, and report CI results without exposing plaintext or guessable hashes of the secret publicly.

## 13. Principles to Remember

- **PLAY RECAP is only the starting point:** verify the service, HTTP readiness, runtime version, and live configuration state.
- **Config commits identify the source**, **file checksums identify bytes on the host**, and **release/artifact digests identify the shipped build**; these pieces of evidence complement one another.
- **Write a `passed` manifest only after all checks succeed.** On failure, halt the rollout and retain failure evidence instead of claiming success.
- **Share the exact same inventories, variables, roles, collections, and release metadata** across deploy and verify phases; test on canary before expanding.
- **Never store secrets in logs or manifests.** Combine Vault, permissions, `no_log`, and controlled CI artifacts.
- **Rollback is itself a deployment requiring verification.** Keep known-good releases/configs and assess database and dependency compatibility.

When these checks are built into playbooks or pipelines, Ansible does more than automate configuration changes—it helps prove **which release shipped, from which source, onto which hosts, and against which verified acceptance checks**.
