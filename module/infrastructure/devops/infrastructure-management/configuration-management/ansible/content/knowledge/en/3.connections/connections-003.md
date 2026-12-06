# Distinguishing Inventory Host Names from Target Machine Addresses

In Ansible, the **inventory host name** is the identifier Ansible uses to select machines and look up variables; the **target machine address** is the hostname or IP that the connection plugin uses to reach the managed system. These two values **can be identical or different**. Clearly distinguishing them helps you write playbooks that remain stable when IPs change, organize multiple machine groups, use Jinja2 variables properly, and troubleshoot SSH errors accurately.

This lesson belongs to the **Connections** section of the infrastructure configuration automation with Ansible module. It uses SSH connections to Linux machines as the primary example; other connections such as network devices, Windows, or APIs may use their own plugins and variables.

## 1. Four Names That Are Easily Confused

Suppose you need to manage a web server. The operations team calls it `web-blue`, while the machine has IP `192.0.2.21` and its operating system reports its own hostname as `prod-web-07`.

| Concept | Example | Determined By | Used For |
| --- | --- | --- | --- |
| **Inventory name** (`inventory_hostname`) | `web-blue` | Key/alias declared in inventory or returned by an inventory plugin | Selecting hosts via `hosts`, displaying names in logs, looking up `hostvars` and groups |
| **Connection target** (`ansible_host`) | `192.0.2.21` | Connection variable if declared; if omitted, typically defaults to the inventory name as target | Specifying the IP/hostname used by SSH or the connection plugin |
| **DNS name** | `web07.internal.example` | DNS record or name resolution mechanism of the environment | Resolving a name to an IP; may be the value of `ansible_host` |
| **Operating system hostname** | `prod-web-07` | Actual configuration on the target Linux machine | System information received when gathering facts |

These names represent **different layers of information**:

- `inventory_hostname` is always the name Ansible knows a host by *in the current inventory*. It is a logical identifier and does not necessarily resolve via DNS.
- `ansible_host` is the variable used to specify the connection endpoint. It can be an **IP or a hostname**; the value does not have to be an IP.
- DNS only helps resolve a name used for connecting. A DNS record does not automatically become an inventory name.
- The OS hostname is a property of the running machine. Ansible can retrieve it via facts after connecting, but the actual hostname does not determine `inventory_hostname`.

**Key example:** A target machine can be represented as `web-blue` in the inventory, accessed via `192.0.2.21`, have a DNS record `web07.internal.example`, and have an OS hostname `prod-web-07`—and still be completely valid.

Addresses in `192.0.2.0/24` and `.example` names in this lesson are illustrative only. In practice, replace them with IPs, DNS names, and accounts from an authorized lab environment.

## 2. Ansible Selects Hosts and Establishes Connections in Two Steps

Consider the following diagram:

```text
Playbook: hosts: web
         |
         v
Inventory group [web]
    |                             |
    v                             v
web-blue                      web-green
inventory_hostname            inventory_hostname
    |                             |
    v                             v
ansible_host=192.0.2.21       ansible_host=web-green.internal.example
    |                             |
    +---- user, port, SSH key ----+
                  |
                  v
        SSH to target machines
                  |
                  v
        Execute modules on machines
```

There are two conceptually independent actions:

1. **Target identification and selection:** Ansible reads `hosts: web`, queries the inventory, and finds the hosts belonging to group `web`: `web-blue` and `web-green`. These names become `inventory_hostname`.
2. **Connection establishment:** For each target, the connection plugin uses `ansible_host` (if present), along with `ansible_user`, `ansible_port`, SSH key, and related settings to reach the actual endpoint.

Therefore, changing `ansible_host` from an old IP to a new IP **does not change the host name in plays and logs**. Conversely, renaming an inventory host changes the identifier that host patterns and variable lookup expressions may depend on.

### 2.1. INI Format Inventory Example

Create `inventory.ini`:

```ini
[web]
web-blue ansible_host=192.0.2.21 ansible_user=deploy ansible_port=22
web-green ansible_host=web-green.internal.example ansible_user=deploy

[database]
db-primary.internal.example ansible_user=deploy
```

How to read the three host lines:

| Inventory Name | `ansible_host` Value | SSH Target Used |
| --- | --- | --- |
| `web-blue` | `192.0.2.21` | `192.0.2.21` |
| `web-green` | `web-green.internal.example` | DNS name `web-green.internal.example`, then resolved per control node configuration |
| `db-primary.internal.example` | Undeclared | Ansible defaults to using `db-primary.internal.example` as the connection target |

The last line illustrates a case where **the inventory name is also the hostname to connect to**. It only works if the control node can resolve/reach this hostname, SSH succeeds, and the account has valid permissions.

The `[web]` and `[database]` syntax declares **groups**, not DNS names or target addresses. The pattern `hosts: web` selects both hosts in the `web` group; `hosts: web-blue` selects only the single host with the exact inventory name `web-blue`.

### 2.2. The Same Content in YAML Format

Similar hosts can be represented in `inventory.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-blue:
          ansible_host: 192.0.2.21
          ansible_user: deploy
          ansible_port: 22
        web-green:
          ansible_host: web-green.internal.example
          ansible_user: deploy
    database:
      hosts:
        db-primary.internal.example:
          ansible_user: deploy
```

In YAML format, **the key under `hosts:`** is the inventory name; `ansible_host` nested inside it is the variable specifying the endpoint. Do not confuse the `hosts:` key in an inventory (where hosts are declared) with the `hosts:` field in a playbook (where a host pattern is written to select hosts).

The two files above are **alternative representations** of the same example. In the hands-on steps below, choose only one inventory file to avoid needlessly adding duplicate hosts.

## 3. Understanding Similarly Named Variables

### 3.1. `inventory_hostname`: Logical Identifier

`inventory_hostname` is a special (magic) variable provided by Ansible for each host. You do not need to define it yourself.

For example, when a play runs on `web-blue`:

```yaml
- name: Print logical host name
  ansible.builtin.debug:
    msg: "Processing {{ inventory_hostname }}"
```

The message output is `Processing web-blue`, even though SSH actually connects to `192.0.2.21`.

Common places where the inventory name is used:

- The `hosts` field in a play to select a host or group.
- Keys in `hostvars`, e.g., `hostvars['web-blue']`.
- Elements in `groups['web']`.
- Labels shown in task output and `PLAY RECAP`.
- Filenames under `host_vars/` when organizing variables by inventory name.

Choose inventory names that are **stable, role-clear, and unique** within the inventory. Stable identifiers keep playbooks from needing edits every time a machine changes its network address.

### 3.2. `ansible_host`: Connection Target

`ansible_host` is a **connection variable**, not the host's name in the inventory. Example:

```ini
web-blue ansible_host=192.0.2.21
```

When selecting `web-blue`, Ansible uses `192.0.2.21` as the SSH connection target (under standard SSH configuration).

If `ansible_host` is omitted, Ansible generally uses `inventory_hostname` itself as the target. Thus `ansible_host` **is not guaranteed to exist** in host variables; do not write templates assuming `hostvars[...]['ansible_host']` can always be looked up.

When you need to print the target address safely even if `ansible_host` is undeclared:

```yaml
- name: Print connection endpoint
  ansible.builtin.debug:
    msg: "{{ ansible_host | default(inventory_hostname) }}"
```

Note: `ansible_host` only specifies the endpoint. Other variables determine **how** to connect: `ansible_connection` (connection plugin), `ansible_user` (account), `ansible_port` (port), `ansible_ssh_private_key_file` (SSH key, when applicable), and SSH arguments if needed. With jump hosts, VPNs, or NAT, the endpoint Ansible addresses may differ from the hostname/IP of the target machine's internal network interface.

### 3.3. `inventory_hostname_short` Is Not the OS Hostname

`inventory_hostname_short` is a short form derived from `inventory_hostname` by taking the portion before the first dot.

| `inventory_hostname` | `inventory_hostname_short` |
| --- | --- |
| `web-blue` | `web-blue` |
| `app-01.prod.example` | `app-01` |
| `192.0.2.21` | `192` |

The last example shows why using `inventory_hostname_short` to infer a real machine name is error-prone when the inventory name is an IP. It is purely a string transformation on the **inventory name string**, not a DNS or OS query.

### 3.4. `ansible_hostname`, `ansible_fqdn`, and Facts

When `gather_facts: true` is enabled or `ansible.builtin.setup` is run, Ansible attempts to retrieve information from the managed machine. On Linux machines, typical facts include:

- `ansible_facts['hostname']`: short hostname reported by the target system.
- `ansible_facts['fqdn']`: fully qualified domain name (FQDN) reported by the target system when collected.
- Legacy variable forms commonly seen: `ansible_hostname` and `ansible_fqdn`, whose availability depends on fact injection settings; prefer `ansible_facts['hostname']` and `ansible_facts['fqdn']` in new examples.

For example:

```text
inventory_hostname        = web-blue
ansible_host              = 192.0.2.21
ansible_facts['hostname'] = prod-web-07
ansible_facts['fqdn']     = prod-web-07.internal.example
```

These are hypothetical values for comparison, not data Ansible always returns. If facts are not gathered, those keys may not exist yet. The FQDN value depends on hostname and name resolution configuration on the target system; do not assume it equals `ansible_host`.

## 4. Choosing the Right Name in Playbooks, Variables, and Templates

### 4.1. `hosts` Selects Inventory Names/Groups

Suppose `inventory.ini` defines `web-blue`:

```yaml
---
- name: Inspect web-blue
  hosts: web-blue
  gather_facts: false
  tasks:
    - name: Print selected host
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}"
```

You must use `hosts: web-blue` or `hosts: web` to select the declared host. Writing `hosts: 192.0.2.21` **will not select** `web-blue` just because that IP appears in `ansible_host`. Host patterns match inventory names and groups.

### 4.2. `hostvars` Looks Up by Inventory Name

To access a variable of `web-blue` from a task:

```yaml
- name: Check address of web-blue
  ansible.builtin.debug:
    msg: >-
      Host web-blue connects via
      {{ hostvars['web-blue']['ansible_host'] | default('undeclared') }}
```

The expression `hostvars['web-blue']` uses the **inventory key**, not the target IP. If `ansible_host` is undeclared, the expression uses `default` to display a message instead of implicitly assuming the variable exists.

For hosts in a group, you can also iterate over `groups['web']` and use each item as a `hostvars` key. This is the basis for building configuration templates from server lists.

### 4.3. Do Not Equate Logical Names with Public Application Names

Inventory names help Ansible manage systems. The DNS name that browsers, load balancers, or other services access may be a separate value, such as `public_name: app.example`. Avoid automatically using `inventory_hostname` as public DNS or `ansible_host` as the SSL/TLS hostname unless the service design specifies so.

Example when declaring an application variable:

```yaml
# Application variable (not a connection variable)
public_name: app.example
```

In a reverse proxy configuration role, you will use `public_name` for the application-serving name. `ansible_host` only serves the administrative connection path as intended by the inventory.

### 4.4. Changing IPs While Keeping the Logical Name

Before changing machines:

```ini
web-blue ansible_host=192.0.2.21
```

After changing the machine's IP (or switching to a replacement machine managed under the same identifier):

```ini
web-blue ansible_host=192.0.2.45
```

Playbooks continue using `hosts: web-blue`; `inventory_hostname` remains `web-blue`; what needs updating is the connection endpoint. Ensure SSH keys, host key verification, permissions, and the new machine's state are checked per procedure before deploying changes.

**Conversely**, if you rename the inventory key from `web-blue` to `web-new`, you must inspect every host pattern, `host_vars`, `hostvars['web-blue']` expression, template, and document depending on the old name.

## 5. Verifying Layer by Layer with Ansible Tools

The following commands use `inventory.ini` from section 2. Replace all example addresses and names with real lab details if SSH connectivity is needed.

### 5.1. Viewing Hosts, Groups, and hostvars Without SSH

```bash
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --host web-blue
ansible-inventory -i inventory.ini --host db-primary.internal.example
ansible-inventory -i inventory.ini --list
```

Meaning of each command:

| Command | Used to Determine |
| --- | --- |
| `--graph` | Group structure and **inventory names** loaded by Ansible |
| `--host web-blue` | Inventory variables of `web-blue`, including `ansible_host` if declared |
| `--host db-primary.internal.example` | Variables of a host using an FQDN as its inventory key; may omit `ansible_host` |
| `--list` | Full inventory structure and associated variables |

These commands verify how Ansible **reads the inventory**; they **do not prove SSH connectivity succeeds** and do not return the actual OS hostname of the target.

### 5.2. Viewing Which Hosts a Playbook Will Select

Suppose you have playbook `inspect-hosts.yml`:

```yaml
---
- name: Compare inventory names and connection endpoints
  hosts: web
  gather_facts: false

  tasks:
    - name: Print information from inventory
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          inventory_short_name: "{{ inventory_hostname_short }}"
          connect_to: "{{ ansible_host | default(inventory_hostname) }}"
          connect_as_user: "{{ ansible_user | default('per connection config') }}"
```

Check syntax and host selection:

```bash
ansible-playbook -i inventory.ini inspect-hosts.yml --syntax-check
ansible-playbook -i inventory.ini inspect-hosts.yml --list-hosts
```

`--list-hosts` shows which inventory hosts match `hosts: web`. It does not test SSH or the hostname value on the target machine.

Then you can run `inspect-hosts.yml`. Because this `debug` task does not access target machines and `gather_facts: false`, displaying inventory variables **is not proof** that target machines are reachable.

### 5.3. Checking the Real Endpoint with SSH and Ansible Ping

When a real lab machine is available:

```bash
ssh -p 22 deploy@192.0.2.21 'hostname'
ansible -i inventory.ini web-blue -m ansible.builtin.ping
```

If using a dedicated private key, pass the appropriate key path, for example:

```bash
ansible -i inventory.ini web-blue \
  -m ansible.builtin.ping \
  --private-key ~/.ssh/id_ed25519_ansible
```

Direct SSH proves you can reach the endpoint with the chosen user and authentication method. The `ansible.builtin.ping` module checks connecting and running an Ansible module on the target machine; it **does not send ICMP pings** and typically requires compatible Python on the target Linux host.

### 5.4. Cross-Checking with the Linux Hostname After Connecting

Create `inspect-facts.yml`:

```yaml
---
- name: Compare logical name, endpoint, and Linux name
  hosts: web
  gather_facts: true

  tasks:
    - name: Print the four values to distinguish
      ansible.builtin.debug:
        msg:
          inventory_name: "{{ inventory_hostname }}"
          connection_target: "{{ ansible_host | default(inventory_hostname) }}"
          os_hostname: "{{ ansible_facts['hostname'] | default('no fact') }}"
          os_fqdn: "{{ ansible_facts['fqdn'] | default('no fact') }}"
```

Run against a test host configured for SSH:

```bash
ansible-playbook -i inventory.ini inspect-facts.yml \
  --limit web-blue \
  --private-key ~/.ssh/id_ed25519_ansible
```

With `gather_facts: true`, Ansible collects facts from the target before running tasks. If access and fact gathering succeed, you can observe the differences among `inventory_name`, `connection_target`, `os_hostname`, and `os_fqdn`. Note that the `setup` module requires appropriate Python on the Linux machine and may fail before `debug` runs if the environment does not meet requirements.

## 6. Real-World Scenarios and Common Mistakes

### Scenario A — Same Machine, Multiple Naming Schemes

A machine is named `prod-web-07` in Linux, but the DevOps team uses `web-blue` in the inventory. This is normal: `web-blue` represents the machine's logical role; `prod-web-07` reflects the OS-reported name. There is no need to force them to match.

### Scenario B — Same IP Address Appearing Under Two Aliases

```ini
[web]
frontend-blue ansible_host=192.0.2.21
frontend-legacy ansible_host=192.0.2.21
```

To Ansible, these are **two differently named inventory hosts**, even though the connection endpoint is the same. A play targeting both aliases may apply tasks **twice to the same endpoint**. That can increase runtime, cause conflicting changes, or produce side effects if tasks lack idempotency.

Sharing an IP can be intentional in special environments, but if two aliases actually refer to the same machine, review the inventory and group organization to avoid unintended duplicate processing.

### Scenario C — Two Machines Share the Same Linux Hostname

Two VMs may be created from the same image and both still report `ansible_facts['hostname'] = 'template-vm'`. If they are declared as `web-blue` and `web-green` in the inventory, Ansible still treats them as two distinct logical hosts. This is also a sign that OS hostname configuration needs attention, though it does not alter the inventory keys.

### Scenario D — `ansible_host` Is DNS, Underlying IP Changes

```ini
web-blue ansible_host=web-blue.internal.example
```

The IP address of `web-blue.internal.example` can be changed via DNS while the inventory name remains unchanged. The control node must resolve the DNS name accurately at connection time, and the target system / SSH host key must match the machine you intend to manage.

### Scenario E — Connecting Through a Jump Host

In a segmented network, SSH may need to pass through a bastion:

```ini
[web]
web-private ansible_host=10.10.2.15 ansible_user=deploy
```

The address `10.10.2.15` may then only be reachable via VPN or SSH ProxyJump. You still use `web-private` in playbooks. Routing and SSH through the bastion are configured separately; the inventory name does not turn into the bastion name, and `ansible_host` remains the target machine endpoint per the established connection model.

### Common Errors Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `Could not match supplied host pattern` | Using an IP/FQDN in `hosts` while inventory declares a different alias | Run `ansible-inventory --graph`; use the exact inventory host/group |
| `Could not resolve hostname web-blue` | Using an alias without DNS and without setting `ansible_host` | Inspect `--host web-blue` and add a valid connection IP/hostname |
| `Connection timed out` | Issue with `ansible_host` target, port, route, firewall, or VPN | Test SSH to the exact endpoint and check TCP/port |
| `Permission denied (publickey)` | Wrong `ansible_user`, key, or SSH permissions | Use `ssh -vv` with the right account/key and compare with inventory |
| `Host key verification failed` | Target SSH identity does not match recorded trusted info | Verify the host key via a trusted source, especially after replacing a machine/IP |
| Template reports `'ansible_host' is undefined` | Host lacks `ansible_host` and Ansible uses the inventory name as target | Use `ansible_host | default(inventory_hostname)` when a fallback is needed |
| `ansible_facts['hostname']` does not exist | Facts were not gathered or gathering failed | Check `gather_facts`, target connectivity/Python, and fact retrieval |
| Same machine appears twice in recap | Two different inventory names point to the same endpoint | Check aliases, IPs, and group relationships in the inventory |

## 7. Self-Check Exercises

Given the inventory:

```ini
[app]
api-a ansible_host=192.0.2.31 ansible_user=deploy
api-b.internal.example ansible_user=deploy
api-c ansible_host=api-c.internal.example ansible_user=deploy
```

**Question 1.** How many inventory names will a playbook with `hosts: app` run on?  
**Question 2.** If using `hosts: 192.0.2.31`, will host `api-a` be selected?  
**Question 3.** Which name will Ansible attempt to connect to for `api-b.internal.example` if `ansible_host` is not set?  
**Question 4.** What are the values of `inventory_hostname` and `ansible_host` on `api-c`, respectively?  
**Question 5.** If the OS on `api-a` reports hostname `app-node-18`, does `inventory_hostname` automatically change to match?

**Explanatory Answers:**

1. There are **3** hosts: `api-a`, `api-b.internal.example`, `api-c`.
2. **No**; the pattern `192.0.2.31` does not match the alias `api-a`, unless the inventory declares another host with that exact name.
3. It attempts to connect to **`api-b.internal.example`**; under standard SSH configuration, the control node must be able to resolve this name.
4. `inventory_hostname = api-c` and `ansible_host = api-c.internal.example`.
5. **No**; `inventory_hostname` remains `api-a`. The OS hostname is a separate fact, observable only when fact gathering succeeds.

## 8. Key Takeaways for Operating Multiple Machines

- Choose **stable, unique inventory names** to represent managed targets.
- Use `ansible_host` when the **connection address/hostname differs** from the inventory identifier, or when you want to decouple the connection address from the logical name.
- When `ansible_host` is undeclared, the inventory name is typically used as the default target; ensure DNS, routing, and SSH work.
- Use `inventory_hostname` and `groups`/`hostvars` to select and reference machines; use `ansible_facts['hostname']` when you need the **hostname reported by the target OS**.
- Verify the inventory with `ansible-inventory`, verify host selection with `--list-hosts`, verify SSH with real connections, and verify facts with a play using `gather_facts: true`.
- When changing an IP, DNS, or target machine, re-verify connectivity, host keys, and permissions before applying configuration-changing playbooks.

Mastering the distinction between the **inventory identifier**, **connection endpoint**, and **OS hostname** helps you write reliable playbooks, Jinja2 variables, and role structures even when deploying across many machines or environments.
