# Inspecting Inventory with `ansible-inventory --list`, `--graph`, and `--host`

## Learning Objectives

After this lesson, you will be able to:

- Explain how `ansible-inventory` inspects **the inventory Ansible has loaded and processed** before running tasks on managed machines.
- Choose the right `--list`, `--graph`, or `--host` option to answer a question about groups, hosts, or connection variables.
- Read JSON/YAML output, recognizing `_meta.hostvars`, `all`/`ungrouped` groups, parent–child relationships, and merged variable values for each host.
- Diagnose wrong inventory paths, missing hosts, unexpected group merges, or incorrect `ansible_host`/`ansible_user`/`ansible_port` variables.
- Integrate inventory checks into safe, consistent multi-machine management workflows alongside playbooks, roles, collections, and CI/CD.

## 1. Why Inspect Inventory Before Running a Playbook?

In Ansible, the **inventory** describes the machines to be managed (*hosts*), how they are divided into *groups*, and part of the data needed to connect or configure them. An inventory can reside in a single INI/YAML file, multiple combined files, or come from a dynamic plugin querying cloud infrastructure, a CMDB, or an asset management system.

An inventory mistake can cause a playbook to target the wrong machine group, miss servers, or log in with the wrong account/port. For example, a project has three machines:

- `web01` and `web02` belong to the `web` group.
- `db01` belongs to the `db` group.
- All three belong to the parent group `production`, while `web01` specifically uses SSH port `2222` instead of `22`.

Before running:

```bash
ansible-playbook -i inventory.yml deploy.yml
```

Operators should know **which hosts Ansible actually sees, which groups they belong to, and how variables were merged**. The `ansible-inventory` command answers those questions without SSHing to target machines.

Three common views:

| Question to answer | Appropriate command | What is observed |
| --- | --- | --- |
| Which groups/hosts exist? What are the merged inventory variable values? | `ansible-inventory -i inventory.yml --list` | JSON-formatted inventory structure, including groups and host info |
| How are parent–child groups arranged? Are hosts in the right groups? | `ansible-inventory -i inventory.yml --graph` | Group tree and member hosts |
| Which variables is machine `web01` specifically receiving? | `ansible-inventory -i inventory.yml --host web01` | Effective inventory variable set for a single host |

**Tool scope:** `ansible-inventory` loads and processes inventory sources according to current configuration. It **does not confirm SSH works**, does not execute modules on target machines, and does not replace playbook syntax/content checks. With dynamic inventories, loading the inventory may call provider APIs and may require authentication credentials.

## 2. Preparing a Sample Inventory to Test All Three Commands

Create `inventory.yml` with the following contents:

```yaml
---
all:
  vars:
    ansible_connection: ssh
    ansible_user: deploy
    ansible_port: 22

  children:
    production:
      vars:
        environment: production

      children:
        web:
          hosts:
            web01:
              ansible_host: 192.0.2.11
              ansible_port: 2222
            web02:
              ansible_host: 192.0.2.12

        db:
          hosts:
            db01:
              ansible_host: 192.0.2.21
              ansible_user: dba
```

The three addresses in `192.0.2.0/24` are for documentation illustration, **not real IPs to SSH into**. The `ansible-inventory` commands below still work because they only read the static inventory and do not require live target machines.

Explanation:

- `all.vars` sets SSH connection, default account `deploy`, and default port `22` for all hosts.
- `production.vars.environment` assigns the environment label to both child groups `web` and `db`.
- `web01` has its own `ansible_port: 2222`, overriding port 22 inherited from `all`.
- `db01` has its own `ansible_user: dba`, overriding the `deploy` account inherited from `all`.
- `web02` inherits both account `deploy` and port `22` through group inheritance.

In this example, `web01` is the **logical name in the inventory**, while `192.0.2.11` is the actual connection address declared via `ansible_host`.

### First Verification Step

If you do not have an Ansible environment yet:

```bash
python3 -m pip install ansible-core
ansible-inventory --version
```

Install inside your project's Python virtual environment. The `ansible-core` package already includes the `ansible-inventory` CLI; you do not need the full community `ansible` package to try these commands.

Always pass `-i inventory.yml` in this exercise so you know the exact inventory source being used. If `-i` is omitted, Ansible may read a default path or a path configured in `ansible.cfg`/environment variables.

## 3. `--list`: Viewing the Full Inventory After Ansible Loads It

Run:

```bash
ansible-inventory -i inventory.yml --list
```

By default, output is formatted as inventory JSON. With the sample data, output looks **roughly like the following** (condensed, and key/group order may vary across versions):

```json
{
  "_meta": {
    "hostvars": {
      "web01": {
        "ansible_connection": "ssh",
        "ansible_host": "192.0.2.11",
        "ansible_port": 2222,
        "ansible_user": "deploy",
        "environment": "production"
      },
      "web02": {
        "ansible_connection": "ssh",
        "ansible_host": "192.0.2.12",
        "ansible_port": 22,
        "ansible_user": "deploy",
        "environment": "production"
      },
      "db01": {
        "ansible_connection": "ssh",
        "ansible_host": "192.0.2.21",
        "ansible_port": 22,
        "ansible_user": "dba",
        "environment": "production"
      }
    }
  },
  "all": {
    "children": ["ungrouped", "production"]
  },
  "production": {
    "children": ["web", "db"]
  },
  "web": {
    "hosts": ["web01", "web02"]
  },
  "db": {
    "hosts": ["db01"]
  }
}
```

Note: the example above only shows the important parts for analysis and does not guarantee every key or ordering prints identically across all `ansible-core` versions.

### How to Read `_meta.hostvars`

`_meta` is a special key in the inventory JSON format; `hostvars` holds the host variables Ansible has compiled from inventory sources and related loaded variable files.

In the example:

- `_meta.hostvars.web01.ansible_port` equals `2222` because the host overrides the `all` group variable.
- `_meta.hostvars.db01.ansible_user` equals `dba` because the host overrides `deploy`.
- All three hosts have `environment: production` by inheriting variables from the `production` group.

Keys `all.children`, `production.children`, and `web.hosts` describe **group membership and group relationships**, while `_meta.hostvars` shows **configuration attached to each host**.

Keep two limitations in mind:

1. `--list` output reflects inventory variables known to this command at runtime. It does not gather *facts* from target machines, does not include all play/task vars, and does not prove a connection will succeed.
2. Output can contain sensitive data from the inventory or loaded variables. Avoid printing full JSON into public logs or pasting unreviewed output into tickets.

### Using YAML for Better Readability

If you prefer YAML:

```bash
ansible-inventory -i inventory.yml --list --yaml
```

The `--yaml` flag only changes the **output display format**; it does not convert the source file or modify the inventory. Default JSON is helpful for data-processing tools, while YAML is often easier for human reading.

### When to Prefer `--list`?

Use `--list` when you need to cross-check all discovered hosts after merging inventories, inspect host variables in one export, or confirm a dynamic inventory returns the expected assets. With thousands of hosts, output can be very long; when you only need one machine, `--host` is much more concise.

## 4. `--graph`: Inspecting the Group and Member Tree

Run:

```bash
ansible-inventory -i inventory.yml --graph
```

Output has a tree structure like:

```text
@all:
  |--@ungrouped:
  |--@production:
  |  |--@web:
  |  |  |--web01
  |  |  |--web02
  |  |--@db:
  |  |  |--db01
```

Explanation:

- Names starting with `@` denote **groups**, such as `@production` and `@web`.
- Names like `web01`, `web02`, and `db01` are **hosts**.
- `@all` is the overarching group; `@ungrouped` is the default group for hosts not in any custom inventory group.
- Hosts in the `web` group are also indirect members of the parent group `production`; hence a playbook with `hosts: production` can select `web01`, `web02`, and `db01`.

Branch-drawing characters may vary slightly depending on display formatting, but the hierarchy meaning stays the same.

### Viewing Just One Group

You can pass a group name after `--graph`:

```bash
ansible-inventory -i inventory.yml --graph production
```

This focuses on the subtree under `production`. The argument must be a **valid group name**, not an arbitrary host pattern. To see the entire structure, run `--graph` without a group name.

### Showing Variables in the Tree

By default `--graph` focuses on group structure. To display variables declared at each node, add `--vars`:

```bash
ansible-inventory -i inventory.yml --graph --vars
```

This helps when checking where variables such as `ansible_user`, `ansible_port`, or `environment` are attached in the tree. However, to see the **final merged variables specifically for `web01`**, `--host web01` is clearer.

**Note:** `--vars` can expose sensitive information if the inventory contains secrets. `--graph`/`--graph --vars` are read-only commands and do not establish SSH sessions to hosts.

### Why Is `--graph` Important When Managing Many Machines?

A host can belong to multiple groups, such as both the `web` role group and the `asia` region group. The graph helps verify all membership relationships. However, a host appearing in multiple branches **does not mean Ansible runs the same task multiple times on that host solely due to overlapping groups**; Ansible selects hosts based on the inventory and the play's host pattern, then processes each selected host as a single logical host.

## 5. `--host`: Viewing Inventory Variables for a Specific Machine

Run:

```bash
ansible-inventory -i inventory.yml --host web01
```

JSON output for the example:

```json
{
  "ansible_connection": "ssh",
  "ansible_host": "192.0.2.11",
  "ansible_port": 2222,
  "ansible_user": "deploy",
  "environment": "production"
}
```

Similarly:

```bash
ansible-inventory -i inventory.yml --host web02
ansible-inventory -i inventory.yml --host db01
```

Result table to verify against:

| Host name | `ansible_host` | `ansible_user` | `ansible_port` | `environment` |
| --- | --- | --- | --- | --- |
| `web01` | `192.0.2.11` | `deploy` | `2222` | `production` |
| `web02` | `192.0.2.12` | `deploy` | `22` | `production` |
| `db01` | `192.0.2.21` | `dba` | `22` | `production` |

`--host` accepts the **inventory host name** (here `web01`); it does not automatically treat the IP address in `ansible_host` as the identifier. If you set an alias different from the DNS/IP address, use that alias.

`--host` shows the variable values Ansible resolves in the inventory context. It is especially helpful when variables are declared in multiple places:

```text
all.vars                    ansible_port = 22
      |
      +-- production.vars   environment = production
               |
               +-- web.vars (if present)
                        |
                        +-- web01         ansible_port = 2222
                                      -> --host result: 2222
```

Host variables have higher precedence than group variables within the inventory. Furthermore, when a host belongs to multiple groups with colliding variable names, merge order depends on parent–child relationships and inventory precedence rules. If you do not see the expected value, check both `--graph --vars` and `--host`.

### What Does an Omitted Value Mean?

If `--host web01` does not print `ansible_host`, Ansible typically uses the inventory name `web01` to connect according to plugin configuration; the variable does not have to be explicitly set. Likewise, if `ansible_port` is absent, SSH typically defaults to port 22; if `ansible_user` is absent, the account depends on configuration/connection plugin defaults.

Do not conclude that the account or port will be one fixed value across **all** connection plugins. Windows hosts via WinRM or network devices follow different rules and dependencies than Linux over SSH.

### `--host` Is Not Identical to `hostvars` Inside a Running Play

Inside a playbook, `hostvars` can contain variables from plays, gathered facts, and information generated during execution. `ansible-inventory --host` lacks that full runtime context: it only displays what inventory loading can determine. Use it to audit **targets and inventory variables**, then use playbook tools when you need to inspect execution logic.

## 6. Combining All Three Commands to Check Before Deployment

A simple yet effective workflow before bulk configuration changes:

1. **Confirm the inventory source** points to dev, staging, or production as intended.
2. **Verify structure** with `--graph` to ensure hosts sit in the right groups.
3. **Verify all merged data** with `--list`, especially when the inventory is generated dynamically.
4. **Verify representative hosts** with `--host` to check IP/DNS, user, port, and environment variables.
5. **Verify actual execution scope** with `ansible-playbook --list-hosts` before starting a critical playbook.

Example commands:

```bash
ansible-inventory -i inventory.yml --graph

ansible-inventory -i inventory.yml --list

ansible-inventory -i inventory.yml --host web01

ansible-playbook -i inventory.yml deploy.yml --list-hosts
```

`ansible-playbook ... --list-hosts` identifies hosts **selected by a specific playbook** (and associated limiting criteria), whereas `ansible-inventory --graph` shows groups and hosts in the inventory overall. The two views complement each other.

After confirming inventory configuration, if you want to test real connectivity against an existing Linux host:

```bash
ansible -i inventory.yml web01 -m ansible.builtin.ping
```

Only test connectivity when using real IPs/DNS names with authorized access. The `ansible.builtin.ping` module runs over Ansible's connection mechanism; it is not an ICMP ping. Next you can use `ansible-playbook --syntax-check` and `--check --diff` for appropriate playbook checks, though these steps do not replace verifying the inventory.

## 7. When Inventory Lives in Directories or Is Generated Dynamically

In larger projects, inventories are often structured like this:

```text
inventory/
  production/
    hosts.yml
    group_vars/
      all.yml
      web.yml
    host_vars/
      web01.yml
  staging/
    hosts.yml
    group_vars/
      all.yml
```

Example:

```bash
ansible-inventory -i inventory/production/hosts.yml --graph

ansible-inventory -i inventory/production/hosts.yml --host web01
```

Variables in `group_vars/` and `host_vars/` placed alongside the inventory are loaded by Ansible via the appropriate vars plugin. Group variable file names must match group names; host variable file names must match inventory aliases. When running a playbook, Ansible can also look for matching variable files relative to the playbook location. If `ansible-inventory` runs outside the project directory and needs playbook path context, pass `--playbook-dir`:

```bash
ansible-inventory \
  --playbook-dir ./automation \
  -i inventory/production/hosts.yml \
  --host web01
```

`./automation` is just an example of a real playbook directory; this option is not always needed.

### Multiple Inventory Sources

Ansible allows passing `-i` multiple times:

```bash
ansible-inventory \
  -i inventory/base.yml \
  -i inventory/overrides.yml \
  --list
```

Ansible loads sources in the specified order. The same host name in two sources is **one logical host** whose data can be merged/overridden, not necessarily two separate machines. Therefore, when connection values differ from expectations, check both the source list and load order.

You can pass an entire directory containing multiple sources as `-i`, provided you understand plugin rules, file formats, and how Ansible selects/reads sources. Run `--graph` and `--host` after every inventory structure change to verify the outcome.

### Dynamic Inventory and Caching

Dynamic inventory can pull hosts from cloud APIs, VM management platforms, or CMDBs. The three commands `--list`, `--graph`, and `--host` remain your inspection tools for what Ansible loaded, though dynamic loading may depend on:

- Credentials and API call permissions.
- Collections/inventory plugins installed in the runtime.
- Resource, region, tag, or group filter configuration.
- Cache mechanisms and data refresh timing.

If a newly created cloud host has not appeared yet, inspect plugin and cache settings before assuming the server does not exist. The `--flush-cache` option can request clearing relevant caches, though cache behavior depends on the plugin and configuration in use; do not run it indiscriminately in shared systems without understanding its impact.

## 8. Troubleshooting Common Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `--graph` shows only `all`/`ungrouped`, missing expected groups | Wrong file in `-i`, inventory file failed to parse, or plugin not loaded | Confirm path, check warnings, and run `ansible-inventory -i ... --graph -vvv` |
| `web` group exists yet `web02` is missing | Host not declared, in a different source, or excluded by dynamic inventory filter | Use `--list`, inspect `web.hosts` and the upstream data source |
| `--host web01` returns unexpected IP/port | Duplicate declaration in host/group, multiple inventory sources, `host_vars`, or plugin assigning a different value | Compare `--graph --vars`, `--host`, source order, and variable directories |
| `--host` misses variables from `group_vars` | Wrong group file name, wrong directory, or different playbook path context | Check inventory path, group name, and consider `--playbook-dir` |
| `--list` outputs huge, hard-to-read JSON | Large inventory or many hostvars | Use `--host` for representative hosts, `--graph` for structure; use `--yaml` for manual reading |
| `--graph --vars` prints passwords/tokens into logs | Printing sensitive variables from inventory | Stop sharing logs; protect content via Vault/credential store; avoid public dumps |
| Inventory looks right yet SSH reports `UNREACHABLE` | DNS, network, firewall, user, key, or SSH port issue | Use `--host` to verify parameters, then test SSH and `ansible.builtin.ping` |
| Dynamic inventory has stale hosts or misses new ones | Stale cache, filter, or mismatched API credentials | Check plugin, refresh data properly, and re-read `--list` |

**One special pitfall to watch for:** if a file cannot be loaded, Ansible may display a warning and fall back to an empty/implicit localhost inventory in some cases. Therefore, do not check only the command exit code; **read warnings, check specific group/host names, and confirm the host count matches expectations**.

### Prioritizing Checks by Question

- “Does Ansible recognize the exact three production machines?” → `--graph` then `--list`.
- “Why is `web01` using SSH port 22 instead of 2222?” → `--host web01`, followed by `--graph --vars` and variable files.
- “Are all DB servers in the `db` group?” → `--graph db`.
- “Did cloud inventory return all hosts after a tag change?” → `--list`, check plugin config and source data.
- “Which machines will this playbook affect?” → inspect inventory with `--graph` and also run `ansible-playbook --list-hosts`.

## 9. Practice and Self-Check Questions

### Exercise 1: Reading Group Structure

From the `inventory.yml` file in section 2, without running commands, predict:

1. Which hosts are in the `production` group?
2. Which hosts are in the `web` group?
3. Which connection accounts/ports do `web01` and `db01` use?

Then run:

```bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web01
ansible-inventory -i inventory.yml --host db01
```

**Verify:** `production` contains three hosts; `web` contains `web01` and `web02`; `web01` is `deploy:2222`; `db01` is `dba:22`.

### Exercise 2: Modifying Groups and Observing Inherited Variables

Add `web03` to the `web` group:

```yaml
web03:
  ansible_host: 192.0.2.13
```

Place the snippet above under the `hosts` key of the `web` group in the sample inventory. Use `--graph` to verify the new host appears, then use `--host web03` to confirm it inherits `ansible_user: deploy`, `ansible_port: 22`, `ansible_connection: ssh`, and `environment: production`.

If you then add `ansible_port: 2200` to `web03`, check again with `--host web03`. The host value `2200` will override the port value from `all.vars`.

### Exercise 3: Choosing the Right Tool

| Requirement | Tool to use |
| --- | --- |
| Export all groups, hosts, and host vars to JSON | `--list` |
| View group structure and parent–child relationships | `--graph` |
| View only effective variables for `db01` | `--host db01` |
| View variables alongside the group tree | `--graph --vars` |
| Confirm hosts selected by a playbook | `ansible-playbook --list-hosts` |

### Reasoning Questions

**1. Does `ansible-inventory --list` succeeding mean all machines are reachable over SSH?**  
No. The command only reads the inventory. Checking SSH or `ansible.builtin.ping` is a separate step when real infrastructure is present.

**2. Why does `db01` receive `environment: production` even though it is not declared directly on the host?**  
Because the host belongs to child group `db`, and `db` belongs to parent group `production` which defines `environment`.

**3. Why should `--host` be run after editing `group_vars` or `host_vars`?**  
To verify variables after Ansible merges them according to precedence rules, avoiding assuming a new declaration took effect.

**4. If `--graph` shows `web01` under two groups, does a playbook always run twice on `web01`?**  
No. A logical host can belong to multiple groups; execution count depends on the specific plays and tasks, not merely the number of displayed branches.

**5. With three inventory sources, why should `-i` always be specified explicitly?**  
To know the exact host set and load order of sources, preventing variables from being merged across the wrong environments.

## Official Documentation

- [CLI `ansible-inventory` — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): `--list`, `--host`, `--graph`, `--vars`, `--yaml`, `--playbook-dir` options.
- [How to build your inventory — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): groups, hosts, inventory sources, load order, and variables.
- [Working with dynamic inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_dynamic_inventory.html): inventory plugins and dynamic sources.
- [Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): precedence order of config, command-line options, and variables.
- [How to build your inventory: organizing host and group variables](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html#organizing-host-and-group-variables): using `group_vars` and `host_vars`.
