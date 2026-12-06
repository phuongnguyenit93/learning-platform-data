# Limiting Execution by Batch with serial

## Lesson Objectives

When deploying configurations or application releases to a cluster, running on all hosts simultaneously can cause widespread service disruption. A playbook updating 30 web servers at once might remove too many machines from the load balancer, exhaust database connections, or push a faulty release across the entire cluster before operations can halt it.

Ansible provides the play-level keyword **`serial`** to divide selected hosts into **batches** and execute the play on one batch after another. After completing one batch, Ansible moves to the next batch unless the play is stopped by an error or orchestration condition.

This lesson belongs to the **Orchestration** chapter of the Ansible module, focusing on batch deployments to contain blast radius during infrastructure configuration automation. After this lesson, you can:

- Explain how `serial` divides a host list into batches and choose batch sizes using integers, percentages, or a list of sizes.
- Predict which hosts belong to `ansible_play_batch` and distinguish the current batch from `ansible_play_hosts_all`.
- Distinguish `serial`, `forks`, `throttle`, and `--limit`.
- Design rollouts with drain, update, validation, handlers, health checks, and halting steps when a batch fails.
- Evaluate the impact of `max_fail_percentage`, `any_errors_fatal`, `run_once`, `rescue`, and `meta: end_batch`.
- Test batch logic in a localhost environment before applying it to a real cluster.

## 1. Why split into batches?

Suppose a web cluster has 12 machines behind a load balancer. Each update must take a machine out of traffic, install the new configuration, reload the service, and verify health before returning the machine to service.

Updating all 12 hosts concurrently could leave the load balancer with no healthy backends. Deploying in batches ensures only a small group leaves service at a time while the remaining hosts continue serving traffic.

Deployment flow with `serial: 2`:

```text
Selected host list:  web01 web02 web03 web04 web05 web06

Batch 1: [web01, web02]
       | drain -> update -> validate -> reload -> health check
       | batch complete
       v
Batch 2: [web03, web04]
       | drain -> update -> validate -> reload -> health check
       | batch complete
       v
Batch 3: [web05, web06]
       | drain -> update -> validate -> reload -> health check
       v
Play complete
```

With `serial: 2`, Ansible takes up to two hosts in each batch. Play tasks execute under the chosen strategy on the current batch; when the batch finishes, handlers are processed according to the play/batch lifecycle before Ansible proceeds to the next batch.

**`serial` is not an automatic safe-deployment mechanism.** It only controls the size of the host group currently being processed. You still must write drain, validation, health check, recovery, and stop-condition steps. If an update task succeeds but the health check fails, Ansible does not automatically roll back to the previous version.

### What serial controls

| Question | Mechanism |
| --- | --- |
| Which hosts are selected? | Inventory, `hosts:`, host patterns, and `--limit` |
| In what order are they grouped? | `serial` and `order` |
| How many hosts can be processed concurrently in a batch? | `forks`, along with other limits |
| On how many hosts at most can a single task run concurrently? | `throttle` |
| When an error occurs, stop the play or continue? | `any_errors_fatal`, `max_fail_percentage`, error handling, and strategy |
| After config changes, where does reload happen? | `notify`, handlers, and `meta: flush_handlers` |

## 2. Configuring serial with an integer

The simplest form:

```yaml
---
- name: Triển khai web theo từng nhóm hai máy
  hosts: web
  serial: 2
  gather_facts: false

  tasks:
    - name: Hiển thị batch hiện tại
      ansible.builtin.debug:
        msg: "Đang xử lý {{ inventory_hostname }}; batch={{ ansible_play_batch }}"
```

If the inventory has six hosts and no further limits are applied, Ansible splits them into three batches of up to two hosts each.

| Batch | Hosts |
| --- | --- |
| 1 | web01, web02 |
| 2 | web03, web04 |
| 3 | web05, web06 |

If the host count is not evenly divisible by the batch size, the final batch holds the remaining hosts. For example, 7 hosts with `serial: 3` produces batches of 3, 3, and 1.

`serial: 1` deploys one machine at a time (canary/one-at-a-time). It is useful when you want to observe results before touching the next machine, though total runtime is longer and it does not replace health checks.

### Serial as a percentage

Batches can be expressed as a percentage of selected hosts:

```yaml
- name: Triển khai tối đa một phần tư cụm mỗi batch
  hosts: web
  serial: "25%"
  gather_facts: false

  tasks:
    - name: In số host trong batch
      ansible.builtin.debug:
        msg: "{{ ansible_play_batch | length }} host trong batch"
```

Given 12 hosts, `25%` corresponds to 3 hosts per batch. The actual size is computed from the play's host count and rounded per Ansible's rules, guaranteeing a non-empty batch. When planning for production, verify against the actual host count using `--list-hosts` and a lab run.

Percentage strings must be quoted so YAML parses them properly, e.g., `serial: "20%"`.

## 3. Combining a list of batch sizes

`serial` can be a list of integers and/or percentage strings. This allows cautious rollout initially, followed by wider expansion:

```yaml
---
- name: Canary rồi tăng kích thước rollout
  hosts: web
  serial:
    - 1
    - 5
    - "20%"
  gather_facts: false

  tasks:
    - name: Báo cáo quy mô batch
      ansible.builtin.debug:
        msg: >-
          Host={{ inventory_hostname }},
          batch={{ ansible_play_batch | length }},
          all={{ ansible_play_hosts_all | length }}
```

Meaning:

1. The first batch has at most 1 host.
2. The next batch has at most 5 hosts.
3. Subsequent batches use 20% of the selected hosts per batch until the list is exhausted.

If fewer hosts remain than the next specified size, the final batch contains the remaining hosts. If the `serial` list ends while hosts remain, Ansible keeps using the last size in the list for subsequent batches.

For example, with 18 hosts, illustrative batch sizes could be 1, 5, and then 20% of 18 for subsequent batches (remaining hosts divided per percentage rules). When exact per-batch counts matter, test against the specific inventory because the host list, limits, and rounding rules affect the result.

### When to use each form

| Form | Best suited for |
| --- | --- |
| `serial: 1` | High-risk changes requiring one-by-one canary |
| `serial: 2` or `3` | Small clusters needing a limit on hosts leaving service |
| `serial: "10%"` | Large clusters rolling out proportionally |
| `serial: [1, 5, "20%"]` | Very cautious start followed by progressive ramp-up |
| `serial: 100%` | A single batch covering all selected hosts, similar to not splitting |

Do not pick batch sizes based solely on host count. Base them on remaining serving capacity, connection limits, fault tolerance, health check duration, and change risk.

## 4. Distinguishing ansible_play_batch and ansible_play_hosts_all

When a play uses `serial`, these magic variables help observe scope:

| Variable | Meaning |
| --- | --- |
| `ansible_play_batch` | List of active hosts in the current batch |
| `ansible_play_hosts` | List of hosts still active in the play; can change as hosts fail or are dropped |
| `ansible_play_hosts_all` | All hosts initially selected for the play, not just the current batch |
| `inventory_hostname` | Current host executing the task |

Example:

```yaml
- name: Quan sát phạm vi khi có serial
  hosts: web
  serial: 2
  gather_facts: false

  tasks:
    - name: In host và batch
      ansible.builtin.debug:
        msg:
          - "Current host: {{ inventory_hostname }}"
          - "Current batch: {{ ansible_play_batch }}"
          - "All selected hosts: {{ ansible_play_hosts_all }}"
```

`ansible_play_batch` is useful for inspecting the current batch or generating operational notifications. However, do not use it as the sole way to determine service state or healthy instance counts. A host may have been marked failed and dropped from the active list while external systems still need verification.

### Inventory order and batch ordering

By default, Ansible processes hosts in inventory order after applying patterns/limits. You can control ordering with the `order` keyword:

```yaml
- name: Chọn thứ tự host trước khi chia batch
  hosts: web
  order: sorted
  serial: 2
  gather_facts: false

  tasks:
    - ansible.builtin.debug:
        msg: "{{ inventory_hostname }} thuộc {{ ansible_play_batch }}"
```

Common `order` values:

- `inventory`: order from inventory (default).
- `sorted`: sorted alphabetically by hostname.
- `reverse_sorted`: reverse-sorted by hostname.
- `shuffle`: randomized host order.

Use `shuffle` only when random order fits your goal; if a specific machine must serve as the canary, define the host pattern/limit or inventory data explicitly so the canary host is chosen first. Do not rely on a hostname happening to appear first in the list.

## 5. How serial differs from forks, throttle, and limit

This is an area where confusion is common.

- `serial` determines **how many hosts belong to a rollout batch**.
- `forks` determines **the maximum number of workers** Ansible can use concurrently in a run.
- `throttle` limits **the concurrency of a specific task**.
- `--limit` narrows **the selected host set** for the run.

For example, a playbook selects 20 web hosts with `serial: 5`, the CLI uses `--forks 10`, and one task has `throttle: 2`. Within the 5-host batch, Ansible can process up to 5 hosts per `serial`, while the throttled task runs on at most 2 hosts at once; overall parallelism remains bounded by `forks` and `strategy`.

| Setting | Effect in the example |
| --- | --- |
| 20 selected hosts | Total scope of the play |
| `serial: 5` | Up to 5 hosts per batch |
| `--forks 10` | Up to 10 workers, though the batch only has 5 hosts |
| `throttle: 2` on one task | That task runs on at most 2 hosts concurrently |
| `--limit web01,web02` | Only two hosts selected; `serial` applies to the restricted set |

Diagram:

```text
Inventory + hosts pattern + --limit
              |
              v
      Selected host set
              |
              | serial
              v
        Current batch
              |
              | strategy / forks
              v
      Orchestrated tasks
              |
              | throttle (if set on task)
              v
  Hosts executing the task concurrently
```

Concrete example:

```yaml
---
- name: Điều phối theo batch và giới hạn task
  hosts: web
  serial: 5
  gather_facts: false

  tasks:
    - name: Task kiểm tra API có concurrency thấp
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200
      throttle: 2
```

`throttle: 2` does not split batches and does not restrict the total hosts processed; it only caps the task carrying that keyword. Conversely, `serial: 5` applies to the entire play.

**Choose the right tool:** to deploy to a single machine, use `--limit`; to update groups sequentially, use `serial`; to lower concurrency for one API task, use `throttle`; to raise or lower overall workers, use `forks`.

## 6. Handlers are processed per batch

Handlers normally run at the end of a play. When `serial` is set, Ansible flushes handlers notified within the current batch before advancing to the next batch. This is critical for rolling updates: if a config file changes and a reload handler is notified, the batch finishes reloading before hosts in the next batch begin.

```yaml
---
- name: Cập nhật cấu hình theo batch
  hosts: web
  serial: 2
  become: true

  tasks:
    - name: Cập nhật cấu hình của web service
      ansible.builtin.template:
        src: templates/web.conf.j2
        dest: /etc/example/web.conf
        owner: root
        group: root
        mode: "0644"
        validate: "/usr/local/bin/check-web-config %s"
      notify: Reload web

  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

Flow:

1. The current batch runs the template task on hosts in the batch.
2. Hosts whose file changed notify the reload handler.
3. When the batch reaches its handler flush point, the handler runs on notified hosts.
4. Once the batch completes, Ansible moves to the next batch if the play continues.

If a task fails on a host after notifying a handler, handlers may be skipped on that failed host under default behavior. You can enable `force_handlers: true` to still run notified handlers, but you must understand unreachable-host limits and the risk of reloading after an error. Handler and `force_handlers` behavior should be evaluated separately during design.

### Flushing handlers early within a batch

You can call `meta: flush_handlers` when a reload is needed immediately before a verification step:

```yaml
tasks:
  - name: Cập nhật config
    ansible.builtin.template:
      src: templates/web.conf.j2
      dest: /etc/example/web.conf
    notify: Reload web

  - name: Chạy các handler đang chờ
    ansible.builtin.meta: flush_handlers

  - name: Health check sau reload
    ansible.builtin.uri:
      url: http://127.0.0.1/health
      status_code: 200
```

Flushing only executes handlers already notified up to that point. It does not trigger handlers if files did not change, and it does not roll back automatically if the health check fails. When using `serial`, place flushes so each batch verifies its own state before moving forward.

## 7. Error handling with max_fail_percentage

The `max_fail_percentage` keyword sets a failure-rate threshold before Ansible halts the play. When used with `serial`, the threshold is evaluated per active batch.

```yaml
---
- name: Dừng rollout khi lỗi vượt ngưỡng batch
  hosts: web
  serial: 5
  max_fail_percentage: 20
  gather_facts: false

  tasks:
    - name: Kiểm tra điều kiện trước triển khai
      ansible.builtin.command: /usr/local/bin/check-prerequisites
      changed_when: false
```

With a 5-host batch and a 20% threshold, remember the rule: the failure percentage must **exceed** the threshold for the play to stop due to max-fail. If you want to stop on a single failure in a 5-host batch, choose an appropriate threshold (such as `0`) and verify behavior with your actual Ansible version and strategy.

Illustrative table with `serial: 5`:

| Failed hosts in batch | Failure rate | With `max_fail_percentage: 20` |
| ---: | ---: | --- |
| 0 | 0% | Continue |
| 1 | 20% | Does not exceed threshold |
| 2 | 40% | Exceeds threshold; stop play |
| 3 | 60% | Exceeds threshold; stop play |

Calculations depend on **actual batch size**. If the final batch has only 2 hosts, one failure equals 50%; the same threshold behaves differently than in a full 5-host batch.

Do not treat `max_fail_percentage` as a health check. It is based on Ansible host/task failures and does not measure request error rates, latency, or application serving capacity.

## 8. any_errors_fatal and stopping on error

`any_errors_fatal: true` instructs Ansible to stop the play more broadly when an unhandled error occurs. Combined with `serial`, an error in the current batch can halt the play after completing the failing task across hosts in the batch per the active strategy; Ansible will not proceed to subsequent batches.

```yaml
---
- name: Dừng toàn bộ rollout nếu task quan trọng lỗi
  hosts: web
  serial: 2
  any_errors_fatal: true
  gather_facts: false

  tasks:
    - name: Kiểm tra điều kiện bắt buộc
      ansible.builtin.command: /usr/local/bin/check-prerequisites
      changed_when: false

    - name: Cập nhật cấu hình
      ansible.builtin.template:
        src: templates/web.conf.j2
        dest: /etc/example/web.conf
      notify: Reload web

  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

Comparison:

| Mechanism | Purpose |
| --- | --- |
| Default | Failed host is removed from the rest of the play; other hosts can continue |
| `max_fail_percentage` | Stops if the failed host percentage exceeds the threshold in the batch |
| `any_errors_fatal` | Stops the play more broadly when an unhandled error occurs |
| `ignore_errors` | Ignores normal task failures to continue; not a rollout strategy |
| `block/rescue` | Catches and handles errors in the rescue branch; failure state is considered handled if rescue succeeds |

Choose a policy based on requirements: if any failure during rollout could cause inconsistency, `any_errors_fatal` may fit. If the cluster tolerates a small failure rate and has a recovery procedure, `max_fail_percentage` may be considered. Neither automatically rolls back hosts that have already been updated.

## 9. run_once and serial: a common surprise

`run_once: true` does not automatically mean "only once for the entire play regardless of `serial`." When a play has multiple batches, a `run_once` task runs once **per batch** under Ansible's execution model. This can cause unintended repeated side effects if the task creates a release marker, runs a cluster-wide migration, or alters a shared resource.

Example:

```yaml
- name: Minh họa run_once với serial
  hosts: web
  serial: 2
  gather_facts: false

  tasks:
    - name: Báo cáo một lần trên mỗi batch
      ansible.builtin.debug:
        msg: "Batch đầu mối: {{ inventory_hostname }}; batch={{ ansible_play_batch }}"
      run_once: true
```

If the goal is genuinely to run **once for the entire deployment**, design a separate orchestration play without `serial`, or use explicit orchestration conditions/variables. For example, run migrations before a rolling-update play, confirm migration completion, and only then start the `serial` play.

```yaml
---
- name: Thực hiện bước chuẩn bị dùng chung một lần
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false
  tasks:
    - name: Mô phỏng chuẩn bị release
      ansible.builtin.debug:
        msg: "Chuẩn bị release một lần trước rolling update"

- name: Cập nhật web theo batch
  hosts: web
  serial: 2
  tasks:
    - name: Cập nhật từng host
      ansible.builtin.debug:
        msg: "Update {{ inventory_hostname }}"
```

This is an illustrative structure. If the shared step accesses external resources, ensure it has locking/idempotence and dedicated error handling. Do not casually use `run_once` for database migrations when a play has `serial`.

## 10. end_batch and controlling the current batch

In supported Ansible versions, the `end_batch` meta action ends the current batch without necessarily ending the entire play. This is an advanced control mechanism; verify your `ansible-core` version and `ansible.builtin.meta` documentation.

Conceptual example:

```yaml
- name: Dừng batch hiện tại nếu hệ thống không đủ điều kiện
  ansible.builtin.command: /usr/local/bin/check-cluster-capacity
  register: capacity_check
  changed_when: false
  failed_when: false

- name: Kết thúc batch hiện tại nếu capacity không đạt
  ansible.builtin.meta: end_batch
  when: capacity_check.rc != 0
```

`end_batch` skips remaining tasks in the current batch and hands orchestration to the next batch per the meta action's semantics. It **does not mark the batch as business-successful**, does not roll back earlier changes, and does not replace `any_errors_fatal`. Clearly design whether the next batch should proceed; if a failing condition is cluster-wide, use an appropriate halting mechanism rather than only ending the batch.

If a batch must take no further action due to a specific condition, use `end_batch` where supported and log the reason clearly so operators know why tasks were skipped.

## 11. Localhost lab: observing batches

You can observe batch-splitting logic without multiple real machines by creating multiple inventory aliases using local connections. Because all aliases point to the controller, **use this only to observe orchestration**, not to simulate load or multi-machine independence.

Create `inventory.ini`:

```ini
[lab]
lab01 ansible_connection=local
lab02 ansible_connection=local
lab03 ansible_connection=local
lab04 ansible_connection=local
lab05 ansible_connection=local
```

Create `serial-lab.yml`:

```yaml
---
- name: Quan sát batch bằng localhost aliases
  hosts: lab
  serial: 2
  gather_facts: false

  tasks:
    - name: Hiển thị batch hiện tại
      ansible.builtin.debug:
        msg:
          - "Current host={{ inventory_hostname }}"
          - "Current batch={{ ansible_play_batch }}"
          - "All selected={{ ansible_play_hosts_all }}"
```

Validate and run:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini serial-lab.yml --syntax-check
ansible-playbook -i inventory.ini serial-lab.yml --list-hosts
ansible-playbook -i inventory.ini serial-lab.yml
```

The logical result for 5 hosts and `serial: 2` is batches of 2, 2, and 1 host. Output from hosts in the same batch will show the same `ansible_play_batch` list.

### Testing other splitting patterns

Change only the `serial` value and re-run:

```yaml
serial: 1
```

```yaml
serial: "40%"
```

```yaml
serial:
  - 1
  - 2
```

Record the batch count, hosts per batch, and differences between `ansible_play_batch` and `ansible_play_hosts_all`. With percentage lists, verify results against the actual host count rather than estimating mentally for a different cluster.

**Lab limitation:** all five aliases execute on a single control machine, so there is no load balancer, failure domain, network latency, or independent resources. Testing a real rolling deployment requires staging with multiple independent managed nodes and an appropriate drain/health check mechanism.

## 12. Designing a rolling update for a web service

A typical rolling update workflow includes these steps:

1. Select the right hosts and confirm baseline cluster health.
2. Remove the host/batch from the load balancer (drain).
3. Update packages/configuration/application.
4. Validate candidates and run reload/restart handlers.
5. Run health checks from the host or a trusted monitoring point.
6. Return the host to the load balancer.
7. Proceed to the next batch only after the batch passes.

Illustrative playbook skeleton:

```yaml
---
- name: Rolling update web service
  hosts: web
  serial: 1
  max_fail_percentage: 0
  become: true
  gather_facts: false

  tasks:
    - name: Drain host khỏi load balancer
      ansible.builtin.uri:
        url: "https://lb-api.example.net/pools/web/{{ inventory_hostname }}/drain"
        method: POST
        status_code: [200, 202]
      delegate_to: localhost
      become: false

    - name: Cập nhật cấu hình service
      ansible.builtin.template:
        src: templates/web.conf.j2
        dest: /etc/example/web.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
        validate: "/usr/local/bin/check-web-config %s"
      notify: Reload web

    - name: Chạy handler reload trước kiểm tra
      ansible.builtin.meta: flush_handlers

    - name: Health check tại localhost của managed node
      ansible.builtin.uri:
        url: http://127.0.0.1/health
        status_code: 200
      register: health
      retries: 10
      delay: 3
      until: health.status == 200

    - name: Đưa host trở lại load balancer
      ansible.builtin.uri:
        url: "https://lb-api.example.net/pools/web/{{ inventory_hostname }}/enable"
        method: POST
        status_code: [200, 202]
      delegate_to: localhost
      become: false

  handlers:
    - name: Reload web
      ansible.builtin.service:
        name: example-web
        state: reloaded
```

This is a skeleton requiring customization; load balancer endpoints, API authentication, modules, services, and health checks must match the real system. When using `delegate_to: localhost`, API tasks run on the control node, so required API libraries, certificates, and credentials must be available on the controller. `inventory_hostname` is passed as the identifier of the host to drain; ensure the load balancer API uses that exact identifier.

**Stop conditions and recovery:** with `serial: 1` and `max_fail_percentage: 0`, an unhandled error in a batch can stop the play at the threshold. However, if a host was already drained and a later task fails, the host may remain in a drained state. Add `block/rescue/always` or a controlled rollback process to decide whether to keep the host out of the pool, restore the previous configuration, or re-enable it after confirming health. Do not automatically re-enable a host while the service is unhealthy.

For load balancer APIs or drain operations, ensure requests are idempotent or read current state before retrying. Avoid letting Ansible retries create unintended side effects.

## 13. Troubleshooting and common mistakes

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| All hosts run at once despite wanting one-by-one rollout | `serial` placed at the wrong level or another playbook ran | Set `serial` at the play level; inspect executed play and batch output |
| Only a few hosts are processed | `--limit`, pattern, or inventory narrowed scope | Use `ansible-playbook --list-hosts`, inspect inventory |
| Batch is larger than serving capacity | `serial` chosen without factoring capacity | Calculate hosts needed online, test canary, and reduce batch size |
| Task runs on at most two hosts despite larger `serial` | Task has `throttle: 2` or `forks` is low | Check `throttle`, `forks`, and `strategy` |
| Handlers run after every batch | Handlers flush per batch lifecycle when `serial` is used | This is expected behavior; inspect handlers and health checks |
| `run_once` task repeats multiple times | `run_once` executes once per batch when a play has `serial` | Split shared plays or use explicit orchestration |
| Next batch does not start | Failure threshold exceeded or `any_errors_fatal` halted play | Inspect play recap, `max_fail_percentage`, and task failures |
| One host fails yet the play continues | By default other hosts can continue | Configure a stop-on-error policy if cluster-wide halt is required |
| Health check fails after draining host | Host may remain in drained state | Design `rescue/always` with safe recovery decisions |
| 20% failed yet play continues | Threshold triggers only when failure rate exceeds `max_fail_percentage` | Compute batch-level percentage and exceeding rule |
| Percentage `serial` yields unexpected batch counts | Selected host count and rounding differ from assumptions | Check actual host set and test in staging |
| `end_batch` ends batch yet rollout keeps going | Meta action only ends current batch, not the entire play | Use `any_errors_fatal` or an appropriate stop condition if needed |
| Drain/enable called multiple times | Non-idempotent API action or task retry | Implement state checks, idempotency keys, and API error handling |

Follow this diagnostic sequence:

```text
1. How many hosts are selected by inventory/pattern/--limit?
2. How does order sort the host list?
3. Which batches and sizes does serial produce?
4. Do forks/throttle limit concurrent tasks?
5. Which tasks failed, were ignored, or were rescued?
6. Did max_fail_percentage / any_errors_fatal stop the play?
7. Have the batch's handlers run yet?
8. Do health checks and load balancer status pass?
```

## 14. Self-check exercises

Suppose an inventory has 11 web servers. Complete the following exercises:

1. Predict the batches for `serial: 1`, `serial: 3`, and `serial: "25%"`. Verify using lab aliases.
2. Change `serial: 3` to the list `[1, 2, "50%"]`. Record the first batch, second batch, and subsequent batches.
3. Add `order: sorted` and then `order: reverse_sorted`; determine how the canary host changes.
4. Run with `serial: 5`, `max_fail_percentage: 20`; assume 1 host fails and then 2 hosts fail in a batch. Explain when the threshold is exceeded.
5. Test `any_errors_fatal: true` and explain why subsequent batches do not proceed when an unhandled error occurs.
6. Add `throttle: 2` to a task in a `serial: 5` play; distinguish the batch host count from the number of hosts concurrently running that task.
7. Use `run_once: true` alongside `serial: 2`; observe the task running per batch and redesign if the operation must run once for the entire play.
8. Create a reload handler, notify it from a template task, and verify the handler flushes before the next batch.
9. Design a rolling update including drain, update, validate, reload, health check, enable, and a recovery branch if the health check fails.
10. Explain why `serial` alone does not guarantee enough healthy machines remain in service and why load balancer capacity must be checked.

**Completion criteria:** you can compute batches from the selected host count, explain the relationship between `serial`/`forks`/`throttle`/`limit`, configure failure-halting policies, observe handler timing, and build a rolling update workflow with health checks and recovery.

## References

- [Ansible — Strategies and execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html): `serial`, `order`, `forks`, `throttle`, `run_once`, and execution strategies.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): `max_fail_percentage`, `any_errors_fatal`, failed and unreachable hosts.
- [Ansible — Handlers](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_handlers.html): notifications, handler queues, and flushing.
- [Ansible — ansible.builtin.meta](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/meta_module.html): `flush_handlers`, `end_batch`, and meta actions.
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/ansible/latest/cli/ansible-playbook.html): `--limit`, `--forks`, `--list-hosts`, and execution options.
