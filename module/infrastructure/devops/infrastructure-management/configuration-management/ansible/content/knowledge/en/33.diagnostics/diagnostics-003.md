# Diagnosing SSH Unreachable, Timeouts, and Host Key Verification Errors

Ansible manages many Linux/Unix machines primarily over SSH. A playbook can run reliably for months and then suddenly report `UNREACHABLE!`, `Connection timed out`, or `Host key verification failed`. These three messages do not point to a single error: one can occur **before a TCP connection is established**, one lies in **SSH negotiation/authentication**, and another can be a **security warning when a server's identity key changes**. Guessing fixes—increasing timeouts, disabling host key checking, or granting root—easily masks the real root cause and introduces greater risk.

This lesson belongs to the **Diagnostics** chapter of the Ansible infrastructure configuration management path. Knowledge of inventory, connection plugins, playbooks, modules, Jinja2 variables, roles/collections, Vault, change verification, and multi-host operations is applied to build a **layered** root-cause workflow, restore connectivity verifiably, and prevent recurrence.

> **Scope:** Examples use Ansible connecting to Linux/Unix over `ansible.builtin.ssh`, with a control node or Execution Environment (EE) providing an OpenSSH client. Windows over WinRM/PSRP and network devices over `network_cli`/NETCONF have different diagnostic paths; do not apply all SSH settings below as universal rules for other connection plugins.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **unreachable**, **TCP connect timeout**, **SSH handshake timeout**, **authentication failure**, **host key mismatch**, and **Python/become/module** errors after SSH has connected.
- Check inventory, DNS, routing, firewall, TCP port, SSH daemon, key pair, jump host, and trust store **in a logical order**.
- Use `ansible-inventory`, `ansible -m ansible.builtin.ping -vvvv`, `ssh -vvv`, `ssh -G`, `ssh-keygen -F`, and network probes to collect evidence.
- Explain how Ansible obtains host keys from OpenSSH and why **host key checking must never be disabled** to "fix" key change warnings.
- Configure timeouts and bastion/ProxyJump intentionally, distinguishing fixing the root cause from waiting longer.
- Write preflight playbooks using `wait_for_connection`, understanding the limits of `block/rescue` when a host is **unreachable**.
- Design prevention checklists, safe recovery procedures, and evidence storage that does not expose credentials.

## 2. Understanding the Ansible SSH Connection Chain

When Ansible runs a task on a Linux host, multiple steps must succeed sequentially:

~~~text
 Control node / Ansible Execution Environment
                    |
                    v
         Select host from inventory
                    |
                    v
      Resolve hostname, pick IP + port
                    |
                    v
        TCP connect to SSH service
                    |
                    v
        SSH handshake / key exchange
                    |
                    v
        Verify server host key
                    |
                    v
       User authentication (public key, ...)
                    |
                    v
     Open session / Ansible module channel
                    |
                    v
         Python / become / module
                    |
                    v
       Task result + state verification
~~~

A failure at an earlier step blocks later steps. For example, if TCP cannot connect, rotating the user's private key solves nothing; if the host key changed, the SSH daemon listening on port 22 does not make the security warning go away.

### 2.1. Input Parameters That Commonly Determine the Target

| Setting | Role | Risk if Wrong |
| --- | --- | --- |
| `inventory_hostname` | Host name in inventory | May not match actual DNS hostname |
| `ansible_host` | Actual address/name used to connect | Points to stale IP or wrong host |
| `ansible_port` | Target SSH port, usually 22 | `Connection refused` or timeout |
| `ansible_user` | Authentication account on target host | `Permission denied` |
| `ansible_ssh_private_key_file` | Matching private key file | Unreadable key or rejected key |
| `ansible_connection` | Connection plugin, e.g., `ansible.builtin.ssh` | Wrong plugin chosen for OS |
| `ansible_ssh_common_args` | Extra SSH options, e.g., ProxyJump | Wrong bastion or conflicting options |
| `ansible_become` and become vars | Privilege escalation after login | `sudo`/privilege escalation failure |

**Note:** Ansible uses the combined result of inventory, `group_vars`/`host_vars`, configuration, CLI flags, and variable precedence. Never infer from a single `hosts.yml` file that final connection values are not overridden elsewhere.

## 3. Classifying Errors by Symptom

| Common Symptom | First Suspected Layer | Do Not Jump to Conclusions |
| --- | --- | --- |
| `UNREACHABLE!` | Ansible could not establish a connection to run the task | Host is not necessarily powered off; could be credentials/host key |
| `Temporary failure in name resolution` / `Could not resolve hostname` | DNS/hostname on the control environment | Not a `sudo` error |
| `No route to host` / `Network is unreachable` | Routing, interface, ACL, or returned network error | Do not blame only a single router |
| `Connection timed out` | TCP connect or SSH exchange did not finish in time | Increasing timeout will not always solve it |
| `Connection refused` | Reached target address and received a connection rejection | Does not prove firewalls are completely open |
| `kex_exchange_identification` / `Connection reset` | SSH transport/sshd, middlebox, connection limits | Do not assume wrong user key by default |
| `REMOTE HOST IDENTIFICATION HAS CHANGED!` | New host key differs from previously trusted key | Do not assume this is a legitimate host change |
| `Host key verification failed` | Could not complete host key trust verification | Read preceding lines in SSH stderr |
| `Permission denied (publickey)` | User/key/`authorized_keys`/SSH policy authentication | Host responded to SSH; unlike TCP timeout |
| `sudo: a password is required` | `become` after SSH authentication | Not solved by increasing `ConnectTimeout` |
| `/usr/bin/python: not found` / interpreter error | Python module execution after connecting | Not a host key or TCP error |

`UNREACHABLE!` is **a status reported by Ansible** when it cannot establish/use the connection as requested; it is not a root-cause error code. Diagnosing it requires reading `msg`, SSH stderr, and debug output, and determining whether the failure originated at the **control node, bastion, or managed node**.

### 3.1. Distinguishing `UNREACHABLE` from `FAILED`

- **UNREACHABLE:** could not establish or maintain the connection needed to run a task; the host is usually dropped from further processing by default behavior.
- **FAILED:** connection may have succeeded, but the task/module, condition check, permissions, or application failed.
- **SKIPPED:** task did not run due to conditions/strategy; must not be counted as proof of a healthy host.

An SSH credential error can also appear as unreachable from Ansible's perspective. Conversely, when `ansible.builtin.ping` connects via SSH yet lacks Python, the failure belongs to module execution on the host and requires reading the actual message rather than looking only at status color.

## 4. Diagnosing from the Right Starting Point

### 4.1. "My Laptop Can SSH" Is Not Enough

A laptop may connect directly over a personal VPN, whereas an AWX/Automation Controller job runs inside a container on an execution node in another network zone. What must be tested is **the exact execution environment making the connection**:

~~~text
Personal laptop
   | (personal VPN)
   v
Target

AWX / Controller -> Execution Environment / Execution Node
                                |
                              Bastion?
                                |
                                v
                              Target
~~~

These two paths can differ in DNS, firewall, routing, private keys, `known_hosts`, ProxyJump, CAs, SSH config, and egress policy. Read Job details to see which execution node/EE, inventory, and credentials were used. A test from a laptop is evidence from the **laptop**, not from the worker running the job.

### 4.2. Reading the Resolved Inventory as Ansible Sees It

~~~bash
# View the exact host set in the group to diagnose
ansible-inventory -i inventories/staging/hosts.yml --graph

# Confirm hostnames and groups before testing tasks
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/check-connectivity.yml --list-hosts

# Inspect host variables (run only in a trusted environment)
ansible-inventory -i inventories/staging/hosts.yml \
  --host app01.example.invalid
~~~

**Warning:** `ansible-inventory --host` can print variables containing passwords or sensitive data depending on how the project structures inventory. Use it only in protected terminals/logs, and avoid pasting raw output into public tickets or CI artifacts. When escalating an incident, record non-sensitive fields such as hostname, address, port, connection plugin, and host groups.

### 4.3. Example Linux SSH Inventory

~~~yaml
# inventories/staging/hosts.yml
---
all:
  children:
    app_linux:
      hosts:
        app01.example.invalid:
          ansible_host: 192.0.2.41
        app02.example.invalid:
          ansible_host: 192.0.2.42
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_user: automation
        ansible_port: 22
        # Private key/credential supplied by runner's secure mechanism
~~~

The `.invalid` domain and `192.0.2.0/24` range are documentation examples, not real reachable hosts. In production, approved addresses, correct accounts, valid SSH keys, and permitted network paths must be verified before running tests.

## 5. Layered Workflow: From DNS to SSH and Ansible

Proceed step by step to avoid changing multiple variables at once.

### Step 1 — Check Hostname and DNS

On the machine or container **verified to be the connection origin**:

~~~bash
# Suitable for Linux environments with getent
getent hosts app01.example.invalid

# Check whether resolved IP matches ansible_host/CMDB
getent ahosts app01.example.invalid
~~~

If `ansible_host` is a literal IP, DNS failure on the inventory name might not break the primary connection, yet DNS can still affect ProxyJump or names used in SSH config. For names with multiple A/AAAA records, note that Ansible/OpenSSH may pick IPv4/IPv6 differently from a manual test.

**Do not edit `/etc/hosts` carelessly to force connectivity** without checking the source of truth: you may connect to the wrong host and trigger a legitimate host key warning.

### Step 2 — Check Route and TCP Port

~~~bash
# Test TCP 22 from the actual controller/EE without logging in via SSH
nc -vz -w 5 192.0.2.41 22

# If iproute2 tools are available on Linux
ip route get 192.0.2.41
~~~

`nc` and `ip` are OS utilities, not Ansible modules; they might not be installed in a minimal EE. Use equivalent network diagnostic tools permitted by your organization. A successful TCP connect only proves a service/policy responded on that port; **it does not prove SSH authentication or host keys are valid**.

Interpreting results:

- **Timeout:** path, security group, firewall, VPN, NAT, or unresponsive host; packets may be dropped.
- **Refused:** target address actively rejected the connection, often indicating no daemon listening, wrong port, or a firewall sending TCP reset.
- **No route:** no valid route or an ICMP/network error returned; check routes/VPN/bastion.

If console/out-of-band access to the host is available, verify the SSH daemon, listening ports, host firewall, and logs. On systemd-based Linux, common read-only commands include:

~~~bash
# Unit name may be ssh or sshd depending on distribution
systemctl status sshd
systemctl status ssh

# View listening TCP ports (may require appropriate privileges)
ss -lnt
~~~

These are actions **on the managed node via authorized console/rescue access**, not commands to automate across hosts when SSH itself is unreachable. Never restart `sshd` or modify production firewalls without assessing the risk of locking out remaining management access.

### Step 3 — Check SSH Transport and Host Key

~~~bash
# Inspect effective OpenSSH client config after Host/Match blocks (does not connect)
ssh -G -p 22 automation@192.0.2.41

# Debug a single connection with a timeout, without bypassing host key verification
ssh -vvv -o ConnectTimeout=5 \
  -p 22 automation@192.0.2.41
~~~

`-vvv` typically reveals each stage: DNS/target, TCP, SSH banner, key exchange, host key check, authentication methods, and error. Save output only after sanitizing sensitive data; logs can reveal internal hostnames, key paths, usernames, proxy configs, and environment metadata.

`ssh -G` shows how OpenSSH interprets client config; it **does not guarantee** Ansible invokes SSH with the exact same flags. Ansible can pass extra options via inventory, connection plugins, or SSH args. Compare against the actual command Ansible builds in debug output.

### Step 4 — Check User Authentication

If host key verification passes and the SSH server returns `Permission denied (publickey)`, check:

- Does the user exist and have SSH access under `sshd_config`, `AllowUsers`, `Match`, groups, and org policy?
- Is the public key registered properly in `authorized_keys` with valid owner/permissions and not rejected by policy?
- Is the private key actually present and readable inside the **controller/EE** or provided by the Runner's credential store?
- Do `ansible_user`, `ansible_ssh_private_key_file`, and `IdentitiesOnly` point to the intended identity?
- Has the key or SSH certificate been revoked, expired, or mismatched to the account?
- Does the bastion use a different user/key than the target?

Targeted test example when organizational policy uses a private key file:

~~~bash
ssh -vvv -o ConnectTimeout=5 -o IdentitiesOnly=yes \
  -i /path/to/approved_key \
  automation@192.0.2.41
~~~

`/path/to/approved_key` is a placeholder, not a real path. Never paste private keys into tickets, logs, or chat; do not use `sshpass` with plaintext passwords for a "quick test" in production. Only inspect private key file permissions and key provisioning in the EE/runner when authorized.

### Step 5 — Compare Against Ansible

~~~bash
# Replace sample with real lab inventory/host
ansible -i inventories/staging/hosts.yml \
  app01.example.invalid -m ansible.builtin.ping -vvvv
~~~

`ansible.builtin.ping` does not send ICMP echo like the OS `ping` command; it checks whether Ansible can connect and run a Python module on the Linux host. `-vvvv` increases connection/SSH command details but **also increases sensitive log exposure**, so run it in a protected environment and redact data before sharing.

If manual `ssh` works while Ansible fails, compare **user, key, port, SSH config, ProxyJump, ControlPath, shell, Python interpreter, privilege escalation, and EE environment**. Do not alter host key checking before identifying the concrete discrepancy.

## 6. Diagnosing SSH Timeouts

A "timeout" can occur at at least three distinct stages:

| Wait Stage | Symptom | Priority Checks |
| --- | --- | --- |
| **TCP connect timeout** | `connect to host ... port 22: Connection timed out` | Route, security group, firewall, VPN, IP/port, bastion |
| **Slow SSH banner/kex/auth** | TCP connects, but SSH handshake or auth fails to finish | SSH daemon load, `MaxStartups`, AAA/DNS, proxy, policy |
| **Module/task timeout** | Login succeeds, but task/command runs too long | Module, process, package manager, remote CPU/I/O, task-level timeout |

### 6.1. Do Not Confuse Connection Timeout with Task Runtime

Ansible's SSH connection plugin has timeout parameters controlling connection/SSH waits. In many `ansible-core` versions, this can be configured via `timeout` under `[defaults]` or connection variables like `ansible_ssh_timeout`/`ansible_timeout` depending on the plugin. **Check documentation for your exact plugin and version** before applying in production.

~~~ini
# ansible.cfg - example for testing connection wait duration
[defaults]
timeout = 20
~~~

Or use host/group variables after confirming plugin support:

~~~yaml
ansible_connection: ansible.builtin.ssh
ansible_port: 22
ansible_ssh_timeout: 20
~~~

**Increasing timeout is appropriate only when evidence shows legitimate network latency.** If a firewall drops packets, raising timeout from 10 to 60 seconds merely makes the playbook wait longer before failing. Timeouts on modules like `uri`, `wait_for`, long commands, or `async/poll` are distinct from connect timeouts.

### 6.2. Host Count and Cascading Timeouts

In a 200-host inventory, 15 unreachable hosts can stretch total runtime as workers wait on timeouts and retries. Group affected hosts by subnet/network zone and look for common factors instead of raising `forks` or retrying blindly across the fleet. Also maintain proper stop/rollout policies: skipping unreachable hosts during a deployment is not a successful "optimization".

### 6.3. SSH Daemon Rejecting Due to Too Many Concurrent Sessions

When multiple jobs open SSH connections simultaneously, `sshd` or a bastion can throttle unauthenticated sessions/connections, e.g., via `MaxStartups`, resource limits, or security controls. Symptoms may be connection resets or early closures rather than a fixed timeout message.

Inspect load, SSH logs on host/bastion, Ansible concurrency, and error timestamps. **Lowering concurrency or batching connections may be more accurate than raising timeouts**, though this must be measured and verified. Do not weaken server security policies for speed without evaluating risk.

## 7. What Is a Host Key and Why Must It Be Verified?

A host key is the cryptographic identity key of the **SSH server**, allowing the client to verify it is communicating with the intended host. It is **different** from the user's private/public key pair used for **login**.

~~~text
        Client (Ansible/OpenSSH)             SSH Server
                 |                               |
                 |--- SSH connection ----------->|
                 |<-- Public host key -----------|
                 |                               |
    Compare vs known_hosts / trusted source      |
                 |                               |
             Trusted?                            |
          /             \                         |
        No              Yes                       |
         |                |                        |
  Stop / verify           |--- User authentication ->|
  fingerprint             |                         |
~~~

Host key algorithms can include Ed25519, ECDSA, or RSA depending on platform and policy; a **host key fingerprint** is a short representation of the public key, usually displayed as SHA256. A changed host key may be a legitimate event (reimage, hardware replacement, key rotation) **or** a sign of connecting to the wrong machine or an intercepted path.

### 7.1. Two Very Different Situations

**Host never trusted before:** OpenSSH may require first-time key confirmation; in non-interactive pipelines without a terminal, jobs cannot prompt a user. Establish a process to **provision and verify host keys from a trusted source** before unattended runs.

**Host key stored but mismatched:** `REMOTE HOST IDENTIFICATION HAS CHANGED!` or `Host key verification failed` may indicate IP/DNS reuse or a reimaged host. This is a **serious warning requiring verification**, not an error to bypass merely because the host appears operational.

### 7.2. Safe Procedure When a Host Key Changes

1. **Halt changes** against this host; do not overwrite configuration or auto-accept the new key.
2. Confirm the **exact hostname/IP and path** across inventory, DNS, VPN, and proxy/bastion.
3. Check for any approved reimage, VM replacement, hardware swap, SSH host key rotation, or DNS/IP remapping event.
4. Obtain the **fingerprint of the new host key via an independent trusted channel**: console/OOB, CMDB, or authenticated provisioning system; have a host administrator verify directly from the target machine via a trusted method.
5. Compare against the key OpenSSH observed. If they match and the change is legitimate, update **the exact `known_hosts` entry** on the control node/EE/runner or central trust store.
6. Re-run the SSH/Ansible check from the target execution environment; record evidence and the change ID.

**Do not:** disable `StrictHostKeyChecking`, set `host_key_checking = False`, delete all of `~/.ssh/known_hosts`, or blindly trust a new key simply because `ssh-keyscan` returned it.

### 7.3. Checking `known_hosts` and Fingerprints

~~~bash
# Check stored entry for hostname or IP in the execution environment
ssh-keygen -F app01.example.invalid
ssh-keygen -F 192.0.2.41

# For non-default ports, OpenSSH represents host:port as follows
ssh-keygen -F "[app01.example.invalid]:2222"

# Read fingerprint from a previously verified public key file
ssh-keygen -lf /path/to/verified_ssh_host_ed25519_key.pub -E sha256
~~~

The `verified_...pub` path is illustrative only. **This public key file must come from an independent trusted source**, not merely fetched over the suspect SSH path. If entries in `known_hosts` are hashed, `ssh-keygen -F` still supports looking up the matching identifier.

To remove **a single stale entry confirmed for replacement** (only after verifying the new fingerprint):

~~~bash
# Caution: execute only after completing host identity verification
ssh-keygen -R app01.example.invalid

# With port 2222, target the exact host:port identifier
ssh-keygen -R "[app01.example.invalid]:2222"
~~~

`ssh-keygen -R` only **removes the old trust entry**; it **does not verify** or automatically make the new key safe. Afterward, add the verified public host key through the proper mechanism and retry. If OpenSSH stores `known_hosts` elsewhere via `UserKnownHostsFile` or an EE-mounted file, manage that exact file; editing a laptop file may have no effect on Controller jobs.

### 7.4. Limitations of `ssh-keyscan`

`ssh-keyscan` can **collect** public host keys from an endpoint without logging in:

~~~bash
# Collect for comparison; DO NOT treat as proof of identity
ssh-keyscan -p 22 app01.example.invalid
~~~

However, data fetched directly over the suspect connection path can be substituted by an intermediate device or attacker. Therefore, never append `ssh-keyscan` output directly to `known_hosts` and declare it safe. Cross-check the fingerprint against an independent trusted source before updating the trust store.

### 7.5. Ansible `known_hosts` Module

On Linux/Unix control environments managed by Ansible, trusted entries can be managed as configuration resources:

~~~yaml
# Illustrative: host key supplied from trusted inventory/provisioning
- name: Provision verified host key for runner
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Write verified SSH host key entry
      ansible.builtin.known_hosts:
        path: "{{ trusted_known_hosts_path }}"
        name: "{{ verified_target_name }}"
        key: "{{ verified_known_hosts_line }}"
        state: present
~~~

Variables must contain verified values and `verified_known_hosts_line` must follow the full `known_hosts` format matching `name`. Operators must protect data source integrity, file paths, and write permissions. **Running this module with unverified values does not solve host identity verification.**

## 8. Host Key Checking in AWX/Automation Controller and EEs

When using AWX/Automation Controller, the connection path can look like:

~~~text
Controller / Gateway
        |
  Select Job Template
        |
        v
Execution Node + Execution Environment
        |
   SSH Client + config + key trust
        |
   Bastion (if any)
        |
        v
Managed Node
~~~

If host key checks fail in the pipeline while working on a laptop, inspect **where the job actually runs**, including:

- SSH client and OpenSSH version inside the EE.
- Which `known_hosts` file(s) the SSH client uses, such as `UserKnownHostsFile` and `GlobalKnownHostsFile`, and how they are mounted/injected into the EE.
- User/credentials supplied by the Runner at runtime; verify private key read permissions without printing the key.
- Whether SSH config is injected into the execution environment and whether `ProxyJump`/`ProxyCommand` is overridden.
- Whether the job runs on another execution node with different DNS/routing/`known_hosts`.
- Whether host keys for both the **bastion** and the **target** are properly verified separately.

AWX/Controller does not automatically make an unknown host key trustworthy. In production, integrate host identity provisioning with provisioning/IAM and EEs rather than disabling verification globally.

## 9. Bastion/ProxyJump: Failures Can Happen at Two Distinct SSH Hops

Consider an environment that only allows SSH to targets through a bastion:

~~~text
Control node  -->  Bastion  -->  Target
192.0.2.10        198.51.100.10   10.20.0.15
~~~

These addresses are examples. Direct connections from the controller to `10.20.0.15:22` may time out by network design; the proper test goes through the bastion.

### 9.1. Manual Test Through a Jump Host

~~~bash
# Bastion and target may require different users/keys
ssh -J jumpuser@bastion.example.invalid \
  -o ConnectTimeout=5 automation@10.20.0.15
~~~

With `ProxyJump`, OpenSSH handles connecting to the bastion and then forwarding to the target. Verify host keys for both hops per policy. If the bastion's host key changes, Ansible can fail before reaching the target; if the bastion lacks a route to the target, a laptop ping to the target does not prove this workflow works.

### 9.2. Configuring Ansible with SSH Args

~~~yaml
# Example group vars; adjust for approved connection topology
ansible_connection: ansible.builtin.ssh
ansible_user: automation
ansible_ssh_common_args: >-
  -o ProxyJump=jumpuser@bastion.example.invalid
~~~

`ansible_ssh_common_args` passes extra options to OpenSSH; it does not create tunnels or supply bastion credentials on its own. For complex `ProxyCommand`/SSH configs, inspect the final command with `-vvvv` and `ssh -G` in the execution environment. Arguments with nested quotes require care across YAML, shell quoting, and OS differences.

## 10. Preflight Playbook: Checking Connectivity Without Changing Configuration

In playbooks managing many hosts, verify connectivity before impactful tasks, especially after reboots or fresh provisioning.

~~~yaml
# playbooks/check-connectivity.yml
---
- name: SSH preflight to Linux hosts
  hosts: app_linux
  gather_facts: false
  serial: 5

  tasks:
    - name: Wait for SSH and Ansible module execution readiness
      ansible.builtin.wait_for_connection:
        connect_timeout: 5
        sleep: 3
        timeout: 60

    - name: Verify Python module execution
      ansible.builtin.ping:
      changed_when: false
~~~

**Meaning:**

- `gather_facts: false` skips running `setup` prior to preflight, preventing fact-gathering errors from obscuring the connection entry point.
- `wait_for_connection` tests connectivity and module ping via the connection plugin within a timeout window, suitable when hosts are rebooting or converging.
- `ansible.builtin.ping` confirms Ansible can run a module on a Linux host with suitable Python, **not ICMP echo**.
- `serial: 5` processes batches of up to five hosts, avoiding excessive simultaneous connections across large fleets.

Sample invocation (substitute real lab paths and inventory first):

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/check-connectivity.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/check-connectivity.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/check-connectivity.yml
~~~

`wait_for_connection` **does not fix** wrong DNS, host key mismatches, or rejected user keys. Bounded retries fit reboots/convergence; for persistent failures, they only add delay and should be replaced by root-cause investigation.

### 10.1. Checking the SSH TCP Port Separately from the Controller

If the goal is checking whether TCP/22 is reachable from the runner before executing Python modules, you can run a **controller-delegated** task:

~~~yaml
- name: Check SSH TCP port from controller before running modules
  ansible.builtin.wait_for:
    host: "{{ ansible_host | default(inventory_hostname) }}"
    port: "{{ ansible_port | default(22) }}"
    state: started
    timeout: 5
  delegate_to: localhost
  become: false
~~~

This is a **task snippet** for placement inside an appropriate play, not a standalone playbook. When a bastion is used and the target is unreachable directly from the controller, this probe **will fail by design**; test from the proper network vantage point or via ProxyJump. An open TCP port also **does not verify** host keys or credentials.

### 10.2. Why `rescue` Does Not Reliably Save an Unreachable Host

~~~yaml
tasks:
  - name: Safe configuration once connected
    block:
      - name: Check connectivity before action
        ansible.builtin.ping:

      - name: Perform permitted management task
        ansible.builtin.debug:
          msg: "Example only, system unchanged"

    rescue:
      - name: Handle normal task failure
        ansible.builtin.debug:
          msg: "Task failed and rescue triggered"
~~~

In Ansible, `rescue` handles tasks returning `failed`, **not unreachable hosts as ordinary recoverable task errors by default**. Once SSH is lost, even a rollback task has no channel to execute on the target host. `ignore_unreachable` only alters handling policy for unreachable hosts; it **does not restore network connectivity** and can mask skipped hosts.

For changes that risk cutting off SSH (firewall, routing, sshd, AAA), prepare console/OOB access, platform-appropriate rollback timers or confirmed-commit mechanisms, and batched rollouts. Never rely on `block/rescue` as a guarantee against losing connectivity.

## 11. Special Case: SSH Succeeds Yet Ansible `ping` Still Fails

If `ssh automation@host` logs in cleanly yet `ansible -m ansible.builtin.ping` fails, classify further:

| Symptom | Investigation Direction |
| --- | --- |
| `python not found` / interpreter discovery | Python on managed node, `ansible_python_interpreter`, minimal distro/image |
| `Permission denied` writing temp files | Remote temp dir, user, filesystem/quota, SELinux, and permissions |
| `sudo: a password is required` | `become`, sudoers, become credential, password policy |
| Command runs with different shell/path | Shell plugin, login shell, environment, `PATH` |
| Runs one task then `Connection reset` | SSH server load, NAT/firewall state, multiplexing/ControlPersist |
| Module fails after reboot | Host not yet ready, service initializing, interpreter unavailable |

### 11.1. Interpreter Configuration Belongs After SSH

~~~yaml
# Use only when exact interpreter path on Linux target is known
ansible_python_interpreter: /usr/bin/python3
~~~

Do not set this variable merely because you see `UNREACHABLE!` or a timeout; Python plays no role before the SSH connection and session are established. Conversely, a host with only `/usr/bin/python3` may need it specified if discovery misses it on a custom image.

### 11.2. `become` Differs from SSH Authentication

Ansible can log in successfully as user `automation` yet be denied `sudo` when a task needs root privileges. That is a post-connection authorization issue, not host key verification.

~~~yaml
# Illustrative privilege escalation settings in controlled inventory
ansible_user: automation
ansible_become: true
ansible_become_method: sudo
~~~

If `become_password` is needed, supply it from a secure secret source (Vault, runner credentials, etc.)—never commit plaintext to Git. Never grant root or `NOPASSWD: ALL` broadly just to work around an undiagnosed error.

## 12. Quick Triage Decision Tree

~~~text
Ansible reports UNREACHABLE / SSH failure
                 |
                 v
Are host, port, user, EE/runner correct?
         /                     \
       No                       Yes
        |                        |
        v                        v
  Fix inventory         Does DNS resolve properly?
                                 |
                         +-------+-------+
                         |               |
                        No              Yes
                         |               |
                         v               v
                   Fix DNS/host      Is TCP port reachable?
                                       /      \
                                     No       Yes
                                      |        |
                                      v        v
                                 Route/FW/    SSH handshake /
                                 VPN/bastion  host key?
                                                |
                                        +-------+-------+
                                        |               |
                                  Host key error    Host key OK
                                        |               |
                                        v               v
                                  Stop, verify     User auth OK?
                                  fingerprint        /       \
                                                   No        Yes
                                                    |         |
                                                    v         v
                                              Check key/   Module/
                                              user/AAA     Python/become
                                                    |         |
                                                    v         v
                                              Fix root     Post-checks /
                                              policy       task verify
~~~

**When many hosts lose connectivity together:** first investigate shared factors such as DNS resolvers, bastion, firewall zones, routing, SSH CA/key rotation, EE image, credential store, and policy changes. A simultaneous outage across all hosts is unlikely to stem from individual `authorized_keys` files corrupting independently, though evidence must still confirm it.

## 13. Sample Log Analyses by Root Cause

### 13.1. Error 1: TCP Timeout

~~~text
fatal: [app01]: UNREACHABLE! =>
  msg: "ssh: connect to host 192.0.2.41 port 22: Connection timed out"
~~~

Reasonable conclusion: Ansible could not establish the required connection; prioritize checking the TCP path from the runner, IP/port, security groups, VPN, routes, and bastion. **There is no evidence** the user's private key is wrong; do not rotate keys before testing TCP.

### 13.2. Error 2: Host Key Changed

~~~text
WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!
Host key verification failed.
~~~

Reasonable conclusion: OpenSSH detected a host identity mismatch against trusted data. **Halt changes** and verify CMDB/provisioning/console records, fingerprint, and target host/port. Only then update the relevant `known_hosts` entry. Do not disable verification.

### 13.3. Error 3: User Public Key Rejected

~~~text
Permission denied (publickey).
~~~

Reasonable conclusion: The SSH server reached the authentication phase but rejected the user's method/key. Check `ansible_user`, the private key provided by the runner, `authorized_keys`, SSH certificates, and policies. Do not change `ansible_port` without evidence the port is wrong.

### 13.4. Error 4: SSH Succeeded, `sudo` Failed

~~~text
sudo: a password is required
~~~

Reasonable conclusion: SSH authentication is not the primary issue; the task requires `become`, yet sudo credentials or policy are insufficient. Check task privileges; do not remove `become` if the task genuinely requires root.

### 13.5. Error 5: AWX Job Fails While Laptop Works

~~~text
Laptop: ssh app01 => OK
Controller Job: Host key verification failed
~~~

Reasonable conclusion: This does not prove the host key changed. The runner may be using a different `known_hosts`, a different DNS target, or a different bastion. Identify the execution node/EE, SSH config, actual target host/IP, and trust store; then follow the host key verification procedure in Section 7.

## 14. Running Across Many Hosts in Parallel: Optimizing Safely

When Ansible connects to dozens or hundreds of machines, SSH failures often appear in **clusters**:

- Same subnet: suspect ACLs, routing, or that zone's bastion.
- Only newly provisioned hosts: suspect host key enrollment, `authorized_keys`, Python, or incomplete cloud-init.
- Only post-reboot hosts: suspect `sshd` not yet ready or changed IP/DNS.
- Only CI/AWX: suspect EE, secret manager, trust store, or runner topology.
- Only at high `forks`: suspect SSH/AAA rate limits, bastion capacity, or system resources.

Risk-reduction pattern:

~~~yaml
# Sample state-changing playbook pattern using batches
- name: Run preflight before batched configuration
  hosts: app_linux
  gather_facts: false
  serial: 5
  any_errors_fatal: true

  pre_tasks:
    - name: Wait for and verify SSH connectivity
      ansible.builtin.wait_for_connection:
        connect_timeout: 5
        timeout: 60

  tasks:
    - name: Only report that host passed preflight
      ansible.builtin.debug:
        msg: "SSH preflight passed on {{ inventory_hostname }}"
~~~

This sample **modifies no configuration**; it illustrates a gate before a real playbook. `serial: 5` limits batch size but **does not replace** HA/topology awareness, and `any_errors_fatal` scope/behavior depends on how Ansible classifies errors. Verify the pipeline does not ignore unreachable hosts; never treat a job as successful when target hosts were skipped.

## 15. Protecting Secrets and Logs During Diagnostics

SSH diagnostics often require debug logs, which can expose:

- Hostnames, private IPs, usernames, bastions, and topology.
- Key filenames, trust store paths, and SSH options.
- Inventory variables or prompts containing tokens.
- `debug` output and module/command stdout/stderr if playbooks print sensitive data.
- Runner/Controller callback outputs saved and shared unintentionally.

Safeguards:

1. Enable `-vvvv` only for specific hosts/incidents in authorized environments; reduce verbosity once sufficient evidence is collected.
2. Never print private keys, passphrases, Vault passwords, or credentials into tickets or logs.
3. Use Ansible Vault/a secret manager or Controller credential facilities; never add plaintext `ansible_password` to inventory for a quick test.
4. Set `no_log: true` on tasks handling sensitive data, while recognizing that certain SSH-layer connection/debug errors may still expose metadata requiring redaction.
5. Record **public host key** fingerprints and verification sources (not secrets) for comparison during host replacements.
6. Control who has read access to job logs, artifacts, and inventory outputs in CI/CD.

**Warning:** setting `ANSIBLE_HOST_KEY_CHECKING=False` or `host_key_checking = False` allows connections without verifying host identity, opening exposure to server spoofing/man-in-the-middle attacks. Debugging convenience is never grounds to disable this protection.

## 16. Safe Connectivity Recovery Runbook

When production reports unreachable/timeout/host key errors, follow this sequence:

| Step | What the Operator Does | Evidence to Record |
| --- | --- | --- |
| **1. Contain** | Pause rollout on failing host/batch; identify host/port/EE/time | Job ID, host list, timestamp, inventory revision |
| **2. Classify** | Read full message; distinguish DNS/TCP/SSH host key/auth/module | Redacted error lines |
| **3. Verify Target** | Cross-check CMDB, DNS, `ansible_host`, port, bastion | Host identity, IP, expected path |
| **4. Check Network** | Probe TCP from the right runner/network; check bastion/firewall logs | Probe results, ACL/route change records |
| **5. Handle Host Key** | If mismatched, stop and verify via independent channel | Old/new fingerprints, trusted source, change ID |
| **6. Handle Auth/Privilege** | Inspect account/key/AAA or `sudo` matching error layer | User, required privileges, no secrets recorded |
| **7. Apply Controlled Fix** | Fix only the verified root cause via approved change | Diff and action record |
| **8. Retry** | Test `ssh`/`ansible.builtin.ping` on one host first, then batch | Connection result, host count |
| **9. Post-Check** | Test service functionality and config state after recovery | Service/port/API health, logs |
| **10. Prevent Recurrence** | Update provisioning, inventory, trust store, monitoring | Closed ticket, owner, runbook |

If hosts go unreachable right after changing a firewall or SSH daemon, **do not keep pushing changes to other hosts**. Use console/OOB or prepared local rollback, restore management access, and only then resume deployment.

## 17. Real-World Case Study: Host Key Error After VM Replacement

A DevOps team manages 40 Linux servers via AWX. They deploy a new configuration to staging and then production with `serial: 5`. After the infrastructure team replaces a VM, the production job reports:

~~~text
app-prod-07: UNREACHABLE!
WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!
~~~

**Wrong response:** set `host_key_checking = False` globally to ignore the error and re-run across all 40 servers.

**Right response:**

1. Stop the batch containing `app-prod-07` and verify the approved VM replacement event.
2. Cross-check IP/DNS, cloud instance ID, template, and provisioning state from trusted sources.
3. Obtain the new host key fingerprint via console/OOB or an authenticated provisioning workflow—not solely via `ssh-keyscan`.
4. Confirm the **execution node/EE** `known_hosts` holds the old key; update the specific entry via the organization's trust store mechanism.
5. Test with Ansible against that single host to confirm user, key, and module execution.
6. Verify critical services on the new VM; then resume canary/batched rollout as planned and store evidence.

If after VM replacement the new fingerprint **does not match** trusted provisioning records, treat it as a security incident rather than editing `known_hosts` to make the job pass. The objective is not silencing an error message, but **restoring an authenticated connection to the verified host**.

## 18. Mistakes to Avoid

1. **Raising timeouts for every error.** Useless for wrong user keys or host key mismatches; merely prolongs failure waits.
2. **Disabling host key checking.** Hides spoofing warnings and weakens the SSH trust model.
3. **Deleting all of `known_hosts`.** Wipes identity history for other hosts, creates new errors, and leaves trust unverified.
4. **Treating `ssh-keyscan` as identity proof.** Keys fetched over an unverified path are not a trusted source.
5. **Testing only on a laptop.** Fails to reflect EE/Runner DNS, network, credentials, and trust stores.
6. **Rotating private keys on TCP timeouts.** Wrong layer; wastes time and can break access on other hosts.
7. **Conflating SSH failures with `sudo`/Python errors.** Targets the wrong layer and grants unnecessary privileges.
8. **Re-running the entire inventory after a failure.** Can repeat unintended side effects; isolate and assess batches first.
9. **Running `-vvvv` and posting logs publicly.** Exposes network topology and sensitive data.
10. **Ignoring unreachable hosts to keep pipelines green.** Leaves fleet inconsistent while claiming convergence.

## 19. Hands-On Exercises

1. **Classification table:** Given messages including `Connection refused`, `timed out`, `Host key verification failed`, `Permission denied (publickey)`, `sudo: password required`, and `python not found`, identify each error layer, a safe read-only check command, and what cannot yet be concluded.
2. **Inventory and verbosity:** Using two Linux lab VMs, create inventory `app_linux`; run `ansible-inventory --graph`, `--list-hosts`, and `ansible -m ping -vvvv`, redacting any user/IP details before saving.
3. **Wrong port:** Change `ansible_port` on one lab VM to a port with no listener. Compare `nc`, `ssh -vvv`, and Ansible output; explain `refused` vs `timeout`.
4. **Host key in lab:** Rotate an SSH host key on a test VM **via authorized console access**, observe the OpenSSH warning, and practice verifying the fingerprint via an independent channel before updating `known_hosts`. Never alter production keys for drills.
5. **Wrong user key:** Configure a test private key that does not match `authorized_keys` on a lab VM, observe the authentication failure message, and distinguish it from host key verification.
6. **Bastion:** Set up a lab with a jump host; write `ansible_ssh_common_args` and describe how to verify bastion and target host keys separately. Test a case where the target is unreachable directly yet succeeds through the bastion.
7. **Reboot and preflight:** On a lab VM, test `wait_for_connection` across a reboot; configure sensible timeout/retry values and show why it cannot fix wrong DNS or a host key mismatch.
8. **AWX/Controller:** Assume laptop SSH works while the EE fails; list at least eight differences to inspect (DNS, subnet, firewall, `known_hosts`, keys, ProxyJump, image, user, SSH config, etc.).
9. **Batched recovery:** For a 20-host inventory with 3 unreachable hosts, design a runbook to halt rollout and recover safely without leaving hosts behind.
10. **Log security:** Given a sample `ssh -vvv` log, identify which fields are safe for a ticket and which must be redacted or excluded.

## 20. Self-Check Questions

**Q:** Does `UNREACHABLE!` always mean the target machine is powered off?

**A:** No. It can stem from DNS, routing, TCP port, SSH host key, user auth, bastion, proxy, or connection setup errors. Read the underlying message and inspect layer by layer.

**Q:** Can `ssh-keyscan` be treated as a safe fix when a host key changes?

**A:** No. It gathers public keys over the network path but **does not verify** server identity on its own. Cross-check the fingerprint against an independent trusted source before updating the trust store.

**Q:** Does an open TCP port 22 prove Ansible will execute modules cleanly?

**A:** No. Beyond TCP come SSH handshake, host key verification, user authentication, session setup, and Python/module or `become`. Each stage must be checked.

**Q:** Why might `ssh` succeed on a laptop while an AWX Job fails with host key verification failed?

**A:** The EE/execution node may use a different `known_hosts`, DNS, SSH config, bastion, and credentials than the laptop. Inspect the actual execution runtime and job trust store.

**Q:** When `Permission denied (publickey)` occurs, should you raise `ansible_ssh_timeout` or check something else?

**A:** Check `ansible_user`, private/public keys, `authorized_keys`, and SSH authentication policy. This is an authentication error, not a primary TCP timeout symptom.

**Q:** How does `ansible.builtin.ping` differ from OS `ping`?

**A:** Ansible ping tests whether Ansible can run a module on the managed host, typically requiring SSH and Python on Linux; it **does not** send ICMP echo packets.

**Q:** Can `block/rescue` be relied upon to automatically roll back a firewall change that breaks SSH?

**A:** Not reliably. Unreachable hosts do not trigger `rescue` like ordinary task failures; moreover, Ansible cannot send rollback commands once management connectivity is lost. Prepare OOB/console access or local recovery mechanisms.

**Q:** When is increasing connect timeout justified?

**A:** When measurements confirm legitimate network latency or slow handshakes whose cause is understood. Raising timeouts will not help when the IP is wrong, a firewall permanently drops traffic, or a host key mismatches.

**Key Takeaway:** Troubleshoot Ansible SSH failures **by layer and from the actual execution environment**: verify inventory and DNS, test routing/TCP, inspect SSH transport and host keys, validate user authentication, and only then check Python/become/modules. On **host key mismatches, verify fingerprints via an independent channel before editing `known_hosts`**; never disable verification just to turn a pipeline green. Safe multi-host operations rely on preflight checks, batching, trusted host identity sources, post-recovery verification, and logs that never leak secrets.
