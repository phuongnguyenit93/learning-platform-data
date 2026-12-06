# Performing Rolling Deployments with `serial` and Health Checks

## 1. The Problem: Updating an Application While Keeping the Service Available

When operating multiple application servers, stopping or restarting the entire service at once to release a new version can cause user errors or dropped connections. **Rolling deployment** divides machines into batches, updates and verifies the health of the current batch, and only then moves on to the next batch. Ansible provides the `serial` keyword for this pattern.

For example, the `catalog` system has four machines `app-01`, `app-02`, `app-03`, and `app-04` serving traffic behind a load balancer (LB). Restarting all four simultaneously can make the service unavailable. With `serial: 1`, Ansible handles one machine at a time, allowing the other three to keep serving traffic **provided the LB, reserve capacity, and system dependencies are configured properly**.

In the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module, this lesson ties together inventories, target connections, playbooks, modules, Jinja2 variables, roles, and pre-run change checks to build a consistent multi-host deployment flow.

After this lesson, you will be able to:

- Explain how `serial` creates batches and distinguish it from `forks`, `throttle`, and `strategy`.
- Write a phased release playbook that records the previous version, deploys the new version, and checks readiness.
- Use `ansible.builtin.uri` and `ansible.builtin.wait_for` with `until`/`retries`/`delay` to wait until an application is ready.
- Design rollbacks, stop rollouts on error, isolate failing nodes, and integrate load balancer drain/rejoin flows.
- Interpret `--syntax-check`, `--check`, and `--diff` accurately and track rollouts with verifiable data.

> **Prerequisite to remember:** `serial` is a mechanism for *coordinating deployment ordering*, not a guarantee of "zero downtime." Preventing disruption also requires enough healthy capacity, a load balancer that removes nodes under maintenance from the pool, genuine readiness health checks, and compatibility between the new version and versions still running.

## 2. How `serial` Works: Finishing One Batch Before Starting the Next

By default, Ansible's `linear` strategy runs each task across all hosts in a play before advancing to the next task. `serial` limits **the subset of hosts participating in a batch**; Ansible completes the entire play for the current batch before starting the next batch.

```yaml
---
- name: Illustrate batch splitting
  hosts: app_servers
  gather_facts: false
  strategy: linear
  serial: 2
  tasks:
    - name: Display host being processed
      ansible.builtin.debug:
        msg: "Processing {{ inventory_hostname }}"
```

Suppose the inventory contains 5 hosts selected by Ansible in order from `app-01` to `app-05`:

| Batch | Hosts in Batch | When Does It Advance? |
| --- | --- | --- |
| 1 | `app-01`, `app-02` | When batch 1 tasks finish or the play halts per error policy |
| 2 | `app-03`, `app-04` | After batch 1 |
| 3 | `app-05` | After batch 2 |

Common `serial` forms:

```yaml
# One machine per batch: cautious and easy to control
serial: 1

# Two machines per batch
serial: 2

# One quarter of play hosts per batch
serial: "25%"

# Canary one host, then two hosts, then all remaining hosts
serial:
  - 1
  - 2
  - "100%"
```

The blocks above show **alternative options**, not settings to combine in one play. `serial` accepts an integer, a percentage, or a list of per-batch sizes. With small percentages, Ansible still picks at least one host per batch.

### How Does `serial` Differ from `forks` and `throttle`?

| Option | Controls | Effect on Rolling Deployment |
| --- | --- | --- |
| `serial` | Number of hosts in a play batch | Determines the scope updated and verified before advancing to the next batch |
| `forks` or `-f` | Number of concurrent workers/connections on the controller | Adjusts parallel throughput; does not replace `serial` |
| `throttle` | Concurrent hosts for a specific task/block | Useful to limit heavy operations or rate-limited APIs |
| `strategy: linear` | Tasks advance in lockstep across hosts in the current batch | Makes verification gates clear before advancing batches |
| `strategy: free` | Hosts advance through tasks independently | Unsuitable when every host in a batch must pass synchronized gates |

An often-overlooked pitfall: `run_once: true` inside a `serial` play generally executes **once per batch**, not once across the entire deployment. Therefore, database migrations or cluster-wide tasks should run in a **separate play before the rolling rollout** or be guarded carefully. Never place a non-repeatable migration in a `serial` play expecting it to run only once.

## 3. Choosing Batch Size Based on Load Capacity

Having another host online does not mean the application can absorb all traffic while peers are updating. You can estimate the batch limit with:

\[
(N - B - F)\times C \geq L
\]

Where:

- \(N\): number of healthy serving hosts in the cluster before deployment.
- \(B\): maximum number of hosts taken out of service in the updating batch.
- \(F\): spare hosts reserved for an independent failure outside the batch, if policy requires.
- \(C\): safe estimated request capacity per healthy host (e.g., requests/second).
- \(L\): peak load that must be served throughout the deployment window.

For example, a 5-host cluster where each host safely handles 300 req/s faces a peak load of 900 req/s. With `serial: 1` and one host reserved for an independent failure, \((5-1-1)\times300=900\), just meeting peak demand. With `serial: 2`, \((5-2-1)\times300=600\), which falls short. This is only a **rough model**: latency spikes, long-lived connections, cold caches, uneven load balancing, and database bottlenecks can make effective capacity lower.

Start with a small `serial` for critical systems, begin with a single canary host, and increase batch sizes only after measuring load, readiness, startup times, and rollback behavior.

## 4. Three Layers of Health Checks

A deployment should proceed only once the new version is **ready to handle real requests**, not merely once the process has started.

| Check Layer | What It Checks | Example | Limitation |
| --- | --- | --- | --- |
| Process/port | Service running and listening | `systemctl is-active`, `wait_for` on TCP port | Open port does not prove the app is ready |
| Internal readiness | App loaded config and critical dependencies are ready | HTTP `GET /ready` returns `200` | Loopback checks do not verify network/LB path |
| External readiness | Controller or LB can actually reach the backend | HTTP to backend address, LB pool health status | Requires matching endpoints, network paths, and auth policies |

Distinguish **liveness** (the process is alive) from **readiness** (the app is fit to serve traffic). For instance, `/health/live` may return `200` right after the JVM boots, while `/ready` returns `200` only after database connections, caches, or critical warm-ups succeed.

With `ansible.builtin.uri`, wait for readiness using:

```yaml
- name: Wait for readiness endpoint to return HTTP 200
  ansible.builtin.uri:
    url: "http://127.0.0.1:8080/ready"
    method: GET
    status_code: [200]
    timeout: 4
  register: readiness
  until: readiness.status | default(0) == 200
  retries: 12
  delay: 5
```

This runs on the **target host** by default; `127.0.0.1` is that host's loopback interface. Ansible retries while the endpoint is not ready per the `until` condition and fails if attempts run out. Actual total wait time also includes each attempt's timeout; `retries: 12` and `delay: 5` do not guarantee a fixed exact total duration.

To probe from the controller:

```yaml
- name: Check backend from controller
  ansible.builtin.uri:
    url: "http://{{ ansible_host | default(inventory_hostname) }}:8080/ready"
    method: GET
    status_code: [200]
    timeout: 4
  delegate_to: localhost
  become: false
```

Use this only when the backend opens that port to the controller and permits HTTP checks. In environments with TLS, mTLS, or LB-only backend access, adjust the URL, certificates, and execution point to match reality; never disable certificate validation as a temporary workaround.

## 5. Preparing a Testable Deployment Layout

The example below illustrates a Java application `catalog` on Linux managed by a pre-configured systemd service. Releases live in dedicated directories:

```text
/opt/catalog/
├── current -> /opt/catalog/releases/2026.11.28-1
└── releases/
    ├── 2026.11.28-1/
    │   └── catalog.jar
    └── 2026.12.01-1/
        └── catalog.jar
```

The app runs under a systemd unit (installed prior to rolling deployment), for example:

```ini
[Unit]
Description=Catalog application
After=network-online.target

[Service]
Type=simple
User=catalog
Group=catalog
WorkingDirectory=/opt/catalog/current
ExecStart=/usr/bin/java -jar /opt/catalog/current/catalog.jar
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Here, the `catalog` group/user and Java runtime must already exist, and the service must be reloaded via `systemctl daemon-reload` and enabled during baseline setup. The JAR artifact must return HTTP `200` on `/ready` only when truly ready. **The rolling playbook assumes `current` is already a symlink to a working previous release.** Initial host bootstrapping is a separate workflow; do not rely on rollback logic when no prior release exists.

### 5.1. Sample Inventory

`inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    app_servers:
      hosts:
        app-01:
          ansible_host: 192.0.2.11
        app-02:
          ansible_host: 192.0.2.12
        app-03:
          ansible_host: 192.0.2.13
        app-04:
          ansible_host: 192.0.2.14
```

`192.0.2.0/24` addresses are reserved for documentation and must be replaced with real DNS/IPs. The production inventory can use a separate file with the same `app_servers` group and its own host list. Never load staging and production inventories together unintentionally.

### 5.2. Shared Variables for the Application Group

File `group_vars/app_servers.yml` alongside the playbook:

```yaml
---
app_service: catalog.service
app_root: /opt/catalog
app_port: 8080
app_ready_path: /ready
app_release: "2026.12.01-1"
```

The application is built in the pipeline and placed at `artifacts/catalog-2026.12.01-1.jar` on the controller before running the playbook. In real deployments, verify the approved artifact, commit, or image; **never reuse a version name for a different artifact**.

## 6. Complete Rolling Deployment Playbook: Update, Verify, and Roll Back

File `rolling.yml` illustrates the case **without load balancer integration**. It works well for staging practice and serves as the deployment core onto which drain/rejoin steps from Section 7 can be added.

```yaml
---
- name: Rolling deployment for catalog
  hosts: app_servers
  become: true
  gather_facts: false
  strategy: linear
  serial: 1
  any_errors_fatal: true

  vars:
    release_dir: "{{ app_root }}/releases/{{ app_release }}"
    release_artifact: "{{ playbook_dir }}/artifacts/catalog-{{ app_release }}.jar"

  pre_tasks:
    - name: Validate release name is safe for paths
      ansible.builtin.assert:
        that:
          - app_release is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - app_port | int >= 1
          - app_port | int <= 65535
        fail_msg: "Invalid release version or application port"

    - name: Check artifact exists on controller
      ansible.builtin.stat:
        path: "{{ release_artifact }}"
        checksum_algorithm: sha256
      delegate_to: localhost
      become: false
      register: local_artifact

    - name: Stop if artifact is missing
      ansible.builtin.assert:
        that:
          - local_artifact.stat.isreg | default(false)
        fail_msg: "Approved artifact not found on controller"

  tasks:
    - name: Read currently served release
      ansible.builtin.stat:
        path: "{{ app_root }}/current"
        follow: false
      register: current_link

    - name: Require a previous release for rollback
      ansible.builtin.assert:
        that:
          - current_link.stat.islnk | default(false)
          - current_link.stat.lnk_source is defined
        fail_msg: "Host must be bootstrapped before running rolling deployment"

    - name: Confirm previous release artifact still exists
      ansible.builtin.stat:
        path: "{{ current_link.stat.lnk_source }}/catalog.jar"
      register: previous_artifact

    - name: Stop if rollback artifact is missing
      ansible.builtin.assert:
        that:
          - previous_artifact.stat.isreg | default(false)
        fail_msg: "Previous release artifact missing for recovery"

    - name: Ensure old application is ready before making changes
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}{{ app_ready_path }}"
        method: GET
        status_code: [200]
        timeout: 4
      register: old_readiness
      until: old_readiness.status | default(0) == 200
      retries: 3
      delay: 2

    - name: Check artifact if target release directory already exists
      ansible.builtin.stat:
        path: "{{ release_dir }}/catalog.jar"
        checksum_algorithm: sha256
      register: target_artifact

    - name: Prevent modifying content of an existing release
      ansible.builtin.assert:
        that:
          - >-
            not (target_artifact.stat.exists | default(false))
            or (
              (target_artifact.stat.isreg | default(false))
              and target_artifact.stat.checksum == local_artifact.stat.checksum
            )
        fail_msg: "Release already exists with a different artifact; create a new version"

    - name: Create new release directory
      ansible.builtin.file:
        path: "{{ release_dir }}"
        state: directory
        mode: "0755"

    - name: Copy built artifact to release directory
      ansible.builtin.copy:
        src: "{{ release_artifact }}"
        dest: "{{ release_dir }}/catalog.jar"
        mode: "0644"

    - name: Switch release and verify readiness
      when: current_link.stat.lnk_source != release_dir
      block:
        - name: Point current symlink to new release
          ansible.builtin.file:
            src: "{{ release_dir }}"
            dest: "{{ app_root }}/current"
            state: link
            force: true

        - name: Restart service at the exact cutover point
          ansible.builtin.systemd_service:
            name: "{{ app_service }}"
            state: restarted

        - name: Wait for application HTTP port to open
          ansible.builtin.wait_for:
            host: 127.0.0.1
            port: "{{ app_port }}"
            state: started
            delay: 1
            timeout: 30

        - name: Check readiness of new release
          ansible.builtin.uri:
            url: "http://127.0.0.1:{{ app_port }}{{ app_ready_path }}"
            method: GET
            status_code: [200]
            timeout: 4
          register: new_readiness
          until: new_readiness.status | default(0) == 200
          retries: 12
          delay: 5

      rescue:
        - name: Restore symlink to previous release
          ansible.builtin.file:
            src: "{{ current_link.stat.lnk_source }}"
            dest: "{{ app_root }}/current"
            state: link
            force: true

        - name: Restart service with old release
          ansible.builtin.systemd_service:
            name: "{{ app_service }}"
            state: restarted

        - name: Confirm old release becomes healthy again
          ansible.builtin.uri:
            url: "http://127.0.0.1:{{ app_port }}{{ app_ready_path }}"
            method: GET
            status_code: [200]
            timeout: 4
          register: rollback_readiness
          until: rollback_readiness.status | default(0) == 200
          retries: 12
          delay: 5

        - name: Fail explicitly to halt subsequent batches
          ansible.builtin.fail:
            msg: >-
              Release {{ app_release }} failed on {{ inventory_hostname }}.
              Rolled back to {{ current_link.stat.lnk_source }}.
              Halting rolling deployment for investigation.

    - name: Re-check readiness if host is already on target release
      when: current_link.stat.lnk_source == release_dir
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}{{ app_ready_path }}"
        method: GET
        status_code: [200]
        timeout: 4
      register: unchanged_readiness
      until: unchanged_readiness.status | default(0) == 200
      retries: 3
      delay: 2

    - name: Log host verification success
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}: release {{ app_release }}
          is serving and readiness passed
```

### Explaining the Playbook Order

1. **Preflight:** validates version, port, and controller artifact. If a file is missing or inputs are invalid, it stops before touching hosts.
2. **Read previous state:** `stat` with `follow: false` inspects the `current` symlink and captures `lnk_source`. Deployment proceeds only if a valid rollback target exists.
3. **Check running app:** if the old version is already unhealthy, the playbook halts to avoid further reducing capacity.
4. **Stage artifact:** verifies checksums so an existing release's contents cannot be overwritten, creates the new release directory, and copies the JAR without altering the path the running service uses. This staging step is repeatable.
5. **Switch version:** updates the symlink, restarts the service right at cutover, waits for the port, and waits for `/ready` to pass.
6. **On error:** `rescue` switches back to the old version, restarts, verifies the old version recovers, and **intentionally invokes `fail`** to block remaining batches.
7. **If already on the target version:** avoids an unnecessary restart while still checking readiness. Re-runs can verify state without repeatedly disrupting the service.

Single-host lifecycle diagram:

```mermaid
flowchart TD
    A[Select host in batch] --> B{Preflight and previous version valid?}
    B -- No --> STOP[Halt rollout]
    B -- Yes --> C[Check old version readiness]
    C --> D[Stage new artifact]
    D --> E{Already running target release?}
    E -- Yes --> F[Re-check readiness]
    E -- No --> G[Switch symlink and restart]
    G --> H[Wait for port and readiness]
    H --> I{Readiness passed?}
    I -- Yes --> J[Host complete]
    I -- No --> R[Rollback symlink and restart old version]
    R --> S[Verify old version]
    S --> STOP
    F --> J
    J --> NEXT{More hosts in next batch?}
    NEXT -- Yes --> A
    NEXT -- No --> DONE[Play complete]
```

**Intentional limitations of this example:** The playbook does not yet integrate LB drain/rejoin, so it does not guarantee zero dropped requests during restart. It also does not create systemd units, Linux users, or JARs, does not run schema migrations, and assumes each host already has a prior release for rollback. Verify all of those assumptions before using in production.

## 7. Adding Load Balancer Drain and Rejoin for Production

When backends receive live traffic, `serial: 1` alone can still drop requests during a restart. An LB-integrated deployment follows this sequence:

```text
Select host in batch
    -> switch backend to draining / stop sending new requests
    -> wait for in-flight requests to finish (or hit graceful timeout)
    -> deploy and restart
    -> verify internal readiness
    -> verify connectivity from controller/LB to backend
    -> re-enable backend in serving pool
    -> wait for LB to mark healthy
    -> advance to next batch
```

Drain/rejoin operations depend on the load balancer product (HAProxy, NGINX, cloud load balancers, Kubernetes Service, etc.). Ansible **has no universal `/drain` API across all load balancers**; use the corresponding module or admin API provided by your LB.

An **illustrative task showing a hypothetical API interface**—not directly runnable unless your LB exposes such an endpoint:

```yaml
- name: Instruct LB to stop routing new requests to backend
  ansible.builtin.uri:
    url: "{{ lb_admin_url }}/backends/{{ inventory_hostname }}/drain"
    method: POST
    headers:
      Authorization: "Bearer {{ lb_api_token }}"
    status_code: [200, 202, 204]
    validate_certs: true
    timeout: 10
  delegate_to: localhost
  become: false
  no_log: true
```

`lb_admin_url` and `lb_api_token` must come from your environment, with the token sourced from Ansible Vault or a secret manager. After the drain request, add a **status polling step** (e.g., waiting for active connections to reach 0) using your LB's actual API. HTTP `202` may mean only that the request was accepted, not that traffic has already drained.

Similarly, the rejoin step calls the LB API to re-enable the backend, **only after the new deployment passes real readiness checks**. After rejoining, wait for the LB's health check to report healthy and monitor latency/error rates.

Inside a `serial` play, you can organize:

- `pre_tasks`: drain the backend and wait for active connections to finish.
- `tasks`: stage, switch, restart, readiness; wrap failures in `block`/`rescue`.
- `post_tasks`: rejoin the backend and confirm healthy once deployment checks pass.

If deployment fails, do not re-enable an unverified backend. If rollback succeeds and passes readiness, your workflow may support **conditionally** rejoining the old release per team policy. If the controller loses connectivity (`UNREACHABLE`) or the LB API fails, automated recovery may not run; keep runbooks to isolate the host and intervene manually.

## 8. Why Explicitly Halt the Rollout on Failure?

By default, `serial` scopes failure handling to a **batch**; it does not automatically ensure every error halts the entire play. Production rollouts usually need stricter policies:

```yaml
- name: Cautious rolling deployment
  hosts: app_servers
  serial: 1
  any_errors_fatal: true
  tasks:
    - name: Example mandatory health condition
      ansible.builtin.assert:
        that:
          - app_port | int > 0
```

When a task fails, `any_errors_fatal: true` prevents starting new batches after handling errors in the current batch. With multi-host batches, Ansible may still finish **the failing task** on other hosts in the same batch before stopping; do not assume an instantaneous millisecond kill across all hosts.

### An Important `rescue` Gotcha

If a task inside `block` fails and all tasks in `rescue` succeed, Ansible treats the failure as recovered and continues the play. A rescued failure **does not automatically trigger** `any_errors_fatal` or `max_fail_percentage`. Since rolling deployments must stop when a new release is broken, the example in Section 6 adds:

```yaml
rescue:
  - name: Restore previous release
    ansible.builtin.debug:
      msg: "Executing rollback..."
  - name: Explicitly mark rollout failed after rollback
    ansible.builtin.fail:
      msg: "New release failed readiness; halting deployment"
```

This tiny snippet only demonstrates flow control; a real rollback must switch artifacts/symlinks and verify health as in the full playbook.

When a non-zero failure tolerance is acceptable, Ansible also provides:

```yaml
serial: 10
max_fail_percentage: 20
```

The threshold applies per **batch**, and the failure rate must **exceed** `max_fail_percentage` to halt. In a 10-host batch with a 20% threshold, 2 failed hosts do not exceed the limit; 3 failed hosts do. For a single canary host or critical service, tolerating failures is usually inappropriate.

**Limitation note:** `rescue` does not catch every failure, notably hosts becoming `UNREACHABLE` or invalid playbook syntax. Maintain monitoring and recovery procedures for partially completed rollouts or backends left draining in an LB.

## 9. Handlers and Readiness: Checking at the Right Moment

Ansible commonly uses handlers to restart services only when configuration changes:

```yaml
tasks:
  - name: Update application config
    ansible.builtin.template:
      src: catalog.conf.j2
      dest: /etc/catalog/catalog.conf
      mode: "0644"
    notify: Restart catalog

  - name: Run pending handlers now
    ansible.builtin.meta: flush_handlers

  - name: Verify readiness after restart
    ansible.builtin.uri:
      url: "http://127.0.0.1:8080/ready"
      status_code: [200]
    register: ready_after_restart
    until: ready_after_restart.status | default(0) == 200
    retries: 12
    delay: 5

handlers:
  - name: Restart catalog
    ansible.builtin.systemd_service:
      name: catalog.service
      state: restarted
```

Without `meta: flush_handlers`, the handler would run at the automatic flush point **after** the readiness task executes, causing the health check to test the old process and give a misleading pass. Section 6 invokes `systemd_service` directly after switching the symlink to control the exact order.

Likewise, if a task fails after a handler was notified but before it runs, the host can be left with "new config, old process." Plan rollback logic around handler timing rather than relying on unflushed handlers.

## 10. Database Compatibility and Side-by-Side Versions

During the minutes of a rolling deployment, **old and new versions coexist**. Dependencies must support that transition window:

| Component | Question to Check | Risk Mitigation |
| --- | --- | --- |
| Database | Can the old version read the schema after migration? | Apply **expand → migrate → contract**; drop old columns/APIs only after all old instances are gone |
| Inter-service APIs | Are request/response contracts compatible between old and new? | Support old and new fields/APIs side by side during transition |
| Sessions | Does restarting a node drop user sessions? | Shared session store, sensible sticky sessions, graceful shutdown |
| Job/queue workers | Can messages be reprocessed without side effects? | Idempotency keys, ack/retry, worker draining |
| Cache | Can the new version interpret cache entries written by the old one? | Versioned keys, TTLs, or cache migration strategy |
| Secrets/config | Can older hosts still read the updated config? | Maintain backward-compatible config and secret formats |

If a database migration must run only once, run it in a separate play **before or after** the batched rollout according to compatibility strategy. Under `serial`, `run_once` can execute once per batch; never rely on it as a "once per entire deployment" guarantee.

## 11. Pre-Production Verification

From the directory containing `rolling.yml`, artifacts, and group vars:

```bash
# Inspect Ansible and active configuration
ansible --version

# Verify inventory host groups
ansible-inventory -i inventories/staging/hosts.yml --graph

# Validate syntax and target host list
ansible-playbook -i inventories/staging/hosts.yml rolling.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml rolling.yml --list-hosts

# Preview supported changes in staging
ansible-playbook -i inventories/staging/hosts.yml rolling.yml --check --diff

# Execute on staging once artifacts and services are prepared
ansible-playbook -i inventories/staging/hosts.yml rolling.yml
```

**Do not over-interpret check mode:** Under `--check`, copy/link/restart tasks do not actually alter the host. Readiness checks may therefore probe **the old version**, or file-dependent tasks may fail because the new file does not exist yet. `--syntax-check` validates structure and `--check --diff` previews changes for supported modules, yet only a staging rollout verifies real ordering and runtime behavior.

Before production, add:

1. Confirm exact artifact version, checksum/signature or approved build source, and runtime compatibility.
2. Verify host list via `--list-hosts` and inventory relationships. Use `--limit` for a tightly scoped canary trial.
3. Confirm sufficient capacity when losing one batch, LB drain capability, readiness reachability, and rollback plan.
4. Record deployment timestamp, commit/artifact, old and new versions, owner, and error rate/latency dashboards.
5. Deploy to production with a small initial batch; check errors, latency, and live traffic before increasing batch size.

Illustrative commands with a production inventory and LB-integrated playbook:

```bash
ansible-playbook -i inventories/production/hosts.yml rolling.yml --list-hosts
ansible-playbook -i inventories/production/hosts.yml rolling.yml --syntax-check
ansible-playbook -i inventories/production/hosts.yml rolling.yml --limit app-01
```

Using `--limit app-01` runs the playbook only on that host; it does not verify LB or capacity readiness on its own. Never use `--start-at-task` to skip required drain, preflight, or health gates just to resume a failed rollout.

## 12. Diagnosing Common Failure Scenarios

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Entire cluster restarts simultaneously | Play lacks `serial` or another play updates all hosts | Check every play; place `serial` on deployment play, check inventory and strategy |
| Play advances batch before app is ready | Only checking service/port without real readiness gate | Use `uri` + `until` on readiness endpoint; also check from LB/controller |
| Updates still cause user errors | Backend not drained, in-flight requests cut off, insufficient capacity | Add drain + connection wait, graceful shutdown, smaller batches |
| Health check returns `200` yet users see errors | Endpoint skips critical dependencies or LB is still unhealthy | Improve readiness checks, run end-to-end smoke tests, watch error rates |
| Batch fails yet subsequent batches still run | `rescue` succeeded or failure policy allowed continuing | Explicitly `fail` after rollback; use `any_errors_fatal` to halt the play |
| Rollback fails to run after SSH drop | Host became `UNREACHABLE`, which `rescue` does not catch | Isolate host, restore connectivity, follow out-of-band recovery runbook |
| New code not running yet health check passes | Restart handler has not flushed, endpoint served by old process | Restart inline or `meta: flush_handlers` before readiness check |
| Database migration runs once per batch | `run_once` inside a `serial` play | Move migration to a separate play and ensure dual-version compatibility |
| `--check` passes yet production fails | Check mode skips real changes, readiness tests old version | Run real staging deployment, check artifact/permissions, watch metrics |
| Rolled back yet LB leaves backend draining | Missing LB recovery branch, API error, or controller disconnected | Verify old version readiness, inspect LB state, rejoin carefully |

### Signal-Based Investigation

When a deployment fails, inspect in order: **which host/batch was running → which version `current` points to → service status → application logs → internal readiness → LB backend status → external metrics**. Review the `ansible-playbook` recap for `failed` and `unreachable`, and never rely solely on `rescued` to conclude a deployment succeeded.

If the service remains broken after rollback, never force the backend back into traffic just to "restore capacity." Keep the host out of the pool, verify the previous version, and investigate permissions, artifacts, DB/schema, and networking before proceeding.

## 13. Hands-On Exercises

**Exercise 1 — Predict the batches.** With 8 hosts in `app_servers`, predict the batch sequence for `serial: 1`, `serial: 2`, `serial: "25%"`, and `serial: [1, 2, "100%"]`. Explain why `serial` is not equivalent to `forks`.

**Exercise 2 — Test slow readiness.** On staging, configure the service so `/ready` returns `503` for the first 15 seconds after restart, then `200`. Run `rolling.yml` and observe `until`/`retries`/`delay`. Ensure Ansible advances to the next batch only once the endpoint is ready.

**Exercise 3 — Intentionally deploy a broken release.** Use a mock artifact that fails `/ready` while the previous release works. Verify `rescue` reverts the symlink, restarts, re-checks the old release, and calls `fail` so the next batch does not start.

**Exercise 4 — Integrate with a real LB.** In a lab environment, use a real LB API/module to drain a backend, wait for active connections to finish, update the app, verify readiness from the controller, and rejoin the backend. Observe backend states at every step.

**Exercise 5 — Capacity calculation.** A cluster has 6 hosts, each safely handling 200 req/s, with peak load 850 req/s. If 1 host must remain reserved for an independent failure, compare `serial: 1` against `serial: 2` using the formula in Section 3 and pick the safe option.

### Self-Assessment Questions

1. Why is `serial: 1` alone not enough to guarantee zero downtime behind a load balancer?
2. If the HTTP port is open yet `/ready` returns `503`, should Ansible move to the next host? Why or why not?
3. Why does a successful `rescue` block sometimes need a trailing `fail` task in rolling deployments?
4. What is the difference between checking readiness at `127.0.0.1` versus from the LB/controller?
5. Why is `run_once` inside a `serial` play unsuitable for a one-time database migration?
6. What is a major limitation of `--check --diff` when testing playbooks with service restarts and health checks?

## 14. Operational Principles to Remember

A reliable rolling deployment needs a clear control loop: **choose a safe batch size → drain traffic → deploy one batch → restart at the right time → verify readiness → rejoin and observe → only then update the next batch**. Ansible `serial` handles batching; `uri`, `wait_for`, and `until` provide verification gates; `block`/`rescue` handles recovery; and `any_errors_fatal` halts rollouts on failure. Infrastructure safeguards such as capacity margins, schema compatibility, verified artifacts, and load balancer APIs must be engineered alongside the core playbook.

### Official References

- [Ansible: Controlling playbook execution — `serial`, `throttle`, and execution strategies](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible: Continuous Delivery and Rolling Upgrades — example with LB integration](https://docs.ansible.com/projects/ansible/latest/playbook_guide/guide_rolling_upgrade.html)
- [Ansible: `ansible.builtin.uri` — HTTP checks and response status](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html)
- [Ansible: `ansible.builtin.wait_for` — waiting for ports/connections](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_module.html)
- [Ansible: Error handling — `any_errors_fatal` and `max_fail_percentage`](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible: Blocks — error handling with `rescue` and `always`](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html)
- [Ansible: Handlers — execution timing and `flush_handlers`](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible: `ansible.builtin.stat` — inspecting symlinks and `lnk_source`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
