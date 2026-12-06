# Migrating Legacy `with_*` Loops to `loop` with Proper Data Transformations

In older Ansible playbooks, you frequently encounter syntax such as `with_items`, `with_dict`, `with_nested`, `with_together`, `with_subelements`, or `with_fileglob`. These belong to the **`with_*` loop** family, each tied to a corresponding lookup plugin. In modern playbooks, **`loop`** combined with Jinja2 filters and `query()` is clearer, easier to reuse, and makes data structures explicit.

However, migrating is **not simply replacing `with_items` with `loop`**. Several legacy loops *automatically flatten lists*, *compute Cartesian products*, *pair lists by index*, *build parent–child pairs*, or *read files on the control node*. Skipping the matching transformation can leave the playbook running without errors while selecting wrong items, targeting the wrong hosts, or generating different configurations.

This lesson belongs to the **Conditionals and Loops** chapter of the Ansible infrastructure configuration automation module. It integrates inventory, playbooks, module FQCNs, variables, and Jinja2 to guide verifiable migrations; examples use `ansible.builtin.debug` before applying changes to state-changing modules, roles, and multi-host environments.

**Objectives:** Identify the exact behavior of common `with_*` constructs, choose the right `loop` + `flatten`/`dict2items`/`product`/`subelements`/`zip`/`query` pattern, preserve `item` structure, handle `when`/`register`/`loop_control`, and establish a safe migration plan.

## 1. Core Principle: Migrate the Data Transformation, Not Just the Keyword

For an old task:

```yaml
- name: Print each item using legacy syntax
  ansible.builtin.debug:
    msg: "{{ item }}"
  with_items:
    - alpha
    - beta
```

You can write:

```yaml
- name: Print each item using loop
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop:
    - alpha
    - beta
```

In this simple case, both produce virtually identical outcomes: `item` is `alpha`, then `beta`. But when the data is a **nested list** or complex pairs, the expression under `loop` must emit the **exact sequence of elements** the legacy loop produced.

Treat migration as a four-step workflow:

```text
Legacy with_* syntax
         |
         v
Identify implicit lookup/transform and each item's type
         |
         v
Produce equivalent list with Jinja2 or query()
         |
         v
Use loop + verify when, item, register, loop_control
         |
         v
Compare execution count and per-host results before applying
```

**Quick Migration Reference:**

| Legacy Syntax | Common Replacement | Key Checkpoints |
| --- | --- | --- |
| `with_list` | `loop: "{{ my_list }}"` | Input is genuinely a list |
| `with_items` | `loop: "{{ my_items \| flatten(levels=1) }}"` | Preserves **one-level** flattening behavior |
| `with_flattened` | `loop: "{{ nested \| flatten }}"` | Should all nesting levels be flattened? |
| `with_dict` | `loop: "{{ my_dict \| dict2items }}"` | `item.key`, `item.value`, and ordering |
| `with_nested`, `with_cartesian` | `loop: "{{ a \| product(b) \| list }}"` | Combination count and `item.0`, `item.1` |
| `with_subelements` | `loop: "{{ parents \| subelements('children') }}"` | Parent–child pairs and missing keys |
| `with_indexed_items` | `loop` + `loop_control.index_var` | Element index and `item` structure |
| `with_together` | `zip` or `zip_longest` | Handling lists of unequal lengths |
| `with_sequence` | `range(...)` or `query('ansible.builtin.sequence', ...)` | Integer vs. formatted string types |
| `with_fileglob` | `query('ansible.builtin.fileglob', pattern)` | Files matched on **control node** |
| `with_inventory_hostnames` | `query('ansible.builtin.inventory_hostnames', pattern)` | Returns inventory names, not IPs |

These are **migration patterns**, not a claim that every case can be converted mechanically. For other lookups (such as finding the first file, command output lines, or random selection), examine the lookup's intent and consider **removing the loop** if the task really only needs a single value.

## 2. Input Requirement for `loop`: A List of Elements

`loop` expects a **list** or suitable sequence that Ansible can iterate over. A plain string—even one containing commas—is not treated as a list of items.

Correct example:

```yaml
vars:
  service_names:
    - nginx
    - chronyd

tasks:
  - name: Inspect each service name
    ansible.builtin.debug:
      msg: "{{ item }}"
    loop: "{{ service_names }}"
```

With `service_names: "nginx,chronyd"`, do not expect `loop` to split it into two services automatically. **Fix the source data into a YAML list** or split it intentionally if the source format truly is a delimited string.

Example where a variable holds multiple items returned by a lookup:

```yaml
- name: Iterate hostnames in the web group
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ query('ansible.builtin.inventory_hostnames', 'web') }}"
```

`query()` always returns a list, whereas `lookup()` normally returns a string by default; with `lookup` you can request `wantlist=True`:

```yaml
loop: "{{ lookup('ansible.builtin.inventory_hostnames', 'web', wantlist=True) }}"
```

**Note on execution location:** Lookup plugins are normally evaluated on the control node/Ansible Execution Environment. `loop` executes the task per item **for each host selected by the play**. These are two separate mechanisms: lookups build lists, whereas modules execute per item on target hosts in the play.

## 3. `with_items` and `with_flattened`: Preserving the Right Flattening Depth

### 3.1. `with_items` Flattens One Level

Suppose the data is:

```yaml
vars:
  package_sets:
    - [curl, jq]
    - [git]
```

Legacy style:

```yaml
- name: Print packages using with_items
  ansible.builtin.debug:
    msg: "{{ item }}"
  with_items: "{{ package_sets }}"
```

`with_items` flattens **one level** of nested lists. In this example, the `item` sequence is `curl`, `jq`, `git`.

If you simply migrate it to:

```yaml
- name: Loop directly over package_sets
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ package_sets }}"
```

then `item` becomes **`[curl, jq]`** and **`[git]`**—two lists rather than three strings. This can pass the wrong data type to a module expecting a single package name.

**Equivalent pattern:**

```yaml
- name: Print packages after flattening one level
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ package_sets | flatten(levels=1) }}"
```

Confirm that **one level** is actually what you want. If data is nested three levels deep, `flatten(levels=1)` removes only one layer, not all of them.

### 3.2. `with_flattened` Flattens Deeper

Example:

```yaml
vars:
  deep_items:
    - alpha
    - [beta, [gamma, delta]]
```

Legacy style:

```yaml
- name: Print each item from with_flattened
  ansible.builtin.debug:
    msg: "{{ item }}"
  with_flattened: "{{ deep_items }}"
```

Migration pattern:

```yaml
- name: Print each item after full flatten
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ deep_items | flatten }}"
```

An unbounded `flatten` produces the flat sequence `alpha`, `beta`, `gamma`, `delta`.

**Do not reach for `flatten` just because a task fails with a list type error.** Some tasks intentionally expect nested lists (e.g., lists of rule sets or server clusters). Verify the exact shape the module expects.

### 3.3. `with_list` Does Not Auto-Flatten Like `with_items`

For a properly structured list, migration is usually direct:

```yaml
# Legacy
- name: Legacy - with_list
  ansible.builtin.debug:
    var: item
  with_list: "{{ service_names }}"
```

```yaml
# Modern
- name: Modern - loop
  ansible.builtin.debug:
    var: item
  loop: "{{ service_names }}"
```

When replacing `with_list`, do not blindly insert `flatten`: the intended behavior may be preserving each list element intact.

## 4. `with_dict`: Converting a Dictionary into Key–Value Pairs

Suppose the configuration is:

```yaml
vars:
  app_ports:
    api: 8080
    metrics: 9100
    admin: 9090
```

Legacy syntax:

```yaml
- name: List ports using with_dict
  ansible.builtin.debug:
    msg: "{{ item.key }}={{ item.value }}"
  with_dict: "{{ app_ports }}"
```

Modern pattern:

```yaml
- name: List ports using loop
  ansible.builtin.debug:
    msg: "{{ item.key }}={{ item.value }}"
  loop: "{{ app_ports | dict2items }}"
```

The `dict2items` filter turns the mapping into an equivalent list:

```yaml
- key: api
  value: 8080
- key: metrics
  value: 9100
- key: admin
  value: 9090
```

Hence `item.key` and `item.value` continue to work. You cannot pass a dictionary directly to `loop` expecting Ansible to emit pairs as `with_dict` did.

### 4.1. Naming Fields After Domain Concepts

You can replace `key` and `value` with clearer names:

```yaml
- name: Inspect each application port
  ansible.builtin.debug:
    msg: "service={{ item.service }} port={{ item.port }}"
  loop: >-
    {{ app_ports | dict2items(key_name='service', value_name='port') }}
```

When renaming fields, update every reference to `item.key`/`item.value` inside the task.

### 4.2. When Order Matters

Do not rely on incidental dictionary ordering in a YAML file to dictate service update order. If deterministic ordering by **key name** is needed, sort explicitly:

```yaml
- name: List sorted by key
  ansible.builtin.debug:
    msg: "{{ item.key }}={{ item.value }}"
  loop: "{{ app_ports | dict2items | sort(attribute='key') }}"
```

If business rules require **execution dependencies between tasks** (e.g., create user before creating files), an ordered list or separate tasks are clearer than relying on a dictionary and implicit sorting.

## 5. `with_nested`, `with_cartesian`, and `with_subelements`

### 5.1. `with_nested` Generates All Combinations

Suppose you need every environment–region pair:

```yaml
vars:
  environments:
    - dev
    - prod
  regions:
    - north
    - south
```

Legacy style:

```yaml
- name: Environment and region pairs
  ansible.builtin.debug:
    msg: "{{ item.0 }} / {{ item.1 }}"
  with_nested:
    - "{{ environments }}"
    - "{{ regions }}"
```

Modern style:

```yaml
- name: Pairs via product
  ansible.builtin.debug:
    msg: "{{ item.0 }} / {{ item.1 }}"
  loop: "{{ environments | product(regions) | list }}"
```

The output has **four combinations**, not two positional pairs:

```text
dev / north
dev / south
prod / north
prod / south
```

The `product` filter computes the **Cartesian product**: every item from the left list paired with every item on the right. `| list` ensures `loop` receives a concrete list rather than just an iterator.

`with_cartesian` likewise generates Cartesian combinations; for three lists, you can write:

```yaml
loop: "{{ environments | product(regions, tiers) | list }}"
```

This assumes `tiers` is declared. Combination count grows multiplicatively with list sizes; check scale before running state-changing modules.

### 5.2. `with_subelements` Builds Parent–Child Pairs

Suppose each user has their own list of groups:

```yaml
vars:
  user_specs:
    - name: alice
      groups: [developers, monitoring]
    - name: bob
      groups: [operators]
```

Legacy style:

```yaml
- name: Iterate user and each group
  ansible.builtin.debug:
    msg: "{{ item.0.name }} -> {{ item.1 }}"
  with_subelements:
    - "{{ user_specs }}"
    - groups
```

Modern style:

```yaml
- name: Iterate user-group pairs
  ansible.builtin.debug:
    msg: "{{ item.0.name }} -> {{ item.1 }}"
  loop: "{{ user_specs | subelements('groups') }}"
```

The loop yields **pairs**: `item.0` is the user object (parent), and `item.1` is one group (child). The sequence here is:

```text
alice -> developers
alice -> monitoring
bob   -> operators
```

If an object may omit the `groups` key and skipping is allowed by policy, pass the supported filter option:

```yaml
loop: "{{ user_specs | subelements('groups', skip_missing=True) }}"
```

Do not automatically ignore missing data everywhere: if every user **must** have groups, failing and fixing the input is safer.

### 5.3. `product` and `subelements` Are Not Interchangeable

If `user_specs` has two users and a global system list of groups is `[developers, operators]`, using `product` pairs **every** user with **every** group. By contrast, `subelements` only builds pairs explicitly listed inside each user's own data.

This distinction is critical for permissions, user accounts, and access control: accidentally replacing `with_subelements` with `product` can grant far more permissions than intended.

## 6. `with_indexed_items` and `loop_control`: Preserving Element Position

`with_indexed_items` yields **index and value** pairs. Legacy code typically reads `item.0` as the 0-based index and `item.1` as the item.

```yaml
- name: Legacy style with with_indexed_items
  ansible.builtin.debug:
    msg: "index={{ item.0 }} value={{ item.1 }}"
  with_indexed_items:
    - alpha
    - beta
```

Modern playbooks should use `loop_control.index_var`:

```yaml
- name: Modern style with loop_control.index_var
  ansible.builtin.debug:
    msg: "index={{ idx }} value={{ item }}"
  loop:
    - alpha
    - beta
  loop_control:
    index_var: idx
```

During migration, update access expressions as well:

| Legacy Style | Modern Style |
| --- | --- |
| `item.0` | `idx` |
| `item.1` | `item` |
| `with_indexed_items` | `loop` + `loop_control.index_var` |

`idx` starts at **0**. If a 1-based index is needed, use `idx + 1`.

Another option is `loop_control.extended: true`, providing `ansible_loop.index` (1-based), `ansible_loop.index0` (0-based), `ansible_loop.first`, and `ansible_loop.last`. Enable extended loops only when genuinely needed, as extra metadata increases memory usage on large loops.

**Watch out for nested lists:** If the legacy loop relied on flattening behavior, verify and add the appropriate `flatten(levels=1)` **before** applying `index_var`; indices will shift if the element count changes.

## 7. `with_together`, `with_sequence`, and Non-Identical Cases

### 7.1. `with_together`: Positional Pairing, Not Cartesian Product

Suppose:

```yaml
vars:
  server_names: [web01, web02]
  server_ports: [8081, 8082]
```

Legacy style:

```yaml
- name: Pair names and ports by position
  ansible.builtin.debug:
    msg: "{{ item.0 }}:{{ item.1 }}"
  with_together:
    - "{{ server_names }}"
    - "{{ server_ports }}"
```

Modern style when **both lists have equal length**:

```yaml
- name: Pair lists by index
  ansible.builtin.debug:
    msg: "{{ item.0 }}:{{ item.1 }}"
  loop: "{{ server_names | zip(server_ports) | list }}"
```

Output has two pairs: `web01:8081`, `web02:8082`. **Unlike `product`**, `zip` pairs elements strictly by matching position.

If the lists have **unequal lengths**, `zip` stops at the shorter list, silently dropping trailing elements. Meanwhile, `with_together` preserves unmatched positions with padding. To retain every position, consider:

```yaml
loop: "{{ server_names | zip_longest(server_ports, fillvalue='MISSING') | list }}"
```

However, never use a placeholder and silently misconfigure a service. For strict 1:1 hostname–port pairs, **assert equal lengths** upfront:

```yaml
- name: Ensure every server has a port
  ansible.builtin.assert:
    that:
      - server_names | length == server_ports | length
    fail_msg: "Server and port lists must have the same length"
```

### 7.2. `with_sequence`: Mind Types and Formatting

Legacy style:

```yaml
- name: Print sequence numbers
  ansible.builtin.debug:
    msg: "index={{ item }}"
  with_sequence: start=1 end=3
```

Common replacement:

```yaml
- name: Print numbers using range
  ansible.builtin.debug:
    msg: "index={{ item }}"
  loop: "{{ range(1, 4) | list }}"
```

Jinja2 `range(1, 4)` yields `1, 2, 3`, with an **exclusive upper bound**. Elements are integers, whereas the `sequence` lookup can generate formatted strings. If the legacy task relies on zero-padded strings, preserve formatting via lookup:

```yaml
- name: Print codes formatted as two digits
  ansible.builtin.debug:
    msg: "node-{{ item }}"
  loop: "{{ query('ansible.builtin.sequence', 'start=1 end=3 format=%02d') }}"
```

The logical output is `node-01`, `node-02`, `node-03`, not `node-1`... Pick `range` when integers are needed for arithmetic; pick `sequence` when preserving the lookup's string generation/formatting.

### 7.3. `with_random_choice` and Single-Value Lookups

A legacy `with_random_choice` loop essentially **picks one random element**, rather than iterating over the entire list. If the task only needs one value, a `loop` is unnecessary:

```yaml
- name: Pick one item for lab
  ansible.builtin.set_fact:
    chosen_color: "{{ ['red', 'blue', 'green'] | random }}"

- name: Print chosen value
  ansible.builtin.debug:
    var: chosen_color
```

Outcomes are non-deterministic. Avoid random selection for production hosts, access permissions, migration ordering, or critical config unless explicitly required and controlled.

## 8. `with_*` Constructs Driven by Lookup Plugins

Not every loop starts from an in-memory YAML list. Several `with_*` constructs pull data from **lookup plugins**, such as `fileglob`, `inventory_hostnames`, or `lines`.

### 8.1. `with_fileglob`: Finding Files on the Control Node

Legacy style:

```yaml
- name: Print project config files
  ansible.builtin.debug:
    msg: "{{ item }}"
  with_fileglob:
    - "files/*.conf"
```

Modern style:

```yaml
- name: Print config files using query
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

`ansible.builtin.fileglob` searches **on the control node/Ansible Execution Environment**, not on remote managed nodes via SSH. It is useful for feeding `src` to `ansible.builtin.copy` or locating repository templates.

Example copying multiple files from controller to targets:

```yaml
- name: Copy project config files
  ansible.builtin.copy:
    src: "{{ item }}"
    dest: "/tmp/{{ item | basename }}"
    mode: "0644"
  loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

If the goal is listing files **on the managed node**, `fileglob` is the wrong tool. For that need, use `ansible.builtin.find` (which runs on the managed node) and loop over `registered_result.files`.

### 8.2. `with_inventory_hostnames`: Use `query` or `groups`

Legacy style:

```yaml
- name: Print hostnames
  ansible.builtin.debug:
    msg: "{{ item }}"
  with_inventory_hostnames: web
```

Modern style:

```yaml
- name: Print hostnames using query
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ query('ansible.builtin.inventory_hostnames', 'web') }}"
```

The output consists of **inventory hostnames**, not automatically `ansible_host` IP addresses.

If you only need members of a known group, you can write:

```yaml
loop: "{{ groups['web'] | default([]) }}"
```

Choose the form with the clearest semantics and avoid unnecessary variable manipulation.

### 8.3. `with_lines` and Programs on the Controller

The `ansible.builtin.lines` lookup plugin executes commands **on the controller** and feeds output lines to the loop. When migrating `with_lines`, stay mindful of **where the command runs** and command-injection risks, rather than assuming lines are fetched over SSH from managed nodes.

Example solely demonstrating the mechanism with a controlled command:

```yaml
- name: Iterate lines generated by controller
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ query('ansible.builtin.lines', 'echo alpha; echo beta') }}"
```

Never concatenate untrusted input into command strings for `lines` or `pipe` lookups. If data resides on the target host, use an appropriate module on the managed node instead of running commands on the controller.

### 8.4. You Do Not Always Need to Keep a Loop

Legacy code may use `with_first_found` to pick **one** matching file. Instead of forcing a `loop`, you can often pass `lookup('ansible.builtin.first_found', ...)` directly into a module parameter and handle missing-file cases as required. Similarly, `with_file` reading a single file's contents can be replaced with `lookup('ansible.builtin.file', ...)` used inline.

**Rule:** Ask "Does this task truly need to **loop multiple times**, or just **pick a single value**?" before choosing the new structure.

## 9. Jinja2 Transformations for Accurate Lists

The strength of `loop` lies in **normalizing data upfront**, applying consistent logic across inventory sources, variable files, and lookups.

### 9.1. Filtering Data Before Looping

Suppose:

```yaml
vars:
  app_components:
    - name: api
      enabled: true
      port: 8080
    - name: admin
      enabled: false
      port: 9090
    - name: metrics
      enabled: true
      port: 9100
```

Iterate only over enabled components:

```yaml
- name: Print ports of enabled components
  ansible.builtin.debug:
    msg: "{{ item.name }}:{{ item.port }}"
  loop: "{{ app_components | selectattr('enabled', 'equalto', true) | list }}"
```

If only names are needed:

```yaml
- name: Print names of enabled components
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: >-
    {{ app_components
       | selectattr('enabled', 'equalto', true)
       | map(attribute='name')
       | list }}
```

Use `selectattr` to construct the target list cleanly when filtering belongs to data logic. If conditions depend on runtime outcomes or task-specific context, per-item `when` is also reasonable.

### 9.2. Making Missing Values and Empty Data Explicit

When data is optional, you can use:

```yaml
loop: "{{ optional_items | default([]) }}"
```

If a variable is **required**, do not default it to an empty list, because the playbook will do nothing and still report `ok` despite missing configuration. Validate beforehand:

```yaml
- name: Validate input list
  ansible.builtin.assert:
    that:
      - required_items is defined
      - required_items | length > 0
    fail_msg: "required_items must be declared and non-empty"
```

When data originates from `include_vars`, `group_vars`, or lookup plugins, validate both **data type** and **element count** before touching sensitive resources like users, firewalls, or permissions.

### 9.3. Using Derived Variables for Easier Review

If a transformation grows long, compute the list once with `ansible.builtin.set_fact`:

```yaml
- name: Build list of services to process
  ansible.builtin.set_fact:
    active_component_names: >-
      {{ app_components
         | selectattr('enabled', 'equalto', true)
         | map(attribute='name')
         | list }}

- name: Report each service
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ active_component_names }}"
```

This is particularly useful when you want to **print the planned list**, validate it with `assert`, and only then pass it to state-managing tasks. Do not overuse `set_fact` for trivial expressions, as it adds runtime variables and variable-precedence complexity.

## 10. Migrating `when`, `register`, and `loop_control` with Correct Semantics

### 10.1. `when` Evaluates per Item

Example:

```yaml
vars:
  users:
    - name: alice
      enabled: true
    - name: bob
      enabled: false

tasks:
  - name: Process only enabled users
    ansible.builtin.debug:
      msg: "{{ item.name }}"
    loop: "{{ users }}"
    when: item.enabled | bool
```

`when` is evaluated **per item**. Thus `alice` runs and `bob` is `skipped`; the entire task does not run or skip wholesale.

In `when:`, write expressions directly **without** `{{ ... }}`. If `enabled` is optional, use explicit checks like `item.enabled | default(false) | bool`. If that field is mandatory, validate the data instead of hiding errors with a default.

### 10.2. `register` on a Looped Task

```yaml
- name: Check each file
  ansible.builtin.stat:
    path: "{{ item }}"
  loop:
    - /etc/os-release
    - /etc/hostname
  register: checked_files

- name: Print per-item results
  ansible.builtin.debug:
    msg: "path={{ item.item }} exists={{ item.stat.exists | default(false) }}"
  loop: "{{ checked_files.results }}"
```

When a task has a loop, `checked_files` normally exposes a **`results`** key containing a list of per-item outcomes. Inside each result, `item.item` in the second loop is the **item value from the first loop**, while `item.stat` holds the module return data.

After migration, review all downstream code reading `registered_var.results`, especially if you changed **`item`'s structure** (e.g., from `item.0`/`item.1` to a `dict2items` dictionary, or from an index pair to `index_var`). Consumer expressions after `register` do not update automatically.

### 10.3. Loop Variable Names When Nesting `include_tasks`

When a task calls `include_tasks` inside a loop, included tasks may contain their own loops. If both use the default variable `item`, name collisions occur.

Conceptual example:

```yaml
- name: Run task group for each service
  ansible.builtin.include_tasks: service_tasks.yml
  loop: "{{ service_names }}"
  loop_control:
    loop_var: service_item
```

Inside `service_tasks.yml`, reference `service_item` for the outer element and give the inner loop a different `loop_var`:

```yaml
- name: Print service endpoint
  ansible.builtin.debug:
    msg: "{{ service_item }} -> {{ endpoint_item }}"
  loop: "{{ endpoint_names }}"
  loop_control:
    loop_var: endpoint_item
```

These are **two snippets from two illustrative files**, not a single standalone playbook. In a real project structure, `service_tasks.yml` must exist in a path Ansible can resolve.

### 10.4. `label` Improves Log Readability Without Protecting Secrets

When items are large dictionaries, default output gets very verbose:

```yaml
- name: Print each component
  ansible.builtin.debug:
    msg: "port={{ item.port }}"
  loop: "{{ app_components }}"
  loop_control:
    label: "{{ item.name }}"
```

`label` only shortens the **item label in loop output**; it does not redact sensitive values in module output or logs. For secrets, apply proper secret handling and `no_log: true` on relevant tasks; never put secrets into logs or `debug`.

## 11. Complete Lab: Comparing Data Before and After Migration

This lab uses `localhost` and `ansible.builtin.debug`/`assert` so it **makes no system changes**. You can paste the playbook as-is and run it on a control node with Ansible.

### 11.1. Inventory and Layout

```text
ansible-loop-migration-lab/
├── inventory.ini
└── migrate.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

### 11.2. Playbook `migrate.yml`

```yaml
---
- name: Verify migrating with_* to loop
  hosts: lab
  gather_facts: false

  vars:
    package_sets:
      - [curl, jq]
      - [git]

    service_ports:
      api: 8080
      metrics: 9100

    environments: [dev, prod]
    regions: [north, south]

    user_specs:
      - name: alice
        groups: [developers, monitoring]
      - name: bob
        groups: [operators]

    server_names: [web01, web02]
    server_ports: [8081, 8082]

  tasks:
    - name: Verify expected item counts
      ansible.builtin.assert:
        that:
          - "(package_sets | flatten(levels=1) | length) == 3"
          - "(service_ports | dict2items | length) == 2"
          - "(environments | product(regions) | list | length) == 4"
          - "(user_specs | subelements('groups') | length) == 3"
          - "server_names | length == server_ports | length"
        fail_msg: "Loop data does not match expectations"

    - name: with_items -> flatten(levels=1)
      ansible.builtin.debug:
        msg: "package={{ item }}"
      loop: "{{ package_sets | flatten(levels=1) }}"
      loop_control:
        label: "{{ item }}"

    - name: with_dict -> dict2items
      ansible.builtin.debug:
        msg: "service={{ item.key }} port={{ item.value }}"
      loop: "{{ service_ports | dict2items | sort(attribute='key') }}"
      loop_control:
        label: "{{ item.key }}"

    - name: with_nested -> product
      ansible.builtin.debug:
        msg: "env={{ item.0 }} region={{ item.1 }}"
      loop: "{{ environments | product(regions) | list }}"

    - name: with_subelements -> subelements filter
      ansible.builtin.debug:
        msg: "user={{ item.0.name }} group={{ item.1 }}"
      loop: "{{ user_specs | subelements('groups') }}"

    - name: with_together -> zip
      ansible.builtin.debug:
        msg: "server={{ item.0 }} port={{ item.1 }}"
      loop: "{{ server_names | zip(server_ports) | list }}"

    - name: with_indexed_items -> index_var
      ansible.builtin.debug:
        msg: "position={{ idx }} server={{ item }}"
      loop: "{{ server_names }}"
      loop_control:
        index_var: idx

    - name: Review summary before applying state-changing tasks
      ansible.builtin.debug:
        msg:
          packages: "{{ package_sets | flatten(levels=1) }}"
          service_count: "{{ service_ports | length }}"
          pair_count: "{{ environments | product(regions) | list | length }}"
          user_group_count: "{{ user_specs | subelements('groups') | length }}"
```

These tasks only print data; they install no packages, modify no users, and touch no firewalls. You can safely cross-check item lists.

### 11.3. Test Run

From the lab directory:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini migrate.yml --syntax-check
ansible-playbook -i inventory.ini migrate.yml
```

**Expected Logical Output:**

| Transformation | Item Count | Typical Data |
| --- | ---: | --- |
| `flatten(levels=1)` | 3 | `curl`, `jq`, `git` |
| `dict2items` | 2 | `api/8080`, `metrics/9100` |
| `product` | 4 | `dev/north`, `dev/south`, `prod/north`, `prod/south` |
| `subelements` | 3 | `alice/developers`, `alice/monitoring`, `bob/operators` |
| `zip` | 2 | `web01/8081`, `web02/8082` |
| `index_var` | 2 | `0/web01`, `1/web02` |

Focus on **item counts, item types, and output values**, not merely whether the playbook reports `ok`. `--syntax-check` does not prove expressions against runtime data are valid; run the lab to verify.

### 11.4. Test an Intentional Failure Case

Change `server_ports: [8081, 8082]` to `server_ports: [8081]`, then re-run. The `assert` task should catch the unequal list lengths **before the `zip` task runs**. This highlights an important lesson: a Jinja2 expression can be syntactically valid yet **silently drop business data** if you pick the wrong transformation.

## 12. Verification Strategy When Migrating Live Playbooks

For playbooks running in real environments, never replace every `with_*` at once and push straight to production. Break the work into small, reviewable, testable changes.

### 12.1. Capture Baseline Behavior

Before editing a task, determine:

- Input data type (list, nested list, dictionary, string, lookup result).
- Previous **execution count** and each `item`'s structure.
- Which per-item conditions `when` evaluates.
- How downstream tasks consume `register`.
- Whether the module modifies real state or only reads data.
- Which groups the play targets, and whether `delegate_to`, `become`, or environment variables are used.

If unsure, build a test copy using `ansible.builtin.debug` against sample data before editing the real task.

### 12.2. Make Transformations Explicit in the Expression

For instance, writing:

```yaml
loop: "{{ package_sets | flatten(levels=1) }}"
```

expresses intent far more clearly than altering source data in obscure ways just to make a loop run. For combinations or parent–child pairs, keep `product` or `subelements` right at the loop expression so reviewers see the semantics immediately.

### 12.3. Verify per Environment and Selected Hosts

Before running:

```bash
ansible-playbook -i inventories/dev/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/dev/hosts.yml site.yml --list-hosts
```

Then, for state-changing modules supporting check/diff:

```bash
ansible-playbook -i inventories/dev/hosts.yml site.yml \
  --limit web01 --check --diff
```

The paths and hosts here illustrate a project structure, **not files required in Section 11's lab**. `--check` does not simulate every module; `--diff` does not guarantee diff output for every task. Sensitive data can be exposed via diff or output if unprotected.

For critical configs, test on a lab host, verify state after execution, and only then expand scope. In setups using roles, collections, and Vault, also check secret loading, variable precedence, and collection versions in the execution environment.

## 13. Common Migration Pitfalls

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `Invalid data passed to 'loop', it requires a list` | `lookup()` returned a string or input is not a list | Use `query()`, `wantlist=True`, or normalize source data |
| Previously 3 items, now only 2 items | `with_items` flattened one level, whereas `loop` kept nested lists | Apply `flatten(levels=1)`; verify item sequence |
| Module receives a list instead of a string | Missing appropriate `flatten` | Inspect `item` type with `debug` |
| `item.key` or `item.value` undefined | Dictionary was not converted into pairs | Use `dict2items` or update field names to match actual output |
| Too many combinations generated | Used `product` when logic needed `zip` or `subelements` | Distinguish Cartesian product, positional zip, and parent–child pairs |
| Trailing server/port dropped | Used `zip` on lists of different lengths | Check lengths or use `zip_longest` with clear handling rules |
| Indices shifted after migration | `index_var` ran on list with changed length or base offset | Compare 0-based/1-based indices, verify flattening |
| `fileglob` finds no files on target host | `fileglob` lookup runs on controller, not managed node | Use `ansible.builtin.find` for files on managed nodes |
| `when` reports missing field | `item` structure changed after filter | Inspect `debug` output and update `item.*` expressions |
| Downstream task misreads `register` | `results[*].item` structure changed | Inspect each result and update consumers |
| Nested loops use wrong item | Outer and inner loops share variable name `item` | Assign distinct `loop_control.loop_var` names |
| Verbose logs or leaked secrets | Item is a large dict or output contains secrets | Use `label` for readability and `no_log` for sensitive tasks |
| `--syntax-check` passes yet config differs | Valid syntax but different item sequence or order | Compare data and behavior in lab, not just YAML syntax |

A practical diagnostic workflow:

```text
Discrepancy detected after migration
        |
        v
Print input and transformed list (without secrets)
        |
        v
Compare item count and item structure
        |
        v
Check when, loop_control, register
        |
        v
Check module and execution host
        |
        v
Test on limited host / inspect changes
```

A migrated task running without errors **does not guarantee semantic equivalence** with the legacy task. That is the single biggest risk of automated bulk conversions.

## 14. Self-Assessment Exercises

### Exercise 1 — Nested Lists

Given:

```yaml
vars:
  groups_of_files:
    - [a.txt, b.txt]
    - [c.txt]
```

The legacy task used `with_items: "{{ groups_of_files }}"` and printed `item`. **Question:** Which `loop` expression still produces 3 filenames?

**Answer:** `loop: "{{ groups_of_files | flatten(levels=1) }}"`.

### Exercise 2 — Mappings and Variable Names

Given:

```yaml
vars:
  accounts:
    alice: developer
    bob: operator
```

**Question:** Which transformation preserves `item.key` and `item.value` access just like `with_dict`?

**Answer:**

```yaml
loop: "{{ accounts | dict2items }}"
```

This yields two dictionaries with `key` and `value` keys.

### Exercise 3 — `product` or `zip`?

Given `environments=[dev, prod]` and `regions=[north, south]`. You need to deploy the application to **every combination** of environment and region.

**Answer:** Use `environments | product(regions) | list`, generating **4** combinations. `zip` only creates **2** positional pairs and does not meet the requirement.

### Exercise 4 — Parent–Child Pairing

Each user has their own list of groups. You only want to process the groups assigned to that user, without cross-pairing every user with every group.

**Answer:** Use `user_specs | subelements('groups')` instead of `product`.

### Exercise 5 — Indices

Legacy code used `with_indexed_items` and printed `item.0` for the first position. Modern code uses `loop_control.index_var: idx`.

**Answer:** Print `idx`; the first value is **0**. If a 1-based label is needed, use `idx + 1`.

### Exercise 6 — Where Are File Paths Resolved?

A legacy task used `with_fileglob: 'files/*.conf'` in a play targeting `web01` and `web02`.

**Answer:** The plugin searches for files on the **control node/EE** within Ansible's search paths. A modern equivalent is typically `loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"`. It does not scan the `files` directory on each web server.

### Exercise 7 — Conditional Filtering

Given:

```yaml
app_components:
  - {name: api, enabled: true}
  - {name: admin, enabled: false}
  - {name: metrics, enabled: true}
```

Create a list of enabled component names.

**One solution:**

```yaml
loop: >-
  {{ app_components
     | selectattr('enabled', 'equalto', true)
     | map(attribute='name')
     | list }}
```

The `item` sequence is `api`, `metrics`. If the task modifies real configs, verify how `enabled` is declared so string `"false"` is not confused with boolean `false`.

## 15. Pre-Acceptance Checklist

- [ ] Identified the actual behavior of the legacy `with_*` construct, not just its keyword name.
- [ ] `loop` receives a list with the exact **item count, data types, order, and item structure** required.
- [ ] `with_items` checked for `flatten(levels=1)`; `with_flattened` checked for `flatten`.
- [ ] `with_dict` uses `dict2items` and `item.key`/`item.value` references remain accurate.
- [ ] Distinguished `product` from `zip` and `subelements`; checked for unintended combinations.
- [ ] When using `zip`, verified equal list lengths or defined explicit rules for missing elements.
- [ ] For indexed loops, verified `index_var` and index base (0 vs. 1).
- [ ] For lookup plugins, confirmed whether data comes from control node/EE or managed node, using `query()`/`wantlist=True` when a list is required.
- [ ] Audited `when`, `register.results`, `item`, `loop_control.loop_var`, and dependent tasks.
- [ ] Checked whether outputs contain sensitive data; `label` does not replace `no_log`.
- [ ] Tested transformations on sample data with `debug` and `assert` before using infrastructure-changing modules.
- [ ] Verified `--syntax-check`, `--list-hosts`, `--limit` scope, and `--check --diff` on supported modules.
- [ ] For real runs, verified on a single host/lab before expanding rollout across inventory and roles.

**Conclusion:** `loop` makes Ansible iteration more explicit when data is normalized via Jinja2 and `query()`. Yet a sound migration must **preserve business semantics**: from how `item` is constructed, to `when` conditions, `register` results, execution counts, and targeted hosts. Only after proving equivalence on test data should the new syntax enter live infrastructure playbooks.
