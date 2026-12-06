# Evaluating Correctness and Resource Load After Performance Changes

Ansible optimization often starts from one question: *"Why is this playbook taking so long when our inventory has dozens or hundreds of machines?"* Operators may raise `forks`, switch `strategy`, trim `gather_facts`, enable SSH pipelining, turn on fact caching, or run tasks asynchronously. Those changes can shorten deployment time, yet they can also spike controller CPU/RAM, flood SSH connections, overload target machines, or break ordering across interdependent tasks.

Therefore, **a performance change succeeds only when it satisfies three conditions simultaneously**:

1. **Correctness:** desired state is preserved, required tasks execute completely, data remains accurate, and no out-of-scope changes occur.
2. **Performance:** completion time and multi-host throughput improve measurably under a fair comparison.
3. **Resource load:** CPU, RAM, I/O, network, connection counts, and target-system load stay within authorized budgets.

This lesson belongs to the **Performance** chapter of the Ansible infrastructure management DevOps track. It ties together inventory, SSH connectivity, playbooks, modules, variables, roles, collections, Vault, and pre-run checks into a disciplined loop: **measure baseline -> tune one variable -> re-run -> verify state and load -> keep or revert**.

## 1. Why Faster Is Not Always Better

Consider two ways of running the same playbook:

- **A — Baseline:** `forks=2`, finishes across every host in a longer window.
- **B — Candidate:** `forks=8`, finishes faster in a lab test.

If B leaves some hosts `unreachable`, spikes memory until the execution environment hits OOM, or restarts every service at once and causes an outage, the optimization **fails** despite a shorter run time. Distinguish **when the Ansible job exits** from **when the system returns to a healthy, stable state**.

A useful rule:

> Measure speed over the **exact same valid scope of work**, and accept an improvement only when **correctness does not degrade**, **completion rate does not drop**, and **peak load stays within resource budgets**.

Never claim success just because recap says `changed=0`: a skipped task, a host excluded by `--limit`, or a module failing to manage all attributes can make a run look "lighter" while failing to do the job.

### Three Failure Modes After Optimization

| Category | Example | Consequence |
| --- | --- | --- |
| **Broken behavior** | Switching `strategy: linear` to `free` causes cluster-coordinated tasks to run out of order. | Inconsistent configuration or service failure even though individual tasks succeed. |
| **Broken coverage** | Cutting time by disabling `gather_facts` when package logic relies on `ansible_facts['os_family']`. | Missing data or wrong configuration on an OS group. |
| **Overload** | Raising `forks` too high exhausts controller RAM, hits SSH server limits, or triggers API rate limits. | Timeouts, retries, higher latency—potentially slower than baseline. |

## 2. Identifying Exactly What Change Is Being Measured

Commonly tuned knobs have distinct scopes:

| Change | Purpose | Risk to Evaluate |
| --- | --- | --- |
| Raising `forks` (common default: 5) | Process more hosts concurrently. | Spikes in CPU/RAM, file descriptors, SSH, API calls, and target load. |
| Using `strategy: free` over `linear` | Hosts finishing early advance without waiting for slow hosts on the same task. | Multi-host coordination steps lose per-task synchronization barriers. |
| Changing `serial` | Controls host count per rollout wave. | Larger batches can reduce remaining cluster serving capacity. |
| Adding `throttle` | Caps concurrency for a heavy task/block or rate-limited API. | Intentionally slows peak burst to protect targets; cannot exceed `forks`/`serial`. |
| `gather_facts: false` | Skips unnecessary fact gathering. | Jinja2/role tasks expecting facts may fail or misbehave. |
| Fact caching | Avoids re-gathering facts repeatedly. | Stale data or improperly shared caches across permissions/environments. |
| SSH pipelining | Cuts module transfer steps where supported. | Interactions with `become`/`requiretty`, SSH policies, and connection config. |
| Replacing loops/tasks with list-capable modules | Cuts overhead or SSH round-trips. | Must preserve identical semantics and idempotency, not just console output. |
| `async` / `poll` | Orchestrates long tasks or lets play continue. | Dependent steps may start before background work finishes; must manage results and concurrency. |

**Never change five knobs at once and compare before/after timings.** When something breaks, you will not know why. Change **one deliberate variable** per test round while pinning playbook, inventory, inputs, Ansible/collection versions, and lab host specs.

## 3. Designing Comparable Benchmarks

A benchmark must define a clear **unit of work** (*workload*), **test conditions**, and **measurement window**.

### 3.1. Pinning Variables

Record in your test log:

- Git commit of playbooks, roles, templates, and source of truth.
- Exact versions of `ansible-core`, collections, Python, and OS/EE image digest.
- Inventory and **exact targeted host count**; distribution across groups/OS/network zones.
- Credentials and connection type (SSH, WinRM, `network_cli`), `become` configuration.
- Identical `group_vars`, `host_vars`, Vault IDs, and `--extra-vars`.
- Initial host state: unconverged, converged, or deliberately drifted.
- Repetition count, test timing, and background load on controller/targets.
- Modified parameters: `forks`, `strategy`, `serial`, `throttle`, caching, or pipelining.

Never compare a **first run creating resources** against a **converged idempotent run** and conclude the second configuration is faster. They perform different work. If measuring change-applying rollouts, restore the exact same pre-change snapshot/state before each run. If measuring steady-state overhead, ensure all hosts are already converged first.

### 3.2. Metrics to Collect

| Category | Metrics | Why Needed |
| --- | --- | --- |
| **Time** | Job wall-clock time; per-task and per-batch durations. | Captures operator experience and bottlenecks. |
| **Variance** | p50/p95 durations across multiple runs. | Prevents drawing conclusions from one lucky run. |
| **Throughput** | Successfully verified hosts / minute for a fixed workload. | Compares speed as inventories scale. |
| **Correctness** | Hosts passing verification / total expected hosts. | Guards against "faster by skipping hosts." |
| **Reliability** | `failed`, `unreachable`, retries/timeouts, unintended skipped tasks. | Catches concurrency-induced errors. |
| **Idempotency** | Unnecessary `changed` tasks on subsequent runs. | Detects unstable convergence loops. |
| **Controller** | CPU, RSS/peak memory, processes, file descriptors, I/O. | Detects fork and plugin bottlenecks. |
| **Connections** | Concurrent SSH sessions, new session rate, handshake errors. | Controls network and bastion/endpoint pressure. |
| **Managed nodes** | CPU, memory, load average, disk I/O, service latency. | Ensures automation does not degrade hosts. |
| **Services/dependencies** | HTTP error rate, latency, queue lag, API rate limits, DB connections. | Measures business impact of the workload. |

**Expected total host count** is the denominator you must hold fixed. Do not trust only recap lines for hosts that ran; cross-check `--list-hosts`, inventory, and hosts excluded by `--limit` or conditionals. An unreachable host is **unverified**, not a pass.

## 4. Hands-On: Comparing `forks=2` vs. `forks=8`

This lab uses **Linux lab machines** with SSH and Python where the test user can write to `/tmp`. The goal is to verify all hosts hold a fixed banner while changing only `forks` on the controller—no service restarts, no firewall edits, and no production credentials.

> Hostnames and addresses here are illustrative. Run only once you have **at least eight authorized lab hosts** suited for concurrency testing. With only two hosts, raising `forks` from 2 to 8 cannot create eight useful parallel workers.

### 4.1. Structure

```text
ansible-performance-lab/
├── inventory.ini
├── prepare.yml
├── run.yml
└── verify.yml
```

**`inventory.ini`**:

```ini
[lab]
lab01.example.invalid ansible_user=automation
lab02.example.invalid ansible_user=automation
lab03.example.invalid ansible_user=automation
lab04.example.invalid ansible_user=automation
lab05.example.invalid ansible_user=automation
lab06.example.invalid ansible_user=automation
lab07.example.invalid ansible_user=automation
lab08.example.invalid ansible_user=automation
```

These hostnames are **not live reachable machines**. Substitute eight real test hosts and verify connectivity and permissions before measuring.

### 4.2. Establishing Identical Starting State

**`prepare.yml`**:

```yaml
---
- name: Converge banner so all hosts share identical initial state
  hosts: lab
  gather_facts: false
  serial: 1

  tasks:
    - name: Create fixed lab banner file
      ansible.builtin.copy:
        dest: /tmp/ansible-perf-banner.txt
        content: "Managed by Ansible performance lab\n"
        mode: "0644"
```

Run once to prepare, then verify. `serial: 1` in **`prepare.yml`** simply configures hosts safely one by one and **is not part of the measured playbook**. The benchmark tests steady-state verification speed across **already-converged** hosts.

### 4.3. Measurement Workload

**`run.yml`**:

```yaml
---
- name: Check and converge banner across all lab hosts
  hosts: lab
  gather_facts: false

  tasks:
    - name: Maintain banner contents and permissions
      ansible.builtin.copy:
        dest: /tmp/ansible-perf-banner.txt
        content: "Managed by Ansible performance lab\n"
        mode: "0644"
      register: banner_converge

    - name: Report whether host required a change
      ansible.builtin.debug:
        msg: "banner_changed={{ banner_converge.changed | bool }}"
```

Do not set `serial` or `throttle` inside the workload, as both can cap concurrency and mask `-f`. Keep the default `strategy: linear` across both measurements. Vary only **`-f 2` / `-f 8`**.

### 4.4. Independent Real-State Verification Playbook

**`verify.yml`**:

```yaml
---
- name: Verify banner state after performance change
  hosts: lab
  gather_facts: false

  tasks:
    - name: Read banner metadata
      ansible.builtin.stat:
        path: /tmp/ansible-perf-banner.txt
      register: banner_stat

    - name: Verify file type and permissions
      ansible.builtin.assert:
        that:
          - banner_stat.stat.exists | default(false)
          - banner_stat.stat.isreg | default(false)
          - banner_stat.stat.mode | default('') == '0644'
        fail_msg: "File missing, not a regular file, or wrong mode"

    - name: Read actual contents from host
      ansible.builtin.slurp:
        src: /tmp/ansible-perf-banner.txt
      register: banner_actual

    - name: Compare banner against fixed acceptance contract
      ansible.builtin.assert:
        that:
          - (banner_actual.content | b64decode) == 'Managed by Ansible performance lab\n'
        fail_msg: "Host file content does not match expected value"

    - name: Predict re-convergence without modifying host
      ansible.builtin.copy:
        dest: /tmp/ansible-perf-banner.txt
        content: "Managed by Ansible performance lab\n"
        mode: "0644"
      check_mode: true
      register: banner_predicted

    - name: Confirm no pending changes remain
      ansible.builtin.assert:
        that:
          - not banner_predicted.changed
        fail_msg: "Banner has not converged or drifted externally"
```

`verify.yml` uses `stat`, `slurp`, and `assert` to verify **real host state** rather than trusting recap alone. The `copy` check with `check_mode: true` confirms no drift remains. Because the banner text is public, secrets are not involved; for sensitive files, **never `slurp` contents into job logs**.

### 4.5. Initial Pre-Flight Checks

```bash
# Check syntax and host list; replace hostnames with real lab machines
ansible-playbook -i inventory.ini prepare.yml --syntax-check
ansible-playbook -i inventory.ini run.yml --syntax-check
ansible-playbook -i inventory.ini verify.yml --syntax-check
ansible-playbook -i inventory.ini run.yml --list-hosts

# Verify SSH and Python across all hosts
ansible -i inventory.ini lab -m ansible.builtin.ping

# Converge initial state, then verify independently
ansible-playbook -i inventory.ini prepare.yml
ansible-playbook -i inventory.ini verify.yml
```

If any host is unreachable or fails verification, **stop measuring and fix the lab environment**. Never drop a failing host from the candidate metrics and compare against an 8-host baseline.

### 4.6. Timing Both Variants

On a **Linux control node** with GNU `/usr/bin/time`:

```bash
# Baseline: 2 forks, converged workload
/usr/bin/time -v \
  ansible-playbook -i inventory.ini run.yml -f 2

# Then verify all hosts
ansible-playbook -i inventory.ini verify.yml

# Candidate: 8 forks, exact same workload and inventory
/usr/bin/time -v \
  ansible-playbook -i inventory.ini run.yml -f 8

# Re-verify all hosts
ansible-playbook -i inventory.ini verify.yml
```

When reporting results, run **multiple independent iterations** per variant and record `Elapsed (wall clock) time`, `Maximum resident set size`, plus `failed`/`unreachable`/`changed` counts. GNU `time -v` measures the launched process, yet the parent process's peak RSS **does not necessarily equal total peak memory across all child forks**. Observe the **entire process tree or cgroup/container** to capture real job peak RAM.

**Fair measurement practice:** interleave or alternate A and B across rounds to reduce bias from caches, network warm-up, and background load. Never run A and B concurrently against the same lab hosts, or they will contend for resources. Run enough iterations to show variance; never rely on one wall-clock number.

**Interpreting results:** since the file is already converged, `changed=0` is expected on `copy` across all hosts. This measures steady-state verification overhead. To benchmark **change-applying deployments**, reset hosts to the same unconverged VM snapshot before each run—never compare an initial-creation run A against a no-op run B.

## 5. Observing Resource Load on Controller and Managed Nodes

`/usr/bin/time -v` gives only one angle. To answer "did this optimization overload anything?", observe at least the controller, managed nodes, and shared dependencies like SSH/APIs.

### 5.1. On the Controller or Execution Environment

Example Linux tools (`sysstat` may need to be installed):

```bash
# Monitor CPU, memory, and runnable/blocked tasks over time
vmstat 1

# Monitor processes; filter output or target PID as needed
pidstat -rud -p ALL 1

# Monitor block-device I/O if sysstat is available
iostat -xz 1

# Inspect Ansible and child process resource usage
ps -eo pid,ppid,%cpu,%mem,rss,cmd
```

Run monitoring commands in a **separate terminal session** while the benchmark runs. These illustrate observability methods, not unguarded commands for production; `ps ... cmd` can expose command-line arguments containing sensitive details.

Key distinctions:

- **Average CPU:** can appear low overall even while briefly saturating during bursts.
- **Per-process RSS:** do not sum process RSS blindly to get true memory usage, as forked processes share memory pages; inside containers, inspect **cgroup/container memory** and OOM events.
- **Load average:** is not CPU percentage; interpret alongside core count and I/O wait.
- **I/O wait/disk queue:** can reveal bottlenecks from artifact staging or callback event logging.
- **File descriptors:** scale with SSH connections and processes; exhausting FDs causes connection failures.

In AWX/Automation Controller, resources span the **controller service, execution node, EE container, and network path**. Checking CPU on a single pod does not represent the entire job; check container quotas, memory limits, CPU throttling, and OOM status on the actual execution container.

### 5.2. On Managed Nodes

Raising `forks` can create a **burst** of activity across many targets at once. Monitor:

- CPU %, available memory, swap, and OOM kills.
- Disk I/O, filesystem latency, free space, and log write rates.
- Active SSH sessions, new-connection acceptance, and `sshd` errors.
- Service health-check latency, HTTP p95 latency, and error rates.
- Database load, API rate limits, and connection counts to shared backends.

**Do not monitor only a single "fast" host.** Weaker hosts or targets across higher-latency links often become bottlenecks when concurrency rises. In a 100-host fleet, monitor representatives across CPU/RAM tiers, network zones, and roles, and verify final state across every impacted host.

For HTTP services, run read-only checks from monitoring or pre/post health endpoints. `ansible.builtin.uri` does not fully simulate state in check mode, so do not rely on `--check` in place of live health queries. Design read-only health tasks with explicit timeouts, TLS validation, retries, and clean result checks.

### 5.3. Network Load and Shared Service Limits

With high SSH forks, hosts opening sessions through one bastion or SSH gateway can saturate the gateway even when the controller looks idle. Against rate-limited APIs, higher concurrency triggers HTTP 429s, retries, and longer overall durations. During package updates, hundreds of nodes pulling from one mirror/registry can saturate bandwidth.

When the bottleneck is a shared API or mirror, **throttling the heavy task** with `throttle` often yields better total results than blindly raising `forks`.

## 6. Understanding `forks`, `serial`, and `throttle` Precisely

These three settings are frequently confused:

### `forks`: Maximum Ansible Workers

Example:

```bash
ansible-playbook -i inventory.ini run.yml -f 8
```

`-f 8` allows Ansible up to eight worker forks across hosts under the active strategy. It does not guarantee eight hosts are always active simultaneously: actual concurrency depends on host count, host responsiveness, task type, strategy, `serial`, `throttle`, and available resources.

### `serial`: Play-Wide Host Batching

```yaml
- name: Update service in batches of two hosts
  hosts: app
  serial: 2

  tasks:
    - name: Placeholder task for rollout example
      ansible.builtin.debug:
        msg: "Executing on {{ inventory_hostname }}"
```

`serial: 2` processes two hosts per batch, finishing the entire play for one batch before starting the next. This supports rolling deployments, not raw speed optimization; its primary goal is **bounding blast radius**. When `serial: 2` is active, raising `forks` from 8 to 50 will not process 50 hosts concurrently in that play.

### `throttle`: Per-Task or Per-Block Cap

```yaml
- name: Run heavy operation across application hosts
  hosts: app
  gather_facts: false

  tasks:
    - name: Run approved heavy operation
      ansible.builtin.command:
        argv:
          - /usr/local/bin/safe-approved-operation
      throttle: 2
      changed_when: false
```

This is an **illustrative structure**. `safe-approved-operation` is not a built-in Ansible or OS command; replace it with an authorized operation and set `changed_when` to match real behavior. `throttle: 2` caps task workers, protecting fragile APIs/backends. `throttle` only caps **below existing limits**; it never raises concurrency above `forks` or `serial` batch size.

### Measurement Checklist by Parameter

| When Testing | Must Record |
| --- | --- |
| Raising `forks` | `-f` value, host count, strategy, `serial`, `throttle`, peak CPU/RAM/SSH. |
| Tuning `serial` | Batch size, completion time, health and remaining serving capacity. |
| Adding `throttle` | Which task was capped, API 429/timeouts, throughput, before/after peak load. |

**Never remove `serial` or `throttle` from production tasks just to produce prettier benchmark numbers** if they exist to protect availability or API quotas.

## 7. Changing `strategy` or Disabling `gather_facts`: Verify Correctness First

### `linear` vs. `free` Differ in Ordering

Default **`linear`** waits for all hosts in the batch to finish the current task before anyone starts the next task. **`free`** lets each host advance to subsequent tasks immediately without waiting on slower peers at each task boundary.

```yaml
- name: Tasks with no cross-host state dependencies
  hosts: lab
  strategy: free
  gather_facts: false

  tasks:
    - name: Read local file metadata on host
      ansible.builtin.stat:
        path: /etc/motd
      register: motd_metadata

    - name: Display whether metadata was found
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} -> {{ motd_metadata.stat.exists | default(false) }}"
```

`free` can cut wait time when hosts vary in speed, yet **is not safe for every playbook**. If task 2 requires task 1 to be finished across **all hosts** first, `free` breaks that assumption. Patterns involving `run_once`, `delegate_to`, `hostvars`, shared state, or traffic-draining orchestration must be re-audited against the strategy's exact semantics.

**Post-strategy-change verification:** verify not only per-host files, but also **cluster-wide invariants**—such as max nodes restarting concurrently, migration ordering prior to rollout, load-balancer pools, and database state. A per-host `stat` check cannot catch broken cluster invariants.

### Disable `gather_facts` Only When Truly Unused

**Error-prone** example:

```yaml
- name: OS-dependent configuration
  hosts: lab
  gather_facts: false

  tasks:
    - name: Print OS family
      ansible.builtin.debug:
        msg: "{{ ansible_facts['os_family'] }}"
```

Without facts from another source or valid cache, referencing `ansible_facts['os_family']` fails. Never fix that by deleting the check if downstream tasks still branch on OS. Proper options:

- Keep `gather_facts: true` in plays needing broad facts.
- Call `ansible.builtin.setup` with an appropriate `gather_subset` to fetch only what is needed.
- Use fact caching with clear TTL and refresh policies, assessing staleness risk.
- Define static configuration parameters in inventory rather than treating them as live system observations.

**Measuring faster fact gathering is not enough** to prove a role still works. Test across multiple OSes, network interfaces, hostnames, and states, confirming all `when` branches execute as intended.

## 8. Pipelining, SSH Persistence, and Privilege Boundaries

**Ansible pipelining** reduces network round-trips when executing modules over supported connection plugins, making it a frequent optimization candidate:

```ini
[connection]
pipelining = True
```

However, pipelining interacts with **privilege escalation**, notably `sudo` setups enforcing `requiretty`. Never edit `sudoers` or relax privileges unilaterally just to turn on pipelining; test in a lab, understand SSH/`become` policies, and get proper approval. Some connection plugins do not support pipelining or behave differently.

SSH connection persistence and `ControlPersist` cut connection-setup overhead while increasing socket management requirements, lingering sessions, bastion load, and stale-connection risks. When enabling them, measure **actual SSH session counts**, timeouts, handshake failures, and access controls—not only wall-clock time.

For network gear, `network_cli`, `httpapi`, and `netconf` have distinct connection and timeout behaviors. OpenSSH tuning for Linux does not automatically apply to switches or routers; consult platform docs and measure on lab devices.

## 9. Correctness: Verification Must Go Beyond Exit Codes

An `ansible-playbook` exit code of `0` can still hide misconfigurations, instability, or security regressions. Post-optimization validation should cover:

### 9.1. Pre-Run: Scope and Syntax

```bash
ansible-playbook -i inventory.ini run.yml --syntax-check
ansible-playbook -i inventory.ini run.yml --list-hosts
ansible-inventory -i inventory.ini --graph
```

These are **preflight** checks, not proof of host state. In particular, `--list-hosts` does not verify SSH connectivity or permissions.

### 9.2. Post-Run: Post-Condition Checks

- Contents, permissions, ownership, and checksums of managed files where required.
- Exact package/service versions; `state: present` does not prove a specific version.
- Service health, TCP/HTTP endpoints, error rates, and key business functionality.
- Coverage of every target host, including slow hosts, different OSes, or flaky links.
- No tasks skipped unintentionally due to `when`/tags/strategy or missing facts.
- Cross-host invariants, such as never dropping too many nodes from a load balancer simultaneously.

### 9.3. Idempotency Verification

Once converged, re-run with identical inputs and verify zero **unnecessary** changes occur. Never fake clean benchmarks with `changed_when: false`, which hides real system mutations instead of fixing root causes. Any task intentionally changing on every run requires explicit justification and separate tracking.

### 9.4. Rollback and Failure-Path Testing

When changing `forks`, `strategy`, or `serial` on rollouts, test abort and recovery paths in lab or staging: a host losing connectivity, slow/rate-limited APIs, heavy task failures, and failed health checks. Never let `ignore_errors` mask failures for faster runs. Changing execution flow can alter handler timing, notifications, and recovery steps; test the exact flows relied upon in production.

## 10. Interpreting Results: Speed Improved, Did Load Stay Acceptable?

Hypothetical **illustrative numbers to practice evaluation**, not real system measurements:

| Metric | Baseline A | Candidate B | Interpretation |
| --- | ---: | ---: | --- |
| Target hosts | 80 | 80 | Identical scope. |
| Hosts passing verify | 80 | 79 | **Candidate failed coverage/correctness.** |
| p50 wall time | 140s | 94s | B is faster. |
| p95 wall time | 156s | 130s | B shows noticeable variance. |
| Peak EE RAM | 620 MiB | 1,480 MiB | Must compare against container memory limit. |
| SSH timeouts/unreachable | 0 | 1 | Candidate increases operational risk. |
| Peak HTTP error rate during rollout | 0.2% | 4.5% | Candidate risks service disruption. |

**Decision:** reject Candidate B despite its lower p50. B fails correctness/coverage (79/80 hosts passed) and degrades service reliability. Investigate the failure, lower concurrency, or add `throttle`/`serial` to bound blast radius, then re-run the full evaluation.

Conversely, if B achieves **100% host pass rate**, zero retries/timeouts, clean idempotency, and CPU/RAM/latency comfortably within budget, then the speedup is a **valid candidate to adopt**. Never hardcode universal "acceptable" thresholds for all systems; SLOs, maintenance windows, and resource budgets must be confirmed by the owning team.

### Simple Analysis Formulas

Relative time saved:

\[
\text{Time reduction (\%)} =
\frac{T_{\text{baseline}}-T_{\text{candidate}}}{T_{\text{baseline}}}
\times 100
\]

Throughput:

\[
\text{Throughput} =
\frac{\text{Completed and verified hosts}}
{\text{Total measured duration}}
\]

Count only **successfully verified hosts**, excluding skipped or failed hosts. When workloads differ or hosts run differing task counts, comparing raw hosts/minute can mislead; normalize the unit of work or segment benchmarks.

For p95, collect enough repetitions for the percentile to be meaningful. With only 2–3 runs, report all observations or a simple median rather than **claiming p95 as a stable estimate**.

## 11. Designing Acceptance Gates for Performance Changes

Every change should follow clear gates:

```mermaid
flowchart TD
    A["Baseline: pin Git, inventory, EE, inputs"] --> B["Run multiple times + capture resources + post-checks"]
    B --> C["Tune one variable: forks/strategy/..."]
    C --> D["Run candidate under identical conditions"]
    D --> E{"100% correctness and<br/>scope criteria met?"}
    E -->|No| X["Reject / roll back optimization"]
    E -->|Yes| F{"Peak load, errors, latency<br/>within budget?"}
    F -->|No| X
    F -->|Yes| G{"Meaningful speedup across<br/>sufficient runs?"}
    G -->|No| H["Investigate / continue experimenting"]
    G -->|Yes| I["Review & canary in staging"]
    I --> J["Monitor production; keep baseline rollback ready"]
```

A practical decision rubric:

| Criterion | Pre-Measurement Target | Action if Failed |
| --- | --- | --- |
| Coverage | All expected hosts checked. | Reject. |
| Correctness | All mandatory post-checks pass. | Reject. |
| Reliability | No error/timeout increase beyond approved budget. | Reject or investigate. |
| Idempotency | Zero unintended changes on re-run. | Investigate before rollout. |
| Controller peak load | CPU/RAM/FD stay under policy ceilings. | Lower concurrency or scale capacity deliberately. |
| Managed nodes / shared services | Health/SLOs remain within thresholds. | Halt test or roll back. |
| Speed gain | Consistent gain across runs worth added complexity. | Optionally stay on baseline. |
| Recoverability | Tested aborts/rollbacks for tuned flags and batching. | Not ready for broad rollout. |

**Do not treat sample thresholds as built-in Ansible defaults.** "Zero unreachable hosts" may be mandatory for production deploys, while long audits over unstable networks may follow different SLOs. Always **lock acceptance criteria before learning whether the candidate ran faster or slower**.

## 12. Automating Evaluation in CI/CD or Controller

A performance-validation pipeline can use two tracks:

### Fast Track for Pull Requests

1. Syntax/lint: playbooks and roles remain valid.
2. Small unit/verification checks: variables, Jinja2 configs, and simulated outputs match expectations.
3. Lab functional tests: convergence, verification, and idempotency.
4. Relative timing checks against baseline on a stable lab runner if data is reliable.

### Broad Track for Nightly or Pre-Release

1. Multi-run benchmarks across a representative lab inventory.
2. Coverage across OSes, SSH latencies, weak/strong hosts, and injected failure cases.
3. Resource capture (CPU/RAM/I/O/network/SSH) across controller, EE, and targets.
4. Concurrency impact tests against APIs/backends and service SLOs.
5. Acceptance gate sign-off, peer review, and canary/rollback plan.

In AWX/Automation Controller, record the exact **job template, project revision, inventory, credential scope, and EE image digest**. If job A uses a different image or collection than job B, you are no longer testing a single variable. You can collect job event/task durations, telemetry, and secret-scrubbed logs, keeping start/end boundaries consistent across comparisons.

**Never rely solely on the `ansible-playbook` exit code.** A job can exit `0` with `changed>0`, incomplete task checks, or missing business-logic assertions. Pair structured reports with post-condition verification to make decisions.

### Protecting Secrets During Benchmarks

Benchmarks often generate more logs than routine runs. Keep protections like `no_log: true` and `diff: false` on credential-bearing tasks, never turn on `-vvv`/`ANSIBLE_DEBUG` in production just for profiling, and never pass Vault passwords on command lines or in artifact names. Keep reports aggregated—never dump full `hostvars` or sensitive task results.

When enabling fact caches, profiling callbacks, or extra plugins, audit permissions and data retention. Performance optimization must never trade away secret hygiene or relax IAM controls.

## 13. Common Mistakes in Performance Conclusions

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Comparing run A installing packages vs. run B all `ok`. | Different workloads. | Reset to identical initial state before each run. |
| Claiming "faster" after narrowing `--limit`. | Dropping hosts is not optimization. | Keep identical host set and task counts. |
| Reading only wall-clock time. | Hides overloaded resources or SLO degradation. | Track CPU/RAM/SSH/I/O and target services. |
| Measuring only controller CPU. | Bottleneck may sit on managed nodes, bastion, API, or registry. | Observe the entire execution path. |
| Trusting recap `failed=0` alone. | Does not prove files, permissions, services, or data are right. | Run independent post-condition checks. |
| Raising `forks` while forgetting `serial`/`throttle`. | Effective concurrency never increased as expected. | Record all three parameters and strategy. |
| Switching to `strategy: free` on cluster-coordinated tasks. | Breaks cross-host synchronization. | Test cross-host invariants and dependency ordering. |
| Disabling facts for speed while `when` still reads them. | Tasks skip wrongly or throw undefined errors. | Audit fact dependencies and test across OSes. |
| Treating `--check` as real execution. | Modules may skip or omit dependent side effects. | Run live in lab and verify. |
| Enabling pipelining regardless of `sudo` policy. | `become` may fail or violate security rules. | Test in lab, review permissions, never relax blindly. |
| Computing p95 from two runs. | Sample size is far too small. | Repeat runs; report full distribution or variance. |
| Ignoring OOM because the job exited. | EE containers may throttle or disrupt co-located workloads. | Inspect cgroups and shared host metrics. |

## 14. Post-Optimization Acceptance Checklist

- [ ] Defined the **exact single change** being tested: `forks`, `strategy`, `serial`, `throttle`, facts, caching, or pipelining.
- [ ] Held Git revision, inventory, variables, Ansible/collections/EE, and credential scope constant between baseline and candidate.
- [ ] Verified `--syntax-check`, `--list-hosts`, and target host counts.
- [ ] Explicitly classified the workload as **converged run** or **change-applying run**, never mixing the two.
- [ ] Executed multiple runs, alternated order, and recorded background load.
- [ ] Captured wall time/task durations, completion rate, and timing variance.
- [ ] Captured controller/EE CPU, RAM, processes, and FDs—not just a single parent process.
- [ ] Captured SSH/network/API metrics, managed node health, and dependent service status.
- [ ] Confirmed zero increase in timeouts, `failed`/`unreachable`, or unintended skipped tasks.
- [ ] Verified every target host meets post-conditions rather than trusting recap alone.
- [ ] Re-ran to verify idempotency and convergence stability.
- [ ] Tested cluster-wide invariants and availability when changing `strategy`/`serial`/`throttle`.
- [ ] Tested across OSes/hosts needing facts when disabling `gather_facts` or enabling caching.
- [ ] Verified `become` and connection policies when enabling pipelining/SSH optimizations.
- [ ] Confirmed logs, callbacks, telemetry, and reports leak no Vault or inventory secrets.
- [ ] Established GO/HOLD/REJECT criteria with a rollback path back to baseline.
- [ ] Saved benchmark results and decision records for future optimization comparisons.

**Conclusion:** evaluating Ansible performance is not about finding the largest `-f` flag or the fastest strategy. An optimization worth keeping must **do the exact same work more accurately or faster without increasing operational risk**. Only when a DevOps team measures real host state, idempotency, reliability, and resource cost end-to-end do they have solid evidence to promote changes from lab to staging and production consistently.

### Official Documentation References

- [Ansible — Strategies, forks, serial, throttle, and playbook control](https://docs.ansible.com/projects/ansible/latest/playbooks_strategies.html)
- [Ansible — Configuration settings: DEFAULT_FORKS, ANSIBLE_PIPELINING, gathering, and cache](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbooks_checkmode.html)
- [Ansible — Asynchronous actions and polling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_async.html)
- [Ansible — Fact caching and gathering](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — ansible.builtin.slurp](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html)
