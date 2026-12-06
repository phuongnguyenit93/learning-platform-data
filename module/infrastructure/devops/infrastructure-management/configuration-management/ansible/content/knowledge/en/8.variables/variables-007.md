# Applying Variable Precedence Across Variable Sources

## Lesson Objectives

In Ansible's **Variables** chapter, the same variable name can be declared in multiple places: inventory, `group_vars`, `host_vars`, playbooks, roles, tasks, or the command line. After this lesson, you will be able to:

- Distinguish a **variable's effective value** from its declaration location and **scope**.
- Apply precedence ordering across role defaults, inventory variables, play/task variables, `set_fact`, and `--extra-vars`.
- Explain how a host belonging to multiple groups, multiple inventory sources, or multiple plays affects the resolved value.
- Reproduce a conflict with a complete example runnable **on the control node** to observe results without connecting to remote machines.
- Verify values, data types, and override sources before feeding variables into modules, Jinja2 templates, or deployment roles.
- Avoid unintended dictionary overrides, type mismatches, and using extra vars to bypass connection or privilege-escalation settings.

In infrastructure configuration automation, picking the right variable value determines which package Ansible installs, which version it deploys, which machine it connects to, and what configuration it renders. For example, a role defaults to port `8080`, the production group defines `9090`, and an exception host uses `9091`: Ansible must determine the effective value **for each host, at the exact task being executed**.

## 1. Why Do Multiple Sources Share the Same Variable?

An Ansible project typically separates data by usage role:

| Source | Typical Purpose | Example |
| --- | --- | --- |
| `roles/web/defaults/main.yml` | Easily overridable role defaults | `app_port: 8080` |
| `group_vars/all.yml` | Inventory-wide shared values | `timezone: Asia/Ho_Chi_Minh` |
| `group_vars/web.yml` | Shared variables for the web host group | `app_port: 8081` |
| `host_vars/web01.yml` | Exception for a single host | `app_port: 8082` |
| `vars:` in a play | Parameters shared across a play | `app_port: 9090` |
| `vars:` in a task or block | Values scoped to a single execution block/task | `app_port: 9091` |
| `set_fact` | Variable assigned while the playbook runs | `app_port: 9092` |
| `-e` / `--extra-vars` | Highest-precedence input values | `app_port=10080` |

These sources serve different roles. **You should not force every variable into a single location**, but you do need clear rules on who owns each value and how collisions are handled.

Suppose a module configuration uses `{{ app_port }}` in a template:

```jinja2
server {
    listen {{ app_port }};
    server_name {{ inventory_hostname }};
}
```

If `app_port` is overridden unexpectedly, the template can produce a different configuration even though the template file never changed. Reading a single `group_vars` file alone is therefore insufficient to know the final rendered result.

## 2. Distinguishing Scope, Lifecycle, and Precedence

Three related but distinct concepts:

- **Scope**: whether a variable appears at play, task, role, or host level. A variable is active only where Ansible permits access.
- **Lifecycle**: whether a variable exists when inventory loads, when a play starts, or when a task such as `set_fact` or `register` runs.
- **Precedence**: when multiple values for the same name are active at a task, which one wins.

For example, `vars:` on a task applies only inside that task; it does not turn into a play-wide setting. Conversely, `set_fact` sets a host-attached value readable in subsequent tasks, including later plays in the same run (as long as the host remains targeted).

```text
Available variables at a task
          │
          ├── Host and group variables from inventory
          ├── Play / role / block / task variables
          ├── Existing facts, register, set_fact
          └── Extra vars from the command line
          │
          ▼
Determine which variables are in scope
          │
          ▼
Apply variable precedence on name collisions
          │
          ▼
{{ app_port }} resolves to its effective value
```

Importantly: a high-precedence variable **overrides only when it is present and active**. A variable not yet created by `set_fact` cannot affect tasks that already ran earlier.

## 3. Variable Precedence: General Model

The diagram below, from lowest to highest, highlights the most frequently used source groups:

```text
             HIGH PRECEDENCE
      ┌────────────────────────────┐
      │ Extra vars (-e)            │
      ├────────────────────────────┤
      │ Include / role parameters  │
      │ set_fact, register         │
      │ include_vars               │
      ├────────────────────────────┤
      │ Task and block vars        │
      │ Role vars                  │
      │ Play vars / vars_files     │
      ├────────────────────────────┤
      │ Host facts                 │
      │ Host vars                  │
      │ Group vars                 │
      ├────────────────────────────┤
      │ Role defaults              │
      └────────────────────────────┘
              LOW PRECEDENCE
```

This is a **simplified diagram**, not an exhaustive list of every level. Within each block there are finer rules: `group_vars` next to inventory vs. next to playbook, `vars_prompt`, variables on includes, role parameters, and many other sources. When two adjacent sources appear together, consult the official precedence table rather than guessing from the diagram.

Key relationships to know:

| On Variable Name Collision | Typical Effective Value | Why |
| --- | --- | --- |
| Role default vs. group var | Group var | Role defaults are designed to be overridden easily |
| Group var vs. host var | Host var | Host-specific variables take priority over groups |
| Host var vs. play `vars` | Play var | Play vars outrank inventory vars |
| Play `vars` vs. task `vars` | Task var, inside that task | Task vars apply locally with higher precedence |
| Play `vars` vs. executed `set_fact` | Value from `set_fact` | Variables created by `set_fact` outrank regular play vars |
| `set_fact` vs. `-e` | Extra var | `--extra-vars` sits at the top |
| Same variable in role defaults and role vars | Role vars | `vars/main.yml` outranks `defaults/main.yml` |

A quick rule of thumb: **more host-specific data or data closer to execution tends to have higher precedence**, though never substitute this rule for the official table. For instance, role vars outrank regular play vars, and extra vars can override even a value just created by `set_fact`.

Official reference: [Using variables — Understanding variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence).

## 4. Runnable Practice: `group_vars` → `host_vars` → `play` → `task` → `set_fact`

We will build an example with two **logical** hosts `web01` and `web02`. To focus on precedence, the inventory uses `local` connections without SSHing to real machines or requiring actual servers with those names. This is strictly a lab configuration; never copy `ansible_connection: local` onto production hosts.

### 4.1. Directory Structure

```text
ansible-variable-lab/
├── inventory.yml
├── precedence.yml
├── group_vars/
│   ├── all.yml
│   └── web.yml
└── host_vars/
    └── web01.yml
```

Create `inventory.yml`:

```yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_connection: local
        web02:
          ansible_connection: local
```

Create `group_vars/all.yml`:

```yaml
app_port: 8000
deploy_env: dev
```

Create `group_vars/web.yml`:

```yaml
app_port: 8080
```

Create `host_vars/web01.yml`:

```yaml
app_port: 8081
```

Each source holds data only for its intended scope:

- `all.yml` sets the shared default port to `8000`.
- `web.yml` sets the `web` group port to `8080`.
- `web01.yml` sets an exception `8081` for `web01`.
- `web02` has no host var, so it inherits the port from group `web`.

### 4.2. Verification Playbook

Create `precedence.yml`:

```yaml
---
- name: Observe merged values from inventory
  hosts: web
  gather_facts: false

  tasks:
    - name: Print variables received from group and host vars
      ansible.builtin.debug:
        msg:
          - "Host={{ inventory_hostname }}"
          - "Environment={{ deploy_env }}"
          - "Inventory app_port={{ app_port }}"
          - "Type={{ app_port | type_debug }}"

- name: Observe play vars, task vars, and set_fact
  hosts: web
  gather_facts: false

  vars:
    app_port: 9090

  tasks:
    - name: Play vars override inventory variables
      ansible.builtin.debug:
        msg: "Play value: {{ app_port }}"

    - name: Task var overrides only within this task
      ansible.builtin.debug:
        msg: "Task-specific value: {{ app_port }}"
      vars:
        app_port: 9200

    - name: Play vars remain active after the task above
      ansible.builtin.debug:
        msg: "Next value: {{ app_port }}"

    - name: Assign host variable with set_fact
      ansible.builtin.set_fact:
        app_port: 9091

    - name: Observe active set_fact variable
      ansible.builtin.debug:
        msg:
          - "After set_fact: {{ app_port }}"
          - "Type={{ app_port | type_debug }}"
```

Run inside `ansible-variable-lab`:

```bash
ansible-playbook -i inventory.yml precedence.yml
```

Because it uses only `debug` and `set_fact`, this playbook demonstrates variable resolution without modifying managed node configuration. Although `set_fact` updates data within the Ansible session, it does not write application config onto machines.

### 4.3. Predict Values Before Running

| Observation Point | web01 | web02 | Explanation |
| --- | ---: | ---: | --- |
| First play: inventory variables | `8081` | `8080` | `web01`'s host var beats group; `web02` gets group var |
| Start of second play: play `vars` | `9090` | `9090` | Play var beats inventory vars |
| Only inside task with `vars: app_port: 9200` | `9200` | `9200` | Task var applies in that task |
| Task immediately after override task | `9090` | `9090` | Previous task var does not leak to other tasks |
| Task after `set_fact: app_port: 9091` | `9091` | `9091` | `set_fact` sets a variable bound to each host |

To test yourself: before running, cover the value columns and write down your predictions. After running, compare the `debug` lines across both hosts.

**Common pitfall:** `set_fact` is not just a task variable. It sets a host-level variable that persists for subsequent tasks in the same run. However, `set_fact` can still be overridden by a same-named extra var, as shown next.

## 5. Adding `--extra-vars` to Verify Top Precedence

Re-run the same playbook while passing `app_port` from the CLI:

```bash
ansible-playbook -i inventory.yml precedence.yml \
  -e '{"app_port":10001}'
```

This time, **both plays see `app_port=10001`** in tasks evaluating `{{ app_port }}`:

- Inventory values `8000`/`8080`/`8081` are overridden.
- Play value `9090` and task value `9200` are also overridden.
- The `set_fact` task still runs and attempts to set `9091`, yet `{{ app_port }}` in the following task still reads the extra var `10001`.

This demonstrates that **extra vars hold the highest precedence**, even when a later task calls `set_fact`. Never rely on `set_fact` to "lock" a variable against `-e` passed by an operator or pipeline.

### 5.1. Distinguishing Strings and Numbers

These two commands are not fully equivalent:

```bash
# key=value form: value is a string
ansible-playbook -i inventory.yml precedence.yml \
  -e 'app_port=10001'

# JSON: value is an integer
ansible-playbook -i inventory.yml precedence.yml \
  -e '{"app_port":10001}'
```

In the first case, `type_debug` typically reports `str`; in the JSON case, it reports `int`. When passing a port into arithmetic or type-validated modules, supply typed JSON/YAML data or cast explicitly (`app_port | int`).

### 5.2. Passing Variables from a File

An input variable file can be maintained per environment, such as `vars/release.yml`:

```yaml
deploy_env: staging
app_port: 10080
feature_enabled: false
```

Usage:

```bash
ansible-playbook -i inventory.yml precedence.yml \
  -e @vars/release.yml
```

`@` tells Ansible to read data from the file. When the file is YAML or JSON, integers, booleans, lists, and dictionaries retain their parsed types. Paths resolve relative to the command's working context; in CI, fix the working directory explicitly.

If you supply multiple `-e` flags with overlapping keys, order **within the extra vars group** also determines the final value. For example:

```bash
ansible-playbook -i inventory.yml precedence.yml \
  -e @vars/release.yml \
  -e '{"app_port":10081}'
```

`10081` overrides `10080` from the file. For non-colliding variables, Ansible still loads the remaining values from the file.

## 6. Precedence Rules Inside Inventory

Within inventory, a host can belong to multiple groups. When merging group and host vars, the typical hierarchy from lowest to highest is:

```text
group all
   <
parent group
   <
child group
   <
host
```

For example: `all` sets `app_port=8000`, group `web` sets `8080`, and `web01` sets `8081`. Regardless of whether `host_vars/web01.yml` is read before or after group vars during inventory loading, **host variables outrank group variables** when resolving the same name.

### 6.1. Two Peer Groups Declaring the Same Variable

Suppose `web01` belongs to both `app` and `monitoring`, and both groups set `log_level`. If the groups have equal priority, Ansible generally merges them in **group name order**; the group processed later can override the shared variable.

You can specify explicitly which group takes priority using `ansible_group_priority`. Example in an inventory source:

```yaml
all:
  children:
    app:
      vars:
        log_level: info
      hosts:
        web01:
          ansible_connection: local
    monitoring:
      vars:
        ansible_group_priority: 20
        log_level: warning
      hosts:
        web01:
```

Here `monitoring` has a higher priority than the default `1`, so `monitoring`'s `log_level` wins over `app`. `ansible_group_priority` must be defined in the **inventory source** so Ansible sees it while loading groups; putting it in `group_vars/` may be too late to affect group merge ordering.

When a host belongs to multiple groups, never rely on alphabetical naming accidents to decide security or production settings. Structure groups cleanly, avoid placing critical variables across peer groups, and verify resolved values per host.

### 6.2. Multiple Inventory Sources Defining the Same Host

Ansible accepts multiple `-i` arguments:

```bash
ansible-inventory \
  -i inventory/base.yml \
  -i inventory/overrides.yml \
  --host web01 --yaml
```

If two sources both set `web01.app_port` **at the host level**, the source loaded later generally supplies the effective value. However, if one source sets `web01.app_port` at the host level and the other only sets `web.app_port` at the group level, the **host var still wins** even if the group source was loaded later.

Keep these distinctions clear:

| Factor | Meaning |
| --- | --- |
| **Variable source precedence** | Host vars outrank group vars; play vars outrank inventory |
| **Load order at the same level** | Can decide the final value when two peer sources set the same key |
| **Inventory hostname** | Used to merge host definitions; distinct from `ansible_host`, the connection address |
| **Non-inventory variable sources** | Play/role/task/extra vars can override values seen in inventory |

Inspecting output with `ansible-inventory --host` is a helpful check, but it reflects only variables known during inventory/vars loading. It **does not simulate** play vars, task vars, later `set_fact` values, or `--extra-vars` in an actual playbook run.

## 7. Role Defaults and Role Vars: Designing Reusable Roles

A role typically has two key variable locations:

```text
roles/
└── webserver/
    ├── defaults/
    │   └── main.yml
    ├── vars/
    │   └── main.yml
    └── tasks/
        └── main.yml
```

With `roles/webserver/defaults/main.yml`:

```yaml
web_listen_port: 8080
web_document_root: /srv/www
```

Values in `defaults/main.yml` have **low** precedence. Role consumers can override `web_listen_port` via inventory, play vars, or extra vars without editing the role source.

By contrast, `roles/webserver/vars/main.yml`:

```yaml
web_package_name: nginx
```

Role variables in `vars/main.yml` have **higher precedence than regular play vars and many inventory sources**. Therefore:

- Use **defaults** for parameters callers should be able to configure.
- Use **vars** for internal values users rarely need to change, while remembering that extra vars or higher-precedence sources can still override collisions.
- Use namespaced variable names (`web_listen_port`, `web_package_name`) to reduce collisions across roles/collections.

If a role expects users to change `web_package_name` per OS yet locks it inside role vars, callers will find `group_vars` ineffective. The proper fix is to move the parameter to role defaults or design a clear variable interface rather than forcing users to pass `-e` to beat role vars.

Note on **role invocation parameters**: when passing variables directly to a role call or `include_role`, those parameters have their own precedence level; distinguish them from `defaults/main.yml` and `vars/main.yml`. Consult the official precedence table if your design layers multiple roles and includes.

## 8. Play, Block, and Task Variables: Context-Scoped Effect

A playbook may need a play-wide default while giving a specific task an exception.

```yaml
---
- name: Variable scope
  hosts: web
  gather_facts: false

  vars:
    log_level: info

  tasks:
    - name: Value in play
      ansible.builtin.debug:
        msg: "Play log_level={{ log_level }}"

    - name: Value only within block
      vars:
        log_level: warning
      block:
        - name: Task inside block
          ansible.builtin.debug:
            msg: "Block log_level={{ log_level }}"

    - name: Value after block
      ansible.builtin.debug:
        msg: "Play log_level={{ log_level }}"
```

Assuming no higher-precedence source defines the same name, the values are `info` → `warning` → `info`. Variables declared on a block apply only to tasks inside that block and do not mutate the play var afterward.

A single task can also add:

```yaml
- name: Task-specific value
  ansible.builtin.debug:
    msg: "Task log_level={{ log_level }}"
  vars:
    log_level: debug
```

When an extra var `log_level=critical` is passed with `-e`, the play, block, and task in this example all read `critical` if referencing the same variable name: extra vars always take top precedence.

**Syntax note:** `vars` under a task/block declares contextual variables, whereas `vars` under a play declares play-level variables. Watch YAML indentation carefully: misplaced indentation can make a task invalid or put variables in the wrong scope.

## 9. Facts, `register`, `set_fact`, and Runtime Availability

Ansible also creates variables during execution:

- `ansible.builtin.setup` or `gather_facts: true` collects system facts.
- `register` stores a task's return data (such as `stdout`, `rc`, `changed`).
- `ansible.builtin.set_fact` computes a value and attaches it to the host for subsequent tasks.

Example:

```yaml
---
- name: Observe register and set_fact
  hosts: web
  gather_facts: false

  tasks:
    - name: Capture sample string
      ansible.builtin.command:
        argv: ["/usr/bin/printf", "hello"]
      register: greeting_result
      changed_when: false

    - name: Create variable from output
      ansible.builtin.set_fact:
        greeting: "{{ greeting_result.stdout }}"

    - name: Display created variable
      ansible.builtin.debug:
        msg: "Greeting={{ greeting }}"
```

Lab hosts use `ansible_connection: local`, so `/usr/bin/printf` runs on a POSIX control node **only when that path exists**. In other environments, substitute the appropriate command. This example illustrates when `register`/`set_fact` are created; for the main precedence lab in Section 4, no OS command execution is needed.

A task running before `set_fact` cannot read `greeting` from a future `set_fact` task unless another source already defined it. Because values are host-attached, do not assume `web01` and `web02` always receive identical values if real tasks return different results.

### Why Does `cacheable` Change Reasoning Across Runs?

If you use:

```yaml
- name: Create cacheable fact
  ansible.builtin.set_fact:
    cacheable: true
    deployment_id: "release-42"
```

Ansible can create both a high-precedence `set_fact` variable for the current run and an `ansible_facts` entry for fact caching that loads at lower precedence later. Persisting across runs also requires configuring an appropriate fact cache; `cacheable: true` alone does not guarantee data survives across runs.

Consequently, if `deployment_id` unexpectedly differs between two runs, check whether extra vars, host vars, cached facts, a `set_fact` task, or fact gathering overrode it. Never assume a value from a previous session has identical precedence in the current session.

## 10. Dictionaries: Name Collisions Normally Replace, Not Deep-Merge

A common mistake is expecting Ansible to automatically merge subkeys of a dictionary across sources.

Suppose role defaults contain:

```yaml
app_config:
  port: 8080
  timeout: 10
  tls:
    enabled: false
    verify_peer: true
```

And `group_vars/production.yml` contains:

```yaml
app_config:
  tls:
    enabled: true
```

With the default **dictionary replacement** behavior on name collisions (`hash_behaviour=replace`), `app_config` from the higher-precedence source becomes simply:

```yaml
app_config:
  tls:
    enabled: true
```

Keys `port`, `timeout`, and `tls.verify_peer` are lost. If a template subsequently reads `app_config.port`, the task can fail because the key no longer exists.

Do not rely on global `hash_behaviour=merge` when designing roles. A cleaner approach is to name the two dictionaries separately and merge them **intentionally** using the Jinja2 `combine` filter:

```yaml
---
- name: Merge configuration intentionally
  hosts: web
  gather_facts: false

  vars:
    app_config_defaults:
      port: 8080
      timeout: 10
      tls:
        enabled: false
        verify_peer: true

    app_config_override:
      tls:
        enabled: true

  tasks:
    - name: Display dictionary after combine
      ansible.builtin.debug:
        msg: >-
          {{
            app_config_defaults
            | combine(app_config_override, recursive=True)
          }}
```

With `recursive=True`, the expected result retains `port: 8080`, `timeout: 10`, and `tls.verify_peer: true` while applying `tls.enabled: true`. Lists inside dictionaries follow separate rules; if you need to merge lists, check the `list_merge` parameter of `combine` and define the exact desired behavior.

This pattern keeps the boundary between **defaults** and **overrides** readable and testable across roles, Jinja2 templates, and pipelines.

Reference: [Ansible — Combining dictionaries](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html#combining-and-selecting-data).

## 11. Distinguishing Variable Precedence from Config Settings and Keywords

Not everything in Ansible is a **variable**. For example:

- `ansible.cfg` holds default Ansible configuration settings.
- CLI flags such as `-u`, `-i`, and `-b` specify invocation options.
- Playbook keywords such as `remote_user:`, `become:`, and `connection:` apply within a play.
- Connection variables such as `ansible_user`, `ansible_become`, and `ansible_connection` can override corresponding settings at other levels.

For connection and privilege-escalation settings, the general order of source groups is typically:

```text
Configuration settings < CLI options < Playbook keywords < Variables
```

This means passing a special variable such as `ansible_user` via extra vars can alter the SSH user Ansible chooses, even if the playbook sets `remote_user` or the CLI passes `-u`.

Example (illustrative, use only against authorized hosts):

```bash
ansible-playbook -i inventory.yml deploy.yml \
  -u deploy \
  -e 'ansible_user=automation'
```

The `ansible_user` variable passed via `-e` can cause Ansible to connect as `automation` rather than `-u deploy`. This reflects **connection variable precedence**, not that every CLI flag can be swapped with an arbitrary variable.

A common operational pitfall is passing `ansible_become: false` in extra vars when a play expects `become: true`. By variable precedence, the variable can disable privilege escalation and trigger permission errors. Do not allow arbitrary input to override sensitive `ansible_*` names when a pipeline only needs business parameters.

Reference: [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html).

## 12. How to Verify Effective Values per Host

### 12.1. Inspect Merged Inventory Data

```bash
ansible-inventory -i inventory.yml --graph

ansible-inventory -i inventory.yml \
  --host web01 --yaml

ansible-inventory -i inventory.yml \
  --host web02 --yaml
```

With the `group_vars` and `host_vars` files from Section 4, host inspection should show:

- `web01.app_port=8081`.
- `web02.app_port=8080`.
- Both receive `deploy_env=dev`.

`ansible-inventory --host` is great for inspecting values **after inventory and related variable files load**. However, it knows nothing about task vars, play vars, or an unexecuted `set_fact`, so it cannot serve as sole proof of the value **at task execution time**.

### 12.2. Inspect Directly at the Task with `debug`

```yaml
- name: Inspect variable before use
  ansible.builtin.debug:
    msg:
      - "Host={{ inventory_hostname }}"
      - "app_port={{ app_port }}"
      - "Type={{ app_port | type_debug }}"
```

Use `debug` selectively to see runtime-resolved values. `type_debug` helps tell whether a port is an integer or a string when sourced from `-e 'app_port=8080'`, JSON/YAML, or INI inventory.

For required variables, validate before configuration tasks:

```yaml
- name: Validate listening port
  ansible.builtin.assert:
    that:
      - app_port is defined
      - (app_port | string) is match('^[0-9]+$')
      - (app_port | int) >= 1
      - (app_port | int) <= 65535
    fail_msg: "app_port must be a valid integer between 1 and 65535."
```

The conditions above accommodate multiple input forms, though if the final module requires an `int`, you must still cast intentionally. For boolean parameters, pass JSON/YAML with true booleans; the string `"false"` from `key=value` can fail logic checks if treated directly as a truthy string.

### 12.3. Validate Before Making Changes

```bash
# Check which hosts will be targeted
ansible-playbook -i inventory.yml precedence.yml --list-hosts

# Validate playbook syntax
ansible-playbook -i inventory.yml precedence.yml --syntax-check

# Test variable resolution logic on a single host
ansible-playbook -i inventory.yml precedence.yml \
  --limit web01 \
  -e '{"app_port":10001}'
```

When moving from lab to system-modifying playbooks, run `--check` and `--diff` where modules support them:

```bash
ansible-playbook -i production-inventory.yml deploy.yml \
  --limit web01 \
  -e @vars/staging.yml \
  --check --diff
```

The production and staging paths in that command are **illustrative placeholders**, not files created in this lesson. Run such commands only when matching files, management permissions, and host sets exist. `--check` does not simulate every module; `--diff` can also print secret data. Always verify the target host set, variables, and permissions before a live run.

## 13. Common Errors and Resolutions

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Edited `group_vars/web.yml` but `web01` port did not change | `host_vars/web01.yml` declares the same name with higher precedence | Run `ansible-inventory --host web01` and consolidate where port is defined |
| Edited `host_vars` but play still uses another value | Play vars, role vars, or higher-precedence source overrides it | Use `debug` at the task to view effective value and locate duplicate declarations |
| `set_fact` assigns a new port but `debug` still shows the old one | `-e` passed a variable with the same name | Check extra vars and remove unintended override sources |
| Task variable changed in first task but next task lost it | Task-level `vars` has task-only scope | Use `set_fact` if you genuinely need the variable in subsequent tasks |
| Variable collision between two peer groups | Group load order or `ansible_group_priority` | Establish clear rules and inspect per-host results |
| Variable collision across two inventory sources | `-i` ordering; host vs. group precedence differs | Check `-i`, `--host`, and declaration level |
| `app_config.port` suddenly undefined | Dictionary replaced wholesale by a higher-precedence source | Inspect full dictionary and explicitly use `combine(recursive=True)` |
| `app_port` is a string when a number is needed | `-e 'app_port=8080'` passed a string | Use typed JSON/YAML or `\| int` where needed |
| `when: feature_enabled` runs despite `feature_enabled=false` | Variable is the non-empty string `"false"` | Use real booleans and validate types |
| `ansible_user` differs from expected account | Connection variable overrides keyword or CLI flag | Check `ansible_user` from inventory/extra vars |
| `debug` accidentally prints secrets | Sensitive variable or entire `hostvars` printed | Limit debug output; use Vault, `no_log`, and log controls |
| `ansible-inventory` looks right but playbook behaves wrongly | Play, task, role, `set_fact`, or extra vars override it | Check values right at the executing task and trace source order |

**Diagnostic rule:** Ask *"Which variable is consumed at this task on this host, and which highest-precedence source supplies it?"* rather than merely asking *"Which file defines the variable?"*

## 14. Security and Reproducibility with Variables

In systems combining roles, collections, multiple inventories, and pipelines, variable precedence should be designed to be **predictable and auditable**:

1. Keep **role defaults** for user-customizable parameters, and namespace variable names per role.
2. Use **group_vars/host_vars** for environment values and host exceptions; avoid scattering duplicate definitions everywhere.
3. Use **play/task vars** only when scope is genuinely short and clear.
4. Use **set_fact** for values computed at runtime, rather than trying to override an extra var supplied upfront.
5. Restrict **extra vars** to permitted, validated input parameters—especially for group names, hostnames, ports, and release versions.
6. Use **Ansible Vault** or an appropriate secret manager for passwords/tokens; never pass sensitive values directly via `-e 'password=...'`, which can expose them in shell history, process lists, or CI/CD logs.
7. Before deploying, record the verified **inventory, role/collection versions, non-sensitive variable set, and target host list** for reproducibility and troubleshooting.

Precedence is part of configuration design, not a mechanism for bypassing access boundaries. When extra vars can alter `ansible_connection`, `ansible_user`, or `ansible_become`, restrict who is permitted to supply those variables.

## 15. Hands-on Exercises and Self-Check Questions

### Practice 1: Predict Outputs

Using the structure from Section 4 without `-e`, predict:

| Context | Expected `app_port` |
| --- | --- |
| `web01` in play reading inventory | `8081` |
| `web02` in play reading inventory | `8080` |
| Both at start of play with `vars: app_port: 9090` | `9090` |
| Both inside task with `vars: app_port: 9200` | `9200` |
| Task after override task, before `set_fact` | `9090` |
| Task after `set_fact: app_port: 9091` | `9091` |

Run the playbook and verify actual output against every row.

### Practice 2: Vary High-Precedence Sources

Run these invocations:

```bash
# Without extra vars
ansible-playbook -i inventory.yml precedence.yml

# String-typed extra vars
ansible-playbook -i inventory.yml precedence.yml -e 'app_port=10001'

# Integer-typed extra vars
ansible-playbook -i inventory.yml precedence.yml -e '{"app_port":10001}'
```

Record at each task: the value of `app_port`, its data type, and which source took effect. Explain why `set_fact` still executed yet could not beat `-e`.

### Practice 3: Test Dictionaries

Create two dictionaries `app_config_defaults` and `app_config_override` in a play and inspect the output of:

```jinja2
{{ app_config_defaults | combine(app_config_override, recursive=True) }}
```

Toggle `tls.enabled` in the override and verify `tls.verify_peer` and `port` remain intact. Next, replace both dictionaries using the **same variable name** across two precedence levels to observe dictionary replacement.

### Self-Check Questions

1. Why is `role defaults` normally the right place for role parameters that users need to customize?
2. When group `web` sets `app_port: 8080` and `host_vars/web01.yml` sets `8081`, which value does host `web01` receive?
3. If a play declares `vars: app_port: 9090`, why does the inventory port stop taking effect?
4. How do task vars differ from `set_fact` in scope and lifecycle?
5. What happens when `set_fact` and `--extra-vars` both set `app_port`?
6. Where must `ansible_group_priority` be placed, and what conflict does it solve?
7. Why might you see `app_config.tls.enabled` while losing `app_config.port` during a dictionary override?
8. When is `ansible-inventory --host` sufficient, and when is task-level `debug` necessary?
9. Why can passing `-e 'enabled=false'` break boolean conditionals?
10. Why should you be cautious when pipeline users can pass arbitrary `ansible_*` variables?

**Completion criteria:** You can accurately predict variable values and types in each context, reproduce at least one override scenario, and verify effective results before a playbook modifies real systems.

## References

- [Ansible — Using variables and variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — How to build your inventory; how variables are merged](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — General precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — The set_fact module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/set_fact_module.html)
- [Ansible — Jinja2 filters, combine, and data types](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Debug module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/debug_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
