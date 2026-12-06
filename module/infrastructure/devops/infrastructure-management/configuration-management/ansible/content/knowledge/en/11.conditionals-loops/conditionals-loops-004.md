# Looping Over Lists with `loop` and Dictionaries with `dict2items`

## Learning Objectives

After this lesson, you can:

- Explain `loop` syntax, the meaning of the `item` variable, and how Ansible executes a task across multiple elements.
- Write loops over **lists** of strings, numbers, or dictionaries to handle multiple resources in a single task.
- Use the `ansible.builtin.dict2items` filter to convert a **dictionary/mapping** into a list with `key` and `value` fields, iterating over each key–value pair.
- Combine `loop` with `when`, `loop_control.label`, `loop_control.loop_var`, and `register` in practical configuration deployments.
- Validate input data types, interpret `ok`/`changed`/`skipped`/`failed` results per item, and design convergent tasks.
- Choose between Ansible loops and module native list parameters, while avoiding secret exposure or targeting wrong machines.

## 1. Why Do Playbooks Need Loops?

Suppose the operations team must ensure three configuration directories exist on every Linux machine:

```text
/etc/example-app
/etc/example-app/conf.d
/var/lib/example-app
```

Writing three identical `ansible.builtin.file` tasks makes the playbook long and hard to maintain. Ansible lets you write one task and iterate over data:

```yaml
- name: Ensure application directories exist
  ansible.builtin.file:
    path: "{{ item }}"
    state: directory
    mode: "0755"
  loop:
    - /etc/example-app
    - /etc/example-app/conf.d
    - /var/lib/example-app
```

Ansible processes the task for each element in `loop`. On each iteration, `item` receives the corresponding value:

```text
             loop: [path A, path B, path C]
                      |
           +----------+----------+
           |          |          |
         item=A     item=B     item=C
           |          |          |
           +----------+----------+
                      |
                file module
                      |
               per-item status
                      |
             overall task result
```

**Important:** A loop describes items processed **on each selected host**, whereas the host count is determined by `hosts` in the playbook and inventory. If a play runs on 20 hosts with 3 items, logically there are up to 60 item executions; connectivity, parallelism, and actual outcomes depend on the execution strategy.

This lesson belongs to the *Conditionals and Loops* chapter of the Ansible configuration automation module. The examples below combine lists, mappings, Jinja2 conditions, and modules to manage multiple machines consistently; the hands-on sections run on `localhost` so no external infrastructure is required.

## 2. Understand Data Types Before Looping

Two YAML structures appear frequently:

**List (sequence)** has ordered elements:

```yaml
packages:
  - curl
  - git
  - rsync
```

**Dictionary (mapping)** has key–value pairs:

```yaml
service_ports:
  api: 8080
  metrics: 9090
  admin: 8443
```

A very common third form is a **list of dictionaries**:

```yaml
accounts:
  - name: deploy
    shell: /bin/bash
    enabled: true
  - name: auditor
    shell: /bin/bash
    enabled: false
```

| Data Form | Common Loop Syntax | How to Read Each Item |
| --- | --- | --- |
| List of strings or numbers | `loop: "{{ packages }}"` | `item` |
| List of dictionaries | `loop: "{{ accounts }}"` | `item.name`, `item.shell`, `item.enabled` |
| Dictionary/mapping | `loop: "{{ service_ports | dict2items }}"` | `item.key`, `item.value` |
| Mapping with nested config | `loop: "{{ services | dict2items }}"` | `item.key`, `item.value.port` |

**Rule:** `loop` expects data that can be handled as **a list**. When you have a mapping, convert it with `dict2items`. Do not assume `loop: "{{ service_ports }}"` will automatically produce key–value pairs.

Distinguishing lists from mappings at the data source simplifies playbooks. If you need entries with fixed attribute names (such as `name` and `shell`), a list of dictionaries can be cleaner than a mapping.

## 3. Basic Syntax: Looping Over a List with `loop`

### 3.1. List Written Inline in the Task

```yaml
---
- name: Practice a list loop
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Print package names
      ansible.builtin.debug:
        msg: "Package: {{ item }}"
      loop:
        - curl
        - git
        - rsync
```

Save as `list-loop.yml` and run:

```bash
ansible-playbook -i 'localhost,' list-loop.yml
```

With `debug`, output will look similar to:

```text
TASK [Print package names] *****************************************
ok: [localhost] => (item=curl) => {
    "msg": "Package: curl"
}
ok: [localhost] => (item=git) => {
    "msg": "Package: git"
}
ok: [localhost] => (item=rsync) => {
    "msg": "Package: rsync"
}
```

This command only displays information; it does not install those packages. The comma in `'localhost,'` creates an inline inventory; `connection: local` requires no SSH.

### 3.2. Extract Data into a Variable for Reuse

```yaml
---
- name: Read the items from a list variable
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    package_names:
      - curl
      - git
      - rsync

  tasks:
    - name: Show each item
      ansible.builtin.debug:
        msg: "Will inspect {{ item }}"
      loop: "{{ package_names }}"
```

Here, `package_names` is the **list**, and `item` is the current element. `"{{ package_names }}"` tells Ansible to use the variable's value as the input to `loop`. Adding new elements to the variable does not require editing the task structure.

In real projects, list variables may come from `group_vars`, `host_vars`, role defaults, or `vars_files`. Put shared data at the group level and exceptions at the host level; check variable sources and precedence if results differ from expectations.

### 3.3. Looping Over a List of Dictionaries

When each item has multiple attributes, use a list of dictionaries:

```yaml
vars:
  accounts:
    - name: deploy
      shell: /bin/bash
      enabled: true
    - name: auditor
      shell: /bin/bash
      enabled: false

tasks:
  - name: Show account configuration
    ansible.builtin.debug:
      msg: >-
        account={{ item.name }},
        shell={{ item.shell }},
        enabled={{ item.enabled }}
    loop: "{{ accounts }}"
```

Each `item` is now a dictionary, so you can access `item.name` or `item['name']`. With untrusted input data, validate required keys before accessing them to avoid undefined errors.

Practical example using the Linux user management module:

```yaml
- name: Ensure enabled accounts are present
  ansible.builtin.user:
    name: "{{ item.name }}"
    shell: "{{ item.shell }}"
    state: present
  loop: "{{ accounts }}"
  when: item.enabled
  become: true
```

This snippet is **illustrative only**: it will modify user accounts on real hosts if executed. Verify `accounts` data, `sudo` privileges, OS policies, and host scope beforehand. In particular, `item.enabled` must be a true Boolean; the string `"false"` can lead to unexpected condition evaluation.

## 4. Looping Over a Dictionary with `dict2items`

### 4.1. Why Does a Dictionary Need Conversion?

Consider the mapping:

```yaml
service_ports:
  api: 8080
  metrics: 9090
  admin: 8443
```

The playbook author wants both the **service name** and the **service port** on each iteration. The `ansible.builtin.dict2items` filter turns a mapping into a list of objects with default `key` and `value` fields.

```text
Input mapping:
  api: 8080
  metrics: 9090
  admin: 8443

               | dict2items
                    |
                    v

Converted list:
  - key: api
    value: 8080
  - key: metrics
    value: 9090
  - key: admin
    value: 8443
```

When the result is passed to `loop`, each `item` has the structure:

```yaml
key: api
value: 8080
```

Thus, access `item.key` for the name and `item.value` for the port.

### 4.2. Complete Example with a Dictionary

```yaml
---
- name: Iterate over service ports
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    service_ports:
      api: 8080
      metrics: 9090
      admin: 8443

  tasks:
    - name: Print each mapping entry
      ansible.builtin.debug:
        msg: "Service {{ item.key }} listens on port {{ item.value }}"
      loop: "{{ service_ports | ansible.builtin.dict2items }}"
```

Expected message content:

```text
Service api listens on port 8080
Service metrics listens on port 9090
Service admin listens on port 8443
```

`ansible.builtin.dict2items` is a **filter** (applied with `|`), not a module executing on the target host. It runs during Ansible template evaluation and does not create network ports, firewall rules, or services on its own.

### 4.3. Dictionaries with Complex Values

A mapping can hold multiple attributes for each key:

```yaml
services:
  api:
    port: 8080
    enabled: true
    owner: backend
  metrics:
    port: 9090
    enabled: false
    owner: observability
```

With:

```yaml
- name: Show enabled services
  ansible.builtin.debug:
    msg: "{{ item.key }}: port={{ item.value.port }}, owner={{ item.value.owner }}"
  loop: "{{ services | dict2items }}"
  when: item.value.enabled
```

Each item looks like:

```yaml
item:
  key: api
  value:
    port: 8080
    enabled: true
    owner: backend
```

Note that `item.key` belongs to the **outer** mapping, whereas `item.value.port` is an attribute of the **inner** mapping. Verify `enabled` is a Boolean and validate the `port` and `owner` keys before using them in real configuration.

### 4.4. Renaming the Two Fields with `key_name` and `value_name`

If you want each item to have more descriptive field names:

```yaml
- name: Read service configurations with custom field names
  ansible.builtin.debug:
    msg: "Service {{ item.service }} uses port {{ item.port }}"
  loop: >-
    {{ service_ports
       | ansible.builtin.dict2items(key_name='service', value_name='port') }}
```

The filter generates an equivalent structure:

```yaml
- service: api
  port: 8080
- service: metrics
  port: 9090
- service: admin
  port: 8443
```

In this pattern, `item.service` and `item.port` replace `item.key` and `item.value`. Pick field names that make the problem clear and use them consistently throughout the task.

## 5. Combining `loop` and `when`

In Ansible, `when` on a task with `loop` is evaluated for **each item**. You can use it to skip entries that do not need processing.

### 5.1. Filtering Directly Inside the Task

```yaml
vars:
  accounts:
    - name: deploy
      enabled: true
    - name: auditor
      enabled: false

tasks:
  - name: Display enabled accounts
    ansible.builtin.debug:
      msg: "Enabled: {{ item.name }}"
    loop: "{{ accounts }}"
    when: item.enabled
```

The entry for `auditor` typically prints `skipping: [localhost] => (item=...)`, while `deploy` runs.

When the condition is false, Ansible marks that iteration as **skipped**. Remaining iterations are still evaluated. A task can have both successful and skipped items; read per-item logs rather than only the play summary.

### 5.2. Filtering Key–Value Pairs

```yaml
- name: Show only privileged port entries
  ansible.builtin.debug:
    msg: "{{ item.key }} needs a privileged port: {{ item.value }}"
  loop: "{{ service_ports | dict2items }}"
  when:
    - item.value is integer
    - item.value < 1024
```

With `api: 8080`, `metrics: 9090`, `admin: 8443`, all are skipped. If `https: 443` is added, only `https` satisfies the condition.

A list of conditions under `when` means **all must be true**. When you need OR logic, write `or` explicitly.

### 5.3. Pre-Filtering with a Filter or Using `when`?

The two approaches serve slightly different purposes:

```yaml
# A. Loop over all items, skip those not meeting the condition
- name: Process selected accounts
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: "{{ accounts }}"
  when: item.enabled

# B. Select subset before looping
- name: Process accounts selected by a filter
  ansible.builtin.debug:
    msg: "{{ item.name }}"
  loop: "{{ accounts | selectattr('enabled', 'equalto', true) | list }}"
```

Approach A keeps logs showing which iterations were `skipped`. Approach B produces a pre-filtered list, keeping execution output cleaner. In both cases, `enabled` data must exist and have the right type. Be careful if any dictionary in the list lacks the `enabled` key or holds the string `"false"`.

### 5.4. `when` Does Not Create Boolean Types

Example:

```yaml
enabled: "false"
```

This is a **string**, unlike `enabled: false`. Do not rely on string truthiness to decide whether to create a user or open a firewall port. When input comes from multiple environments, use `ansible.builtin.assert` to validate types first:

```yaml
- name: Validate account flags
  ansible.builtin.assert:
    that:
      - item.name is string
      - item.enabled is boolean
    fail_msg: "Account needs name as string and enabled as boolean."
  loop: "{{ accounts }}"
  loop_control:
    label: "{{ item.name | default('<missing>') }}"
```

Validation tasks surface errors before making changes on target hosts. In operations, place them in `pre_tasks` or at the start of a role.

## 6. Controlling Loop Behavior with `loop_control`

`loop_control` does not change data types, but makes logs easier to read and prevents variable name collisions.

### 6.1. `label`: Display a Concise Identifier

When `item` is a multi-field dictionary, default logs may print the entire object:

```yaml
- name: Inspect service configuration
  ansible.builtin.debug:
    msg: "Port = {{ item.value.port }}"
  loop: "{{ services | dict2items }}"
  loop_control:
    label: "{{ item.key }}"
```

The `(item=...)` portion in logs will display names such as `api` or `metrics` instead of a long mapping. **`label` only adjusts the display label**; it does not alter data or hide sensitive values across all outputs. If an item contains secrets, use `no_log: true` and proper secrets management; do not treat `label` as a security measure.

### 6.2. `loop_var`: Give the Current Variable a Meaningful Name

By default, the loop variable is `item`. If a task uses nested structures or is included in a role, `item` easily causes confusion:

```yaml
- name: Display service names
  ansible.builtin.debug:
    msg: "Service: {{ service.key }}"
  loop: "{{ services | dict2items }}"
  loop_control:
    loop_var: service
    label: "{{ service.key }}"
```

When setting `loop_var: service`, references inside the task must use `service`, no longer `item` for that element. The loop variable name must also differ from existing variables used in the task/role to avoid conflicts.

### 6.3. `index_var` and Processing Order

```yaml
- name: Show each package with its index
  ansible.builtin.debug:
    msg: "{{ package_index }}: {{ package_name }}"
  loop: "{{ package_names }}"
  loop_control:
    loop_var: package_name
    index_var: package_index
```

`package_index` starts from **0**. Index variables are useful for numbering or log correlation; avoid using an item's position as a stable identifier for infrastructure resources when data ordering may change.

You can set `loop_control.extended: true` to access extra loop metadata such as `ansible_loop.index`, `ansible_loop.first`, and `ansible_loop.last`, but enable it only when genuinely needed and consider memory/log overhead for large lists.

### 6.4. Warning About Nested Loops

If a task is included inside another loop and both use the default name `item`, Ansible can detect a loop variable collision. For nested loops, assign a distinct name via `loop_control.loop_var` at each level.

A task `block` does not directly accept `loop` like a regular task. When you need to loop over **multiple related tasks**, put them into a separate task file and call `ansible.builtin.include_tasks` with `loop`, while setting `loop_var` to avoid variable conflicts. This lesson focuses on single-task loops, so an include file is not needed yet.

## 7. Looping Over Conditional Data and `register` Results

A task with `loop` can store its results in a variable via `register`:

```yaml
---
- name: Inspect a list of values
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    check_values:
      - alpha
      - beta

  tasks:
    - name: Echo each input safely
      ansible.builtin.command:
        argv:
          - /bin/echo
          - "{{ item }}"
      loop: "{{ check_values }}"
      register: echo_results
      changed_when: false

    - name: Display the registered item results
      ansible.builtin.debug:
        msg: >-
          input={{ item.item }},
          rc={{ item.rc }},
          stdout={{ item.stdout }}
      loop: "{{ echo_results.results }}"
      loop_control:
        label: "{{ item.item }}"
```

This example targets Linux/macOS with `/bin/echo`. The `command` module runs commands directly without shell pipes/redirects. Because we only read and print inputs, `changed_when: false` indicates no configuration change occurred.

With `register: echo_results`:

- `echo_results.results` is a **list of per-iteration results**.
- Each entry may include the original `item`, `rc`, `stdout`, `stderr`, `changed`, and error info.
- In the second loop, `item` is **a single result**, so `item.item` is the original element (`alpha` or `beta`).
- If you set a custom `loop_var` on the first loop, the key holding the item inside each result changes accordingly; inspect the actual data instead of assuming `item` is always present.

When some items are skipped, not every result has `stdout` or `rc`. Use `when: item is not skipped` or appropriate `default(...)` values before reading potentially missing keys:

```yaml
- name: Show successful result lines
  ansible.builtin.debug:
    msg: "{{ result.stdout }}"
  loop: "{{ echo_results.results }}"
  loop_control:
    loop_var: result
    label: "{{ result.item }}"
  when:
    - result is succeeded
    - result is not skipped
```

The task above assumes successful entries come from the `command` module and contain `stdout`. For other modules, verify the corresponding return structure. `echo_results.results` is also distinct from the overall `changed` field: **a single item reporting a change can mark the entire task as changed**.

## 8. Operational Examples: Choosing the Right Module to Preserve Convergence

Loops eliminate YAML repetition, but **do not automatically guarantee idempotency**. That depends on the module and each task's design.

### 8.1. Creating Multiple Directories

```yaml
- name: Ensure directories exist
  ansible.builtin.file:
    path: "{{ item }}"
    state: directory
    mode: "0755"
  loop:
    - /etc/example-app
    - /etc/example-app/conf.d
  become: true
```

The `file` module enforces the desired state; when directories are already correct, re-running typically reports no changes. Consider `become` permissions and ensure the paths are within authorized management scope.

### 8.2. Installing Multiple Packages: Loops Are Not Always Necessary

```yaml
vars:
  package_names:
    - curl
    - git
    - rsync

tasks:
  - name: Ensure packages are installed
    ansible.builtin.package:
      name: "{{ package_names }}"
      state: present
    become: true
```

Many package managers/modules accept **a list of package names in a single call**. This can be much more efficient than using `loop` to invoke the module separately for each package. When a module natively supports lists, prefer that capability. Before applying in production, confirm the OS, package manager, and package names exist.

### 8.3. Mapping Services for Display and Policy Validation

```yaml
vars:
  allowed_ports:
    api: 8080
    metrics: 9090

tasks:
  - name: Validate every service port
    ansible.builtin.assert:
      that:
        - item.value is integer
        - 1 <= item.value <= 65535
      fail_msg: "Invalid port for a configured service."
    loop: "{{ allowed_ports | dict2items }}"
    loop_control:
      label: "{{ item.key }}"

  - name: Show service port planning
    ansible.builtin.debug:
      msg: "Service {{ item.key }} uses port {{ item.value }}"
    loop: "{{ allowed_ports | dict2items }}"
    loop_control:
      label: "{{ item.key }}"
```

This example does not yet open firewall ports or create services; it only validates and displays parameters. When moving to execution, also check business constraints (such as non-overlapping ports, allowed ranges, and services running under appropriate privileges) and use dedicated modules.

## 9. Complete Practice Exercise on `localhost`

The following exercise combines list loops, dictionary loops, `assert`, `loop_control`, `when`, and `register`. It runs locally on Linux/macOS and only creates two subdirectories under the test path `/tmp/ansible-loop-learning/`.

### 9.1. Create `loops-demo.yml`

```yaml
---
- name: Practice list and dictionary loops
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    directories:
      - /tmp/ansible-loop-learning/api
      - /tmp/ansible-loop-learning/metrics

    service_ports:
      api: 8080
      metrics: 9090
      admin: 8443

  pre_tasks:
    - name: Check input container types
      ansible.builtin.assert:
        that:
          - directories is sequence
          - directories is not string
          - directories is not mapping
          - service_ports is mapping
          - (directories | length) > 0
        fail_msg: "directories must be a list and service_ports a mapping."

    - name: Check each directory path
      ansible.builtin.assert:
        that:
          - item is string
          - item is match('^/tmp/ansible-loop-learning/[a-z0-9-]+$')
        fail_msg: "Only paths in the practice directory are allowed."
      loop: "{{ directories }}"
      loop_control:
        label: "{{ item }}"

    - name: Check all port values
      ansible.builtin.assert:
        that:
          - item.value is integer
          - 1 <= item.value <= 65535
        fail_msg: "Port values must be integers from 1 to 65535."
      loop: "{{ service_ports | dict2items }}"
      loop_control:
        label: "{{ item.key }}"

  tasks:
    - name: Create directories from a list
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        mode: "0755"
      loop: "{{ directories }}"
      loop_control:
        label: "{{ item }}"
      register: directory_results

    - name: Print mapping values
      ansible.builtin.debug:
        msg: "{{ item.key }} => {{ item.value }}"
      loop: "{{ service_ports | dict2items }}"
      loop_control:
        label: "{{ item.key }}"

    - name: Display only the API port
      ansible.builtin.debug:
        msg: "API listens on {{ item.value }}"
      loop: "{{ service_ports | dict2items }}"
      when: item.key == 'api'
      loop_control:
        label: "{{ item.key }}"

    - name: Inspect the per-item directory results
      ansible.builtin.debug:
        msg: >-
          path={{ item.item }},
          changed={{ item.changed | default(false) }}
      loop: "{{ directory_results.results }}"
      loop_control:
        label: "{{ item.item }}"
```

In this exercise:

1. `pre_tasks` confirms list/mapping types and that each path falls within the practice directory; it then checks that ports are integers from 1 to 65535.
2. The `file` task loops through `directories`, creating directories if missing and setting permissions.
3. The `debug` task iterates over the `service_ports` mapping via `dict2items` to display `key/value`.
4. The `when` task displays only the `api` entry; the others are marked skipped.
5. The final task uses `directory_results.results` to inspect `changed` for each path.

This setup requires no connection to external servers. If `/tmp/ansible-loop-learning` already holds prior data, check it and choose a separate practice directory before running for real; do not delete existing data just for the exercise.

### 9.2. Syntax Check and Change Preview

```bash
ansible-playbook -i 'localhost,' loops-demo.yml --syntax-check
ansible-playbook -i 'localhost,' loops-demo.yml --list-hosts
ansible-playbook -i 'localhost,' loops-demo.yml --check --diff
```

`--syntax-check` checks playbook structure but does not prove all runtime expressions/data are valid. `--check` previews changes on supporting modules; `--diff` adds difference details when provided by the module. Do not treat check mode as a perfect simulation of every operation or inter-task dependency.

### 9.3. Execute and Re-Run

```bash
ansible-playbook -i 'localhost,' loops-demo.yml
ansible-playbook -i 'localhost,' loops-demo.yml
```

If the two directories did not exist yet, the first run typically outputs lines like:

```text
TASK [Create directories from a list] *******************************
changed: [localhost] => (item=/tmp/ansible-loop-learning/api)
changed: [localhost] => (item=/tmp/ansible-loop-learning/metrics)

TASK [Display only the API port] ************************************
ok: [localhost] => (item=api)
skipping: [localhost] => (item=metrics)
skipping: [localhost] => (item=admin)
```

On the second run, the directory creation iterations normally return `ok` if the state is already right. This demonstrates the convergence of the `file` module: looping does not itself cause changes simply because there are multiple items.

### 9.4. Induce a Controlled Data Error

To see the value of validation, change the value of `metrics` in `service_ports` from `9090` to the string `"9090"`:

```yaml
service_ports:
  api: 8080
  metrics: "9090"
  admin: 8443
```

The port check task will fail because `item.value is integer` is false. None of the configuration-modifying tasks under `tasks` have run yet. Change it back to an integer so all `pre_tasks` pass.

Another test: replace `directories` with a single path string instead of a list. The type check will catch it before the loop executes.

## 10. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `loop` reports needing a list, received mapping | Passing a dictionary directly | Use `loop: "{{ mapping_var | dict2items }}"` |
| Task accesses `item.key` yet reports undefined | `item` is actually a string/list item, not a key/value pair | Check data source; only use `item.key` after `dict2items` |
| `item.value.port` is undefined | Mapping value lacks the `port` key | Validate structure, keys, and types before accessing |
| `when: item.enabled` behaves wrongly | Data is string `"false"` or key is missing | Check `is boolean` and required keys |
| Logs print long or sensitive dictionaries | Default displays full `item` | Use `loop_control.label` for readability; `no_log` and Vault for secrets |
| `register` has `results` yet reading `result.stdout` fails | Results are inside per-iteration list; skipped items lack `stdout` | Loop `result.results`; check status/keys before accessing |
| One item fails while other items already changed | Looped tasks have per-item outcomes, not atomic transactions | Read per-item logs, verify actual state, and remediate selectively |
| Task always reports `changed` when running `command` | Command modules report changed by default | Use a desired-state module or accurate `changed_when` |
| Loop runs slowly over many packages | Looping `package` module one package at a time | If the module supports it, pass the entire list to `name` |
| New `loop_var` set yet task still uses `item` | Renamed loop variable with `loop_control.loop_var` | Update all references to the new variable name |
| Mapping processing order alters result | Logic depends on unspecified dictionary order | Convert data into an explicitly ordered list; sort explicitly if needed |
| Loop targets too many machines | Wrong pattern in `hosts` or `--limit` | Use `ansible-inventory --graph` and `ansible-playbook --list-hosts` |

### Why Should You Not Assume a Loop Is an Atomic Transaction?

Suppose a task creates three accounts, and the third item fails due to an invalid username. The first two accounts may already have been created. Ansible does not automatically roll them back when the third iteration fails. Therefore, when looping over production-impacting data:

- Validate **all input data** upfront with `assert`, especially structure and value ranges.
- Use modules declaring desired state, avoiding shell commands with unpredictable side effects.
- Limit hosts and test in a small environment; use `--check --diff` on supported modules.
- Read per-item results, design remediation steps, and re-run in a controlled manner.

Data containing passwords or tokens should not be logged via `debug` or `loop_control.label`. Use Ansible Vault or an appropriate credentials system; if `no_log: true` is needed, understand that diagnostic output will be restricted.

## 11. Extension: Data from Lookups, Nested Lists, and Variable Sources

### 11.1. `loop` Requires List-Shaped Data

A lookup plugin may return a string by default. When using a lookup to produce loop input, `query(...)` is convenient because it returns a list:

```yaml
- name: Show hosts matched by a group pattern
  ansible.builtin.debug:
    msg: "Inventory host: {{ item }}"
  loop: "{{ query('ansible.builtin.inventory_hostnames', 'web') }}"
```

This snippet is only meaningful when the real inventory contains a `web` group. Another option is `lookup(..., wantlist=True)` for compatible lookup plugins.

### 11.2. Turning Complex Mappings into Lists to Add Metadata

If a workflow needs **execution order or multiple attributes** attached to each entry, a list of dictionaries is clearer than a simple mapping:

```yaml
service_steps:
  - name: prepare
    order: 1
    enabled: true
  - name: deploy
    order: 2
    enabled: true
  - name: verify
    order: 3
    enabled: true
```

Iterate over this list with `loop: "{{ service_steps }}"`, using `item.name` and `item.order`. `dict2items` is unnecessary because each entry is already its own dictionary. With complex execution-order dependencies, clearly named separate tasks, handlers, or roles are better than trying to replace an entire workflow with a loop.

### 11.3. Data Types and Variable Sources Directly Affect Loops

Example of a properly typed list declaration:

```yaml
packages:
  - curl
  - git
```

Example of an improperly typed declaration when a loop expects a list:

```yaml
packages: "curl,git"
```

Passing CLI values like `-e 'packages=curl,git'` usually produces a string. To preserve YAML types, prefer a variables file:

```yaml
# packages.yml
packages:
  - curl
  - git
```

Run:

```bash
ansible-playbook -i 'localhost,' loops-demo.yml -e @packages.yml
```

The command above only demonstrates loading a list from `--extra-vars`; `loops-demo.yml` uses `directories` and `service_ports`, so adding `packages` alone **does not alter the example's tasks**. When integrating into a real project, ensure you supply the exact variable the loop references.

## 12. Self-Check

**1. How does `loop: "{{ packages }}"` differ from `loop: "{{ service_ports | dict2items }}"`?**  
The first takes a list directly, with `item` being an element of the list. The second converts a mapping into a list of objects containing `key`/`value` before looping.

**2. With `service_ports: {api: 8080}`, what are `item.key` and `item.value` after `dict2items`?**  
On that iteration, `item.key == 'api'` and `item.value == 8080`.

**3. With `accounts: [{name: deploy, enabled: true}]`, do you need `dict2items`?**  
No. `accounts` is already a list; use `loop: "{{ accounts }}"` with `item.name` and `item.enabled`.

**4. If an item has `enabled: false` and the task sets `when: item.enabled`, what status normally appears?**  
That item is normally marked `skipped`; the remaining items are still evaluated.

**5. Does `loop_control.label` hide secrets from task results?**  
No. It only changes the item label in output; to limit data exposure, control logging, use `no_log`, and manage secrets properly.

**6. Why does `register` on a looped task typically require accessing `result.results`?**  
Because Ansible aggregates each iteration's output into the `results` list; each entry contains the item data and module outcome.

**7. Why might installing multiple packages not need `loop`?**  
Several package modules accept a list of package names at once, which can reduce execution overhead.

**8. If the second item fails after the first item changed state, does Ansible automatically roll back?**  
No. Loops are not atomic transactions; you must inspect the existing state and have a remediation plan.

**9. If you write `loop_control.loop_var: service`, what is the current element named?**  
It is `service`, no longer the default `item` within that task.

**10. What must be confirmed before running a loop against a production group?**  
Inventory source and host pattern, input data types/values, module impact, required privileges, and change scope; preview with `--check --diff` when supported.

## Official References

- [Loops — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_loops.html): `loop` syntax, `loop_control`, registered variables, list queries, and item handling.
- [ansible.builtin.dict2items filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dict2items_filter.html): converting dictionaries to lists, `key_name`, `value_name`.
- [Conditionals — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): `when` and combining conditionals when looping.
- [ansible.builtin.file module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html): managing directory state, permissions, and idempotence.
- [ansible.builtin.assert module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): validating inputs before state-changing tasks.
- [Using filters to manipulate data](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html): working with lists, mappings, and `selectattr`.
- [Using check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): previewing changes and check-mode limitations.
