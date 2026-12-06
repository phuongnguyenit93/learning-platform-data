# Organizing Hosts, Groups, Parent Groups, and Child Groups in Ansible Inventory

## 1. Purpose of Organizing an Inventory

An **inventory** is the data source that tells Ansible which systems are managed, how to identify them, and which machines should receive the same tasks. On the control node, Ansible reads the inventory before executing an ad hoc command or playbook. A well-structured inventory enables accurate host set selection, policy-based variable sharing, and scaling management from a few machines to hundreds.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** track, inventory connects directly to the upcoming topics: SSH/WinRM connectivity, host selection in playbooks, Jinja2 variables, distributing roles and collections, managing secrets with Vault, checking changes before running, and operating many machines consistently. This lesson focuses on how to represent **hosts**, **groups**, and **parent/child group** relationships.

After this lesson, you will be able to:

1. Distinguish inventory host names from actual connection addresses, and understand the implicit groups `all` and `ungrouped`.
2. Declare hosts and groups in INI or YAML format.
3. Organize parent/child groups by environment, role, and location; understand that a group can belong to multiple parent groups.
4. Predict which hosts are selected and which inventory variables take effect when multiple groups overlap.
5. Use `ansible-inventory` and host-listing commands to inspect the structure before running a playbook.

## 2. What Are Hosts, Groups, and Inventory Sources?

| Concept | Meaning | Example |
| --- | --- | --- |
| **Host** | A target machine object recognized by Ansible via its inventory name; usually maps to a server or device | `web01`, `db01` |
| **Host alias** | Logical name written in the inventory, used in patterns and `inventory_hostname` | `web01` |
| **Connection address** | DNS/IP used by the connection plugin; can be declared via `ansible_host` | `192.0.2.11` |
| **Group** | Collection of hosts by function, environment, location, or policy | `web`, `prod`, `hanoi` |
| **Parent group** | A parent group containing all hosts of one or more child groups | `prod` contains `web_prod` and `db_prod` |
| **Child group** | A child group that has its own hosts and counts as a member of its parent group | `web_prod` is a child of `prod` |
| **Inventory source** | INI/YAML file, directory of multiple sources, or dynamic inventory plugin supplying hosts/groups | `inventory.ini`, `inventory.yml` |

Example:

```ini
[web]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

Ansible selects hosts by the name `web01` or by the group `web`. `ansible_host` is the address to connect to; it **does not automatically replace the inventory name**. If a playbook specifies `hosts: web01`, Ansible targets the host alias `web01`.

Addresses in the `192.0.2.0/24` range in this lesson are for documentation and illustration only, not real machines. When practicing, replace them with IPs/DNS names of an environment you are authorized to manage.

### Two Implicit Groups: `all` and `ungrouped`

Ansible automatically provides:

- `all`: contains **all hosts** in the inventory, including hosts inside multi-level child groups.
- `ungrouped`: contains hosts **not belonging to any other regular group**, meaning they only belong to `all` and this implicit group.

For example, in an INI file:

```ini
ops01 ansible_host=192.0.2.50

[web]
web01 ansible_host=192.0.2.11
```

`ops01` belongs to `all` and `ungrouped`; `web01` belongs to `all` and `web`. Ansible may omit `all` and `ungrouped` in certain group-list variables because they are implicit groups. Do not create business groups named `all` or `ungrouped` expecting them to behave like arbitrary custom groups.

## 3. Group Design Thinking: By “What”, “Where”, and “When”

A real-world system has multiple classification dimensions:

| Classification dimension | Example groups | Question answered |
| --- | --- | --- |
| Role/function | `web`, `database`, `monitoring` | Which machines run the web server, database, or monitoring service? |
| Environment | `prod`, `staging`, `dev` | Which machines are allowed to receive production releases? |
| Location | `hanoi`, `hcm`, `region_apac` | Which machines receive regional DNS, NTP, or proxy settings? |
| Application/policy | `payment`, `pci_scope`, `linux` | Which machines need the same role or policy? |

**A host can belong to multiple groups**. For example, `web01` is simultaneously a web machine (`web`), part of production (`prod`), and located in a region (`hcm`). This lets playbooks target groups per objective without duplicating IP lists. Ansible still treats `web01` as **one unique host object**; overlapping membership does not automatically cause a task in the same play to run twice on that host.

When choosing group splits, keep names meaningful and stable, such as `web_prod` and `db_prod` for leaf groups. Group names should follow Ansible variable naming rules: letters, digits, and underscores; avoid spaces, hyphens, unusual characters, or all-numeric names.

## 4. Comprehensive Example: Multiple Parent Groups Sharing Child Groups

Suppose the operations team manages these hosts:

| Host | Illustrative address | Function | Environment |
| --- | --- | --- | --- |
| `web01` | `192.0.2.11` | Web server | Production |
| `web02` | `192.0.2.12` | Web server | Production |
| `db01` | `192.0.2.21` | Database | Production |
| `webstg01` | `192.0.2.31` | Web server | Staging |
| `ops01` | `192.0.2.50` | Uncategorized utility machine | No business group assigned |

We want the following relationships:

- `prod` contains `web_prod` and `db_prod`.
- `staging` contains `web_staging`.
- `web` contains `web_prod` and `web_staging`.
- `database` contains `db_prod`.

The following diagram shows **group relationships**, not a physical directory tree:

```mermaid
flowchart TB
    all["all: all hosts"]
    prod["prod"]
    staging["staging"]
    web["web"]
    database["database"]
    webprod["web_prod"]
    dbprod["db_prod"]
    webstg["web_staging"]
    web01["web01, web02"]
    db01["db01"]
    webstg01["webstg01"]
    ops["ops01 (ungrouped)"]

    all --> prod
    all --> staging
    all --> web
    all --> database
    all --> ops
    prod --> webprod
    prod --> dbprod
    staging --> webstg
    web --> webprod
    web --> webstg
    database --> dbprod
    webprod --> web01
    dbprod --> db01
    webstg --> webstg01
```

`web_prod` is a **child group of both `prod` and `web`**. Host `web01` is therefore also an indirect member of `prod` and `web`; there is no need to list that host repeatedly in both parent group declarations. This structure is a **directed acyclic graph (DAG)**: a group can have multiple parents and multiple children, but cannot loop back to itself.

### 4.1. Declaring via an INI File

Complete `inventory.ini` file:

```ini
# Host not yet in any business group
ops01 ansible_host=192.0.2.50

# Leaf groups: declare specific hosts
[web_prod]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[db_prod]
db01 ansible_host=192.0.2.21

[web_staging]
webstg01 ansible_host=192.0.2.31

# Parent groups: contain CHILD GROUP names, not IPs/hosts
[prod:children]
web_prod
db_prod

[staging:children]
web_staging

[web:children]
web_prod
web_staging

[database:children]
db_prod
```

INI syntax rules:

1. `[web_prod]` is a section containing a list of **hosts**.
2. `[prod:children]` is a section containing a list of **group names**; each line `web_prod`, `db_prod` points to an already defined child group.
3. `[prod:vars]` (see the variables section below) is a section containing **group variables**; do not place hosts here.
4. Names inside `[group:children]` must match the group names exactly. Avoid typos like `webprods` instead of `web_prod`.
5. Hosts standing outside any section, such as `ops01`, belong to `ungrouped` by default if they do not appear in any other group.

In particular, do not write:

```ini
# SEMANTICALLY WRONG: inside :children must be GROUP names
[prod:children]
web01
web02
```

The snippet above tries to treat `web01` and `web02` as **child group names**. If you want to assign hosts directly to `prod`, use `[prod]`; if you want to group web machines, use `[web_prod]` and then declare `web_prod` inside `[prod:children]`.

### 4.2. Equivalent Declaration via a YAML File

`inventory.yml` file with the same host set and group relationships:

```yaml
---
all:
  hosts:
    ops01:
      ansible_host: 192.0.2.50
  children:
    prod:
      children:
        web_prod:
          hosts:
            web01:
              ansible_host: 192.0.2.11
            web02:
              ansible_host: 192.0.2.12
        db_prod:
          hosts:
            db01:
              ansible_host: 192.0.2.21
    staging:
      children:
        web_staging:
          hosts:
            webstg01:
              ansible_host: 192.0.2.31
    web:
      children:
        web_prod: {}
        web_staging: {}
    database:
      children:
        db_prod: {}
```

In a YAML inventory, the key keywords are **`hosts`**, **`children`**, and **`vars`**. Each host or group is a key in a mapping; the colon `:` and indentation level are significant. For example, `web_prod: {}` beneath `web.children` references the `web_prod` group already declared under the `prod` branch. It is **not a new host** and does not create a duplicate group.

With YAML format, put `all` at the top level of the file, especially when declaring variables for `all`. Within a group, do not declare two duplicate `hosts:` keys or two duplicate `children:` keys in the same mapping: YAML parsers may overwrite the earlier key or raise an error; merge entries into **one** mapping.

INI is concise and convenient for small infrastructures; YAML makes nested structures, variable data types, and complex parent/child groups clearer. Both inventory formats can be used within the same ecosystem, but **each example here is a separate inventory** to avoid accidentally loading duplicate sources while practicing.

## 5. How Do Parent/Child Groups Work?

### 5.1. Bottom-Up Membership Inheritance from Child to Parent

If `prod` contains `web_prod`, and `web_prod` contains `web01`, then the `prod` pattern selects `web01`. Similarly, `web` contains `web_prod` and `web_staging`, so the `web` pattern selects both production and staging web servers.

With the example above:

| Selected pattern/group | Matching host list |
| --- | --- |
| `all` | `ops01`, `web01`, `web02`, `db01`, `webstg01` |
| `ungrouped` | `ops01` |
| `prod` | `web01`, `web02`, `db01` |
| `staging` | `webstg01` |
| `web` | `web01`, `web02`, `webstg01` |
| `database` | `db01` |
| `web_prod` | `web01`, `web02` |

A parent group does not "move" its hosts out of the child group. Membership is **expanded**: a host belonging to a child group also belongs to all of its parent groups.

### 5.2. A Host or Group Can Appear in Multiple Places

What is valid:

- `web01` belongs to `web_prod` and is also directly assigned to a regional group like `hcm`.
- `web_prod` has two parents: `prod` and `web`.
- `web01` is defined multiple times across inventories from different sources.

Ansible maintains a single logical host/group object by name. Repeated declarations can add membership or variables; **duplicate variable definitions** can be overridden according to loading order and precedence rules. Do not repeat a host entry expecting a playbook to run twice on the same machine.

What is **invalid** is creating a cycle, such as:

```ini
# Invalid relationship: a -> b -> a
[a:children]
b

[b:children]
a
```

There is no concept of an "infinite parent group" or "going up and looping back" in an inventory. If a circular relationship is detected, fix the group structure.

## 6. Variables on Hosts, Parent Groups, and Child Groups

Groups do more than **select hosts**; they also **share variables** across hosts with common traits. For example, the production environment uses one `deployment_stage` value, while the web group uses the application port `app_port`.

INI example (can be **appended** after the group declarations in `inventory.ini`):

```ini
[all:vars]
ansible_user=deploy
timezone=UTC

[prod:vars]
deployment_stage=production

[staging:vars]
deployment_stage=staging

[web:vars]
app_port=8080

[web_prod:vars]
app_port=8443
```

Then, if a specific value is needed on host `web01` alone, adjust its declaration line in `[web_prod]`:

```ini
[web_prod]
web01 ansible_host=192.0.2.11 app_port=9443
web02 ansible_host=192.0.2.12
```

Here, the precedence order **within inventory variables**, from lowest to highest, is:

```text
all
  < parent groups (prod, web)
  < child group (web_prod)
  < host variable (web01)
```

Example resolved values:

| Host | `deployment_stage` | `app_port` | Why? |
| --- | --- | --- | --- |
| `web01` | `production` | `9443` | `web01` overrides the port variable from `web_prod` and `web` |
| `web02` | `production` | `8443` | Inherited from `web_prod`, taking precedence over `web` |
| `webstg01` | `staging` | `8080` | Inherited stage from `staging`, port from `web` |
| `db01` | `production` | Not set in example | Belongs to `db_prod` and `prod`, not `web` |

The values in the table above refer to **inventory variables**; other sources such as play vars, task vars, extra vars, or CLI parameters may apply separate precedence rules when running a playbook. To verify a value at the point of use, you need to know the full execution context.

### 6.1. When Sibling Groups Declare Conflicting Variables

Because `web_prod` has two parents (`web` and `prod`), avoid assigning the same variable with conflicting values in both parent groups without a clear reason.

By default, when two groups have the same precedence level in the parent/child hierarchy, Ansible merges groups in alphabetical order by name; the value in the group processed later can override the earlier one. You can adjust this with the **`ansible_group_priority`** variable directly in the inventory source; a group with a larger number is merged later and has higher precedence among sibling groups. The default value is `1`.

Standalone example:

```yaml
all:
  children:
    a_group:
      vars:
        region: north
        ansible_group_priority: 10
      hosts:
        example01:
    b_group:
      vars:
        region: south
      hosts:
        example01:
```

With `ansible_group_priority: 10` on `a_group`, `example01`'s inventory variable `region` is taken from `a_group`, even though `b_group` comes later alphabetically. The `ansible_group_priority` variable must be declared **in the inventory source** because it is needed while loading data; do not place it in `group_vars/` expecting it to control load order.

Note that Ansible defaults to **overriding** when variable names collide rather than arbitrarily merging two maps. For complex dictionary variables, check the variable precedence rules and hash merge behavior of the Ansible version you are using.

### 6.2. When to Use `group_vars` and `host_vars`?

When an inventory grows large, instead of stuffing many variables into `[group:vars]` or `vars:`, you can split them out into YAML files:

```text
ansible-project/
├── inventory.yml
├── group_vars/
│   ├── all.yml
│   ├── prod.yml
│   ├── web.yml
│   └── web_prod.yml
├── host_vars/
│   └── web01.yml
└── site.yml
```

Illustrative content for `group_vars/web_prod.yml`:

```yaml
---
app_port: 8443
```

File names must match the **group/host name in the inventory**. The `host_group_vars` plugin locates these files relative to the inventory source or playbook directory according to Ansible's rules. If using multiple inventory sources, multiple variable directories, or other variable plugins, loading order and precedence can become more complex; verify the final result with `ansible-inventory --host` and, when needed, a controlled debug playbook.

Do not store plaintext passwords, SSH private keys, or tokens in inventory files or `group_vars`. For sensitive data, use Ansible Vault or a secret manager; avoid printing sensitive variables in inventory inspection commands and CI logs.

## 7. Selecting Host Sets Using Groups and Patterns

A group in the inventory can be used directly in `hosts:` inside a playbook, in an `ansible` command, or in `--limit` during deployment:

```yaml
---
- name: View production web list
  hosts: "web:&prod"
  gather_facts: false
  tasks:
    - name: Print host name and host groups
      ansible.builtin.debug:
        msg: "Host={{ inventory_hostname }}; groups={{ group_names | join(', ') }}"
```

This is an example to display inventory metadata; `debug` does not deploy configuration to target machines. Combining `web` and `prod` with `&` selects only web servers belonging to production.

| Pattern | Meaning on the example inventory |
| --- | --- |
| `all` | All hosts, including `ops01` |
| `web` | All production and staging web servers |
| `prod` | Production machines (web + database) |
| `web:&prod` | Intersection of the two sets: `web01`, `web02` |
| `web:!staging` | Web hosts not in staging: `web01`, `web02` |
| `prod:staging` | Union of the two sets: `web01`, `web02`, `db01`, `webstg01` |
| `web01` | Only host alias `web01` |

In Ansible patterns, `:` or a comma represents union, `:&` represents intersection, and `:!` represents exclusion. In shells that treat `!` or `&` specially, **enclose the pattern in quotes** so the shell passes it literally to Ansible.

Example playbook managing Nginx by the web group:

```yaml
---
- name: Configure Nginx for the web group
  hosts: web
  become: true
  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present
```

With `hosts: web`, the task targets `web01`, `web02`, and `webstg01`. To deploy first on production web servers, you can change `hosts: "web:&prod"` or specify `--limit web_prod` at runtime. In practice, start with `--list-hosts`, then `--syntax-check`, `--check`, and `--diff` where modules support them, before allowing real changes.

## 8. Verifying Structure Without Connecting to Hosts

A strength of inventory is that you can inspect **hosts/groups and variables before running tasks**. The commands below run on a **control node** with `ansible-core`; you only need to create one of the two files `inventory.ini` or `inventory.yml` from section 4.

### 8.1. Viewing the Group Relationship Tree

```bash
ansible-inventory -i inventory.ini --graph

# Include variables (use only when sure output will not expose sensitive data)
ansible-inventory -i inventory.ini --graph --vars
```

`--graph` output illustrates parent groups, child groups, and hosts. Because a group can have multiple parents, the same group/host name may appear on multiple branches of the displayed graph; that **does not** mean duplicate machines were created.

### 8.2. Viewing the Entire Inventory and a Single Host

```bash
# Export resolved inventory as JSON data
ansible-inventory -i inventory.ini --list

# View inventory variables applied to a single host
ansible-inventory -i inventory.ini --host web01

# Check whether the YAML inventory has the same structure
ansible-inventory -i inventory.yml --graph
```

With `--host web01`, if you added the variables from section 6, you will see output reflecting the merged inventory variables across groups/hosts. Returned values also depend on enabled plugins and variable sources. Do not publish `--list` or `--host` output when it may contain decrypted secrets or sensitive infrastructure details.

### 8.3. Listing Hosts for a Pattern Before Running

```bash
ansible -i inventory.ini web --list-hosts
ansible -i inventory.ini prod --list-hosts
ansible -i inventory.ini 'web:&prod' --list-hosts
ansible -i inventory.ini 'web:!staging' --list-hosts
```

Expected results:

| Group/pattern command | Host count | Hosts |
| --- | ---: | --- |
| `web` | 3 | `web01`, `web02`, `webstg01` |
| `prod` | 3 | `web01`, `web02`, `db01` |
| `web:&prod` | 2 | `web01`, `web02` |
| `web:!staging` | 2 | `web01`, `web02` |

`--list-hosts` does not require SSH/WinRM to target machines; it only verifies the host set Ansible selects from the inventory. Before running a playbook that changes configuration, you can use:

```bash
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --limit web_prod --list-hosts
```

These two commands assume you already have `site.yml`; they **only list** the hosts that will be used for each play without executing tasks. For a play with `hosts: web`, `--limit web_prod` narrows it down to `web01` and `web02`.

## 9. Common Mistakes When Organizing Hosts/Groups

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `prod` has no hosts | Misspelled group name in `[prod:children]` or YAML `children:`; empty child group | Use `--graph` to verify relationships; fix group name spelling |
| Playbook unexpectedly selects staging too | `hosts: web` includes `web_staging` | Select `web:&prod` or `--limit web_prod`, verify with `--list-hosts` |
| Same host appears in multiple branches of the tree | Host/group is shared among parent groups | Normal behavior of many-to-many parent relationships; ensure consistent host naming |
| One machine appears as two independent hosts | Same IP declared with two **different aliases** | Assign one canonical alias per machine unless intentionally managing two logical objects |
| Host has unexpected variable values | Conflicting values across parent, child, or host; multiple inventory sources | Use `--host`, inspect precedence order and declaration sources |
| Ansible errors on child group or group cycle | `:children` contains host names instead of groups, references nonexistent group, or circular relationship | Fix the group graph, ensuring every parent → child relationship is valid |
| YAML inventory misses hosts after editing | Bad indentation, duplicate keys, or mixing up `hosts`/`children` | Compare with sample YAML structure and run `ansible-inventory --graph` |
| INI variables cause data type errors | Variables on a host line are parsed differently from `[group:vars]` | Use YAML for typed data, or cast types explicitly when consuming variables |
| Pattern selects wrong hosts | Using IP in pattern though inventory declares aliases; confusing union and intersection | Select by inventory name, group, or valid pattern; test with `--list-hosts` |

### Distinguishing Four Easily Confused Cases

**(1) Child groups vs. child hosts:** `[prod:children]` must list **groups**, not **hosts**. To put hosts directly into `prod`, declare a `[prod]` section.

**(2) Same host in two groups vs. two aliases for the same IP:** `web01` in both `web` and `prod` is still one inventory host. However, `web01` and `production-web-01` sharing the same `ansible_host` are **two distinct logical hosts** and can be targeted as two independent objects.

**(3) Parent/child groups vs. the `group_vars` directory:** `prod` is a parent group in the inventory when it has a `children` relationship; creating `group_vars/prod.yml` only attaches variables to that group name and **does not automatically create** parent/child relationships.

**(4) Host list vs. connection permissions:** a valid inventory only tells Ansible **which hosts it intends to target**. Actually running modules on real machines also requires network routing, authentication credentials, a connection plugin, and appropriate permissions. A successful `--graph` output does not prove SSH connectivity or `become` privileges are ready.

## 10. Practice Exercise with Verification Criteria

Create an inventory file for an application with two environments `prod` and `staging`, each containing `web_*` and `db_*` groups. Then:

1. Create at least **six host aliases** in leaf groups and one host belonging only to `ungrouped`.
2. Use `:children` (INI) or `children:` (YAML) so that `prod` includes both production web and database servers; also create a `web` group gathering web servers from **both environments**.
3. Assign `deployment_stage` at the environment groups, `app_port` at the `web` group, and override `app_port` for one leaf group or one host.
4. Use `ansible-inventory --graph` to draw the group tree; verify that a leaf group is pointed to by multiple parents without creating duplicate hosts.
5. Use `--host <alias>` to observe the final variables of a host with multiple parent groups; explain the source of each value.
6. Run `ansible -i <inventory> 'web:&prod' --list-hosts` and `'web:!staging'`; verify both commands select the same production web set.
7. Rename a group or add a host to a child group; demonstrate that hosts in the parent group are updated automatically without editing the parent group's host list.

**Pass criteria:** the `--graph` diagram shows valid parent/child relationships, patterns select the exact expected host sets, multi-group hosts remain a single inventory object, and you can explain the precedence order `all` → parent group → child group → host for variables defined in the inventory.

## 11. Tips for Organizing Inventories in Large Infrastructure

As machine counts grow, prioritize **stable and operationally meaningful group naming**. Role-based groups such as `web` or `database` apply roles/collections; environment-based groups such as `prod` or `staging` restrict deployments; location-based groups support DNS, NTP, and network configuration. A leaf group can combine these dimensions through multiple parent relationships.

An inventory can be stored as a single file, multiple inventory sources in a directory, or generated by dynamic plugins from cloud infrastructure. When loading multiple sources, Ansible can merge identically named hosts/groups and apply variable precedence rules by load order; therefore, establish host-ownership conventions and inspect merged data. Even with dynamic inventory, the principles of **host, group, parent, and child** remain the same.

Before a production change, verify the host set with `--list-hosts`, inspect variables via `ansible-inventory` within appropriate security boundaries, then check syntax and dry-run with `--check`/`--diff` where modules support them. You can combine `serial` and `--limit` to reduce blast radius. Secret management using Vault/secret managers should match exact group/host names without printing secret values to inspection output.

## References

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): hosts, groups, INI/YAML formats, implicit groups, parent/child relationships, and variable inheritance.
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html): union/intersection/exclusion and pattern-based host selection.
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): dynamic inventory sources when managing many machines.
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): using `--graph`, `--host`, and `--list` to verify inventory data.
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): variable precedence order in playbooks and inventories.
