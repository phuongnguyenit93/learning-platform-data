# Testing Connectivity with `ansible.builtin.ping` and Distinguishing It from ICMP

## 1. Learning Objectives

After this lesson in the **Connections** chapter, you will be able to:

1. Explain why `ansible.builtin.ping` tests Ansible's ability to execute modules on a target machine, unlike the `ping` command that uses the ICMP protocol.
2. Use ad hoc commands to test `localhost`, a single host, and a group of hosts in an inventory.
3. Interpret `SUCCESS`, `UNREACHABLE`, `FAILED`, `"ping": "pong"`, and `"changed": false` results.
4. Identify whether a failure lies in the network layer, SSH, authentication, Python on the managed node, or inventory configuration, and troubleshoot in order.
5. Choose the right test for Linux/Unix, Windows, and network devices, and understand the limits of `ansible.builtin.ping` before running playbooks across many machines.

In infrastructure configuration automation with Ansible, the connectivity check confirms the inventory, accounts, connection method, and ability to run modules before applying configurations, roles, or collections across fleets of machines.

## 2. Two Uses of "ping", Two Different Tests

In a terminal, `ping 192.0.2.10` is normally a utility that sends **ICMP Echo Requests** and waits for **ICMP Echo Replies**. It checks one form of IP network reachability and can report latency and packet loss; it does **not log into** the target system.

By contrast, `ansible.builtin.ping` is a built-in module in **`ansible-core`**. This module is invoked via an Ansible command, uses the connection configured by the inventory (typically SSH for Linux/Unix), logs in, executes Python code on the managed node, and returns `pong` on success. Ansible documentation explicitly states this is **not an ICMP ping** and requires usable Python on the target machine.

| Criterion | OS `ping` Command (ICMP) | `ansible.builtin.ping` Module |
| --- | --- | --- |
| Executed from where? | Machine running the `ping` utility | Ansible control node |
| Communication type | ICMP Echo Request/Reply | Ansible connection, typically over SSH to Linux/Unix machines |
| Requires account/SSH key? | No | Yes, when the target connection uses SSH authentication |
| Requires Python on managed node? | No | **Yes** for the `ansible.builtin.ping` module |
| Typical output | Packet counts, RTT, packet loss | `"ping": "pong"`, `"changed": false` |
| What does it prove? | ICMP path from source to target responds | Ansible can connect and execute a Python module on the target |
| **What it does NOT prove** | SSH, account, and Python availability | ICMP is enabled, application is healthy, all task permissions are sufficient |

> **Key point:** `pong` means Ansible's *end-to-end* test succeeded with the current connection settings. It is **not** an ICMP Echo Reply packet, does not measure network RTT in the same way, and does not guarantee the machine is ready for every configuration task.

### Two Execution Paths as a Diagram

```mermaid
flowchart TD
    subgraph I["ICMP Check"]
        A["ping utility on source machine"] --> B["ICMP Echo Request to target IP"]
        B --> C{"Does target send Echo Reply?"}
        C -->|Yes| D["Receive RTT / reply packet count"]
        C -->|No| E["Timeout or ICMP error"]
    end
    subgraph N["Ansible Check"]
        F["ansible -m ansible.builtin.ping"] --> G["Read inventory and connection settings"]
        G --> H["Connect / authenticate, e.g., SSH"]
        H --> J["Execute Python module on managed node"]
        J --> K["Return JSON data: ping = pong"]
    end
```

Because the two tests traverse different mechanisms, a machine can have **ICMP succeed while Ansible fails**, or **ICMP blocked while Ansible succeeds**.

## 3. Prerequisites Before Running `ansible.builtin.ping`

For a Linux/Unix managed node accessed via SSH, verify the following components:

| Layer | Requirement | How to Verify |
| --- | --- | --- |
| Control node | Ansible installed with a compatible Python version | `ansible --version` |
| Inventory | Hosts/groups declared, addresses and connection variables accurate | `ansible-inventory -i inventory.ini --graph` |
| Connection path | Control node can reach the target machine's SSH port | Check DNS/IP, routing, firewall, SSH port; test `ssh` |
| Authentication | Valid user and authorized SSH key/credentials | Log in with `ssh -i ... user@host` |
| Runtime on target | Compatible Python executable by the connection account | `python3 --version` on target or `raw` |
| Module execution | Ansible can run the module and receive return data | `ansible ... -m ansible.builtin.ping` |

The **control node** is where the `ansible` command runs. The **managed node** is where the module executes. The Python version on the control node and on the managed node can differ; both must meet the requirements of the `ansible-core` version in use.

Do not try to fix connections by disabling SSH host key checking. If you encounter a host key error, verify the fingerprint over a trusted channel and update `known_hosts` properly.

## 4. Starting with a Safe Test on `localhost`

This is a minimal exercise requiring no external SSH machines. Run it in a Linux/macOS shell or a prepared control node environment:

```bash
ansible --version
ansible localhost -i 'localhost,' -c local -m ansible.builtin.ping
```

In this command:

- `localhost` is the targeted host.
- `-i 'localhost,'` declares a single-host inventory inline on the command line; the **trailing comma** tells Ansible this is a host list rather than a filename.
- `-c local` forces Ansible to use the local connection instead of SSH.
- `-m ansible.builtin.ping` specifies the module by its **Fully Qualified Collection Name (FQCN)**; the short form `-m ping` usually works as well, but using the full name avoids confusion with modules from other collections.

Example output (interpreter details may vary):

```text
localhost | SUCCESS => {
    "ansible_facts": {
        "discovered_interpreter_python": "/usr/bin/python3"
    },
    "changed": false,
    "ping": "pong"
}
```

**Reading the output:**

- `SUCCESS`: the module ran and Ansible received a successful result.
- `"ping": "pong"`: the default return value from the module.
- `"changed": false`: the test made no configuration changes.
- `discovered_interpreter_python`: the Python discovered by Ansible on the target; this may differ on real machines and may not appear if the interpreter is explicitly configured.

The `localhost` test verifies that Ansible and Python on the **control node itself** can run a local module. It **does not verify SSH**, routing, or the state of any remote machine.

## 5. Practicing with an Inventory and Remote Linux Machines

Assumption: you have two test Linux VMs, the SSH server is running, and the `deploy` account is authorized to log in with an SSH key. The addresses `192.0.2.10` and `192.0.2.11` below belong to the **documentation example** range; replace them with actual addresses in your lab.

### Step 1. Declare the Inventory

Create `inventory.ini` in your exercise directory with the contents:

```ini
[linux]
app01 ansible_host=192.0.2.10 ansible_user=deploy
app02 ansible_host=192.0.2.11 ansible_user=deploy
```

`linux` is the group name; `app01` and `app02` are logical names in Ansible; `ansible_host` is the connection address; `ansible_user` is the account on the target machine. SSH defaults to port 22; when using another port, declare `ansible_port` for the corresponding host.

Verify the inventory **before opening connections**:

```bash
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --host app01
```

The `--graph` output shows whether hosts are in the expected groups. The `--host` command inspects a host's variables, though it may display sensitive data if credentials are declared; use it only in controlled environments.

### Step 2. Verify SSH Independently

From the control node, test connecting to one host:

```bash
ssh -i ~/.ssh/id_ed25519 deploy@192.0.2.10
```

Select the actual key for your environment. On first login, verify the SSH host key fingerprint before trusting it. Once on the target machine, you can check:

```bash
python3 --version
exit
```

If `ssh` cannot log in, resolve networking, addressing, accounts, or keys before suspecting Ansible modules. Check that the SSH port matches the inventory; an ICMP reply alone is not enough.

### Step 3. Invoke the Module on One Host and on the Group

```bash
# Test a single host over SSH
ansible -i inventory.ini app01 -m ansible.builtin.ping \
  --private-key ~/.ssh/id_ed25519

# Test the entire linux group
ansible -i inventory.ini linux -m ansible.builtin.ping \
  --private-key ~/.ssh/id_ed25519
```

Example output for a successful host:

```text
app01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
```

If SSH settings are already configured in `~/.ssh/config` or `ssh-agent` is in use, `--private-key` may not be needed. You can also use `-u deploy` to specify the user if not declared in the inventory. Do not store plaintext passwords in inventories or directly in shell history; use SSH keys, Ansible Vault, or an appropriate credential management system.

To test a custom return value instead of the default `pong`, the module accepts the `data` parameter:

```bash
ansible -i inventory.ini app01 -m ansible.builtin.ping \
  -a 'data=hello'
```

The expected output is now `"ping": "hello"`. This is still a module execution test, not an ICMP packet. **Do not use** `data=crash` in normal checks: the module documentation defines that value to intentionally raise an exception.

### Step 4. Observing Results Across a Multi-Host Group

A run may return:

```text
app01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
app02 | UNREACHABLE! => {
    "changed": false,
    "msg": "... Failed to connect to the host via ssh ...",
    "unreachable": true
}
```

This is a simulated example; real errors include additional message details and fields. In this case, **app01 passed the test**, while **app02 did not**. Never infer from one succeeding machine that the entire group is ready to run playbooks.

To restrict a test to one host during a group-targeted run, use a direct host pattern or the `--limit` option:

```bash
ansible -i inventory.ini linux --limit app01 -m ansible.builtin.ping
```

**Note:** this check only verifies which hosts can execute the module. It does not validate playbook correctness, roles, `become` permissions, Vault secrets, service status, or access to databases/APIs that the playbook requires.

## 6. Why Do ICMP and Ansible Produce Different Results?

Suppose from the control node to `app01`, you run both:

```bash
# On Linux/macOS, send 3 ICMP Echo Requests
ping -c 3 192.0.2.10

# Run the Ansible module over SSH
ansible -i inventory.ini app01 -m ansible.builtin.ping
```

| ICMP | `ansible.builtin.ping` | Reasonable Interpretation |
| --- | --- | --- |
| **Success** | **SUCCESS / pong** | ICMP responds and Ansible can run modules; services/roles are still unverified |
| **Success** | **UNREACHABLE** | ICMP works, but SSH may be blocked, wrong port, wrong key/account, or untrusted host key |
| **Success** | **FAILED** | SSH likely succeeded, but the module runtime failed—e.g., Python is missing or incompatible |
| **Timeout** | **SUCCESS / pong** | ICMP may be blocked while SSH and module execution still work |
| **Timeout** | **UNREACHABLE/FAILED** | Must inspect layer by layer; insufficient evidence to immediately blame "network down" |

`FAILED` and `UNREACHABLE` states depend on the root cause, connection plugin, and Ansible version. Use the **specific error message** to diagnose; the table only lists typical cases.

For instance, a server may have a firewall dropping ICMP Echo while allowing TCP/22. `ping -c 3` receives no replies, while Ansible can still authenticate via SSH and return `pong`. Conversely, a machine may answer ICMP while SSH is blocked or the user lacks a key; Ansible will fail.

If you need to measure packet loss and RTT, use appropriate networking tools such as the ICMP `ping` utility, `traceroute`, or proper monitoring tools. The runtime of `ansible.builtin.ping` includes connection setup, authentication, and module execution overhead, so it **does not replace** ICMP RTT measurements.

## 7. Diagnosing Layer by Layer Instead of Guessing

When receiving `UNREACHABLE` or `FAILED`, work from inventory to transport and then to the target runtime:

```mermaid
flowchart TD
    A["ansible.builtin.ping does not return pong"] --> B{"Is host in inventory?"}
    B -->|No| C["Fix -i, group/host pattern, ansible_host"]
    B -->|Yes| D{"Do DNS/IP, TCP/SSH, and auth work?"}
    D -->|No| E["Check routing, port, firewall, user, key, host key"]
    D -->|Yes| F{"Is Python usable on managed node?"}
    F -->|No| G["Check with raw, install/select suitable Python"]
    F -->|Yes| H["Read module error and run -vvv carefully"]
    H --> I["Fix interpreter / permissions / plugin, then retry"]
    C --> A
    E --> A
    G --> A
    I --> A
```

### Common Errors and Remedies

| Typical Error / Message | Layer to Investigate | Useful Action |
| --- | --- | --- |
| `Could not match supplied host pattern` | Inventory / host pattern | Run `ansible-inventory --graph`, verify group names and `-i` |
| `Name or service not known` | DNS / address | Check hostname, `ansible_host`, DNS, VPN, and routing |
| `Connection timed out`, `No route to host` | Network / SSH port | Check whether host is running, SSH port, firewall, security group, and network path |
| `Connection refused` | SSH service / port | Check `sshd` is running, configured port, and network policies |
| `Permission denied (publickey)` | SSH authentication | Check `ansible_user`, `authorized_keys`, key file permissions, and SSH agent |
| `Host key verification failed` | SSH identity verification | Verify fingerprint with an administrator and update `known_hosts` properly |
| `/usr/bin/python: not found` or interpreter error | Managed node Python | Use `raw` to check Python, install if missing or set `ansible_python_interpreter` accurately |
| `MODULE FAILURE` or JSON parse error | Module execution / remote shell | Inspect full error; check Python, shell profile printing noisy output, temp dir permissions, and dependencies |

**Step-by-step diagnostic example:**

```bash
# Verify host and inventory variables
ansible-inventory -i inventory.ini --host app01

# Test direct SSH
ssh -i ~/.ssh/id_ed25519 deploy@192.0.2.10

# When needed, inspect Ansible trace to isolate connection/module issues
ansible -i inventory.ini app01 -m ansible.builtin.ping -vvv
```

`-vvv` prints detailed debugging output (connection command, module paths, interpreter errors). When saving or sharing logs, redact sensitive data, internal addresses, and all credentials. Avoid enabling high verbosity by default in production logs.

### What If a Linux Machine Has No Python Yet?

`ansible.builtin.ping` requires Python on the managed node. Minimal Linux images or freshly bootstrapped hosts may not have `python3` installed yet, even when SSH login succeeds. The **`ansible.builtin.raw`** module is a helpful exception: it executes commands directly over the connection shell and **does not require Python on the target**.

```bash
# Check Python remotely without running a Python module
ansible -i inventory.ini app01 -m ansible.builtin.raw \
  -a 'command -v python3'

# After confirming python3 exists at /usr/bin/python3:
ansible -i inventory.ini app01 -m ansible.builtin.ping \
  -e 'ansible_python_interpreter=/usr/bin/python3'
```

If Python is not found, install it using the system management tool and authorized privileges in your lab environment, then re-run. Do not assume all Linux systems use `/usr/bin/python3`; check on the real machine and pick an interpreter matching your Ansible version's support matrix.

The `raw` module is useful for bootstrapping, but it lacks the structured behavior and idempotency provided by standard Ansible modules. Once Python is ready, switch back to proper modules instead of arbitrary shell commands.

## 8. What to Use for Windows or Network Devices

The `ansible.builtin.ping` module targets POSIX managed nodes with Python. Do not mechanically apply the same module to every type of machine.

| Managed Node Type | Appropriate Ansible Test | Key Distinction |
| --- | --- | --- |
| Linux/Unix with Python | `ansible.builtin.ping` | Tests connectivity and Python module execution |
| Windows via WinRM/PSRP or suitable connection | `ansible.windows.win_ping` | Tests management connectivity and Windows module execution; **does not send ICMP** |
| Network device (switch/router) | Platform-appropriate module/connection plugin; `ansible.netcommon.net_ping` when testing ICMP **from the network device itself to a target** | `net_ping` is not a drop-in replacement for `builtin.ping` to check Python runtime on a router |
| Control node self-test | `ansible.builtin.ping` with `-c local` | Tests only the local environment |

For Windows, install the required collection if not yet present:

```bash
ansible-galaxy collection list ansible.windows
ansible-galaxy collection install ansible.windows

# Example run only when the inventory defines a valid Windows connection
ansible -i inventory.ini windows -m ansible.windows.win_ping
```

`ansible.windows.win_ping` requires a Windows inventory, WinRM/PSRP (or an appropriate connection plugin), access permissions, and proper runtime conditions. Do **not** assume the `windows` group exists in the Linux sample inventory above; this command illustrates a separately configured Windows inventory.

For a network device capable of pinging a target machine, `ansible.netcommon.net_ping` uses `dest` to test reachability **from the network device**, for example per the documentation:

```yaml
- name: Check reachability from a supported network device
  ansible.netcommon.net_ping:
    dest: 192.0.2.20
```

This module requires the `ansible.netcommon` collection, a compatible `ansible_network_os` platform, and a supported connection plugin. It checks network reachability from the device, unlike `ansible.builtin.ping` which checks Python/SSH.

## 9. Using `wait_for_connection` When Machines Are Newly Provisioned

`ansible.builtin.ping` is an ideal **one-shot test** before running tasks. In pipelines that provision a VM and then configure it, a newly booted machine may need time for networking and SSH to come up. Use `ansible.builtin.wait_for_connection` to automatically retry until a timeout before executing subsequent tasks.

Example playbook running on the `linux` group already in the inventory:

```yaml
---
- name: Wait for newly provisioned Linux nodes
  hosts: linux
  gather_facts: false
  tasks:
    - name: Wait until Ansible connection becomes usable
      ansible.builtin.wait_for_connection:
        timeout: 120
        connect_timeout: 5
        sleep: 3

    - name: Gather information after connection becomes ready
      ansible.builtin.setup:
```

Here, `gather_facts: false` prevents gathering facts before the connection is ready. `wait_for_connection` checks the connection per Ansible settings and runs an equivalent `ping`/`win_ping` test; it suits Linux or Windows hosts with proper connections, and is not a plain ICMP wait mechanism.

If a machine lacks Python or has invalid credentials, increasing the timeout will **not fix the failure**. Ensure runtime conditions and credentials are in place before letting playbooks configure fleets.

## 10. Hands-on Exercises and Self-Assessment

### Exercise A: Verify the Local Environment

Run:

```bash
ansible localhost -i 'localhost,' -c local -m ansible.builtin.ping
```

Note the `SUCCESS` line, the `ping` value, the `changed` field, and the discovered interpreter (if shown). Explain why this result does not prove SSH to another VM works.

**Expected:** `SUCCESS`, `"ping": "pong"`, `"changed": false`. The command runs locally and does not test any external SSH connection.

### Exercise B: Host Answers ICMP, but Ansible Reports `UNREACHABLE`

On the control node, the `ping` utility receives Echo Replies from the lab machine. However, `ansible ... -m ansible.builtin.ping` prints `Permission denied (publickey)`.

**Question:** Can you conclude the network is broken? What should you inspect?

**Answer hint:** ICMP is already working; the issue lies in SSH authentication or the chosen account/key. Inspect `ansible_user`, keys loaded in SSH agent, `authorized_keys`, and standalone SSH login; no ICMP configuration changes are needed.

### Exercise C: ICMP Times Out, but the Module Still Returns `pong`

**Question:** Is this a contradiction? Which result should you rely on to decide whether to proceed with testing playbooks on the lab machine?

**Answer hint:** No. ICMP may be blocked by a firewall while SSH is still permitted. For running Ansible modules, `pong` is more useful evidence; you must still verify permissions, dependencies, and playbook-specific requirements.

### Exercise D: SSH Succeeds, Module Reports a Python Error

**Question:** Why can `ssh deploy@host` succeed while `ansible.builtin.ping` still fails? What is a safe way to investigate?

**Answer hint:** SSH only confirms shell access; the module requires usable Python on the target machine. Use `ansible.builtin.raw` to run `command -v python3`, verify the version, then install or set a compatible `ansible_python_interpreter` if needed; retest `ping`.

### Completion Checklist

- [ ] Can distinguish **ICMP Echo** from **Ansible connection + Python module**.
- [ ] Successfully ran the `localhost` test and can explain every key field in the output.
- [ ] Verified hosts/groups in an inventory and tested a real Linux host when a lab environment is available.
- [ ] Know how to interpret `UNREACHABLE` and `FAILED` from the **specific error message**, rather than relying solely on ICMP.
- [ ] Know to choose `win_ping` for Windows, understand `net_ping` pings from a network device, and use `wait_for_connection` when waiting for a host to become ready.

## 11. Official References

1. [`ansible.builtin.ping` — Try to connect, verify Python, return pong](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html): how it works, `data` parameter, `pong`, Python requirements.
2. [Ansible — Getting started: Building an inventory](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_inventory.html): inventory, `ansible-inventory`, ad hoc ping, and output examples.
3. [Ansible — Connection methods and details](https://docs.ansible.com/projects/ansible/latest/user_guide/connection_details.html): users, SSH keys, host key checking, and connection methods.
4. [`ansible.builtin.raw`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/raw_module.html): diagnosing/preparing machines without Python.
5. [`ansible.builtin.wait_for_connection`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html): waiting for a host to become usable.
6. [`ansible.windows.win_ping`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_ping_module.html): testing management connectivity to Windows hosts.
7. [`ansible.netcommon.net_ping`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/net_ping_module.html): pinging a target address from a network device.

**Takeaway for consistent multi-host operations:** `ansible.builtin.ping` confirms one foundational step: Ansible can connect and run a module on a managed node at the time of testing. Before deploying playbooks, combine this result with an accurate inventory, execution permissions, dependencies, and checks tailored to the real workload.
