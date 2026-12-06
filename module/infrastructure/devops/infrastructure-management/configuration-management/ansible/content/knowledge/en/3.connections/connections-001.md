# Configuring SSH Keys, Connection Accounts, and Host Key Checking in Ansible

## 1. Where Does SSH Connection Fit in the Ansible Workflow?

In a configuration automation system, the **Ansible control node** reads the inventory and playbook, then connects to the **managed nodes** to execute tasks. For most Linux/Unix machines, Ansible uses SSH as the standard connection method. On Windows, network devices, or API-driven systems, Ansible can use other connection plugins; this lesson focuses on **SSH to Linux/Unix machines**.

For example, an operations team wants to configure Nginx on 30 web servers. Before running the package installation module, Ansible needs to answer these questions:

1. Which **address and port** will the control node connect to?
2. Which **SSH account** on the target machine does Ansible log in with?
3. Which **public key** corresponding to which private key will the target machine use to authenticate that account?
4. How does the control node verify that it is talking to the **right SSH server**?
5. After logging in, which tasks need **privilege escalation** to modify the system?

These layers are distinct, even though they all contain the word "key" or "user":

| Component | Role | Example |
|---|---|---|
| **SSH user** | The account Ansible logs into on the target machine | `deploy` |
| **User private key / public key** | Proves the user has login permission; the private key is kept on the control node, and the public key is authorized on the target machine | `id_ed25519_ansible` and `id_ed25519_ansible.pub` |
| **SSH host key** | Allows the SSH client to verify the **server's** identity, preventing misconnection or spoofing | The target machine's `ssh_host_ed25519_key.pub` public key |
| **Privilege escalation (`become`)** | Runs certain tasks with higher privileges **after SSH has succeeded** | `sudo` to install packages |

> **Core principle:** The user key answers "Who am I and am I allowed to log in?"; the host key answers "Is the server I am connecting to actually the verified server?". The two mechanisms do not replace each other.

Connection flow diagram:

~~~mermaid
flowchart LR
    A["Ansible control node<br/>private key + known_hosts"] -->|"SSH to host:port"| B["sshd on managed node<br/>host private key"]
    B -->|"Presents host key"| A
    A -->|"Verifies host identity"| C{"Host key matches<br/>trusted source?"}
    C -->|"No"| D["Stop and verify"]
    C -->|"Yes"| E["Authenticate user key<br/>via authorized_keys"]
    E --> F["Execute task as SSH user"]
    F -->|"Task requires elevated privileges"| G["sudo / become"]
~~~

## 2. Prerequisites Before Configuration

The examples in this lesson assume:

- The control node runs Linux, macOS, or a compatible shell environment such as WSL, with an OpenSSH client and Ansible installed.
- Two target machines `web01.example.internal` and `web02.example.internal` have the `sshd` service running.
- The control node can resolve hostnames and traverse firewalls to the SSH port (typically TCP 22), or has an authorized path through a bastion.
- The operator **has been granted appropriate administrative privileges** to create accounts and install public keys, and has a trusted channel to verify host key fingerprints.
- The hostnames and account names in the examples are illustrative values and must be replaced with your actual environment values.

Checking DNS and network reachability is the first step, but **being able to reach port 22 does not prove SSH is secure or login will succeed**. Host key verification and user authentication must still take place afterward.

## 3. Generating an SSH Key Pair for Ansible

### 3.1. Generating the Keys on the Control Node

On the control node, run:

~~~bash
mkdir -p ~/.ssh
chmod 700 ~/.ssh

ssh-keygen -t ed25519 -a 100 \
  -C "ansible-control" \
  -f ~/.ssh/id_ed25519_ansible
~~~

Meaning of the flags:

- `-t ed25519`: generates an Ed25519 key, suitable for most modern OpenSSH environments.
- `-a 100`: sets the number of KDF rounds protecting the private key when encrypted with a passphrase.
- `-C`: adds an identifying comment to the public key; it does **not** determine access permissions.
- `-f`: specifies the two files `id_ed25519_ansible` (private key) and `id_ed25519_ansible.pub` (public key).

You should set a sufficiently strong **passphrase** for the private key. If your organization has specific cryptographic policies (for example, environments requiring FIPS-compliant algorithms), use a key type and OpenSSH configuration approved by the organization.

Verify the existence and permissions on the control node:

~~~bash
chmod 600 ~/.ssh/id_ed25519_ansible
chmod 644 ~/.ssh/id_ed25519_ansible.pub

ssh-keygen -lf ~/.ssh/id_ed25519_ansible.pub -E sha256
~~~

Only share the contents of `.pub` when granting login access. **Do not send, paste into tickets, commit to repositories, or write to logs** the contents of the private key `id_ed25519_ansible`. Anyone who possesses the private key and can unlock it can attempt to authenticate to the machines that authorize the corresponding public key.

### 3.2. Using ssh-agent When the Private Key Has a Passphrase

When running commands repeatedly, you can load the key into `ssh-agent`:

~~~bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_ansible
ssh-add -l
~~~

`ssh-add` will prompt for the passphrase according to the key policy. Afterward, SSH and Ansible can use the loaded key through the agent without requiring you to enter the passphrase on every connection. This is a sample interactive session; in CI environments or shared servers, you must manage the agent lifecycle, socket permissions, and key lifetime appropriately. Avoid enabling SSH agent forwarding without a specific requirement and a clear risk assessment.

## 4. Creating a Connection Account on the Target Machine and Granting the Public Key

### 4.1. Preparing a Dedicated Account for Automation

The SSH login account should generally be a **dedicated, least-privilege account**, rather than logging in directly as `root` by default. For example, on Ubuntu/Debian, an administrator with valid privileges can create the account:

~~~bash
sudo adduser --disabled-password --gecos "" deploy
~~~

This command is an example for one OS family; user/group management differs across distributions. `--disabled-password` does not automatically install an SSH public key and does not mean all login methods are disabled: the account can still log in with a key if `sshd` and account policies allow it.

If some playbooks require system administration, grant `sudo` privileges following the organization's **least privilege** policy. Do not automatically configure `NOPASSWD: ALL` just to make Ansible easier to run. SSH login and `sudo` privilege escalation are two separate authentication/authorization steps.

### 4.2. Installing the Public Key into authorized_keys

Before connecting over SSH for the first time, **verify the host key** as described in section 5. Once the server has been verified and the `deploy` account has an authorized initial login method, you can run:

~~~bash
ssh-copy-id -i ~/.ssh/id_ed25519_ansible.pub \
  deploy@web01.example.internal
~~~

`ssh-copy-id` appends the public key to `~deploy/.ssh/authorized_keys` on the target machine. This tool usually requires a previously working login method, such as an allowed password or an already authorized administrative key. If policy disables password authentication from the start, an administrator can install the public key via console, cloud-init, image provisioning, or an appropriate trusted administrative channel.

Permissions that generally need to be correct on the target machine:

~~~bash
# Run within the deploy account session on the target machine:
chmod 700 ~/.ssh
chmod 600 ~/.ssh/authorized_keys
~~~

The home directory, `.ssh`, and `authorized_keys` must also belong to the proper owner and must not have unsafe write permissions for other accounts. `sshd` may reject key authentication if permissions or ownership violate `StrictModes` policy. If the `authorized_keys` file does not exist yet, create it via a trusted administrative tool, ensuring existing authorized keys are preserved.

**Do not mix up locations:** the private key resides on the control node; the user's public key resides in `authorized_keys` on the target machine; the server's private key resides in the `sshd` configuration on the target machine itself. Copying the user private key to every managed node significantly increases the risk of key exposure.

## 5. Verifying the SSH Host Key Before Trusting the Server

### 5.1. What Risk Does the Host Key Protect Against?

When connecting to `web01.example.internal`, the client must know whether the server responding is genuinely the intended `web01`. If you only authenticate the user key without checking the host key, an impersonating intermediary machine could trick you into connecting to the wrong target.

OpenSSH stores trusted host keys in `~/.ssh/known_hosts` (or another configured source per `ssh_config`). On the first connection, the client may display a fingerprint and ask whether to accept the host key. **Only type `yes` when the fingerprint has been verified through a trusted channel**; "because the address looks right" is not enough.

There are two fingerprint concepts to distinguish:

| Fingerprint Type | Belongs to Which Key? | Purpose |
|---|---|---|
| User public key fingerprint | `~/.ssh/id_ed25519_ansible.pub` on the control node | Managing the identity of the key used to log in |
| SSH host key fingerprint | `/etc/ssh/ssh_host_ed25519_key.pub` on the target machine | Verifying the identity of the SSH server |

The host key fingerprint should be provided via an administrative console, a machine provisioning workflow, or a key source managed independently of the SSH connection being verified.

### 5.2. Reading the Fingerprint from a Trusted Channel

An administrator can open a direct trusted console to the target machine and run:

~~~bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256
~~~

An example output looks like `256 SHA256:... root@web01 (ED25519)`. You must record the **exact actual fingerprint** and corresponding algorithm; the `...` notation in this lesson is only illustrative, not a fingerprint to use.

On the control node, you can **collect** the public key the server is advertising and inspect its fingerprint:

~~~bash
ssh-keyscan -H -t ed25519 web01.example.internal \
  > /tmp/web01_hostkey.scan

ssh-keygen -lf /tmp/web01_hostkey.scan -E sha256
~~~

Compare the result with the fingerprint obtained via the console or trusted channel. **`ssh-keyscan` only retrieves the key over the network; it does not verify that the key belongs to the real server.** If the two fingerprints differ, stop and inspect the information source, DNS/network path, and machine provisioning status.

Once the fingerprint matches, you can add the verified key line to `known_hosts`:

~~~bash
mkdir -p ~/.ssh
chmod 700 ~/.ssh
cat /tmp/web01_hostkey.scan >> ~/.ssh/known_hosts
chmod 600 ~/.ssh/known_hosts
~~~

The scanned file contains the **public host key**, not the server's private key. `ssh-keyscan -H` writes the hostname in hashed form in the target file. On production systems, use organization-managed processes and tools to avoid adding duplicate records and to handle host key changes properly.

When connecting over a non-default port, such as `2222`, both the scan and verification commands must use the same port:

~~~bash
ssh-keyscan -H -p 2222 -t ed25519 web01.example.internal \
  > /tmp/web01_port2222.scan
ssh-keygen -lf /tmp/web01_port2222.scan -E sha256
~~~

`known_hosts` distinguishes connections on custom ports using the corresponding host/port identifier format, such as `[web01.example.internal]:2222` before hashing.

### 5.3. How to Handle a Changed Host Key

The `REMOTE HOST IDENTIFICATION HAS CHANGED!` error can appear after rebuilding a VM, rotating server keys, changing DNS, or during a spoofing attempt. **Do not automatically delete and accept the new key** without verifying the cause.

After an administrator confirms the machine was replaced and verifies the new fingerprint through a trusted channel, you can remove the old entry on the control node:

~~~bash
ssh-keygen -R web01.example.internal
~~~

Next, register the **verified** host key again. For a non-default port, use the `[web01.example.internal]:2222` identifier format when removing the corresponding entry. The `ssh-keygen -R` command only modifies data in `known_hosts` on the client side; it does not rotate keys on the server.

In environments where hosts are provisioned continuously, organizations can consider **SSH host certificates / host CA** or verified `known_hosts` distribution mechanisms from an administrative source instead of manually checking each machine. That mechanism still requires a root of trust and clear key management procedures.

### 5.4. Keeping Host Key Checking Enabled in Ansible

Ansible uses the SSH host key checking mechanism for standard SSH connections. Example configuration:

~~~ini
# ansible.cfg
[defaults]
host_key_checking = True
~~~

In automated deployments, proactively distribute trusted host keys before running playbooks. Do not use `StrictHostKeyChecking=no` or `ANSIBLE_HOST_KEY_CHECKING=False` as a permanent workaround for host verification errors; disabling checks removes the ability to detect spoofed servers.

## 6. Configuring Accounts and SSH Keys in the Ansible Inventory

Suppose the `deploy` user's public key has been installed on both machines and both host keys have been verified. Create `inventory.ini`:

~~~ini
[web]
web01.example.internal
web02.example.internal

[web:vars]
ansible_connection=ssh
ansible_user=deploy
ansible_port=22
ansible_ssh_private_key_file=~/.ssh/id_ed25519_ansible
~~~

Main parameters:

| Parameter | Meaning | Usage |
|---|---|---|
| `ansible_host` | Actual address used to connect if different from the inventory hostname | `web1 ansible_host=192.0.2.10` |
| `ansible_user` | SSH user on the managed node | `deploy` |
| `ansible_port` | SSH port on the managed node | `22` or an administrator-specified port |
| `ansible_connection` | Connection plugin | `ssh` for OpenSSH |
| `ansible_ssh_private_key_file` | Path to the private key **on the control node** | `~/.ssh/id_ed25519_ansible` |
| `ansible_become` | Enables privilege escalation when executing tasks | `true` when needed |
| `ansible_become_method` | Privilege escalation method | `sudo` |

Connection parameters can be declared in inventory, `group_vars`, `host_vars`, command-line options, or playbooks following Ansible's precedence rules. When a value is unexpectedly overridden, inspect all configuration sources setting that variable.

If each host uses a different port:

~~~ini
[web]
web01.example.internal ansible_port=22
web02.example.internal ansible_port=2222

[web:vars]
ansible_user=deploy
ansible_ssh_private_key_file=~/.ssh/id_ed25519_ansible
~~~

When sharing an account and key across a group, access changes can be managed centrally. In large environments, dynamic inventory pulling machine lists from cloud/CMDB helps reduce drift compared to manually listing hosts.

**Do not put passwords, tokens, or private keys into an inventory stored in Git.** Sensitive data genuinely needed for tasks should be managed through an appropriate mechanism, such as Ansible Vault for secret variables or the system's secret manager. Vault encrypts content at rest but does not replace access control, key lifecycle management, and task output protection.

## 7. Testing Connectivity Before Running Large Playbooks

### 7.1. Testing Direct SSH

From the control node:

~~~bash
ssh -i ~/.ssh/id_ed25519_ansible \
  -o IdentitiesOnly=yes \
  deploy@web01.example.internal 'id -un'
~~~

If the connection succeeds, the output is typically `deploy`. `IdentitiesOnly=yes` ensures SSH only tries the configured/specified identities when the agent holds multiple keys. If the target machine uses a custom port, add `-p 2222`. If a host key warning appears, handle it according to section 5 before running automation.

### 7.2. Checking the Inventory and the ping Module

~~~bash
ansible-inventory -i inventory.ini --graph

ansible -i inventory.ini web -m ansible.builtin.ping
~~~

The `ansible.builtin.ping` module **is not an ICMP ping**. It checks whether Ansible can connect, execute a module via a suitable Python environment on the managed node, and return `pong`. Therefore, a failure from this module could be caused by SSH connectivity, execution permissions, or Python, rather than necessarily the network.

If you want to test with a simple command on a host lacking Python:

~~~bash
ansible -i inventory.ini web \
  -m ansible.builtin.raw -a 'id -un'
~~~

`raw` sends a command over the connection plugin without requiring Python on the host for this module itself. This is a diagnostic step; regular Python modules still require an appropriate runtime.

### 7.3. Distinguishing the SSH User from the become User

The following playbook checks the connection user and the user after privilege escalation:

~~~yaml
---
- name: Verify SSH and sudo
  hosts: web
  gather_facts: false
  tasks:
    - name: Read SSH login account
      ansible.builtin.command: id -un
      register: ssh_identity
      changed_when: false

    - name: Display SSH account
      ansible.builtin.debug:
        var: ssh_identity.stdout

    - name: Read account after privilege escalation
      ansible.builtin.command: id -un
      become: true
      register: elevated_identity
      changed_when: false

    - name: Display account after privilege escalation
      ansible.builtin.debug:
        var: elevated_identity.stdout
~~~

Run it (if `sudo` configuration requires a password):

~~~bash
ansible-playbook -i inventory.ini check-identity.yml \
  --ask-become-pass
~~~

With standard configurations, the first task runs as `deploy`, while the task with `become: true` uses `sudo` to run as `root` if authorized. `--ask-become-pass` prompts for the privilege escalation password, which is **different** from the passphrase unlocking the SSH private key. Not every environment permits escalation to root; if the sudo policy denies it, the playbook should fail and the operator must adjust permissions through the approval process.

For configuration changes with high impact, you can combine host limiting with `--limit web01.example.internal`, syntax checking, and `--check --diff` mode. These modes depend on each module's support and do not guarantee every effect is simulated accurately.

## 8. Connecting via a Bastion and Managing Multiple Environments

Some target machines reside in private networks so the control node cannot SSH directly. If the organization provides a controlled bastion, OpenSSH can use `ProxyJump`:

~~~ini
[private_web]
web01.internal.example
web02.internal.example

[private_web:vars]
ansible_connection=ssh
ansible_user=deploy
ansible_ssh_private_key_file=~/.ssh/id_ed25519_ansible
ansible_ssh_common_args='-o ProxyJump=ops@bastion.example.internal'
~~~

This example assumes the control node is permitted to SSH to the bastion, the bastion has network reachability to the target hosts, and authentication methods for both hops are configured. **Both the bastion host key and the target host keys must be verified**; using a jump host does not exempt target identity verification. Keeping the private key on the control node and using ProxyJump generally avoids copying the private key to the bastion.

In practice, an administration team may maintain separate inventories for `dev`, `staging`, and `production`; each environment has different accounts, ports, escalation policies, and host keys. Before running, clearly identify the inventory and limit hosts to avoid applying configurations to the wrong environment.

## 9. Diagnosing Common Connection Errors

| Symptom | Causes to Check | Resolution |
|---|---|---|
| `Permission denied (publickey)` | Wrong `ansible_user`, wrong private key, unauthorized public key, incorrect `.ssh`/`authorized_keys` permissions, key rejected by SSH policy | Test `ssh -i ...` directly, check the public key on the right account and inspect `sshd` logs via an administrative channel |
| `Host key verification failed` | Host does not yet have a trusted key in `known_hosts`, or the advertised key does not match | Verify the fingerprint via a trusted channel, then update `known_hosts` properly |
| `REMOTE HOST IDENTIFICATION HAS CHANGED!` | Machine rebuilt / key rotated, DNS pointing to a different target, or spoofing risk | Stop automation, verify the change and the new fingerprint before replacing the entry |
| `Connection timed out` / `No route to host` | DNS, routing, firewall, bastion, VPN, or port unreachable | Check the network path and SSH port from the control node to the right target |
| `Connection refused` | `sshd` not running or not listening on the configured port | Verify the service and port via the target machine's administrative console |
| `sudo: a password is required` or become error | SSH succeeded but escalation privilege or sudo password is missing/invalid | Verify the sudo policy, run `--ask-become-pass` if permitted |
| `MODULE FAILURE` / Python not found | SSH works but the module runtime is incompatible or missing | Check the interpreter; use `raw` to diagnose and install Python per OS policy |
| Ansible uses the wrong user/key | Overlapping inventory or connection vars, `ssh_config`/agent has different settings | Review variables, run SSH directly with the specified key, inspect the effective connection configuration |

When more detail is needed, try `ansible -i inventory.ini web01.example.internal -m ansible.builtin.ping -vvv`. Verbose logs may contain addresses, paths, system details, and sometimes sensitive data depending on the task; share only with authorized personnel and sanitize details before placing them in reports.

**Do not "quick-fix" authentication errors by disabling host key checking, copying the private key to every machine, or granting blanket `sudo ALL`.** Identify the exact failing layer: network path, server verification, user login, module runtime, or privilege escalation.

## 10. Sample Deployment Workflow for a Group of Web Servers

Suppose the operations team is tasked with configuring 20 newly created Ubuntu machines. The execution sequence could be:

1. **Retrieve the machine list from the management source:** confirm DNS names/IPs, SSH ports, and access permissions. Ensure an authorized connection path exists from the control node.
2. **Prepare user identity:** create a dedicated managed SSH key pair; create or confirm the `deploy` user on the target machines; grant `sudo` privileges at the level required for the work.
3. **Collect and verify host keys:** obtain fingerprints from the console or a trusted provisioning workflow, compare them with the SSH keys advertised by the servers, and register the verified keys in `known_hosts`.
4. **Provision the public key:** use `ssh-copy-id` over an authorized initial login method or a controlled provisioning channel. Verify permissions and ownership on the target machines.
5. **Create the inventory:** define the `web` group, `ansible_user`, `ansible_port`, `ansible_ssh_private_key_file`, and environment-specific variables.
6. **Test layer by layer:** SSH directly to one machine; run `ansible-inventory --graph`; run `ansible.builtin.ping` on one machine, then expand to the group.
7. **Verify privilege escalation:** use `become: true` only on tasks that need it and verify the sudo policy. Finally, run the actual configuration playbook on the machine group.

Once connection permissions are stable, subsequent steps in the Ansible module can focus on inventories, playbooks, modules, Jinja2 variables, organizing roles/collections, and handling secrets with Vault. Those topics rely on an SSH connection foundation that authenticates **both the server and the account**.

## 11. Self-Check Questions

1. Which two different purposes do Ansible's user key and host key serve? Why does a connection using public-key authentication still need host key checking?
2. Why is simply running `ssh-keyscan` and automatically appending to `known_hosts` insufficient to verify a host for the first time?
3. An inventory sets `ansible_user=deploy` and a playbook sets `become: true`. Which two stages of execution do these settings control?
4. If `ansible.builtin.ping` fails due to missing Python, does that prove SSH is broken? Which command helps test running commands over the connection alone?
5. A web server was just rebuilt and shows a changed host key warning. What must you verify before editing `known_hosts`?
6. Why is putting the control node's private key into a repository or onto every managed node an insecure design?

**Answer hints:** (1) The user key authenticates login permission, while the host key verifies the server's identity and reduces spoofing risk. (2) `ssh-keyscan` does not self-authenticate the source; the fingerprint must be verified over a trusted channel. (3) `ansible_user` selects the SSH account; `become` escalates privileges for tasks after login. (4) No; try `ansible.builtin.raw` or direct SSH. (5) Confirm the source of the change and the new fingerprint via console or trusted process. (6) Exposure of one copy of the private key can compromise multiple machines and remove control over access identity.
