# Measuring Task Timing and Identifying Bottlenecks Before Optimizing Ansible

When an Ansible playbook takes 20 minutes to configure 100 machines, the common reaction is to increase `forks`, disable `gather_facts`, or run more tasks in parallel. However, without measurement first, these changes might not make things faster and could even overload SSH, restart services simultaneously, or skip critical validation steps. **Ansible performance optimization must start from evidence about execution time and bottlenecks**, not from a checklist of configuration tips.

This lesson belongs to the **Performance** chapter in the module on mastering infrastructure configuration automation with Ansible. Skills around inventory, connections, playbooks, modules, Jinja2 variables, roles/collections, Vault, and pre-run checks are placed in a measurement context: **which stage needs optimization, under what conditions, and whether multi-host configuration consistency is still guaranteed**.

## 1. Learning Objectives

After this lesson, you can:

- Define practical performance metrics: **wall-clock time**, task duration, per-phase duration, hosts processed, throughput, and error rate.
- Enable and read output from the `ansible.posix.profile_tasks` and `ansible.posix.timer` callbacks; understand the meaning and limits of the measurements.
- Design a repeatable benchmark: fix the inventory, Git revision, Execution Environment, host state, concurrency, and network conditions.
- Distinguish bottlenecks caused by **controller/EE**, **inventory and facts**, **connections**, **tasks/modules**, **file transfers**, **external APIs**, and **orchestration mechanisms**.
- Formulate testable hypotheses, change **one factor at a time**, compare before and after, and verify that correctness/idempotency is preserved.
- Recognize why `forks`, `serial`, `strategy`, `pipelining`, fact caching, handlers, and async execution only help in specific situations.

## 2. "Slow Playbook" Can Mean Many Things

An Ansible job can spend time across multiple stages:

~~~text
Run request / CI / AWX Controller
                 |
                 v
     Waiting for job slot allocation
                 |
                 v
      Project sync / EE image pull
                 |
                 v
     Inventory and input variables
                 |
                 v
      SSH/WinRM/API connection
                 |
                 v
         Gathering facts
                 |
                 v
    Tasks: template, package, copy,
      command, uri, service, ...
                 |
                 v
      Handlers and post-checks
                 |
                 v
      Completion + result logging
~~~

If a job in AWX waits for execution capacity or takes a long time pulling an image, optimizing `ansible.builtin.template` will not solve that wait time. If the playbook is already running but an `apt` task takes several minutes to update the package index, increasing `forks` may only cause more machines to hit the mirror at once. Therefore, you must separate the timing layers.

| Question | Data to Collect |
| --- | --- |
| How long from clicking Run until completion? | **End-to-end job latency**, including queue/sync when present |
| How long does Ansible execution itself take? | **Playbook wall-clock time** |
| Which task takes the most waiting time? | Per-task profiling and hosts per task |
| Is one slow host holding back the whole batch? | Per-host results, batch, timeouts, failed/unreachable |
| Is the slowdown on the controller or managed node? | Controller CPU/RAM/I/O, SSH/API, host CPU/disk/locks |
| As host count grows, how does duration scale? | Host count, concurrency, throughput, wall time |
| Does making it faster break functionality? | Post-checks, idempotency, error counts, service impact |

Do not rely solely on the `PLAY RECAP` summary numbers to draw performance conclusions. `PLAY RECAP` mainly summarizes task states per host (`ok`, `changed`, `failed`, etc.), not a complete profiling suite.

## 3. Choosing the Right Metrics Before Optimizing

### 3.1. Total Time (*wall-clock time*)

**Wall-clock time** is the real elapsed time from when a playbook starts until it finishes. It includes connection wait time, tasks, callbacks, orchestration, and result aggregation—not just active CPU execution.

~~~text
wall_time = timestamp_end - timestamp_start
~~~

For workflows through CI/AWX, record separately:

~~~text
job_end_to_end = waiting_time + startup/sync_time
               + execution_time + finalization_time
~~~

This is a **conceptual breakdown**, not a guarantee that every system always logs these exact four fields. On some platforms, phases overlap or are reported with different timestamps/job types. Choose consistent measurement boundaries.

### 3.2. Single-Task Time

A task can take 30 seconds because it executes across 30 hosts and has to wait for the slowest host, even though the command on each machine only runs for 1–2 seconds. Profiling displays timing related to **Ansible-level execution steps**, and does not automatically separate network overhead, Python interpreter startup, module startup, and single-process CPU time.

**Do not mechanically add up task durations or per-host durations** to infer the wall time of a parallel playbook. Many hosts can execute concurrently; `serial`, `strategy`, handlers, and scheduling create different waiting intervals.

### 3.3. Throughput, Error Rate, and Host Count

~~~text
throughput ≈ valid completed hosts / wall_time
~~~

When comparing two runs, you must record the **actual number of hosts processed**, failed/unreachable hosts, and retry/timeout wait times. A playbook that is "faster" because it skipped 20 hosts is not an optimization result.

### 3.4. Cold Run vs. Steady-State Run

Ansible has two very different measurement states:

- **Cold run/first converge:** hosts have not yet reached the desired configuration; packages are installed, files are copied, and services may restart.
- **Steady-state/idempotent run:** hosts already have the right configuration; most tasks return `ok`, with no need to reinstall or restart.

The two measurement types answer different questions. If optimizing **initial configuration rollout**, measure a cold run; if optimizing **periodic state verification/reconciliation**, measure steady-state. Do not compare a cold-run baseline against a steady-state candidate and claim a multi-fold improvement.

## 4. Preparing Repeatable Measurements

A good benchmark needs to control confounding variables:

| Condition | Why It Matters |
| --- | --- |
| Git commit/playbook/roles | Any task change can alter results |
| `ansible-core` and collection versions | Plugins/modules/callbacks may change behavior |
| Execution Environment and Python runtime | Dependencies, image, and controller performance differ |
| Inventory and host count | Changes batches, slowest host, and throughput |
| Connection plugin/SSH/WinRM/PSRP | Handshake, multiplexing, and privilege escalation differ |
| `forks`, `serial`, `strategy`, `throttle` | Determine concurrency and how hosts wait on each other |
| Facts/cache | Warm cache vs. full gathering produce different results |
| Initial host state | First converge differs from idempotent rerun |
| Network/API latency and system load | Variance can exceed small optimizations |
| Verbosity, callbacks, and log sinks | Writing excessive output can create overhead |

**Minimum process:**

1. Lock in the objective, for example: "reduce wall time of the post-check playbook across the same 40 hosts without increasing failed/unreachable."
2. Pin the Git revision, inventory snapshot, EE/collections, concurrency, and host state.
3. Run multiple times, recording timestamps and results for each run; distinguish warm-start and cold-start runs.
4. Pick a representative measure such as the **median** and record variance/failures; do not just pick the fastest run.
5. Observe tasks/phases with a large share of time, hypothesize the root cause, and design one small change.
6. Re-measure under the same conditions, verify functional outcomes, and confirm rollback capability before rolling out broadly.

When testing optimizations that could affect production (such as concurrency), prefer a lab/staging environment with equivalent conditions and increase step by step. Do not benchmark by putting uncontrolled load on critical infrastructure.

## 5. Primary Tools: Ansible Timing Callbacks

### 5.1. `ansible.posix.profile_tasks`

The `ansible.posix.profile_tasks` callback adds per-task timing details and summarizes the most time-consuming tasks. It is very useful for spotting **suspect candidates** before investigating deeper. The plugin belongs to the `ansible.posix` collection and **is not bundled with `ansible-core` alone**; the corresponding collection must be present in the Ansible runtime environment.

~~~bash
# Check installed collections in the controller/EE
ansible-galaxy collection list

# Install in a lab environment if missing
ansible-galaxy collection install ansible.posix

# Inspect the callback and parameters for the installed version
ansible-doc -t callback ansible.posix.profile_tasks
~~~

Reference way to enable via `ansible.cfg`:

~~~ini
[defaults]
callbacks_enabled = ansible.posix.profile_tasks, ansible.posix.timer
~~~

To measure a single run in a POSIX shell without modifying project configuration:

~~~bash
ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks,ansible.posix.timer \
  ansible-playbook -i inventories/lab/hosts.yml playbooks/probe.yml
~~~

`ANSIBLE_CALLBACKS_ENABLED` is the appropriate way to configure callbacks via environment variables for Ansible. If callback output does not appear, verify that `ansible.cfg` is actually being loaded, check the collection version, and check how the runner/EE configures callbacks. Do not modify global production configuration just to enable profiling.

### 5.2. `ansible.posix.timer`

`ansible.posix.timer` adds the **total run duration** to the summary statistics. Use it alongside `profile_tasks` to see both the overall picture and the standout tasks.

~~~bash
ansible-doc -t callback ansible.posix.timer
~~~

Both callbacks above are aggregate/supplementary plugins, so they can work alongside the default stdout callback in suitable CLI environments. However, **AWX/Automation Controller and some runners have their own event-collection/log-display mechanisms**; check the capabilities and callback configuration of your specific environment instead of assuming CLI output looks identical to the UI.

### 5.3. `ansible.posix.profile_roles`

If a playbook is packaged into multiple roles, the `ansible.posix.profile_roles` callback can help observe cost per role on supported versions. Use it to identify which role needs further investigation, then drill back down to task/host level.

~~~bash
ansible-doc -t callback ansible.posix.profile_roles
~~~

Avoid enabling too many callbacks or `-vvv` logging during every benchmark run: output volume, sensitive data exposure, and logging overhead can skew measurement results.

### 5.4. Example Profiling Output and How to Read It

The following numbers are **completely hypothetical**, used to practice analysis, not actual output from a live system:

~~~text
Playbook wall time: 00:04:12

Top tasks (observed durations):
  Gathering Facts                     00:01:28
  Copy application artifact           00:00:56
  Ensure OS packages                  00:00:49
  Verify application readiness        00:00:34
  Render configuration template       00:00:08
~~~

The takeaway is **not** "disable facts right away." Instead, ask:

- Across how many hosts is `Gathering Facts` running, and is there an unusually slow host?
- Do downstream tasks actually use any facts? If so, which subset of facts?
- How many times is the artifact copy transferring data from the controller to hosts? Are size and network the bottleneck?
- Is the package task waiting on a mirror/lock on the target machine or just waiting on connections?
- Is readiness taking 34 seconds because the service actually starts slowly, or because of `retries`/`delay`?

**Analyzing each hypothesis with targeted follow-up measurements** is what lets you pick the right change.

## 6. Lab Example: Measuring a Playbook Before Modifying It

To avoid impacting systems, start with a **read-only** playbook across a group of Linux hosts with working SSH and Python for Ansible, without installing/removing packages or restarting services.

### 6.1. Lab Inventory

~~~yaml
# inventories/lab/hosts.yml
---
all:
  children:
    lab_linux:
      hosts:
        lab01.example.invalid:
          ansible_host: 192.0.2.51
        lab02.example.invalid:
          ansible_host: 192.0.2.52
~~~

The `.invalid` hostnames and `192.0.2.0/24` addresses are for illustration only; replace them with real lab machines and appropriate credentials. If using an SSH user with restricted privileges, the read-only tasks below do not require `become`.

### 6.2. Baseline Measurement Playbook

Create `playbooks/probe.yml`:

~~~yaml
---
- name: Measure basic connection and fact-gathering stages
  hosts: lab_linux
  gather_facts: true
  strategy: linear

  tasks:
    - name: Verify module execution and SSH/Python connectivity
      ansible.builtin.ping:
      changed_when: false

    - name: Read service information on the host
      ansible.builtin.service_facts:

    - name: Confirm service data is a dictionary
      ansible.builtin.assert:
        that:
          - ansible_facts.services is mapping
        fail_msg: "Service facts not available as expected"

    - name: Read metadata of a system file
      ansible.builtin.stat:
        path: /etc/hosts
      register: hosts_file

    - name: Confirm the system file exists
      ansible.builtin.assert:
        that:
          - hosts_file.stat.exists
~~~

Measurement commands:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/probe.yml --syntax-check

ANSIBLE_CALLBACKS_ENABLED=ansible.posix.profile_tasks,ansible.posix.timer \
  ansible-playbook -i inventories/lab/hosts.yml playbooks/probe.yml
~~~

`ansible.builtin.ping` **is not an ICMP ping**; it tests Python module execution on the target and serves as a basic connectivity check. `service_facts` collects service information, whose duration varies by service manager/host. `stat` queries file metadata on the host.

When `gather_facts: true` is used, the fact-gathering step can appear as a task in the output. This playbook establishes a baseline for comparing the impact of facts and host count, rather than simulating every workload type.

### 6.3. Recording Results

| Measurement Field | Value to Record |
| --- | --- |
| Git revision | SHA of `probe.yml` and inventory/requirements |
| `ansible-core` / collections | Versions executed |
| EE or virtual environment | Managed name/tag/digest |
| Host scope | Host count, batch count, unreachable |
| `forks` | Ansible concurrency limit |
| `strategy`/`serial` | Task orchestration method |
| Run conditions | Cold / steady state, network/host load |
| Total wall time | `timer` value and runner clock if available |
| Top tasks | Task name, observed duration, host count |
| Outcome | `ok`/`changed`/`failed` and post-checks |

Do not just capture a screenshot of callback output and discard the context. Without host count, concurrency, or initial conditions, it is very hard to explain why a new run is faster or slower.

## 7. Isolating Bottlenecks with Diagnostic Questions

A useful symptom guide:

| Profiling Symptom | Possible Root-Cause Group | How to Narrow the Hypothesis |
| --- | --- | --- |
| Slow before the first task starts | CI queue, project sync, image pull, inventory plugin | Compare queue/start timestamps, inspect job phases |
| `Gathering Facts` takes a large share of time | Fact scope too broad, SSH/Python startup, slow host | Audit required facts, inspect per-host latency |
| Many lightweight tasks each take several seconds | Connections, privilege escalation, controller load | Compare one small task on one host vs. many hosts |
| A package task drags on | Mirror, cache lock, package manager, disk | Check logs and processes/package sources on the host |
| `copy`/`template`/`unarchive` is slow | File size, transfer, template rendering, disk | Record bytes, checksums, copy count, network speed |
| `uri`/cloud module is slow | Remote API latency, rate limits, retries | Measure API directly, status/headers, timeout/backoff |
| One host holds back the whole group | `strategy: linear`, timeouts, host overload | Inspect per-host output, batches, and connection state |
| Increasing `forks` does not speed things up | Network/API throttling, controller CPU/RAM, `serial`/`throttle` | Monitor resources and effective concurrency |
| `wait_for`/`pause`/`async_status` task is long | Intentional waiting or polling design | Verify timeouts, readiness, and business SLOs |
| AWX runs slowly even though CLI is fast | Queue, EE, sync, topology, event logging | Separate wait time from execution time |

**Prioritize asking "where did the time go?" before "which parameter should I tune?"** Tuning `forks` will not shorten a task waiting on a database lock; disabling facts will not reduce external API call duration.

## 8. Bottlenecks from the Controller and Execution Environment

Ansible typically orchestrates many connections from the controller/EE. As concurrency rises, CPU, RAM, processes, sockets, file descriptors, DNS, disk, or log sinks on the controller can become the limiting factor.

### 8.1. Symptoms

- The control node shows high CPU usage, rising RAM, and jobs waiting in the scheduler.
- Many forks are spawned, yet tasks do not progress faster.
- Process/module startup time grows as host count increases.
- Callbacks/logs run at high verbosity or emit excessive events.
- Large discrepancy between a laptop and AWX/Automation Controller for the same playbook.

### 8.2. Verification

In real environments, measure CPU/RAM/I/O on the **exact node running the job**; when using an EE/container, observe the container/worker resource limits and usage rather than just the operator's workstation. Collect queue time, concurrent job count, host count, and network capacity as well.

**Do not conclude "the controller is weak" solely from a slow task.** If a remote API responds slowly or managed nodes are overloaded, the controller may simply be waiting on I/O with low CPU utilization.

## 9. Bottlenecks in SSH, WinRM, and Network Device Connections

### 9.1. SSH to Linux/Unix

Per-task overhead can include handshake, authentication, module transfer, Python process spawning, privilege escalation, and output handling. Small tasks repeated across hundreds of hosts are easily dominated by connection overhead.

Hypotheses to test:

- Are connections reused via SSH multiplexing/`ControlPersist` under the active connection plugin configuration?
- Do DNS or the management network exhibit unusual latency/slowness?
- Does `become` involve interactive prompts or policies that slow execution?
- Does each task transfer large payloads or spawn a process with heavy startup cost?
- Are unreachable hosts causing long timeouts?

**SSH pipelining** can reduce round-trips and module transfer steps in supported environments. However, do not enable it blindly: it has compatibility requirements with privilege escalation settings, legacy `requiretty` policies, and specific connection plugins. Test on lab hosts with matching policies before adopting it.

### 9.2. WinRM/PSRP to Windows

Overhead may lie in WinRM/PSRP sessions, PowerShell initialization, TLS/authentication, or the Windows modules themselves. Do not mechanically apply Linux "SSH + Python startup" assumptions to Windows. Inspect the connection plugin, transport, controller dependencies, Windows performance, and corresponding job logs.

### 9.3. Network CLI/NETCONF/API

Network devices may limit concurrent management sessions, command execution rates, or API requests. Raising `forks` can exceed session limits on devices, AAA servers, or network controllers; measure per platform type and set concurrency appropriately for the topology.

When running `show` commands repeatedly across hundreds of switches, evaluate whether structured facts can be collected once and reused within the same run instead of opening multiple polling rounds.

## 10. Gathering Facts: Measure Before Deciding to Disable

`gather_facts: true` is valuable when a playbook needs OS, interfaces, distribution, package manager, or system details. However, if a playbook only calls an API from the controller and does not use remote facts, gathering can be unnecessary overhead.

### 10.1. Playbook Without Fact Dependencies

~~~yaml
---
- name: Simple connectivity check without full facts
  hosts: lab_linux
  gather_facts: false

  tasks:
    - name: Verify Ansible module execution
      ansible.builtin.ping:
      changed_when: false
~~~

For this play, gathering facts before `ping` is unnecessary. Still, disabling gathering does not eliminate the connection/module overhead of `ping` itself.

### 10.2. Collecting Only Required Facts

If a role only needs a subset of facts, you can use `ansible.builtin.setup` to fetch only part of them instead of everything:

~~~yaml
- name: Gather minimal facts subset when needed
  ansible.builtin.setup:
    gather_subset:
      - min
~~~

This is an illustrative task to place inside a Linux play with appropriate connectivity. Do not set `gather_facts: false` and then access unpopulated `ansible_facts` variables; identify the exact dataset needed and inspect `setup` output on your target OS/`ansible-core` version.

### 10.3. Fact Caching

Fact caching can reduce overhead when multiple plays run close together and stored data is acceptable. However, cached data **ages** and can become inaccurate after a host is upgraded or changes addresses/configuration.

Do not rely on fact caching for data that must be **strictly fresh** during post-checks—such as service status right after deployment or newly changed IPs—without an appropriate refresh/TTL strategy. Benefits must be measured with both a cold-cache run and a warm-cache run; do not present warm-cache timing as a valid optimization for every type of check.

## 11. Understanding Concurrency: `forks`, `serial`, `strategy`, and `throttle`

These mechanisms serve distinct purposes:

| Mechanism | What It Controls | Common Misconception |
| --- | --- | --- |
| `forks` | Number of worker processes Ansible uses to execute tasks across hosts concurrently | Higher is always faster |
| `strategy: linear` | Hosts in a play/batch step through each task in lockstep | No waiting on slow hosts |
| `strategy: free` | Hosts can advance to subsequent tasks independently as worker slots free up | Always safe for every dependency |
| `serial` | Host batch size for a play, finishing one batch before starting the next | Only a performance parameter, unrelated to availability |
| `throttle` | Limits concurrent workers for a specific task or block | Unnecessary when remote APIs have rate limits |
| `run_once` | Runs a task once within the applicable scope | Automatically runs once for the entire play regardless of `serial` |

By default, Ansible playbooks use the `linear` strategy; unless configured otherwise, the common default `forks` value is **5**. These values can be overridden by `ansible.cfg`, CLI flags, and the runtime environment; measure under real conditions before drawing conclusions. (For instance, passing `-f 10` does not mean 10 remote calls will execute concurrently if the play only targets 3 hosts or uses `serial: 1`.)

### 11.1. Adjusting `forks` Experimentally

~~~bash
# Measure with 5 forks
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/probe.yml -f 5

# Measure with 10 forks on the same scope and under the same conditions
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/probe.yml -f 10
~~~

If an inventory has only **two hosts**, comparing `-f 5` and `-f 10` is hardly a meaningful scaling test; measuring concurrency effects requires **enough hosts** and safe capacity. Do not jump to dozens or hundreds of forks without testing and monitoring both controller and targets.

### 11.2. How `serial` Affects Total Wall Time

~~~yaml
---
- name: Rolling configuration with batch limit
  hosts: web_servers
  serial: 2
  gather_facts: false

  tasks:
    - name: Verify Ansible connectivity per batch
      ansible.builtin.ping:
~~~

Suppose there are 20 hosts: `serial: 2` divides them into multiple batches and limits how many machines are processed in each wave. It can **increase total wall time** compared to updating many hosts at once, yet it is the right choice when you must preserve capacity or avoid restarting the whole cluster simultaneously. Optimization **does not mean stripping away operational guardrails just to get a nicer timing number**.

### 11.3. `strategy: free` and Cross-Host Dependencies

~~~yaml
---
- name: Collect independent data from hosts
  hosts: lab_linux
  gather_facts: false
  strategy: free

  tasks:
    - name: Verify module execution
      ansible.builtin.ping:

    - name: Check file metadata
      ansible.builtin.stat:
        path: /etc/hosts
~~~

With independent hosts, `free` can reduce waiting caused by a single slow host. However, if a playbook requires a barrier—such as "all nodes complete preparation before shifting traffic"—or relies on cross-host synchronization logic, `free` can break the intended ordering. Certain features like `run_once` also need review when changing strategies. Prioritize **rollout correctness**.

### 11.4. `throttle` to Protect Dependent APIs

~~~yaml
- name: Query a rate-limit-sensitive API
  ansible.builtin.uri:
    url: "{{ monitoring_api_url }}"
    method: GET
    status_code: 200
    timeout: 10
  throttle: 2
  register: monitoring_result
  changed_when: false
~~~

This is an illustrative task; it must be placed in a play with a valid URL and configured credentials. `throttle: 2` can **lower instantaneous speed** while preventing HTTP 429 errors, mass retries, or overloading the monitoring system. Measure **time to successful completion**, not just the duration of a single failing request.

## 12. Bottlenecks from Modules, Tasks, and Jinja2 Loops

Some tasks are slow because of the actual work they perform:

- Installing packages requires resolving dependencies and waiting on repos/network or package manager locks.
- Copying thousands of small files creates far more metadata and I/O overhead than a properly packaged artifact.
- Rendering large templates with many loops/lookups can consume controller CPU.
- Creating many small tasks calling the same API wastes round-trips and quota.
- Loops with `include_tasks`/`lookup` or repeated data queries can add overhead.
- Non-idempotent shell tasks can make every run apply real changes, triggering unnecessary restarts/resyncs.

### 12.1. Reducing Round-Trips When Logic Is Equivalent

For example, configuring three directories with a single looped task:

~~~yaml
- name: Ensure application directories exist
  ansible.builtin.file:
    path: "{{ item }}"
    state: directory
    owner: root
    group: root
    mode: "0755"
  loop:
    - /opt/widget
    - /opt/widget/releases
    - /var/log/widget
~~~

This **reduces code duplication and improves maintainability**; it is not guaranteed to always be faster than three separate tasks, since the module still processes each item and loops carry some overhead. Measure results and verify that paths do not differ in permissions or configuration contracts before combining them.

### 12.2. Evaluating Artifact Transfers

If `copy` transfers a large archive to 100 machines, duration may be bottlenecked by bandwidth from the controller. Consider a design where managed nodes download an immutable artifact from a nearby repository using `get_url`, with checksum verification and valid TLS, if the infrastructure permits.

~~~yaml
- name: Download released artifact from repository
  ansible.builtin.get_url:
    url: "{{ artifact_url }}"
    dest: /var/tmp/widget.tar.gz
    checksum: "sha256:{{ artifact_sha256 }}"
    mode: "0644"
~~~

Do not assume `get_url` is always better than `copy`: the artifact repository may have concurrency limits, host-to-repo network paths may be slow, or software policies may require an internal mirror. **Artifact integrity, secrets protection, and source control** are mandatory; never drop checksum verification just to download faster.

### 12.3. Using Handlers Properly

~~~yaml
- name: Render configuration with controlled change handling
  ansible.builtin.template:
    src: templates/widget.ini.j2
    dest: /etc/widget/widget.ini
    owner: root
    group: root
    mode: "0640"
  notify: Restart Widget

handlers:
  - name: Restart Widget
    ansible.builtin.systemd_service:
      name: widget
      state: restarted
~~~

This is a task/handler snippet inside an appropriate play or role, **not a complete playbook**. A handler is only notified when the task reports a change, helping avoid restarts during steady-state runs. However, if post-checks are needed **immediately after restart**, place `meta: flush_handlers` at the appropriate point before running the checks.

## 13. Interpreting Wait, Retry, and Timeout Costs Correctly

A task with a long duration is not necessarily "resource-heavy"; often it is simply **waiting for a desired state**.

~~~yaml
- name: Wait for application readiness to serve traffic
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/ready
    method: GET
    status_code: 200
    timeout: 5
  register: readiness
  changed_when: false
  retries: 10
  delay: 3
  until: (readiness.status | default(0)) == 200
~~~

You need to ask:

1. How long does the application **actually need** to become ready after a restart?
2. Does the readiness check verify required dependencies, or does it just return 200 by default?
3. Are retries masking a permanent configuration error?
4. Is the task waiting on **one host** or multiple hosts in the same batch?
5. Can application startup time be reduced instead of shrinking the check timeout?

**Do not reduce `timeout` or `retries` just to make benchmark numbers look faster.** A playbook that fails early may look "fast," but it reduces deployment success rates. The goal is **time to reach a valid healthy state**, with variance/reliability aligned to your SLO.

## 14. Example: Analyzing a Benchmark Table and Selecting a Hypothesis

Suppose a configuration playbook running across 40 hosts produces the following **hypothetical** benchmark results:

| Run | Host Count | Initial State | Forks | Wall Time | Failed/Unreachable |
| --- | ---: | --- | ---: | ---: | ---: |
| Baseline 1 | 40 | Steady-state | 5 | 193s | 0 |
| Baseline 2 | 40 | Steady-state | 5 | 187s | 0 |
| Baseline 3 | 40 | Steady-state | 5 | 190s | 0 |
| Candidate 1 | 40 | Steady-state | 5 | 149s | 0 |
| Candidate 2 | 40 | Steady-state | 5 | 147s | 0 |
| Candidate 3 | 40 | Steady-state | 5 | 152s | 0 |

Assume the candidate only changed the **scope of facts gathered**, because a code audit showed tasks did not use facts beyond the minimal subset. All other factors—Git/EE, inventory, network, and host count—were held equivalent.

- **Baseline median:** 190s.
- **Candidate median:** 149s.
- **Median time reduction:** 41s, or roughly 21.6%.
- **Tentative conclusion:** the change is worth considering because all runs completed across 40 hosts with zero errors, though functional correctness and fact-dependent conditions still need verification across each OS host group.

You cannot extrapolate that every playbook will get 21.6% faster: these are **hypothetical numbers for one specific workload**. If run-to-run variance exceeds the observed gain, gather more samples or control noise sources before deciding.

### 14.1. Why Change Only One Factor?

If you simultaneously raise forks from 5 to 30, enable SSH pipelining, disable facts, and switch strategy, you will not know which change helped or hurt. To obtain causal evidence, follow an experimental sequence:

~~~text
Baseline (unchanged)
     |
     v
Hypothesis A: facts are the bottleneck
     |
     v
Change only gather_subset / gather_facts when safe
     |
     v
Re-measure + verify post-conditions
     |
   +----+
   | OK?|
   +----+
    /  \
   No  Yes
   |    |
   v    v
Revert  Record evidence and pick next hypothesis
~~~

Once an improvement is found, still test across representative host states: cold runs, steady state, slow hosts, hosts on different distributions, and groups with differing connection permissions.

## 15. Per-Host and Per-Phase Profiling

The `profile_tasks` callback is especially useful for seeing which task is taking long at the playbook level. However, to learn **which host is slow**, you need per-host data (event timestamps in the runner/Controller, structured logs, or host-level measurements).

Example:

~~~text
Task: Verify package metadata
  host01 -> 0.6s
  host02 -> 0.7s
  host03 -> 22.4s
  host04 -> 0.8s
~~~

These numbers are a **hypothetical example**. With `strategy: linear`, one slow host can make the rest wait before advancing to the next task. You need to find the specific cause on `host03`: network RTT, disk I/O, package manager lock, DNS, or repository. Increasing forks will not clear a locked host.

### 15.1. Measuring Phases in an AWX/CI Pipeline

In AWX/Automation Controller or CI/CD, distinguish:

| Phase | Useful Data | Action Based on Results |
| --- | --- | --- |
| Queue | Job queued/start timestamps, capacity | Inspect scheduling/execution capacity |
| Prepare | Git Project sync, Inventory source sync | Adjust cache/sync policy and sync timing |
| EE startup | Image pull, container startup | Manage EE images, registry/network |
| Execute | Task/role timing, host results | Optimize playbook logic/connections/concurrency |
| Verify | Readiness, API, and retries | Optimize application or convergence expectations |
| Finalize | Event persistence, log output, callback overhead | Tune logging/retention without exposing secrets |

Do not assume every AWX or Controller version displays phases with these exact names or timestamp fields in the UI. State the **observation source** (CI timeline, Job details, event API, logs) for your environment.

## 16. Optimizations to Consider *After* Measurement

| Proven Bottleneck | Candidate Improvement | Risks to Guard Against |
| --- | --- | --- |
| Unnecessary fact gathering | `gather_facts: false` or subset | Must not reference ungathered facts |
| Repeated facts, staleness acceptable within TTL | Appropriate fact caching | Stale cache, wrong decisions after changes |
| Limited controller CPU/RAM, too many jobs | Tune job capacity/EE resources | Resource contention, cost |
| Connections with many round-trips | SSH multiplexing/pipelining where supported | Privilege escalation/compatibility |
| Too little concurrency with many independent hosts | Raise `forks` incrementally, re-measure | Network/API/host overload |
| Slow host blocking independent hosts | Consider `strategy: free` | Breaks cross-host barriers |
| Small `serial` on read-only tasks | Adjust batch size if safe | Do not break availability guardrails |
| Rate-limited API | `throttle`, sensible backoff, caching/query batching | Do not skip required data |
| `copy` task transferring large artifacts | Registry/artifact repository + checksum | Trusted source, digest, bandwidth |
| Service restarts every run | Idempotent tasks and handlers | Do not omit truly needed restarts |
| Multiple `uri` calls to the same endpoint | Reuse result within the same run | Avoid stale data in post-checks |
| Long-waiting tasks | Analyze startup and readiness | Do not shrink timeouts into false negatives |

**Never pick an optimization just because it appears in a table.** Every suggestion is a **hypothesis** that must be proven with data from your system.

## 17. Optimizing While Preserving Correctness and Safety

An improvement should only be accepted if it passes all gates:

1. **Correctness:** all configuration conditions, service states, and critical post-checks still pass.
2. **Idempotency:** re-running does not cause unnecessary changes or mass restarts.
3. **Full host coverage:** no hosts are skipped, unreachable, or have errors masked with `ignore_errors`.
4. **Security:** no secret exposure, no disabling TLS verification, and no cutting mandatory logging/auditing just for speed.
5. **Availability:** never turn a rolling deployment into a simultaneous cluster-wide update without sufficient capacity.
6. **Recoverability:** snapshots/backups, rollback paths, and monitoring remain intact.
7. **Consistent gains:** results are repeatable across multiple runs, not just one unusually fast outlier.

### 17.1. Do Not Drop Validation for Prettier Numbers

Steps like `--syntax-check`, input variable validation, checksum verification, health checks, and diff review may add pipeline time, yet they reduce the risk of faulty releases. If the metric you care about is **latency to a safely running version**, removing checks can worsen overall outcomes by increasing incidents and rollbacks.

### 17.2. Do Not Optimize by Hiding Errors

Bad practices:

- Adding `ignore_errors: true` to a slow failing task.
- Reducing `retries`/`timeout` without understanding why the service needs time to converge.
- Removing slow hosts from inventory to make benchmarks look good.
- Using `changed_when: false` to hide a command that actually modifies the system or triggers restarts.
- Disabling `no_log` or printing secrets to callbacks just to debug faster.
- Removing backups, pre-checks, or post-checks to cut total time.

For workloads involving risky operations, a good optimization is one that **increases reliable completion within an acceptable window**, not merely one that shaves seconds off successful runs.

## 18. Real-World Scenario: Optimizing the Wrong Cause

A DevOps team manages 80 application hosts. A configuration job on AWX takes around 12 minutes. An operator plans to raise `forks` from 5 to 40, assuming Ansible is running too sequentially.

The team re-measures and observes:

- Part of the time occurs **before the playbook even starts**, waiting on execution capacity and pulling the EE image.
- `Gathering Facts` takes substantial time, even though the playbook only uses a couple of OS fields.
- The artifact download task is slow for a group of hosts far from the internal repository.
- A readiness check task is waiting for the application to boot, not Ansible overhead.
- The playbook uses `serial: 5` to maintain capacity during service restarts.

Simply raising `forks` would not solve the queue/image pull or application startup delays; `serial: 5` also caps the number of hosts per batch. Pushing concurrency too high could even overload the artifact server and SSH gateway.

Instead, the team:

1. Separates queue/EE startup time from execution time and adjusts capacity according to operational plans.
2. Collects only the needed facts while keeping all fact-dependent conditions intact.
3. Measures artifact network paths per region and tests checksummed repository distribution.
4. Establishes realistic readiness timeouts and actual application boot times; avoids blindly cutting retries.
5. Keeps batch sizes compatible with availability, compares multiple runs, and verifies services after each batch.

The desired result is **safely reducing deployment latency**, not inflating worker counts without evidence.

## 19. Hands-On Exercises

1. **Measure a baseline:** create a lab inventory with at least two Linux hosts, run `probe.yml` with `profile_tasks` and `timer` three times, and record total wall time, top tasks, host count, and status.
2. **Distinguish run states:** measure a test configuration playbook in both a cold run and a steady-state run. Explain why the two states cannot be compared as the same workload.
3. **Identify a facts bottleneck:** measure `gather_facts: true` vs. a version collecting only the needed subset; verify downstream tasks remain accurate.
4. **Test concurrency safely:** if your lab has enough hosts, measure `-f 5` and `-f 10` on the same host count without simultaneously changing `serial`/`strategy`; compare effectiveness and controller resources.
5. **Analyze a slow host:** introduce high latency on one lab host through a safe test mechanism and observe its effect on `strategy: linear`; explain when `free` is appropriate.
6. **Check throughput:** run across 5, 10, and 20 test hosts (if available), recording duration, throughput, and error rate. Do not compare if host groups have uncontrolled differences in speed or OS.
7. **Measure an API:** create or use a lab endpoint with slow responses or rate limits, measure a `uri` task, and test suitable `throttle`/retry settings; prove results remain correct.
8. **Artifact distribution problem:** compare `copy` from the controller against `get_url` from a trusted lab repository for a checksummed file; record size and duration without dropping content verification.
9. **Break down AWX/CI phases:** use a hypothetical timeline to separate queue, Project sync, EE pull, playbook execution, and verification; identify which phase offers the best optimization return.
10. **Write a report:** build a baseline/candidate table listing the hypothesis, single changed variable, controlled conditions, run count, median, variance, failed hosts, and keep/revert decision.

## 20. Self-Check Questions

**Q:** If a task shows 45 seconds in `profile_tasks`, did the module definitely use 45 seconds of CPU on the target host?

**A:** No. Task-level duration can include orchestration, connection setup, and waiting for multiple hosts to finish. Additional host- and system-level metrics are needed to isolate actual CPU time.

**Q:** Why doesn't increasing `forks` always speed up a playbook?

**A:** Because host count, `serial`, `throttle`, network, API rate limits, and controller/managed-node resources can all cap concurrency. Increasing forks excessively can cause errors or longer wait times.

**Q:** When can `gather_facts: false` be used?

**A:** When tasks do not need facts, or when required facts are gathered via another verified mechanism. If a playbook accesses unpopulated `ansible_facts`, disabling gathering will cause errors or broken logic.

**Q:** Can you measure with `--check --diff` and treat that as real deployment time?

**A:** No. Check mode may skip or simulate modules differently from a real apply; package downloads, restarts, network calls, and workflows may not behave the same way. Measure the real workload within permitted scope.

**Q:** Why should you record Git revision, EE, host count, and initial state?

**A:** Because those factors determine the workload and execution environment. Without them, you cannot tell whether a code change made things faster or the measurement simply hit a different workload.

**Q:** Why can `serial: 1` be slow yet still be the right design?

**A:** Because it limits the number of hosts affected at once, supports rolling deployments, and preserves capacity/availability when services must restart. Never sacrifice safety just to shrink wall time.

**Q:** If a run finishes faster but one host is `unreachable`, is that a successful optimization?

**A:** No. You must track valid completions across all target hosts and the error rate. A run that misses hosts is not equivalent to the baseline workload.

**Remember:** **Measure first, identify the bottleneck, state a hypothesis, change one factor, re-measure, and verify correctness** is the reliable Ansible optimization workflow. Use `profile_tasks`/`timer` to find slow spots, separate queue/EE delays from execution, control facts, connections, and concurrency, and only keep an optimization when repeated runs prove gains **without losing idempotency, security, post-checks, or multi-host recoverability**.

## 21. Official Documentation for Version Reference

Callbacks and parameters can vary across `ansible-core` and collection versions. When applying in practice, check the documentation matching your installed versions:

- [Ansible Community — `ansible.posix.profile_tasks` callback](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/profile_tasks_callback.html)
- [Ansible Community — `ansible.posix.timer` callback](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/timer_callback.html)
- [Ansible Community — Callback plugins](https://docs.ansible.com/projects/ansible/latest/plugins/callback.html)
- [Ansible Community — Playbook strategies, forks, serial, and throttle](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible Community — Ansible configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)

The `latest` URLs point to up-to-date documentation; match them against the exact **`ansible-core`, collection, and Execution Environment** versions in your learning or operational environment before applying a specific configuration.
