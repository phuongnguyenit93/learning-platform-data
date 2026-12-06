# The Role of Inventory in Defining Management Scope with Ansible

A system may consist of dozens of web, database, cache, and testing servers. When using Ansible to update configurations, the first question to answer is: **which machines will the tasks target?** The inventory is the foundation for answering that question explicitly and verifiably.

In Ansible, an **inventory** describes the set of managed machines or devices (*managed nodes*), their identifying names, how they are organized into groups, and the variables associated with each machine or group. Ansible combines the inventory with a *host pattern* in a playbook or ad hoc command, along with additional filters such as `--limit`, to determine the list of hosts to process.

Understanding inventory is the foundational step to using SSH connections, playbooks, roles, and collections within the right scope. It is especially important when operating many machines consistently, because a functionally well-written playbook can still cause an incident if it selects the wrong environment or machine group.

## Learning Objectives

After this lesson, you will be able to:

- Explain what information an inventory stores and its role in selecting target hosts.
- Distinguish between **inventory host name**, **connection address**, and **host group**.
- Create a static inventory using INI or YAML, grouping by function and environment.
- Understand how `hosts:`, host patterns, and `--limit` work together to narrow execution scope.
- Inspect the host list before running using `ansible-inventory`, `ansible --list-hosts`, and `ansible-playbook --list-hosts`.
- Recognize the limitations of inventory: it defines selection scope, but does not replace access control or guarantee that every task affects only those machines.

## 1. Where Does Inventory Fit in the Ansible Execution Flow?

To run a playbook, Ansible needs to know which hosts exist in the inventory source, how to select those hosts, and how to connect to them.

```text
                  Inventory source
        (INI / YAML / dynamic plugin / multiple sources)
                          |
                          v
             Hosts + groups + inventory vars
                          |
       hosts: web         |         --limit production
                 \        |        /
                  \       v       /
                   Selected host set
                          |
                          v
           Ansible connects and runs tasks
                  on the target hosts
```

Distinguish three responsibilities:

1. **Host declaration**: the inventory tells Ansible which machines can be selected.
2. **Scope selection**: `hosts:`, host patterns, and `--limit` decide which machines are processed in a specific run.
3. **Execution**: connection plugins, SSH/WinRM accounts, `become`, and modules determine how Ansible interacts with the selected machines.

Therefore, having a name in the inventory **does not mean a host will always be connected to or modified**. A host must match the host pattern and fall within the allowed scope of the run. Conversely, a selected host can still fail due to connection issues or lack of execution permissions.

## 2. Basic Components in an Inventory

| Component | Meaning | Example |
| --- | --- | --- |
| Host | Unique logical identifier name of a machine in the inventory. | `web-prod-01` |
| `ansible_host` | Actual address or DNS name used when connecting, if different from the inventory name. | `192.0.2.11` |
| Group | Collection of hosts by role, environment, or management characteristics. | `web`, `db`, `production` |
| Group membership | A host can belong to multiple groups simultaneously. | `web-prod-01` belongs to `web` and `production` |
| Host/group vars | Variables attached to a machine or group for connection and configuration. | `ansible_user=automation` |
| Inventory source | Source declaring hosts and groups. | INI/YAML file or cloud-querying plugin |

### 2.1. Static Inventory in INI

Suppose the operations team has two web servers (one production, one staging) and one production database server. Create the file `inventory/hosts.ini`:

```ini
[web]
web-prod-01 ansible_host=192.0.2.11
web-stage-01 ansible_host=192.0.2.12

[db]
db-prod-01 ansible_host=192.0.2.21

[production]
web-prod-01
db-prod-01

[staging]
web-stage-01

[all:vars]
ansible_user=automation
```

Addresses in the `192.0.2.0/24` range are reserved for documentation examples only and do not represent live machines. Replace them with real IPs or DNS names in your lab environment.

**How to read this inventory:**

- `web-prod-01`, `web-stage-01`, and `db-prod-01` are **three distinct hosts**.
- `web-prod-01` appears in both the `web` and `production` groups. This is still **one host**, not two machines.
- The `web` group describes role; the `production` and `staging` groups describe environment. These two classification dimensions can overlap.
- `ansible_host=192.0.2.11` specifies the connection address for host `web-prod-01`. Inside a playbook, `inventory_hostname` remains `web-prod-01`.
- `ansible_user=automation` is an example variable selecting the connection account; it does not mean that account automatically has administrative privileges.

Ansible automatically has the special group `all` for every host in the inventory and the group `ungrouped` for hosts not in any regular group. Therefore, you do not need to list every machine again under `[all]`. The `[all:vars]` syntax sets variables for the `all` group; the example above applies `ansible_user` to all selected hosts.

### 2.2. Same Data in YAML Format

If the development team prefers YAML, the same three hosts and four groups can be expressed as:

```yaml
# inventory/hosts.yml
all:
  vars:
    ansible_user: automation
  children:
    web:
      hosts:
        web-prod-01:
          ansible_host: 192.0.2.11
        web-stage-01:
          ansible_host: 192.0.2.12
    db:
      hosts:
        db-prod-01:
          ansible_host: 192.0.2.21
    production:
      hosts:
        web-prod-01: {}
        db-prod-01: {}
    staging:
      hosts:
        web-stage-01: {}
```

This is an **alternative** to the INI file; you do not need to load both versions simultaneously if they describe the same environment. In a YAML inventory, `hosts`, `vars`, and `children` are keys with structural meaning. A host appearing in two groups declares membership relationships, not duplicate copies of the host.

### 2.3. Inventory Name and Machine Address Do Not Have to Match

```ini
[web]
frontend-a ansible_host=web01.example.internal
```

Here:

- `frontend-a`: the inventory name used in playbooks, output, and the `inventory_hostname` expression.
- `web01.example.internal`: the DNS address Ansible will use to connect via the `ansible_host` variable.

Multiple aliases pointing to the same IP can still be treated by Ansible as **multiple distinct inventory hosts**. Therefore, avoid creating multiple inventory names for the same physical machine without a clear reason; otherwise, a single machine may have tasks executed on it multiple times in the same play.

## 3. Inventory Determines the Selectable Host Set; Playbooks Select What Runs

The inventory provides the **candidate set**. Playbooks typically use the `hosts:` keyword to specify the target set for each play:

```yaml
# playbooks/show-scope.yml
- name: Inspect web host scope
  hosts: web
  gather_facts: false
  tasks:
    - name: Print inventory host name
      ansible.builtin.debug:
        msg: "Selected host: {{ inventory_hostname }}"
```

With the example inventory, `hosts: web` selects:

```text
web-prod-01
web-stage-01
```

**Note:** `hosts: web` does not mean deploying only to production. The `web` group contains both production and staging. When managing multiple environments, you need to combine additional host selection criteria or use a sufficiently clear group hierarchy so staging machines are not included in a production deployment.

Each play can have its own `hosts:`; a playbook containing multiple plays can target different host sets. For example, the first play targets `web`, and the next play targets `db`.

### 3.1. Host Patterns: Selecting, Intersecting, and Excluding Groups

Ansible uses a *host pattern* to express matching hosts. Some common forms:

| Pattern | Meaning with the example inventory | Matching hosts |
| --- | --- | --- |
| `all` | All hosts in the inventory | `web-prod-01`, `web-stage-01`, `db-prod-01` |
| `web` | All members of group `web` | `web-prod-01`, `web-stage-01` |
| `production` | All production machines, regardless of role | `web-prod-01`, `db-prod-01` |
| `web-prod-01` | A single host by inventory name | `web-prod-01` |
| `web:db` | Union of groups `web` **or** `db` | All three hosts |
| `web:&production` | Intersection of groups `web` **and** `production` | `web-prod-01` |
| `web:!staging` | Group `web` excluding `staging` | `web-prod-01` |

In patterns using this syntax, `:` combines multiple groups as a union, `:&` takes the intersection, and `:!` excludes. A comma `,` can be used instead of `:` as a separator in some patterns. When running in a shell, you should **enclose the entire expression containing special characters in single quotes**:

```bash
ansible -i inventory/hosts.ini 'web:&production' --list-hosts
ansible -i inventory/hosts.ini 'web:!staging' --list-hosts
```

Thanks to host patterns, the same inventory can serve workflows running by role, environment, or two-dimensional combinations without duplicating host entries for each deployment.

### 3.2. `--limit` Narrows the Scope of a Command or Playbook

Suppose a playbook already declares `hosts: web`. When running:

```bash
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit production
```

Ansible selects only hosts that are both in the `web` group required by the playbook and in `production` required by `--limit`. With the example data, only `web-prod-01` matches.

This can be expressed as a set intersection:

```text
Inventory host set          = {web-prod-01, web-stage-01, db-prod-01}
Set matching hosts: web     = {web-prod-01, web-stage-01}
Set matching --limit production = {web-prod-01, db-prod-01}
Actual execution set        = {web-prod-01}
```

`--limit` acts to **narrow** the scope; it does not add hosts outside the set selected by each play's `hosts:`. If a play only has `hosts: web`, running with `--limit db` will not switch that play to managing databases; the result is no matching hosts for that play.

For a multi-play playbook, the `--limit` filter applies to each play individually. Each play's execution set still depends on its own `hosts:`.

## 4. Verifying Scope Before Running Tasks

In real-world infrastructure management, you should check the inventory and host pattern **before running commands that can change configuration**. Ansible provides read-only commands to inspect selection results.

### 4.1. Inspecting the Loaded Inventory

```bash
# View the group and host tree.
ansible-inventory -i inventory/hosts.ini --graph

# View parsed inventory data in JSON format.
ansible-inventory -i inventory/hosts.ini --list

# View merged inventory variables for a single host.
ansible-inventory -i inventory/hosts.ini --host web-prod-01
```

`--graph` helps spot hosts missing a group or placed in the wrong environment. `--list` and `--host` help verify host names, `ansible_host` addresses, and merged variables. Output from these commands can contain sensitive variables from the inventory; inspect and redact information before posting logs or sharing.

### 4.2. Previewing Matching Hosts Without Executing Modules

```bash
# All hosts Ansible can see from the specified inventory source.
ansible -i inventory/hosts.ini all --list-hosts

# Only web machines belonging to production.
ansible -i inventory/hosts.ini 'web:&production' --list-hosts

# Only web machines, excluding staging.
ansible -i inventory/hosts.ini 'web:!staging' --list-hosts
```

`--list-hosts` only lists the selected hosts; the command does not need an SSH connection to run modules on target machines. This is a **logical scope** check; it does not prove the machines are online or that credentials are valid.

For a playbook, the following commands display selected hosts for each play without running tasks:

```bash
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --list-hosts
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit production --list-hosts
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit staging --list-hosts
```

Expected results with `hosts: web`:

| Playbook invocation | Listed host set |
| --- | --- |
| Without `--limit` | `web-prod-01`, `web-stage-01` |
| `--limit production` | `web-prod-01` |
| `--limit staging` | `web-stage-01` |
| `--limit db` | No hosts matched for this play |

If the command returns **no hosts**, check the group names, inventory source, `hosts:` expressions, and `--limit` before diagnosing network or SSH issues.

**Limitations of previewing:** `--list-hosts` reflects the hosts selected for plays based on information available at parse time. Operations such as `delegate_to` can run tasks on another delegated machine; runtime inventory modifications (such as `add_host`) or playbook interactions with external APIs can also produce effects beyond the previewed list. Therefore, for critical changes, you still need to review the playbook content, connection permissions, and an appropriate testing plan.

## 5. Static Inventory, Dynamic Inventory, and Multiple Sources

### Static Inventory

A static inventory is a file managed manually or via a configuration workflow, typically in INI/YAML format. It fits well when the machine list is fairly stable and changes need to be reviewed through Git.

The examples above use:

```bash
ansible -i inventory/hosts.ini all --list-hosts
```

If `-i` is omitted, Ansible relies on the default inventory configuration (for example, the `inventory` setting in `ansible.cfg`, the corresponding environment variable, or the system default location). When running in CI/CD, specifying the inventory source explicitly usually makes scope verification more reproducible.

### Dynamic Inventory

For cloud infrastructure or virtual machines that change continuously, **inventory plugins** can query the infrastructure platform to fetch hosts, addresses, and groups based on metadata or tags. The machine list at runtime may differ from the previous day as the system scales out or in.

General flow:

```text
Cloud / virtualization platform / data source
                    |
                    v
            Inventory plugin
                    |
                    v
      Dynamically generated hosts and groups
                    |
                    v
       hosts: ... + --limit ... + tasks
```

**Points to watch:** Dynamic inventory still follows the host, group, and pattern model. Operators must verify filter/tag conditions (for example, `environment=production`) and inspect the queried machine list at the actual time of execution. Do not assume tags on every machine are always complete, spelled correctly, and unchanging.

### Combining Multiple Sources

Ansible allows passing multiple inventory sources using multiple `-i` options:

```bash
ansible-inventory -i inventory/site-a.ini -i inventory/site-b.ini --graph
```

This can be useful when splitting by region or owning team. However, **hosts with the same inventory name will be merged** according to loading and variable precedence rules; an identical name across two sources does not necessarily create two separate hosts. If two sources use different aliases for the same physical machine, Ansible may treat them as two distinct hosts. Consistent naming conventions and inspecting the merged data are required.

## 6. Designing Groups for Clear Scope Control

A good inventory should let readers accurately predict which hosts will be selected. Groups can be organized along multiple dimensions:

| Classification dimension | Example groups | Question answered |
| --- | --- | --- |
| Function | `web`, `db`, `cache` | What role does the machine perform? |
| Environment | `production`, `staging`, `development` | Which environment does the machine belong to? |
| Location | `region_hcm`, `region_hn` | Where is the machine located? |
| Management workflow | `canary`, `batch_a` | Which deployment wave does the machine belong to? |

When deploying web to production, you can select the intersection of `web` and `production`; when inspecting all of production, select the `production` group regardless of function. You do not necessarily need a separate group for **every combination** if patterns already express the scope clearly.

### Distinguishing Inventory Variables from Host Selection Scope

The inventory is also a place to store variables. For example:

```yaml
# group_vars/production.yml (structure example, no need to create during reading)
app_log_level: warn
app_replicas: 3
```

These variables describe configuration applied to hosts in `production`, but they **do not automatically restrict `hosts: web` to production**. A playbook with `hosts: web` still selects staging web servers if the inventory contains them.

You also need to distinguish **host groups** from **operational authorization**. Placing a machine in `production` does not automatically grant SSH access, sudo privileges, or approval policies. Inventory supports defining management scope, whereas authentication, authorization, and operational procedures decide who can execute changes and which changes are permitted.

### Common Scope Mistakes

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Playbook runs on staging too | `hosts: web` includes both production and staging web servers. | Run `--list-hosts`, add `--limit production`, or update the pattern with a group intersection. |
| A machine is missing from `--list-hosts` | Machine is not declared, belongs to a different group, wrong inventory source, or filtered out by `--limit`. | Use `ansible-inventory --graph` and compare the pattern. |
| Host name is right but connects to wrong IP | Inventory alias and `ansible_host` do not match. | Use `ansible-inventory --host <host-name>`. |
| Same machine is operated on twice | Two different aliases point to the same endpoint. | Compare `ansible_host` in inventory data and standardize naming. |
| Cloud source does not return expected hosts | Wrong plugin or tag/region filter, missing query permissions, or changed resources. | Check plugin output, `--list`/`--graph`, and filter criteria. |
| Running playbook without `-i` shows unexpected machines | Using default inventory from an unexpected configuration. | Check `ansible --version`, inventory config, and pass `-i` explicitly. |
| A host has an unexpected variable value | Variables from multiple inventory groups/sources are merged; another variable has higher precedence. | Check `ansible-inventory --host` and declaration sources. |

## 7. Hands-On: Predicting and Verifying Execution Scope

This hands-on exercise **does not require live target machines**. You only need `ansible-core` installed on the control node and a shell capable of running `ansible` / `ansible-playbook`. All inspection commands below can be run without SSHing to the illustrative IPs.

**Step 1 — Create the practice directory structure.**

```bash
mkdir -p ~/ansible-inventory-lab/inventory ~/ansible-inventory-lab/playbooks
cd ~/ansible-inventory-lab

cat > inventory/hosts.ini <<'EOF'
[web]
web-prod-01 ansible_host=192.0.2.11
web-stage-01 ansible_host=192.0.2.12

[db]
db-prod-01 ansible_host=192.0.2.21

[production]
web-prod-01
db-prod-01

[staging]
web-stage-01
EOF
```

**Step 2 — Create a test playbook with one `debug` task.**

```bash
cat > playbooks/show-scope.yml <<'EOF'
- name: Check web host set
  hosts: web
  gather_facts: false
  tasks:
    - name: Display selected inventory host name
      ansible.builtin.debug:
        msg: "Host: {{ inventory_hostname }}"
EOF
```

For this scope-verification lab, **use `--list-hosts` only**; do not execute the playbook against the illustrative `192.0.2.*` addresses.

**Step 3 — Observe the structure and host count.**

```bash
ansible-inventory -i inventory/hosts.ini --graph
ansible -i inventory/hosts.ini all --list-hosts
```

Verify there are exactly three host names; `web-prod-01` appears under both `web` and `production`, yet remains a single host when selecting `all`.

**Step 4 — Compare the host list when changing filter criteria.**

```bash
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --list-hosts
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit production --list-hosts
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit staging --list-hosts
ansible-playbook -i inventory/hosts.ini playbooks/show-scope.yml --limit db --list-hosts
```

Compare the output with the table in section 4.2. The `--limit db` case returning no matching hosts is the expected result because the playbook only targets `web`.

**Step 5 — Expand the inventory and predict scope.** Add `cache-prod-01` with documentation IP `192.0.2.31` to a `cache` group and the `production` group. Before running commands, predict the results of `all`, `production`, `web`, and `web:&production`; then use `--list-hosts` to verify. The new cache host will belong to `all` and `production`, but not to `web` unless added to the `web` group.

## 8. Self-Check Questions

1. An inventory may declare 100 machines, yet a playbook with `hosts: db` selects only 8. How is the execution host set formed?
2. Why does a host appearing in both `web` and `production` not create two separate hosts?
3. With the example inventory, what is the difference between `web:db` and `web:&production`?
4. If a playbook has `hosts: web`, can `--limit production` cause Ansible to run on `db-prod-01`?
5. Which commands check the selected hosts without making an SSH connection?
6. Why must a dynamic inventory be re-verified before each critical deployment?
7. Why is declaring a host in the `production` group not considered an access-control measure?

**Suggested answers:** (1) Filtering the inventory host set by the play's pattern and `--limit` if present; (2) group membership is a relationship, and the host is identified by the same inventory name; (3) union vs. intersection; (4) no, because `--limit` only narrows; (5) `ansible --list-hosts` or `ansible-playbook --list-hosts`, combined with `ansible-inventory --graph` to view groups; (6) the machine list and tags can change; (7) groups describe logical scope, whereas access and privilege escalation are controlled by separate mechanisms.

## References

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html)
- [Ansible — Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
