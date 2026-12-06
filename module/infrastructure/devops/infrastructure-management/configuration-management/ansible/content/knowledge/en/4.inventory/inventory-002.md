# Writing Static Inventory in YAML or INI in Ansible

In Ansible, the **inventory** is where you define *which machines* will be managed, *which groups they belong to*, and which connection or configuration variables are attached to each machine or group. A playbook may describe installing an application very accurately, but if the inventory selects the wrong machines, the result can still affect the wrong environment.

This lesson belongs to the **Inventory** chapter of the infrastructure configuration automation module with Ansible. The goal is to write a **static inventory** in **INI** or **YAML**, understand how to declare hosts, groups, child groups, and variables, and accurately inspect the machine list before running a playbook. This knowledge is the foundation for combining inventory with SSH connections, playbooks, modules, Jinja2 variables, roles, collections, and Ansible Vault when operating many machines consistently.

## 1. What Is a Static Inventory and When Should You Use It?

A static inventory is a list of machines or machine groups declared in a file maintained by an administrator. Typically, this list changes infrequently or is updated intentionally through Git.

For example, a project has three machines:

| Inventory name | Connection address | Group | Role |
| --- | --- | --- | --- |
| `web01` | `192.0.2.11` | `webservers` | First web server |
| `web02` | `192.0.2.12` | `webservers` | Second web server |
| `db01` | `192.0.2.21` | `dbservers` | Database server |

Addresses in the `192.0.2.0/24` range are reserved for documentation examples only; replace them with real addresses in the environment you manage.

With this list, you can instruct Ansible to:

- Run tasks on all three machines using the `all` host pattern.
- Update only web servers using the `webservers` pattern.
- Target only `web01` to test a change before rolling it out broadly.
- Apply common variables to all machines and specific variables to individual groups or hosts.

The inventory answers the question **“where to execute and with what information?”**. The playbook answers **“what tasks to execute?”**. An inventory does not install software by itself, does not test connectivity by itself, and does not provision servers.

Static inventory suits labs, on-premises systems, relatively static machine groups, or endpoint lists managed by a clear workflow. When machines are continuously created/destroyed on the cloud or by an orchestrator, you can consider *dynamic inventory* and inventory plugins; that is a different mechanism from the static files covered here.

## 2. Concepts to Know Before Writing the File

### Host: Identifying Name of a Machine

A **host** is a target in the inventory. A host can be declared using a DNS name:

```ini
[webservers]
web01.example.net
web02.example.net
```

Or using a stable **alias** and an actual connection address:

```ini
[webservers]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12
```

`web01` is the `inventory_hostname`, the name used in host patterns, logs, and related variables. `ansible_host` specifies the target address that the connection plugin will use to connect. The two values do not have to be identical.

### Group: Collection of Hosts by Function or Environment

**Groups** help apply the same playbook or variables to multiple hosts. A machine can belong to **multiple groups** at the same time, such as `webservers` and `staging`. Groups are used to organize deployment scope; they do not automatically create network or security isolation.

Ansible has two special groups:

- `all`: contains every host in the inventory.
- `ungrouped`: contains hosts not placed in any user-defined group.

You normally do not need to declare `ungrouped` manually; Ansible determines it automatically.

### Host Variables and Group Variables

**Host variables** (*host vars*) are attached to a single machine, such as `ansible_host` or `ansible_user`. **Group variables** (*group vars*) are attached to a group, such as `app_env`, `http_port`, or shared connection values.

Commonly encountered connection variables:

| Variable | Meaning | Example |
| --- | --- | --- |
| `ansible_host` | Actual target DNS/IP to connect to | `192.0.2.11` |
| `ansible_user` | Login account on the target machine | `deploy` |
| `ansible_port` | Connection port (SSH is usually 22) | `22` |
| `ansible_connection` | Connection plugin type | `ssh`, `local` |
| `ansible_ssh_private_key_file` | Path to SSH key on the control node | `~/.ssh/ansible_deploy` |

Use an account with appropriate least privilege; when a task requires administrative privileges, use `become` as needed. Do not put plaintext passwords or private keys into an inventory committed to Git.

## 3. Writing a Static Inventory in INI

INI is easy to read for small machine lists. Create the file `inventories/dev/hosts.ini`:

```ini
[webservers]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[dbservers]
db01 ansible_host=192.0.2.21 ansible_user=dbadmin

[webservers:vars]
app_env=dev
http_port=8080

[all:vars]
ansible_user=deploy
ansible_port=22
```

Explanation:

1. `[webservers]` declares a group of two web servers. Each subsequent line declares a host along with variables attached to that host.
2. `[dbservers]` declares the database group. Host `db01` has `ansible_user=dbadmin` so it can use a different account from the common default.
3. `[webservers:vars]` sets variables for all hosts belonging to `webservers`. `app_env=dev` and `http_port=8080` are project-defined variables, not special Ansible keywords.
4. `[all:vars]` sets default variables for every host; in this example, the `deploy` account and connection port 22.

If `web01` has no specific value for `ansible_user`, it receives `deploy` from `all`. Host `db01` has its own `dbadmin` value, so that host variable normally takes precedence over the `all` group variable. Keep an eye on other sources such as `host_vars`, playbook variables, and run options, as they can further affect the final value.

### INI Has Two Variable Declaration Methods with Different Interpretation

In an INI inventory, **variables written on a host line** can be interpreted by the parser using Python literal syntax. For example:

```ini
[webservers]
web01 ansible_host=192.0.2.11 max_connections=100 enabled=True
```

`max_connections=100` usually becomes an integer, and `enabled=True` usually becomes a boolean. Conversely, values placed in a `:vars` section are treated as **strings**:

```ini
[webservers:vars]
max_connections=100
enabled=True
```

Here both values above are read as strings. This difference can cause bugs when comparing, computing, or using variables in Jinja2 templates. If you need explicit control over data types, **prefer a YAML inventory** or convert types intentionally, such as `http_port | int` when an integer is truly needed.

Do not rely on a string like `False` in `:vars` to represent a boolean; a non-empty string can evaluate as truthy in truthiness checks. Use standard YAML types or appropriate conversions.

### Shorthand Syntax for Many Sequential Hosts

INI inventory supports host ranges to reduce repetition:

```ini
[workers]
worker[01:05].example.net
```

Ansible expands this expression into five hosts from `worker01.example.net` to `worker05.example.net`. This syntax is useful when DNS follows a fixed pattern. Do not use ranges if the actual host list has gaps or if each host needs a distinct alias or connection info.

## 4. Writing a Static Inventory in YAML

YAML clearly expresses nested structure, data types, and child groups. Create the file `inventories/dev/hosts.yml`:

```yaml
all:
  vars:
    ansible_user: deploy
    ansible_port: 22
  children:
    webservers:
      vars:
        app_env: dev
        http_port: 8080
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
    dbservers:
      hosts:
        db01:
          ansible_host: 192.0.2.21
          ansible_user: dbadmin
```

The INI and YAML examples in sections 3–4 describe **the exact same three hosts, groups, and business values**, but note the data types: YAML parses `8080` as an integer, whereas `http_port=8080` in INI's `[webservers:vars]` is a string. Therefore, they are equivalent in intended deployment meaning, though not necessarily identical in parsed data types.

In the YAML structure:

- `all` is the root of the inventory.
- `vars` beneath `all` contains variables shared by all hosts.
- `children` declares child groups of `all`.
- `webservers` and `dbservers` are group names.
- `hosts` of each group contains host names and host-specific variables.
- `vars` of `webservers` applies only to hosts in the web group.

If a host has no variables yet, use an empty object to make the intent clear:

```yaml
all:
  hosts:
    localhost:
      ansible_connection: local
    node01: {}
```

**YAML notes:** use spaces instead of tabs for indentation; maintain the correct levels for `children`, `hosts`, and `vars`. A key at the wrong nesting level can cause Ansible to miss hosts or misinterpret variables. Both `.yml` and `.yaml` extensions are commonly used for YAML inventories; do not give a `.yml` extension to content that is actually INI.

### Very Common YAML Mistakes

**Wrong: missing the `hosts` layer beneath the group**

```yaml
all:
  children:
    webservers:
      web01:
        ansible_host: 192.0.2.11
```

**Correct: host placed under `hosts`**

```yaml
all:
  children:
    webservers:
      hosts:
        web01:
          ansible_host: 192.0.2.11
```

Another mistake is mixing data types or unintentionally turning values into strings:

```yaml
webservers:
  vars:
    http_port: "8080"  # string
    enabled: "false"   # string, not boolean
```

When you need numbers and booleans, declare them as:

```yaml
webservers:
  vars:
    http_port: 8080
    enabled: false
```

The two snippets above only illustrate the content of **one group**; to use as a complete inventory, the group must be placed under `all.children` or another valid YAML group structure.

## 5. Creating Parent Groups, Child Groups, and Multi-Group Hosts

Groups can be nested. For example, a project has a parent group `application`, containing the web servers group and the database servers group:

**INI:**

```ini
[webservers]
web01 ansible_host=192.0.2.11
web02 ansible_host=192.0.2.12

[dbservers]
db01 ansible_host=192.0.2.21

[application:children]
webservers
dbservers

[application:vars]
managed_by=ansible
```

**YAML:**

```yaml
all:
  children:
    application:
      vars:
        managed_by: ansible
      children:
        webservers:
          hosts:
            web01:
              ansible_host: 192.0.2.11
            web02:
              ansible_host: 192.0.2.12
        dbservers:
          hosts:
            db01:
              ansible_host: 192.0.2.21
```

Logical result:

```text
all
└── application
    ├── webservers
    │   ├── web01
    │   └── web02
    └── dbservers
        └── db01
```

The `managed_by` variable of `application` is inherited by hosts in the child groups, unless overridden by a variable source with higher precedence. Parent groups are useful for sharing configuration related to an application or an environment.

**A host can belong to multiple groups**. For example:

```ini
[webservers]
web01
web02

[monitoring_targets]
web01
db01
```

`web01` is a single host belonging to both `webservers` and `monitoring_targets`. If two sibling groups set the same variable to different values, the result depends on Ansible's precedence rules and processing order. Avoid creating conflicting duplicate variable names unintentionally; for values specific to a single machine, place them in host vars.

### Where Should Variables Be Placed?

| Need | Suggested location |
| --- | --- |
| Common to all machines | `all:vars` or `group_vars/all.yml` |
| Common to web servers group | `webservers:vars` or `group_vars/webservers.yml` |
| Specific to one machine | Inline under the host or `host_vars/web01.yml` |
| Shared configuration across child groups | Parent group containing the child groups |
| Values per deployment environment | Inventory and `group_vars` of each environment |
| Passwords or tokens | Variable files encrypted with Ansible Vault or a secret management system |

An inventory can **attach variables directly in the same file** as in the examples above. As the number of variables grows, separating them into `group_vars` and `host_vars` becomes easier to maintain. Keep the layout consistent with how Ansible loads variables per inventory or playbook, avoiding declaring the same variable in multiple places without a clear purpose.

## 6. Selecting the Right Inventory When Running Commands

Suppose the project structure is as follows:

```text
ansible-project/
├── ansible.cfg
├── inventories/
│   ├── dev/
│   │   ├── hosts.ini
│   │   └── hosts.yml
│   └── prod/
│       └── hosts.yml
└── playbooks/
    └── site.yml
```

The two files `hosts.ini` and `hosts.yml` in `dev` are merely **two equivalent ways of writing for practice**. When running, specify **one file** to avoid loading duplicate inventory sources. In a real project, pick one primary format and use it consistently.

Pass a specific path with `-i`:

```bash
ansible-inventory -i inventories/dev/hosts.ini --graph
ansible-inventory -i inventories/dev/hosts.yml --graph
```

If the project's `ansible.cfg` has:

```ini
[defaults]
inventory = ./inventories/dev/hosts.yml
```

then Ansible can use the development inventory by default when you omit `-i`, provided it actually loads the right `ansible.cfg`. Use `ansible --version` to check the active config path and `ansible-config dump --only-changed` to verify effective settings.

**Safety rule:** for the production environment, explicitly specify the inventory path and host scope, for example:

```bash
ansible-inventory -i inventories/prod/hosts.yml --graph
ansible-playbook -i inventories/prod/hosts.yml playbooks/site.yml --limit webservers --check --diff
```

`--check` helps predict changes on supported modules, and `--diff` helps inspect differences when supported by modules; it is not a guarantee that an actual run will succeed. If configurations contain secrets, avoid letting diff mode expose sensitive information in the console or CI logs.

### Recognizing Host Patterns

A host pattern determines the set of hosts Ansible will select from the inventory:

| Host pattern | Meaning |
| --- | --- |
| `all` | All hosts |
| `webservers` | All hosts in group `webservers` |
| `web01` | Only the host named `web01` |
| `webservers:dbservers` | Union of the two groups |
| `webservers:&staging` | Hosts belonging to both `webservers` and `staging` |
| `webservers:!maintenance` | Hosts in `webservers` that do not belong to `maintenance` |

Patterns containing `:`, `&`, and `!` should be enclosed in quotes when passed to a shell. If a group in the example has not been declared yet, the corresponding pattern will match no hosts; you must add that group before using it.

**`hosts:` in a playbook also uses a host pattern**, while `--limit` narrows the set of hosts allowed to execute during that invocation. A common mistake is having a playbook with `hosts: all` while the default inventory points to production; therefore, always verify both the inventory file and `--limit` value when deploying.

## 7. Verifying Inventory Before Making Real Connections

After creating the file, prioritize **reading and checking the structure without SSHing to hosts**.

### Checking the Group Tree

```bash
ansible-inventory -i inventories/dev/hosts.yml --graph
```

With the example in section 4, the output displays `all`, `webservers`, `dbservers`, and the corresponding hosts. Formatting may vary by Ansible version.

### Viewing the Entire Parsed Inventory

```bash
ansible-inventory -i inventories/dev/hosts.yml --list
```

This command outputs the inventory structure (usually in JSON) so you can verify whether hosts, groups, and variables were read properly.

### Viewing Merged Variables of a Single Host

```bash
ansible-inventory -i inventories/dev/hosts.yml --host web01
```

You can look for `ansible_host`, `ansible_user`, `ansible_port`, `app_env`, and `http_port`. This is how you detect a host inheriting the wrong group's variables or having incorrect data types.

### Previewing the Matching Host Set

```bash
ansible -i inventories/dev/hosts.yml webservers --list-hosts
ansible -i inventories/dev/hosts.yml web01 --list-hosts
```

`--list-hosts` checks scope **without executing modules on the hosts**. Once the inventory is verified and you are ready to test SSH connectivity, you can run:

```bash
ansible -i inventories/dev/hosts.yml webservers -m ansible.builtin.ping
```

`ansible.builtin.ping` is a **module that tests whether Ansible can connect and run Python on the target machine**, not an ICMP `ping` command. SSH connectivity, authentication credentials, and Python on the target machine must all work; a valid inventory alone does not guarantee this task will succeed.

## 8. Using Inventory Variables in Playbooks and Jinja2

Inventory does more than define the host set; variables can be referenced in playbooks or Jinja2 templates.

Example `playbooks/show-inventory.yml`:

```yaml
---
- name: View host information retrieved from inventory
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Print selected values
      ansible.builtin.debug:
        msg:
          - "Inventory name: {{ inventory_hostname }}"
          - "Connection address: {{ ansible_host | default(inventory_hostname) }}"
          - "Environment: {{ app_env | default('unspecified') }}"
          - "HTTP port: {{ http_port | int }}"
```

Run:

```bash
ansible-playbook -i inventories/dev/hosts.yml playbooks/show-inventory.yml
```

The `debug` task illustrates how Ansible combines inventory data with Jinja2 expressions. `gather_facts: false` avoids collecting facts from hosts before running the example. `inventory_hostname` is always the name defined in the inventory; the connection address can differ via `ansible_host`.

The `| int` filter on `http_port` handles both the INI case (declared as a string) and the YAML case (declared as a number). When passing connection or app variables into real playbooks, explicitly control data types and value constraints to avoid generating invalid configurations.

If a variable exists in multiple sources, the value seen by the playbook is the result of Ansible's variable merging and precedence rules. **Do not assume a setting in `ansible.cfg` always beats the inventory:** connection variables such as `ansible_user` can take precedence over equivalent settings at the configuration layer.

## 9. Naming Conventions, Security, and Managing Multiple Environments

### Stable Naming

Choose clear host and group naming conventions: `web01`, `db01`, `webservers`, `dbservers`, `staging`, `production`. For groups, prefer letters, digits, and underscores to avoid confusion when referencing `groups` in Jinja2. Avoid changing inventory names unnecessarily because `inventory_hostname` may be used in templates, logs, and targeting mechanisms.

### Separating Inventory by Environment

If a company has dev, staging, and production, a controllable layout is:

```text
inventories/
├── dev/
│   ├── hosts.yml
│   └── group_vars/
│       └── all.yml
├── staging/
│   ├── hosts.yml
│   └── group_vars/
│       └── all.yml
└── prod/
    ├── hosts.yml
    └── group_vars/
        └── all.yml
```

Playbooks/roles can be shared, while environment-specific inventories and variables must be selected intentionally. Direct operations on production should include `ansible-inventory --graph` and `--list-hosts` steps to confirm the target.

### Using Vault for Its Intended Purpose

Inventories typically store non-sensitive metadata such as hosts, groups, ports, and usernames. For passwords or tokens, use Ansible Vault to encrypt variable files at rest or use an organization-approved secret management system. Do not write SSH private keys inside inventory content; if needed, only reference the **path** to a key with appropriate permissions on the control node.

Ansible Vault encrypts **data stored on disk**; it does not automatically prevent secrets from appearing in logs or task output. When using sensitive variables in playbooks, apply `no_log: true` on tasks that need output protection and avoid displaying diffs containing secrets.

### Distinguishing Inventory Sources from Actual Connectivity

A host being declared in a file does not mean it is still online. With static inventory, the operations team must update the file when an IP changes, hostname changes, or a machine is decommissioned. Use Git to review every inventory change; prefer editing from a canonical source and deploying in a controlled manner rather than each team member maintaining a separate list.

## 10. Common Errors and How to Handle Them

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Ansible reports no hosts matched | Wrong group/host name or wrong `-i` | Run `ansible-inventory --graph` and `--list-hosts` |
| YAML does not recognize group/host | Bad indentation, missing `children`/`hosts`, tabs used | Check structure and run `ansible-inventory --list` |
| INI throws a parse error | Wrong `:vars`/`:children` section name or host declared in wrong group | Inspect parse output, check INI syntax |
| Host has right name but SSHs to wrong IP | `ansible_host` missing or misconfigured | Run `ansible-inventory --host <host>` |
| Host uses wrong account | `ansible_user` overridden by host/group vars or another source | Check merged variables and connection options |
| Booleans/numbers behave differently between INI and YAML | INI `:vars` reads values as strings | Check `--host`, cast types intentionally |
| Machine is in multiple groups, variable value changes | Group vars conflict or precedence order | Check `--host`, move machine-specific vars to host vars |
| Accidentally ran against production | Wrong default inventory or `-i` path | Check `ansible --version`, `ansible-config dump`, `--graph`, and `--list-hosts` |
| `ansible.builtin.ping` fails though `--graph` looks right | SSH, permissions, key, or Python issue on host | Check connectivity and credentials independently of inventory structure |

Distinguish **inventory parse errors** (Ansible fails to read the host list properly) from **connection errors** (Ansible read the list properly but cannot reach the machine). These two error types require different troubleshooting paths.

## 11. Practice Exercise and Self-Check Questions

### Practice Exercise

1. Create `inventories/lab/hosts.ini` with a `webservers` group containing two hosts and a `dbservers` group containing one host. Use real machine addresses you manage, not example IPs.
2. Create `inventories/lab/hosts.yml` with the same host list, group names, `ansible_user`, and `ansible_port`.
3. Run `ansible-inventory -i inventories/lab/hosts.ini --graph` and the same command for `hosts.yml`. Compare group and host names.
4. Add `app_env=lab` for the web group, then use `ansible-inventory --host web01` to confirm the variable reaches the host.
5. Add a specific `ansible_user` variable for `db01`, and inspect the final value for each host.
6. Use `ansible -i inventories/lab/hosts.yml webservers --list-hosts` to verify scope. Only test `ansible.builtin.ping` after SSH is configured in the lab.
7. Try adding a host to a second group and setting different variables in both groups to observe precedence rules; fix the configuration so there is no ambiguous conflict.

### Self-Check Questions

**1. What two names does `web01 ansible_host=192.0.2.11` have?**  
`web01` is the host name in the inventory; `192.0.2.11` is the address Ansible will connect to according to the `ansible_host` variable.

**2. In INI, what does `[app:children]` declare?**  
A list of **child groups** of `app`. The lines below it are group names, not individual host names.

**3. Why can `http_port=8080` in `[webservers:vars]` differ from `http_port: 8080` in YAML?**  
Because values in an INI `:vars` section are treated as strings, whereas YAML in the example above parses `8080` as an integer.

**4. Which commands inspect groups/hosts without SSHing to target machines?**  
`ansible-inventory -i path/to/hosts.yml --graph`, `--list`, or `ansible ... --list-hosts`.

**5. Should SSH passwords be put into an inventory in Git?**  
No. Use an appropriate secret mechanism, such as variable files encrypted with Ansible Vault, while also managing access permissions and runtime output.

**6. Does a static inventory automatically discover new machines in the cloud?**  
No. You must update the static file or switch to an appropriate dynamic inventory source.

The most important skill when writing a static inventory is **expressing hosts and groups clearly, understanding which variables are inherited, selecting the exact inventory at runtime, and verifying the machine list before impacting infrastructure**. Once you master that, playbooks, roles, collections, and Jinja2 templates have a reliable input foundation to operate many machines consistently.

## References

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Working with patterns](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence)
