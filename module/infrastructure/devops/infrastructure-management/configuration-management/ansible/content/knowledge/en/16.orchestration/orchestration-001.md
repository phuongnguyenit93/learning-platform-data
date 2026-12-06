# Understanding linear, free Strategies and Progress Order Across Hosts

When a playbook runs on multiple machines, Ansible must decide **which host executes the next task and when that host moves on to the subsequent task**. This decision directly affects when configurations are updated, services are restarted, health checks run, and errors are handled across machines.

Ansible provides strategy plugins to orchestrate task flow. The two most commonly used strategies are **`linear`** and **`free`**:

- **`linear`** is the default strategy. Hosts in the same batch progress through the task list step by step; Ansible moves on to the next task after participating hosts have completed the current task.
- **`free`** allows each host to advance as fast as it can without waiting for other hosts to finish the same task before proceeding.

An execution strategy is not the same as host priority order in inventory. It controls **the pace of progression between tasks**, while `order`, `serial`, `forks`, and `throttle` affect how hosts are selected, how batches are split, and the level of parallelism.

This lesson belongs to the **Orchestration** chapter of the Ansible infrastructure configuration automation module. After this lesson, you can choose a strategy based on deployment requirements, distinguish task order from host order, design batch rollouts, anticipate impacts on handlers and failures, and verify behavior on a lab inventory before operating across many machines.

## 1. How does Ansible orchestrate multiple hosts?

A play typically identifies a host group using `hosts`, then runs tasks in their declared order. When a play targets multiple hosts, Ansible can execute tasks across multiple hosts concurrently within the `forks` limit.

Example:

```yaml
---
- name: Cau hinh nhom web
  hosts: web
  tasks:
    - name: Kiem tra ket noi
      ansible.builtin.ping:

    - name: Tao thu muc ung dung
      ansible.builtin.file:
        path: /tmp/demo-app
        state: directory
```

If the inventory has three hosts `web01`, `web02`, and `web03`, the play applies that task list to that host set. The orchestration question is: **At what point does Ansible tell a host to move from the ping task to the directory creation task?**

### 1.1. Task order and host order are two different concepts

- **Task order**: the order of tasks in the playbook. For example, checking connectivity first, updating files next, and restarting the service last.
- **Host order**: the order in which hosts are selected or processed within a batch. This can be influenced by inventory, `order`, and execution limits.
- **Execution strategy**: the rule determining whether hosts progress through tasks synchronously or independently.
- **Batching**: how the host set is divided into groups using `serial`.

For example, declaring task A before task B in a playbook does not mean Ansible must finish every task on `web01` before starting any task on `web02`. With `linear`, tasks are synchronized across hosts in the batch; with `free`, each host can advance to the next task earlier.

### 1.2. High-level orchestration model

```text
Inventory + host pattern
          |
          v
      Select hosts
          |
          v
  Split batches (serial)
          |
          v
   Play strategy plugin
       /          \
      /            \
  linear           free
    |                |
 Task N on        Each host
 hosts in         advances through
 the batch        tasks at its own pace
    |                |
 Wait for         Do not wait for
 participating    other hosts to finish
 hosts to finish  the same task
 current task
    \                /
     \              /
      Handlers / end
```

This diagram is a high-level model. The number of hosts executing concurrently is also constrained by `forks`, `throttle`, connection state, and batch splitting. Hosts that have failed or are unreachable also do not continue like normal hosts.

## 2. The linear strategy: task-by-task synchronization

### 2.1. How it works

`linear` is Ansible's default strategy if a play does not specify another strategy.

With a batch consisting of `web01`, `web02`, and `web03`, the conceptual sequence is:

```text
Task 1: ping
  web01 ----+
  web02 ----+---- task 1 complete
  web03 ----+
                 |
                 v
Task 2: deploy file
  web01 ----+
  web02 ----+---- task 2 complete
  web03 ----+
                 |
                 v
Task 3: verify configuration
  web01 ----+
  web02 ----+---- task 3 complete
  web03 ----+
```

Hosts can run tasks concurrently; `linear` does not mean running sequentially one host at a time. The key point is that participating hosts in the batch **are synchronized at the boundary between tasks**.

If `web01` finishes task 1 quickly while `web02` is still processing, `web01` waits at the task boundary before moving to task 2 in the same batch. This is useful when steps must maintain a consistent cadence across a group of hosts.

### 2.2. Explicit declaration

```yaml
---
- name: Cap nhat nhom web theo tung buoc
  hosts: web
  strategy: linear

  tasks:
    - name: Kiem tra ket noi
      ansible.builtin.ping:

    - name: Tao thu muc phat hanh
      ansible.builtin.file:
        path: /tmp/release-demo
        state: directory
        mode: "0755"
```

Omitting `strategy` also defaults to `linear` under standard configuration. Writing it explicitly is helpful when the playbook serves as operational documentation and the team wants to make the orchestration decision clear.

### 2.3. Advantages and limitations

| Aspect | Linear |
| --- | --- |
| Task cadence | Hosts in the batch are synchronized per task |
| Tasks with inter-step dependencies | Easy to reason about state ordering across the host group |
| Fast and slow hosts | Fast hosts may wait for slow hosts at task boundaries |
| Impact of one failing host | The failed host stops per error rules; other hosts can continue if the play is not halted by policy |
| Best suited for | Phased deployments, configurations requiring task synchronization, operations that need clear visibility |
| Limitations | A single slow host can delay task transitions for the remaining hosts |

Use `linear` when you need a **task-level synchronization point** across hosts in the same batch—for example, all hosts must complete a preparation step before the next verification step begins.

## 3. The free strategy: each host advances independently

### 3.1. How it works

With `free`, each host can execute the next task as soon as that host itself finishes the current task. A host does not need to wait for the remaining hosts to complete the same task.

```text
                    Task 1          Task 2          Task 3
web01 (fast)   ------ ping ---------- copy ---------- check --->
web02 (medium) ------ ping ----------- wait/copy ----- check --->
web03 (slow)   ------ ping ---------------------------- copy -- check --->
                   each host progresses at its own speed
```

For example, `web01` finishes the check quickly and moves on to copying files while `web03` is still completing the first task. At the same point in time, hosts may be on **different tasks** of the same play.

When a host runs ahead, it still follows the playbook's task order for that host itself. `free` does not reorder tasks and does not run a later task before an earlier task on the same host.

### 3.2. Declaring free

```yaml
---
- name: Xu ly cac host doc lap
  hosts: workers
  strategy: free

  tasks:
    - name: Thu thap thong tin host
      ansible.builtin.command:
        argv: [hostname]
      register: host_name
      changed_when: false

    - name: Ghi nhan thong tin
      ansible.builtin.debug:
        msg: "Da kiem tra {{ host_name.stdout }}"
```

The second task on a host only runs after the first task on that same host finishes. However, `worker01` may already be running the second task while `worker02` is still running the first task.

### 3.3. Advantages and limitations

| Aspect | Free |
| --- | --- |
| Task cadence | Each host advances independently |
| Fast hosts | Do not wait for other hosts at task boundaries |
| Slow hosts | Do not hold back fast hosts at a shared task barrier |
| Synchronization across hosts | Does not guarantee hosts are on the same task at the same time |
| Best suited for | Host-independent tasks, checks/data collection, workloads not requiring tight cross-machine coordination |
| Limitations | Harder to reason about group-wide state at a given moment; logic requiring hosts to finish an earlier step together may not fit |

`free` does not automatically make tasks faster on individual hosts. It primarily **reduces synchronization wait time** between hosts with different speeds. Total play completion time still depends on system load, network, parallelism limits, and the slowest task.

## 4. Comparing linear and free through an example

Suppose a play has two tasks:

1. `prepare`: completion times for three hosts are 2, 7, and 3 seconds respectively.
2. `configure`: each host takes 2 seconds.

With `linear`, the configure task starts on the batch only after participating hosts have completed `prepare`. With `free`, a host that finishes `prepare` can start `configure` immediately.

> Illustrative hypothetical timings, not actual performance measurements.

```text
                 0s      2s      4s      7s      9s
LINEAR
web01 prepare    [--]    wait............... [-- configure --]
web02 prepare    [-------].................. [-- configure --]
web03 prepare    [---]   wait............... [-- configure --]

FREE
web01 prepare    [--][-- configure --]
web02 prepare    [-------][-- configure --]
web03 prepare    [---]  [-- configure --]
```

These timestamps only illustrate wait relationships. Ansible can run modules concurrently within `forks` limits; connection latency, parsing overhead, and scheduler timing will cause actual timings to differ.

### 4.1. When is linear a better fit?

- Configuration steps need to form clear phases across a group of hosts.
- You want verification tasks to start only after the preparation task has completed across the batch.
- Observing output stage by stage and handling errors are easier when hosts move in lockstep.
- A slow host should be treated as a signal to delay the next phase of the batch.

### 4.2. When is free a better fit?

- Hosts operate independently with no requirement to wait for each other between tasks.
- There are significant processing-time differences across hosts.
- Subsequent tasks depend only on results from prior tasks **on the same host**.
- You accept that hosts may be at different stages at the same moment.

### 4.3. Do not choose free solely for speed

If a task on `web01` modifies a shared database schema while a task on `web02` deploys an application depending on that schema, letting hosts advance independently can produce an inconsistent state. That is a **deployment ordering and dependency** problem, not merely a speed issue.

For cross-host dependencies, consider splitting into phased plays, using `serial`, adding health checks, orchestrating via a dedicated system, or designing an explicit synchronization point. Switching the strategy to `linear` only creates task-level synchronization within a batch; it does not automatically resolve every business dependency between hosts.

## 5. Limiting concurrent hosts with forks

Strategy decides **how hosts progress through tasks**; `forks` limits the number of Ansible worker processes running in parallel.

Example on the command line:

```bash
ansible-playbook -i inventory.ini site.yml --forks 10
```

Or configured in `ansible.cfg`:

```ini
[defaults]
forks = 10
```

Ansible's common default is 5 forks if not otherwise configured. Check the effective value for your execution environment, because `ansible.cfg`, environment variables, and CLI options can affect configuration.

| Forks | Impact |
| --- | --- |
| Low | Fewer concurrent connections, lighter load, but rolling out many hosts may take longer |
| High | Can process more hosts simultaneously, but increases load on CPU, memory, network, SSH, and target services |
| Exceeding host capacity | Can cause overload, timeouts, locks, or resource errors |

Increasing `forks` does not change the synchronization semantics of `linear` or `free`. For example, `linear` with 20 hosts and 5 forks still progresses through tasks under batch coordination; `free` with the same forks still lets finished hosts move ahead, but total concurrent execution processes remain capped.

## 6. serial: splitting rollouts into batches

`serial` limits the number of hosts processed in each pass of a play. It is useful when updating services that must maintain sufficient serving capacity or when you want to test on a small subset first.

Example:

```yaml
---
- name: Rolling update nhom web
  hosts: web
  serial: 2
  strategy: linear

  tasks:
    - name: Cap nhat ung dung
      ansible.builtin.debug:
        msg: "Cap nhat {{ inventory_hostname }}"

    - name: Kiem tra sau cap nhat
      ansible.builtin.debug:
        msg: "Health check {{ inventory_hostname }}"
```

If there are 5 hosts, the play is split into batches of 2, 2, and 1 host. With `linear`, hosts in each batch synchronize per task; once the current batch completes the play according to the rules, Ansible moves to the next batch.

### 6.1. serial can be declared as percentages

Example:

```yaml
serial:
  - 1
  - "20%"
  - "100%"
```

A `serial` list specifies batch sizes in order; when the final batch is declared as a percentage, the actual host count is computed from the remaining hosts and Ansible's division rules. Do not just look at a percentage string and calculate a number mentally without accounting for Ansible's rounding and remaining host count.

You can use fixed numbers or percentages based on group size. Choosing small batches at first helps limit the blast radius; increase the size after obtaining evidence that verification steps pass.

### 6.2. Combining serial with the free strategy

`serial` and `strategy` operate at two different levels:

- `serial` determines **which hosts belong to the batch currently being processed**.
- `strategy` determines **how hosts within the batch progress through tasks**.

With `strategy: free` and `serial: 2`, the two hosts in a batch can still advance independently. Only when the batch finishes according to play rules does Ansible move to the next batch. Test this combination if your rollout requires strict stop/check points.

## 7. order: choosing host order from inventory

The play keyword `order` controls how host order is chosen within the selected host set. Common values include:

| Value | Meaning |
| --- | --- |
| `inventory` | In the order provided by inventory |
| `reverse_inventory` | Reverse of the inventory order |
| `sorted` | Sorted alphabetically by hostname |
| `reverse_sorted` | Reverse-sorted by hostname |
| `shuffle` | Shuffled order |

Example:

```yaml
- name: Thu tu host co the du doan
  hosts: web
  order: sorted
  strategy: linear
  tasks:
    - name: Bao cao host
      ansible.builtin.debug:
        var: inventory_hostname
```

`order: sorted` selects hosts in alphabetical name order. However, that **does not mean** tasks on the first host must finish the entire play before tasks on the second host run. With `linear`, hosts in the batch still run each task under the synchronization mechanism.

With `order: shuffle`, the order can differ between runs. Do not use `shuffle` when the system has specific host-priority rules or requires reproducible deployment order.

## 8. throttle: limiting parallelism for a single task

`throttle` limits how many hosts can execute concurrently **for the task it is applied to**, within other concurrency limits such as `forks` and batches.

Example:

```yaml
tasks:
  - name: Goi dich vu API ben ngoai voi gioi han nho
    ansible.builtin.uri:
      url: https://api.example.invalid/maintenance
      method: POST
      status_code: 200
    throttle: 1
```

`throttle: 1` requires this task to run on at most one host at a time. This is a syntax example; the `example.invalid` endpoint is a documentation-reserved domain, not a real service.

| Mechanism | Limit scope |
| --- | --- |
| `forks` | Maximum Ansible workers for the playbook run |
| `serial` | Number of hosts in a play batch |
| `throttle` | Concurrency level for a specific task |

These limits work together. Increasing `forks` does not override `serial` or `throttle` limits; lowering `throttle` can make a task slower while protecting an API, database, or load-constrained service.

## 9. Impact on failures and handlers

### 9.1. A failed host does not mean the entire play stops immediately

When a host encounters a task failure, Ansible normally marks that host as failed and does not continue normal tasks on it like successful hosts. Other hosts may continue depending on the active strategy and failure policy.

If broader stopping behavior is needed, consider mechanisms such as:

- `any_errors_fatal: true`: stops the play per policy when a fatal error occurs.
- `max_fail_percentage`: sets the allowed failure threshold in a play/batch per Ansible rules.
- `block/rescue/always`: recovers or performs cleanup at the task level.
- `ignore_errors`: ignores certain task errors to continue, though it is not a substitute for failure policy design.

These mechanisms do not replace the strategy; they work together to decide how the system reacts when a task fails.

### 9.2. Handlers are processed per host

A task on `web01` changing and notifying a handler does not mean the handler also runs on `web02`. Handler notifications are tracked per host. With `linear`, handlers are typically flushed at the batch/play handler boundary; with `free`, a host can reach its own handler processing point without waiting for other hosts to finish prior tasks together.

If a host fails after notifying a handler, the handler does not normally run on that host by default; `force_handlers` can change behavior for already-notified handlers, though it cannot overcome an unreachable host. Before enabling `force_handlers`, understand whether reloading/restarting after a failure is safe.

### 9.3. run_once and free

`run_once: true` asks for a task to run only once on a selected host within the play/batch context. With `serial`, this behavior must be understood within the scope of the batch currently being processed; do not assume it runs strictly once across all batches.

In addition, a `run_once` task under the `free` strategy does not provide cross-host synchronization semantics like `linear`; Ansible may warn that `run_once` is not supported as expected with `free`, and the task may be applied per host. If an operation must run strictly once before a rollout, split it into a separate play targeting the appropriate control group or design an explicit lock/leader mechanism rather than relying on `run_once` under `free`.

## 10. Common misconceptions about ordering

| Misconception | Reality |
| --- | --- |
| Linear means finishing host 1 completely before starting host 2 | Linear synchronizes per task within a batch; hosts can still run concurrently |
| Free reverses task order | Free preserves task order per host, while hosts advance independently |
| The first host in inventory always finishes first | You cannot infer that solely from inventory order |
| Increasing forks makes free infinitely fast | Forks only caps concurrent workers; resources and connections still have limits |
| Serial replaces strategy | Serial splits batches; strategy still governs task cadence within each batch |
| Order sorted guarantees sequential per-host deployment | It orders host selection; it does not force completing the entire play one host at a time |
| A changed task on one host triggers handlers on every host | Handlers run only on hosts that were notified and remain eligible |
| Free means a safer rollout | Free can put hosts at different stages; dependencies must be evaluated |
| run_once always runs strictly once under every strategy | You must account for serial and strategy; under free, do not rely on run_once for shared orchestration |

The key is to separate **host selection order**, **concurrent host count**, **batch boundaries**, and **inter-task synchronization**. These four factors are often conflated when evaluating multi-host playbooks.

## 11. Hands-on lab: observing linear and free on a lab inventory

The following lab simulates hosts using local connections so you can inspect playbook structure without remote VMs. Because each logical host can point to the same localhost, this is a **task-flow simulation**, not a benchmark for real load or timing across multiple physical machines.

### 11.1. Inventory

Create `inventory.ini`:

```ini
[lab]
node_a ansible_connection=local
node_b ansible_connection=local
node_c ansible_connection=local
```

### 11.2. Playbook linear.yml

```yaml
---
- name: Quan sat linear
  hosts: lab
  gather_facts: false
  strategy: linear
  order: inventory

  tasks:
    - name: Ghi nhan buoc 1
      ansible.builtin.debug:
        msg: "step=prepare host={{ inventory_hostname }}"

    - name: Ghi nhan buoc 2
      ansible.builtin.debug:
        msg: "step=configure host={{ inventory_hostname }}"

    - name: Ghi nhan buoc 3
      ansible.builtin.debug:
        msg: "step=verify host={{ inventory_hostname }}"
```

With `linear`, you will observe step-by-step logical ordering: the `prepare` task across the batch is processed before `configure` for the batch, followed by `verify`. Output line order among hosts may interleave depending on display handling; what to observe is the task transition boundary.

### 11.3. Playbook free.yml

```yaml
---
- name: Quan sat free
  hosts: lab
  gather_facts: false
  strategy: free
  order: inventory

  tasks:
    - name: Ghi nhan buoc 1
      ansible.builtin.debug:
        msg: "step=prepare host={{ inventory_hostname }}"

    - name: Ghi nhan buoc 2
      ansible.builtin.debug:
        msg: "step=configure host={{ inventory_hostname }}"

    - name: Ghi nhan buoc 3
      ansible.builtin.debug:
        msg: "step=verify host={{ inventory_hostname }}"
```

With very fast `debug` tasks, the output may still look almost identical to `linear`. That **does not prove free isn't working**; you need tasks with differing durations on real hosts or a lab with controlled delays to observe faster hosts pulling ahead.

### 11.4. Observing differences using delays

On separate Linux lab VMs, you can add a command task that simply sleeps for different durations:

```yaml
- name: Tao do tre rieng cho tung host
  ansible.builtin.command:
    argv:
      - sleep
      - "{{ hostvars[inventory_hostname].lab_delay | string }}"
  changed_when: false
```

Declare the `lab_delay` variable per host in inventory—for example, 1, 5, and 2 seconds. The `sleep` command only waits without modifying configuration. The next task prints the timestamp and hostname for comparison.

Do not run three local hosts pointing to one machine to draw conclusions about real performance; use three separate lab VMs if you want to observe differences between hosts. Ansible's output buffering and callback rendering can also cause log line ordering not to reflect exact task start times. For stricter verification, record timestamps from each managed node or inspect timestamped logs on the hosts.

### 11.5. Experimenting with serial and throttle

Replace the play with:

```yaml
- name: Quan sat rollout tung batch
  hosts: lab
  serial: 2
  strategy: linear
  tasks:
    - name: Bao cao batch
      ansible.builtin.debug:
        msg: "batch host={{ inventory_hostname }}"
```

You can add `throttle: 1` to a task to restrict how many hosts run that task at once. Observe that `serial` changes the host set of the batch while `throttle` limits parallelism at the task level.

### 11.6. Running checks

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini linear.yml --syntax-check
ansible-playbook -i inventory.ini linear.yml
ansible-playbook -i inventory.ini free.yml --syntax-check
ansible-playbook -i inventory.ini free.yml
```

The lab uses only `debug` and sleep commands in the extended example. There are no service restarts or system file edits.

## 12. Common orchestration errors and troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Playbook appears to run sequentially despite high forks | Play uses small `serial`, low `throttle`, or task dependencies | Check play `strategy`, `serial`, task `throttle`, and connectivity |
| Fast hosts wait for a long time | `linear` strategy is synchronizing at the current task | Determine whether a barrier is truly needed; consider `free` for independent tasks |
| `free` produces out-of-sync host states | Inherent behavior of the `free` strategy | Check cross-host dependencies; split plays or use `linear`/`serial` |
| Log output does not match inventory order | Hosts run in parallel or under `free` strategy | Correlate with timestamps and `inventory_hostname`; do not infer timing from line order alone |
| Some hosts skip subsequent tasks | Hosts failed/unreachable or were dropped from the play | Inspect task failures and individual host states |
| Batch rollout differs from expectations | Incorrect `serial`, `order`, or host pattern | Run `--list-hosts`, inspect inventory and `serial` config |
| API task still gets called concurrently multiple times | Missing `throttle`, or `forks`/batch size is too large | Use `throttle`, reduce `forks` or `serial` |
| Handlers run at unexpected times | Flush points, strategy, and batch boundaries affect handlers | Review `notify`, handlers, `flush_handlers`, and per-host output |
| `run_once` executes multiple times across batches | `serial` splits the play into multiple batches; task runs per batch | Split into a one-time play or use dedicated orchestration design |
| `free` combined with `run_once` causes warnings/unexpected behavior | `free` does not synchronize hosts to enforce `run_once` like `linear` | Do not rely on `run_once` in `free`; move the task to an appropriate play |
| Check mode does not reflect completion time | Check mode only simulates tasks as supported by modules | Evaluate strategy on a real lab; do not use check mode for performance testing |
| Hosts lose connectivity mid-rollout | Network, SSH, or timeout issues | Inspect the specific host; tune timeouts/retries based on root cause rather than blindly raising `forks` |

Follow this troubleshooting sequence:

```text
Does the host pattern select the right hosts?
            |
            v
Does serial split batches as intended?
            |
            v
Is strategy linear or free?
            |
            v
How are forks and throttle constraining execution?
            |
            v
Which host is on which task / which host failed?
            |
            v
Are handlers and error policies affecting flow?
            |
            v
Correlate timestamped logs on the hosts
```

Do not conclude a strategy is wrong based solely on on-screen output order. When multiple hosts execute concurrently, callbacks may render results in ways that interleave log lines.

## 13. Guidelines for choosing a strategy in real deployments

| Scenario | Strategy / recommendation |
| --- | --- |
| Configuring web servers with phased dependent steps | `linear`; add `serial` if blast-radius limits are needed |
| Collecting independent facts across a large fleet | `free` can be used when steps are independent and output need not be synchronized |
| Updating a cluster that must keep nodes available | `linear` + `serial` works well for batching and checkpoints; still requires health checks and a rollback plan |
| Calling a rate-limited API | Add `throttle` to the relevant task; tune `forks`/batch size |
| An operation that must run strictly once before rollout | Split into a separate play or use a leader/lock mechanism; avoid relying on `run_once` under `free` |
| Hosts must all finish checks before releasing the next phase | `linear` within a batch or split into phased plays |
| Independent hosts with wide variance in processing time | `free` can reduce wait time after verifying there are no cross-host dependencies |

Before choosing a strategy, answer:

1. Does the next task depend only on results on the **same host** or on other hosts?
2. Must all hosts in the batch finish the prior step before the next step begins?
3. How many hosts can run concurrently without overloading services?
4. If one host fails mid-rollout, can the remaining hosts continue or must execution stop?
5. At which phases must handlers, database migrations, load balancers, and health checks be coordinated?
6. Can actual execution order be reproduced and observed via timestamped logs?

## 14. Self-check exercises

**Question 1.** Which strategy is the default and synchronizes hosts in a batch task by task?

**Answer:** `linear`.

**Question 2.** With `strategy: free`, does a host that finishes task 1 have to wait for every other host to finish task 1 before running task 2?

**Answer:** No. A host can advance independently at its own pace as long as it follows task order on that host itself.

**Question 3.** Does `forks: 20` mean a play always runs on exactly 20 hosts concurrently?

**Answer:** No. It is a worker cap; the actual count also depends on host count, `serial`, `throttle`, connections, and resources.

**Question 4.** Does `serial: 2` replace strategy?

**Answer:** No. `serial` splits hosts into batches; `strategy` decides how hosts within a batch progress through tasks.

**Question 5.** Does `order: sorted` mean Ansible finishes the entire play on the first host before moving to the second host?

**Answer:** No. It affects host selection order; with `linear`, tasks still synchronize across hosts in the batch.

**Question 6.** If an API allows only one mutating request at a time, which parameter limits concurrency for that API-calling task?

**Answer:** `throttle: 1`, while also considering `forks` and `serial`.

**Question 7.** Why should you not rely on `run_once` to run a single migration in a play using `free`?

**Answer:** `free` does not create a synchronization barrier across hosts to guarantee the intended `run_once` semantics; split the play or use an appropriate leader/lock mechanism instead.

**Question 8.** Output from `free` shows host B printing the `verify` task before host A. Can you conclude the playbook's task order was inverted?

**Answer:** No. Each host preserves its own task order; only progress across hosts differs.

## 15. Checklist before choosing a strategy

- [ ] Analyzed dependencies between tasks on the same host and across hosts.
- [ ] Decided whether task-level synchronization boundaries are required.
- [ ] Chose `linear` for flows needing batch synchronization or `free` for independent hosts.
- [ ] Determined `serial` and batch sizes appropriate for serving capacity.
- [ ] Set `forks` aligned with control node, network, and managed node resources.
- [ ] Applied `throttle` to tasks calling concurrency-limited systems where needed.
- [ ] Understood that `order` only controls host selection, not per-host full-play completion order.
- [ ] Reviewed the impact of failures, `any_errors_fatal`, `max_fail_percentage`, handlers, and `force_handlers`.
- [ ] Checked `run_once` combined with `serial`/`free` and separated one-time operations when needed.
- [ ] Tested the strategy on a lab inventory and verified hostname/timestamped logs.
- [ ] Tested small batches, verified health, and prepared error-handling procedures before broad rollout.
- [ ] Avoided inferring execution order solely from output line order or inventory hostnames.

**Remember:** `linear` synchronizes host progress per task within a batch; `free` lets each host advance at its own pace. `serial` selects rollout batch sizing, `order` determines host selection order, and `forks` and `throttle` cap parallelism. By keeping these mechanisms distinct and testing cross-host dependencies, you can design faster deployment playbooks while maintaining control over change timing and operational risk.
