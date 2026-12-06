# Reading `results` When `register` Is Used with Loops in Ansible

An Ansible playbook often has to check the status of multiple services, directories, or addresses before deciding the next configuration step. You can use `loop` to run the same task over each item and use `register` to store the outcome. However, the result of **a looped task** has a different structure from the result of a task that runs only once.

The key point is: **`register` combined with `loop` creates a variable containing a `results` list**, where each element is the result of **one loop iteration**. To read `stdout`, `rc`, `changed`, `failed`, or `skipped` for each item, you must traverse this list instead of accessing a single top-level field.

In the *Conditionals and Loops* chapter, understanding this result structure helps you apply `when`, inspect command exit codes, filter succeeded/failed entries, build reports, and make controlled changes across multiple machines.

## Learning Objectives

After this lesson, you can:

- Distinguish `register` without `loop` from `register` with `loop`.
- Read the `registered_var.results` structure and locate the result corresponding to each original element.
- Distinguish aggregate `changed`/`failed`/`skipped` statuses from per-iteration statuses.
- Use `when`, `default`, `is skipped`, `selectattr`, `rejectattr`, and `map` to process results safely.
- Understand the impact of `loop_control.loop_var`, `loop_control.label`, `until`, `ignore_errors`, and per-host `register` data.
- Practice reading, filtering, and verifying loop results on `localhost` without modifying the system.

## 1. Reviewing `loop` and `register`

**`loop`** passes each element of a list into a task. By default, the current element is accessed via the `item` variable:

```yaml
- name: Print each service name
  ansible.builtin.debug:
    msg: "Service: {{ item }}"
  loop:
    - nginx
    - ssh
    - cron
```

The task above iterates three times and emits three messages.

**`register`** saves a task's result into a variable so subsequent tasks can reference it:

```yaml
- name: Get current account name
  ansible.builtin.command: id -un
  register: account_check
  changed_when: false

- name: Display stdout of single task
  ansible.builtin.debug:
    msg: "{{ account_check.stdout }}"
```

For a non-looped task, `account_check` is typically a dictionary containing fields such as `stdout`, `rc`, `stderr`, and `changed` directly at the top level (depending on the module). Thus `account_check.stdout` is valid.

When `loop` is added, one task produces **multiple results**. Do not assume the registered variable has a single `stdout` representing every iteration.

## 2. The `results` Structure When `register` Accompanies `loop`

Consider a read-only example on a POSIX operating system:

```yaml
- name: Print each value via printf command
  ansible.builtin.command:
    argv:
      - printf
      - "%s"
      - "{{ item }}"
  loop:
    - alpha
    - beta
  register: echo_batch
  changed_when: false
```

Ansible runs `printf` twice, then stores a structure with this general shape:

```yaml
echo_batch:
  changed: false
  failed: false
  msg: All items completed
  results:
    - item: alpha
      rc: 0
      stdout: alpha
      stderr: ""
      changed: false
      failed: false
      # ... may also include cmd, stdout_lines, delta...
    - item: beta
      rc: 0
      stdout: beta
      stderr: ""
      changed: false
      failed: false
      # ... may also include cmd, stdout_lines, delta...
```

This is a **conceptual diagram**, not a byte-for-byte Ansible transcript. Returned fields depend on the module, situation, version, and callback configuration; not every run contains every key shown in the illustration.

```text
echo_batch
  |
  +-- changed / failed / skipped      <- aggregate task status
  |
  +-- results                         <- LIST of per-iteration results
       |
       +-- [0] { item: alpha, stdout: alpha, rc: 0, ... }
       |
       +-- [1] { item: beta,  stdout: beta,  rc: 0, ... }
```

| Path | Data Type | Meaning |
| --- | --- | --- |
| `echo_batch` | Dictionary | Aggregate result of the looped task. |
| `echo_batch.results` | List | List of results from each loop iteration. |
| `echo_batch.results[0]` | Dictionary | Result of the first loop iteration. |
| `echo_batch.results[0].item` | String in this example | Input value `alpha` of the first iteration. |
| `echo_batch.results[0].stdout` | String | Output string from `printf`. |
| `echo_batch.results[0].rc` | Integer | Command return code, normally `0` on success. |
| `echo_batch.changed` | Boolean | **Aggregate** changed status of the task. |

### 2.1. Right and Wrong Ways to Read It

```yaml
- name: Print stdout of the first item
  ansible.builtin.debug:
    msg: "{{ echo_batch.results[0].stdout }}"
```

Or, to process all items, loop over `results`:

```yaml
- name: Print all results per item
  ansible.builtin.debug:
    msg: "Input={{ item.item }}; output={{ item.stdout }}; rc={{ item.rc }}"
  loop: "{{ echo_batch.results }}"
```

In the second task, **`item` of the new loop is a result dictionary**; `item.item` inside it is the element from the original loop. This is a common point of confusion:

```text
Original loop:           item = "alpha"
Result-reading loop:     item = {item: "alpha", stdout: "alpha", rc: 0, ...}
                         item.item    = "alpha"
                         item.stdout  = "alpha"
```

By contrast, `echo_batch.stdout` normally **does not exist** for a task that used `loop`; accessing it raises a missing attribute error for `stdout`.

### 2.2. When Can You Rely on Numeric Indices?

`results[0]` and `results[1]` are handy for inspecting simple data, yet you should not assume the second element **always** corresponds to a fixed service on every run. The input list may change, have skipped items, or be generated dynamically from inventory/APIs.

When analyzing results, prefer reading the original identifier via `item`, e.g., `result.item.name`, rather than tying business meaning to an index. For a fixed two-element check, indexing remains valid once you are certain the list has enough elements.

## 3. Fields Inside Each Iteration's Result

Not all modules return the same structure. `ansible.builtin.command`/`shell` usually provide `rc`, `stdout`, and `stderr`; file management modules such as `file` or `stat` return different attributes.

| Common Field | When Useful? | Notes |
| --- | --- | --- |
| `item` | Correlate result with the value passed to `loop`. | May be renamed if `loop_control.loop_var` is used. |
| `rc` | Check exit code of `command`/`shell`. | Absent on many modules and skipped items. |
| `stdout`, `stdout_lines` | Parse command output. | Do not expect on `debug`, `stat`, or skipped items. |
| `stderr` | Investigate command errors. | May be empty even if task failed for another reason. |
| `changed` | See if an iteration reported a change. | Depends on module and `changed_when`. |
| `failed` | See if an iteration failed. | May appear as a flag or be inferred from result depending on context. |
| `skipped` | Distinguish items skipped by `when`. | Skipped items normally lack `stdout`/`rc`. |
| `msg` | Detailed message from module or skip/failure mechanism. | Content varies across modules. |
| `attempts` | Attempt count when combined with retry/`until`. | Present only when corresponding retry mechanism applies. |

Always check **Return Values** in the documentation for the module you use. For instance, `stat` puts file details under `stat` and does not generate `stdout`. Nor should you coerce `rc` on a module lacking an exit code just to share an expression with `command`.

A safe access pattern for general inspection:

```yaml
- name: Summarize per-item results
  ansible.builtin.debug:
    msg:
      - "Input={{ item.item | default('no-item') }}"
      - "rc={{ item.rc | default('no-rc') }}"
      - "stdout={{ item.stdout | default('no-stdout') }}"
      - "skipped={{ item.skipped | default(false) }}"
  loop: "{{ echo_batch.results | default([]) }}"
```

`default` is suitable for displaying missing status fields. When writing system-changing logic, do not use arbitrary fallback values if a missing `rc` or `stdout` is actually an error that needs investigation.

## 4. Distinguishing Aggregate Status from Per-Iteration Status

In how Ansible aggregates results for a looped task:

- `registered_var.changed` is normally `true` if **at least one** iteration reported `changed`.
- `registered_var.failed` is normally `true` if **at least one** iteration failed.
- `registered_var.skipped` is only `true` when **all** iterations were skipped (or the task was skipped via a matching mechanism); if even one iteration ran, the aggregate status is usually not skipped.

For example, with three items where conditions run only two:

```text
results[0]    alpha    ran successfully
results[1]    beta     skipped
results[2]    gamma    ran successfully
---------------------------------------
Aggregate task status: not wholly skipped
```

Therefore:

```yaml
when: echo_batch is skipped
```

does not mean "at least one item was skipped." To find skipped items, inspect individual elements of `echo_batch.results`.

Similarly, if the aggregate shows `failed: true`, that does not tell you **which item** failed. Inspect `results` and identify the corresponding `item`. When a task fails without `ignore_errors` or error handling, subsequent tasks on that host may not execute; you cannot assume a reporting task placed afterward will always run.

### 4.1. Viewing Results While Learning

```yaml
- name: Inspect full registered variable
  ansible.builtin.debug:
    var: echo_batch
```

While learning the structure, `debug: var` helps inspect the `results` list, `item`, and actual keys. In real environments, returned data may contain internal paths, module parameters, tokens, or sensitive output; do not print entire registered variables to public logs. Use `no_log: true` for tasks handling secrets where appropriate.

## 5. Combining `when` with `loop`: Reading Skipped Items Too

`when` is evaluated **separately for each item** in a loop. Consequently, items not meeting the condition are normally recorded as skipped rather than disappearing from the result structure.

```yaml
- name: Check only enabled services
  ansible.builtin.command:
    argv:
      - printf
      - "%s"
      - "{{ item.name }}"
  loop:
    - {name: alpha, enabled: true}
    - {name: beta, enabled: false}
    - {name: gamma, enabled: true}
  when: item.enabled | bool
  register: checks
  changed_when: false
```

Expected data shape:

```yaml
checks:
  results:
    - item: {name: alpha, enabled: true}
      rc: 0
      stdout: alpha
      changed: false
    - item: {name: beta, enabled: false}
      skipped: true
      skip_reason: "Conditional result was False"
    - item: {name: gamma, enabled: true}
      rc: 0
      stdout: gamma
      changed: false
```

The `skip_reason` text may vary across versions; `rc` and `stdout` **should not be accessed directly** on skipped items.

### 5.1. Processing Only Items That Ran

```yaml
- name: Print output only for items with stdout
  ansible.builtin.debug:
    msg: "{{ item.item.name }} => {{ item.stdout }}"
  loop: "{{ checks.results | selectattr('stdout', 'defined') | list }}"
```

`selectattr('stdout', 'defined')` retains dictionaries containing the `stdout` key. For the `command` example, this is a simple way to pick iterations that executed and returned command output. However, this is **not a universal definition of success**: a command can produce `stdout` while still returning a non-zero exit code. To filter for success, also check error status or `rc`.

```yaml
- name: Print only command items returning code 0
  ansible.builtin.debug:
    msg: "{{ item.item.name }} => {{ item.stdout | default('') }}"
  loop: "{{ checks.results }}"
  when:
    - item.rc is defined
    - item.rc == 0
```

If you need to process skipped items:

```yaml
- name: List skipped items
  ansible.builtin.debug:
    msg: "Skipped: {{ item.item.name }}"
  loop: "{{ checks.results }}"
  when: item is skipped
```

Ansible's `is skipped` test works well for checking whether a result dictionary was skipped. For modules returning different structures, inspect actual results before choosing attributes to filter on.

### 5.2. Filtering or Counting with Jinja2

```yaml
- name: Summarize results
  ansible.builtin.debug:
    msg:
      - "Total items={{ checks.results | length }}"
      - "Skipped count={{ checks.results | selectattr('skipped', 'defined') | selectattr('skipped') | list | length }}"
      - "Outputs={{ checks.results | selectattr('stdout', 'defined') | map(attribute='stdout') | list }}"
```

In this example, there are three items total, one skipped item, and two stdout strings. `selectattr` filters the result list; `map` extracts an attribute from each element. **Use `| list`** to materialize an iterator into a list for counting or clean printing.

To count `changed: true` results, you can use:

```jinja2
{{ checks.results | selectattr('changed', 'defined') | selectattr('changed') | list | length }}
```

Do not conclude an item modified the system simply because it has `stdout`: `changed` is the field describing change status reported by the module/task. In the example, `changed_when: false` marks `printf` as a read-only operation.

## 6. When Input Elements Are Dictionaries

In multi-machine management environments, each element of `loop` is often a dictionary describing a service:

```yaml
vars:
  service_checks:
    - name: web
      port: 8080
      enabled: true
    - name: metrics
      port: 9090
      enabled: false
```

When executing with `loop: "{{ service_checks }}"`, each iteration's result contains **the entire input dictionary** inside `result.item`, for example:

```yaml
- name: View port from original item value
  ansible.builtin.debug:
    msg: "Name={{ item.item.name }}, port={{ item.item.port }}"
  loop: "{{ service_result.results }}"
```

This is especially helpful when a command returns output without the service name. Using `result.item.name`, you can match the result back to the exact object checked.

To avoid ambiguous attribute lookups, bracket notation is also valid:

```jinja2
{{ result['item']['name'] }}
{{ result['stdout'] | default('') }}
```

For key names that might collide with dictionary methods such as `items`, `keys`, or `values`, bracket syntax `['key']` is clearer and safer than dot notation.

## 7. `loop_control`: Renaming the Loop Variable and Reading Results

Ansible lets you rename the default loop variable `item` via `loop_control.loop_var`. This helps with nested loops or when you want a more descriptive variable name.

```yaml
- name: Check labels
  ansible.builtin.command:
    argv:
      - printf
      - "%s"
      - "{{ target.name }}"
  loop:
    - {name: alpha}
    - {name: beta}
  loop_control:
    loop_var: target
    label: "{{ target.name }}"
  register: renamed_checks
  changed_when: false
```

Here, `target` replaces `item` in the first task. Each iteration result carries `ansible_loop_var: target` and stores the input data under the `target` key:

```yaml
renamed_checks:
  results:
    - ansible_loop_var: target
      target: {name: alpha}
      stdout: alpha
      rc: 0
    - ansible_loop_var: target
      target: {name: beta}
      stdout: beta
      rc: 0
```

When reading results in a later task, use `item.target.name` if the **result-reading loop** still uses the default name `item`:

```yaml
- name: Print result for each target
  ansible.builtin.debug:
    msg: "{{ item.target.name }} => {{ item.stdout }}"
  loop: "{{ renamed_checks.results }}"
```

**`loop_control.label` only changes the display label** of each iteration; it does not modify the input dictionary itself or remove data from `register` results. Never use `label` as a secret-masking mechanism: protecting sensitive info requires `no_log` and log restrictions.

With `loop_control.index_var`, you can name a loop index variable. However, when deciding actions for a specific service, prefer identifiers inside `item` rather than inferring from indices, since list order can change.

## 8. Handling Error Results and `until` per Iteration

### 8.1. Non-Zero Return Codes and Failed Tasks

A command returning `rc != 0` is normally marked failed by `command`. If you want to **collect all results for later analysis**, you can test with `ignore_errors: true`, remembering that it lets the play continue **past ignorable task errors**, without turning a failed check into a successful one.

```yaml
- name: Check paths on localhost
  ansible.builtin.command:
    argv:
      - test
      - -e
      - "{{ item }}"
  loop:
    - /etc/hosts
    - /nonexistent-example-path
  register: path_checks
  changed_when: false
  ignore_errors: true

- name: Report failed check entries
  ansible.builtin.debug:
    msg: "Path={{ item.item }}, rc={{ item.rc | default('N/A') }}"
  loop: "{{ path_checks.results }}"
  when: item is failed
```

If `/etc/hosts` exists and the example path does not, the first iteration gets code `0` and the second gets non-zero. The failed entry may show `failed: true`; `path_checks`'s aggregate status may also be failed even though `ignore_errors` allows the next task to run.

This pattern is for deliberate **observation** and reporting. In critical deployment workflows, do not apply `ignore_errors: true` broadly and skip evaluating outcomes. Use `ansible.builtin.assert` or `ansible.builtin.fail` to halt on policy violations after collecting evidence.

### 8.2. `failed_when` and `changed_when`

Both keywords are evaluated per loop iteration, so they affect the status fields inside `results`:

```yaml
- name: Check without reporting changes
  ansible.builtin.command:
    argv: [printf, "%s", "{{ item }}"]
  loop:
    - alpha
    - beta
  register: value_checks
  changed_when: false
```

`changed_when: false` makes sense for read-only tasks; it **does not** alter `rc` or `stdout`. `failed_when` lets you define custom failure conditions, though it must be crafted carefully so system errors are not masked. Conditions referencing the `register` variable during the loop observe **the current iteration's** result per Ansible semantics; once the task finishes, that variable holds the aggregated result set.

### 8.3. Combining with `until`

A task can retry each item until a condition is met:

```yaml
- name: Retry check command for each item
  ansible.builtin.command:
    argv: [printf, "%s", "{{ item }}"]
  loop:
    - alpha
    - beta
  register: retried_checks
  until: retried_checks.rc == 0
  retries: 3
  delay: 1
  changed_when: false
```

When `until` is evaluated for **each iteration**, `retried_checks` represents the result of the iteration currently being tried; **after the entire task finishes**, `retried_checks.results` is the list of per-item results. Iterations may include an `attempts` field indicating attempt count. Do not write `until: retried_checks.results[0].rc == 0` as if the aggregated list existed during the first iteration.

When multiple retries occur, each item's final entry in `results` does not necessarily retain full details from every intermediate attempt; investigating individual retries may require running at a suitable verbosity level while avoiding leaking sensitive data.

## 9. Registered Results Are Host-Scoped and Ephemeral

When a play targets multiple machines via inventory:

```yaml
- name: Check accounts on web servers
  hosts: web
  gather_facts: false
  tasks:
    - name: Run check for each value
      ansible.builtin.command:
        argv: [printf, "%s", "{{ item }}"]
      loop: [a, b]
      register: web_checks
      changed_when: false
```

Each selected host maintains **its own `web_checks` variable in that host's context**. `web01` and `web02` share the variable name while holding independent execution results. `register` **does not automatically merge** results from all hosts into one shared list on the control node.

If you need another host's results, use `hostvars['web01']['web_checks']` when the variable exists and is accessible. However, do not assume every host ran the task, remained reachable, or returned identical result keys. For multi-machine summary reports, design an explicit aggregation step and handle unreachable or skipped hosts.

Variables created by `register` serve the **current playbook run**; they are not automatically persisted across runs. If cross-run state is needed, use an explicit, controlled storage mechanism rather than confusing it with fact caches or external state files.

## 10. Full Practice: Inspecting, Filtering, and Verifying `results`

The practice lab below uses `localhost` on Linux/macOS or a POSIX environment with Ansible, Python, and `printf`. No external SSH is required, no files are created or deleted, and `root` privileges are unnecessary.

### Step 1 — Create the Demonstration Playbook

```bash
mkdir -p ~/ansible-loop-results-lab
cd ~/ansible-loop-results-lab

cat > loop-results.yml <<'EOF'
---
- name: Read register results in a loop
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    candidates:
      - {name: alpha, enabled: true}
      - {name: beta, enabled: false}
      - {name: gamma, enabled: true}
  tasks:
    - name: Check each enabled candidate
      ansible.builtin.command:
        argv:
          - printf
          - "%s"
          - "{{ item.name }}"
      loop: "{{ candidates }}"
      loop_control:
        label: "{{ item.name }}"
      when: item.enabled | bool
      register: probe_batch
      changed_when: false

    - name: Print data types and aggregate results
      ansible.builtin.debug:
        msg:
          - "results type={{ probe_batch.results | type_debug }}"
          - "total={{ probe_batch.results | length }}"
          - "changed={{ probe_batch.changed | default(false) }}"
          - "skipped={{ probe_batch.skipped | default(false) }}"

    - name: Print items that executed successfully
      ansible.builtin.debug:
        msg: "{{ item.item.name }} => {{ item.stdout }} (rc={{ item.rc }})"
      loop: "{{ probe_batch.results }}"
      loop_control:
        label: "{{ item.item.name }}"
      when:
        - item.rc is defined
        - item.rc == 0

    - name: Print skipped items
      ansible.builtin.debug:
        msg: "Skipped: {{ item.item.name }}"
      loop: "{{ probe_batch.results }}"
      loop_control:
        label: "{{ item.item.name }}"
      when: item is skipped

    - name: Summarize using Jinja2 filters
      ansible.builtin.debug:
        msg:
          - "skipped={{ probe_batch.results | selectattr('skipped', 'defined') | selectattr('skipped') | list | length }}"
          - "outputs={{ probe_batch.results | selectattr('stdout', 'defined') | map(attribute='stdout') | list }}"

    - name: Verify result counts
      ansible.builtin.assert:
        that:
          - probe_batch.results | length == 3
          - (probe_batch.results | selectattr('stdout', 'defined') | list | length) == 2
          - (probe_batch.results | selectattr('skipped', 'defined') | selectattr('skipped') | list | length) == 1
          - not probe_batch.changed
EOF
```

### Step 2 — Check and Run

```bash
ansible-playbook -i 'localhost,' loop-results.yml --syntax-check
ansible-playbook -i 'localhost,' loop-results.yml
```

**Expectation:** `probe_batch.results` is a list of three items; `alpha` and `gamma` have corresponding `stdout`, while `beta` is skipped. Overall `changed` status is false because the `command` task is marked read-only via `changed_when: false`. All `assert` checks should pass.

The `debug` tasks with `when` will show skipped status for iterations not matching the **result-reading loop's** condition; that does not alter the `probe_batch.results` data recorded in the first task.

### Step 3 — Access a Single Element to Understand Paths

Add a `debug` task after `Verify result counts`:

```yaml
- name: Display first result
  ansible.builtin.debug:
    msg:
      - "{{ probe_batch.results[0].item.name }}"
      - "{{ probe_batch.results[0].stdout }}"
```

Ensure the `-` of the new task aligns at the same level as the other tasks under `tasks`. Index access is valid here because the lab knows `alpha` is the first element.

### Step 4 — Try Common Mistakes

In a `debug` task, try replacing `probe_batch.results[0].stdout` with `probe_batch.stdout` and re-run. Observe the missing attribute error. Restore the correct path afterward.

Next, try replacing `item.item.name` with `item.name` in a result-reading task. Because `item` is now a **result dictionary**, it normally has no top-level `name` key; the name lives at `item.item.name`.

### Step 5 — Try `loop_control.loop_var` (Advanced)

In the first task, switch the loop variable to `candidate`:

```yaml
loop: "{{ candidates }}"
loop_control:
  loop_var: candidate
  label: "{{ candidate.name }}"
when: candidate.enabled | bool
```

Also change `"{{ item.name }}"` in `argv` to `"{{ candidate.name }}"`. When reading `results` in subsequent tasks, use `item.candidate.name` instead of `item.item.name`. This change shows how the result structure reflects the chosen loop variable name.

## 11. Common Errors and Resolutions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `'dict object' has no attribute 'stdout'` | Reading `batch.stdout` on a looped task. | Use `batch.results` and read `result.stdout` per iteration. |
| `'list object' has no attribute 'stdout'` | Reading `batch.results.stdout` as if it were a dict. | `results` is a list; loop over it or index an element first. |
| `item.item` has no `name` | Input item is not a dict with `name`, or task uses a custom `loop_var`. | Inspect actual structure inside `results`; use the right key name. |
| Error accessing `rc` or `stdout` on an entry | Entry was skipped, module does not return that field, or failed pre-run. | Use `is defined`, `is skipped`, and check module Return Values. |
| `registered.failed` is true yet failing item is unknown | Looking only at aggregate status. | Iterate `results`, check `item is failed` or inspect `rc`. |
| `registered.skipped` is false despite skipped entries | Not all iterations were skipped. | Filter `results` per entry for `skipped`. |
| `beta`'s result appears in list without stdout | `when` skips an iteration without removing input items. | Check `skipped`; avoid reading stdout of skipped entries. |
| `item` suddenly becomes a complex dict | New loop is iterating over registered results. | Distinguish current `item` from `item.item` of the original loop. |
| All results missing on one host | Host not targeted, unreachable, or task never ran. | Check `hosts`, `--limit`, host state, conditions, and defined variables. |
| Downstream result task did not run after one item failed | Unhandled error halted the host's task flow. | Use `ignore_errors`/`block`/`rescue` if needed, while still evaluating real errors. |
| `changed: true` on read-only command | `command` cannot know whether a command changes state. | Set `changed_when: false` when sure it is read-only; prefer idempotent modules. |
| Logs reveal sensitive data from results | `debug: var` or `loop_control.label` prints private info. | Never put secrets in `item`, use `no_log`, and control log access. |

## 12. Principles to Apply in Real Playbooks

1. **Design input data with clear identifiers.** When checking multiple services, a list of dicts containing `name`, `port`, and `enabled` correlates results to their source much better than a contextless list of strings.
2. **Always separate aggregate and per-iteration levels.** `batch.failed` answers whether any iteration failed; `batch.results` tells you which one and with what output.
3. **Never assume fields always exist.** Check `rc is defined`, `item is skipped`, or `stdout is defined` before consuming data across different modules.
4. **Keep results explainable.** In observation tasks, use `changed_when: false`; when modifying systems, rely on idempotent modules and real state.
5. **Inspect each host individually.** The same playbook running across multiple machines can produce different `results` lists due to conditions, permissions, or machine state.
6. **Do not hide critical errors.** `ignore_errors` helps compile summary reports, yet does not replace stopping or handling errors; never use `failed_when: false` unconditionally to mark tasks successful.
7. **Protect data inside results.** Logs, `register` variables, and callbacks can capture command arguments, internal paths, or secrets. Use Ansible Vault for secrets at rest and `no_log` appropriately during execution.

## 13. Self-Check Questions

1. When `register: run_info` is used on a looped task, why can `run_info.stdout` cause an error?
2. What data type is `run_info.results`, and what does each element represent?
3. If an item is skipped, is it guaranteed to disappear from `results`?
4. What does top-level `run_info.skipped` mean when only one item was skipped?
5. A `command` iteration has `rc: 0` and `stdout: abc`. How do you read both values while looping over `run_info.results`?
6. If an input item is `{name: web, port: 80}`, where do you find `name` inside the result?
7. Does `selectattr('stdout','defined')` suffice to prove all commands succeeded? Why?
8. When the first task uses `loop_control.loop_var: target`, under which key is the input element stored in each result?
9. How does `until` with `loop` differ from reading `results` after the entire task completes?
10. Why shouldn't `debug: var: run_info` be considered unconditionally safe in production?

**Suggested Answers:** (1) Because `stdout` resides inside each `results` element; (2) a list of result dictionaries; (3) no, skipped iterations usually produce an entry with `skipped: true`; (4) not all iterations were skipped; (5) `item.rc`, `item.stdout`; (6) `item.item.name` when looping over results; (7) no, you must check `rc`/`failed`; (8) the `target` key; (9) `until` evaluates the current iteration's result, whereas the aggregate list exists after the task finishes; (10) results may contain metadata or sensitive secrets.

## References

- [Ansible — Loops: Registering variables with a loop](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html)
- [Ansible — Conditionals: registered variables and loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html)
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — `ansible.builtin.command` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html)
- [Ansible — Handling errors in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
