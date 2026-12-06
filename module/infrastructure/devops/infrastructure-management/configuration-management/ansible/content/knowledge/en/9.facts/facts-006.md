# Understanding inventory_hostname, group_names, groups, and hostvars

## Lesson Objectives

In Ansible's **Facts** chapter, you will frequently encounter four special variables when writing playbooks, roles, conditionals, and Jinja2 templates: `inventory_hostname`, `group_names`, `groups`, and `hostvars`. After this lesson, you will be able to:

- Explain the meaning and **data type** of each variable, distinguishing them from facts gathered by `setup` on managed nodes.
- Identify the current host using `inventory_hostname`, comparing it with `ansible_host` and the actual OS hostname.
- Check which groups a host belongs to using `group_names`, and list hosts in a group using `groups`.
- Access inventory variables of **another host** via `hostvars` and determine the prerequisites for reading that host's system facts.
- Combine `groups` and `hostvars` to build endpoint lists for load balancers or configuration templates without hardcoding machine addresses.
- Catch errors when a group/host does not exist, facts have not been gathered, or a play runs with `--limit`, `serial`, and `delegate_to`.
- Build local inventory validation checks before deploying playbooks and managing configuration across multiple hosts.

This lesson is part of the Ansible module on **infrastructure configuration automation** using inventory, connections, playbooks, Jinja2, roles, and collections. When multiple machines participate in a service, Ansible needs to know *who the current host is*, *which groups it belongs to*, *which hosts are in a group*, and *what variables another host declares*. These four variables answer those questions accurately.

## 1. What Are These Four Variables? Are They System Facts?

Ansible provides several **magic variables** (special variables managed by Ansible) describing the execution context and inventory structure. The four variables in this lesson are the most important magic variables for cross-host interaction.

| Variable | Data Type | Described Value | Example |
| --- | --- | --- | --- |
| `inventory_hostname` | String | **Inventory identifier** of the current host in the play | `web01` |
| `group_names` | List of strings | List of groups the current host belongs to | `['monitored', 'web']` |
| `groups` | Dictionary: group → list of hosts | All groups and their member hosts in the inventory | `groups['web']` → `['web01', 'web02']` |
| `hostvars` | Dictionary-like: host → variables | Available variables corresponding to each inventory host | `hostvars['db01']['db_port']` → `5432` |

General example:

```text
Inventory
├── Group: web
│   ├── web01
│   └── web02
├── Group: database
│   └── db01
└── Group: monitored
    ├── web01
    └── db01

Task running for web01:
  inventory_hostname             = "web01"
  group_names                    = ["monitored", "web"]  (do not rely on order)
  groups["web"]                  = ["web01", "web02"]
  hostvars["db01"]["db_port"]    = 5432
```

**Distinguishing from operating system facts:**

- `inventory_hostname`, `group_names`, `groups`, and `hostvars` are **magic variables**, created by Ansible from inventory and context; playbook authors should not declare or reassign these reserved names.
- `ansible_facts` is gathered or cached system information, such as distribution, kernel, and network addresses. It usually requires `gather_facts: true` or invoking `ansible.builtin.setup`.
- The four magic variables work **even when `gather_facts: false`**. However, the existence of `hostvars` **does not mean** all system facts for every host are present.

This distinction is very useful when building inventory-driven logic before Ansible connects to real machines.

Official references: [Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html) and [Special Variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html).

## 2. Preparing a Sample Inventory for Practice

Create the `ansible-facts-lab/` directory and `inventory.yml`:

```text
ansible-facts-lab/
├── inventory.yml
├── inspect-magic.yml
├── validate-inventory.yml
└── templates/
    └── upstream.conf.j2
```

Contents of `inventory.yml`:

```yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.10
          app_port: 8080
        web02:
          ansible_host: 192.0.2.11
          app_port: 8081

    database:
      hosts:
        db01:
          ansible_host: 198.51.100.20
          db_port: 5432

    monitored:
      hosts:
        web01:
        db01:
```

The two IP ranges in the example are documentation-reserved addresses, **not reachable target hosts**. In the initial steps, we only use `debug` and `assert` to inspect inventory data, so SSH and Python on the simulated hosts are not needed.

After saving the file, inspect the host/group tree from the control node:

```bash
ansible-inventory -i inventory.yml --graph
```

The structure should look like:

```text
@all:
  |--@ungrouped:
  |--@web:
  |  |--web01
  |  |--web02
  |--@database:
  |  |--db01
  |--@monitored:
  |  |--web01
  |  |--db01
```

Group print order may differ, but **the host set and group memberships must match**. `web01` appears under both `web` and `monitored` because a single inventory host can belong to multiple groups.

Before the examples, verify:

| Host | Key Groups | `ansible_host` | Application Variable |
| --- | --- | --- | --- |
| `web01` | `web`, `monitored` | `192.0.2.10` | `app_port: 8080` |
| `web02` | `web` | `192.0.2.11` | `app_port: 8081` |
| `db01` | `database`, `monitored` | `198.51.100.20` | `db_port: 5432` |

From here on, Jinja2 expressions will use the **inventory host names** `web01`, `web02`, and `db01` directly to access data.

## 3. inventory_hostname: Identifier of the Current Host

`inventory_hostname` is **the name Ansible uses to identify the host in the inventory** currently being processed. For example:

```yaml
web01:
  ansible_host: 192.0.2.10
```

On that host:

- `inventory_hostname` has value `web01`.
- `ansible_host` has value `192.0.2.10`, the connection address specified in the inventory.
- `ansible_facts['hostname']` or the compatibility variable `ansible_hostname` (if gathered) may be the OS hostname, such as `web-prod-01`, and does not have to match `web01`.

Comparison:

| Name | Where Does It Come From? | Requires Gathering Facts? |
| --- | --- | --- |
| `inventory_hostname` | Inventory loaded by Ansible | No |
| `ansible_host` | Inventory/connection variable, if defined | No |
| `ansible_facts['hostname']` | Operating system on managed node, via facts | Yes, unless facts are cached |
| `inventory_hostname_short` | Part before the first dot of the inventory name | No |

For example, if a host is named `web01.example.internal`, `inventory_hostname_short` is normally `web01`. That does not force the OS hostname to match.

Reading the inventory name in a playbook:

```yaml
- name: Print host inventory name
  ansible.builtin.debug:
    msg: "Ansible is processing {{ inventory_hostname }}"
```

Or identifying the host in a config template:

```jinja2
# Configuration generated for: {{ inventory_hostname }}
```

**When to use:** naming output files per host, selecting host-based config, writing traceable logs, or labeling Ansible-generated data.

**Common mistake:** treating `inventory_hostname` as a connection IP. If a host is declared with alias `web01`, directly using `inventory_hostname` as an address in a network configuration produces the string `web01`, which other hosts' DNS might not resolve. If a connection address is needed, use `ansible_host` deliberately or a dedicated endpoint variable; `ansible_host` can also be a hostname rather than an IP.

## 4. group_names: Which Groups Does the Current Host Belong To?

`group_names` is a **list** of groups containing the current host. On `web01`, this list may contain `web` and `monitored`. On `web02`, it has `web`. On `db01`, it has `database` and `monitored`.

Example in a play running on the `web` group:

```yaml
- name: Print groups of current host
  ansible.builtin.debug:
    msg: "Host {{ inventory_hostname }} belongs to {{ group_names | join(', ') }}"
```

Instead of comparing the whole list in exact order, check **membership**:

```yaml
- name: Distinguish hosts in the monitored group
  ansible.builtin.debug:
    msg: "This host is in the monitored group"
  when: "'monitored' in group_names"
```

In the sample inventory, this task runs for `web01` and is skipped on `web02` if the play targets `web`.

### Distinguishing group_names from groups

`group_names` answers **"which groups does the host currently being processed belong to?"**, whereas `groups` answers **"which hosts are in each group in the inventory?"**. Thus:

```jinja2
{% if 'monitored' in group_names %}
# Configure additional monitoring components for this host
{% endif %}
```

Differs from:

```jinja2
{% for host in groups['monitored'] %}
# Member of monitored group: {{ host }}
{% endfor %}
```

**Things to remember:**

- `group_names` describes the host currently executing the task; it is not the list of all groups in the inventory.
- Do not rely on element ordering in the list; use `| sort` when list comparison is needed.
- Membership can be inherited through parent/child group relationships; avoid assuming the list only contains groups where the host was directly listed.
- Do not overwrite `group_names` using `vars` or `set_fact`: it is a reserved magic variable.
- When using `delegate_to`, `group_names` still reflects **`inventory_hostname` of the original host**, not the groups of the delegated target.

A common use is conditioning templates or tasks when one playbook serves multiple machine types. If role modeling gets overly complex, organize groups cleanly and split tasks into roles rather than scattering many `group_names` conditionals everywhere.

## 5. groups: Viewing the List of Hosts in Each Group

`groups` is a dictionary describing groups in the inventory. Each key is a group name, and each value is the list of **inventory host names** belonging to that group.

With the sample inventory:

```jinja2
{{ groups['web'] }}
```

Conceptually returns:

```yaml
- web01
- web02
```

The expression:

```jinja2
{{ groups['database'][0] }}
```

returns `db01` in this lab because the `database` group has one host. However, with dynamic inventories or multi-host groups, **do not assume the first host in the list is the primary host** without an explicit mechanism identifying the primary.

Debug example:

```yaml
- name: Display web host list
  ansible.builtin.debug:
    msg:
      - "Web hosts: {{ groups['web'] | join(', ') }}"
      - "Web host count: {{ groups['web'] | length }}"
```

### Handling Non-Existent Groups

Directly accessing `groups['nonexistent']` can cause an undefined error. When a group is optional, use:

```yaml
- name: List optional group
  ansible.builtin.debug:
    msg: "{{ groups.get('canary', []) | join(', ') }}"
```

If `canary` does not exist yet, this example produces an empty string. If the workflow **requires the group to exist**, do not silently fall back to an empty list; use `assert` to fail clearly.

### Do `--limit` and `serial` Affect `groups`?

`groups` reflects **inventory structure**, not merely the active hosts in a play batch. When running with `--limit web01`, the `web` group in inventory still contains both `web01` and `web02`. Therefore, using `groups['web']` to generate a configuration containing all members differs from knowing **which hosts are currently executing tasks right now**.

When you need play-scoped limits, look at other magic variables:

| Variable | Meaning |
| --- | --- |
| `groups['web']` | Members of group `web` in inventory |
| `ansible_play_hosts_all` | All hosts targeted in the current play, including hosts that later fail or become unreachable |
| `ansible_play_hosts` | Active hosts remaining in the play (excluding failed or unreachable hosts) |
| `ansible_play_batch` | Hosts in the current batch; affected by `serial` |

Distinguish the purpose: use `groups` when generating inventory-wide topology; use play/batch variables when distributing work across **hosts actually participating in the current run**.

## 6. hostvars: Reading Variables of Another Host

`hostvars` is a dictionary-like structure: keys are **inventory host names**, and values are the variables applicable to each host. It bridges hosts within the same inventory.

For example, a task running on `web01` can still read variables of `db01`:

```jinja2
{{ hostvars['db01']['ansible_host'] }}
{{ hostvars['db01']['db_port'] }}
```

With the sample inventory, the results are `198.51.100.20` and `5432`, respectively. These variables are already supplied in the inventory, so Ansible does not need to SSH to `db01` just to read them.

Example in a task:

```yaml
- name: View database endpoint from web host
  ansible.builtin.debug:
    msg: >-
      DB endpoint:
      {{ hostvars['db01']['ansible_host'] }}:
      {{ hostvars['db01']['db_port'] }}
```

Here, `hostvars['db01']` **does not trigger a connection to `db01`**. It only looks up data Ansible has already loaded or computed. To access runtime facts of `db01`, ensure they have been gathered or properly cached as explained in Section 9.

### Host Exists, Yet Variable Is Undefined

If host `db01` is in the inventory without `db_port` set, `hostvars['db01']['db_port']` can raise an undefined error.

When a variable is genuinely **optional**:

```jinja2
{{ hostvars['db01'].get('db_port', 5432) }}
```

When a variable is **mandatory** and has no valid default, fail early:

```yaml
- name: Verify database has required connection variables
  ansible.builtin.assert:
    that:
      - "'db01' in hostvars"
      - "'ansible_host' in hostvars['db01']"
      - "'db_port' in hostvars['db01']"
    fail_msg: "Endpoint information for db01 is incomplete."
```

Using `default(omit)` or assigning arbitrary defaults to server addresses can hide configuration errors. If an endpoint is required for production, validating its presence explicitly makes troubleshooting much easier.

### When the Host Is Not in the Inventory

When a host name comes from a variable or dynamic source, indexing `hostvars[host_name]` directly fails if the host does not exist. Check membership first:

```jinja2
{% if 'db01' in hostvars %}
DB: {{ hostvars['db01'].get('ansible_host', 'db01') }}
{% else %}
# Host db01 is not yet in inventory
{% endif %}
```

**Do not confuse key names:** `hostvars['db01']` uses the inventory name, not `hostvars['198.51.100.20']`, unless that IP address itself is used as `inventory_hostname`. The address from `ansible_host` is connection metadata and does not automatically become a second key in `hostvars`.

## 7. Combining `groups` + `hostvars` to Build Endpoint Lists

A practical scenario: you have two web hosts with individual ports and want to render a reverse proxy upstream configuration without hardcoding IP lists in the template.

Create `templates/upstream.conf.j2`:

```jinja2
# Generated from inventory, do not hardcode web list
upstream app_backends {
{% for name in groups.get('web', []) | sort %}
    server {{ hostvars[name].get('ansible_host', name) }}:{{ hostvars[name].get('app_port', 8080) }};
{% endfor %}
}
```

Expected output with the sample inventory:

```nginx
upstream app_backends {
    server 192.0.2.10:8080;
    server 192.0.2.11:8081;
}
```

Meaning of each piece:

- `groups.get('web', [])`: gets members of the `web` group, or an empty list if an optional group is missing.
- `| sort`: sorts by inventory name so template output stays consistent across runs.
- `hostvars[name]`: gets the variable set for each host in the group.
- `get('ansible_host', name)`: uses the connection address if set, otherwise falls back to the inventory name. This works only when that name resolves on the target system.
- `get('app_port', 8080)`: gets each host's port if present; fallback `8080` is purely an example rule.

In real configurations, you may need a dedicated backend address instead of `ansible_host`, especially when Ansible connects via a bastion or management interface. In that case, declare `backend_address`/`backend_port` in inventory and use variables designed specifically for application traffic.

### Notes When Using Templates

The template above only **renders text content from inventory**. To write the file onto a target machine, you need a playbook using `ansible.builtin.template` with appropriate path, permissions, and user. That step can modify the system, so preview it with `--check --diff` in a test environment and manage privilege escalation properly.

Never include passwords, tokens, or sensitive data in `debug` blocks or template logs. Variables read via `hostvars` can also contain secrets; manage them with Ansible Vault or a secrets management system and configure `no_log` for tasks handling sensitive data.

## 8. Complete Lab Playbook: Observing All Four Magic Variables

Create `inspect-magic.yml`:

```yaml
---
- name: Observe inventory and magic variables
  hosts: web
  gather_facts: false

  tasks:
    - name: Current host and groups
      ansible.builtin.debug:
        msg:
          - "inventory_hostname={{ inventory_hostname }}"
          - "group_names={{ group_names | sort }}"
          - "ansible_host={{ hostvars[inventory_hostname].get('ansible_host', inventory_hostname) }}"

    - name: List of web hosts
      ansible.builtin.debug:
        msg:
          - "Web members={{ groups['web'] | sort }}"
          - "Web host count={{ groups['web'] | length }}"

    - name: Database variables from inventory
      ansible.builtin.debug:
        msg:
          - "DB inventory name=db01"
          - "DB address={{ hostvars['db01']['ansible_host'] }}"
          - "DB port={{ hostvars['db01']['db_port'] }}"

    - name: Print web endpoints from hostvars
      ansible.builtin.debug:
        msg: >-
          {{
            (groups['web'] | sort)
            | map('extract', hostvars, 'ansible_host')
            | list
          }}

    - name: Verify lab values
      ansible.builtin.assert:
        that:
          - inventory_hostname in groups['web']
          - "'web' in group_names"
          - "'db01' in groups['database']"
          - "(hostvars['web01']['app_port'] | int) == 8080"
          - "(hostvars['web02']['app_port'] | int) == 8081"
          - "(hostvars['db01']['db_port'] | int) == 5432"
        fail_msg: "Inventory does not match example."
        success_msg: "All four magic variables work properly with inventory."
```

Run from the directory containing both files:

```bash
ansible-playbook -i inventory.yml inspect-magic.yml
```

The tasks only use `ansible.builtin.debug` and `ansible.builtin.assert`. These are logic-checking actions on the control node; **example IPs do not need real reachable hosts**, and no modules modify remote hosts.

Expected results:

| Task | On `web01` | On `web02` |
| --- | --- | --- |
| `inventory_hostname` | `web01` | `web02` |
| `group_names` | Contains `web` and `monitored` | Contains `web` |
| `groups['web']` | Contains `web01`, `web02` | Contains `web01`, `web02` |
| `hostvars['db01']['ansible_host']` | `198.51.100.20` | `198.51.100.20` |
| `hostvars['web01']['app_port']` | `8080` | `8080` |
| `hostvars['web02']['app_port']` | `8081` | `8081` |

Notice the difference: `inventory_hostname` and `group_names` vary **by current host**; `groups['web']` and `db01`'s inventory variables can be referenced identically from both hosts. That is how a template on one machine builds a backend list from the remaining machines.

**Regarding real execution:** When using modules that execute on managed nodes (such as `setup`, `command`, `template`), real target machines must have connectivity, permissions, and a compatible Python environment. Succeeding with `debug` and `assert` in the lab does not prove SSH works.

## 9. `hostvars` and System Facts of Other Hosts

One of the most common mistakes is assuming that having `hostvars['db01']` means all OS properties of `db01` are already known to Ansible.

For example:

```jinja2
{{ hostvars['db01']['ansible_facts']['distribution'] }}
```

This expression requires the `distribution` value in `db01`'s facts. If `db01` has not had facts gathered in the current run and has no cached facts, it may be undefined and cause the task to fail.

### 9.1. Using Inventory Vars When Only Address and Port Are Needed

If you only need to connect to the database:

```jinja2
db_host={{ hostvars['db01']['ansible_host'] }}
db_port={{ hostvars['db01']['db_port'] }}
```

This is inventory data; you do not need to enable fact gathering for `db01`.

### 9.2. Gathering Facts Before Referencing Them

In an environment with real managed nodes and valid connectivity, you can structure a two-play playbook:

```yaml
---
- name: Gather database facts first
  hosts: database
  gather_facts: true
  tasks:
    - name: Display database inventory name
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}"

- name: Use database facts on web hosts
  hosts: web
  gather_facts: false
  tasks:
    - name: Check database distribution
      ansible.builtin.debug:
        msg: >-
          Database OS:
          {{ hostvars['db01']['ansible_facts']['distribution'] }}
```

The order of the two plays ensures `db01` has its facts gathered **before** web tasks reference them. This example requires SSH or a suitable connection to `db01` and Python for the `setup` module on Linux. Do not use the documentation-only IPs from Section 2 to run this example.

If you run with `--limit web`, the first play targeting `database` may not execute, leaving `db01` without facts. Therefore, when validating cross-host facts, inspect **play order, host limits, `gather_facts`, and fact caching**.

### 9.3. Fact Caching

By default, facts are stored in memory for the Ansible run and do not persist across separate invocations. If a persistent cache plugin is configured, a later run can read facts gathered previously for a host, even if the current play does not run directly on that host.

Using cached facts requires controlling **freshness**: application IPs, network interfaces, OS versions, or resources can change. Both inventory vars and system facts can become stale; choosing the right source depends on your goal. When you need real-time state, gather fresh facts from the exact host.

### 9.4. Reading Safely When Facts Are Absent

For optional information, you can provide a fallback value:

```yaml
- name: Display distribution if facts are available
  ansible.builtin.debug:
    msg: >-
      {{
        hostvars['db01'].get('ansible_facts', {}).get(
          'distribution', 'Facts not gathered yet'
        )
      }}
```

The first requirement remains that **host `db01` must exist in the inventory**. If the host could be absent, check membership first rather than accessing `hostvars['db01']` directly.

Do not use fallbacks for mandatory data tied to configuration safety. For example, if package selection depends on the exact OS, fail with `assert` when the fact is missing rather than guessing a distribution.

Documentation: [Facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html) and [Cache plugins](https://docs.ansible.com/projects/ansible/latest/plugins/cache.html).

## 10. Impact of `--limit`, `serial`, Delegation, and Play Variables

The following cases determine how data behaves when operating multiple hosts.

### 10.1. `--limit` Selects Hosts to Run, Not Removing Others from Inventory

Example:

```bash
ansible-playbook -i inventory.yml inspect-magic.yml \
  --limit web01
```

Here, only tasks for `web01` execute. However, `groups['web']` still contains both `web01` and `web02`, and `hostvars['db01']['db_port']` can still be read from inventory. This distinction lets you configure a host based on the full-system topology even during a limited rollout.

When you only want the hosts selected for a specific deployment batch, use `ansible_play_hosts_all`, `ansible_play_hosts`, or `ansible_play_batch` instead of defaulting to `groups`.

### 10.2. `serial` Splits a Play into Batches

Example play using `serial`:

```yaml
- name: Run one host at a time
  hosts: web
  serial: 1
  gather_facts: false
  tasks:
    - name: Compare inventory list and batch
      ansible.builtin.debug:
        msg:
          - "Web group: {{ groups['web'] }}"
          - "Current batch: {{ ansible_play_batch }}"
```

With `serial: 1`, `ansible_play_batch` holds only one host at a time, while `groups['web']` still describes both hosts in the group. This helps during rolling updates: group topology stays unchanged while the active host set shifts per batch.

### 10.3. `delegate_to` Does Not Change `inventory_hostname` of the Original Task

Conceptual example:

```yaml
- name: Print original host identity from a delegated task
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - "%s\n"
      - "host={{ inventory_hostname }}, groups={{ group_names | join(',') }}"
  delegate_to: localhost
  register: original_host_identity
  changed_when: false

- name: View result from delegated command
  ansible.builtin.debug:
    var: original_host_identity.stdout
```

This example illustrates a POSIX control node with `/usr/bin/printf`. When a task is delegated to another host using `delegate_to`, **`inventory_hostname` and `group_names` still reflect the play's original host**, without automatically changing to `localhost`'s name and groups. We use `command` here because `debug` runs on the control node and does not actually delegate a connection. Some connection context variables are evaluated for the delegated host; do not assume all variables keep the same source.

If your goal is to gather facts **for the delegated host**, understand the `delegate_facts: true` option and how facts are stored on the intended host. Using `delegate_to` alone does not ensure facts are assigned to the host you expect in `hostvars`.

### 10.4. Play/Task Variables Do Not Automatically Become Host Vars of All Hosts

A play having:

```yaml
vars:
  deployment_window: "night"
```

can use `{{ deployment_window }}` inside the play's tasks. However, `deployment_window` is a **play-level variable**; do not assume `hostvars['db01']['deployment_window']` exists when `db01` is outside the play. If needed across hosts, place the value in inventory host/group vars, pass it via explicit parameters, or store it using a mechanism matching the data scope.

Similarly, `register` and `set_fact` have creation timing and host-level scope; data from a task that has not run on another host will not magically appear in `hostvars`.

## 11. Validating Inventory Data Before Changing Configuration

For real playbooks, validate topology and critical variables right on the control node before running configuration tasks.

### 11.1. Inspecting with `ansible-inventory`

```bash
# View groups and members
ansible-inventory -i inventory.yml --graph

# View merged variables of each host
ansible-inventory -i inventory.yml --host web01 --yaml
ansible-inventory -i inventory.yml --host db01 --yaml

# View full inventory
ansible-inventory -i inventory.yml --list --yaml
```

`--host` lets you inspect a host's inventory variables. It does not simulate all play-level or task-level variables or ungathered facts. With dynamic inventory sources, output also depends on plugins, access permissions, and caching.

### 11.2. Using `assert` to Block Misconfigured Inventories

Create `validate-inventory.yml`:

```yaml
---
- name: Verify topology and variables from inventory
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Check important groups and hosts
      ansible.builtin.assert:
        that:
          - "'web' in groups"
          - "'database' in groups"
          - "(groups['web'] | sort) == (['web01', 'web02'] | sort)"
          - "'db01' in groups['database']"
          - "'web01' in hostvars"
          - "'web02' in hostvars"
          - "'db01' in hostvars"
        fail_msg: "Missing required group or host."

    - name: Check connection variables and service ports
      ansible.builtin.assert:
        that:
          - "hostvars['web01'].get('ansible_host') == '192.0.2.10'"
          - "hostvars['web02'].get('ansible_host') == '192.0.2.11'"
          - "hostvars['db01'].get('ansible_host') == '198.51.100.20'"
          - "(hostvars['web01'].get('app_port', 0) | int) == 8080"
          - "(hostvars['web02'].get('app_port', 0) | int) == 8081"
          - "(hostvars['db01'].get('db_port', 0) | int) == 5432"
        fail_msg: "hostvars values do not match expectations."
```

Run:

```bash
ansible-playbook -i inventory.yml validate-inventory.yml
```

These checks validate **the exact lab dataset**; in real deployments, replace them with checks suited to your environment. The playbook runs on the control node and does not require connectivity to the example IP addresses.

You can use the same pattern to verify backend counts, unique inventory IDs, target address presence, valid port ranges, and mandatory groups before running roles. With secret data, never print full `hostvars` in logs.

### 11.3. Previewing Scope and Changes

```bash
ansible-playbook -i inventory.yml inspect-magic.yml --list-hosts

# Only for playbooks that actually contain configuration tasks:
ansible-playbook -i <real-inventory> <real-playbook>.yml \
  --limit <test-host> --check --diff
```

The second command is a **template**; replace `<...>` placeholders before running. `--check` and `--diff` help verify changes prior to applying them, though not all modules simulate everything completely; `--diff` may expose sensitive content.

## 12. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `hostvars['192.0.2.10']` is undefined | `hostvars` keys are inventory names, here `web01` | Use `hostvars['web01']` and read `ansible_host` inside |
| `inventory_hostname` does not match OS hostname | Inventory uses an alias; OS has another hostname | Distinguish from `ansible_facts['hostname']` |
| `'web' in group_names` check fails unexpectedly | Host is not in the group, or thinking of delegated host's groups | Inspect `ansible-inventory --graph` and original host context |
| `groups['canary']` fails with undefined error | Optional group does not exist | Use `groups.get('canary', [])` or `assert` if mandatory |
| Ran `--limit web01`, yet `groups['web']` still includes `web02` | `groups` reflects the overall inventory | Use `ansible_play_hosts` or `ansible_play_batch` as needed |
| Cannot read `hostvars['db01']['ansible_facts']['distribution']` | `db01` facts not gathered/cached or play was limited | Gather facts on right host and order; check cache and `--limit` |
| One host appears in multiple groups | Normal group membership | Do not treat as a duplicate physical host just because `--graph` prints two branches |
| One machine appears under two inventory names | Two distinct host keys share `ansible_host` | Standardize inventory names; watch for duplicate operations |
| Template generates wrong backend address | Used `inventory_hostname` instead of network endpoint, or `ansible_host` is a management IP | Use dedicated backend variables as intended |
| Delegated task prints unexpected group | `group_names` follows original host, ignoring delegation | Look up target host's groups explicitly via inventory/vars |
| Playbook logic fails using another host's variable | `hostvars` holds inventory vars, not necessarily play vars/facts depending on context | Scope variables properly; verify data availability timing |
| `ansible-inventory` shows right value, yet runtime template differs | Play/task vars, role vars, `set_fact`, or `-e` can override variables | Check effective value right in the task and variable precedence |
| Printing full `hostvars` leaks secrets | Passwords/tokens exist in host variables | Debug only needed fields, use Vault/secrets manager, control logs |

Short diagnostic workflow: verify **inventory source** → inspect groups with `--graph` → inspect host vars with `--host` → verify whether data is a gathered/cached system fact → debug **only non-sensitive fields** at the relevant task.

## 13. Comprehensive Practice Exercises

### Exercise 1: Reading Inventory Structure

From `inventory.yml` in Section 2, predict and then verify:

1. `inventory_hostname` on `web01` and `web02`.
2. Values that may appear in `group_names` for `web01`.
3. Lists `groups['web']` and `groups['monitored']`.
4. Values of `hostvars['db01']['db_port']` and `hostvars['web02']['app_port']`.
5. Why `hostvars['198.51.100.20']` is not the way to look up `db01` in the sample inventory.

Run `inspect-magic.yml` to cross-check. Do not assume ordering of `group_names` or host lists when only set membership matters.

### Exercise 2: Changing Groups and Observing Results

Add `web02` to the `monitored` group:

```yaml
monitored:
  hosts:
    web01:
    web02:
    db01:
```

Then re-run:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml inspect-magic.yml
```

Explain what changes in `web02`'s `group_names`, in `groups['monitored']`, and in `inventory_hostname`. Prediction: only membership changes; each host's inventory name stays the same.

### Exercise 3: Updating Endpoints

Change `web02.app_port` from `8081` to `9091` in the inventory, then:

- Check `ansible-inventory --host web02 --yaml`.
- Predict the `server` line in `templates/upstream.conf.j2`.
- Update the assertion in `validate-inventory.yml` if this change is intentional, then re-run local validation.

This exercise reinforces that `groups` describes **the list of hosts**, while `hostvars` holds **each host's information**. Templates combine both to generate consistent configs.

### Exercise 4: Understanding Fact Limitations

Without real machines, explain:

- Why `hostvars['db01']['db_port']` can be read when `gather_facts: false`?
- Why `hostvars['db01']['ansible_facts']['distribution']` might not be readable?
- Does a prior play that gathered facts for `db01` let a subsequent play read `db01`'s OS? What conditions could still leave the data absent?
- When running `--limit web01`, why can't you assume `db01`'s facts are present by default?

### Self-Check Questions

1. What is the difference between `inventory_hostname`, `ansible_host`, and `ansible_facts['hostname']`?
2. Why is `group_names` suitable for conditionals targeting the current host?
3. When listing all members of `database`, should you use `group_names` or `groups`?
4. Does `hostvars` use inventory names or SSH addresses as keys?
5. Can you access another host's inventory vars before connecting to it? Why?
6. When is fact gathering or fact caching required to use data from another host?
7. Why can `groups['web']` contain more hosts than `ansible_play_batch`?
8. When using `delegate_to`, which host do `inventory_hostname` and `group_names` reflect?
9. How do you avoid undefined errors when an optional group or host does not exist?
10. When templating backends, why should you distinguish the management address `ansible_host` from the application address?

**Completion criteria:** You can correctly identify hosts and groups in inventory, read variables of other hosts, explain when system facts are not yet ready, and use `groups` + `hostvars` to generate configuration data without hardcoding host lists.

## References

- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Special Variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html)
- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Working with playbooks: variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible — Cache plugins](https://docs.ansible.com/projects/ansible/latest/plugins/cache.html)
- [Ansible — Delegating tasks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_delegation.html)
