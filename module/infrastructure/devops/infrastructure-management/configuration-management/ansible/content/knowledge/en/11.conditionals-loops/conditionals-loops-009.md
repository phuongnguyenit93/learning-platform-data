# Distinguishing Data Looping from Host-Level Batch Processing in Ansible

An Ansible setup might need to create **three directories on each machine** while also **deploying two machines at a time in a web server group**. Both requirements involve "repetition," yet they operate along **two completely different axes**:

- **`loop`** repeats **a single task over data items**, such as each user, file, package, or endpoint **on each selected host**.
- **`serial`** splits **the hosts of a play into batches**. Ansible finishes the current batch's work before starting the next batch.

Clearly distinguishing these two mechanisms prevents mistakes such as creating the same resource multiple times, updating an entire service cluster simultaneously, or misreading `serial: 2` as "run only two items from the list."

This lesson belongs to the **Conditionals and Loops** chapter of the Ansible infrastructure configuration automation module. You will learn how to combine `loop`, `when`, `serial`, `forks`, `throttle`, and execution strategies; run a simulated playbook locally; and analyze a controlled multi-host deployment scenario. These concepts tie directly into inventory, connections, Jinja2 variables, roles, collections, Vault, and pre-deployment change verification.

## 1. Two Execution Axes: Hosts and Data Items

Suppose inventory contains five hosts:

```ini
[webservers]
web01
web02
web03
web04
web05
```

Each host needs three components checked:

```yaml
checks:
  - name: config
    enabled: true
  - name: service
    enabled: true
  - name: health
    enabled: true
```

If a task has `loop: "{{ checks }}"` and the play targets all of `webservers`, the task has **three item executions per host**: up to `5 × 3 = 15` item-level task runs in total (assuming no errors, skipped conditions, or early stops).

Adding `serial: 2` keeps the item count per host unchanged. The difference is that **the play processes hosts in groups of at most two hosts**.

```text
                       PLAY: hosts = webservers
                                  │
                    serial: 2 batches by host
                                  │
           ┌──────────────────────┼────────────────────┐
           ▼                      ▼                    ▼
    Batch 1: web01, web02  Batch 2: web03, web04   Batch 3: web05
           │                      │                    │
           ▼                      ▼                    ▼
     Each host loops:       Each host loops:       Host loops:
      config                 config                 config
      service                service                service
      health                 health                 health
           │                      │                    │
           └──────── finish previous batch ────────────┘
                            before next
```

Host names and ordering in the diagram assume Ansible selects them in the exact order listed. With dynamic inventory, sorting options, or hosts excluded via `--limit`, actual order may differ. The diagram illustrates **batches and scope**, not a guaranteed log print order between hosts within the same batch.

### Quick Comparison Table

| Question | `loop` | `serial` |
| --- | --- | --- |
| What does it act upon? | **Items in a list/data** | **Hosts** in the play |
| Where is it declared? | Inside a **task** | At the **play** level |
| Does it select target machines? | Does not change host set itself | Splits selected hosts into batches |
| How many items does one host run? | Based on item count and `when` conditions | Does not dictate item count |
| Limits concurrent hosts in a batch? | No | Yes |
| When to use? | Creating users, directories, files, multi-item configs | Rolling updates, canary, limiting blast radius |
| Guarantees zero downtime? | No | No; health checks and redundancy are still required |

**Takeaway:** `loop` controls **iterating over data within a task**; `serial` controls **batching hosts across an entire play**. Both mechanisms can be used together.

## 2. `loop`: Running a Task Over Multiple Items per Host

An example managing application directories:

```yaml
- name: Ensure application directories exist
  ansible.builtin.file:
    path: "{{ item['path'] }}"
    state: directory
    owner: root
    group: root
    mode: "{{ item['mode'] }}"
  loop:
    - path: /opt/catalog/config
      mode: '0750'
    - path: /opt/catalog/data
      mode: '0750'
    - path: /opt/catalog/logs
      mode: '0755'
  loop_control:
    label: "{{ item['path'] }}"
```

If the play runs on three hosts, each host is instructed to ensure all three directories. Logically, the task handles nine `(host, item)` pairs. `ansible.builtin.file` may report `changed` for some pairs and `ok` for pairs already in the desired state.

`loop_control.label` shortens item display in output, helpful when each item is a large dictionary. It **does not protect secrets**; for tasks handling secrets, use `no_log: true` as appropriate and control log access.

### `item` Is Scoped to the Task's Loop

By default, Ansible puts the current element in `item`:

```yaml
- name: Print each configured port
  ansible.builtin.debug:
    msg: "Host {{ inventory_hostname }} has port {{ item }}"
  loop:
    - 8080
    - 9090
```

`inventory_hostname` is the host currently being processed. `item` is the current loop element. Do not mistake an `item` for a host merely because an input list happens to contain hostnames.

When using includes or nested loops, rename the variable to avoid confusion:

```yaml
- name: Print service info
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }} / {{ service['name'] }}:{{ service['port'] }}"
  loop: "{{ service_endpoints }}"
  loop_control:
    loop_var: service
    label: "{{ service['name'] }}"
```

Here, `service_endpoints` must be a list of dictionaries with `name` and `port`, coming from vars, inventory, or a role. Explicit `loop_var` names make reused tasks easier to follow.

### `when` Evaluates per Item

A `when` attached to a looped task is normally evaluated **for each element**. Example:

```yaml
service_endpoints:
  - name: web
    port: 8080
    enabled: true
  - name: admin
    port: 8081
    enabled: false
  - name: metrics
    port: 9090
    enabled: true
```

```yaml
- name: Process only enabled endpoints
  ansible.builtin.debug:
    msg: "Configuring {{ item['name'] }} on port {{ item['port'] }}"
  loop: "{{ service_endpoints }}"
  when: item['enabled'] | bool
  loop_control:
    label: "{{ item['name'] }}"
```

On each host, `web` and `metrics` run; `admin` is `skipped`. Because `when` already accepts a Jinja2 expression, never write `when: "{{ item['enabled'] }}"`.

If the list is optional, write `loop: "{{ service_endpoints | default([]) }}"` so zero iterations run when undefined. With inputs from APIs or dynamic inventories, verify it is actually a list to avoid masking malformed data structures.

### Do You Need `loop` to Install Multiple Packages?

Not always. For some modules, passing **the whole list** in a single module invocation is more efficient:

```yaml
- name: Ensure admin tools are present
  ansible.builtin.package:
    name:
      - curl
      - git
      - jq
    state: present
```

This is generally better than three `package` invocations via `loop`, as package managers can resolve the package list in one transaction. Check each module's capabilities; `loop` remains useful when items have differing attributes or need individual handling/reporting.

## 3. `serial`: Splitting Hosts into Batches Across the Play

A play without `serial` targets all matching hosts within play scope; concurrent workers remain bounded by `forks` and the execution strategy.

When adding `serial: 2`:

```yaml
---
- name: Process web servers in batches of two hosts
  hosts: webservers
  gather_facts: false
  strategy: linear
  serial: 2

  tasks:
    - name: Task A
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} runs task A"

    - name: Task B
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} runs task B"
```

With five hosts, Ansible runs **Task A and Task B** on the two hosts in batch 1, then proceeds to **Task A and Task B** on the two hosts in batch 2, and finally finishes batch 3. `serial` applies to **the entire play**, not just one task.

Under the `linear` strategy, hosts within the same batch advance through tasks together: the current task finishes across active hosts in the batch before moving to the next task. However, hosts on the same task can execute concurrently up to worker limits, so do not rely on log order to infer one host completed entirely before another.

### Different Ways to Specify Batch Size

```yaml
serial: 1
```

Deploys one host at a time, useful for high-impact changes or minimal redundancy.

```yaml
serial: "25%"
```

Each turn selects a percentage of the play's hosts (Ansible always picks at least one host when the calculated percentage rounds down). With 20 hosts, `25%` produces batches of roughly five hosts.

```yaml
serial:
  - 1
  - 2
  - "25%"
```

Creates an initial batch of one host for early verification, then two hosts, then remaining batches by percentage. You can use a list of counts or percentages; the final remainder batch may be smaller than the target size.

**Note:** `serial: 1` does *not* mean running a single task, nor running a single item in `loop`. It simply limits each batch to at most one host at a time.

### `serial` Does Not Replace Health Checks

A batch can complete cleanly in Ansible while the application is functionally broken. For safe rolling deployments, verify endpoints, metrics, load balancer behavior, and redundancy capacity. `serial` on its own does not drain hosts from a load balancer, enforce external safety gates, or perform automatic rollbacks.

## 4. Local Practice: Observing Both Axes Without SSH

Create `batch-vs-loop.yml`:

```yaml
---
- name: Demonstrate loop by item and serial by host
  hosts: webservers
  gather_facts: false
  strategy: linear
  serial: 2

  vars:
    checks:
      - name: config
        enabled: true
      - name: service
        enabled: true
      - name: health
        enabled: false

  tasks:
    - name: Print each item on each host
      ansible.builtin.debug:
        msg: "Host {{ inventory_hostname }} checks {{ check['name'] }}"
      loop: "{{ checks }}"
      loop_control:
        loop_var: check
        label: "{{ check['name'] }}"
      when: check['enabled'] | bool

    - name: Print host list of current batch
      ansible.builtin.debug:
        msg: "Current batch: {{ ansible_play_batch | join(', ') }}"
      run_once: true
```

To avoid touching real servers, create a test inventory `demo-hosts.ini` (running only `debug` tasks):

```ini
[webservers]
web01 ansible_connection=local
web02 ansible_connection=local
web03 ansible_connection=local
web04 ansible_connection=local
web05 ansible_connection=local
```

Run from a control node with Ansible installed:

```bash
ansible-inventory -i demo-hosts.ini --graph
ansible-playbook -i demo-hosts.ini batch-vs-loop.yml
```

Aliases `web01` through `web05` in this exercise all use `ansible_connection=local`. They only **simulate how Ansible selects hosts**; they do not represent five independent machines. Because the playbook only uses `debug` with fact gathering disabled, no SSH connections are required. Do not add file-writing, package-installing, or service-managing tasks to this simulated inventory, as all aliases point to the same control node.

Expected logical result:

| Batch | Hosts Processed | Items Processed per Host |
| --- | --- | --- |
| 1 | `web01`, `web02` | `config`, `service`; `health` skipped |
| 2 | `web03`, `web04` | `config`, `service`; `health` skipped |
| 3 | `web05` | `config`, `service`; `health` skipped |

Processed iterations total `5 hosts × 2 enabled items = 10`, plus five skipped item iterations. The `run_once` task at the end of the play runs **once per batch**. During real execution, Ansible output displays host/task ordering and skipped items; the table above illustrates the calculation, not an actual command transcript.

### Tweak One Parameter to Observe

- Change `serial: 2` to `serial: 1`: **five batches**, while each host still processes two items.
- Change `serial: 2` to `serial: 5`: **one batch**, while each host still processes two enabled items.
- Set `health.enabled: true`: each host processes three items, yet **the number of host batches is unchanged**.
- Change `hosts: webservers` to `hosts: web01`: only one host enters the play, even though `serial` is 2.

This is a clear way to see `loop` and `serial` operating independently on two axes.

## 5. What Do `forks`, `throttle`, and `strategy` Control?

Beyond `loop` and `serial`, Ansible also controls worker concurrency and task progression pace.

| Mechanism | Primary Scope | Example | Meaning |
| --- | --- | --- | --- |
| `forks` | Ansible worker concurrency | `-f 10` | Up to that many parallel workers during execution |
| `serial` | Host batches in a **play** | `serial: 2` | Completes the play on two hosts per batch |
| `throttle` | Concurrency at **task/block** level | `throttle: 1` | Caps workers executing that specific task simultaneously |
| `strategy: linear` | How hosts advance across tasks | `strategy: linear` | Hosts in a batch advance in lockstep per task |
| `strategy: free` | How hosts advance across tasks | `strategy: free` | Fast hosts can advance ahead of slower hosts |
| `loop_control.pause` | Delay between **items** on one host | `pause: 2` | Pauses between data-processing iterations |

### Limiting `forks`

Can be set on the CLI:

```bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/site.yml -f 10
```

Or in `ansible.cfg`:

```ini
[defaults]
forks = 10
```

`forks` caps concurrent worker processes; it **does not mean** every batch must hold 10 hosts or that individual list items run in parallel. With `serial: 2`, raising `forks` from 5 to 20 cannot put 20 hosts from that play into one batch.

### Limiting a Task with `throttle`

Example of a task that might heavily load an API:

```yaml
- name: Run heavy operation on each host
  ansible.builtin.command: /usr/local/bin/app-reindex
  throttle: 1
```

`throttle: 1` limits task concurrency across hosts, useful when tasks hit a shared database or rate-limited service. This is an illustrative command; only use it when the binary exists, privileges are valid, and a recovery plan is in place.

`throttle` **only reduces** concurrency already allowed by `forks` and `serial`; it cannot raise concurrency above those limits. Nor does `throttle` turn each `loop` item into a separate host.

### Difference Between `linear` and `free` Strategies

With `linear` (the standard default), hosts in a batch finish the current task before any move to the next task. With `free`, a fast host proceeds to subsequent tasks while slower hosts finish earlier ones.

Consequently, if a workflow needs **synchronized progression within batches**, use `strategy: linear` and validate conditions explicitly. Do not rely on `strategy: free` assuming hosts advance together across tasks. Batching via `serial` still serves its own role alongside the execution strategy; understand both when designing rolling deployments.

## 6. Pitfalls of `run_once` Combined with `serial`

Learners often see `run_once: true` and assume it means "run strictly once for **the entire playbook**." That assumption fails when `serial` is enabled.

Example:

```yaml
- name: Report hosts in current batch
  ansible.builtin.debug:
    msg: "Batch: {{ ansible_play_batch | join(',') }}"
  run_once: true
```

If a play has `serial: 2` and five hosts, that task may execute **three times**, once on a representative host of each batch. Similarly, `run_once` paired with `delegate_to: localhost` **still typically runs once per batch**, not once globally.

| Pattern | Execution Scope |
| --- | --- |
| `run_once: true` in a play with `serial: 2` | Once **per batch** |
| `delegate_to: localhost` on a normal task | Task still executes **per original host** |
| `run_once + delegate_to: localhost` in a `serial` play | Once on localhost **per batch** |
| Separate play with `hosts: localhost` | Cleanly runs once independently of host batches |

**High-risk scenario:** a database migration that must run **once per deployment**. Putting that migration task inside a rolling `serial: 2` play with `run_once: true` could cause it to re-run on every batch.

A more controllable structure:

```yaml
---
- name: Prepare release once on control node
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Verify version metadata to deploy
      ansible.builtin.debug:
        msg: "Release metadata prepared"

- name: Deploy application by host batches
  hosts: webservers
  strategy: linear
  serial: 2
  tasks:
    - name: Per-host work
      ansible.builtin.debug:
        msg: "Preparing deployment on {{ inventory_hostname }}"
```

This snippet illustrates separating **global steps** from **per-host steps**. If you replace `debug` with a real migration, you still need safety checks, locking, backups, rollback handling, and approval controls.

When you truly need a one-time task inside a rolling play, Ansible docs describe checking against `ansible_play_hosts_all[0]`. However, placing single-run steps on the **control node in a separate play** is generally easier to understand, handle errors for, and review.

## 7. Why Looping Over Hostnames with `loop` Can Cause Duplicate Runs

Consider this problematic task:

```yaml
- name: Example confusing host and item
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Send a task to every machine in the group
      ansible.builtin.debug:
        msg: "Origin host {{ inventory_hostname }}, item {{ item }}"
      delegate_to: "{{ item }}"
      loop: "{{ groups['webservers'] }}"
```

Suppose `webservers` has 5 hosts. Ansible runs the task **on each origin host**, and on each origin host it loops over **all 5 hostnames** in the group: logically `5 × 5 = 25` runs instead of five. For tasks with side effects, this causes uncontrolled duplicate execution.

`delegate_to` changes where an eligible task executes, but **does not alter the number of origin hosts selected by the play**. Here, looping over hosts is redundant when the intent is running the same task once per host.

The right way to express one task per machine:

```yaml
---
- name: One task per web host
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Print current hostname
      ansible.builtin.debug:
        msg: "Processing {{ inventory_hostname }}"
```

If you genuinely need to orchestrate hosts from the control node (for example calling a central API), write a dedicated play with `hosts: localhost` and loop over the host list intentionally. Account for concurrency, API payloads, and result recording. Never combine `hosts: webservers` with `loop: "{{ groups['webservers'] }}"` just to mimic deployment ordering.

### Valid Case for Combining `loop` and `delegate_to`

Example updating multiple DNS records from the control node **once** per record:

```yaml
---
- name: Demonstrate processing a record list on control node
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    records:
      - web01.example.net
      - web02.example.net
  tasks:
    - name: Print record to inspect
      ansible.builtin.debug:
        msg: "DNS record: {{ item }}"
      loop: "{{ records }}"
```

This is a **per-record** loop, not a rolling host deployment. When replacing `debug` with a real DNS module, protect tokens with Vault/secrets manager and ensure idempotent updates.

## 8. Multi-Host Deployment Playbook: Combining `loop`, `serial`, and Health Checks

The following example models an application already installed as a `catalog` service on Debian/Ubuntu machines. All hosts in `webservers` allow SSH and `become`, the service reads `/etc/catalog/catalog.env`, and exposes `http://<host>:8080/health` returning HTTP 200 when ready. The control node must be able to reach that endpoint.

**These assumptions are prerequisites.** The playbook below illustrates deployment structure; whether the service, paths, and endpoints match must be verified in your actual infrastructure.

Define config variables and directory lists in the playbook or move them to appropriate `group_vars`:

```yaml
---
- name: Deploy catalog configuration in host batches
  hosts: webservers
  become: true
  gather_facts: false
  strategy: linear
  serial: 2
  any_errors_fatal: true

  vars:
    catalog_port: 8080
    catalog_environment: staging
    catalog_dirs:
      - path: /etc/catalog
        mode: '0750'
      - path: /var/log/catalog
        mode: '0755'

  tasks:
    - name: Ensure directories on each host
      ansible.builtin.file:
        path: "{{ item['path'] }}"
        state: directory
        owner: root
        group: root
        mode: "{{ item['mode'] }}"
      loop: "{{ catalog_dirs }}"
      loop_control:
        label: "{{ item['path'] }}"

    - name: Render catalog configuration
      ansible.builtin.template:
        src: templates/catalog.env.j2
        dest: /etc/catalog/catalog.env
        owner: root
        group: root
        mode: '0644'
      notify: Restart catalog

    - name: Ensure service is running
      ansible.builtin.service:
        name: catalog
        state: started
        enabled: true

    - name: Apply handlers before health check
      ansible.builtin.meta: flush_handlers

    - name: Check HTTP health of each host from control node
      ansible.builtin.uri:
        url: "http://{{ ansible_host | default(inventory_hostname) }}:{{ catalog_port }}/health"
        status_code: 200
        return_content: false
      delegate_to: localhost
      become: false
      register: health_result
      until: health_result.status | default(0) == 200
      retries: 3
      delay: 2

  handlers:
    - name: Restart catalog
      ansible.builtin.service:
        name: catalog
        state: restarted
```

Create the matching template `templates/catalog.env.j2` (if the playbook is at `playbooks/deploy-catalog.yml`, the template typically sits at `playbooks/templates/catalog.env.j2`):

```jinja2
APP_PORT={{ catalog_port }}
APP_ENV={{ catalog_environment }}
```

In real usage, confirm the `catalog` service actually reads this file and has an appropriate restart procedure. Template variables can come from per-environment inventory/group vars rather than being hardcoded in the playbook.

### What Happens with Five Hosts?

Suppose `web01` through `web05` are targeted:

1. **Batch 1:** `web01` and `web02`. Each host loops through two items in `catalog_dirs` to create directories, renders the template, ensures the service is started, and runs the health check.
2. `meta: flush_handlers` runs notified handlers within the batch, so the health check runs **after service restarts** when changes occurred.
3. If the batch succeeds, Ansible proceeds to **batch 2** (`web03`, `web04`), then **batch 3** (`web05`).
4. `any_errors_fatal: true` halts the play upon critical failure instead of continuing unchecked into remaining batches. It **does not automatically roll back** already-modified hosts.

The `file` task with `loop` handles two **directories per host**. The `uri` task with `delegate_to: localhost` still runs **once per host** to check each original host's endpoint. Thus two hosts in a batch create four directory evaluations and two health checks, even though both health checks run from the control node.

### Limitations to Know

- `serial: 2` only restricts batch size. If a cluster only has two hosts with no extra redundancy, updating two simultaneously can still cause downtime.
- `any_errors_fatal` stops remaining hosts on error, but does not replace rollback or load-balancer drain/enable logic.
- `uri` requires endpoints reachable **from the control node**, not merely on the target host itself. Network paths and URLs must be valid.
- `meta: flush_handlers` executes notified handlers earlier than the default end-of-play point. If config syntax has not been validated, restarting the service can fail. Add application syntax checks when available.
- `--check --diff` only previews changes on supporting modules. Running check mode before directories/configs/services exist can produce incomplete results or dependency errors between tasks.
- Never use `mode: '0644'` on files containing secrets. For secrets, use Ansible Vault, restricted permissions, and `no_log` where required.

## 9. Error Handling and Conditionals Across Both Scopes

### Skipping an Item vs. Failing/Skipping a Host

In a looped task:

```yaml
- name: Check only enabled entries
  ansible.builtin.debug:
    msg: "Processing {{ item['name'] }}"
  loop: "{{ checks }}"
  when: item['enabled'] | bool
```

An item with `enabled: false` is `skipped`; **the host remains in the play** and subsequent tasks still execute.

Conversely, when a task on a host reports `failed` or `unreachable` without error handling, Ansible removes that host from later tasks. With `serial`, errors also determine whether subsequent batches continue; exact behavior depends on keywords such as `any_errors_fatal`, `max_fail_percentage`, and `ignore_unreachable`.

### `until` Retries for a Condition, Not Host Batches

`until` **retries a task until a condition is met**, normally paired with `register`, `retries`, and `delay`:

```yaml
- name: Wait for HTTP service on host to be ready
  ansible.builtin.uri:
    url: "http://127.0.0.1:8080/health"
    status_code: 200
  register: health
  until: health.status | default(0) == 200
  retries: 5
  delay: 2
```

Here, the task retries on **the host executing the task** until HTTP 200 or exhausted attempts. It does not split hosts into batches. When combining `loop` and `until`, retries apply **per item** according to the condition.

`loop_control.pause` can pause between items on a host, yet it is **not** a tool for waiting between host batches. For rolling deployments, perform health checks and readiness validation before advancing batches rather than sleeping a fixed interval.

### `register` with `loop` Produces Per-Item Results

Example inspecting file status on each host:

```yaml
- name: Check critical paths
  ansible.builtin.stat:
    path: "{{ item }}"
  loop:
    - /etc/hosts
    - /etc/hostname
  register: path_checks

- name: Print status of each item
  ansible.builtin.debug:
    msg: "{{ result.item }} exists: {{ result.stat.exists }}"
  loop: "{{ path_checks.results }}"
  loop_control:
    loop_var: result
    label: "{{ result.item }}"
```

`path_checks.results` is the list of results for **items on the current host**. It is not automatically a fleet-wide report across all inventory hosts. To aggregate fleet-wide status, build an explicit aggregation step and avoid assuming every host's task results are simultaneously available.

## 10. Verifying Scope and Impact Before Deployment

A suitable workflow for multi-host changes:

1. **Choose inventory explicitly:** confirm the right group or dynamic inventory source, environment, and credentials.
2. **Verify host count:** run `ansible-inventory --graph` and `ansible-playbook --list-hosts` to confirm play scope.
3. **Calculate item count:** verify list lengths and `when` conditions; estimate total task iterations as `hosts × items` where appropriate.
4. **Design batches:** choose `serial` based on application redundancy and canary goals.
5. **Limit workers if needed:** set `forks` or `throttle` on tasks impacting shared services.
6. **Pre-flight checks:** run `--syntax-check`, `--check --diff` (noting known limitations), and verify templates/paths.
7. **Run a small slice first:** `--limit` to one selected host, monitoring health and dependencies.
8. **Roll out by batch and evaluate:** do not expand past unexplained errors; re-run to verify idempotence and drift.

Example from a real project root directory:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy-catalog.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy-catalog.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy-catalog.yml --limit web01 --check --diff
```

These paths illustrate a project with existing inventory and playbooks. Passing `--limit web01` narrows the host set **after inventory is built**; it does not restrict the number of `loop` items on `web01`. In production runs, avoid leaking sensitive variables via `--diff` or CI callbacks/logs.

### `--list-hosts` Does Not Reveal Loop Item Counts

`--list-hosts` shows **which hosts** match the play, not how many `loop` iterations will run. Item counts can come from `group_vars`, `host_vars`, dynamic inventory, `set_fact`, or module results, and may even vary per host. When inputs are complex, an `assert` task checking schema and a `debug` task printing non-sensitive item counts help verify the plan.

## 11. Common Mistakes

| Symptom or Wrong Assumption | Cause | Fix |
| --- | --- | --- |
| `serial: 2` yet task creates three dirs per host | Confusing host batch size with item count | Use `loop` for directory lists; `serial` for host batches |
| `loop` over `groups['webservers']` in `hosts: webservers` play | Repeating all hosts on every origin host | Let `hosts` select targets; remove the hostname loop |
| `delegate_to: localhost` assumed to run once fleet-wide | Delegation changes execution host, not origin host count | Use a dedicated orchestration play or properly scoped `run_once` |
| `run_once` runs multiple times when `serial` is enabled | `run_once` runs once **per batch** | Move global steps to a separate `hosts: localhost` play |
| Raised `forks` yet batch stays at two hosts | `serial: 2` caps batch size | Adjust `serial` per system requirements |
| `throttle: 1` did not reduce item count | `throttle` caps task workers, not items | Use `loop`/`when` to control items |
| `loop_control.pause` did not delay between batches | It pauses between items | Use health checks/approval gates between batches |
| Slower host runs task while faster host already moved on | `strategy: free` lets hosts advance independently | Use `linear` if lockstep progression per task is needed |
| Task `when` skips item yet play continues | `when` acts per item, not removing host from play | Clarify skip vs. failure conditions |
| One host fails while others proceed | Default error handling does not halt the whole fleet | Consider `any_errors_fatal`, `max_fail_percentage`, stop gates |
| `changed=0` even though service is broken | Module does not check business health | Add health checks, validation, and real state checks |
| `--check` passed so assumed real run is safe | Modules/dependencies are not always fully simulated | Test on staging, canary, observe, and keep rollback ready |

## 12. Practice Exercises and Self-Check Questions

### Practice 1: Calculate Task Executions

Given `hosts: webservers` with six hosts, `serial: 2`, and a `loop` over four items. Assuming no errors or skips:

1. Number of batches: **3**.
2. Items per host: **4**.
3. Total host–item task executions: **24**.
4. Change `serial` to 3: batch count becomes **2**, while total host–item executions remain **24**.
5. Add a `when` skipping one item per host: actual processed executions drop to **18**, while host batch scheduling remains unchanged.

### Practice 2: Run Simulation and Vary Parameters

Using `batch-vs-loop.yml` and `demo-hosts.ini` from Section 4:

1. Run and record each host group printed by `ansible_play_batch`.
2. Switch `serial` between 1, 2, and 5; count the batches.
3. Toggle `health`; count how many items actually run.
4. Add another host to the inventory; predict batch count and verify in logs.
5. Remove `run_once: true` from the batch report task and observe how reporting changes.
6. Test `--limit web01` to verify how selected hosts affect `serial`.

### Practice 3: Design a Rolling Deployment

Suppose six web servers sit behind a load balancer, with at least four required to serve traffic at all times. Design a playbook outline that:

- Creates three directories via `loop` on each host.
- Deploys in batches of at most two hosts using `serial: 2`.
- Validates configuration syntax before restarting.
- Runs a health check after updating each host before allowing the next batch.
- Identifies where to drain hosts from the load balancer and re-enable them, if supported by the architecture.
- Includes error handling and recovery; never assume `serial` alone ensures zero downtime.

This is a planning exercise; verify actual redundancy capacity and health-check behavior before deploying to real systems.

### Self-Check Questions

**1. Is `loop` how Ansible runs across multiple hosts concurrently?**  
No. `loop` repeats a task over data per host; host selection and execution are governed by `hosts`, `serial`, `forks`, and strategy.

**2. Does `serial: 1` make a task process only one item?**  
No. It limits the batch to one host; that host still processes the entire list.

**3. How many times does `run_once: true` execute with `serial: 2` and six hosts?**  
Normally **three times**—once per host batch.

**4. With `delegate_to: localhost`, how many times is a regular task in a `hosts: webservers` play invoked?**  
Once per **origin host** (and per item if `loop` is used), even though the action runs on localhost.

**5. Are `throttle` and `serial` the same?**  
No. `serial` batches hosts across the **entire play**; `throttle` caps concurrent workers for a **task or block**.

**6. Is `loop_control.pause` enough to control a rolling deployment?**  
No. It only pauses between items; it provides neither health checks nor host batching.

**7. If a looped task has one `skipped` item, is the host dropped from the play?**  
Not by default. A skipped item does not mean the host failed or was removed.

**8. What else besides `serial` is needed for safe deployments?**  
Inventory verification, change previews, host limits, health checks, redundancy planning, error handling, observability, and a rollback plan.

When writing an Ansible playbook, start with two separate questions: **"What data must one host process?"** and **"Which hosts are deployed together in the same batch?"** Answer the first with `loop`/`when` and Jinja2 variables; answer the second with `hosts`, `serial`, `forks`, `throttle`, and execution strategy. Separating these two axes prevents accidental duplicate work and keeps multi-machine rollouts within controlled bounds.

## Official References

- [Ansible — Loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html)
- [Ansible — Controlling playbook execution: strategies and more](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Controlling where tasks run: delegation and local actions](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
- [Ansible — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
