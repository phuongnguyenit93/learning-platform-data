# Combining `when` with `loop` and Handling Empty Loops in Ansible

## 1. Common Challenges When Automating Over Lists

In Ansible, a single task may have to process multiple accounts, software packages, services, config files, or hosts. However, **not every item qualifies for processing**. For instance, within a single application list, only services with `enabled: true` and matching the target deployment environment should receive configuration.

In addition, a list may be **empty**, undeclared, or returned from an API with zero records. A playbook needs to distinguish:

- **No elements:** zero module executions inside the loop.
- **Elements present, but all excluded by `when`:** Ansible evaluates the condition per item and skips each execution.
- **Valid elements present:** the task runs specifically for the selected items.

In module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, this technique bridges inventory, playbooks, modules, Jinja2 variables, roles/collections, and change checks before multi-host operations. It also prevents targeting the wrong objects or mistakenly treating missing input data as a successful deployment.

**Learning Objectives:**

1. Understand the order in which Ansible prepares `loop` and evaluates `when` on each `item`.
2. Use `default([])` to handle **optional undefined lists**.
3. Distinguish an empty list from all items being skipped, and know when to use `assert` to raise an error.
4. Handle lists of dictionaries, boolean variables, loops over mappings, and `register.results`.
5. Write playbooks with verifiable examples without needing real target-machine connections.

## 2. How `when` Combines with `loop`

`loop` requires a **list** and exposes each element via the default `item` variable. `when` is a Jinja2 conditional expression; when placed alongside `loop`, Ansible **evaluates `when` separately for each element**. If the condition is true, the module runs for that element; if false, that element is skipped.

```yaml
---
- name: Demonstrate filtering items in a loop
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Print numbers greater than 5
      ansible.builtin.debug:
        msg: "Evaluating number {{ item }}"
      loop: [0, 2, 4, 6, 8, 10]
      when: item > 5
```

Expected outcome:

| `item` | `item > 5` | Status |
| ---: | :---: | --- |
| 0 | false | skipped |
| 2 | false | skipped |
| 4 | false | skipped |
| 6 | true | `debug` task runs |
| 8 | true | `debug` task runs |
| 10 | true | `debug` task runs |

**Key distinction:** `when` does not transform the entire list into a new list. It decides **whether to run the module for the current item**. Skipped items can still appear in the task's output if you use `register`.

```mermaid
flowchart TD
    A["Ansible resolves the list for loop"] --> B{"Does the list have items?"}
    B -->|"No"| Z["No module calls<br/>Loop has no items"]
    B -->|"Yes"| C["Pick current item"]
    C --> D{"Is when true for item?"}
    D -->|"No"| E["Mark iteration as skipped"]
    D -->|"Yes"| F["Execute module for item"]
    E --> G{"More items?"}
    F --> G
    G -->|"Yes"| C
    G -->|"No"| H["Aggregate task results"]
```

### Write `when` Expressions Directly Without Extra Interpolation Braces

Correct:

```yaml
when: item > 5
```

Avoid:

```yaml
when: "{{ item > 5 }}"
```

`when` is already a Jinja2 expression evaluation context, so **`{{ ... }}` is unnecessary**. Conversely, values inserted into module parameters use interpolation, such as `msg: "{{ item }}"` or `name: "{{ item.name }}"`.

## 3. Empty Lists: No Item Exists to Evaluate `when`

Consider the task:

```yaml
- name: Show each package in the list
  ansible.builtin.debug:
    msg: "Package to process: {{ item }}"
  loop: []
  when: item != 'nginx'
```

The list `[]` has no items; Ansible **does not run the module and does not evaluate `when` against any item**. Some callbacks may display a message saying the task was skipped due to an empty list; exact formatting depends on callback and version.

Avoid misinterpreting this as:

- "The condition `item != 'nginx'` evaluated to false" — **wrong**, because no item was checked.
- "The task successfully configured a machine" — **wrong**, because the module was never invoked.
- "The playbook must always fail on an empty list" — **wrong**, because an empty list is often a valid loop input.

If an empty list is **acceptable** under operational policy, skipping is right. If an empty list is a **data error**, add a separate validation task before the loop.

### Three Easily Confused States

| Input Data | Mechanism | Interpretation |
| --- | --- | --- |
| `[]` | No items | Zero module calls |
| `[{'enabled': false}]`, `when: item.enabled` | One item, `when` false | One item skipped |
| `[{'enabled': true}]`, `when: item.enabled` | One item, `when` true | Module runs once |

The number of times a module actually runs **is not synonymous** with the number of elements in the input list.

## 4. Undefined List Variables: `default([])`

A common mistake is writing `when` to "protect" a missing loop variable:

```yaml
# Error-prone when optional_packages is undefined
- name: Print optional packages
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ optional_packages }}"
  when: optional_packages is defined
```

Here Ansible still must prepare data for `loop`. If `optional_packages` has no value, an error can occur **before any item exists to evaluate `when`**. `when: optional_packages is defined` is not a substitute for a valid iterator.

The solution when the list is genuinely **optional**:

```yaml
- name: Display optional packages if present
  ansible.builtin.debug:
    msg: "Package: {{ item }}"
  loop: "{{ optional_packages | default([]) }}"
```

`default([])` turns an **undefined** variable into an empty list. With no items, Ansible performs zero iterations instead of failing on a missing variable.

**Watch out for `null` data:** by default, `default([])` replaces *undefined* values, **not values explicitly declared as `null`/`None`**. You may see `default([], true)` used to replace falsy values too, but that also replaces `false`, `0`, and empty strings. If the list is critical input, **validate the exact type** rather than using an overly broad fallback that hides bad data.

### Comparing Cases

| State of `optional_packages` | `optional_packages \| default([])` | Recommended Handling |
| --- | --- | --- |
| Undeclared | `[]` | Reasonable for optional variables |
| `[]` | `[]` | Does not invoke module |
| `['curl', 'git']` | Two-item list | Evaluates each item |
| `null` | Remains `null` | Invalid list data; normalize or fail |
| `'curl'` | Remains string | Do not treat a string as an item list to loop |
| `false` | Remains boolean | Wrong type; do not silently treat as empty list |

Thus, **`default([])` is a mechanism for "absent optional variable," not a schema validator**. If an API or inventory may return `null`, decide explicitly whether `null` means "nothing selected" or invalid data.

## 5. When an Empty List Is an Error: Validate Before Looping

Suppose an account list must contain at least one element before granting permissions. Skipping an empty loop could leave a pipeline green even though zero accounts were processed.

```yaml
---
- name: Validate required account list
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    required_accounts:
      - deploy
      - monitor

  tasks:
    - name: Confirm account list is valid and non-empty
      ansible.builtin.assert:
        that:
          - required_accounts is defined
          - required_accounts is sequence
          - required_accounts is not string
          - required_accounts is not mapping
          - (required_accounts | default([]) | length) > 0
        fail_msg: "required_accounts must be a non-empty list"

    - name: Display accounts needing permissions
      ansible.builtin.debug:
        msg: "Account: {{ item }}"
      loop: "{{ required_accounts }}"
```

`assert` acts as a **data validation gate** here. It does not create users itself. `is sequence`, `is not string`, and `is not mapping` avoid mistaking a string or dictionary for a list. In critical schemas, also validate **per-item types**, name formats, and uniqueness before running real modules.

If policy permits an empty list yet you still want an explanatory log, use an independent task:

```yaml
- name: Notify there are no optional packages to process
  ansible.builtin.debug:
    msg: "optional_packages list is empty; no changes needed"
  when: (optional_packages | default([]) | length) == 0

- name: List optional packages
  ansible.builtin.debug:
    msg: "Package: {{ item }}"
  loop: "{{ optional_packages | default([]) }}"
```

The first task runs when the list is empty, helping log readers distinguish "intentionally nothing to do" from "failed loop." It does not modify input data or inject items into the subsequent loop.

## 6. Self-Contained Example: Combining Multiple Conditions per Object

The hands-on example below uses only `ansible.builtin.debug`, running directly on the control node so it **installs no packages and touches no target machines**. Create `select-services.yml`:

```yaml
---
- name: Select services to deploy in production
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    target_environment: production
    candidate_services:
      - name: billing
        enabled: true
        environment: production
        port: 8080
      - name: reports
        enabled: false
        environment: production
        port: 8081
      - name: catalog
        enabled: true
        environment: staging
        port: 8082
      - name: search
        enabled: true
        environment: production
        port: 8083

  tasks:
    - name: Notify when there are no candidate services
      ansible.builtin.debug:
        msg: "No services to evaluate"
      when: (candidate_services | default([]) | length) == 0

    - name: Print selected service info for production
      ansible.builtin.debug:
        msg: "Selected {{ item.name }} on port {{ item.port }}"
      loop: "{{ candidate_services | default([]) }}"
      loop_control:
        label: "{{ item.name | default('unnamed') }}"
      when:
        - item.enabled | default(false) | bool
        - item.environment | default('') == target_environment
      register: service_selection

    - name: Summarize count of qualifying items
      ansible.builtin.debug:
        msg: >-
          Number of debug executions:
          {{ service_selection.results | default([])
             | rejectattr('skipped', 'equalto', true)
             | list | length }}
```

Execute:

```bash
ansible-playbook -i localhost, select-services.yml --syntax-check
ansible-playbook -i localhost, select-services.yml
```

The comma in `-i localhost,` denotes a single-line host list inventory; in this example the play also sets `connection: local`. No SSH connection to other hosts is needed.

**Each item is handled as follows:**

| Service | `enabled` | `environment` | Outcome |
| --- | :---: | --- | --- |
| `billing` | true | production | Runs debug task |
| `reports` | false | production | Skipped due to `enabled` |
| `catalog` | true | staging | Skipped due to wrong environment |
| `search` | true | production | Runs debug task |

`when` can be a list of conditions; Ansible applies **AND** across conditions. To express OR, write an expression like `when: item.role == 'web' or item.role == 'api'` or use the `in` operator on an allowed list.

The final task reports **two debug executions selected**. `rejectattr('skipped', 'equalto', true)` removes entries marked skipped from `results`. In this simple debug example, remaining entries represent actual executions; in real scenarios you must also inspect **`failed`**, **`changed`**, and module business outcomes rather than assuming "not skipped" means success.

### Try Making the List Empty

Change in a copy of `select-services.yml`:

```yaml
candidate_services: []
```

Then:

1. The empty-notification task runs.
2. The `loop` task invokes `debug` for zero services.
3. The summary task displays **0** selected runs because `results` is empty.

If you **delete** the `candidate_services` key completely, the two tasks with `default([])` behave identically. If you set `candidate_services: null`, that is a **different** input requiring normalization/type checking; this example does not attempt to coerce `null` into a list.

## 7. `when` Checks Each Item, Not the Whole List Once

Consider:

```yaml
- name: Print enabled packages
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: "{{ packages | default([]) }}"
  when: item.enabled | default(false) | bool
```

Here `item.enabled` varies per element. If `packages` has 100 dictionaries, Ansible evaluates the condition 100 times, running the module for matching items and recording skipped for non-matching ones.

If the requirement is to **block the entire task** when an environment is not permitted, place a condition independent of `item`:

```yaml
- name: Print packages only in test environment
  ansible.builtin.debug:
    msg: "Package: {{ item }}"
  loop: "{{ packages | default([]) }}"
  when: target_environment == 'staging'
```

Since the condition does not depend on `item`, it yields the same outcome for every element. Nevertheless, Ansible still prepares the loop and checks the condition per item; it is not a "pre-loop controller" that skips reading the loop variable. For large lists and a global condition that can disable an entire group of work, consider structuring tasks/`include_tasks` appropriately.

### Combining Global and Per-Item Conditions

```yaml
when:
  - deployment_enabled | default(false) | bool
  - item.enabled | default(false) | bool
  - item.environment | default('') == target_environment
```

The three conditions combine with AND: deployment must be allowed, the item must be enabled, and the item must match the environment. Although `default(false)` prevents errors when a field is missing, malformed metadata should still raise an error when safety-critical.

## 8. When to Pre-Filter a List vs. When to Use `when`?

Another way to reduce skipped items in output is **filtering the list before looping**, passing the filtered list directly:

```yaml
- name: Print enabled services after pre-filtering
  ansible.builtin.debug:
    msg: "Service: {{ item.name }}"
  loop: >-
    {{ candidate_services | default([])
       | selectattr('enabled', 'equalto', true)
       | list }}
  loop_control:
    label: "{{ item.name }}"
```

When `enabled` is a true boolean with uniform structure, the task receives only items with `enabled: true`. If none match, **the resulting loop is also empty**.

| Option | Advantage | Caveat |
| --- | --- | --- |
| `loop: list` and `when: item.enabled` | Clearly shows why each item was skipped; easy to debug while learning | Can generate many skipped lines in logs |
| `loop: list \| selectattr(...) \| list` | Input contains only items to execute; cleaner logs | Filtered items are absent at task level; filter logic must be checked separately |
| Task group in `include_tasks` | Applies multiple steps per item, separates workflow | Needs separate task file; distinguish dynamic include from static import |

Do not assume `selectattr('enabled', 'equalto', true)` behaves identically to `item.enabled | bool` if source data contains `"true"` strings, numbers, or missing keys. **Normalize data types** and match conditions to the schema before switching filtering methods.

## 9. Looping Over Dictionaries or Empty Mappings

`loop` is tailored for **lists**. For a mapping, convert it into a list of key/value pairs. Ansible supports `dict2items` or `query('dict', ...)`.

Example:

```yaml
---
- name: Iterate service ports declared by name
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    service_ports:
      web: 8080
      metrics: 9090
      legacy: 0

  tasks:
    - name: Print services with valid ports
      ansible.builtin.debug:
        msg: "{{ item.key }}: {{ item.value }}"
      loop: "{{ query('dict', service_ports | default({})) }}"
      when: (item.value | int) > 0
```

`query('dict', ...)` produces a list of elements with `item.key` and `item.value`. With `service_ports: {}` or an undeclared variable, `default({})` yields an empty mapping and `query('dict', ...)` yields an empty list.

An equivalent using the filter:

```yaml
loop: "{{ service_ports | default({}) | dict2items }}"
```

Here, `legacy: 0` exists in the list and is skipped by `when`; if the mapping is completely empty, zero iterations happen. These are two distinct situations even though the module execution count is the same.

## 10. `register`: Results of Empty Loops and Skipped Items

When a task uses `register` with `loop`, the registered variable normally contains a **`results`** field holding a list of per-item outcomes. Top-level `changed`, `failed`, and `skipped` flags describe the overall task status. Per Ansible documentation, aggregate `changed` or `failed` can be true if at least one item changed/failed; aggregate `skipped` is true when all items are skipped.

Example:

```yaml
- name: Read info for each enabled service
  ansible.builtin.debug:
    msg: "Evaluating service {{ item.name }}"
  loop: "{{ candidate_services | default([]) }}"
  when: item.enabled | default(false) | bool
  register: loop_report

- name: Display info per item
  ansible.builtin.debug:
    msg: >-
      item={{ item.item.name | default('unnamed') }};
      skipped={{ item.skipped | default(false) }}
  loop: "{{ loop_report.results | default([]) }}"
  loop_control:
    label: "{{ item.item.name | default('unnamed') }}"
```

In the second task, `item` is **a result** from the previous looped task, so `item.item` is the **source object** from that iteration. Do not access `loop_report.stdout` or `loop_report.item` as if it were a non-looped task.

When `candidate_services` is empty, `loop_report.results` is normally an empty list; `loop: "{{ loop_report.results | default([]) }}"` invokes `debug` zero times. Distinguish the two cases explicitly:

```yaml
- name: Report empty input service list
  ansible.builtin.debug:
    msg: "No services in the list"
  when: (candidate_services | default([]) | length) == 0

- name: Report list had data but no item qualified
  ansible.builtin.debug:
    msg: "Candidate services exist, yet none were selected"
  when:
    - (candidate_services | default([]) | length) > 0
    - >-
      (loop_report.results | default([])
       | rejectattr('skipped', 'equalto', true)
       | list | length) == 0
```

**Do not rely solely on `loop_report is skipped` to conclude the source list was empty**: a loop with items that are all skipped by `when` can also have an aggregate skipped status. To know **there was no input data**, check the source's `length`; to know **no item qualified**, check results after filtering out skipped ones.

### Key Limitations When Reading Results

- A skipped item may **lack** `rc`, `stdout`, or module-specific return fields; read them only after checking.
- A failing item can mark the overall task failed and halt subsequent tasks on that host; if error handling is needed, use `block/rescue` or a vetted error strategy.
- A looped task that never ran due to tag filtering or execution scope may not create `loop_report` at all; add `is defined` when such branches exist.
- `register` is not persistent storage across separate playbook runs.

## 11. Loop Control, Item Naming, and Log Safety

When an item is a large dictionary, default output can dump a lot of data. Use `loop_control.label` to show the most meaningful field:

```yaml
- name: Check enabled service
  ansible.builtin.debug:
    msg: "Evaluating {{ svc.name }}"
  loop: "{{ candidate_services | default([]) }}"
  loop_control:
    loop_var: svc
    label: "{{ svc.name | default('unnamed') }}"
  when: svc.enabled | default(false) | bool
```

`loop_control.loop_var: svc` renames the loop variable from `item` to `svc`, helpful when calling included task files or avoiding variable collisions across nested loops. **Once `loop_var` is changed, use `svc` consistently** in the module, `label`, and `when`.

`label` only reduces text printed in loop logs; it **does not mask secrets**. If a list contains tokens or passwords, never place them in `name`, `msg`, or `label`. Use Vault/secrets store along with `no_log: true` for tasks handling secrets, and control log access.

### Avoiding Errors When an Item Lacks a Field

For optional data:

```yaml
when:
  - item.enabled | default(false) | bool
  - item.name is defined
```

For complex objects, these checks prevent referencing missing fields. However, if `name` is mandatory for a security or authorization task, silently skipping an item can be an **operational bug**. In that case, validate input completeness with `assert` or a dedicated validation step before calling the module.

## 12. Notes for Multi-Host Runs and Fact-Based Conditionals

`when` is evaluated per **current host** and per **current item**. One host may deploy `billing` while another skips it because host variables differ. When inputs come from `host_vars`/`group_vars` or facts, verify outcomes per host.

Example installing packages only on Debian:

```yaml
- name: Ensure Debian-declared packages are installed
  ansible.builtin.package:
    name: "{{ item }}"
    state: present
  loop: "{{ debian_packages | default([]) }}"
  when: ansible_facts['os_family'] == 'Debian'
```

This example requires facts containing `os_family` to have been gathered or supplied earlier. If `gather_facts: false` without corresponding facts, the condition can fail on a missing variable. You can guard with `ansible_facts.get('os_family', '') == 'Debian'` when `ansible_facts` exists or use explicit checks; however, for OS-based deployment policies, **missing facts should be detected and handled**, not treated as a different OS.

Remember `loop: []` still runs zero items even when the host condition is true. Conversely, with 20 items and a false host condition, 20 skipped results may appear due to per-item evaluation.

## 13. When You Need Multiple Tasks per Item

One task in `loop` invokes **one module/action** per item. You cannot attach `loop` directly to a `block` as if the block were a loopable action; if multiple steps are needed for each service, a common design uses dynamic `ansible.builtin.include_tasks`.

Structural example (**requires creating the referenced task file if practicing**):

```yaml
- name: Load task sequence for each enabled application
  ansible.builtin.include_tasks: tasks/configure-one-service.yml
  loop: "{{ candidate_services | default([]) }}"
  loop_control:
    loop_var: service_item
    label: "{{ service_item.name | default('unnamed') }}"
  when: service_item.enabled | default(false) | bool
```

When the list is empty, zero includes occur. When an item is skipped, the task file is not loaded for that item. `tasks/configure-one-service.yml` can reference `service_item` across multiple tasks inside. Distinguish this from `import_tasks`, since import is static reuse and has different condition-application rules.

This is only a syntax illustration for include, **not a standalone runnable example** because the child file is not provided. The self-contained example in Section 6 needs no external files.

## 14. Common Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `'optional_packages' is undefined` despite `when: optional_packages is defined` | `loop` still needs a valid iterator before checking `item` | Use `loop: "{{ optional_packages \| default([]) }}"` |
| `Invalid data passed to 'loop'` | Input is string, mapping, `null`, or non-list type | Validate schema; use `dict2items` for mappings |
| `'item' is undefined` | `when` references `item` on non-loop task or renamed `loop_var` | Put `when` on the looped task and use matching variable name |
| Task does nothing yet play stays green | Empty list treated as valid by default | Add `assert` if at least one item is required |
| Items exist yet all show skipped | `when` is false for every item, or value is string/wrong type | Inspect metadata and boolean types; use controlled `debug` |
| Numeric comparison behaves wrongly | Comparing string with number or misplaced filter | Apply `\| int` on appropriate values |
| `result.stdout`/`rc` missing | Item was skipped or module lacks that field | Iterate `results` per item and check fields first |
| `register` result misread as empty data | Confusing empty loop with all items skipped | Compare `length` of source list and `results` |
| Logs cluttered with many skipped lines | Many items excluded by `when` | Consider pre-filtering with `selectattr` if schema is clear |
| Secrets appear in item/label | Printing dictionary holding passwords | Use `no_log` and labels without sensitive data |
| Check with `--check` misses an error | Some modules do not run or simulate fully | Read check-mode support level; verify in test environment |

### Layered Debugging Process

1. **Input:** Does the list variable exist, have the right type, and contain items?
2. **Iterator:** Does `loop` receive a proper list, or does it need `default([])`/`dict2items`?
3. **Condition:** Does `when` read the right fields/types on `item` and per-host variables?
4. **Execution:** How many times and on which hosts did the module actually run?
5. **Results:** How many items are in `register.results`, and which are skipped/failed/changed?
6. **Business rule:** Is processing zero items permitted, or should it fail?

Following this sequence prevents tweaking Jinja2 expressions when the real problem is missing source data or the wrong inventory.

## 15. Verifying Scope and Changes Before Operations

For the self-contained `select-services.yml` playbook from Section 6:

```bash
# Does not run modules: check playbook structure
ansible-playbook -i localhost, select-services.yml --syntax-check

# Does not run modules: inspect selected hosts
ansible-playbook -i localhost, select-services.yml --list-hosts

# Safe example run on localhost (uses only debug module)
ansible-playbook -i localhost, select-services.yml
```

For real deployment playbooks, first verify host patterns and total affected elements, then run `--check --diff` on modules supporting them. `--check` does not guarantee all runtime conditions match real execution, especially when an earlier task creates files, facts, or results needed by a later task.

When different hosts receive different lists, verify both total item count and **qualifying item count** per host. An empty loop can be normal in staging, yet a critical error if production strictly requires targets. Never apply the same empty fallback across both situations without an explicit policy decision.

## 16. Practice Exercises

1. **`when` per item:** Replace `loop` in the number example with `[1, 5, 6, 9]`; predict how many `debug` executions run and which items skip.
2. **Empty list:** Set `loop: []` and add a preceding `debug` task to explicitly log that there are no items to process.
3. **Undefined variable:** Use `loop: "{{ optional_packages }}"` when the variable does not exist and explain the error; fix with `default([])` and verify.
4. **Required list:** Use `assert` to guarantee `required_accounts` has at least one entry before looping; verify the play stops properly when empty.
5. **Dictionary and condition:** Given a `service_ports` mapping containing one service with port 0, use `query('dict', ...)` and `when` to skip that service.
6. **All items skipped:** Change `enabled: false` on every service in a copy of Section 6's example. Explain the difference between a non-empty source list and zero processed items.
7. **Inspect `results`:** Print `service_selection.results` (in a lab environment only), then use `rejectattr('skipped', 'equalto', true)` to count non-skipped items.
8. **Input safety:** Test setting `candidate_services: null` and `candidate_services: "billing"` in a copy; explain why these values should not be silently turned into valid lists.

**Completion criteria:** You can write a task combining `loop` and `when` whose condition varies per item, handle optional undefined lists, distinguish an intentional no-op from missing required data, and accurately read `register.results` when items are skipped.

## Official References

- [Ansible — Conditionals: Using conditionals in loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): per-item `when` evaluation, `default([])` for undefined lists, and `query('dict', ...)` for mappings.
- [Ansible — Loops](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): list inputs, `query`, `loop_control`, `register.results`, and skipped status.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): host variables and accessing values from inventory/playbook sources.
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): checking preconditions and failing intentionally.
- [Ansible — Reusing playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse.html): distinguishing dynamic includes from static imports when splitting multiple tasks.
- [Ansible — Check and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): simulation limits prior to applying configuration.
