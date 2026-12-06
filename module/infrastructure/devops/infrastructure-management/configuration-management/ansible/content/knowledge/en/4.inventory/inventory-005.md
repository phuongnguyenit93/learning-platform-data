# Declaring Connection Variables on Hosts or Groups in Ansible

## 1. Why Are Connection Variables Needed in Inventory?

When automating configuration with Ansible, playbooks state **what needs to be done**, while the inventory helps define **which machines to do it on and how to connect**. Machines in the same system often differ in IP address, SSH port, login account, privilege escalation method, or connection type. Writing these values repeatedly in every playbook makes switching environments from development to staging or production hard to control.

Ansible lets you declare **connection variables** for individual hosts or host groups. During a run, Ansible resolves the effective values for each host and supplies them to the connection, privilege escalation, or module execution mechanisms. The same playbook can therefore manage many machines consistently while respecting connection differences.

After this lesson, learners will be able to:

- Distinguish inventory host names from actual connection addresses.
- Choose the right place to put `ansible_host`, `ansible_user`, `ansible_port`, SSH keys, and privilege escalation variables.
- Organize `group_vars/` and `host_vars/` to reuse shared configuration and override per-machine exceptions.
- Explain variable precedence when a host belongs to multiple groups or values are declared in multiple places.
- Verify resolved variables, test connectivity, and diagnose errors without leaking sensitive information.

## 2. Concepts: Hosts, Groups, and Connection Variables

Suppose the inventory contains:

```ini
[web]
web01
web02
```

`web01` and `web02` are **host names in the inventory**. They do not have to be resolvable DNS names. If a host declares `ansible_host: 192.0.2.11`, Ansible uses `192.0.2.11` when establishing the connection while still identifying the host as `web01` when matching patterns, loading `host_vars`, and displaying output.

**Host variables** apply to a specific host; **group variables** are shared values inherited by group members. The `all` group contains every host in the inventory; a host can belong to multiple groups. Variables are merged into a per-host context before or during play and task processing.

```mermaid
flowchart TD
    I["Inventory: host names and groups"]
    A["group_vars/all.yml: common values"]
    G["group_vars/web.yml: web group values"]
    H["host_vars/web01.yml: web01 machine exceptions"]
    R["Resolved variables for web01"]
    C["Connection plugin: SSH, WinRM, network_cli..."]
    M["Target machine"]
    I --> R
    A --> R
    G --> R
    H --> R
    R --> C --> M
```

For variables within the same inventory scope and with no higher-precedence source, **host variables take precedence over group variables**, and child group variables usually take precedence over parent groups. However, Ansible's variable precedence system extends beyond the inventory: play, role, task, and `--extra-vars` variables can make the final value differ from expectations. Therefore, you must consider both **declaration scope** and **variable source**.

## 3. Commonly Used Connection Variables

| Variable | Function | Example |
| --- | --- | --- |
| `ansible_host` | Address or DNS name of the machine to connect to, which may differ from the inventory host name. | `192.0.2.11`, `web.internal.example` |
| `ansible_user` | Login account on the target machine. | `deployer` |
| `ansible_port` | Connection port to the target machine, not the web application port. | `22`, `2222` |
| `ansible_connection` | Selects the connection plugin. Usually `ssh` for Linux; other targets may use `winrm`, `local`, or network device plugins. | `ssh` |
| `ansible_ssh_private_key_file` | Path to the private SSH key file **on the control node**. | `~/.ssh/staging_ed25519` |
| `ansible_ssh_common_args` | Extra SSH arguments, such as routing through a jump host. | `-o ProxyJump=bastion.example` |
| `ansible_python_interpreter` | Python interpreter used to run Python modules on the managed node when applicable. | `/usr/bin/python3` |
| `ansible_become` | Requests privilege escalation for tasks, when supported by the connection and escalation mechanism. | `true` |
| `ansible_become_user` | Target account after privilege escalation. | `root` |
| `ansible_become_method` | Privilege escalation method. | `sudo` |

**Two separate authentication layers:** `ansible_user` determines **who to log in as**, whereas `ansible_become_user` determines **whose privileges the task runs with** after connecting. Setting `ansible_become: true` does not grant sudo rights by itself; the target machine must still permit appropriate escalation. If an environment requires passwords, variables like `ansible_password` or `ansible_become_password` are **secrets** and must be provided securely rather than written plainly in the inventory.

The `ansible_python_interpreter` variable specifies where Python modules execute on the target machine; it does not install Python automatically and does not control the interpreter running `ansible-playbook` on the control node.

## 4. Complete Example: Web Group Uses SSH, One Host Has an Exception

The example below uses Linux and an SSH key on the control node. Addresses in the `192.0.2.0/24` range are **for documentation only**; replace them with real DNS/IPs when practicing. Assume accounts and SSH keys are authorized, and hosts using `become` have appropriate sudo policies configured.

A project can organize files as follows:

```text
ansible-project/
├── inventories/
│   └── staging/
│       ├── hosts.ini
│       ├── group_vars/
│       │   ├── all.yml
│       │   ├── web.yml
│       │   └── db.yml
│       └── host_vars/
│           ├── web01.yml
│           ├── web02.yml
│           └── db01.yml
└── site.yml
```

### 4.1. Declaring Group Members

**`inventories/staging/hosts.ini`**

```ini
[web]
web01
web02

[db]
db01
```

This inventory contains two groups, `web` and `db`. Host names must match the file names in `host_vars` so Ansible loads the corresponding variables automatically. In this layout, `group_vars` and `host_vars` sit alongside the inventory file selected by `-i`, enabling Ansible to auto-discover variable files by group and host name.

### 4.2. Declaring Common Values for All Hosts

**`inventories/staging/group_vars/all.yml`**

```yaml
---
ansible_connection: ssh
ansible_user: deployer
ansible_port: 22
ansible_ssh_private_key_file: "~/.ssh/staging_ed25519"
ansible_become: false
```

Common settings are written once. The key path in the example is for a Linux/macOS-style control node; adjust for your operating system, user directory, and actual key provisioning. Do not store **private key contents** in YAML files or Git.

### 4.3. Overriding by Group Function

**`inventories/staging/group_vars/web.yml`**

```yaml
---
ansible_user: webdeploy
ansible_port: 2222
ansible_become: true
ansible_become_method: sudo
ansible_become_user: root
```

Both `web01` and `web02` inherit account `webdeploy`, port `2222`, and privilege escalation from the `web` group, unless a higher-precedence variable source applies. Unoverridden values from `group_vars/all.yml` remain in effect, such as `ansible_connection: ssh` and the SSH key path.

**`inventories/staging/group_vars/db.yml`**

```yaml
---
ansible_user: dbops
```

The `db` group uses `dbops` while still inheriting port `22` and `ansible_become: false` from `all`.

### 4.4. Recording Per-Host Exceptions

**`inventories/staging/host_vars/web01.yml`**

```yaml
---
ansible_host: 192.0.2.11
ansible_port: 22
```

**`inventories/staging/host_vars/web02.yml`**

```yaml
---
ansible_host: 192.0.2.12
```

**`inventories/staging/host_vars/db01.yml`**

```yaml
---
ansible_host: 192.0.2.21
```

For `web01`, the host-level port `22` overrides the `web` group's `2222`. For `web02`, no host-level port is declared, so `2222` is inherited from the group. `db01` receives port `22` from the `all` group.

| Inventory host | Connection address | Effective user | SSH port | Become |
| --- | --- | --- | --- | --- |
| `web01` | `192.0.2.11` | `webdeploy` | `22` | `true`, sudo to root |
| `web02` | `192.0.2.12` | `webdeploy` | `2222` | `true`, sudo to root |
| `db01` | `192.0.2.21` | `dbops` | `22` | `false` |

**This is the expected result for this exact example**, assuming no other config or variable source overrides these values. How to verify in a real environment is covered in the next section.

## 5. Verifying Which Values Ansible Selects

From the `ansible-project/` root directory, inspect the inventory structure first:

```bash
ansible-inventory -i inventories/staging/hosts.ini --graph
ansible-inventory -i inventories/staging/hosts.ini --list
```

`--graph` lets you view group–host relationships, while `--list` displays resolved inventory data. To focus on individual hosts, run:

```bash
ansible-inventory -i inventories/staging/hosts.ini --host web01
ansible-inventory -i inventories/staging/hosts.ini --host web02
ansible-inventory -i inventories/staging/hosts.ini --host db01
```

In `web01`'s output, you should see `ansible_host` as `192.0.2.11`, `ansible_user` as `webdeploy`, and `ansible_port` as `22`. For `web02`, the expected port is `2222`. These loaded values help verify the combination of `all`, group, and host **before opening connections to target machines**.

**Note on secrets:** `ansible-inventory --list` and `--host` can output inventory variables, including sensitive data if you have loaded them. Only run or save output in protected locations; do not paste full results into tickets or public log systems.

Next, verify the playbook selects the right hosts:

```bash
ansible-playbook -i inventories/staging/hosts.ini site.yml --list-hosts
```

Minimal `site.yml` example to observe the host/group split:

```yaml
---
- name: Inspect connection information for the web group
  hosts: web
  gather_facts: false
  tasks:
    - name: Display inventory name, address, and expected port
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} ->
          {{ ansible_host | default(inventory_hostname) }}:
          {{ ansible_port | default(22) }}
          (user={{ ansible_user | default('undeclared') }})
```

The `debug` task only illustrates how variables are provided to each host; it does not prove that SSH, keys, or sudo permissions are valid.

After replacing illustrative addresses with real machines and configuring valid authentication, check the ability to run Python modules via Ansible:

```bash
# Temporarily disable become solely for testing SSH login
ansible -i inventories/staging/hosts.ini web \
  -m ansible.builtin.ping -e ansible_become=false

# Test execution using the escalated privileges declared for the web group
ansible -i inventories/staging/hosts.ini web \
  -m ansible.builtin.command -a "id -un"
```

`ansible.builtin.ping` tests the ability to run an Ansible module over the connection (usually requiring Python on Linux), **not ICMP ping**. Values passed via `-e` have very high variable precedence, so here it is only used to test **SSH connectivity without privilege escalation**. The second command uses `ansible_become: true` from the `web` group and is expected to return `root` if sudo is permitted. Do not make the test option `-e ansible_become=false` part of real operational commands if tasks require elevated privileges.

## 6. Alternative Declaration Methods and Appropriate Choices

Besides `group_vars`/`host_vars` files, Ansible allows declaring variables directly inside an INI inventory:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_port=22
web02 ansible_host=192.0.2.12

[web:vars]
ansible_connection=ssh
ansible_user=webdeploy
ansible_port=2222
```

This snippet illustrates **an alternative way of writing** to achieve similar host/group behavior, not a file to place alongside the structure in section 4. For small projects, writing variables inside the inventory may suffice. With many hosts and groups, separating variable files generally makes reviews, reuse, and change tracking easier.

An inventory can also be declared in YAML:

```yaml
---
all:
  children:
    web:
      vars:
        ansible_user: webdeploy
        ansible_port: 2222
      hosts:
        web01:
          ansible_host: 192.0.2.11
          ansible_port: 22
        web02:
          ansible_host: 192.0.2.12
```

In YAML syntax, group variables sit under `vars`, and hosts sit under `hosts`. YAML suits complex data structures and explicit representation of booleans or lists. Ensure file extensions, syntax, and inventory plugins align with how Ansible reads the file.

**Rule of thumb for placing variables:** put data shared across all hosts in `all`; put shared connection settings for a group of machines in the group; put exceptions like special ports or individual real addresses in `host_vars`. Avoid copying the same parameter across dozens of hosts if it is truly a shared group attribute.

## 7. Precedence and Conflicts When a Host Belongs to Multiple Groups

When a host belongs to multiple groups, distinguish two relationship types:

1. **Parent–child:** child groups can inherit parent group variables; for the same variable name at the inventory layer, the child group's value usually takes precedence.
2. **Sibling groups:** if both set the same variable name, Ansible merges groups at the same level in alphabetical order by group name and provides the `ansible_group_priority` option to adjust the order when needed.

Example:

```ini
[production:children]
web

[web]
web01
```

If `group_vars/production.yml` declares `ansible_user: deployer` while `group_vars/web.yml` declares `ansible_user: webdeploy`, `web01` typically uses `webdeploy` from the child group `web`. Any specific value in `host_vars/web01.yml` continues to take precedence within **the same inventory/host variable layer**.

For a host belonging simultaneously to two sibling groups with conflicting values, **avoid ambiguous designs**. If `ansible_group_priority` is needed, declare it in the **inventory source** because Ansible needs that information while loading and merging groups; placing it in `group_vars` has no effect at that stage.

Beyond group merging rules, other sources can have higher precedence, such as:

- Variables in plays/tasks/roles can override values from the inventory depending on variable type and precedence level.
- `--extra-vars` has very high precedence; passing `-e ansible_user=other` is an intentional way to override the account declared in the inventory.
- **Connection variables are variables**: for example, `ansible_user` declared in the inventory can take precedence over the `-u` command-line option when Ansible resolves configuration.

Therefore, you cannot simply assume “whichever value is written last wins” when variables come from multiple sources. To understand actual runtime results, consult [Variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html#understanding-variable-precedence) and [general precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html), then verify the host's resolved context.

## 8. Non-SSH Connections: Windows, Network Devices, and Localhost

Connection variables can distinguish many kinds of managed nodes without changing the overall playbook organization.

**Example Windows machine group using WinRM over HTTPS** (configuration illustration only; requires WinRM, authentication, and the corresponding collection):

```yaml
---
# inventories/staging/group_vars/windows.yml
ansible_connection: winrm
ansible_port: 5986
ansible_winrm_scheme: https
ansible_winrm_transport: kerberos
```

For Windows, connectivity checks typically use `ansible.windows.win_ping` once the appropriate collection is installed; do not use `ansible.builtin.ping` the way you would for Linux hosts with Python. Settings such as accounts, Kerberos authentication, and certificates must fit the specific environment.

**Example operating on the control node:**

```ini
[local]
controller ansible_connection=local
```

`ansible_connection: local` causes tasks targeting that host to run locally via the local connection mechanism. Do not apply it by mistake to a remote machine group; doing so can make the playbook modify the control node itself instead of the intended managed nodes.

For network devices, the connection plugin may be `ansible.netcommon.network_cli` or `ansible.netcommon.httpapi`, often paired with `ansible_network_os` and dependent on the platform's collection. Connection parameters must be verified against the plugin/device documentation, as not every target uses an SSH shell and Python like Linux servers.

## 9. Protecting Accounts, Keys, and Passwords

Inventories are part of operational configuration and are usually stored in Git, so plan secret management when organizing `host_vars` and `group_vars`:

- **SSH keys:** only declare the **path** to the private key on the control node or execution environment; key access must be granted through secure mechanisms. Do not commit private keys to the repository.
- **Login/escalation passwords:** if `ansible_password` or `ansible_become_password` is needed, use Ansible Vault to encrypt files/values or an appropriate secret manager; do not put raw passwords in YAML, command lines, or CI logs.
- **Vault:** protects contents at rest; the decryption password must be supplied separately via a secure method. Do not confuse Vault with a mechanism that encrypts all output after decryption.
- **Logs and debugging:** avoid printing secret variables via `debug` or `ansible-inventory --list` in shared environments; use `no_log: true` on tasks handling secrets when appropriate.
- **Environment separation:** maintain separate inventories and access controls for staging/production to reduce the risk of selecting the wrong host or account.

An example sensitive-variable file layout could be `group_vars/web/vault.yml` encrypted with `ansible-vault encrypt`, while non-sensitive values stay in regular variable files. The encrypted file can be committed according to project policy, while the decryption password/key is managed separately.

## 10. Step-by-Step Troubleshooting

| Symptom | Causes to check | Verification step |
| --- | --- | --- |
| `No hosts matched` | Wrong group name or `--limit`, empty/wrong inventory file. | `ansible-inventory --graph`, `ansible-playbook --list-hosts`. |
| Host tries connecting to `web01` instead of IP | Missing or unloaded `ansible_host` in `host_vars/web01.yml`. | `ansible-inventory --host web01` and inventory path. |
| `Connection refused` or timeout | Wrong `ansible_port`, IP, firewall, SSH daemon, or jump host. | Read effective variables; verify network connectivity to real machine. |
| `Permission denied (publickey)` | Wrong `ansible_user`, private key, key path, or account permissions. | Compare `ansible_user`, `ansible_ssh_private_key_file`, and SSH config. |
| `Missing sudo password` | Group enables `ansible_become`, but host lacks permissions/auth source. | Check sudo, become method, and credential supply. |
| `Python interpreter not found` | Wrong interpreter path or Python not installed on target machine. | Check `ansible_python_interpreter`, OS baseline, and module type. |
| Host uses value from unexpected group | Host belongs to multiple groups; `host_vars` or higher-precedence var source exists. | Inspect group structure, variable sources, and `--extra-vars`. |
| Task runs directly on controller | `ansible_connection: local` or task uses `delegate_to`. | Verify connection plugin, play config, and task execution target. |

You can pass `-vvv` to a test command in a controlled environment to see more connection plugin details. However, verbose output can contain sensitive details; check where logs are stored and shared before enabling it. If an error occurs on only one machine, compare **that host's effective variables** with a working host to spot differences in port, address, user, or permissions.

## 11. Self-Check Exercises

**Exercise 1 — Predict the result.** Suppose `group_vars/all.yml` declares `ansible_port: 22`, `group_vars/web.yml` declares `ansible_port: 2222`, and `host_vars/web01.yml` declares `ansible_port: 2200`. Both `web01` and `web02` belong to `web`. Determine each host's port when no higher-precedence source is present.

**Exercise 2 — Spot the bug.** The inventory has host `web-prod-01`, but the variable file is named `host_vars/web01.yml`. Why might `ansible_host` fail to appear on the expected host? How should the file name or inventory alias be fixed?

**Exercise 3 — Connection and privilege escalation.** A host connects over SSH successfully as `deployer`, but a package installation task fails with a sudo error. Which variables and actual conditions on the managed node should be checked?

**Exercise 4 — Security.** If `group_vars/web.yml` contains `ansible_become_password` in plaintext, what organization pattern keeps automation working without exposing the password in Git?

**Exercise 5 — Verification.** Write two commands: one to view staging's groups/hosts, and one to view all resolved inventory variables specifically for `web02`. Explain why caution is needed when saving output.

**Suggested answers:** (1) `web01` uses `2200`, `web02` uses `2222`. (2) Files in `host_vars` must match the exact inventory hostname `web-prod-01`, unless another variable-loading mechanism is intentionally used. (3) Check `ansible_become`, `ansible_become_user`, `ansible_become_method`, password source if needed, and the account's sudo permissions. (4) Use Vault or a secret manager; manage the decryption key/password separately and avoid logging secrets. (5) `ansible-inventory -i inventories/staging/hosts.ini --graph` and `ansible-inventory -i inventories/staging/hosts.ini --host web02`; output can contain sensitive variables.

## References

- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Connecting to remote hosts](https://docs.ansible.com/projects/ansible/latest/inventory_guide/connection_details.html)
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Privilege escalation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html)
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
