# Using `all`, `ungrouped`, and Host Aliases in Ansible Inventory

## 1. Why Understand These Three Concepts?

In Ansible, an **inventory** is the data source defining managed machines (*managed nodes*), machine groups, and associated variables. When running a playbook, Ansible uses the inventory to select hosts via `hosts`, retrieve connection information, and supply variables to tasks, roles, and Jinja2 templates.

Three concepts are very easy to confuse when starting to manage multiple machines:

- **`all`** is the special group containing **every host in the inventory**.
- **`ungrouped`** is the special group containing hosts **not belonging to any group other than `all`**.
- **Host alias** is the logical identifier name of a host in the inventory; the address used to connect can be set separately via the `ansible_host` variable.

Understanding these concepts properly helps you control playbook scope, spot uncategorized machines, organize variables by group, and avoid accidentally running tasks on the same machine multiple times.

| Concept | Question answered | Example |
|---|---|---|
| `all` | Which hosts currently exist in the inventory? | `web01`, `web02`, `db01`, `jump01` |
| `ungrouped` | Which hosts have not been assigned to any functional group? | `jump01` does not yet belong to `web` or `db` |
| Host alias | What logical name does Ansible call this machine? | `web01` |
| `ansible_host` | Which address does Ansible use to connect to the host? | `192.0.2.11` |

**Note:** `all` and `ungrouped` are default groups managed by Ansible. They are part of the inventory model, not names invented by operators for a specific application.

## 2. The `all` Group: Collection of All Hosts

Every host declared in the inventory is a member of the `all` group. This holds true whether the host is declared directly under `all.hosts` or inside child groups such as `web`, `database`, or `monitoring`.

Example YAML inventory:

~~~yaml
# inventory.yml
all:
  vars:
    ansible_user: deploy
  hosts:
    jump01:
      ansible_host: 192.0.2.30
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
    database:
      hosts:
        db01:
          ansible_host: 192.0.2.21
~~~

This inventory has four hosts:

| Inventory host | Functional group | In `all`? | In `ungrouped`? |
|---|---|---|---|
| `web01` | `web` | Yes | No |
| `web02` | `web` | Yes | No |
| `db01` | `database` | Yes | No |
| `jump01` | No functional group yet | Yes | Yes |

Placing `jump01` under `all.hosts` **does not exclude hosts under `all.children` from `all`**. All four hosts belong to this group.

Logical relationship diagram:

~~~mermaid
flowchart TD
    ALL["all: web01, web02, db01, jump01"]
    ALL --> WEB["web"]
    ALL --> DB["database"]
    ALL --> UNG["ungrouped"]
    WEB --> W1["web01"]
    WEB --> W2["web02"]
    DB --> D1["db01"]
    UNG --> J1["jump01"]
~~~

The groups in the diagram represent **membership relationships**. `ungrouped` is computed based on whether a host belongs to any other group, rather than requiring manual declaration of each host inside it.

### Using `all` to Select Machines

The command:

~~~bash
# List hosts belonging to the entire inventory
ansible -i inventory.yml all --list-hosts
~~~

lists `web01`, `web02`, `db01`, and `jump01`. A playbook:

~~~yaml
- name: Check basic info across the entire inventory
  hosts: all
  gather_facts: false
  tasks:
    - name: Display inventory host name
      ansible.builtin.debug:
        msg: "Inventory host: {{ inventory_hostname }}"
~~~

applies the debug task to every selected host. The example uses the `debug` module and disables fact gathering to focus on illustrating host selection; other plays may require real connections and appropriate privileges.

**Be cautious with `hosts: all`:** this is a very broad scope. If the inventory contains production, staging, database, and bastion machines, the play can select all of them. Only use `all` when the task genuinely applies to every machine, or restrict the scope explicitly at runtime.

## 3. The `ungrouped` Group: Identifying Uncategorized Hosts

**`ungrouped` contains hosts that do not belong to any group other than `all`.** This group is useful when auditing inventory quality or handling new machines not yet placed into functional groups.

In the example above:

- `jump01` is under `all.hosts` and not in `web` or `database`, so it belongs to `ungrouped`.
- `web01` is in `web`, so it does not belong to `ungrouped`, even though `web01` still belongs to `all`.
- `db01` is in `database`, so it does not belong to `ungrouped` either.

To add `jump01` to a new group, you can add the following beneath the existing `all.children`:

~~~yaml
# Add under all.children (keeping existing web and database groups)
bastion:
  hosts:
    jump01:
      ansible_host: 192.0.2.30
~~~

Then `jump01` no longer belongs to `ungrouped`. This addition does not replace the `web` and `database` groups or the already declared hosts.

The determining condition is not YAML line position, but **whether the host belongs to any group other than `all`**. A host can belong to multiple groups; belonging to at least one additional group removes it from `ungrouped`.

### Checking Uncategorized Hosts

~~~bash
# View groups and hosts belonging to each group
ansible-inventory -i inventory.yml --graph

# List only hosts not belonging to any other functional group
ansible -i inventory.yml ungrouped --list-hosts
~~~

With the example inventory, the second command lists `jump01`. If you have grouped all hosts, `ungrouped` may be empty; that does not mean `all` is empty.

A play selecting only ungrouped hosts:

~~~yaml
- name: Detect ungrouped hosts
  hosts: ungrouped
  gather_facts: false
  tasks:
    - name: Notify about hosts needing categorization
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} is currently in the ungrouped group"
~~~

This play is meant for inventory auditing. Do not assume `ungrouped` is a stable application group like `web` or `database`; its membership changes as inventory grouping changes.

### Mistake: Using `ungrouped` to Mean “Not Web”

`ungrouped` **is not equivalent** to the set of “all hosts not in the `web` group”. For example, `db01` is not in `web`, but it is in `database`, so it is **not** in `ungrouped`.

When the true goal is to select hosts not in `web`, use a negated host pattern:

~~~bash
# List hosts in all that do not belong to web
ansible -i inventory.yml 'all:!web' --list-hosts
~~~

With the sample inventory, the result includes `db01` and `jump01`. Putting the pattern in single quotes helps Bash pass special characters as intended; quoting syntax may vary by shell.

## 4. Host Aliases: Separating Ansible Identifiers from Connection Addresses

In an inventory, a key under `hosts` is the **host name Ansible uses as an identifier**. This name is often called the inventory hostname or host alias. It does not have to match the OS hostname, IP address, or reachable DNS name.

Example:

~~~yaml
all:
  children:
    web:
      hosts:
        frontend_blue:
          ansible_host: 192.0.2.11
          ansible_user: deploy
          ansible_port: 22
        frontend_green:
          ansible_host: web-green.example.test
          ansible_user: deploy
~~~

Here:

- `frontend_blue` and `frontend_green` are **aliases used in Ansible**.
- `ansible_host` is the **address/IP or DNS Ansible uses when connecting**.
- `ansible_user` specifies the connection account.
- `ansible_port` specifies the connection port when it differs from the default.

This separation makes the inventory's intent clear: logical names can reflect deployment roles or slots, while connection addresses can vary by environment.

**The `192.0.2.x` addresses and `example.test` domain in this lesson are documentation data**, not real servers. To test connectivity, replace them with valid addresses and authentication credentials.

### Commonly Confused Names

| Name/variable | Meaning | Example |
|---|---|---|
| `inventory_hostname` | Host name as declared in the inventory | `frontend_blue` |
| `ansible_host` | Connection target for the host, if declared | `192.0.2.11` |
| `inventory_hostname_short` | Short part of the inventory hostname | `node01` from `node01.example.test` |
| `ansible_facts['hostname']` | Machine hostname from gathered facts | `web-vm-7` |
| `ansible_user` | Account used to connect to the machine | `deploy` |

`inventory_hostname` can be used even without gathering facts. In contrast, `ansible_facts['hostname']` requires gathered fact data (usually from `gather_facts: true` or a fact-gathering task). These two values can be completely different.

Example playbook displaying the difference:

~~~yaml
- name: Compare inventory identifier and OS hostname
  hosts: web
  gather_facts: true
  tasks:
    - name: Display related names
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          connection_target: "{{ ansible_host | default(inventory_hostname) }}"
          system_hostname: "{{ ansible_facts['hostname'] }}"
~~~

In the example above, `default(inventory_hostname)` provides a fallback value when the inventory does not declare `ansible_host`; it does not alter connection settings. Enabling `gather_facts` requires connecting to the host to obtain `ansible_facts['hostname']`.

### How Aliases Affect Host Patterns

When `frontend_blue` is declared, Ansible selects the host by its **inventory alias**:

~~~bash
# Correct: use inventory hostname
ansible -i inventory.yml frontend_blue --list-hosts

# Inspect hostvars by alias
ansible-inventory -i inventory.yml --host frontend_blue
~~~

In most cases, the pattern `192.0.2.11` **does not automatically match** `frontend_blue` just because that alias has that IP in `ansible_host`. When using `hosts:` or `--limit`, prefer the names and groups declared in the inventory.

Do not create two aliases for the same address and include both in `hosts: all` if you only want to manage that machine once. Ansible treats them as **two separate logical hosts** and can apply tasks twice to the same connection target. This mistake easily causes side effects for non-idempotent tasks.

## 5. Equivalent INI Example: Distinguishing Names and Groups

Ansible also supports INI-format inventories:

~~~ini
# inventory.ini
jump01 ansible_host=192.0.2.30

[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[database]
db01 ansible_host=192.0.2.21

[all:vars]
ansible_user=deploy
~~~

In this sample:

- `jump01` is declared outside custom groups, so it belongs to `ungrouped`.
- `web01` and `web02` belong to `web`; `db01` belongs to `database`.
- All four hosts always belong to `all`.
- `[all:vars]` provides the default `ansible_user` variable for all hosts.

You do not need to manually add `[all]` or `[ungrouped]` just for Ansible to recognize the two default groups. Group and variable declarations in YAML and INI differ in syntax but serve the same host/group model.

### Two Ways to Represent the Same Host

~~~ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
~~~

~~~yaml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.11
          ansible_user: deploy
~~~

Both snippets describe the same logical host `web01` in the `web` group; only the syntax differs. When combining multiple inventory sources in the same run, check whether host names are redefined or variables are merged unintentionally.

## 6. Variables Attached to `all`, `ungrouped`, and Aliases

Placing variables at the right level lets many hosts share configuration while allowing customization when needed:

~~~text
ansible-demo/
├── inventory.yml
├── group_vars/
│   ├── all.yml
│   ├── ungrouped.yml
│   └── web.yml
└── host_vars/
    └── web01.yml
~~~

Examples:

~~~yaml
# group_vars/all.yml
ansible_user: deploy
environment_name: staging
~~~

~~~yaml
# group_vars/ungrouped.yml
ansible_user: bootstrap
~~~

~~~yaml
# group_vars/web.yml
service_tier: frontend
~~~

~~~yaml
# host_vars/web01.yml
service_instance: blue
~~~

With the inventory from section 2, if `group_vars/all.yml` is already used, you can omit `ansible_user` from `all.vars` to avoid duplicate configuration. When no higher-precedence variable source is present:

| Host | Typical applied variables | Reason |
|---|---|---|
| `jump01` | `ansible_user: bootstrap` | Variable from `ungrouped` overrides the value in `all` |
| `web01` | `ansible_user: deploy`, `service_tier: frontend`, `service_instance: blue` | Inherits `all`, belongs to `web`, and has its own host var |
| `web02` | `ansible_user: deploy`, `service_tier: frontend` | Inherits `all` and belongs to `web` |
| `db01` | `ansible_user: deploy` | Inherits `all`, does not belong to `ungrouped` |

Note that variables do not follow one flat precedence order in every case. For instance, `host_vars` usually overrides `group_vars` of related groups, while variables in plays, tasks, roles, and `--extra-vars` have different precedence levels. The effective value depends on **source**, **scope**, and **execution context**.

### `host_vars` File Names Must Match the Alias

If the inventory uses:

~~~yaml
web01:
  ansible_host: 192.0.2.11
~~~

then by convention the host variable file is `host_vars/web01.yml`, matching the **inventory host name**, not `host_vars/192.0.2.11.yml`. This lets you change the target IP without renaming references to the logical host everywhere.

### Do Not Expose Secrets in Inventory

The examples above intentionally use only usernames and illustrative data. Do not store plaintext SSH passwords, tokens, or secret keys in inventory files or `group_vars`. For sensitive data, use Ansible Vault and appropriate secret management practices; restrict file access and log exposure as needed.

## 7. Using Groups and Aliases in Playbooks

Suppose a system needs to configure web servers using the `nginx` role while also detecting uncategorized new machines:

~~~yaml
# site.yml
- name: Configure web servers
  hosts: web
  become: true
  roles:
    - nginx

- name: Detect ungrouped hosts
  hosts: ungrouped
  gather_facts: false
  tasks:
    - name: Notify about hosts needing categorization
      ansible.builtin.debug:
        msg: "Review group assignment for {{ inventory_hostname }}"
~~~

The first play selects only `web01` and `web02`. The second play selects only `jump01`. A host belonging to `all` does not mean it is automatically selected by every play: Ansible uses the **host pattern in each play's `hosts`** to determine scope.

The playbook above assumes the `nginx` role already exists in the project or is installed according to supported Ansible structure. If you only need to practice inventory and `--list-hosts`, you do not have to configure real web servers yet.

If a host belongs to multiple groups (for example, `web` and `monitoring`), it remains one logical host in the inventory and belongs to `all` once. However, when two different plays both select that host, the host can receive tasks from both plays, exactly as the playbook is written.

### Narrowing Scope with `--limit`

~~~bash
# Select only host web01 in plays where this host already matches
ansible-playbook -i inventory.yml site.yml --limit web01

# Select only the web group
ansible-playbook -i inventory.yml site.yml --limit web

# Select only ungrouped hosts
ansible-playbook -i inventory.yml site.yml --limit ungrouped
~~~

`--limit` computes the intersection of the limited host set with each play's host set; it never adds a machine to a play it does not match. For example, `--limit web01` selects `web01` in the `hosts: web` play and does not include it in the `hosts: ungrouped` play.

## 8. Verifying Inventory and Host Names Before Running Tasks

With a newly received or updated inventory, verify using **read-only** commands first:

~~~bash
# 1. View group structure and aliases
ansible-inventory -i inventory.yml --graph

# 2. View inventory content as JSON processed by Ansible
ansible-inventory -i inventory.yml --list

# 3. View variables of a specific logical host
ansible-inventory -i inventory.yml --host web01

# 4. Compare host sets
ansible -i inventory.yml all --list-hosts
ansible -i inventory.yml ungrouped --list-hosts
ansible -i inventory.yml web --list-hosts

# 5. Preview which hosts a playbook will select
ansible-playbook -i inventory.yml site.yml --list-hosts
~~~

`ansible-inventory --list` and `--host` can display inventory variable values, including sensitive data if you declared any. Only view and store results in an appropriate environment.

To illustrate using these special variables directly inside a play, you can use a short play:

~~~yaml
- name: Inspect related groups
  hosts: all
  gather_facts: false
  tasks:
    - name: Display current host name and groups
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          member_of: "{{ group_names }}"

    - name: Count hosts in the two default groups
      ansible.builtin.debug:
        msg:
          total_hosts: "{{ groups['all'] | length }}"
          ungrouped_hosts: "{{ groups.get('ungrouped', []) | length }}"
      run_once: true
~~~

`groups` is a lookup table of inventory groups and their members. `group_names` is the list of groups for the **currently processed host**, excluding `all`. With this example, `groups['all']` has four elements and `groups['ungrouped']` has one element. `run_once` prints the summary information in a single task run in basic cases.

When ready to apply real configuration, check syntax and test on a small host set first:

~~~bash
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --limit web01 --check --diff
~~~

`--check` and `--diff` help predict changes when modules support them; they do not replace full testing on real machines or a staging environment.

## 9. Common Pitfalls and How to Identify Them

| Situation | Common cause | Resolution |
|---|---|---|
| `hosts: all` selects bastion and database too | `all` contains every inventory host | Select a specific functional group or use `--limit` |
| `ungrouped` is empty even with many hosts | All hosts belong to at least one other group | Check `--graph`; this is usually normal |
| `ungrouped` still contains a host "already in all" | `all` does not count as another functional group | Add the host to a proper group, such as `bastion` |
| `ungrouped` does not contain `db01` though it's not in `web` | `db01` already belongs to `database` | Use pattern `all:!web` if you want the "not in web" set |
| `--limit 192.0.2.11` does not select `web01` | Patterns normally match inventory hostnames/groups | Use `--limit web01` |
| IP changes but host vars still take effect | Host vars are tied to alias `web01` | Expected behavior when the logical name stays the same |
| Two aliases share `ansible_host`, causing machine to run tasks twice | Ansible treats two aliases as two logical hosts | Standardize host names, remove unnecessary duplicate aliases |
| `inventory_hostname` differs from machine hostname | Alias was chosen independently of OS hostname | Use facts if you actually need the OS hostname |
| `group_vars/ungrouped.yml` has no effect on `web01` | `web01` already belongs to `web` | Place variable in `web`, `all`, or host vars as needed |
| `web01` missing from `ansible --list-hosts` | Wrong inventory source or wrong host pattern | Check `-i`, `--graph`, and alias name |

## 10. Mini Lab: Testing the Effect of Grouping

You can practice with the illustrative data in section 2 **without needing SSH connectivity**:

1. Create `inventory.yml` containing `web01`, `web02`, `db01`, and `jump01` as in the example.
2. Run `ansible-inventory -i inventory.yml --graph` to confirm `ungrouped` contains `jump01`.
3. Run `ansible -i inventory.yml all --list-hosts` and `ansible -i inventory.yml ungrouped --list-hosts` to compare the two host sets.
4. Add a `bastion` group with host `jump01`. You can keep `ansible_host: 192.0.2.30`; the main change is **group membership**.
5. Run the two listing commands again. `all` still includes four hosts; `ungrouped` now no longer contains `jump01`.
6. Use `ansible-inventory -i inventory.yml --host web01` to confirm alias `web01` maps to `192.0.2.11`.
7. Try `ansible -i inventory.yml web01 --list-hosts` and compare with a pattern using the IP to verify the difference between **identifier** and **connection address**.

Through this exercise, you can explain in your own words: **`all` answers “what is in the entire inventory?”, `ungrouped` answers “which hosts are not in any other group?”, and host alias answers “what does Ansible call the host?”**. When these three concepts are used properly, playbooks, roles, and environment variables select the right machines and preserve their meaning even when connection addresses change.
