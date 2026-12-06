# Finding Variable Override Sources and Reading Effective Values

In Ansible, the same variable can appear in `group_vars`, `host_vars`, dynamic inventory, play `vars`, role defaults, role vars, files loaded via `include_vars`, `set_fact` results, and `--extra-vars` flags. When a playbook uses a value different from what an operator expects, the bug sometimes lies neither in the module nor in Jinja2: **Ansible selected a different definition of that same variable**.

For example, you update `app_port: 8080` to `8081` in `group_vars/web.yml`, yet the template still renders port `9090`. If a `host_vars` entry, `set_fact`, or extra var overrides `app_port`, repeatedly editing the group file will have no effect. Proper diagnosis requires answering two separate questions: **what is the effective value at the task and host in question?** and **which highest-precedence definition produced that value?**

This lesson belongs to the **Diagnostics** chapter of the Ansible infrastructure configuration management path. It ties together inventory, SSH/WinRM connections, playbooks, modules, Jinja2, roles, collections, Ansible Vault, and pre-run change verification for consistent multi-host operations. The hands-on examples only inspect variables on the control machine without connecting to or altering production hosts.

> **Principle:** Ansible can show you **the active value**, yet normally does not attach a "winning source file" field to every variable. Identifying an override source requires combining the precedence model, effective inventory, task location, execution order, and searching across definitions.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **config settings**, **command-line options**, **playbook keywords**, and **Ansible variables**.
- Trace variable precedence from `role/defaults/main.yml` up to `--extra-vars`.
- Understand how Ansible merges `all`, parent/child groups, sibling groups, and host variables.
- Use `ansible-inventory --graph`, `--host`, and `--list` to inspect the inventory layer.
- Inspect effective values at a task with `ansible.builtin.debug` and validate them with `ansible.builtin.assert`.
- Trace sources across `vars_files`, `role/vars`, `include_vars`, `set_fact`, `register`, and extra vars.
- Explain why `ansible_user` can take precedence over `remote_user` or `-u`.
- Recognize the effects of dictionary replacement, Jinja2 templating, fact caching, and per-host variables.
- Diagnose safely without printing Vault passwords, tokens, or sensitive values to logs.

## 2. Start from Symptoms, Don't Edit Variables Blindly

Variable-related issues appear in many forms:

| Symptom | What May Be Happening |
| --- | --- |
| Edited `group_vars`, yet value unchanged | Host var, play var, role var, `set_fact`, or `-e` has higher precedence |
| Two hosts in the same group receive different values | One host has its own `host_vars`, belongs to another group, or has different facts |
| `ansible-inventory --host` prints `8083`, yet task sees `8084` | `--host` reflects only the inventory layer; play vars can override it |
| Variable is right at start of play, different at end | `include_vars`, `set_fact`, `register`, or task-scoped vars changed it |
| `ansible_user` differs from `-u` flag | Connection variable can override the CLI option |
| Dictionary loses keys after adding a host var | By default Ansible **replaces the entire dictionary** rather than deep merging |
| `'app_port' is undefined` | Variable not in current scope, not loaded yet, or setting task was skipped |
| Host in CI gets a different value than on laptop | Inventory, `ansible.cfg`, extra vars, environment, and load order differ |
| Inside a role, same-named var reads differently than outside | `role vars`, role parameters, and role scoping |
| Re-run still sees old value despite edited YAML | Fact cache, inventory plugin cache, different runtime, or job using older revision |

**Before starting**, record **hostname**, **inventory group**, **play name**, **affected task**, **variable name**, **expected value**, **actual value**, **command or AWX Job ID**, and **source code revision**. Knowing only "the variable is wrong" without knowing *at which exact task* easily leads you to investigate the wrong layer.

## 3. General Precedence Model: Not Everything Is a Variable

Ansible documentation distinguishes configuration source groups in precedence order from lowest to highest:

```text
Configuration settings
    < Command-line options (e.g., -u, -b)
    < Playbook keywords (e.g., remote_user, become)
    < Variables (e.g., ansible_user, ansible_become_user)
    < Direct assignment in supported scopes
```

Here `<` means a source on the right can override a source on the left when both control **the same behavior**. `Direct assignment` is a specific category in the precedence docs, such as arguments passed directly to a plugin/module; **do not interpret it to mean an arbitrary variable can override every module argument passed directly**.

Example:

```yaml
- name: Example of a playbook keyword
  hosts: web
  remote_user: operator
  tasks:
    - name: Check connectivity
      ansible.builtin.ping:
```

If inventory defines `ansible_user: deployment_bot` for a host, **the connection variable `ansible_user` generally takes precedence over the `remote_user` keyword**, even though the keyword sits right inside the playbook. This also explains why `ansible-playbook -u operator ...` does not reliably override `ansible_user` from inventory; when permitted, an extra var `-e '{"ansible_user":"operator"}'` carries extra-vars precedence.

Distinguish clearly:

- `-u operator` is a **CLI option**.
- `remote_user: operator` is a **playbook keyword**.
- `ansible_user: operator` is a **variable**.
- `-e '{"ansible_user":"operator"}'` is an **extra variable**, in the highest-precedence variable group.

**This does not mean you should fix everything with `-e`.** Doing so can mask wrong variable sources and change connection identities unexpectedly. In production, verify permissions, inventory, and credential sources before deciding.

## 4. Precedence Order of Variable Sources

The table below lists common sources **from lowest to highest precedence** per Ansible documentation; later sources can override earlier ones when sharing the same name and matching scope:

| Level | Definition Source | Example |
| --- | --- | --- |
| 1 | Role defaults | `roles/my_role/defaults/main.yml` |
| 2 | Group vars in inventory file/script | `all.children.web.vars` in YAML inventory |
| 3 | Inventory `group_vars/all` | `inventories/lab/group_vars/all.yml` |
| 4 | Playbook `group_vars/all` | `group_vars/all.yml` in a vars-plugin-recognized path |
| 5 | Inventory `group_vars/<group>` | `inventories/lab/group_vars/web.yml` |
| 6 | Playbook `group_vars/<group>` | `group_vars/web.yml` alongside playbook |
| 7 | Host vars in inventory file/script | `all.hosts.web01.vars` |
| 8 | Inventory `host_vars/<host>` | `inventories/lab/host_vars/web01.yml` |
| 9 | Playbook `host_vars/<host>` | `host_vars/web01.yml` alongside playbook |
| 10 | Host facts and cached `set_fact` | Fact cache or `gather_facts` |
| 11 | Play vars | `vars:` on play |
| 12 | Play `vars_prompt` | Variables prompted at launch |
| 13 | Play `vars_files` | `vars_files: [vars/env.yml]` |
| 14 | Role vars | `roles/my_role/vars/main.yml` |
| 15 | Block vars | `vars:` on block |
| 16 | Task vars | `vars:` on task |
| 17 | `include_vars` | Module loading YAML file at runtime |
| 18 | Active `register` and `set_fact` | Task results or facts set during run |
| 19 | Role parameters | Values passed into a role |
| 20 | Include parameters | Values passed into an include when applied |
| 21 | Extra vars | `-e`, `--extra-vars @file.yml` |

Use this table as an **investigation map**, not arithmetic. Some ordering also depends on task/role scope, when variables are loaded, inventory vs playbook source, and Ansible version. Official documentation for your running version is always authoritative.

### Practical Takeaways

- `role defaults` suit customizable values because they are **easily overridden**.
- `group_vars` typically describe environments/groups; `host_vars` handle per-host exceptions.
- Play `vars` and role `vars/main.yml` can inadvertently make customization difficult.
- `include_vars`, `set_fact`, and `register` can introduce new values **while the play is running**.
- `-e` wins at the end of the variable precedence chain; inspect AWX/CI pipelines carefully for it.

## 5. Distinguishing Variables by Scope and Timing

Consider three scopes:

1. **Global / run:** config, environment, and extra vars for a single execution.
2. **Playbook-object scope:** `vars` on a play, block, task, or role; may not exist outside that scope.
3. **Host scope:** host-attached variables such as inventory, facts, `set_fact`, `register`, and `include_vars`; accessible via `hostvars` within Ansible's scoping rules.

For example, `vars:` on a task applies only to that task:

```yaml
- name: Only this task uses a different port
  ansible.builtin.debug:
    var: app_port
  vars:
    app_port: 9091

- name: After the task, the value may revert to another source
  ansible.builtin.debug:
    var: app_port
```

In this example, if **no stronger source** like `set_fact` or `-e` is active, the first task sees `9091`, while the next task reads the play/inventory value again. Never conclude a variable exists everywhere just because one task used it.

**Timing matters:** `set_fact` takes effect only after its task runs. Any task running before `set_fact` does not see the value set later. The same applies to `include_vars`: the file is loaded when the action executes, not simply because the file exists in the repository.

## 6. How Inventory Variables Are Merged

For inventory, Ansible flattens variables down to **each individual host** before running plays. In a parent/child hierarchy, precedence from lowest to highest is typically:

```text
all → parent group → child group → host
```

So if `web01` belongs to group `web` and also has `host_vars/web01.yml`, `app_port` in `host_vars` normally overrides `app_port` in `group_vars/web.yml`.

**Sibling groups:** if a host belongs to two groups at the same level that both set `app_port`, default merge order sorts group names alphabetically; the group loaded later wins on colliding keys. You can adjust this with `ansible_group_priority`, which **must be set inside the inventory source**, not in `group_vars/`, because Ansible needs the priority before loading group vars.

Illustrative example:

```yaml
---
all:
  children:
    web:
      hosts:
        web01: {}
      vars:
        app_port: 8080
        ansible_group_priority: 20
    z_lab:
      hosts:
        web01: {}
      vars:
        app_port: 8082
        ansible_group_priority: 10
```

Both groups are at the same level. Even though `z_lab` comes after `web` alphabetically, `web` has priority **20** so it is merged after the priority-10 group; `web01` receives `app_port: 8080` from `web` unless a stronger source overrides it. Avoid overusing `ansible_group_priority` to compensate for disorganized inventory structure: cleaner non-conflicting groups or explicit host overrides are better.

When using **multiple inventory sources**, the order of `-i` flags and how plugins load sources also affect duplicate keys. Thus `-i staging -i production` does not necessarily yield the same result as `-i production -i staging`; in real environments, keep inventories separated to avoid accidentally mixing production and staging hosts.

## 7. Self-Contained Lab: Five Sources Defining the Same Variable

Let us create a small repository solely to **observe variables** without connecting to real hosts. All tasks use `ansible_connection: local` and make no system changes; `web01` is purely an inventory object.

```text
ansible-vars-lab/
├── ansible.cfg
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       ├── group_vars/
│       │   ├── all.yml
│       │   └── web.yml
│       └── host_vars/
│           └── web01.yml
├── roles/
│   └── demo_app/
│       ├── defaults/main.yml
│       └── tasks/main.yml
└── playbooks/
    ├── inspect.yml
    └── inspect-set-fact.yml
```

The following files are **illustrative content for learners to build their own lab**, not external files modified by this lesson.

### `ansible.cfg`

```ini
[defaults]
inventory = ./inventories/lab/hosts.yml
roles_path = ./roles
interpreter_python = auto_silent
```

Run commands from the **`ansible-vars-lab/` root** so relative paths stay clear. Ansible selects only one `ansible.cfg` according to its search order; if `ANSIBLE_CONFIG` or your working directory differs from expected, run `ansible --version` to see which config file was loaded.

### `inventories/lab/hosts.yml`

```yaml
---
all:
  children:
    web:
      hosts:
        web01:
          ansible_connection: local
```

`ansible_connection: local` makes `web01` use the local connection plugin in the lab. This is **not a pattern for connecting to production web servers**: real hosts typically use SSH/WinRM or corresponding connection methods.

### `inventories/lab/group_vars/all.yml`

```yaml
---
app_port: 8081
deployment_tier: lab
```

### `inventories/lab/group_vars/web.yml`

```yaml
---
app_port: 8082
app_name: demo_web
```

### `inventories/lab/host_vars/web01.yml`

```yaml
---
app_port: 8083
```

### `roles/demo_app/defaults/main.yml`

```yaml
---
app_port: 8080
```

### `roles/demo_app/tasks/main.yml`

```yaml
---
- name: Inspect app_port inside role
  ansible.builtin.debug:
    var: app_port

- name: Read application name from inventory
  ansible.builtin.debug:
    msg: "Application {{ app_name }} is using app_port={{ app_port }}"
```

The role only **reads/displays** variables—no package installs or file edits. From here we can observe why role defaults `8080` do not beat inventory sources.

## 8. Step 1: Read Effective Inventory Before Running Playbooks

From the lab root:

```bash
ansible --version
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-inventory -i inventories/lab/hosts.yml --host web01 --yaml
```

**Expected output from `--host web01`:**

```yaml
ansible_connection: local
app_name: demo_web
app_port: 8083
deployment_tier: lab
```

Explanation in order:

1. `role/defaults/main.yml` defines `8080` but **is not part of the inventory layer**.
2. `group_vars/all.yml` sets `8081`.
3. `group_vars/web.yml` is more specific at the group level, setting `8082`.
4. `host_vars/web01.yml` overrides group vars, setting `8083`.
5. `ansible-inventory --host` sees **the flattened inventory value `8083` for `web01`**.

**Crucial limitation:** `ansible-inventory --host` does not run playbooks, roles, or tasks. It **does not prove** `8083` will remain the effective value once `play vars`, `include_vars`, `set_fact`, or extra vars take effect. In some setups, vars plugins, playbook directory, or inventory plugins also affect results; when needed, pass `--playbook-dir` per documentation to check playbook-relative vars paths.

Do not use `ansible-inventory --export` to investigate processed variable values: `--export` is designed for exporting inventory structure and does not necessarily reflect how Ansible resolves variables.

## 9. Step 2: Read Effective Values While a Playbook Runs

`playbooks/inspect.yml`:

```yaml
---
- name: Diagnose app_port at play scope
  hosts: web
  gather_facts: false

  vars:
    app_port: 8084

  tasks:
    - name: Value before entering role
      ansible.builtin.debug:
        var: app_port

    - name: Invoke role with lower default
      ansible.builtin.include_role:
        name: demo_app

    - name: Value after returning from role
      ansible.builtin.debug:
        msg:
          - "Host={{ inventory_hostname }}"
          - "app_port={{ app_port }}"
          - "type={{ app_port | type_debug }}"
```

Run:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml
```

**Expected value at all three debugs:** `8084`. Why?

- Inventory provides `8083`.
- Playbook defines `vars: app_port: 8084`; **play vars override inventory and role defaults**.
- Role `demo_app` defines `app_port: 8080` in `defaults`, a weaker source, so it does not revert to `8080`.

At this point we see two valid yet different outputs:

| Observation Method | Value | Scope Observed |
| --- | --- | --- |
| `ansible-inventory --host web01` | `8083` | Merged inventory |
| `ansible.builtin.debug var=app_port` in `inspect.yml` | `8084` | Value at current task/play |

**This is not an Ansible contradiction**. The two tools inspect two different layers.

## 10. Using `debug` Correctly

In Ansible, `ansible.builtin.debug` has two common forms:

```yaml
- name: Print a variable by name
  ansible.builtin.debug:
    var: app_port

- name: Print a rendered Jinja2 expression
  ansible.builtin.debug:
    msg: "app_port={{ app_port }}, type={{ app_port | type_debug }}"
```

**Do not write `var: "{{ app_port }}"` just to inspect a variable.** The `var` parameter already operates in Jinja2 context and evaluates the variable name/expression directly. Adding `{{ }}` unnecessarily can trigger double interpolation and confusing output.

To print debug output only when an operator requests higher verbosity:

```yaml
- name: Print trace only when running with -vv
  ansible.builtin.debug:
    msg: "web01 app_port={{ app_port }}"
    verbosity: 2
```

Running with `-vv` activates this debug task based on verbosity. **Never treat verbosity as a security control**: anyone authorized to run a job at higher verbosity can still trigger printing. For secret variables, never use `debug` to print values even in a shared lab.

### Verifying Values with `assert`

```yaml
- name: Stop if app_port is invalid
  ansible.builtin.assert:
    that:
      - app_port is defined
      - (app_port | int) >= 1
      - (app_port | int) <= 65535
    fail_msg: "app_port is not a valid TCP port"
```

This task enforces **business rules at runtime** rather than merely logging. When strict types are required, also check `app_port | type_debug`. The `int` filter only converts data for comparison; it does not prove the source variable was declared with the right type.

## 11. Step 3: Demonstrating Extra Vars Overriding Values

Re-run the same playbook:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml \
  -e '{"app_port": 8090}'
```

**Expected result:** tasks observe `8090`.

Because `-e` supplies **extra vars**, its value overrides play vars (`8084`), host vars (`8083`), group vars (`8082`), and role defaults (`8080`).

### Why Use JSON/YAML When Types Matter?

```bash
# key=value syntax: app_port is typically parsed as a string.
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml -e 'app_port=8090'

# JSON: app_port is an integer.
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml -e '{"app_port": 8090}'
```

The string `"8090"` and integer `8090` may render identically in text yet behave differently in direct comparisons or type-sensitive filters/modules. Hence `type_debug` helps catch issues invisible to the naked eye.

For multiple non-sensitive variables, you can use a YAML file:

```yaml
---
app_port: 8090
debug_mode: true
```

Assuming it is saved as `overrides/lab.yml`, load it via:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect.yml -e @overrides/lab.yml
```

**Never pass real passwords/tokens via `-e` on the command line**, especially where shell history, process lists, or CI logs exist. Use Vault/a secret manager and configure launcher credentials per policy.

## 12. Step 4: `set_fact` Changes Values During Execution

`playbooks/inspect-set-fact.yml`:

```yaml
---
- name: Observe set_fact and extra vars
  hosts: web
  gather_facts: false

  vars:
    app_port: 8084

  tasks:
    - name: Before set_fact
      ansible.builtin.debug:
        var: app_port

    - name: Assign new host-attached value
      ansible.builtin.set_fact:
        app_port: 8086

    - name: After set_fact
      ansible.builtin.debug:
        msg: "app_port={{ app_port }} (type={{ app_port | type_debug }})"
```

Normal run:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect-set-fact.yml
```

**Expected values:** `8084` before `set_fact`, `8086` after `set_fact`. `set_fact` creates a high-precedence host-level variable during the run, evaluated **when the task executes**.

Then test:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/inspect-set-fact.yml \
  -e '{"app_port": 8090}'
```

**Effective value at both debugs:** `8090`. Even though `set_fact` executed and assigned `8086` on the host, **extra var `8090` still takes higher precedence**. Do not conclude `set_fact` "did not run" just because debug displays the extra var value.

### Why `cacheable: true` Causes Confusion

When `set_fact` uses `cacheable: true`, Ansible marks the data for storage in the fact cache **if fact caching is configured**. During the **current run**, the host-level value holds high precedence; in a subsequent run, the value loaded from **fact cache** has lower precedence than an active `set_fact`.

A tricky diagnostic scenario:

- Job A calls `set_fact: cacheable: true` and stores `app_port: 8086`.
- Job B no longer calls `set_fact`, yet loads the old fact cache.
- An operator updates `group_vars/all.yml` and sees unexpected results because **a cached fact exists at host scope**.

Check fact cache configuration and host keying; never wipe the entire production cache to "test clean" without approval. `meta: clear_facts` clears `ansible_facts` yet **does not necessarily clear active host-level `set_fact` values in the current run**.

## 13. Step 5: Distinguishing `role/defaults` from `role/vars`

Inside a role, variable placement has very different implications:

```text
roles/demo_app/
├── defaults/main.yml  ← app_port: 8080, low precedence
├── vars/main.yml      ← app_port: 8085, higher precedence than play vars
└── tasks/main.yml
```

If you **add** `roles/demo_app/vars/main.yml`:

```yaml
---
app_port: 8085
```

and re-run `inspect.yml` without extra vars, tasks **inside the role** can see `8085` because role vars outrank play vars `8084`. For tasks outside the role, visibility of role vars depends on how the role was included/imported and public/private role settings in your Ansible version; **never assume** role vars always leak into or stay out of the full play scope.

Therefore:

- Use `defaults/main.yml` for values that inventory or role callers **are intended to customize**.
- Use `vars/main.yml` for internal constants that should not normally be overridden.
- Avoid declaring the same application config variable in both `defaults` and `vars` unintentionally.
- Use namespaced variable names (e.g., `demo_app_port` instead of `port`) to reduce collisions between roles.

If a role takes parameters:

```yaml
- name: Invoke role with explicit parameter
  ansible.builtin.include_role:
    name: demo_app
  vars:
    demo_app_port: 8092
```

Verify whether the role actually reads `demo_app_port` or `app_port`. **Passing a differently named variable does not override the variable the task reads.** Also, role/include parameters follow their own precedence rules; do not guess solely by proximity to a task.

## 14. `vars_files` and `include_vars` Are Not Equivalent

`vars_files` is a declarative keyword at play level, for example:

```yaml
- name: Load variables from file before running tasks
  hosts: web
  gather_facts: false
  vars_files:
    - ../vars/staging.yml
  tasks:
    - name: Inspect value in play
      ansible.builtin.debug:
        var: app_port
```

`../vars/staging.yml` is only an illustrative path relative to the playbook; to run it, create the file and verify the path. `vars_files` occupies its own rank in the precedence table.

By contrast, `ansible.builtin.include_vars` loads the file **when the action executes**:

```yaml
- name: Before dynamic variable load
  ansible.builtin.debug:
    var: app_port

- name: Load deployment parameters from file
  ansible.builtin.include_vars:
    file: ../vars/staging.yml

- name: After dynamic variable load
  ansible.builtin.debug:
    var: app_port
```

If the file defines `app_port: 8093`, tasks after `include_vars` can see `8093` because it outranks play vars, unless a stronger `set_fact`/parameter/extra var is active in scope. Earlier tasks still see whatever source was effective at that moment.

### Avoid Polluting Namespaces Using `name:`

```yaml
- name: Load entire file into a dedicated namespace
  ansible.builtin.include_vars:
    file: ../vars/staging.yml
    name: staging_settings

- name: Read only app_port from loaded namespace
  ansible.builtin.debug:
    msg: "Port from file = {{ staging_settings.app_port }}"
```

This reduces the risk of `staging.yml` accidentally overriding `app_port` from inventory or play vars. To keep variables clear, prefer namespacing and referencing `staging_settings.app_port` where needed rather than dumping hundreds of names into host scope.

## 15. `register` Is a Strong Runtime Variable Source

A task with `register: result` creates a variable named `result` containing the module's return structure:

```yaml
- name: Check application status
  ansible.builtin.command: /usr/bin/true
  register: status_probe
  changed_when: false

- name: View a non-sensitive field of the result
  ansible.builtin.debug:
    var: status_probe.rc
```

This is a **general Linux target example** (not the local lab); `/usr/bin/true` must exist on the host. `register` holds high precedence, similar to `set_fact`. Naming a `register` variable the same as a config variable like `app_port` is a common reason downstream expressions receive a **task result dictionary** instead of a port number.

**Reserve dedicated names** like `package_result`, `service_check`, or `api_response` for `register`. Never reuse a configuration variable name to store execution output.

If a task is skipped, its registered variable may carry `skipped: true`; check with appropriate guards before accessing `stdout`/`rc`. Never assume every registered result shares an identical schema.

## 16. Dictionaries and Lists: Default Behavior Is **Replace**, Not Deep Merge

Suppose `group_vars/all.yml` defines:

```yaml
---
app_settings:
  port: 8080
  logging:
    level: info
    format: json
```

And `host_vars/web01.yml` has:

```yaml
---
app_settings:
  port: 9090
```

Under Ansible's default `hash_behaviour=replace`, the effective `app_settings` on `web01` is:

```yaml
app_settings:
  port: 9090
```

Both `logging.level` and `logging.format` are not automatically preserved. This is one of the primary reasons keys "disappear" after overriding a single field at the host level.

### Merging Dictionaries Explicitly with `combine`

Instead of letting two sources compete over the same variable name, use distinct names:

```yaml
# group_vars/all.yml
app_settings_defaults:
  port: 8080
  logging:
    level: info
    format: json
```

```yaml
# host_vars/web01.yml
app_settings_overrides:
  port: 9090
  logging:
    level: debug
```

Then build the intended combined result:

```yaml
- name: Merge app settings with overrides winning
  ansible.builtin.set_fact:
    effective_app_settings: >-
      {{
        app_settings_defaults
        | combine(app_settings_overrides | default({}), recursive=True)
      }}

- name: Verify merged result
  ansible.builtin.assert:
    that:
      - effective_app_settings.port == 9090
      - effective_app_settings.logging.level == 'debug'
      - effective_app_settings.logging.format == 'json'
```

Here the merge is **explicit via filter**, not an implicit side effect of variable precedence. `recursive=True` merges nested dictionaries, while list merging behavior must be chosen explicitly via filter parameters. Never enable `hash_behaviour=merge` globally just to fix one configuration case: it affects all roles and makes behavior harder to reproduce.

## 17. Jinja2: Source Variables vs Rendered Values

Consider:

```yaml
app_host: internal.example.test
app_port: 8083
app_url: "https://{{ app_host }}:{{ app_port }}"
```

`app_url` is a Jinja2 expression, not necessarily a permanently frozen string at YAML load time. When a stronger source overrides `app_port` to `8090`, rendering `app_url` **can reflect `8090` where it is evaluated**.

Compare with `set_fact`:

```yaml
- name: Freeze URL at current point
  ansible.builtin.set_fact:
    recorded_url: "https://{{ app_host }}:{{ app_port }}"

- name: Use frozen URL
  ansible.builtin.debug:
    var: recorded_url
```

`set_fact` evaluates and stores the value when the task runs, so `recorded_url` does not automatically update if `app_port` is overridden later. Debugging `app_url` can therefore differ from debugging `recorded_url` if variable context changes after evaluation.

When diagnosing, inspect **both the source variable and dependent expressions**. If a template references `service.port` while the operator edited `app_port`, they may simply be two different variable names—not a precedence issue.

## 18. `hostvars`: Inspecting Another Host Without Confusing Scopes

`hostvars` is a dictionary giving access to host-attached variables:

```yaml
- name: Check app_port of specified host
  ansible.builtin.debug:
    msg: >-
      app_port on web01 =
      {{ hostvars['web01'].app_port | default('unset') }}
```

This is useful when rendering a template across multiple hosts or when a controller task compares two machines. However:

- `hostvars['web01']` reflects variables attached to **web01**, not task-local variables active in a task running on another host.
- If a task on host A calls `set_fact`, it normally attaches to A; inspecting it on host B requires understanding delegation/`delegate_facts`.
- Some facts exist only once gathered, cached, or explicitly set.
- In sequential plays, `hostvars` state can change over execution order.

Do not treat the absence of a play/task var in `hostvars` as proof that the variable **does not exist in task scope**. To verify what a module actually receives, debug directly in that task's scope.

### `inventory_hostname` and `ansible_host` Are Different

If inventory specifies:

```yaml
web01:
  ansible_host: 192.0.2.10
```

`inventory_hostname` is **web01** (the identifier in inventory), while `ansible_host` is the connection address. `host_vars`, `hostvars`, and inventory host conditions normally key off **`inventory_hostname`**, not the IP string in `ansible_host`.

If variables fail to load because someone created `host_vars/192.0.2.10.yml` when the inventory host is named `web01`, fix the host naming alignment rather than tweaking precedence.

## 19. Connection Variables: Cases Requiring Multi-Layer Inspection

Special variables such as `ansible_user`, `ansible_connection`, `ansible_port`, `ansible_python_interpreter`, `ansible_become`, and `ansible_become_user` alter how Ansible connects or escalates privileges.

Example inventory:

```yaml
all:
  children:
    linux:
      hosts:
        app01:
          ansible_host: 192.0.2.20
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_user: deploy_bot
        ansible_become: true
        ansible_become_user: root
```

Playbook:

```yaml
- name: Diagnose connection user
  hosts: linux
  remote_user: operator
  gather_facts: false
  tasks:
    - name: Display expected inventory account
      ansible.builtin.debug:
        msg:
          - "inventory_hostname={{ inventory_hostname }}"
          - "ansible_user={{ ansible_user | default('unset') }}"
          - "become_user={{ ansible_become_user | default('unset') }}"
```

Here `ansible_user: deploy_bot` is a connection variable and can override `remote_user: operator`. Inspect **effective values of connection variables** and connection logs during authentication errors. A `debug` task runs on the controller and **does not prove** SSH to the host works; real verification requires an authorized module/connection probe.

Distinguish `ansible_become_user` from `ansible_user`: one is the **remote login** account, the other is the **post-escalation** account. A task running as the wrong user may stem from `become` or role keywords, not just `ansible_user`.

## 20. Running Through AWX/Controller or CI

In AWX, discrepancies between what an author sees in Git and what runs in execution typically arise from:

- Inventory synced from an external source or at an older state.
- `extra_vars` on the Job Template, Workflow, or inputs from a Survey / Prompt on Launch.
- Host/group variables configured directly in AWX or emitted by an inventory source.
- Playbook code at a **Project revision** differing from the laptop's commit.
- Execution Environment having different Ansible/collection/vars-plugin versions.
- Credentials affecting connections, Vault, or job runtime environment.
- A job launched via API with parameters differing from a manual Launch.

To trace it, record **Job ID**, **Project/SCM revision**, **Inventory ID**, **Job Template**, **Execution Environment**, permitted launch inputs, and the task reading the value. Do not dump all `extra_vars` or full inventory to logs during investigation, as they may contain sensitive data.

**Ansible's `-e` flag differs from AWX UI options, yet shares the same precedence rule:** values passed as extra vars hold very high precedence. If `host_vars` must always govern `app_port`, do not carelessly allow a survey to set `app_port` without clear override policy.

## 21. Six-Step Diagnostic Workflow

```mermaid
flowchart TD
    A["1. Identify host + play + task<br/>and expected value"] --> B["2. Check loaded config and<br/>inventory"]
    B --> C["3. Inspect variable at exact task<br/>with safe debug/assert"]
    C --> D["4. Search same-named definitions<br/>by precedence and scope"]
    D --> E{"5. Stronger source or<br/>runtime override present?"}
    E -->|Yes| F["Fix at right source;<br/>avoid masking with -e"]
    E -->|No| G["Check Jinja, fact cache,<br/>inventory plugin, revision"]
    F --> H["6. Re-run staging and<br/>verify output/health"]
    G --> H
```

### Step 1 — Pin Down the Investigation Target

Record `inventory_hostname`, play/task name, the exact Jinja expression the module uses, and the expected value. If hosts behave differently, pick **one representative host** instead of running across all of production.

### Step 2 — Verify Loaded Environment

```bash
ansible --version
ansible-config dump --only-changed
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-inventory -i inventories/lab/hosts.yml --host web01 --yaml
```

`ansible-config dump --only-changed` shows **modified Ansible settings**, not a variable-origin trace for `app_port`. It is helpful when suspecting `ANSIBLE_CONFIG`, inventory path, vars plugins, hash behaviour, fact cache, interpreter, or connection options.

### Step 3 — Read the Value at the Failing Task

Place a short `debug` right before the suspect task in lab/staging; print only variable name, type, and **non-sensitive** value. For secrets, emit boolean checks or use `assert` without printing values.

### Step 4 — Search for Same-Named Definitions

In your Git repository:

```bash
git grep -n 'app_port' -- .
git grep -n 'set_fact\|include_vars\|vars_files' -- .
git grep -n 'extra_vars\|ansible_user' -- .
```

**Limitation:** `git grep` sees only tracked Git files. It **cannot see** dynamic cloud inventory output, AWX UI variables, pipeline secrets, untracked files, or fact cache. Use these matches as a candidate list, not proof that no other source exists.

### Step 5 — Apply Precedence Rules Carefully

Check in order: `-e`, role/include parameters, runtime `set_fact`/`register`, `include_vars`, role vars, play vars, host vars, group vars, and role defaults. For connection settings, also distinguish config/CLI/keyword/connection vars.

### Step 6 — Fix the Right Source and Verify

Change one clear location, re-inspect inventory, run tests, and confirm the actual module or template receives the expected value. If the value governs a service/port/credential, add an assertion or health check after applying changes rather than trusting debug output alone.

## 22. Security When Diagnosing Variables

Ansible variables often hold sensitive values:

- `ansible_password`, `ansible_become_password`, Vault passwords, or decrypted secrets.
- API tokens, private keys, cloud credentials, database passwords.
- Inventory hostnames/IPs, internal addresses, production endpoints, and secret paths.

**Do not do this in shared pipelines:**

```yaml
- name: Example to avoid in real environments
  ansible.builtin.debug:
    var: hostvars[inventory_hostname]
```

This can print all Ansible variables accessible for the host, including sensitive data. Instead, restrict checks to variable names and non-disclosing assertions:

```yaml
- name: Confirm token is present without printing its value
  ansible.builtin.assert:
    that:
      - service_token is defined
      - service_token is not none
      - (service_token | length) > 0
    fail_msg: "Missing service_token for this task"
  no_log: true
```

`no_log: true` limits Ansible logging for sensitive tasks, yet does not guarantee every callback plugin, external debugger, or monitoring system hides data. For secrets, use Ansible Vault/secret managers with least-privilege access; avoid passing passwords via `-e key=value` because they can leak through shell history, process arguments, or runner logs.

When filing bug reports, record variable name, suspected source, type, host/role/task, job ID, and **redacted values**; never attach raw inventory dumps containing credentials.

## 23. Common Misconceptions and Corrections

| Misconception | Accurate Explanation |
| --- | --- |
| "The definition closest to the task always wins." | Check both precedence and scope; extra vars can outrank `set_fact`. |
| "`ansible-inventory --host` shows every playbook variable." | It shows the processed inventory layer, not task/play/runtime vars. |
| "Just pass `-u` to override `ansible_user`." | Connection variables sit in the variable tier above CLI options. |
| "Putting a value in `role/defaults` locks it for the role." | Defaults have low precedence precisely so users can override them. |
| "`role/vars` has the same precedence as defaults." | Role vars are much stronger and easily cause subtle overrides. |
| "`set_fact` always beats everything." | Extra vars and certain include/role parameters rank higher. |
| "`include_vars` applies automatically because the file is in the repo." | It loads only when the `include_vars` task actually executes. |
| "Two dictionaries at different levels merge keys automatically." | Ansible replaces the entire dictionary by default unless merged explicitly. |
| "`hostvars` always matches the current task's variables." | Host scope differs from task/play/role scope. |
| "`debug.var` needs `{{ }}`." | `var` already evaluates in Jinja2 context; avoid double interpolation. |
| "Passing `--syntax-check` reveals effective values." | Syntax checking does not execute tasks or resolve runtime variables. |
| "`set_fact cacheable` keeps identical precedence across jobs." | Cached facts in later runs sit below active `set_fact` precedence. |
| "Running `-vvv` is a safe way to inspect all variables." | Debug logs can expose secrets; limit scope and use `no_log`. |
| "Two runs of the same Git commit always get identical variables." | Inventory, extra vars, fact cache, EE, and runtime context can still differ. |

## 24. Real-World Case Study: Port Edited Yet Config Uses Old Value

Suppose an operations team has a `web_server` role using a template:

```jinja2
listen {{ app_port }};
```

In `group_vars/production.yml`:

```yaml
---
app_port: 8081
```

Yet the AWX Job Template is launched with an extra var:

```yaml
---
app_port: 9090
```

After merging the PR, the team expects hosts to switch to `8081`, yet the template keeps rendering `9090`.

### Evidence-Based Investigation

1. Identify the AWX Job ID that ran, Project revision, and actual production inventory.
2. Check `ansible-inventory --host` for that environment: without host-var overrides, it may show `8081`.
3. Add an `assert` in staging before the template task to confirm what `app_port` evaluates to without dumping all variables.
4. Inspect extra vars/survey/launch variables passed by AWX to the job; discover `app_port: 9090`.
5. Check precedence: extra vars outrank group vars, so **`9090` is the effective value** at the template task.
6. Fix the **right source**: remove the stale AWX override or adjust survey/launch input policy rather than trying to raise `group_vars` priority.
7. Re-test in staging, check config file and listener/service health, then roll out through approved change procedures.

**Lesson:** `group_vars/production.yml` itself can be completely valid yet ineffective at the task. Always check the orchestration environment (AWX), not just Git.

## 25. Extended Practice

### Exercise A — Predict Values at Each Layer

Given the same variable `app_port`:

| Source | Value |
| --- | --- |
| Role defaults | 8080 |
| `group_vars/all` | 8081 |
| `group_vars/web` | 8082 |
| `host_vars/web01` | 8083 |
| Play vars | 8084 |
| `set_fact` after a task | 8086 |
| `-e` | 8090 |

**Question:** What does `ansible-inventory --host web01` see? What does a task before `set_fact` see? What does a task after `set_fact` see? When `-e` is passed, how do those values change?

**Suggested Answer:** Inventory sees `8083`. The task before `set_fact` sees `8084`, and the task after sees `8086`. When passing `-e '{"app_port": 8090}'`, both tasks use `8090`; whether the inventory dump includes extra vars depends on whether extra vars were passed to `ansible-inventory`.

### Exercise B — Sibling Groups

`web01` belongs to two sibling groups `a_web` and `z_ops` at the same level, both setting different `service_mode` values, with no host vars or play vars.

**Question:** Which source wins by default? If `a_web` gets a higher `ansible_group_priority`, how does the result change?

**Suggested Answer:** With equal priorities, the group loaded later alphabetically usually wins (`z_ops`). If `a_web` has a higher priority set properly in the inventory source, it loads later and wins. Refactor variable layout to avoid collisions where possible.

### Exercise C — Dictionary Loses Keys

`all` sets `logging.level=info` and `logging.format=json`; a host sets only `logging.level=debug` under the same dictionary. After merging, `logging.format` disappears.

**Question:** Why, and how do you fix it?

**Suggested Answer:** Default `hash_behaviour=replace` causes the host dictionary to replace the whole object. Use separate defaults/overrides variables with `combine(recursive=True)` when deep merging is truly needed, or declare the full intended structure per host.

### Exercise D — Wrong Connection User

CLI passes `-u operator`, playbook sets `remote_user: operator`, and inventory sets `ansible_user: deploy_bot`. SSH logs in as `deploy_bot`.

**Question:** Is this an SSH bug or precedence?

**Suggested Answer:** First, precedence: `ansible_user` is a connection variable outranking the corresponding CLI option and keyword. Verify inventory and extra var sources before touching SSH config; adjust credentials/connection vars per policy.

### Exercise E — Fact Cache Retains Old Value

A prior run used `set_fact: cacheable: true`; a later run removes the `set_fact` task yet an old value keeps appearing.

**Question:** How do you investigate?

**Suggested Answer:** Inspect fact cache configuration, inventory host keying, cache TTL, `gather_facts`, and higher-precedence sources; identify where the variable is loaded before clearing the cache if authorized.

## 26. Checklist Before Closing an Incident

- [ ] Identified affected host, group, play, task, and variable name.
- [ ] Recorded execution runtime (control machine/EE, `ansible-core`, and config file).
- [ ] Checked exact inventory sources and ran `ansible-inventory --host` for the specific host.
- [ ] Inspected the variable inside **the scope of the task actually using it**, not only the inventory dump.
- [ ] Found all same-named definitions across role defaults, `group_vars`, `host_vars`, play vars, and role vars.
- [ ] Checked `include_vars`, `vars_files`, `set_fact`, `register`, and role/include parameters.
- [ ] Checked `-e`, AWX survey/launch vars, CI inputs, and dynamic inventory plugins.
- [ ] For connection variables, distinguished config/CLI/keyword/`ansible_*` variables.
- [ ] For dictionaries, checked replace vs merge; for Jinja, checked evaluation timing.
- [ ] Checked fact cache, namespaces/`hostvars`, group ordering, and per-host overrides.
- [ ] Never logged secrets, tokens, passwords, private keys, or full inventory dumps.
- [ ] Fixed at the **right owning source** instead of masking with extra vars.
- [ ] Re-tested in lab/staging and verified the module/template/application actually received the expected value.
- [ ] Recorded PR/Job ID/commit SHA or sufficient evidence for others to reproduce and audit.

## Key Takeaways

- **Effective values depend on precedence, scope, host, and task execution timing.**
- **`ansible-inventory --host` shows the inventory layer**; `debug` and `assert` at the task show the active playbook value.
- **Role defaults are easy to override**, role vars are strong, runtime `set_fact`/`register` beat many sources, and **extra vars usually win last**.
- **`ansible_user` differs from `remote_user` and `-u`**: connection variables follow variable-tier precedence.
- **Ansible replaces dictionaries on override by default** rather than deep merging keys; `combine` enables intentional merges.
- **Trace the source, not just the value**: inventory, Git, dynamic variables, AWX/CI, and fact caches can all define the same name.
- **Diagnose safely**: never debug secrets or full `hostvars`; use assertions, redact data, and test on lab/staging hosts first.

### References

- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): distinguishing configuration, CLI, playbook keywords, variables, and extra vars.
- [Ansible — Using variables: variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): detailed precedence table, variable scopes, and Jinja2 usage.
- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): group/host merging, inventory source order, and `ansible_group_priority`.
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): `--graph`, `--host`, `--list`, `--playbook-dir`, and limits of `--export`.
- [Ansible — ansible.builtin.debug](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/debug_module.html): `var`, `msg`, and verbosity.
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): validating runtime conditions.
- [Ansible — ansible.builtin.set_fact](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/set_fact_module.html): host-level values, fact cache, and `cacheable`.
- [Ansible — ansible.builtin.include_vars](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_vars_module.html): runtime file loading and `name` namespacing.
- [Ansible — ansible.builtin.combine](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/combine_filter.html): merging dictionaries and `recursive=True`.
- [Ansible — Variable precedence in reusable roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html): defaults, vars, role parameters, and role loading.
