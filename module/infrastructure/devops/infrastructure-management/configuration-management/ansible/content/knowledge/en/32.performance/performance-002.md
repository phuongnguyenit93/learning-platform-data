# Tuning `forks`, `serial`, and `throttle` for Real-World Load

## 1. Performance Optimization Does Not Mean Running as Many Hosts as Possible

Ansible orchestrates multiple machines from a **control node** (the machine running the Ansible command or execution environment). As an inventory grows from a few machines to hundreds, playbook execution time can stretch due to SSH/WinRM connections, fact gathering, file transfers, module execution, waiting for services to start, or external API calls. A common reflex is to crank `forks` very high for maximum parallelism. Yet doing so can spike CPU/RAM on the controller, saturate the network, overload target hosts, strain load balancers, or hit cloud API limits—making the entire run slower or causing failures.

Conversely, setting `serial: 1` on a read-only configuration check across hundreds of hosts can needlessly drag out the process. For each workload type, you need to decide the **maximum parallelism**, **batch size**, and **individually throttled tasks**.

Ansible provides three core orchestration controls:

- **`forks`**: limits how many worker processes Ansible uses to execute tasks across hosts in a run.
- **`serial`**: splits a play's host target set into **batches**; the play completes on one batch before starting the next.
- **`throttle`**: limits concurrent task instances at the **task or block** level, commonly used for heavy operations or rate-limited APIs.

In the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module, this lesson applies inventory, playbooks, modules, roles/collections, Jinja2 variables, Ansible Vault, pre-run checks, and consistent multi-host operations to choose concurrency based on **metrics**, not guesswork.

After this lesson, you will be able to:

1. Accurately distinguish `forks`, `serial`, and `throttle` from `linear`/`free` strategies and `--limit`.
2. Calculate the effective concurrency upper bound for a task and predict batch boundaries.
3. Measure execution time, controller CPU/RAM, managed node load, connection errors, HTTP 429s, latency, and service error rates.
4. Design repeatable experiments comparing concurrency levels.
5. Write example playbooks demonstrating read-only checks, rolling updates, and per-task rate limiting with `throttle`.
6. Choose safe settings for scenarios involving cloud APIs, loaded services, network devices, or multiple concurrent pipelines.

> **Principle:** The goal is to **reduce completion time while meeting error, availability, security, and system-limit thresholds**, not to drive CPU charts to 100%.

## 2. Orchestration Model: Which Limit Takes Effect First?

For a play using the default `linear` strategy and a regular task, the maximum number of hosts concurrently executing that task is typically bounded by:

```text
concurrency_task <= min(
    active hosts remaining in current batch,
    forks,
    task/block throttle if set
)
```

This is a **theoretical upper bound**, not a promise that that many hosts will always run simultaneously. If only two hosts are ready, some SSH connections are slow, a task runs conditionally, or an external API blocks, actual concurrency will be lower. If `throttle` is unset, omit it from the calculation.

Example with an inventory of 12 web hosts:

| `forks` | `serial` | `throttle` on target task | Max Task Concurrency | Meaning |
| ---: | ---: | ---: | ---: | --- |
| 5 | Unset | Unset | 5 | Default controller limit when not overridden |
| 12 | Unset | Unset | 12 | All hosts can execute a task concurrently |
| 12 | 3 | Unset | 3 | Only 3 hosts are in the batch |
| 12 | 3 | 2 | 2 | Specific task capped from 3 down to 2 |
| 4 | 8 | 2 | 2 | Specific task capped at 2 even though batch has 8 hosts |
| 4 | 8 | 10 | 4 | `throttle: 10` cannot exceed `forks: 4` |
| 20 | 1 | 1 | 1 | `serial: 1` governs; `throttle: 1` reduces nothing further |

In a multi-play playbook, `serial` only applies to the **play where it is declared**. `forks` is configured for the `ansible-playbook` process; if an organization runs **multiple Controller/CI jobs concurrently**, each job may spawn its own workers. Do not treat the formula above as an infrastructure-wide global cap.

### Visualizing with 8 Hosts

```mermaid
flowchart TD
    A["Inventory: 8 hosts"] --> B["forks = 6: up to 6 workers"]
    B --> C["serial = 2: 2 hosts per batch"]
    C --> D["Normal task: up to 2 hosts run concurrently"]
    C --> E["Task with throttle = 1: only 1 host runs this task"]
    D --> F["Complete batch tasks"]
    E --> F
    F --> G["Start next batch"]
```

You must distinguish **workers concurrently executing a task** from **hosts impacted by an initiated operation**. If a task quickly issues a restart command and returns before the service is Ready, `throttle: 1` only serializes when the restart command is called; it **does not guarantee only one machine is out of service** during the restart window.

## 3. `forks`: Tuning Controller Parallelism Capacity

### 3.1. Configuring `forks`

The default `forks` in `ansible-core` is **5**, unless overridden by configuration. It can be set in `ansible.cfg`:

```ini
[defaults]
forks = 10
```

Or applied for a single run:

```bash
ansible-playbook -i inventories/staging/hosts.yml -f 10 playbooks/verify.yml

# Equivalent form:
ansible-playbook -i inventories/staging/hosts.yml --forks 10 playbooks/verify.yml
```

The `ANSIBLE_FORKS` environment variable can also set the limit. When verifying results, inspect the **effective configuration**, not just a single `ansible.cfg` file:

```bash
ansible --version
ansible-config dump --only-changed
ansible-config dump | grep DEFAULT_FORKS
```

The `grep` command in the example is for Linux/macOS shells; on Windows use an equivalent filter. When `-f` is passed, the CLI option can override the config file value. Always record the exact command in measurement reports so subsequent runs compare under identical conditions.

### 3.2. What Can Increasing `forks` Improve?

If a playbook executes independent tasks across many hosts and **most time is spent waiting on network/SSH or target-host processing**, the controller can handle more hosts while others are waiting. In that case, raising `forks` from 5 to 10 or 20 can noticeably cut total runtime.

However, gains taper off and hit limits:

- **Controller or EE CPU/RAM**: every worker, callback, plugin, and result-processing step consumes resources.
- **File descriptors/SSH sockets**: opening many SSH sessions or persistent connections increases pressure on the OS and network path.
- **DNS, bastion, SSH gateway**: centralized choke points may limit new connections or concurrent sessions.
- **Managed nodes**: concurrent tasks can contend for CPU, I/O, disk, package managers, or databases.
- **Cloud/API rate limits**: concurrent calls can trigger HTTP 429s, throttling, or prolonged retries.
- **Automation Controller/AWX**: a job with `forks: 20` does not mean the platform permits unlimited concurrent jobs; execution nodes, instances, container cgroups, and queues still impose limits.

Do not set a massive `forks` value simply because an inventory has thousands of hosts. Start moderately, measure saturation, and identify the **true bottleneck** before scaling up.

### 3.3. `forks` Is Not the Thread Count of a Single Module

`forks` controls how Ansible schedules across hosts; it does not speed up **a single task on a single host**. If a command on a target host takes 10 minutes to run, `forks: 50` will not turn it into a 10-second task.

For tasks running on `localhost` or `delegate_to: localhost`, multiple hosts can still cause Ansible to call an API or write files **concurrently on the same controller**. Raising `forks` can cause lock contention, file overwrites, or request bursts against a shared API. In those cases, use `throttle` or design a centralized task.

## 4. `serial`: Controlling Batch Size and Blast Radius

### 4.1. Integer Declaration

`serial` is a **play-level** keyword:

```yaml
---
- name: Roll out in batches of two hosts
  hosts: webservers
  gather_facts: false
  strategy: linear
  serial: 2
  tasks:
    - name: Read state without modifying host
      ansible.builtin.command: /usr/bin/uptime
      changed_when: false
```

Suppose there are 7 hosts in the play; they are divided into 4 batches: 2, 2, 2, 1. Ansible finishes the play's tasks on the first batch before starting the next. With `linear`, hosts within each batch advance **task by task together** (bounded by `forks`).

### 4.2. Percentage or Canary List

```yaml
# Mutually exclusive alternatives—do not declare both at once:
serial: "25%"

# Canary 1 host, then 2 hosts, then the rest.
serial:
  - 1
  - 2
  - "100%"
```

With 20 hosts, `serial: "25%"` maps to roughly 5 hosts per batch. The final batch gets the remainder. Ansible ensures small percentages still include at least 1 host per batch. When using a list, the earlier values govern the initial batches, and the last value continues to apply to subsequent batches while hosts remain.

**Be careful with percentages and varying host counts:** `serial: "25%"` across 4 hosts is only 1 host per batch; the exact same setting across 100 hosts can update 25 hosts at once. In production operations, always calculate the actual host count before approving `serial`.

### 4.3. `serial` Does Not Automatically Mean Traffic Management

In a rolling deployment, `serial: 2` means only two hosts in the batch are updated in the same phase. It **does not automatically**:

- Drain traffic from those two hosts on the load balancer.
- Wait for the application to return `Ready` before restarting other hosts if the playbook lacks health checks.
- Verify the system still has enough capacity when two hosts leave the pool.
- Roll back automatically if the application fails.

`serial` is useful because it creates per-batch boundaries where you can **place health gates and stop policies**. For critical services, pair it with load balancer integration, external verification, and rollback procedures.

### 4.4. `serial` Also Changes Error-Handling Scope

`max_fail_percentage` is evaluated against the **current batch** when a play uses `serial`. For example:

```yaml
- name: Demonstrate per-batch failure threshold
  hosts: webservers
  serial: 10
  max_fail_percentage: 20
  tasks:
    - name: Check service status
      ansible.builtin.command: /usr/bin/uptime
      changed_when: false
```

In a 10-host batch, **2 failed hosts do not exceed 20%**, whereas **3 failed hosts exceed it** and the play can stop according to policy. With a 2-host batch, percentage thresholds behave very differently; reason in concrete host counts.

If a single failed host must halt the entire rollout, you can use `any_errors_fatal: true` on the play. This is not an instantaneous kill switch: Ansible finishes handling the failing task in the current batch before halting remaining batches.

## 5. `throttle`: Limiting Only the Load-Heavy Task

Setting `throttle` on a **task** or **block** helps when most of the playbook can run fast, but one specific operation would overload a target system:

```yaml
---
- name: Throttle only the task querying a shared management service
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Read uptime across machines
      ansible.builtin.command: /usr/bin/uptime
      changed_when: false

    - name: Limit an expensive operation to two concurrent runs
      ansible.builtin.command: /usr/local/bin/approved-maintenance-check
      changed_when: false
      throttle: 2
```

`/usr/local/bin/approved-maintenance-check` is a **hypothetical command** provided by an organization; it cannot run as-is on a host where it is not installed. The key takeaway is that the first task can still use full `forks`, while the second task is capped at 2 hosts concurrently.

### 5.1. Throttling an Entire Block

```yaml
- name: Two load-heavy steps that should share a concurrency cap
  throttle: 2
  block:
    - name: Read metrics before change
      ansible.builtin.command: /usr/local/bin/read-device-state
      changed_when: false

    - name: Verify expected result
      ansible.builtin.command: /usr/local/bin/verify-device-state
      changed_when: false
```

These commands are also illustrative, not built-in OS commands. When tasks call real APIs, use dedicated modules and proper verification conditions.

**Note:** `throttle` caps **concurrently running host-task instances**. It is not a clocked **requests-per-second (QPS)** limiter or centralized queue. If a task loops rapidly over 50 requests, or if 10 jobs run at once, the API may still receive high requests per second.

### 5.2. Tasks with `delegate_to: localhost` Can Still Run Concurrently

Suppose 50 hosts call a centralized management API through a delegated task:

```yaml
- name: Call monitoring API with throttling from controller
  ansible.builtin.uri:
    url: "{{ monitoring_api_url }}/hosts/{{ inventory_hostname | urlencode }}"
    method: GET
    headers:
      Authorization: "Bearer {{ monitoring_api_token }}"
    status_code: [200]
    validate_certs: true
    timeout: 10
  delegate_to: localhost
  become: false
  throttle: 2
  no_log: true
```

`monitoring_api_url` and `monitoring_api_token` must be supplied securely per environment, such as from Vault or a secret manager. This pattern depends on the actual API. `throttle: 2` reduces how many hosts call the API concurrently within **the current play**, even when all requests originate from the controller, yet **does not guarantee** staying below a global system-wide QPS rate.

If the endpoint enforces an account-wide quota or multiple jobs share a quota, add queueing, rate limiting, scheduling, or Controller/CI concurrency policies, and handle HTTP 429/retries per API documentation. Do not treat a single task's `delay` as a global rate limiter.

### 5.3. Setting `throttle` Higher Than Other Limits Does Not Increase Concurrency

Suppose `forks: 5` and `serial: 2`. Setting `throttle: 10` still lets the task run on at most **2 hosts** because the batch only contains two hosts. If `serial: 10` and `forks: 5`, setting `throttle: 3` reduces it to 3. Knowing this tells you what to tune first: do not waste time adjusting `throttle` if `serial` is already a tighter bottleneck.

## 6. `linear`, `free`, `run_once`, and `async` Can Change Outcomes

### 6.1. `linear` vs. `free` Strategies

`linear` is the default strategy: within a batch, Ansible waits for selected hosts to finish the **current task** before moving to the next task. This is intuitive when synchronous checkpoints are needed.

`free` lets a host finish a task and **move ahead** without waiting for slower hosts on that same task. For example, a mixed group of hosts with widely varying SSH or task latencies:

```yaml
- name: Collect independent data
  hosts: webservers
  gather_facts: false
  strategy: free
  tasks:
    - name: Read uptime
      ansible.builtin.command: /usr/bin/uptime
      changed_when: false
```

`free` still respects batches defined by `serial`, but changes how hosts advance through tasks. It helps when tasks are independent and slow hosts should not hold back fast ones at every step. Conversely, **do not pick `free` just to speed up a rolling deployment that requires synchronized safety gates across hosts**.

### 6.2. `run_once` with `serial` Is Not Once Per Entire Campaign

`run_once: true` runs once **per batch** when `serial` is set. Therefore:

```yaml
- name: Unsafe example for a one-time migration
  hosts: webservers
  serial: 2
  tasks:
    - name: Migration that may re-run on every batch
      ansible.builtin.command: /opt/app/migrate-once
      run_once: true
```

The snippet above is a **bad example illustrating a bug**—do not run it in production. For a migration or shared setup that must happen only once, put it in a **separate play targeting an appropriate host/runner**, outside the batched play. You can write conditionals targeting only the very first host of the play per documentation, but a separate play is usually easier to review and audit.

### 6.3. `async` Can Spawn Background Work Outside Normal Wait Loops

With `async` and `poll: 0`, Ansible can launch a background task and move on **without waiting for it to finish**. In that case, `throttle` only caps how many tasks are launched at orchestration dispatch time—**it does not automatically limit how many already-started background processes continue running**.

This is risky for package manager operations, restarts, or tasks needing exclusive locks. If using `async`, implement proper status polling and safety gates before starting the next batch. With `poll > 0`, Ansible still waits for the async task according to the polling interval. Do not combine these options without understanding the full task lifecycle.

## 7. Tuning Based on Real Load: What to Measure

Optimization starts with a **baseline** in a reproducible environment, not by tweaking YAML. A useful measurement captures both performance and safety:

| Location | Metrics to Collect | Limit Signals |
| --- | --- | --- |
| Ansible controller/EE | Wall-clock time, CPU %, peak memory, workers/processes, file descriptors, context switches | Near-saturated CPU, low RAM, OOM, socket open errors |
| SSH/bastion/network | Connection establishment time, retries, timeouts, concurrent sessions, bandwidth | SSH timeouts, slow banner exchange, overloaded gateway |
| Managed nodes | CPU, load average, memory, I/O wait, disk latency, service restarts | Tasks slowing down the app or hitting package locks |
| Load balancer/application | Healthy backends, error rate, p95/p99 latency, queue depth, RPS | Lost capacity, HTTP 5xx, rising latency |
| Shared cloud/APIs | Requests/s, throttling/429s, 5xx, retry counts, API latency, remaining quota | Rate limits, prolonged backoff, dropped requests |
| AWX/Automation Controller | Queued/running jobs, execution node CPU/RAM, job duration, artifact growth | Growing queue, under-resourced execution nodes |
| Playbook | High wall-time tasks, changed count, failed/unreachable hosts, retries | Higher concurrency fails to speed up slowest task |

Measuring **total duration** alone is insufficient. Suppose config A finishes in 120 seconds but spikes HTTP 5xx errors to 4%; config B takes 150 seconds with zero service impact. If production SLOs allow only a tiny error rate, B may be the right choice.

### 7.1. Measuring Total Time and Per-Task Time

On Linux/macOS, you can measure wall-clock time with `time`:

```bash
time ansible-playbook -i inventories/staging/hosts.yml \
  -f 5 playbooks/verify.yml
```

If the `ansible.posix` collection and `ansible.posix.profile_tasks` callback are available, you can enable the profiler:

```bash
ansible-galaxy collection list ansible.posix
ansible-doc -t callback ansible.posix.profile_tasks

# Enable the callback for a measurement run on an authorized runner.
ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks \
  ansible-playbook -i inventories/staging/hosts.yml \
  -f 10 playbooks/verify.yml
```

`profile_tasks` displays per-task timings and summarizes the slowest tasks; it **does not automatically prove** whether an issue is CPU, SSH, or API bound. Combine it with external system metrics. The `ansible.posix` collection is not included in `ansible-core` by default; install the right version if needed.

To inspect SSH, inventory plugins, and APIs, use logs or metrics from the corresponding management systems. **Do not enable high debug/verbosity alongside production credentials**: verbose logs can expose hostnames, variables, or secret data.

### 7.2. Keeping Conditions Constant When Comparing

Each measurement run should hold constant:

- **Same inventory and host count**: since `--limit` changes available concurrency.
- **Same playbook, roles, collections, and Ansible/EE versions**: do not change code and `forks` at the same time.
- **Same amount of work**: comparing a first run against an idempotent no-change run leads to false conclusions.
- **Same network, bastion, API quota, and target machine specs**: cloud region, network path, and cluster matter.
- **Equivalent load window**: measuring during off-peak vs. peak application traffic tests two different conditions.
- **Same caching state**: SSH `ControlPersist`, fact caching, and dynamic inventory caching can make later runs faster.

If exact parity is impossible, document the differences in the report and do not attribute improvements to a single parameter.

## 8. Experimental Method: Step Up Gradually, Record Metrics, Set Stop Thresholds

Suppose a team must run read-only checks across 100 Linux hosts with pinned `ansible-core` and EE versions. The goal is to shorten runtime without triggering SSH timeouts or running the controller out of RAM.

**Recommended process:**

1. **Inventory check:** verify `--list-hosts`, SSH gateway, host groups, and task workload; avoid production peak hours unless approved.
2. **Baseline:** run with `forks: 5`, no `serial`, no `throttle`, collecting several samples under similar conditions.
3. **Step up gradually:** try `forks: 10`, `20`, and possibly `40` in lab if controller/hosts/APIs have headroom; do not change `strategy` simultaneously.
4. **Record duration, p95 latency, and errors:** monitor controller, managed hosts, SSH gateway, APIs, and the application.
5. **Identify diminishing returns or rising risk:** stop raising `forks` when runtime stops improving meaningfully, errors increase, or defined thresholds are breached.
6. **Segment tasks:** if only one task/API causes load, keep `forks` reasonably high for the rest and apply `throttle` specifically there.
7. **Choose `serial` for availability:** apply small batches only for risky state-changing tasks or systems requiring per-wave verification gates.
8. **Re-run to confirm:** take multiple samples, collect median/p95, and compare before/after under controlled conditions.

### Example Hypothetical Benchmark Table

The numbers below are **fabricated to illustrate the method**, not real Ansible benchmarks:

| `forks` | Total Time (s) | Peak Controller CPU | SSH/API Errors | Notes |
| ---: | ---: | ---: | ---: | --- |
| 5 | 260 | 32% | 0 | Baseline |
| 10 | 170 | 54% | 0 | Clear speedup |
| 20 | 141 | 82% | 2 | Errors begin appearing |
| 40 | 162 | 97% | 7 | Raising forks degraded outcome |

If the goal requires **0 errors**, `forks: 10` is a much better candidate to carry forward than `20` or `40`, even though the hypothetical timing at 20 was faster. Depending on policy, also include latency, RAM, and managed service error-rate thresholds. Never pick production settings from a single run.

## 9. Estimating Batch Size Under Load

For rolling deployments, `serial` must first be based on **remaining serving capacity**, not Ansible controller CPU headroom.

A simple estimation formula:

```text
(N - B - F) * C >= L

N = healthy backends before deployment
B = max backends allowed out of the pool in one batch
F = spare backends reserved for another failure (if policy requires)
C = estimated safe capacity per backend
L = peak load to serve
```

For example, an 8-backend cluster where each backend **safely** handles 200 req/s, peak load is 1,000 req/s, and 1 spare backend is reserved for failures:

- With `B=2`: `(8-2-1)*200 = 1,000` req/s remaining, **barely enough** in the simplified model.
- With `B=3`: `(8-3-1)*200 = 800` req/s remaining, **insufficient**.
- With `B=1`: `(8-1-1)*200 = 1,200` req/s remaining, leaving a healthier margin.

This is only a **preliminary model**; it ignores uneven load distribution, cache warm-up, graceful shutdown, session affinity, latency spikes, database limits, or shared dependencies. Before choosing `serial` in production, rely on real capacity testing and monitoring. Even when `B=2` satisfies the formula, restarting two hosts together can still cause an error window if the load balancer has not drained them or health gates are incomplete.

**Note:** `throttle: 1` on a restart task inside a batch of 2 does not prevent both hosts from experiencing downtime together; the restart task may return before the application reaches readiness. If only **one backend may be impacted at a time**, use `serial: 1` with drain -> change -> readiness -> rejoin steps in the same play.

## 10. Lab 1: Measuring `forks` and `throttle` with Read-Only Tasks

This lab is relatively safe when run on Linux hosts you control. Create these sample files **in your own practice project**; this lesson does not execute them.

### 10.1. Sample Inventory

`inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    webservers:
      hosts:
        stage-web-01:
          ansible_host: 192.0.2.11
        stage-web-02:
          ansible_host: 192.0.2.12
        stage-web-03:
          ansible_host: 192.0.2.13
        stage-web-04:
          ansible_host: 192.0.2.14
        stage-web-05:
          ansible_host: 192.0.2.15
        stage-web-06:
          ansible_host: 192.0.2.16
        stage-web-07:
          ansible_host: 192.0.2.17
        stage-web-08:
          ansible_host: 192.0.2.18
```

The `192.0.2.0/24` IPs are documentation-only; replace them with real lab IPs/DNS names. Ensure SSH credentials and host keys are securely configured; never run example commands as load tests against unauthorized systems.

### 10.2. Read-Only Measurement Playbook

`playbooks/verify.yml`:

```yaml
---
- name: Lab to observe concurrent tasks
  hosts: webservers
  gather_facts: false
  strategy: linear
  tasks:
    - name: Check uptime across all hosts
      ansible.builtin.command: /usr/bin/uptime
      register: uptime_result
      changed_when: false

    - name: Check uptime on at most 2 hosts concurrently
      ansible.builtin.command: /usr/bin/uptime
      register: throttled_uptime
      changed_when: false
      throttle: 2

    - name: Evaluate results without printing the entire environment
      ansible.builtin.assert:
        that:
          - uptime_result.rc == 0
          - throttled_uptime.rc == 0
```

Here the same read-only command is used to teach **orchestration behavior**. Because `uptime` runs very fast, total runtime differences may be hard to observe and dominated by SSH overhead; meaningful performance measurement requires a **valid** test workload with measurable task duration, or callback timing to view per-task timings.

Comparison commands:

```bash
# Check inventory and syntax first.
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify.yml --syntax-check

# Keep inventory, code, and environment constant; vary only forks.
time ansible-playbook -i inventories/staging/hosts.yml \
  -f 2 playbooks/verify.yml
time ansible-playbook -i inventories/staging/hosts.yml \
  -f 5 playbooks/verify.yml
time ansible-playbook -i inventories/staging/hosts.yml \
  -f 8 playbooks/verify.yml
```

On the first task, `forks: 8` can process up to 8 hosts at once. On the second task, despite `forks: 8`, `throttle: 2` allows at most 2 hosts to run the task concurrently. With `forks: 2`, `throttle: 2` does not lower the limit any further.

To observe batching clearly, add `serial: 2` at the play level and re-run. Then in both tasks each batch has at most 2 hosts, so `throttle: 2` has no additional effect. Try `serial: 4`, `forks: 8`, and `throttle: 2` to observe all three limits interacting.

## 11. Lab 2: Rolling Update and Health Gate in Small Batches

The example below shows why deployment speed **must be bounded by service availability**, not just controller throughput.

### 11.1. Lab Prerequisites

- `webservers` are staging Linux hosts running `catalog.service` via systemd.
- The application listens on port `8080` and returns HTTP `200` on `/ready` when ready.
- Configuration file `/etc/catalog/catalog.conf` is read by the service on restart.
- Proper backups/rollback, `become` permissions, and pre-change checks are in place.
- When applying to live traffic environments, include a **load balancer drain/rejoin process** and capacity check; the simplified example below **does not implement LB integration itself**.

In your practice project, create `templates/catalog.conf.j2`:

```ini
# Illustrative configuration; use only if the lab app actually reads these keys.
service_name={{ app_name }}
listen_port={{ app_port }}
log_level={{ app_log_level }}
```

This configuration file is only a **hypothetical template** and must be replaced with the real application's valid format. Do not apply it to a production service without verifying the parser and rollback procedure.

`group_vars/webservers.yml`:

```yaml
---
app_name: catalog
app_port: 8080
app_log_level: info
```

### 11.2. Playbook Fully Serializing One Host Before Moving to the Next

`playbooks/rollout.yml`:

```yaml
---
- name: Rolling update with per-host readiness check
  hosts: webservers
  become: true
  gather_facts: false
  strategy: linear
  serial: 1
  any_errors_fatal: true

  pre_tasks:
    - name: Verify configuration values are within valid bounds
      ansible.builtin.assert:
        that:
          - app_name is defined
          - app_port | int >= 1
          - app_port | int <= 65535
          - app_log_level in ['debug', 'info', 'warning', 'error']

    - name: Check application health before making changes
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}/ready"
        method: GET
        status_code: [200]
        timeout: 4
      register: prior_health
      until: prior_health.status | default(0) == 200
      retries: 3
      delay: 2

  tasks:
    - name: Apply configuration from reviewed template
      ansible.builtin.template:
        src: "{{ playbook_dir }}/../templates/catalog.conf.j2"
        dest: /etc/catalog/catalog.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
      notify: Restart catalog

    - name: Execute handlers before readiness check
      ansible.builtin.meta: flush_handlers

    - name: Verify application is Ready after update
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}/ready"
        method: GET
        status_code: [200]
        timeout: 4
      register: readiness
      until: readiness.status | default(0) == 200
      retries: 12
      delay: 5

    - name: Log non-sensitive result
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} passed readiness; moving to next host after completion"

  handlers:
    - name: Restart catalog
      ansible.builtin.systemd_service:
        name: catalog.service
        state: restarted
```

With `serial: 1`, the next host **does not enter a batch** until the previous host's tasks finish. `meta: flush_handlers` forces the restart to run **before** the readiness check; without flushing, the handler could run late, causing the check to test the old state. A host failing readiness fails the task, and `any_errors_fatal: true` halts subsequent batches.

**Explicit limitations:** this sample does not drain the host from an LB, does not auto-rollback on error, does not guarantee zero dropped traffic, and does not verify status from an external network path. Production deployments must add drain -> wait for in-flight connections -> update -> readiness -> rejoin -> verify LB healthy, plus a rollback runbook. `backup: true` on `template` only keeps a copy of the previous config file; it does not roll back the systemd service.

### 11.3. Testing Increasing `serial` from 1 to 2

Once you have capacity metrics and a staging setup, you can test `serial: 2`. However:

- Both hosts in the batch may update the template simultaneously.
- The restart handler may be invoked nearly simultaneously if `forks >= 2`.
- Setting `throttle: 1` on the handler only serializes the **restart command**, not waiting for the first host to reach readiness before restarting the second host.
- With `strategy: linear`, the readiness check after `flush_handlers` runs at the batch level; Ansible does not build an automatic "mini-serial inside a batch" to prevent overlapping downtime.

If **each host must finish restarting and passing readiness before starting another**, keep `serial: 1` for the risky play. You can place a **read-only preflight** play beforehand with higher `forks` to shorten validation time without increasing the blast radius of the rollout.

## 12. Optimization Beyond Just Three Numbers

A task that does not use facts yet keeps `gather_facts: true` can waste significant time and open extra connections across hundreds of hosts. Evaluate the following optimizations **after measuring**:

### 12.1. Gather Only the Facts You Need

```yaml
- name: No facts needed for independent checks
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Run read-only command
      ansible.builtin.command: /usr/bin/uptime
      changed_when: false
```

If a task relies on `ansible_facts`, do not disable gathering and assume variables will still exist. Consider `gather_subset`, targeted `setup`, or properly managed fact caching; caches can go stale, so critical decisions require TTLs and invalidation rules.

### 12.2. Reducing SSH Overhead Where Appropriate

SSH connections can be tuned with `ControlPersist` and `pipelining` if the connection plugin, privilege escalation, and security policy allow:

```ini
[ssh_connection]
pipelining = True
```

Per documentation, pipelining can reduce module/transfer round-trips over SSH, though it can conflict with certain `sudo/become` setups such as `requiretty`. Test in staging first, and never disable host key checking or relax permissions arbitrarily just for speed.

### 12.3. Avoiding Unnecessary Changes

Use idempotent modules like `template`, `copy`, and `package`, and configure `changed_when` accurately for read-only commands. If every run restarts services or reinstalls packages, the bottleneck is not necessarily `forks`. Track `changed` frequency and reboot/restart counts separately to find the cause.

### 12.4. Splitting Work with Different Load Profiles

A single pipeline can separate stages:

1. **Preflight inventory/facts/read-only checks:** relatively high `forks`, usually no `serial` needed.
2. **Shared API operations:** apply per-task `throttle`; if account-wide quotas apply, add external rate limiting/queueing.
3. **Rolling deployment:** small `serial` matching availability budget; health gates, drain/rejoin, rollback.
4. **Final verification:** higher `forks` to read status quickly if non-intrusive to services.

This is usually far more effective than forcing `serial: 1` over harmless check steps or forcing `forks: 100` over risky changes.

## 13. Specific Scenarios and Initial Choices

| Scenario | Initial Tuning Suggestion | Decision Metrics |
| --- | --- | --- |
| Read-only checks across many Linux hosts | Start with moderate `forks` and step up; omit `serial` unless needed | Total time, SSH errors, controller CPU/RAM |
| Rolling web update behind an LB | `serial: 1` or small batch per capacity; `linear`; health gate | Healthy backends, p95 latency, HTTP 5xx, rollback |
| Rate-limited cloud API (req/s) | Higher `forks` for other tasks, low `throttle` on API task, retry/backoff | HTTP 429s, API quota, retry count, request latency |
| Network devices with weak control planes | Small batches and restrict heavy commands, sensible timeouts | CLI/NETCONF/API latency, device CPU, connection failures |
| Large file transfers to hundreds of hosts | Monitor bandwidth/disk I/O; step up `forks` and cap transfers if needed | NIC throughput, I/O wait, queue depth |
| Multiple concurrent AWX jobs | Balance total concurrency across jobs and execution node capacity | Running/queued jobs, EE CPU/RAM, aggregate API rate limits |
| Run-once database migration | Separate play, dedicated permissions; do not rely on `run_once` inside `serial` | Locks, schema compatibility, migration duration |
| Delegated task writing to a shared file | `throttle: 1` or redesign as a single aggregated action | Race conditions, file corruption, audit trail |

Exact numbers must come from **benchmarks and your organization's operational policies**, not rigid universal rules.

## 14. Common Misconceptions That Cause Failures

| Misconception | Reality | Fix |
| --- | --- | --- |
| "`forks: 50` safely restarts 50 hosts at once" | `forks` has no health gate or capacity awareness | Use `serial`, health checks, and LB checks |
| "`serial: 10` means at most 10 workers" | If `forks: 5`, at most 5 host-task workers run concurrently | Check `min(forks, batch size)` |
| "`throttle: 20` speeds things up even if forks is 5" | `throttle` only **lowers** the cap; it cannot exceed `forks` or batch size | Raise `forks` only if needed and measured |
| "`throttle: 1` guarantees only 1 service is down" | Restart task can return before Ready; background work may continue | Use `serial: 1` + health gate or tighter orchestration |
| "`serial: 25%` is always just a few hosts" | Host count depends on play scale; on 100 hosts it is 25 hosts | Check `--list-hosts` and calculate actual batches |
| "`run_once` runs once across the whole playbook" | With `serial`, it can run once **per batch** | Move global tasks into a separate play |
| "`delegate_to: localhost` automatically serializes" | Multiple hosts can still hit the controller/API across forks | Use `throttle`/locks/queues |
| "`--limit` is a credential security boundary" | It only filters which hosts Ansible targets; credentials keep their scope | Enforce separate IAM/RBAC/SSH permissions |
| "`async: ... poll: 0` obeys throttle until background work finishes" | Throttle does not govern the full lifetime of background jobs | Add polling/gating and real job limits |
| "`--check --diff` proves a config is safe" | Check mode varies by module and skips full side effects | Test on real staging, run health checks, keep rollback |
| "One benchmark run is enough" | Cache, network/host load, and job schedules skew single runs | Repeat runs, report median/p95, record conditions |
| "Raising forks when slow always helps" | Controller, SSH gateway, or API may saturate and slow down further | Monitor metrics, lower forks, or isolate tasks |

### Connection Errors Rising as `forks` Increases

If you see `UNREACHABLE`, SSH timeouts, or handshake errors when raising forks from 10 to 40:

1. Record the host group and `ansible.cfg`, ensuring identical inventory and network paths.
2. Check controller CPU/RAM/file descriptors, EE cgroup limits, and bastion/SSH gateway pressure.
3. Inspect connections/sec, DNS, SSH `ControlPersist`, target-side limits, and network rate limits.
4. Lower `forks` and re-measure; do not work around it by raising `timeout` indefinitely.
5. At large scale, consider splitting inventories/batches and capping concurrent jobs.

### HTTP 429 or API Throttling

If cloud/API modules start returning 429s:

1. Identify whether the quota applies per **account, token, region, endpoint, or entire organization**.
2. Reduce concurrency on the task via `throttle` and across concurrent jobs sharing the credential/quota.
3. Use provider-recommended retry/backoff, honoring `Retry-After` where supported.
4. Avoid "retry storms" where all workers retry in lockstep; add jitter where supported.
5. Track success rate and completion time **including retries**, not just initial request latency.

## 15. Safety Checklist Before Changing Production Settings

Sample pre-flight checks before raising `forks` or `serial`:

```bash
# Confirm effective configuration and versions.
ansible --version
ansible-config dump --only-changed

# Inspect real target hosts and groups.
ansible-inventory -i inventories/production/hosts.yml --graph
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/rollout.yml --list-hosts

# Validate playbook structure.
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/rollout.yml --syntax-check

# Where modules support it, preview changes on an authorized canary host.
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/rollout.yml --limit prod-web-canary --check --diff
```

These are **example commands**; your organization's real production inventory, canary name, and playbook must exist to run them. `--check --diff` does not guarantee modules accurately simulate restarts, health gates, or API changes. Diffs can expose secrets; disable diff on sensitive tasks and restrict log access appropriately.

Before approving concurrency changes:

- Record baseline, monitored metrics, and error/capacity thresholds.
- Verify hostnames, groups, `--limit`, credentials, job concurrency, and change window.
- Review tasks using `delegate_to`, `async`, `run_once`, handlers, and migrations.
- Define the maximum number of backends allowed out of the pool and the drain/rejoin mechanism.
- Ensure the playbook aborts rollout on health-check failure, with rollback steps and clear ownership.
- Change **only one parameter per experiment** for causal comparison, saving before/after metrics.

Do not raise production `forks` just because controller CPU has spare capacity if cloud APIs, SSH gateways, or target services are already at their limits.

## 16. Hands-On Exercises

### Exercise 1 — Calculate Per-Task Concurrency Limits

Given 20 hosts, `forks: 8`, `serial: 5`, and a task with `throttle: 2`, determine: (a) how many hosts are in a batch, (b) max concurrent hosts for a normal task, and (c) max concurrent hosts for the throttled task. Next, change `forks: 3` and explain why a batch of 5 does not mean 5 concurrent workers.

### Exercise 2 — Compare Three `forks` Levels in the Lab

Using `verify.yml` from Section 10 across 8 authorized lab hosts, run with `-f 2`, `-f 5`, and `-f 8`. Record wall time and a controller CPU metric. Do not declare an optimal value from a single run.

### Exercise 3 — Prove `throttle` Does Not Raise `forks`

With `forks: 3` and no `serial`, test `throttle: 2` and then `throttle: 10` on a read-only task. Predict max concurrency and compare timings. Explain why `throttle: 10` does not run the task on 10 hosts concurrently.

### Exercise 4 — Size Batches by Capacity

A cluster has 10 backends, each with safe capacity 150 req/s, peak load 1,000 req/s, and 1 spare backend required. Using `(N-B-F)*C >= L`, find the largest batch size satisfying the preliminary model. Then list at least three reasons why real health checks and load testing are still required.

### Exercise 5 — Analyze a `run_once` Bug with `serial`

Given a play with `serial: 3` across 9 hosts and a migration task with `run_once: true`, how many times could the migration task run? Redesign it into a separate play before the rolling play and explain how to verify migration completion.

### Exercise 6 — Prevent "Restart Faster Than Readiness"

Suppose `serial: 2`, a handler with `throttle: 1` restarts a service in 1 second, yet the app takes 30 seconds to become Ready. Explain why two backends can still be unready at the same time. Fix the playbook or orchestration so each backend passes readiness before moving to the next host.

### Exercise 7 — Optimize Within an SLO Threshold

Using the hypothetical benchmark table in Section 8, choose a `forks` level when **0 SSH/API errors** is mandatory. If policy is relaxed to allow a small error count while strictly requiring zero increase in application error rate, what additional metrics must be measured before choosing?

### Self-Assessment Questions

1. How do `forks`, `serial`, and `throttle` differ in **scope of effect**?
2. If `forks: 20` and `serial: 1`, does raising `forks` to 40 increase the number of hosts in a batch?
3. Why is job-level concurrency limiting in AWX/CI needed alongside `throttle` in a playbook?
4. What slow-host problem does `strategy: free` solve, and when should it not be used?
5. Why is measuring total duration without errors or latency insufficient?
6. When a `delegate_to: localhost` task calls the same API, is it serialized by default?
7. Why does `serial` aid rolling deployments without automatically guaranteeing zero downtime?
8. Why is staging testing still required even after `--check --diff`?
9. What signals indicate you should lower `forks` versus adding `throttle` to a single task?
10. Why is pinning images/collections and inventory critical when benchmarking?

## 17. Operational Conclusion

These three parameters serve **three distinct purposes**: `forks` governs controller parallelism capacity, `serial` governs per-wave host batch size, and `throttle` caps concurrency for a specific task or block. Use the upper-bound formula to predict behavior, but always verify with wall time, CPU/RAM, network/API errors, application serving capacity, and real-environment metrics.

An effective workflow typically **raises concurrency for independent checks**, **throttles expensive APIs or operations** at the exact task, and **uses small batches with readiness gates** for availability-impacting changes. The ultimate goal is not the highest worker count, but **fast, accurate, stable, and recoverable execution** across many machines.

### Official Documentation References

- [Ansible — Controlling playbook execution: strategies, forks, serial, throttle, and run_once](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Configuration Settings: DEFAULT_FORKS and CALLBACKS_ENABLED](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — Playbook Keywords: serial, throttle, strategy](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Error handling: any_errors_fatal, max_fail_percentage](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Delegation, concurrency, and run_once](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Asynchronous actions and polling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_async.html)
- [Ansible — SSH connection and pipelining](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html)
- [Ansible — `ansible.posix.profile_tasks` callback](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/profile_tasks_callback.html)
- [Ansible — Validating tasks with check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Handlers and flush_handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
