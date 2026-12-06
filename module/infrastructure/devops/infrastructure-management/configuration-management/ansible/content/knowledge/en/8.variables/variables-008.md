# Distinguishing Role Defaults and Role Vars in Ansible

## 1. Two Variable Files in the Same Role with Different Purposes

Ansible lets you package tasks, handlers, templates, files, and variables into a **role** to reuse infrastructure configuration. A role can contain two very similar-looking files:

- `roles/<role_name>/defaults/main.yml`: declares **default values**, designed for role consumers to override when needed.
- `roles/<role_name>/vars/main.yml`: declares **higher-precedence role variables**, suited for implementation values the role author wants more tightly controlled.

Both files contain YAML mapping variable names to values; the biggest difference lies in **variable precedence**. When two sources declare the same variable name, the value in `vars/main.yml` normally beats `defaults/main.yml`. However, variables in `vars/main.yml` are **not immutable**: higher-precedence sources can still override them.

For example, an Nginx configuration role may let consumers choose the listening port via `web_listen_port` in `defaults/main.yml`. If the author instead declares `web_listen_port` in `vars/main.yml`, values from `group_vars` or `host_vars` will normally fail to override it as expected.

When managing many machines with Ansible, this is why you must separate **configuration parameters allowed to vary by environment** from **internal values managed by the role**.

| Criterion | `defaults/main.yml` | `vars/main.yml` |
|---|---|---|
| Primary purpose | Supply easily customizable default values | Supply internal values or values rarely meant for user override |
| Precedence | Lowest among regular Ansible variable sources | Higher than inventory vars and play vars in typical precedence |
| Overridden by `group_vars` / `host_vars` | Yes, when sharing the same variable name | Normally no |
| Overridden by play vars | Yes | Normally no |
| Overridden by role parameters or `-e` | Yes | Possible |
| Appropriate examples | Service ports, configurable paths, feature flags | Fixed package lookup tables, intermediate values defined by the role |
| Auto-loaded file | `defaults/main.yml` when the role runs | `vars/main.yml` when the role runs |

**Key point:** `vars` in the directory path `roles/.../vars/` is not the same as the `vars:` keyword at the play or task level. They both create Ansible variables, but belong to **different precedence sources**.

## 2. Role Structure and How Ansible Loads Variables

A role named `web_config` can be organized as follows:

~~~text
roles/
└── web_config/
    ├── defaults/
    │   └── main.yml
    ├── vars/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    ├── handlers/
    │   └── main.yml
    └── templates/
        └── site.conf.j2
~~~

Roles use `defaults/main.yml` and `vars/main.yml` by convention. Once loaded, those variables can be referenced in the role's tasks and Jinja2 templates. Whether the role is invoked via `roles:`, `import_role`, or `include_role` also affects **when and how broadly variables are exposed** to tasks outside the role; that aspect is examined later.

Example of values **intended to be customizable**:

~~~yaml
# roles/web_config/defaults/main.yml
web_listen_port: 80
web_service_enabled: true
web_channel: default
~~~

Example of values **actively controlled by the role**:

~~~yaml
# roles/web_config/vars/main.yml
web_package_name: nginx
web_channel: stable
~~~

For `web_channel`, both files declare the same variable. When the role uses this variable without a source outranking `role vars`, the effective value is **`stable`**, not `default`.

This overlap is intentional here to illustrate precedence. In real roles, defining the same variable in both `defaults` and `vars` confuses consumers; decide clearly which variables are customizable to avoid duplicate declarations.

## 3. Precedence: Role Defaults Are Low, Role Vars Are High (Not Highest)

Ansible has many variable sources with distinct precedence rules. The table below selects **only the sources relevant to this lesson**, ordered from lowest to highest in typical scenarios:

| Variable Source | Example | Relative to Role Defaults and Role Vars |
|---|---|---|
| **Role defaults** | `roles/web_config/defaults/main.yml` | Very low level; easily overridden |
| Inventory group vars | `group_vars/web.yml` | Beats role defaults, usually loses to role vars |
| Inventory host vars | `host_vars/web01.yml` | Beats role defaults, usually loses to role vars |
| Play vars / vars files | `vars:` or `vars_files:` in a play | Beats role defaults, usually loses to role vars |
| **Role vars** | `roles/web_config/vars/main.yml` | Higher than the inventory and play sources above |
| Block/task vars and some runtime variables | `vars:` on a task, `set_fact`, `include_vars` | Can be higher than role vars, depending on exact source |
| Role parameters | Variables passed when invoking the role | High precedence; can override role vars |
| Extra vars | `ansible-playbook ... -e ...` | Highest among regular variable sources |

~~~mermaid
flowchart BT
    D["Role defaults<br/>defaults/main.yml"] --> I["Inventory group_vars / host_vars"]
    I --> P["Play vars / vars_files"]
    P --> V["Role vars<br/>vars/main.yml"]
    V --> T["Task vars, some runtime vars"]
    T --> R["Role parameters"]
    R --> E["Extra vars: -e"]
~~~

This diagram shows the general precedence direction for **the same variable** in their respective contexts, not the entire precedence list. Some sources such as facts, registered variables, include parameters, and role dependency variables follow specific ordering; in complex cases, check precedence rules for your running Ansible version.

Do not confuse two principles:

1. **Precedence** answers: when multiple values are available for the same variable name, which source's value is selected?
2. **Scope and availability timing** answer: does the variable exist at the play/task being evaluated yet?

A high-precedence variable that is not in scope for the current task plays no part in resolving that task's value. In particular, do not assume every role variable stays strictly inside the role, because invocation method and variable exposure settings can make them visible to other tasks.

### Do Not Confuse with Configuration and CLI Flag Precedence

`ansible.cfg`, `ANSIBLE_*` environment variables, and flags like `-u` or `-f` are **configuration or CLI control sources**. By contrast, `role defaults` and `role vars` belong to **Ansible's variable system**. Some special variables, such as `ansible_user`, also control connections and can outrank the `-u` flag.

Meanwhile, `-e` appears on the command line yet actually **supplies extra vars**, so it must not be lumped casually with ordinary CLI flags.

## 4. Full Practice: Observing Which Variable Wins on Localhost

This lab runs the `debug` module on the control node, requiring no SSH to real machines or Nginx installation. Learners only need an environment with Ansible and permission to create YAML files in a practice directory.

### 4.1. Directory Structure

~~~text
ansible-role-demo/
├── inventory.yml
├── site.yml
├── group_vars/
│   └── all.yml
└── roles/
    └── web_config/
        ├── defaults/
        │   └── main.yml
        ├── vars/
        │   └── main.yml
        └── tasks/
            └── main.yml
~~~

Files `group_vars/all.yml` and `roles/web_config/...` follow convention so Ansible loads variables and roles automatically from the project layout.

### 4.2. Local Inventory

~~~yaml
# inventory.yml
all:
  hosts:
    localhost:
      ansible_connection: local
~~~

`ansible_connection: local` instructs Ansible to execute on the control node without opening SSH connections to external hosts.

### 4.3. Role Defaults: Variables Meant to Be Overridable

~~~yaml
# roles/web_config/defaults/main.yml
web_listen_port: 80
web_channel: default
web_service_enabled: true
~~~

These values act as fallbacks: if the role caller supplies no higher-precedence value, the role uses port 80, channel `default`, and service enabled.

### 4.4. Role Vars: Higher-Precedence Variables

~~~yaml
# roles/web_config/vars/main.yml
web_package_name: nginx
web_channel: stable
~~~

`web_package_name` appears only in role vars. `web_channel` intentionally collides with the variable in role defaults to illustrate a conflict.

### 4.5. Variables for the `all` Group

~~~yaml
# group_vars/all.yml
web_listen_port: 8080
web_channel: staging
~~~

Because `localhost` belongs to group `all`, both variables apply to the host. They outrank role defaults, though not role vars.

### 4.6. Playbook Declaring Play Vars and Calling the Role

~~~yaml
# site.yml
---
- name: Check variable precedence in role
  hosts: localhost
  gather_facts: false
  vars:
    web_listen_port: 9090
    web_channel: candidate
  roles:
    - role: web_config
~~~

`web_listen_port` and `web_channel` are placed in **play** `vars:`, distinct from `roles/web_config/vars/main.yml`.

### 4.7. Role Task Observing the Outcome

~~~yaml
# roles/web_config/tasks/main.yml
- name: Display effective variable values
  ansible.builtin.debug:
    msg:
      package_name: "{{ web_package_name }}"
      listen_port: "{{ web_listen_port }}"
      channel: "{{ web_channel }}"
      service_enabled: "{{ web_service_enabled }}"
~~~

Run from `ansible-role-demo`:

~~~bash
ansible-playbook -i inventory.yml site.yml
~~~

Illustrative output from the `debug` task:

~~~text
ok: [localhost] => {
    "msg": {
        "package_name": "nginx",
        "listen_port": "9090",
        "channel": "stable",
        "service_enabled": "True"
    }
}
~~~

Inside `msg`, Jinja2 expressions sit within quoted strings, so values may print as strings. What matters here is **which source supplied the chosen value**, not inferring data types from this sample output.

| Variable Name | Sources Declaring It | Observed Value | Reason |
|---|---|---|---|
| `web_listen_port` | Defaults = 80, group vars = 8080, play vars = 9090 | **9090** | Play vars beat both lower sources |
| `web_channel` | Defaults = default, group vars = staging, play vars = candidate, role vars = stable | **stable** | Role vars beat play vars, group vars, and defaults |
| `web_package_name` | Role vars = nginx | **nginx** | Only one source |
| `web_service_enabled` | Defaults = true | **true** | No source overrides it |

What surprises many people is that `web_channel: candidate` in the playbook **does not** beat `web_channel: stable` in role vars. If `web_channel` is a parameter deployers need to switch between staging and production, declaring it in `vars/main.yml` gets in the way of that design.

## 5. Overriding with Extra Vars and Role Parameters

### 5.1. Using `-e` for a Single Run

Create a variable file:

~~~yaml
# override.yml
web_listen_port: 7070
web_channel: canary
~~~

Run:

~~~bash
ansible-playbook -i inventory.yml site.yml -e @override.yml
~~~

Then:

- `web_listen_port = 7070` beats play vars `9090`.
- `web_channel = canary` beats role vars `stable`.
- `web_package_name = nginx` and `web_service_enabled = true` remain unchanged.

Extra vars have top precedence in Ansible's variable system and **can override role vars as well**. Therefore, never treat `vars/main.yml` as an unchangeable constant store or a place to protect secrets.

For numbers, booleans, or complex structures, a YAML/JSON file like this preserves data types better than passing `-e "web_listen_port=7070"`. CLI `key=value` syntax typically yields string values.

### 5.2. Passing Variables When Calling a Role

Ansible lets you pass parameters into a role invocation:

~~~yaml
---
- name: Configure web according to playbook choice
  hosts: localhost
  gather_facts: false
  roles:
    - role: web_config
      vars:
        web_channel: canary
        web_listen_port: 7070
~~~

In this case, values passed directly on the role invocation outrank the role's own `vars/main.yml`, so the role sees `web_channel = canary`. This is a clean way to customize a **specific role invocation**.

However, if playbooks or host groups should easily override `web_channel` from inventory, the natural design is to put that variable in **role defaults** rather than forcing every caller to pass role parameters.

## 6. Choosing the Right Location for a Variable When Writing a Role

A practical rule of thumb is to ask: **do role consumers need to change this variable per machine, environment, or deployment run?**

| Requirement | Location to Consider | Examples |
|---|---|---|
| Customizable service configuration | `defaults/main.yml` | `web_listen_port`, `web_service_enabled` |
| Sensible value for most environments, overridable | `defaults/main.yml` | `web_config_dir`, `web_worker_processes` |
| Internal lookup table used by the role | `vars/main.yml` | `web_package_by_os` |
| Per-environment / host-group values | `group_vars/` or `host_vars/` | Staging port, hostname, host-specific paths |
| Value used only within one play/task | `vars:` on appropriate play/task | `deployment_batch`, operation context |
| Value passed for one specific role call | Role parameters | Site name in one role invocation |
| Override for a single execution | `-e` / `--extra-vars` | Release ID chosen by a pipeline |
| Sensitive values | Vault or controlled secret source | Passwords, keys, tokens |

Example of an internal lookup table in role vars:

~~~yaml
# roles/web_config/vars/main.yml
web_package_by_os:
  Debian: nginx
  RedHat: nginx
~~~

And customizable parameters:

~~~yaml
# roles/web_config/defaults/main.yml
web_listen_port: 80
web_server_name: _
web_service_enabled: true
~~~

A task can use gathered facts to pick the right package per OS:

~~~yaml
- name: Install web package by OS family
  ansible.builtin.package:
    name: "{{ web_package_by_os[ansible_facts['os_family']] }}"
    state: present
~~~

This task works only when `ansible_facts['os_family']` exists and the map has a key for that OS; a real play must gather facts or provide equivalent data. Tables in role vars can still be overridden by higher-precedence sources, yet **should not be treated as the role's primary configuration API**.

### How to Fix a Role When Inventory Fails to Override It

Suppose operations wants `group_vars/staging.yml` to set `web_channel: staging`, but always sees `stable` in logs.

The likely cause is that the role declared:

~~~yaml
# roles/web_config/vars/main.yml
web_channel: stable
~~~

If `web_channel` is meant to be a **customizable parameter**, the design fix is to remove it from `vars/main.yml` and place the default in `defaults/main.yml`:

~~~yaml
# roles/web_config/defaults/main.yml
web_channel: stable
~~~

Now values from `group_vars`, `host_vars`, or play vars can override `stable`. In Section 4's example, play vars `web_channel: candidate` becomes effective when no higher source is present. This changes the **role's usage contract**, not merely which file holds a line.

## 7. Role Variable Scope and Name Collision Risks

Precedence does not give a role an isolated variable namespace. Ansible variables can become visible outside a role depending on how it is called:

- Roles declared statically via `roles:` or `import_role` follow exposure behavior for defaults/vars into the play, depending on options and Ansible version settings.
- `ansible.builtin.include_role` loads a role dynamically; the `public` option controls whether the role's defaults/vars are exposed to subsequent tasks in the play.
- Once a variable enters another task's scope, it can collide with same-named variables there.

Example using a dynamic role:

~~~yaml
- name: Dynamic include_role example
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Load web_config role
      ansible.builtin.include_role:
        name: web_config
        public: false
~~~

`public: false` limits exporting the role's defaults/vars to subsequent tasks under `include_role` rules. It **does not turn variables into secrets**, nor does it erase values that independently exist in inventory, play vars, or other sources.

**Naming recommendation:** use a prefix reflecting the role, such as `web_listen_port`, `web_package_by_os`, and `web_channel`. Generic names like `port`, `user`, or `config` collide easily when multiple roles participate in one playbook.

In real projects, run `ansible-doc ansible.builtin.include_role` to check supported parameters in your Ansible version, especially when controlling variable exposure.

## 8. Notes on Structured Variables, Jinja2, and Overrides

### Dictionary Variables Are Not Automatically Merged Field-by-Field

Suppose defaults contain:

~~~yaml
# roles/web_config/defaults/main.yml
web_settings:
  port: 80
  access_log: true
~~~

Inventory overrides:

~~~yaml
# group_vars/all.yml
web_settings:
  port: 8080
~~~

Under regular default handling, **the entire `web_settings` dictionary is replaced by the higher-precedence value**; do not assume `access_log: true` is kept. Consequently, a template referencing `web_settings.access_log` may hit an undefined value.

Design options include declaring each option as its own variable, supplying the full structure when overriding, or merging dictionaries **intentionally** with an appropriate Jinja2 filter:

~~~yaml
# roles/web_config/defaults/main.yml
web_settings_defaults:
  port: 80
  access_log: true
web_settings_overrides: {}
~~~

~~~yaml
# task or consumption site
- name: Display merged configuration
  ansible.builtin.debug:
    var: web_settings_defaults | combine(web_settings_overrides)
~~~

With this pattern, inventory only needs to set `web_settings_overrides`. The `combine` filter merges the two dictionaries explicitly; if deep nested merging is needed, choose the appropriate option (`recursive=true`) and verify the result.

### Variables Can Contain Jinja2 Expressions

Example default:

~~~yaml
# roles/web_config/defaults/main.yml
web_site_root: "/srv/www/{{ inventory_hostname }}"
~~~

When the variable is used in an appropriate task/template, `inventory_hostname` reflects the logical host being processed. Results differ across hosts even though they share the same role default.

Do not assume that because a variable appears in YAML, every expression was evaluated when the file loaded. Many values are templated by Ansible when consumed in context. For expressions referencing other variables, watch out for overridden or undefined references.

## 9. Security: Role Vars Are Not a Lockbox for Secrets

Because `vars/main.yml` has high precedence, it is sometimes mistaken for a place to store "locked" values. It is not an access control mechanism:

- Variables in role vars can still be overridden by extra vars or appropriate higher-precedence sources.
- Plaintext YAML values can be read from repositories, artifacts, or backups.
- A `debug` task or high-verbosity output can accidentally expose secrets.
- Data from dynamic inventories or secret stores still requires access controls and log protection.

For passwords, tokens, or keys, use **Ansible Vault** or an appropriate secret management solution, restrict logging, and apply `no_log: true` on necessary tasks. Deciding between defaults and vars is based on **customizability and precedence**, not secrecy.

Across environments, also avoid passing `-e password=...` in plaintext, as shell history and process inspection tools can expose the value.

## 10. Troubleshooting When Variables Do Not Take Expected Values

When a role uses the wrong port or package despite updating `host_vars`, check step by step:

1. **Identify the actual variable consumed:** is the task or template referencing `web_listen_port`, `web_channel`, or another variable?
2. **Locate all sources of that variable within inspectable scope:** role defaults, role vars, inventory, group vars, host vars, play vars, task vars, role parameters, extra vars.
3. **Compare precedence:** if the variable lives in role vars, changing `group_vars` alone usually will not suffice.
4. **Examine context:** which host, which play/task, and was the role called via `roles`, `import_role`, or `include_role`?
5. **Inspect values at point of use:** temporarily add a debug task for non-sensitive values.
6. **Check runtime-supplied variables:** `-e` or role parameters can make results differ from inventory.

Example debug inside a role:

~~~yaml
- name: Observe non-sensitive values
  ansible.builtin.debug:
    msg:
      host: "{{ inventory_hostname }}"
      web_listen_port: "{{ web_listen_port }}"
      web_channel: "{{ web_channel }}"
~~~

To check syntax and targeted hosts before running:

~~~bash
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --list-hosts
~~~

With the local example in this lesson, you can run `debug` directly without modifying the system:

~~~bash
ansible-playbook -i inventory.yml site.yml
~~~

`ansible-inventory -i inventory.yml --host localhost` shows inventory variables, **but does not reveal all play vars or role vars active at a task**. To confirm precedence, cross-check declaration sources and inspect the value at the consuming task.

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Changed `group_vars` yet role keeps old value | Same variable is declared in `vars/main.yml` | Move customizable variable to defaults or pass appropriate role parameters |
| Variable in `defaults` does not appear as expected | Overridden by inventory/play vars/role vars | Identify the winning source by precedence |
| `-e` changes even role vars | Extra vars have very high precedence | Do not rely on role vars as an immutability mechanism |
| Variable appears in tasks outside the role | Role defaults/vars were exposed by how the role was invoked | Control exposure and prefix variable names |
| Overriding one field drops other dictionary fields | Entire dictionary replaced during override | Split variables or merge dictionaries explicitly |
| Same variable name across two roles | No mandatory isolated namespace | Use role-prefixed names and avoid unneeded exposure |
| Secret values printed to logs | Improper `debug` or verbosity | Use Vault, `no_log`, and log restrictions |

## 11. Consolidation Exercises

Use the `ansible-role-demo` project from Section 4 to test each scenario:

1. Run the initial playbook. Record all four observed values, noting `web_listen_port = 9090` vs. `web_channel = stable`.
2. Remove `web_listen_port` from the play's `vars:`. Re-run and explain why the value becomes **8080**.
3. Also remove `web_listen_port` from `group_vars/all.yml`. Re-run and explain why the value becomes **80** from role defaults.
4. Put `web_listen_port` back in play vars, then run with `-e @override.yml` to verify why the chosen value is **7070**.
5. Remove `web_channel` from `vars/main.yml` while keeping it in `defaults/main.yml`. Re-run and observe play vars `candidate` taking effect.
6. Add parameter `web_channel: canary` directly on the role invocation; compare the output with the play vars declaration.
7. Test the `web_settings` dictionary from Section 8 to see how dictionary replacement can drop keys not re-declared.

From these scenarios, a clear design rule emerges: **put parameters consumers should customize in `defaults/main.yml`; put internal values rarely overridden in `vars/main.yml`; use role parameters or extra vars for per-call or per-run adjustments**. Combining this rule with inventory, Jinja2, and pre-run checks makes roles reusable and consistent across machines and environments.
