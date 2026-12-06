# Declaring Variables in Plays, Tasks, and Variable Files

## Lesson Objectives

Ansible automates infrastructure configuration across multiple machines using inventory, playbooks, modules, and Jinja2. In practice, the same playbook may deploy an application across `dev`, `staging`, and `production` environments; web servers and database servers also have different ports, software packages, paths, and connection permissions. **Variables** allow you to separate those changing values from task logic so playbooks remain readable and reusable.

This lesson belongs to the **Variables** chapter and focuses on how to **declare variables in plays, in tasks, and in separate YAML files**. Related mechanisms such as inventory vars, `include_vars`, `register`, `set_fact`, and `--extra-vars` are introduced so you know how to choose the right place for variables, avoid name collisions, and predict the effective value when Ansible executes.

Upon completing this lesson, you will be able to:

- Write `vars:` correctly at the play and task levels, and use Jinja2 to reference values.
- Separate variables into `vars_files:` and organize `group_vars/` and `host_vars/` by environment or host.
- Use basic YAML data types, lists, and dictionaries for their intended purposes.
- Distinguish variables scoped to a single task from host-scoped variables and variables passed from the command line.
- Validate data before configuring multiple machines, and handle missing variables or unexpected overrides.

## 1. Where Do Variables Appear in a Playbook?

In Ansible, **variables are named data** that playbooks, templates, or modules can use. For example, a group of application servers might need the same `app_name` configuration but different listening ports depending on the environment.

Conceptual diagram:

```text
Inventory / group_vars / host_vars
                 │
        ┌────────┴─────────┐
        │                  │
  vars_files and play   Control variables
        vars            from --extra-vars
        │                  │
        └────────┬─────────┘
                 │
          Ansible determines
         the effective value
                 │
        ┌────────┴────────┐
        │                 │
  task vars (if any)   Jinja2 / module
        │                 │
        └────────┬────────┘
                 │
    Task uses the value
    on the selected host
```

This diagram illustrates the sources and usage steps of variables; it is **not Ansible's full precedence order**. The exact order depends on where a variable is declared, the variable type, and precedence rules.

| Declaration Location | Syntax | Typical Scope | When to Use |
| --- | --- | --- | --- |
| Play | `vars:` at the same level as `hosts:`, `tasks:` | Tasks within the play | Shared values for a single deployment run |
| Task | `vars:` inside a task | That task only | Temporary values or configuration specific to a single task |
| Play variable files | `vars_files:` | The play loading the files | Separating long configuration from the playbook |
| Inventory | Variables on a host or group | Host/group | Values specific to a machine or machine role |
| `group_vars/`, `host_vars/` | YAML files alongside inventory/playbook | Corresponding group or host | Multi-environment, multi-host configuration |
| `include_vars` | Task loading a YAML file at runtime | Variables attached to the current host | Conditional or context-driven loading |
| `set_fact`, `register` | Task result | Host at execution time | Computed values or returned module data |
| CLI extra vars | `-e` / `--extra-vars` | Playbook execution run | Input parameters that intentionally override other sources |

**Distinction from the start:** `vars:` stores data, whereas `tasks:` contains execution steps. Variables such as `ansible_user` or `ansible_connection` can control how Ansible connects; they are still **variables** and participate in variable precedence rules, even though their names relate directly to Ansible behavior.

## 2. Declaring Play-Level Variables with `vars:`

A play describes a target host group and the tasks that run on that group. The `vars:` block is placed at the **play level**, at the same indentation level as `hosts:` and `tasks:`; each variable is declared as a `name: value` pair.

Example file `01-play-vars.yml` that runs safely on the control node:

```yaml
---
- name: Test play-level variables
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    app_name: order-api
    app_port: 8080
    deployment_env: staging
    service_enabled: true

  tasks:
    - name: Display shared configuration
      ansible.builtin.debug:
        msg: >-
          {{ app_name }} runs in {{ deployment_env }} environment
          on port {{ app_port }},
          enabled={{ service_enabled }}

    - name: Validate configuration types and values
      ansible.builtin.assert:
        that:
          - app_port | int > 0
          - service_enabled | bool
        fail_msg: Invalid play configuration
```

Run on a control node with Ansible installed:

```bash
ansible-playbook 01-play-vars.yml --syntax-check
ansible-playbook 01-play-vars.yml
```

You do not need an SSH server because the play targets `localhost` with a local connection. The `ansible.builtin.debug` and `ansible.builtin.assert` modules let you inspect and validate variables without modifying system configuration.

From the example above:

- `app_name`, `app_port`, `deployment_env`, and `service_enabled` can be referenced by **both tasks** in the play.
- The value `8080` is parsed by YAML as an integer; `true` is a boolean, distinct from the string `"true"`.
- If another play appears in the same file, variables defined solely under the first play's `vars:` **do not automatically become variables in the subsequent play**.

### Referencing with Jinja2

Ansible uses Jinja2 expressions to insert and transform values:

```yaml
vars:
  app_name: order-api
  deployment_env: staging

tasks:
  - name: Print service name
    ansible.builtin.debug:
      msg: "{{ app_name }}-{{ deployment_env }}"
```

The displayed output is `order-api-staging`. When a YAML value **starts with** a `{{ ... }}` expression, wrap the entire value in double quotes so YAML can parse it validly, such as `msg: "{{ app_name }}"`.

In the `msg` field and template configurations, Jinja2 evaluates variables at the time the task uses them; you do not need to duplicate configurations per host when each host already has its corresponding hostvars values.

## 3. Declaring Variables for a Single Task

A variable placed under a **task's** `vars:` takes effect within that task's execution context and can override a same-named play-level variable for that task alone.

Example `02-task-vars.yml`:

```yaml
---
- name: Compare play vars and task vars
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    release_channel: stable
    app_port: 8080

  tasks:
    - name: Values before override
      ansible.builtin.debug:
        msg: "channel={{ release_channel }}, port={{ app_port }}"

    - name: Select canary channel for this task only
      ansible.builtin.debug:
        msg: "channel={{ release_channel }}, port={{ app_port }}"
      vars:
        release_channel: canary
        app_port: 9090

    - name: Values after canary task
      ansible.builtin.debug:
        msg: "channel={{ release_channel }}, port={{ app_port }}"
```

Run:

```bash
ansible-playbook 02-task-vars.yml
```

Expected output in order:

| Task | `release_channel` | `app_port` |
| --- | --- | --- |
| Before override | `stable` | `8080` |
| Task with its own `vars:` | `canary` | `9090` |
| After task with its own `vars:` | `stable` | `8080` |

This illustrates **scope**. Task vars are appropriate when a single task needs a different setting, or when a setting is strictly local and should not affect other tasks.

You can attach `vars:` to a `block:` so multiple tasks in the block share values. When splitting logic into several tasks that use the same data, a block or play-level variable is usually easier to read than repeating the same values multiple times.

**Precedence note:** task vars generally have higher precedence than play vars, but they are not the highest source. For example, variables passed via `-e` can override both; values created by `set_fact` or `include_vars` also have their own precedence rules.

## 4. Separating Variables from Playbooks with `vars_files:`

When a play uses many configuration variables, keeping them all under `vars:` makes the playbook long and hard to reuse. `vars_files:` lets you declare a list of **YAML files containing variables** to load for the play.

Suppose the project structure is:

```text
ansible-lab/
├── deploy.yml
└── vars/
    ├── common.yml
    └── staging.yml
```

Contents of `vars/common.yml`:

```yaml
---
app_name: order-api
app_user: appsvc
config_dir: /etc/order-api
health_path: /health
```

Contents of `vars/staging.yml`:

```yaml
---
deployment_env: staging
app_port: 8080
log_level: info
```

Contents of `deploy.yml`:

```yaml
---
- name: Load variables from YAML files
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars_files:
    - vars/common.yml
    - vars/staging.yml

  tasks:
    - name: View configuration after loading
      ansible.builtin.debug:
        msg:
          - "App: {{ app_name }}"
          - "Environment: {{ deployment_env }}"
          - "Port: {{ app_port }}"
          - "Config: {{ config_dir }}/app.yml"
```

Run from the `ansible-lab/` directory:

```bash
ansible-playbook deploy.yml --syntax-check
ansible-playbook deploy.yml
```

Files used with `vars_files` should contain a **mapping** of variable names → values (not a list of tasks). Relative paths in the example are resolved by Ansible in the playbook's context, allowing the codebase to be moved to a CI environment with the same directory structure.

When using multiple files, avoid declaring duplicate keys. If two files in `vars_files` define the same variable, load order and resolution rules determine which value is chosen; code reviews are much easier when each variable has **one intentional definition site**.

### How Does `vars:` Differ from `vars_files:`?

| `vars:` | `vars_files:` |
| --- | --- |
| Directly defines a mapping inside the play | Lists paths to mapping files |
| Good for a few values tightly coupled to the play | Good for long configurations or environment-specific variable sets |
| Values are immediately visible next to tasks | Easy to share configuration sets across multiple plays |
| When colliding with `vars_files`, usually lower precedence than `vars_files` | Has its own precedence level, not simply determined by line order in YAML |

In the default precedence order documented by Ansible, **play `vars_files`** is higher than **play `vars`**. Therefore, do not expect placing `vars: app_port: 9090` in the play to override `app_port: 8080` from a file listed in `vars_files:`. If you intentionally need a different value, choose the appropriate source and verify the actual result.

## 5. YAML Data Structures in Variables

A variable value can be a string, number, boolean, list, or dictionary. Using the right structure makes field access in Jinja2 clear and makes it easy to add variables over time.

Example:

```yaml
---
app_name: order-api
app_port: 8080
service_enabled: true
retry_count: 3

allowed_ports:
  - 8080
  - 8443

app:
  name: order-api
  port: 8080
  runtime:
    user: appsvc
    group: appsvc

environment:
  name: staging
  logging:
    level: info
```

When using them:

```yaml
tasks:
  - name: Read structured values
    ansible.builtin.debug:
      msg:
        - "Application: {{ app.name }}"
        - "Port: {{ app.port }}"
        - "Run as: {{ app.runtime.user }}"
        - "First allowed port: {{ allowed_ports[0] }}"
        - "Log level: {{ environment['logging']['level'] }}"
```

Note that the *tasks* snippet above must be placed inside a suitable play that loads those variables. For dictionaries, you can use `app.name`, but bracket notation such as `app['name']` is safer when a key collides with a Python attribute or method name, such as `items` or `keys`.

**Data type notes:**

- Strings containing `:` followed by whitespace or special YAML characters should be quoted.
- Unquoted `true`/`false` values are normally parsed by YAML as booleans; `"true"` and `"false"` are strings.
- Ports, retry counts, or worker limits should be kept as numbers rather than strings if a module expects an integer.
- If you want a null value, use `null` per YAML syntax. Do not confuse `null` with the string `"null"`.
- Variable names should be readable and consistent, such as `app_port` or `app_user`; avoid starting names with invalid characters or using Ansible's special variable names.

Modules may coerce values when receiving parameters, but you should not rely on implicit coercion. When performing calculations in Jinja2, use explicit filters such as `| int`, `| bool`, or `| default(...)`.

## 6. Configuring per Host Group with `group_vars` and `host_vars`

When managing multiple hosts and environments, putting every variable into `vars_files` for each play can mix host-specific information into deployment logic. Ansible supports special directories:

- `group_vars/`: variables for inventory groups, such as `web`, `database`, `staging`.
- `host_vars/`: variables for specific hosts, such as `web01`.
- `group_vars/all.yml`: variables common to all hosts when discovered by the loader along the expected path.

An illustrative structure:

```text
ansible-lab/
├── inventory.ini
├── site.yml
├── group_vars/
│   ├── all.yml
│   └── web.yml
└── host_vars/
    └── web01.yml
```

File `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

File `group_vars/all.yml`:

```yaml
---
deployment_env: staging
app_name: order-api
```

File `group_vars/web.yml`:

```yaml
---
app_port: 8080
app_user: appsvc
```

File `host_vars/web01.yml`:

```yaml
---
app_port: 8081
```

With this structure, `web01` has `app_port: 8081`, while `web02` has `app_port: 8080` assuming no higher-precedence variable source exists. Both have `app_name: order-api` and `deployment_env: staging`.

Inventory inspection commands:

```bash
ansible-inventory -i inventory.ini --host web01
ansible-inventory -i inventory.ini --host web02
ansible-inventory -i inventory.ini --graph
```

These commands only read inventory data and loaded host/group variables; **they do not show play-level or task-level variables**, because the playbook has not been executed. They are useful for catching misspelled group or host names and checking hostvars values before running.

The `group_vars` and `host_vars` directories can be loaded relative to the **inventory source** or the playbook directory depending on loader rules; standardize the layout across your team and CI. When a host belongs to multiple groups that declare the same variable, group precedence, parent/child relationships, and merge rules determine the effective value. Avoid such conflicts unless there is a clear reason.

## 7. Loading Variables at Runtime with `ansible.builtin.include_vars`

`vars_files` is declared at the play level. If you need to load a file **inside a task**—for instance, selecting configuration by environment or checking a condition before loading—you can use the `ansible.builtin.include_vars` module/action.

For example, `vars/region-apac.yml`:

```yaml
---
region_code: ap-southeast-1
ntp_server: time.example.net
```

Task:

```yaml
tasks:
  - name: Load APAC configuration into its own namespace
    ansible.builtin.include_vars:
      file: vars/region-apac.yml
      name: region_config

  - name: Display loaded configuration
    ansible.builtin.debug:
      msg: >-
        Region={{ region_config.region_code }},
        NTP={{ region_config.ntp_server }}
```

Using `name: region_config` places the file's keys inside a dictionary, helping avoid overwriting global variables like `ntp_server`. If you omit `name`, the keys are loaded directly as host variables in the Ansible context.

This example can be placed inside a play with `hosts: localhost`, `connection: local`, `gather_facts: false` to test locally without remote servers.

**Further distinction between related mechanisms:**

| Mechanism | When Value Is Created | Scope / Characteristics |
| --- | --- | --- |
| `vars_files` | Play loads the variable file | Data applies within the play |
| `include_vars` | Task runs and loads the file | Variables attached to the host; usable in subsequent tasks/plays in the same run |
| `register` | Task receives execution result | Result variable attached to the host, often including `stdout`, `rc`, `changed`, etc. depending on the module |
| `set_fact` | Task computes or assigns values | Creates host-attached variables; has high precedence during the run and its own caching mechanism |

`set_fact` is suitable for values computed during execution. It does not replace storing **reviewable source configuration** in YAML. Do not use `set_fact` to make the system depend on an implicit, hard-to-follow chain of tasks.

## 8. Scope and Precedence When Variable Names Collide

Ansible does not simply pick the last value appearing across the entire project. Variable sources have **variable precedence**; a value with the same name from a higher-precedence source can override a value from a lower-precedence source.

For the locations covered in this lesson, the following simplified diagram is helpful to read from *lower precedence* to *higher precedence* under default settings:

```text
Inventory group_vars
      ↓
Inventory host_vars
      ↓
Play vars
      ↓
Play vars_files
      ↓
Task vars
      ↓
include_vars / set_fact (specific rules)
      ↓
CLI extra vars (-e)
```

This is a **simplified diagram**, not the full precedence table: Ansible also has role defaults, role vars, play `vars_prompt`, block vars, cached facts, include parameters, and many other sources. Exact ordering among `include_vars`, `set_fact`, `register`, and role parameters should be checked in the official documentation when real conflicts arise.

For example, if inventory host `web01` defines `app_port: 8081` and the play also has `vars: app_port: 9000`, play vars usually beat host vars. If the same play also has `vars_files` declaring `app_port: 9100`, `vars_files` beats play vars under the default order. If a task has `vars: app_port: 9200`, that task sees `9200` unless an even higher-precedence source is present.

### Passing Runtime Parameters with `--extra-vars`

Ansible supports `-e`/`--extra-vars` so operators can supply new variables or intentionally override configuration:

```bash
# CLI key=value values are interpreted as strings
ansible-playbook 01-play-vars.yml -e "deployment_env=dev"

# Use a JSON object when numeric or boolean types are needed
ansible-playbook 01-play-vars.yml -e '{"app_port": 9090, "service_enabled": false}'
```

**Note:** `-e key=value` typically produces **string** values; for numbers, booleans, or nested structures, use JSON/YAML syntax or a variable file to preserve explicit types. For example, `-e @overrides.yml` requires a separate file containing a variable mapping.

Because `-e` has very high precedence, it is well suited for pipeline-controlled parameters, but it can also unintentionally override reviewed configuration. Do not use it to pass passwords on the command line where they can be recorded in shell history or appear in logs. Variables containing secrets must be managed with Ansible Vault or an appropriate secret manager.

### Different Scopes and Lifecycles

| Variable Type | Where Is It Active? | Does It Persist by Default in Another Play? |
| --- | --- | --- |
| Play vars / task vars | The play or task that declares them | No |
| Inventory vars | The loaded host/group | Yes, when the host is targeted in the same run |
| `include_vars`, `set_fact`, `register` | The host associated with the executed task | Usually yes, within the same run, after the task creates the value |
| `--extra-vars` | The playbook execution run | Yes, within the scope of that run |

Values created inside a task exist only after the task executes on the corresponding host; if a task is skipped by `when`, or a result is not produced due to an error, accessing the variable may require handling missing values. Do not assume a `register` variable always has the same fields across succeeded, failed, and skipped tasks.

## 9. Validating Variables Safely with Jinja2 and the `assert` Task

Input variables provided by inventory, operators, or CI should be validated before Ansible changes configuration. Example:

```yaml
---
- name: Validate application configuration variables
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    app_name: order-api
    app_port: 8080
    deployment_env: staging
    allowed_environments:
      - dev
      - staging
      - production

  tasks:
    - name: Confirm variables are complete and valid
      ansible.builtin.assert:
        that:
          - app_name is defined
          - app_name | length > 0
          - app_port | int >= 1
          - app_port | int <= 65535
          - deployment_env in allowed_environments

    - name: Print non-secret configuration
      ansible.builtin.debug:
        msg: >-
          {{ app_name }} in {{ deployment_env }}
          will listen on port {{ app_port }}

    - name: Use a default value when an optional variable is missing
      ansible.builtin.debug:
        msg: "{{ log_level | default('info') }}"
```

Save as `validate.yml` and run:

```bash
ansible-playbook validate.yml --syntax-check
ansible-playbook validate.yml
```

The `assert` task fails early if the configuration does not satisfy the conditions. With `-e '{"app_port": 70000}'`, the port range check is violated; that is an input error to fix before deploying. The `default('info')` filter provides a value when `log_level` is undefined; if the variable is empty or false, behavior can differ, so check business requirements explicitly.

Do not print sensitive data with `debug`. When a task uses passwords, tokens, or secrets, protect the source data and consider `no_log: true` for the appropriate tasks. `no_log` reduces exposure in Ansible logs, but it does not encrypt secrets stored in files.

## 10. Comprehensive Practice: Using One Playbook Across Multiple Environments

**Scenario:** an operations team deploys an application to a Linux cluster. Each environment has different ports, log levels, and host groups; the playbook structure should be reusable without duplicating tasks.

Recommended layout:

```text
ansible-project/
├── inventory/
│   ├── staging.ini
│   └── production.ini
├── group_vars/
│   └── all.yml
├── vars/
│   ├── staging.yml
│   └── production.yml
└── site.yml
```

Example `vars/staging.yml`:

```yaml
---
deployment_env: staging
app_port: 8080
log_level: debug
```

Example `vars/production.yml`:

```yaml
---
deployment_env: production
app_port: 8088
log_level: warning
```

Create two sample inventories. File `inventory/staging.ini`:

```ini
[app]
staging-web01 ansible_host=192.0.2.11 ansible_user=deploy
```

File `inventory/production.ini`:

```ini
[app]
prod-web01 ansible_host=192.0.2.21 ansible_user=deploy
```

The `192.0.2.x` addresses belong to the documentation IP range and are for illustration only. The `assert` and `debug` tasks in the example below do not open SSH connections or modify hosts. To add real configuration modules, you must replace them with addresses of authorized managed hosts and verify connectivity permissions.

File `site.yml` below demonstrates loading variables based on a predefined input value:

```yaml
---
- name: Validate configuration by environment
  hosts: all
  gather_facts: false

  vars:
    target_env: staging

  vars_files:
    - "vars/{{ target_env }}.yml"

  tasks:
    - name: Confirm valid environment
      ansible.builtin.assert:
        that:
          - deployment_env == target_env
          - app_port | int >= 1
          - app_port | int <= 65535

    - name: Print configuration to apply
      ansible.builtin.debug:
        msg: >-
          Host={{ inventory_hostname }},
          Environment={{ deployment_env }},
          Port={{ app_port }},
          Log={{ log_level }}
```

With inventories specifying the host list and groups, you can inspect them beforehand:

```bash
ansible-inventory -i inventory/staging.ini --graph
ansible-playbook -i inventory/staging.ini site.yml --syntax-check
ansible-playbook -i inventory/staging.ini site.yml --list-hosts

# Production dry check: the operator must select the right inventory
ansible-playbook -i inventory/production.ini site.yml -e "target_env=production" --list-hosts
```

**Do not automatically run production changes just because `target_env` has the value `production`.** An environment name inside a variable does not constrain which machines are targeted; the **inventory and host pattern** determine the host set. Verify both to avoid applying production settings to staging hosts or vice versa.

The `site.yml` file only validates and prints data; it does not modify target machines yet. In a real deployment playbook, tasks that change configuration should use appropriate modules such as `ansible.builtin.template`, `ansible.builtin.package`, and `ansible.builtin.service`; evaluate `--check --diff` where modules support it and narrow scope with `--limit` before expanding.

**Self-check exercises:**

1. Modify `02-task-vars.yml` so only the second task uses `app_port: 7070`. Observe whether the third task continues to see the play value.
2. Move `app_name` and `app_port` into two files under `vars/`, load them via `vars_files`, and prove the values are read properly.
3. Create `group_vars/web.yml` and `host_vars/web01.yml`, then inspect with `ansible-inventory --host web01` and `--host web02`.
4. Pass `-e '{"app_port": 9091}'` into the check and explain why this value can override play/task vars.
5. Explain the risk if a variable named `app_port` appears across play, `vars_files`, `group_vars`, and extra vars without a clear convention.
6. When working with API tokens or connection passwords, propose how to store them with Vault/a secret manager and how to avoid exposing data during debugging.

**Completion criteria:** you can declare variables properly at play and task levels, use structured variable files, explain basic scope and precedence, use Jinja2 safely, and verify variables and host lists before running a playbook across multiple machines.

## 11. Common Errors and Troubleshooting

| Symptom | Common Cause | Check / Resolution |
| --- | --- | --- |
| `'app_name' is undefined` | Misspelled variable name, file not loaded, earlier task did not create the variable | Verify key name and scope; use `is defined` before access if the variable may be absent |
| File not found in `vars_files` | Wrong path or file not in the expected directory | Check path relative to the playbook and spelling; keep directory layout consistent |
| Task variable printed in a later task shows the play value | Task-level `vars:` applies only to that task | Move the value to the play level or intentionally use a host-scoped mechanism |
| Value overridden unexpectedly | Duplicate keys in `group_vars`, `host_vars`, `vars_files`, `-e` | Inspect all sources and precedence; reduce the number of places defining one variable |
| `8080` and `"8080"` produce different results | Integer and string types differ | Use proper YAML types, inspect with `type_debug`, and apply `int` when computing |
| YAML parse error around `{{ var }}` | Unquoted Jinja2 expression at the start of a value | Use `msg: "{{ var }}"` instead of `msg: {{ var }}` |
| YAML file contains a list of tasks inside `vars_files` | A variable file must be a name → value mapping | Move tasks into a playbook or role tasks file |
| `ansible-inventory --host` does not show play vars | That command inspects inventory without running the playbook | Use `debug`/`assert` inside the playbook to verify play vars |
| Debug prints passwords or tokens | Logs and configuration contain secrets | Do not print secrets; use Vault/secret manager and `no_log: true` on appropriate tasks |
| Right environment variables run on the wrong target machines | Host pattern or inventory does not match the environment | Check `--list-hosts`, `--limit`, inventory, and merged results before running |

When facing a hard-to-analyze conflict, start with one variable, one host, and one play. Inspect inventory data first, then print **non-sensitive values** right in the task context where the variable is consumed. This clarifies where data is loaded and takes effect without guessing from YAML line order.

## References

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): declaring variables, scope, structure, and variable precedence.
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): relationship among configuration, CLI options, keywords, and variables.
- [Ansible — Organizing host and group variables](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): loading variables from inventory, `group_vars`, and `host_vars`.
- [Ansible — include_vars module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_vars_module.html): dynamically loading variables from files and setting namespaces.
- [Ansible — Templating (Jinja2)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_templating.html): expressions and filters in templates.
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): encrypting sensitive data in a project.
