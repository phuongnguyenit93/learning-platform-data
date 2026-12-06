# Understanding Variable Scope Across Play, Host, and Role in Ansible

## 1. Why Does Variable Scope Determine Playbook Outcomes?

Ansible uses variables to configure target machines flexibly: the same playbook can install packages, render Jinja2 templates, choose application ports, and adjust deployment policies across multiple host groups. As a project grows, a variable name such as `app_port` may appear in inventory, `group_vars`, `host_vars`, a play, a role, or a task. To determine the final value, you must answer **two distinct questions**:

1. **Scope:** Where can the variable be used, which host or play does it belong to, and how long does it remain available?
2. **Precedence:** If multiple sources define the same variable name in the active context, which source's value wins?

Confusing these two concepts causes hard-to-spot bugs: a value set in an earlier play disappears in a later play; a host inherits the wrong group port; a role's internal variable unexpectedly overrides user configuration; or a task reads a variable from another host before that host has created the data.

This lesson focuses on **variable scope across play, host, and role** in the context of managing Ansible configuration with inventory, playbooks, roles, and Jinja2 templates. After this lesson, you will be able to:

- Distinguish **play scope**, **host scope**, and variable visibility inside a role.
- Place variables in `vars`, `vars_files`, `group_vars`, `host_vars`, `defaults/main.yml`, and `vars/main.yml` for their proper purposes.
- Understand the lifecycle of `register`, `set_fact`, `include_vars`, and accessing `hostvars` across plays.
- Trace per-host variable overrides and explain why role defaults differ from role vars.
- Design clear variable interfaces for roles, avoid relying on leaked internal variables, and limit exposure of secrets.

## 2. Map of Variable Scopes

In Ansible's model, the most useful scope categories are **global**, **play**, and **host**. A role is a **reusable unit with its own variable loading and exposure mechanisms**, so you must also consider how the role is invoked.

| Scope / Source | Examples | Where Is It Active? | Across Play Boundaries? |
| --- | --- | --- | --- |
| **Global / shared input** | `--extra-vars`, CLI options, Ansible config | Applies across the run according to each input type's rules | `--extra-vars` is available across plays; CLI options and config are not always Jinja2 variables |
| **Play scope** | `vars`, `vars_files`, `vars_prompt` on a play | Tasks and roles inside **that play** | Should not be assumed to exist in the next play |
| **Block/task scope** | `vars` on a block or task | Tasks within the block or that single task | Ends upon leaving the corresponding scope |
| **Host scope** | Inventory host/group vars, facts, `set_fact`, `register`, `include_vars` | Data bound to **each inventory host**; looked up via `hostvars` when appropriate | Usable in subsequent plays **within the same run**, once created/loaded |
| **Role defaults** | `roles/my_role/defaults/main.yml` | Role default values, subject to role invocation exposure rules | Do not rely on role defaults automatically appearing in every play |
| **Role vars** | `roles/my_role/vars/main.yml` | Role variables, typically high precedence and subject to exposure rules | Not a stable public API for other plays |
| **Role parameters** | Variables passed when calling a role or `include_role` | Configuration values for that role invocation; have dedicated precedence | Do not automatically carry over to subsequent plays |

The diagram below depicts one play with two hosts and one role. Each host keeps its own data, while play-level variables are shared in the context of that play's tasks and roles:

```mermaid
flowchart TD
    G["Playbook: multiple plays"]
    P1["Play 1: vars / vars_files"]
    P2["Play 2: separate vars, if any"]
    H1["Host web01: inventory + facts + set_fact"]
    H2["Host web02: inventory + facts + set_fact"]
    R["Role: defaults + vars + tasks"]
    T["Task / Jinja2: resolves variables per host and task"]
    G --> P1
    G --> P2
    P1 --> T
    H1 --> T
    H2 --> T
    R --> T
    T --> O["Final value per precedence rules"]
```

This diagram shows sources and scopes, **not a precedence hierarchy**. A value in host scope can be overridden by play vars or role vars if those sources have higher precedence.

## 3. Play Scope: Data for a Single Play

### 3.1. Declaring with `vars` and `vars_files`

Example with two plays operating on the same host group:

```yaml
---
- name: Web configuration play
  hosts: web
  gather_facts: false
  vars:
    release_channel: stable
    maintenance_mode: false
  tasks:
    - name: Display first play variable
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} running {{ release_channel }} channel"

- name: Post-configuration status check play
  hosts: web
  gather_facts: false
  tasks:
    - name: Avoid implicitly relying on previous play vars
      ansible.builtin.debug:
        msg: "release_channel={{ release_channel | default('not declared in this play') }}"
```

In the first play, tasks and roles called within that play can access `release_channel` and `maintenance_mode`. When moving to the second play, **do not assume variables from the first play's `vars` still exist**. Actual values in the second play may come from other sources such as inventory or `--extra-vars`, so the example uses `default` to handle an absent variable.

If a play's configuration data is lengthy, you can use:

```yaml
- name: Deploy application
  hosts: web
  vars_files:
    - vars/release.yml
  tasks:
    - name: Display release channel
      ansible.builtin.debug:
        var: release_channel
```

`vars/release.yml` contains YAML data such as `release_channel: stable`. **`vars_files` is declared per play**; paths refer to data files on the control node. Simply placing that file in the project does not automatically load it as host vars for all plays.

### 3.2. Block and Task Variables Have Narrower Scope

```yaml
- name: Illustrate task-local variables
  hosts: web
  gather_facts: false
  vars:
    greeting: "hello from play"
  tasks:
    - name: Task overriding greeting variable
      ansible.builtin.debug:
        msg: "{{ greeting }}"
      vars:
        greeting: "hello from task"

    - name: Next task uses play value
      ansible.builtin.debug:
        msg: "{{ greeting }}"
```

The first task uses the task's `greeting` and prints "hello from task"; the next task uses the play's `greeting` and prints "hello from play". Variables declared with `vars` on a block also apply to tasks inside that block according to precedence rules, and should not be treated as persistent host values.

**When to use:** put coordination data for a single play, a deployment release version, or phase control flags in play scope. If the same data is needed across multiple plays and belongs to individual hosts, consider inventory host vars or creating a host-scoped variable via an appropriate task.

## 4. Host Scope: Data Attached to Individual Machines

### 4.1. Inventory, `group_vars`, and `host_vars`

Example inventory:

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

`192.0.2.x` are documentation addresses, not real servers. Variable directories sit alongside the inventory file:

```text
inventory.ini
group_vars/
  web.yml
host_vars/
  web02.yml
```

Contents:

```yaml
# group_vars/web.yml
app_port: 8081
app_environment: staging
```

```yaml
# host_vars/web02.yml
app_port: 9090
```

Because both hosts belong to group `web`, `web01` receives `app_port=8081`. `web02` has its own value in `host_vars`, so it gets `app_port=9090` when considering only inventory variables with no higher-precedence source. This is **host-scoped** data: the same task evaluates `{{ app_port }}` and gets different values on the two hosts.

Variables in `group_vars/all.yml` are also resolved into **each host's** context, rather than acting as one immutable shared global object. When a host belongs to multiple groups, Ansible merges group vars according to parent/child relationships, group ordering, and `ansible_group_priority`; you may need to inspect conflicting sources.

### 4.2. `register` and `set_fact` Create Per-Host Data

Task results can be saved with `register`:

```yaml
- name: Read execution user on each host
  ansible.builtin.command: id -un
  register: whoami_result
  changed_when: false

- name: Display user of current host
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }}: {{ whoami_result.stdout }}"
```

`whoami_result` is **specific to each host**, not shared across hosts. It contains the expected fields only after the task runs successfully; if the task is skipped, fails, or the host is unreachable, check the result status before reading fields like `stdout`.

`set_fact` creates host variables at runtime:

```yaml
- name: Build endpoint from each host's port
  ansible.builtin.set_fact:
    app_endpoint: >-
      http://{{ ansible_host | default(inventory_hostname) }}:{{ app_port }}/health

- name: Inspect created endpoint
  ansible.builtin.debug:
    var: app_endpoint
```

Once the task runs, `app_endpoint` is attached to that host and remains available in **subsequent plays within the same run**. Unlike play `vars`, `set_fact` mutates host-attached data. It **does not persist across separate `ansible-playbook` invocations** unless you configure fact caching and use the corresponding caching option.

`include_vars` can also load variables from files into host context at runtime. Do not confuse it with `vars_files`: the two mechanisms differ in loading time, scope, and precedence rules.

### 4.3. `hostvars`: Accessing Another Host's Variables

Ansible provides the `hostvars` magic variable as a lookup table of hosts and the variables Ansible knows about them:

```yaml
- name: Print web02 port from a task running on web01
  ansible.builtin.debug:
    msg: "web02 port={{ hostvars['web02']['app_port'] }}"
  when: inventory_hostname == 'web01'
```

In the inventory example above, `hostvars['web02']['app_port']` is `9090` if no higher-precedence variable applies. However, reading **dynamic variables** created by `register` or `set_fact` on another host is safe only after that host has executed the task creating the variable; do not assume all hosts have finished in parallel execution or when `serial` batches hosts.

Another host's facts are likewise available only after they have been gathered, loaded from a fact cache, or provided by a corresponding source. For variables that might be missing, check existence or use `default` before rendering templates. Avoid dumping all of `hostvars` into logs, as it may contain sensitive variables.

## 5. Role Scope: Configuration Interface and Internal Role Variables

Roles organize tasks, handlers, templates, and variables into a reusable unit. Two key variable declaration locations are:

```text
roles/
  web_app/
    defaults/
      main.yml
    vars/
      main.yml
    tasks/
      main.yml
    templates/
      ...
```

### 5.1. Role Defaults: Defaults for Callers to Customize

`roles/web_app/defaults/main.yml`:

```yaml
---
app_port: 8080
app_health_path: /health
```

Variables in `defaults/main.yml` have **very low precedence**. Thus, a role can supply sensible defaults while allowing inventory, plays, or parameters passed to the role call to override them easily. This is the right place for public options such as service ports, configuration paths, or feature flags.

For example, if a host sets `app_port: 9090` in `host_vars`, the role uses `9090` instead of the `8080` default, unless an even higher-precedence source changes it.

### 5.2. Role Vars: Internal Configuration Rarely Overridden

`roles/web_app/vars/main.yml`:

```yaml
---
web_service_package: nginx
```

`vars/main.yml` has **higher precedence than play vars and most inventory vars**. Therefore, use it for constants or relatively fixed implementation details of the role. If you place `app_port` in `vars/main.yml`, callers may be surprised to find they cannot override the port via `host_vars` or play `vars`. Do not put options intended for caller customization into role vars.

Role variables are not strictly "private" or un-overridable. Whether variables leak outside a role depends on **how the role is invoked and Ansible version settings**. Furthermore, higher-precedence sources can still override role vars. Distinguish "internal role variables" as an API design boundary from Ansible's variable precedence rules.

### 5.3. Roles Receive Variables from Play and Host

A role invoked across multiple hosts can reference simultaneously:

- `app_port` from role defaults or inventory host/group vars.
- `release_channel` from `vars` in the current play.
- `inventory_hostname` to identify the host being processed.
- `web_service_package` from the role's own `vars/main.yml`.

When Jinja2 renders `{{ app_port }}`, Ansible resolves the variable in the **context of the active host and task**. Thus, a single role definition can produce different configurations on `web01` and `web02`.

### 5.4. `include_role`, `import_role`, and Variable Exposure

For dynamically included roles:

```yaml
- name: Run role without exposing defaults/vars externally
  ansible.builtin.include_role:
    name: web_app
    public: false
```

With `ansible.builtin.include_role`, `public: false` is the default: values from the role's `defaults` and `vars` **do not automatically become public variables for subsequent tasks**. If you intentionally want those values visible to tasks after the include completes, you can set `public: true`:

```yaml
- name: Run role and allow subsequent tasks to read defaults/vars
  ansible.builtin.include_role:
    name: web_app
    public: true
```

In static role invocations—such as the `roles` keyword or `ansible.builtin.import_role`—variable exposure behavior can differ, and related defaults also vary by `ansible-core` version and the `DEFAULT_PRIVATE_ROLE_VARS` setting. Avoid building playbooks that depend on variables "leaking" between a role and a play. If another task needs output produced by a role, design an explicit result variable—such as via `set_fact`—or expose a documented public variable interface.

**Role of `public`:** it controls exposure of **role defaults/role vars** from the role invocation; it does not prevent a task inside the role from explicitly creating host-scoped data with `set_fact`.

## 6. End-to-End Example: One Role, Two Hosts, Two Plays

This example uses `debug` and `set_fact` tasks to demonstrate variable scope before making real infrastructure changes. IP addresses are sample documentation addresses only.

### 6.1. Project Layout

```text
ansible-demo/
├── inventory.ini
├── group_vars/
│   └── web.yml
├── host_vars/
│   └── web02.yml
├── roles/
│   └── web_app/
│       ├── defaults/
│       │   └── main.yml
│       ├── vars/
│       │   └── main.yml
│       └── tasks/
│           └── main.yml
└── site.yml
```

**`inventory.ini`:**

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

**`group_vars/web.yml`:**

```yaml
---
app_port: 8081
```

**`host_vars/web02.yml`:**

```yaml
---
app_port: 9090
```

**`roles/web_app/defaults/main.yml`:**

```yaml
---
app_port: 8080
app_health_path: /health
```

**`roles/web_app/vars/main.yml`:**

```yaml
---
web_service_package: nginx
```

**`roles/web_app/tasks/main.yml`:**

```yaml
---
- name: Display variables received by role in host context
  ansible.builtin.debug:
    msg: >-
      host={{ inventory_hostname }},
      app_port={{ app_port }},
      release_channel={{ release_channel }},
      package={{ web_service_package }}

- name: Create output data bound to current host
  ansible.builtin.set_fact:
    generated_endpoint: >-
      http://{{ ansible_host | default(inventory_hostname) }}:{{ app_port }}{{ app_health_path }}
```

**`site.yml`:**

```yaml
---
- name: Play 1 - Pass deployment info into role
  hosts: web
  gather_facts: false
  vars:
    release_channel: stable
  tasks:
    - name: Check host port before calling role
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} has app_port={{ app_port }}"

    - name: Run web_app role
      ansible.builtin.include_role:
        name: web_app
        public: false

    - name: Read host-scoped result just created by role
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} endpoint={{ generated_endpoint }}"

- name: Play 2 - Read host-scoped data again
  hosts: web
  gather_facts: false
  tasks:
    - name: Confirm data was created in Play 1
      ansible.builtin.assert:
        that:
          - generated_endpoint is defined

    - name: Compare host data with variable declared only in Play 1
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          endpoint={{ generated_endpoint }},
          release_channel={{ release_channel | default('not present in Play 2') }}
```

### 6.2. Predicting the Output

Assuming no higher-precedence variable sources from the runtime environment:

| Where Variable Is Read | `web01` | `web02` | Why? |
| --- | --- | --- | --- |
| `app_port` inside role | `8081` | `9090` | Group/host vars override role default `8080`; `web02`'s host var beats group var |
| `release_channel` in Play 1 and role | `stable` | `stable` | Declared in Play 1's play scope |
| `web_service_package` inside role | `nginx` | `nginx` | Role vars define internal detail |
| `generated_endpoint` after `set_fact` | `http://192.0.2.11:8081/health` | `http://192.0.2.12:9090/health` | Created in each host's context |
| `generated_endpoint` in Play 2 | Still present | Still present | Host-scoped data created during the same run |
| `release_channel` in Play 2 | Not inherited from Play 1 | Not inherited from Play 1 | Play variables do not span across plays |

Because the role was invoked with `public: false`, do not expect to read `web_service_package` as a public variable in tasks after the role call. By contrast, `generated_endpoint` remains usable in subsequent tasks and Play 2 because the role **explicitly created a host variable** via `set_fact`.

In this example, tasks operate primarily through action plugins and do not alter target host configuration. Constructing a sample URL with documentation IP addresses does not create a real HTTP endpoint; never infer that an application is running solely from `generated_endpoint`.

### 6.3. How to Run and Observe

```bash
# Inspect host list and inventory variables, no SSH required
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --host web02

# Validate playbook structure
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts

# Run example to observe variables and per-host output
ansible-playbook -i inventory.ini site.yml
```

To observe how the role and tasks resolve variables on a single host, restrict execution with `--limit web01` or `--limit web02`. When using `--limit`, tasks creating `generated_endpoint` run only on selected hosts; do not read variables created on hosts excluded from the play.

## 7. Precedence: Having the Right Scope Does Not Guarantee Winning

When the **same name** is declared in multiple sources, Ansible applies precedence rules. The table below outlines a **simplified typical chain from lowest to highest**, not a replacement for the full precedence reference:

| Source | Relative Level | Meaning When All Define `app_port` |
| --- | --- | --- |
| Role defaults | Low | Supplies default value easily overridden by other sources |
| Inventory group vars | Higher than role defaults | Supplies shared group values |
| Inventory host vars | Higher than group vars at same layer | Specific host overrides group |
| Play vars / `vars_files` | Higher than many inventory vars | Play-level value can override host inventory |
| Role vars | Higher than regular play vars | Role internal value can override settings the caller thought were customizable |
| Block/task vars, `include_vars`, `set_fact`, and role/include params | Higher levels with specific ordering | Must check variable type and loading time |
| `--extra-vars` / `-e` | Very high | Overrides most other sources for the run |

For instance, if you add `vars: {app_port: 7070}` to Play 1, the play value normally takes effect over `group_vars/web.yml` and `host_vars/web02.yml`, **but can still be overridden by a same-named role var**. Passing `-e app_port=6060` on the command line normally beats all of the above.

Note that inventory variables being **host-scoped** does not mean they always outrank play or role variables; conversely, play `vars` do not turn into persistent host data for subsequent plays simply because they won at execution time.

For connection settings, variables such as `ansible_user`, `ansible_host`, and `ansible_become` are still governed by **variable** precedence; they can override playbook keywords or CLI flags in the cases defined by Ansible documentation. Check [general precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html) rather than assuming "last declared wins."

## 8. Edge Cases to Distinguish Carefully

### 8.1. `set_fact cacheable: true` Is Not a Simple Forever-Persistent Variable

```yaml
- name: Create data eligible for fact cache if configured
  ansible.builtin.set_fact:
    app_revision: "2026.12"
    cacheable: true
```

In the current run, `set_fact` creates a high-precedence host-level variable. With `cacheable: true` and an **enabled fact cache backend**, Ansible can also store a lower-precedence `ansible_fact` copy to reload in future runs. These two copies behave differently for precedence and fact clearing. `meta: clear_facts` can clear the `ansible_fact` copy without deleting the high-precedence host variable created in the same run. Do not treat `cacheable: true` as a durable state database without configuring the backend, expiration, and conflict resolution.

### 8.2. A Host That Has Not Executed a Task Does Not Yet Have Its Runtime Variable

Suppose Play 1 uses `serial: 1` and contains:

```yaml
- name: Create reference marker for host coordination
  ansible.builtin.set_fact:
    deployment_marker: "{{ inventory_hostname }}-ready"
```

During the first batch, `web01` may have `deployment_marker` while `web02` has not run the task yet. A task on `web01` reading `hostvars['web02']['deployment_marker']` at that point can hit undefined. Avoid using `hostvars` for implicit cross-host synchronization inside the same play; instead, place aggregation points after all required hosts have created their data or coordinate across separate plays.

### 8.3. Naming Variables After Magic Variables

`inventory_hostname`, `hostvars`, `groups`, `group_names`, `ansible_play_hosts`, and other magic variables are built into Ansible. Never redefine these names in `vars`, `group_vars`, or role vars. To pass application data, use clear prefixes such as `app_port`, `app_environment`, and `web_service_package` to prevent collisions and help readers distinguish application settings from operational context.

### 8.4. Secrets Follow Scope, Yet Still Require Protection

For example, `database_password` may be a host variable, group variable, or play variable; scope only explains **where it is accessible at runtime**, not encryption or masking. Use Ansible Vault or a secret manager to protect sensitive data, restrict read permissions on inventory/role vars, and apply `no_log: true` to tasks that could expose secrets. Never print `hostvars` or result objects containing tokens to logs; `ansible-inventory --host`/`--list` output can also contain sensitive variables.

## 9. Troubleshooting by Scope and Precedence

| Symptom | Possible Explanation | Verification |
| --- | --- | --- |
| `'release_channel' is undefined` in Play 2 | Declared only in Play 1 `vars` | Move shared data to an appropriate source; use `default` or `assert` |
| Two hosts use the same port despite wanting different ones | `host_vars` not loaded, or play/role has a higher-precedence variable | Run `ansible-inventory --host` and inspect play/role vars |
| Role ignores user-supplied inventory value | Variable is in role's `vars/main.yml`, overriding inventory | Move customizable options to role defaults if intended as public |
| Task after `include_role` cannot see role var | Role was included with `public: false` | Expose a proper interface or use data explicitly produced by the role |
| `generated_endpoint` missing on another host | That host has not run `set_fact`, was skipped, or was excluded by `--limit` | Check play order, batching, conditions, and host targeting |
| Expected `set_fact` value to survive a new run | Fact caching is off or `cacheable` was not configured | Check fact cache settings; do not assume persistence |
| `register` result lacks `stdout` | Task was skipped/failed or module does not return stdout | Check `is defined`, result status, and `default` |
| `-u deployer` has no effect as expected | Connection variable outranks CLI flag | Check `ansible_user` and general precedence rules |

When debugging, trace in order: **where was the variable declared → which host/play/role does it belong to → was it loaded/created by the time the task ran → which source has the highest precedence → what final value reached the task**. Increase verbosity only when needed, and safeguard outputs containing secrets.

## 10. Self-Check Exercises

**Question 1.** Role `web_app` sets `app_port: 8080` in `defaults/main.yml`. `group_vars/web.yml` sets `app_port: 8081`, and `host_vars/web02.yml` sets `app_port: 9090`. When Play 1 runs on `web01` and `web02` with no other sources, what port does each host receive?

**Question 2.** Play 1 defines `vars: {release_channel: stable}`, while Play 2 on the same hosts does not declare it. Can you assume `release_channel` carries over automatically to Play 2? What should you do if both plays need the same information?

**Question 3.** A role sets `app_port: 7070` in `vars/main.yml`, while a host defines `app_port: 9090`. Why does the role end up using `7070`, and how should the role design be changed if users are supposed to choose the port?

**Question 4.** A task inside a role runs `set_fact: {generated_endpoint: "..."}`. Can that variable be used in a later play? Why does the answer differ from a variable declared only in play `vars`?

**Question 5.** A role is invoked via `include_role` with `public: false`. A task after the role wants to read `web_service_package` from the role's `vars/main.yml`. What should be noted, and how can the interface be designed more cleanly?

**Question 6.** Host `web01` has run `set_fact`, while `web02` has not because `serial: 1` is active. Is a task on `web01` reading `hostvars['web02']['deployment_marker']` guaranteed to succeed?

**Answer hints:** (1) `web01=8081`, `web02=9090`. (2) No; place shared data in an appropriate source for both plays, such as inventory host/group vars, `--extra-vars` when appropriate, or runtime host variables created intentionally. (3) Role vars outrank host vars; move public options to `defaults/main.yml` and document the interface. (4) Yes, within the same run if the host created it successfully, because `set_fact` creates a host-scoped variable. (5) Role vars/defaults are not exposed externally under this include mode; use documented outputs or intentional exposure. (6) No; the second host's variable may not exist yet.

## References

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Variable precedence and scope](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Using roles](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [Ansible — ansible.builtin.include_role](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_role_module.html)
- [Ansible — ansible.builtin.set_fact](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/set_fact_module.html)
- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
