# Using SSH Config, Bastion Hosts, and ProxyJump

## Lesson Objectives

In infrastructure systems, application and database servers often reside in private networks without direct SSH access from the Internet. For Ansible to manage these machines consistently, the control node must pass through a **bastion host** (a controlled jump host) while still authenticating the target machine accurately. OpenSSH provides the `~/.ssh/config` file and the `ProxyJump` option to describe that connection path once and reuse it across SSH commands and Ansible.

After this lesson, you will be able to:

- Explain the connection flow from **Ansible control node → bastion → managed node** and distinguish authentication from connection forwarding.
- Declare SSH host aliases, users, ports, keys, and `ProxyJump` in `~/.ssh/config`.
- Integrate SSH config or `ansible_ssh_common_args` with an Ansible inventory.
- Verify host keys, troubleshoot connection errors, and apply bastion hardening principles.

## 1. The Problem: Target Machines Accept SSH Only from the Internal Network

Suppose a system consists of three machines:

| Component | Illustrative Address | Connectivity |
| --- | --- | --- |
| **Control node** (runs Ansible) | Operator/CI machine | Permitted to open SSH to the bastion |
| **Bastion** | `bastion.example.net` | Accepts SSH from the control node and is allowed to connect to internal machines on port 22 |
| **Application server** | `10.10.10.20` | Accepts SSH only from the bastion; no direct SSH path from the control node |

`example.net` and the IP addresses in this lesson are examples only; in practice, replace them with machines you manage and are authorized to access.

Connection flow:

```text
Control node running Ansible
          │
          │ (1) SSH to bastion.example.net
          ▼
    Bastion / jump host
          │
          │ (2) Forward TCP stream to 10.10.10.20:22
          ▼
    Target machine app-prod-01
          ▲
          │ (3) Control node authenticates SSH with target
          │     over the forwarded stream
```

With `ProxyJump`, the bastion forwards data over SSH to the target machine. **The bastion does not need to hold the private key for logging into the target machine**: the SSH client on the control node performs authentication directly with the target machine through the forwarded channel. However, the bastion is a critical access point and must have proper permission management, logging, and network restrictions.

Distinguish three concepts:

- **Host alias:** a short name defined in SSH config, such as `app-prod-01`, allowing you to reference the right machine without repeating IP, user, and key.
- **Bastion host / jump host:** an SSH intermediary machine with network reachability to target machines.
- **`ProxyJump` / `ssh -J`:** the mechanism instructing the SSH client to automatically connect through one or more jump hosts.

## 2. Prerequisites Before Configuration

Examples use the OpenSSH client on Linux/macOS or WSL and Ansible running with the default SSH connection plugin. `ProxyJump` is a feature of modern OpenSSH; check your SSH client version and platform documentation if your environment is very old.

On the **control node**, you need:

1. Network reachability to `bastion.example.net:22` and SSH login permission on the bastion.
2. An account permitted to SSH on the target machine, such as `deploy`, along with the appropriate authentication key.
3. SSH client and Ansible installed and verified. Subsequent commands assume Ansible is available in your working environment.
4. The bastion configured to allow **TCP forwarding** to the required addresses and ports; firewalls between the bastion and target machines must also allow the connection.

Check tools:

```bash
ssh -V
ansible --version
```

In this example, two separate keys are used:

- `~/.ssh/id_ed25519_bastion`: authenticates **control node → bastion** as user `jumpuser`.
- `~/.ssh/id_ed25519_targets`: authenticates **control node → target machine** as user `deploy`.

You can use existing keys following your organization's provisioning procedures. The corresponding public keys must be granted to the appropriate accounts on each machine. **Do not copy the target machine's private key onto the bastion.**

With OpenSSH on Unix systems, restrict read permissions on the directory and private keys:

```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/id_ed25519_bastion ~/.ssh/id_ed25519_targets
```

## 3. Declaring Connections via `~/.ssh/config`

Create or edit `~/.ssh/config` on the **control node**, adding two configuration blocks:

```sshconfig
Host bastion-prod
    HostName bastion.example.net
    Port 22
    User jumpuser
    IdentityFile ~/.ssh/id_ed25519_bastion
    IdentitiesOnly yes
    StrictHostKeyChecking yes

Host app-prod-01
    HostName 10.10.10.20
    Port 22
    User deploy
    IdentityFile ~/.ssh/id_ed25519_targets
    IdentitiesOnly yes
    ProxyJump bastion-prod
    ForwardAgent no
    StrictHostKeyChecking yes
```

Set appropriate access permissions on the SSH config file:

```bash
chmod 600 ~/.ssh/config
```

Meaning of each directive:

| Directive | Meaning |
| --- | --- |
| `Host bastion-prod` | Defines the alias the SSH client recognizes when typing `ssh bastion-prod`. |
| `HostName` | The actual DNS name or IP address of the connected machine. |
| `User`, `Port` | SSH account and port for that machine. |
| `IdentityFile` | Private key used to authenticate with that host; different hosts can use different keys. |
| `IdentitiesOnly yes` | Instructs SSH to try only configured/specified identities, avoiding trying too many keys from the agent. |
| `ProxyJump bastion-prod` | Connects to the target host through the bastion alias. |
| `StrictHostKeyChecking yes` | Refuses to automatically trust unverified or changed host keys. |
| `ForwardAgent no` | Disables SSH agent forwarding; `ProxyJump` does not need this feature to authenticate with the target machine. |

Choose environmentally meaningful aliases, such as `bastion-staging`, `bastion-prod`, `app-staging-01`. When covering IP ranges or naming patterns, you can group hosts with patterns like `Host app-prod-*`; keep in mind OpenSSH's multi-block rule: **the first obtained value for an option is generally used**. Specific blocks should be placed before broad `Host *` blocks if they set the same options.

### Testing Each Hop Separately

Verify how the SSH client interprets the configuration:

```bash
ssh -G bastion-prod
ssh -G app-prod-01
```

`ssh -G` prints the resolved configuration after alias processing without logging into the machine. Check `hostname`, `user`, `identityfile`, and `proxyjump` in the output.

After properly verifying the host keys (section 6), test:

```bash
# Hop 1: connect to the bastion
ssh bastion-prod

# Exit the bastion shell, then test connecting to the target machine
ssh app-prod-01 'hostname'
```

The last command instructs the SSH client to pass through the bastion automatically and run `hostname` on the **target machine**. Always distinguish clearly whether your shell is on the bastion or on the target machine when running administrative commands.

## 4. Using `ssh -J` When You Do Not Want Permanent Aliases

The command-line flag `-J` is shorthand for `ProxyJump`. If you already have an alias `bastion-prod` with its own bastion key, you can connect directly to the target address:

```bash
ssh -J bastion-prod \
    -i ~/.ssh/id_ed25519_targets \
    deploy@10.10.10.20
```

In this command, SSH uses the `bastion-prod` configuration for the first hop and uses `-i` with user `deploy` for the target machine. This is handy for quick tests, whereas `~/.ssh/config` is better suited when managing many hosts and sharing consistent naming.

Multiple jump hosts can be listed in sequence:

```sshconfig
Host app-deep-private
    HostName 10.20.30.40
    User deploy
    ProxyJump bastion-edge,bastion-internal
```

Use this only when both jump hosts actually have network paths and forwarding permission to the next hop. Each jump host may need its own `Host` block providing its user, key, and port.

With older OpenSSH or advanced control scenarios, `ProxyCommand ssh bastion-prod -W %h:%p` may be seen. `ProxyCommand` and `ProxyJump` are two alternative mechanisms for the same forwarding purpose; **do not configure both in the same host block** expecting them to combine, as whichever option is processed first affects how forwarding is selected.

## 5. Integrating with Ansible Inventory

Ansible runs on the control node and can use OpenSSH just like the `ssh` command. Two organizational patterns are common. Pick one clearly for your project to avoid confusion over where users, keys, and jump hosts are controlled.

### Approach A: Let SSH Config Manage All Connection Details

Using the configuration from section 3, create `inventory.ini`:

```ini
[app]
app-prod-01
```

Inspect the inventory and test connectivity:

```bash
ansible-inventory -i inventory.ini --list
ansible -i inventory.ini app -m ansible.builtin.ping
```

When Ansible uses the default SSH connection and targets `app-prod-01`, OpenSSH can apply the full `Host app-prod-01` block: automatically picking the IP, user, key, and jump host. `ansible.builtin.ping` tests connectivity and Python module execution on the target machine; it is not an ICMP ping packet.

**Note on aliases:** if you also write `ansible_host=10.10.10.20`, Ansible normally passes that IP to the SSH client as the target hostname. In that case, the `Host app-prod-01` block may **not match** because SSH is invoked with `10.10.10.20`. Therefore, if relying on SSH aliases, inspect the actual SSH command with `-vvv` and keep inventory host names consistent with aliases.

### Approach B: Declare the Target and ProxyJump in the Inventory

When the inventory pulls IPs from an infrastructure management system or the project prefers defining connection parameters inside the inventory, you can use:

```ini
[app]
app-prod-01 ansible_host=10.10.10.20 ansible_user=deploy ansible_ssh_private_key_file=~/.ssh/id_ed25519_targets

[app:vars]
ansible_ssh_common_args='-o ProxyJump=bastion-prod -o IdentitiesOnly=yes'
```

In this approach, `ansible_host` explicitly sets the target IP; `ansible_user` and `ansible_ssh_private_key_file` specify the SSH identity for the target machine. `ansible_ssh_common_args` is appended to the SSH/SFTP/SCP commands invoked by the SSH plugin. The `bastion-prod` alias is still looked up by OpenSSH in `~/.ssh/config` to obtain the bastion's user, key, and address.

Verify:

```bash
ansible-inventory -i inventory.ini --host app-prod-01
ansible -i inventory.ini app -m ansible.builtin.ping -vvv
```

`-vvv` shows which arguments Ansible passes to SSH. Do not publish diagnostic logs containing sensitive infrastructure details.

For groups with many machines sharing the same bastion, configure `ansible_ssh_common_args` in group variables. When machines require different jump hosts, set the variable on the respective group or host. If the project manages connection details in `group_vars`/`host_vars`, stick to one convention to avoid overlapping declarations across inventory, SSH config, and the command line.

### Running a Playbook Through a Bastion

Example `verify.yml`:

```yaml
---
- name: Confirm connection through bastion
  hosts: app
  gather_facts: false

  tasks:
    - name: Verify SSH and Python on target machine
      ansible.builtin.ping:

    - name: Read target machine hostname
      ansible.builtin.command: hostname
      register: remote_hostname
      changed_when: false

    - name: Display hostname
      ansible.builtin.debug:
        var: remote_hostname.stdout
```

Run:

```bash
ansible-playbook -i inventory.ini verify.yml --syntax-check
ansible-playbook -i inventory.ini verify.yml
```

Expected result: the `ping` task returns `pong`, and the hostname belongs to the **internal target machine**, not the bastion. For playbooks that modify configuration, verify inventory, host scope, syntax, and use `--check --diff` when supported by modules before applying to production. `--check` cannot fully simulate every module, so review results task by task.

## 6. Security When Using a Bastion

### Verifying Host Keys

A **host** key identifies the SSH server machine; it is distinct from a user's private key. When connecting via `ProxyJump`, the SSH client must verify the host keys of **both the bastion and the target machine**. Trusted host keys are typically stored in `~/.ssh/known_hosts` on the control node.

With `StrictHostKeyChecking yes`, the first connection may halt because the host's key is not yet in `known_hosts`. Before adding a key, obtain a **trusted fingerprint** through an independent channel, such as a provisioning system or infrastructure administrator, and compare it against the advertised key. Do not treat raw `ssh-keyscan` output alone as proof of server identity, as that command merely collects keys over the network.

If you have a verified server key file:

```bash
# Example checking the fingerprint of a trusted public host key
ssh-keygen -lf trusted_host_key.pub
```

Do not disable `StrictHostKeyChecking` or set `UserKnownHostsFile=/dev/null` just to bypass errors. When a host key changes, verify the reason for the change before updating `known_hosts`.

### Limiting Bastion Privileges

A bastion is an access point with broad impact across the internal network. Controls to coordinate with the infrastructure operations team include:

- Allow only authorized users or CI systems to SSH to the bastion; protect private keys and consider MFA or policy-compliant authentication mechanisms.
- Allow the bastion to connect only to **the exact subnets, hosts, and ports** needed for administration; restrict `AllowTcpForwarding` and `PermitOpen` as appropriate on the SSH server where possible.
- Log, monitor, and periodically revoke access; bastion accounts must not automatically have `sudo` privileges on target machines.
- Prefer separate keys between bastion and target machines, avoid storing private keys on the bastion, and do not enable agent forwarding unless strictly necessary.
- Keep host key checking enabled. Ansible Vault encrypts secret data in the project but does not replace SSH key management, host key verification, or bastion access controls.

**Key takeaway:** `ProxyJump` creates the connection route; what actions are allowed on the target machine is still governed by the SSH user, authentication keys, and permission configuration on the **target machine itself**.

## 7. Diagnosing Errors Layer by Layer

Start with SSH first, then check Ansible. This separates network/SSH failures from module or Python failures.

| Symptom | Likely Location / Cause | Verification Step |
| --- | --- | --- |
| `ssh bastion-prod` times out | Control node cannot reach bastion, wrong port/firewall/DNS | Check DNS, port 22, network route, and firewall rules to the bastion. |
| SSH to bastion works, but target times out | Bastion cannot reach `10.10.10.20:22` or target is not running SSH | Check firewall/route between bastion and target, SSH service, and target address. |
| `channel 0: open failed: administratively prohibited` | Bastion SSH server blocks TCP forwarding or `PermitOpen` excludes this target/port | Ask the bastion administrator to check forwarding policy and permitted scopes. |
| `Permission denied (publickey)` | Wrong user/key or public key missing on bastion or target | Identify which hop failed using `ssh -vvv`; check `User`, `IdentityFile`, and authorized keys. |
| `Too many authentication failures` | SSH client tries too many keys from the agent | Verify `IdentitiesOnly yes` and explicitly specify the right `IdentityFile`. |
| `Host key verification failed` | Host key not yet trusted or differs from stored record | Verify the fingerprint via a trusted source before editing `known_hosts`. |
| `ssh app-prod-01` works, but Ansible fails to connect | Inventory uses `ansible_host` different from alias, wrong user/key variable, or wrong connection plugin | Run Ansible `-vvv` and compare the generated SSH command against `ssh -G` / tested settings. |
| SSH logs in, but `ansible.builtin.ping` fails | Missing/incompatible Python on managed node or wrong interpreter | Use `ansible.builtin.raw` to test commands without Python; configure the appropriate interpreter if needed. |

Recommended diagnostic sequence:

```bash
# 1. Inspect the effective OpenSSH configuration
ssh -G app-prod-01

# 2. Test the bastion alone, then the target machine
ssh bastion-prod 'hostname'
ssh -vvv app-prod-01 'hostname'

# 3. Inspect inventory and the SSH command generated by Ansible
ansible-inventory -i inventory.ini --list
ansible -i inventory.ini app -m ansible.builtin.ping -vvv

# 4. If SSH works but Python on the target has issues:
ansible -i inventory.ini app -m ansible.builtin.raw -a 'command -v python3'
```

`ansible.builtin.raw` sends raw commands over the connection without requiring Python on the target; this separates working SSH from module execution environment errors. If SSH to the bastion works but forwarding fails, modifying Ansible's `venv` on the control node will not fix a network/forwarding cause.

## 8. Practice and Evaluation Criteria

Suppose you have two target machines `app-prod-01` (`10.10.10.20`) and `app-prod-02` (`10.10.10.21`), reachable via SSH only from the bastion.

1. Create an SSH config for the bastion and both targets; choose users and keys matching granted permissions.
2. Run `ssh -G` to confirm `proxyjump` is applied. After verifying host keys, run `ssh app-prod-01 'hostname'` and repeat for the second machine.
3. Create an inventory for the `app` group with both aliases and run `ansible -i inventory.ini app -m ansible.builtin.ping`.
4. Switch to declaring IPs with `ansible_host` and `ansible_ssh_common_args`; re-verify the connection path using `-vvv`.
5. Explain why target private keys should not be copied onto the bastion, why `ssh-keyscan` still requires fingerprint verification, and why `--check` alone does not guarantee every playbook makes zero changes.

You have completed this lesson when you can connect from the control node to internal machines through a bastion using aliases, run `ansible.builtin.ping`, distinguish SSH errors from Python/module errors, and describe how to verify server identities alongside limiting bastion privileges.

## References

- [OpenSSH ssh_config — ProxyJump and host configuration](https://man.openbsd.org/ssh_config): syntax and option precedence rules.
- [OpenSSH ssh — -J option](https://man.openbsd.org/ssh): connecting via jump hosts.
- [Ansible — SSH connection plugin](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/ssh_connection.html): `ansible_ssh_common_args` and SSH connection options.
- [Ansible — Inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html): organizing groups/hosts and inventory variables.
