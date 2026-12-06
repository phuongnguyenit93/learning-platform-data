# Using run_once and Recognizing Per-Batch Behavior with serial

## 1. Lesson Objectives

When deploying configurations to a cluster, not every task should run on every machine. Some operations only need to run once for a group—for instance, creating a deployment record, invoking a shared preparation step, or aggregating a result used by nodes in the same batch. Ansible provides the `run_once` keyword to run a task on a single selected host within the current execution scope.

However, when a play uses `serial`, Ansible divides the host list into multiple **batches**. In that case, `run_once` means once **per batch**, not once for the entire play. Misunderstanding this point can cause migrations, notifications, release markers, or shared operations to repeat unintentionally.

This lesson belongs to the **Orchestration** chapter of the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module. After this lesson, you will be able to:

1. Explain how `run_once` and `serial` interact.
2. Distinguish "once per batch" from "once per play."
3. Use `ansible_play_batch`, `ansible_play_hosts`, and `ansible_play_hosts_all` to inspect host scope.
4. Understand how `register` results and facts from a `run_once` task are shared within a batch.
5. Distinguish `run_once` from `delegate_to: localhost` and a separate play running on `localhost`.
6. Choose safe orchestration approaches for shared tasks, migrations, health checks, and multi-host rollouts.

> **Practical rule:** before placing `run_once: true` on an operation with side effects, clarify whether "once" means per batch, per play, or across the entire workflow.

## 2. What is `run_once`?

`run_once` is a **task keyword** instructing Ansible to execute a task on one selected host rather than executing it separately on every host in the task's scope. With the standard `linear` strategy, the task is selected to run on the first eligible host in the current batch. Task results and facts are applied to active hosts within that same batch.

Example play without `serial`:

```yaml
---
- name: Lấy một mã build dùng chung cho play
  hosts: app_servers
  gather_facts: false

  tasks:
    - name: Tạo mã triển khai một lần
      ansible.builtin.command:
        argv:
          - /usr/local/bin/create-release-id
      register: release_id
      run_once: true
      changed_when: false

    - name: Hiển thị mã đã nhận
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} dùng release {{ release_id.stdout }}"
```

In this play, without `serial` or special strategy behavior, the release ID creation task runs only once on the selected host. The `release_id` variable can be used by hosts within the scope where the task result is applied.

The `create-release-id` command is merely a hypothetical example. `changed_when: false` is appropriate only if the tool genuinely reads or creates external data without modifying the host in a way Ansible should report. Do not use this flag to hide a deployment step that actually altered state.

### What `run_once` does not mean

- It does not mean running on the controller. Without delegation, the task still runs on the **selected managed host**.
- It does not mean running once across all plays or all workflow executions.
- It does not automatically make an operation safe to retry or idempotent.
- It does not lock out other concurrently running Ansible jobs.
- It does not replace transactions, distributed locks, leader election, or idempotency keys in external systems.

## 3. `serial` splits a play into batches

`serial` specifies how many hosts are processed in one wave/batch before Ansible moves to the next batch. For example, with five hosts and `serial: 2`:

```yaml
---
- name: Triển khai ứng dụng từng nhóm hai máy
  hosts: app_servers
  serial: 2

  tasks:
    - name: Hiển thị batch hiện tại
      ansible.builtin.debug:
        msg: "{{ ansible_play_batch }}"
```

Suppose the inventory and host order are:

```text
app01
app02
app03
app04
app05
```

Ansible will process these batches:

| Batch | Hosts in batch | Size |
| --- | --- | ---: |
| 1 | app01, app02 | 2 |
| 2 | app03, app04 | 2 |
| 3 | app05 | 1 |

The final batch may be smaller than the `serial` value when fewer hosts remain. With `serial: 2`, tasks execute in turns of two hosts, finishing the current batch before advancing to the next.

`serial` also supports percentages and lists of batch sizes per the Playbook Keywords/Strategies documentation. When using percentages, actual sizes depend on total host count and Ansible's minimum rounding rules. For critical rollouts, inspect the actual host order and batches rather than assuming from expected counts.

## 4. Combined behavior: `run_once` in a play with `serial`

This is the core topic of the lesson.

When a play divides batches using `serial`, `run_once` only runs on one host **within the current batch**. When the next batch begins, the `run_once` task becomes eligible to execute once again in the new batch.

Example with five hosts, `serial: 2`, and a `run_once` task:

```yaml
---
- name: Triển khai theo batch và tạo marker mỗi batch
  hosts: app_servers
  serial: 2
  gather_facts: false

  tasks:
    - name: Tạo marker cho batch hiện tại
      ansible.builtin.debug:
        msg: "Một lần cho batch {{ ansible_play_batch }}"
      run_once: true
```

Conceptual result:

| Batch | Host selected by task | Execution count |
| --- | --- | ---: |
| 1: app01, app02 | One host in batch 1 | 1 |
| 2: app03, app04 | One host in batch 2 | 1 |
| 3: app05 | Sole host in batch 3 | 1 |
| **Play total** |  | **3 times** |

Thus, `run_once` does not guarantee that a task runs only once across all five hosts. This is a common design mistake if the task performs a non-repeatable action, such as creating a single cluster-wide release record, running a one-time schema migration, or sending a single notification for the entire rollout.

```mermaid
flowchart TD
    A["Play targets 5 hosts, serial: 2"] --> B["Batch 1: app01, app02"]
    B --> C["run_once: runs once in batch 1"]
    C --> D["Batch 2: app03, app04"]
    D --> E["run_once: runs once in batch 2"]
    E --> F["Batch 3: app05"]
    F --> G["run_once: runs once in batch 3"]
    G --> H["Total of 3 executions in one play"]
```

### Why is this behavior useful?

Many operations need to run once per rollout wave rather than strictly once system-wide:

- Creating a marker or recording the status of a batch.
- Generating an artifact for the current group of deploying nodes.
- Running an orchestration step before the batch's health check.
- Aggregating results before allowing the next batch to proceed.
- Sending one notification per change wave.

Even so, that task must still be designed to be idempotent or have an appropriate deduplication lock, because a play may be re-run after failures or restarted by an operator.

## 5. Magic variables for observing host scope

Ansible provides useful magic variables for orchestration:

| Variable | Scope | Meaning |
| --- | --- | --- |
| `ansible_play_batch` | Current batch | List of hosts currently being processed in the active batch, containing active hosts in play context |
| `ansible_play_hosts` | Current play | List of active hosts in the play; failed or unreachable hosts are no longer included |
| `ansible_play_hosts_all` | Current play | Initial list of hosts targeted by the play, not narrowed to the current batch |
| `inventory_hostname` | Current host | Inventory alias of the host currently being processed by Ansible |
| `hostvars` | Inventory | Accesses variables/facts of other hosts when data already exists |
| `groups` | Inventory | Mapping of group names to host lists |

You can observe them with a task:

```yaml
- name: Báo cáo batch và phạm vi play
  ansible.builtin.debug:
    msg:
      current_host: "{{ inventory_hostname }}"
      current_batch: "{{ ansible_play_batch }}"
      active_hosts: "{{ ansible_play_hosts }}"
      all_target_hosts: "{{ ansible_play_hosts_all }}"
```

This runs per host if `run_once` is omitted; output repeats per host. To print only once per batch:

```yaml
- name: In thông tin batch một lần
  ansible.builtin.debug:
    msg:
      batch: "{{ ansible_play_batch }}"
      active_hosts: "{{ ansible_play_hosts }}"
      all_targets: "{{ ansible_play_hosts_all }}"
  run_once: true
```

In an example with `serial`, this task prints once per batch, letting operators observe the difference between the hosts in the batch and the full host set of the play.

### Do not confuse the batch list with the full play list

- Use `ansible_play_batch` when you need **the hosts in the current rollout wave**.
- Use `ansible_play_hosts_all` when you need **the host set initially targeted by the play**.
- Use `ansible_play_hosts` when you need **the hosts still active** at the moment the task runs.

If a host failed in an earlier batch, the play's active host list can change; do not treat it as an immutable initial snapshot. When exact workflow control is required, store an approved manifest or host list per pipeline policy.

## 6. `register` results and facts are shared within the batch

Under Ansible's behavior with `run_once`, task results and facts are applied to active hosts in the **current batch**. This lets hosts in the same batch share a common result, such as a release ID or data produced by an orchestration step.

Example:

```yaml
---
- name: Chia sẻ mã phát hành cho host trong batch
  hosts: app_servers
  serial: 2
  gather_facts: false

  tasks:
    - name: Tạo mã phát hành cho batch
      ansible.builtin.command:
        argv:
          - /usr/local/bin/create-batch-id
      register: batch_id
      run_once: true
      changed_when: false

    - name: Dùng mã phát hành
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} nhận batch id {{ batch_id.stdout }}"
```

Each batch generates an ID once, and `batch_id` is used across that batch. The next batch executes the `run_once` task again and receives the result for its corresponding turn.

Notes:

1. `register` is a task result variable, not a persistent global variable across all Ansible runs.
2. With `serial`, results are shared with hosts in the current batch; do not assume later batches receive the same result.
3. If the task is delegated, understand the task's host context and the `delegate_facts` option before concluding which host receives facts.
4. If a host is dropped due to failure or unreachability, do not assume it still receives and uses the result like active hosts.
5. If data must span multiple plays/batches, generate and store it in a clearly scoped location (such as the controller, an artifact, or an orchestration system), then pass it in a controlled manner.

### With `delegate_facts`

By default, facts gathered by a delegated task attach to the task's original host; `delegate_facts: true` changes fact assignment to the delegated host. This is separate from how `run_once` chooses the executing host. Do not enable `delegate_facts` merely to share a `register` variable; pick the right mechanism for the data needed.

## 7. `run_once` and `delegate_to: localhost` are not the same

`delegate_to` decides **where a task executes**. `run_once` decides **on how many hosts within the current scope** a task runs.

| Configuration | Selected host | Where task runs | With `serial` |
| --- | --- | --- | --- |
| Neither keyword | Each current host | Corresponding managed host | Every host in each batch |
| `run_once: true` | One host in batch | Selected host | Once per batch |
| `delegate_to: localhost` | Each current host | Control node/`localhost` | Once per host in batch; still repeats multiple times |
| `run_once: true` + `delegate_to: localhost` | One host in batch | Control node/`localhost` | One delegated execution per batch |
| Separate play `hosts: localhost` | Single `localhost` host | Control node/`localhost` | Once in the `localhost` play, independent of other plays' batches |

Easily confused example:

```yaml
- name: Gửi một lời gọi từ controller cho từng app host
  ansible.builtin.uri:
    url: https://deploy-api.example.invalid/hosts/{{ inventory_hostname }}
    method: POST
  delegate_to: localhost
```

The task above is evaluated for each original host, and every host delegates to `localhost`. `delegate_to: localhost` **does not automatically make a task run once**.

If you add `run_once: true`, it only delegates once in the current batch. With three batches, the endpoint can still receive three requests.

### When you need one execution on the controller for the entire workflow

Separate the orchestration step into its own play with `hosts: localhost`:

```yaml
---
- name: Tạo một release record cho toàn workflow
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo release record một lần
      ansible.builtin.command:
        argv:
          - /usr/local/bin/create-release-record
      register: release_record
      changed_when: false

- name: Triển khai từng batch
  hosts: app_servers
  serial: 2
  gather_facts: false

  tasks:
    - name: Triển khai ứng dụng với release id đã tạo
      ansible.builtin.debug:
        msg: "Deploy {{ inventory_hostname }} using workflow release record"
```

This example illustrates a two-play structure. To pass values between the two plays, store data with a suitable mechanism: you can set a fact on `localhost` and access it via `hostvars['localhost']` if it is in the same playbook run and context permits, or use well-managed artifacts/vars. Do not assume an app host's `register` variable automatically exists on `localhost` or across unrelated plays.

**Caution:** `hosts: localhost` creates a separate play, which does not automatically guarantee an external system processes the step once in every circumstance. If a playbook is launched concurrently in two CI jobs, both workflows can create records. For global operations, use idempotency keys, transactions, locks, or deduplicating APIs.

## 8. Running once per play using the first-host condition

Another option when a task must remain inside a play targeting multiple managed hosts is conditioning on `ansible_play_hosts_all[0]`:

```yaml
- name: Rollout với một bước toàn play
  hosts: app_servers
  serial: 2
  gather_facts: false

  tasks:
    - name: Ghi một marker cho toàn play
      ansible.builtin.debug:
        msg: "Chỉ host đầu tiên của toàn play thực hiện bước này"
      when: inventory_hostname == ansible_play_hosts_all[0]

    - name: Triển khai trên từng host
      ansible.builtin.debug:
        msg: "Triển khai {{ inventory_hostname }}"
```

The condition is evaluated per host, and only the host matching the first element of the initial host list satisfies it. Because that host belongs to the first batch when the play starts, the task executes only once during this rollout run; later batches have no host matching the condition.

**Trade-offs and limitations:**

- The ordering of `ansible_play_hosts_all` depends on the host order Ansible builds from inventory and the `order` keyword. Changing inventory or `order` changes which host executes the task.
- If the first host cannot run the task (e.g., unreachable from the start), the condition does not automatically pick a replacement host; the task may not execute at all.
- This is still a task running on the first managed host, not the controller. If it needs to run on the controller, combine with delegation while still accounting for the original host and failures.
- When a genuinely independent workflow-wide operation is needed, a separate `hosts: localhost` play is usually clearer and easier to orchestrate.

Do not mechanically combine this condition with `run_once`; `run_once` already carries batch scope and can make the condition's intent harder to read.

## 9. Host order, strategy, and determinism of the chosen host

`run_once` requires Ansible to choose one host from the eligible group. With the default `linear` strategy, tasks synchronize per task across hosts in the batch, and `run_once` applies on the first eligible host of the batch.

Host order is influenced by inventory and the `order` keyword (e.g., `inventory`, `sorted`, `reverse_inventory`, `shuffle`). Therefore, do not assume a specific host will run the task if inventory or `order` can change.

### The `free` strategy requires separate consideration

The `free` strategy allows each host to progress through tasks independently at its own speed without waiting for other hosts to finish the same task as in `linear`. Ansible documentation warns that `run_once` is not supported with the same semantics under the `free` strategy; the task may execute for every host and emit a warning.

If orchestration depends strictly on "once per batch," use an appropriate strategy and verify behavior with your installed Ansible version. Do not rely on `run_once` under `free` as a deduplication lock.

## 10. Caution with side-effecting operations

A `run_once` task can create data, send requests, alter databases, or update external systems. If the play uses `serial`, that operation can repeat once per batch; if the workflow is re-run, it can repeat again; if two workflows run concurrently, both can execute it.

| Operation type | Suitable for `run_once`? | Safety conditions |
| --- | --- | --- |
| Computing or aggregating read-only data | Usually suitable | Clear inputs and data scope |
| Creating a marker per batch | Suitable if intentional | Marker must carry a clear batch/release ID |
| Sending one notification per batch | Suitable | Message/batch identifier avoids duplicate confusion on retries |
| Creating a system-wide release record | Do not use `run_once` with `serial` if needed once per play | Use a separate controller play, idempotency key, or deduplicating API |
| Database schema migration | Do not use `run_once` per batch by default | Migration with locks/idempotency and a single workflow-wide orchestration point |
| Service restart | Usually does not need `run_once` | Per-host handlers apply changes to each node |
| Adding users/packages on each node | Do not use `run_once` | Task must run on every host and should be idempotent |
| Creating a shared artifact on controller | Can delegate or use a separate `localhost` play | Distinguish once per batch vs. once per workflow |

### Migrations and race conditions

Do not use `run_once` in place of a distributed lock. A workflow with `serial` can accidentally run a migration once per batch. A second workflow started at the same time can also run migrations in parallel. Use migration tools with transactions/locks, migration versioning, or proper idempotency mechanisms.

A common pattern:

1. A `localhost` play performs preflight checks and runs migrations once using a locking tool.
2. An application deployment play runs with `serial`.
3. Each node undergoes health checks after configuration and service updates.
4. If a batch fails, halt the rollout to investigate; do not automatically continue as if migration and deployment succeeded.

## 11. Localhost lab: observing once per batch

The lab uses `ansible.builtin.debug`, makes no API calls, and modifies no services or system configs. The goal is to observe batches and how many times `run_once` executes.

Create `run-once-serial-lab.yml`:

```yaml
---
- name: Quan sát run_once trong từng serial batch
  hosts: lab_nodes
  gather_facts: false
  serial: 2
  strategy: linear

  tasks:
    - name: Hiển thị host thuộc batch hiện tại
      ansible.builtin.debug:
        msg:
          inventory_host: "{{ inventory_hostname }}"
          current_batch: "{{ ansible_play_batch }}"
          active_play_hosts: "{{ ansible_play_hosts }}"
          all_play_hosts: "{{ ansible_play_hosts_all }}"

    - name: Đánh dấu task chạy một lần trong batch
      ansible.builtin.debug:
        msg: "run_once chạy từ host {{ inventory_hostname }} cho batch {{ ansible_play_batch }}"
      run_once: true

    - name: Task chạy trên từng host
      ansible.builtin.debug:
        msg: "Task thông thường trên {{ inventory_hostname }}"
```

Create lab inventory `lab.ini`:

```ini
[lab_nodes]
node01 ansible_connection=local
node02 ansible_connection=local
node03 ansible_connection=local
node04 ansible_connection=local
node05 ansible_connection=local
```

Node aliases are merely logical hosts; all use local connections so five real machines are not needed.

### 11.1. Check syntax and host list

```bash
ansible --version

ansible-inventory -i lab.ini --graph
ansible-playbook -i lab.ini run-once-serial-lab.yml --syntax-check
ansible-playbook -i lab.ini run-once-serial-lab.yml --list-hosts
ansible-playbook -i lab.ini run-once-serial-lab.yml --list-tasks
```

### 11.2. Run and count output

```bash
ansible-playbook -i lab.ini run-once-serial-lab.yml
```

Expected output:

- The batch-display task runs for every host: five times total.
- The `run_once` task appears three times: once for batch `node01,node02`, once for `node03,node04`, and once for `node05`.
- The final standard task runs for five hosts: five times.

Verification table:

| Task | Batch 1 | Batch 2 | Batch 3 | Total |
| --- | ---: | ---: | ---: | ---: |
| Print batch per host | 2 | 2 | 1 | 5 |
| `run_once: true` | 1 | 1 | 1 | **3** |
| Standard task | 2 | 2 | 1 | 5 |

Which host is selected can be influenced by inventory order/strategy; what to verify is that the `run_once` task appears strictly once per batch under the chosen strategy.

### 11.3. Comparing with once for the entire play

In the same lab, add a task:

```yaml
    - name: Chỉ chạy trên host đầu tiên của toàn play
      ansible.builtin.debug:
        msg: "Một lần toàn play: {{ inventory_hostname }}"
      when: inventory_hostname == ansible_play_hosts_all[0]
```

Run again. With the same initial host list and unchanged order, this task appears only once in the first batch. Subsequent batches have no host matching the condition.

This is an observable comparison between `run_once` and a play-wide first-host condition; it does not replace organizing a dedicated controller play when operations must run on the control node.

## 12. Common issues and troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| A `run_once` task runs three times despite being set to `true` | The play has three `serial` batches | Determine whether once per batch or once per play is needed |
| A task delegated to `localhost` still runs multiple times | `delegate_to` only changes execution location, not the count of original hosts | Combine with `run_once` per batch or split out a `localhost` play |
| Duplicate release records created | `run_once` repeats per batch, or workflows re-run/run concurrently | Use idempotency keys, locks, or a separate controller play |
| `register` result missing in later batches | `run_once` results are shared within the current batch scope | Store results in cross-batch scope or create an orchestration play |
| Unexpected host selected | `order`/inventory/host failure changed the first eligible host | Choose explicit ordering, check inventory, and avoid assigning special authority to the first host arbitrarily |
| Task runs on every host with `free` strategy | `run_once` does not have the same supported semantics as `linear` | Use an appropriate strategy or separate orchestration mechanism |
| A batch has fewer hosts than expected | Remaining hosts are fewer than `serial` size or hosts were dropped | Check `ansible_play_batch` and host states |
| Migration repeats per batch | Confused once per batch with once per play | Move migration to a one-time orchestration play and use migration locks |
| Host results differ after an error | Failed/unreachable hosts leave active host list | Distinguish `ansible_play_hosts` from `ansible_play_hosts_all` and halt when needed |

## 13. Applied exercises

### Exercise 1. Counting executions

With 7 hosts, a play declaring `serial: 3`, and a `run_once: true` task, assuming no host is dropped:

**Answer:** there are three batches `3 + 3 + 1`, so the task runs three times in one play—once per batch.

### Exercise 2. Is delegation enough to run once?

A task has `delegate_to: localhost` without `run_once`, in a play with 6 hosts and `serial: 2`.

**Answer:** the task is still processed for each original host and delegated to `localhost`; in total there can be six executions on `localhost`, not three or one. Delegation does not limit execution count.

### Exercise 3. A migration that must run once workflow-wide

A deployment play targets 10 hosts with `serial: 2`. Should a migration task with `run_once: true` be placed inside the deploy play?

**Answer:** no, if the migration must run only once across the workflow. With 10 hosts and batch size 2, the task could run five times. Separate the migration into a dedicated orchestration play, such as `hosts: localhost`, and use the migration tool's locking/idempotency mechanism.

### Exercise 4. Reading the three magic variables

In a play with 5 hosts and `serial: 2`, a task is running in the second batch. What is the difference in meaning among `ansible_play_batch`, `ansible_play_hosts`, and `ansible_play_hosts_all`?

**Answer:** `ansible_play_batch` shows hosts in the current batch (e.g., `node03`/`node04`); `ansible_play_hosts` shows hosts still active in the play; `ansible_play_hosts_all` shows the initial host set targeted by the play (e.g., all five nodes).

### Exercise 5. Choosing a strategy

A play uses `strategy: free`, yet its design assumes `run_once` runs only once per batch. What is the risk?

**Answer:** `run_once` is not supported with the same semantics under `free`; the task may execute on every host and Ansible emits a warning. Use `linear` or a separate controller/orchestration play, and verify with your installed version.

### Exercise 6. Do `register` results persist across batches?

A `run_once` task in batch 1 creates `batch_token` via `register`. Batch 2 needs the same value. Can you safely rely on that variable by default?

**Answer:** no. `register` results and facts from `run_once` are shared within the current batch; do not design them as workflow-wide global variables. Store them in cross-play/batch scope or generate a release ID in a controller step prior to the rollout play.

### Exercise 7. First host across the entire play

To run a task only on the first host in `ansible_play_hosts_all`, why does `when: inventory_hostname == ansible_play_hosts_all[0]` differ from `run_once`?

**Answer:** the condition is evaluated per host and only the very first host in the play satisfies it; it does not re-select per batch like `run_once`. With `serial`, the first host belongs to the first batch, so the condition holds once across the play. If the first host cannot run the task, no replacement host is automatically selected.

### Self-assessment checklist

- [ ] I understand `run_once` runs only once in the current batch when `serial` is used.
- [ ] I can calculate task execution counts from batch counts without confusing them with total hosts.
- [ ] I distinguish `delegate_to` from limiting the number of executing hosts.
- [ ] I use `ansible_play_batch`, `ansible_play_hosts`, and `ansible_play_hosts_all` correctly.
- [ ] I understand `register`/facts from `run_once` are shared per batch.
- [ ] I do not use `run_once` as a distributed lock or idempotency mechanism.
- [ ] I separate workflow-wide tasks into dedicated orchestration plays when needed.
- [ ] I consider strategy, host order, failures, and concurrency before rollouts.

## 14. Official References

1. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): `run_once`, `serial`, `delegate_to`, `delegate_facts`, `order`, and `strategy`.
2. [Ansible — Strategies: controlling playbook execution](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): batching with `serial`, `linear`/`free` strategies, and host orchestration.
3. [Ansible — Special variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html): `ansible_play_batch`, `ansible_play_hosts`, `ansible_play_hosts_all`, `hostvars`.
4. [Ansible — Delegation, rolling updates, and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html): `delegate_to`, `run_once`, batch results/facts, and `localhost` actions.
5. [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): using `when` to condition tasks on variables.
6. [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): variable scoping, `hostvars`, and sharing data between hosts.
7. [Ansible — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): failed/unreachable hosts and impact on active host lists.

**Guiding principle:** `run_once` is an orchestration option **within the current batch**. When a play uses `serial`, count the batches before giving a task side effects. If business logic demands once per workflow, organize a dedicated orchestration step and enforce locking/idempotency in the side-effecting system instead of relying on `run_once` as a global guarantee.
