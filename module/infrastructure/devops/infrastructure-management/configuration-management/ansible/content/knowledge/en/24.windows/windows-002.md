# Choosing WinRM, PSRP, or SSH Connections Based on Current Ansible Support

## 1. Why Choose a Windows Connection Method Per Environment?

In Ansible infrastructure configuration management, the inventory does not merely list machine addresses—it also defines the connection protocol, authentication identity, and shell type. An organization may simultaneously operate Active Directory–joined Windows Servers, standalone Windows Servers, legacy WinRM hosts, and newly deployed machines using OpenSSH. Choosing an unsuitable connection method easily causes authentication, certificate, or shell errors, or leaves you with a setup that only works in a lab.

Ansible currently provides three commonly used connection plugins for managing Windows:

- **`ansible.builtin.winrm`**: connects over Windows Remote Management (WinRM), operating over WSMan on HTTP(S).
- **`ansible.builtin.psrp`**: uses the PowerShell Remoting Protocol (PSRP), typically running over the same WinRM/WSMan infrastructure; well suited for PowerShell tasks.
- **`ansible.builtin.ssh`**: uses Windows OpenSSH Server, connecting over SSH and requiring explicit declaration of the actual shell type.

This lesson belongs to the **Windows** chapter in the Ansible configuration automation learning path. After completing it, you will be able to read the support matrix, select a plugin by OS/version, prepare the controller and host, configure inventories, verify with Windows modules, apply Ansible Vault for passwords, and analyze common failure cases.

> There is no single optimal choice for every machine. Being able to connect in a lab does not mean that configuration is officially supported by Ansible. The decision must consider the versions of `ansible-core`, Windows, and OpenSSH, as well as authentication mechanisms, networking, and operational policies.

## 2. Distinguishing Connection Plugin, Transport, and Authentication

Several terms are often confused because they appear together in connection documentation:

| Layer | Component | Question to answer |
| --- | --- | --- |
| Connection plugin | `winrm`, `psrp`, `ssh` | How does Ansible open a session and send modules? |
| Transport | WSMan/WinRM over HTTP(S), SSH | Over which protocol/port does traffic travel? |
| Authentication | Kerberos, NTLM, certificate, CredSSP, SSH key, SSH GSSAPI | How does the target host verify the account's identity? |
| Encryption/endpoint verification | TLS certificate, message encryption, SSH host key | Is traffic protected and is the endpoint properly identified? |
| Authorization | Windows ACL, WinRM endpoint, admin rights, UAC | What is the connected account allowed to do? |

**PSRP and WinRM do not necessarily use different ports.** Both plugins can share the WinRM listener on `5985` (HTTP) or `5986` (HTTPS); the difference lies in the plugin mechanism and how it interacts with PowerShell. SSH uses the `sshd` service and default port `22`.

```mermaid
flowchart LR
    A["Ansible controller"] --> B{"ansible_connection?"}
    B -->|"psrp"| C["PSRP plugin"]
    B -->|"winrm"| D["WinRM plugin"]
    B -->|"ssh"| E["SSH plugin"]
    C --> F["WinRM / WSMan: 5985 or 5986"]
    D --> F
    E --> G["OpenSSH Server: 22"]
    F --> H["Windows host"]
    G --> H
    H --> I["Windows modules / PowerShell / Windows ACL"]
```

A successful connection does not guarantee that tasks writing to the registry, installing services, using DPAPI, or reading SMB shares will succeed. Permissions, logon sessions, and credential delegation must be verified separately.

## 3. Checking Current Support Before Standardizing Your Inventory

According to **Ansible Community Documentation – latest** at the time of writing:

| Component | Scope stated in documentation | Implication |
| --- | --- | --- |
| Windows managed host | Documentation guides Windows Server 2016, Windows 10 and newer; actual support depends on the Windows version lifecycle. | Check whether a Windows version has reached end of support before putting it in production. |
| `ansible.builtin.winrm` | Connection plugin in `ansible-core`, requires `pywinrm` library on the controller. | Can continue to be used where WinRM is already deployed and reliably tested. |
| `ansible.builtin.psrp` | Connection plugin in `ansible-core`, requires `pypsrp` on the controller. | Uses the same WinRM infrastructure but may offer advantages with proxies, performance, or timeouts. |
| SSH for Windows | **Officially supported starting with `ansible-core 2.18`**. Earlier versions could sometimes connect, but were not recognized as officially supported. | Verify the Ansible version on the controller. |
| OpenSSH for Windows | Only the **Windows-provided** OpenSSH build at **version `7.9.0.0` or higher** is confirmed as supported in the guide. | This makes Windows Server 2022 the practical baseline for official support with default OpenSSH Server builds; Server 2019 ships with `7.7.2.1`, which does not meet the requirement. |
| Windows SSH shell | `cmd` or `powershell`, required to match `DefaultShell` on the host. | Use the matching `ansible_shell_type`, generally preferring PowerShell. |

Documentation can change across versions. Before applying in practice, check [Managing Windows hosts with Ansible](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html) and [Windows SSH](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_ssh.html), especially when using older Ansible versions or Windows releases no longer supported by Microsoft.

**A common pitfall:** Windows Server 2019 may have OpenSSH Server available, and an operator might test SSH successfully. However, the built-in default OpenSSH version is below the supported guide threshold; do not conclude that configuration is officially supported by Ansible just because a connection succeeded.

## 4. Decision Tree: Choosing PSRP, WinRM, or SSH

```mermaid
flowchart TD
    A["Need to manage Windows with Ansible"] --> B{"Is WinRM/WSMan permitted by policy and already configured?"}
    B -->|"Yes"| C{"Need PowerShell/proxy optimization or timeout tuning?"}
    C -->|"Yes"| D["Evaluate PSRP on a canary"]
    C -->|"Already using WinRM stably"| E["Keep WinRM and audit policy"]
    B -->|"No, or choosing SSH direction"| F{"Ansible-core >= 2.18 and OpenSSH/Windows within supported scope?"}
    F -->|"Yes"| G["Evaluate SSH with matching shell"]
    F -->|"No"| H["Consider WinRM/PSRP or upgrade platform"]
    D --> I["Verify authentication, certificates, and permissions"]
    E --> I
    G --> J["Verify SSH host key, key auth, and double-hop"]
    I --> K["win_ping → canary → batched rollout"]
    J --> K
```

| Environment | Appropriate starting point | Further verification |
| --- | --- | --- |
| Windows in Active Directory with centralized WinRM management | `psrp` or `winrm` + Kerberos. | DNS, SPN, time sync, accounts, and endpoint permissions. |
| Workgroup Windows with WinRM HTTPS and valid certificates | `psrp` or `winrm` + NTLM/HTTPS. | Certificate CA, local account ACLs, and firewall restrictions. |
| Systems already running WinRM stably | Keep `winrm` unless there is evidence supporting a change. | Playbook compatibility, speed, timeouts, and operations. |
| Heavy PowerShell operations, proxy traversal, timeouts under high host load | Try `psrp`. | Library versions and measurements on real workloads. |
| Windows Server 2022+ with compliant Microsoft OpenSSH, org uses SSH keys | `ssh` with `ansible_shell_type: powershell` when matching the shell. | `ansible-core`, OpenSSH version, SSH host key, access permissions. |
| Windows Server 2019 with default OpenSSH | `winrm` or `psrp`. | Default SSH does not meet the official support threshold noted above. |
| Tasks needing SMB/SQL access on a third machine | Depends on delegation and logon session requirements. | WinRM/SSH success does not guarantee credentials for the next hop. |

## 5. Preparing the Controller and Libraries

Ansible typically runs on a supported **Linux control node**; Windows is the managed node. Ansible documentation does not consider Windows running Ansible natively to be a supported production controller. On a personal Windows machine, you can experiment in a container/WSL environment, but review official limitations before operational use.

On a Linux controller:

```bash
ansible --version
ansible-doc -t connection ansible.builtin.winrm
ansible-doc -t connection ansible.builtin.psrp
ansible-doc -t connection ansible.builtin.ssh
ansible-galaxy collection list ansible.windows
```

`ansible-core` provides the connection plugins, but **does not include the auxiliary WinRM/PSRP Python libraries by default**. If Ansible is installed via `pipx`, for example:

```bash
pipx inject ansible "pywinrm>=0.4.0"
pipx inject ansible "pypsrp>=0.4.0,<1.0.0"
ansible-galaxy collection install ansible.windows
```

Dependency ranges here are based on current guidance; check the exact versions required by the plugin via `ansible-doc` or the documentation for your version. If installed via `pip`/virtualenv, install the libraries into the **exact Python environment running Ansible**, not an arbitrary interpreter on the machine.

The module for testing Windows connectivity is **`ansible.windows.win_ping`**, not `ansible.builtin.ping` which is primarily for Linux/Unix with Python. Having the `ansible.windows` collection also does not automatically configure listeners or authentication on the Windows host.

## 6. Inspecting WinRM/OpenSSH on the Host Before Editing Configuration

On the Windows host, an administrator can run **read-only** PowerShell commands:

```powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
$PSVersionTable.PSVersion

Get-Service -Name WinRM
winrm enumerate winrm/config/Listener

Get-Service -Name sshd -ErrorAction SilentlyContinue
Get-WindowsCapability -Online -Name OpenSSH.Server*
```

For WinRM, default listeners are typically **5985/HTTP** and **5986/HTTPS**. `Enable-PSRemoting -Force` can configure PowerShell Remoting and an HTTP listener, but **does not automatically create an HTTPS listener with a CA-trusted certificate**. HTTPS requires a proper certificate matching the FQDN and firewall rules permitting traffic from the controller. If the host is managed by Group Policy/MDM, let that platform configure listeners according to policy rather than writing ad-hoc scripts.

For SSH, a supported OpenSSH Server capability must be present, the `sshd` service must be running, and a network rule must allow TCP 22. Permit only approved controller sources; do not expose management ports directly to the internet or all firewall profiles unnecessarily.

On the Linux controller, you can confirm TCP reachability before authenticating:

```bash
nc -vz win-lab.example.test 5986
nc -vz win-lab.example.test 22
```

The hostname uses the sample domain `example.test` and must be replaced with real DNS. **Open TCP connectivity does not prove login succeeds**, that the certificate is valid, or that permissions suffice to run modules.

## 7. Configuring PSRP: PowerShell Remoting over WinRM

`ansible.builtin.psrp` uses `pypsrp` and has execution characteristics beneficial for PowerShell, proxies, and timeout control. According to current guidance, PSRP can be slightly faster and less sensitive to timeouts when Windows hosts are under heavy load; measure on real workloads before drawing conclusions.

### 7.1. Domain + Kerberos over HTTPS Example

Create `inventories/psrp.yml`:

```yaml
---
all:
  children:
    windows:
      hosts:
        win-psrp.example.test:
          ansible_host: win-psrp.example.test
          ansible_user: automation@EXAMPLE.TEST
          ansible_connection: ansible.builtin.psrp
          ansible_psrp_auth: kerberos
          ansible_psrp_protocol: https
          ansible_port: 5986
          ansible_psrp_cert_validation: validate
```

In real infrastructure, replace the FQDN/domain and configure valid Kerberos/tickets. For Kerberos to work, DNS/SPNs must be right, clocks synchronized, the domain account valid, and appropriate Kerberos libraries present on the controller. Passwords can be supplied via prompt or ticket mechanisms; do not hardcode passwords in the inventory.

```bash
ansible windows -i inventories/psrp.yml \
  -m ansible.windows.win_ping --ask-pass
```

The example uses `--ask-pass` to enter the connection password interactively. When the controller already holds a properly managed Kerberos ticket, the credential mechanism may not require this prompt.

### 7.2. PSRP with a Local Account Example

For non-domain machines, NTLM over HTTPS can be used:

```yaml
# Snippet of connection variables for a standalone Windows host.
ansible_connection: ansible.builtin.psrp
ansible_psrp_auth: ntlm
ansible_psrp_protocol: https
ansible_port: 5986
ansible_psrp_cert_validation: validate
ansible_user: 'WIN-LAB\automation'
```

`ansible_user`, certificates, local admin/WinRM endpoint permissions, and credentials must match the host. With HTTPS, use a trusted CA certificate and verify the hostname rather than disabling certificate validation as a convenient workaround.

## 8. Configuring WinRM: Compatibility with Existing Systems

`ansible.builtin.winrm` uses `pywinrm`, which fits well when Windows systems already use WinRM and playbooks run stably. It has its own configuration variable prefix `ansible_winrm_*`; do not use `ansible_psrp_auth` with this plugin.

`inventories/winrm.yml`, example with a local account + NTLM over HTTPS:

```yaml
---
all:
  children:
    windows:
      hosts:
        win-winrm.example.test:
          ansible_host: win-winrm.example.test
          ansible_user: 'WIN-WINRM\automation'
          ansible_connection: ansible.builtin.winrm
          ansible_winrm_transport: ntlm
          ansible_winrm_scheme: https
          ansible_port: 5986
          ansible_winrm_server_cert_validation: validate
```

Test the connection:

```bash
ansible windows -i inventories/winrm.yml \
  -m ansible.windows.win_ping --ask-pass
```

By default, the example requires a properly configured HTTPS listener and a CA trusted by the controller. If using an internal CA, configure `ansible_winrm_ca_trust_path` pointing to the valid CA bundle per the plugin documentation. Do not set `ansible_winrm_server_cert_validation: ignore` in production because it skips verifying the server's identity.

In a domain, you can switch to Kerberos:

```yaml
ansible_connection: ansible.builtin.winrm
ansible_winrm_transport: kerberos
ansible_winrm_scheme: https
ansible_port: 5986
ansible_winrm_server_cert_validation: validate
ansible_user: automation@EXAMPLE.TEST
```

The `psrp` plugin supports `ansible_psrp_auth: negotiate`, which prefers Kerberos and falls back to NTLM; do not assume `winrm` has a `negotiate` parameter with identical behavior. When explicit authentication is needed, declare `kerberos` or `ntlm` accordingly.

## 9. SSH on Windows: Support Conditions and Proper Shell Configuration

### 9.1. Prerequisites

SSH is an appealing option if the operations team has standardized on SSH keys, SSH host keys, and network access flows. However, on Windows, **Ansible, Windows, and OpenSSH** conditions must all be satisfied simultaneously:

1. The controller runs `ansible-core 2.18` or newer supporting SSH on Windows.
2. The host uses the **Windows-integrated OpenSSH Server** at minimum version `7.9.0.0` per Ansible guidance; practically, Windows Server 2022 is the baseline for official support.
3. The `sshd` service is configured and reachable from the controller over TCP 22.
4. An approved account and authentication method (SSH key, GSSAPI, or password when permitted by policy) is in place.
5. The shell type in inventory matches `DefaultShell` configured on the host.

Inspect the capability and service with PowerShell on the host:

```powershell
Get-WindowsCapability -Online -Name OpenSSH.Server*
Get-Service -Name sshd -ErrorAction SilentlyContinue
Get-Command sshd.exe -ErrorAction SilentlyContinue | Select-Object Source
```

On a lab server running a supported version, an administrator can install the capability, start the service, and set it to automatic startup with these commands **after checking change policy**:

```powershell
# Illustrative for an eligible lab host; requires administrative privileges.
Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
Set-Service -Name sshd -StartupType Automatic
Start-Service -Name sshd
```

Do not re-run installation if the feature is already present. Firewall rules can be deployed via Group Policy or infrastructure management tools, allowing only specific controllers or management subnets instead of opening to the entire network.

### 9.2. Configuring DefaultShell and ansible_shell_type

Windows OpenSSH typically uses `cmd.exe` when `DefaultShell` has not been set, but Ansible documentation recommends switching to `powershell.exe` for better compatibility and performance with Ansible tasks. On the host, **read** the current setting:

```powershell
Get-ItemProperty -Path 'HKLM:\SOFTWARE\OpenSSH' -Name DefaultShell -ErrorAction SilentlyContinue
```

If policy permits PowerShell and administrative privileges are confirmed, configure the default shell:

```powershell
New-ItemProperty -Path 'HKLM:\SOFTWARE\OpenSSH' -Name DefaultShell -Value 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' -PropertyType String -Force
```

This setting applies to new SSH connections. When changing the shell with Ansible inside the same playbook, call `ansible.builtin.meta: reset_connection` before continuing tasks so Ansible does not reuse the old connection. If the host keeps `cmd.exe`, the inventory must declare `ansible_shell_type: cmd`.

**Do not set `ansible_shell_type: powershell` merely because Windows has PowerShell.** This value must reflect the shell OpenSSH actually launches; otherwise module commands may fail even when SSH authentication succeeds.

### 9.3. SSH Inventory Using Provisioned Keys

`inventories/ssh.yml`:

```yaml
---
all:
  children:
    windows:
      hosts:
        win-ssh.example.test:
          ansible_host: win-ssh.example.test
          ansible_connection: ansible.builtin.ssh
          ansible_user: automation
          ansible_port: 22
          ansible_shell_type: powershell
          ansible_ssh_private_key_file: /secure/ansible/keys/windows_lab
```

The key path above is illustrative; the real private key must reside in a secured controller location with proper permissions. `ansible_shell_type: powershell` is used because the example assumes `DefaultShell` has been changed to PowerShell. If your environment uses `cmd`, update the inventory accordingly.

Test commands:

```bash
# Verify the SSH host key and authentication before invoking Ansible.
ssh -i /secure/ansible/keys/windows_lab automation@win-ssh.example.test

# Once SSH works and the shell matches, test the Windows module.
ansible windows -i inventories/ssh.yml \
  -m ansible.windows.win_ping
```

Verify the SSH host key fingerprint from a trusted source before accepting it on the controller. Do not configure `StrictHostKeyChecking=no` just to suppress warning prompts; that removes host identity verification.

**Administrators accounts and authorized_keys:** on Windows OpenSSH, the file used for accounts in the Administrators group may be `C:\ProgramData\ssh\administrators_authorized_keys`, rather than `.ssh\authorized_keys` in the user profile. Check `C:\ProgramData\ssh\sshd_config` and file ACL permissions. SSH key authentication does not automatically grant SMB permissions or access to other machines in a subsequent hop.

## 10. Choosing a Secure Authentication Method

| Method | WinRM/PSRP | Windows SSH | Notes |
| --- | --- | --- | --- |
| Kerberos | Fits Active Directory accounts; delegation can be configured. | GSSAPI with tickets and a supporting server. | Requires DNS, SPNs, synchronized clocks, valid tickets, and AD policy. |
| NTLM | Can use local/domain accounts; should be deployed with verified HTTPS. | Not a normal SSH login mechanism. | Legacy mechanism and does not provide normal delegation. |
| Basic | Available in WinRM, but should only be used over HTTPS, typically for local accounts. | SSH password auth is a different mechanism. | Basic over HTTP does not provide equivalent password encryption and risks interception. |
| Certificate | X.509 on WinRM/PSRP, with separate account mapping requirements. | SSH key pair, distinct from WinRM X.509. | Do not confuse the HTTPS listener certificate with a user authentication certificate. |
| CredSSP | Supports forwarding credentials for double-hop in certain scenarios. | Not a standard SSH login mode. | Carries risk of exposing credentials to the intermediate host; use only when truly needed. |
| SSH key | SSH keys are not used to log into WinRM/PSRP. | Fits automated administration over SSH. | Requires protecting private keys, verifying host keys, and assessing double-hop. |

**HTTP WinRM and confidentiality:** With Kerberos/NTLM/CredSSP, message encryption can protect the payload even over HTTP, depending on the plugin and policy. However, Basic over HTTP has no equivalent protection. When designing a new management setup, HTTPS with a verified certificate is usually easier to govern. Do not enable `AllowUnencrypted` to work around configuration errors.

**Double-hop:** Ansible may log into Windows host A, yet a task on A needs to access an SMB share or SQL host B. An account in a network logon does not automatically have valid credentials to take that extra step. With SSH keys there is usually no delegation; WinRM NTLM does not solve it automatically either. You can evaluate permitted Kerberos/GSSAPI delegation or `become` with a specifically authorized account. Do not enable CredSSP or broad delegation without understanding the scope and risk.

## 11. One Test Playbook Shared Across All Three Connection Types

The benefit of placing connection variables in inventory is that **Windows playbooks can be shared** across multiple connection types. Create `playbooks/test_connection.yml`:

```yaml
---
- name: Check Windows connection and PowerShell version
  hosts: windows
  gather_facts: false

  tasks:
    - name: Ensure Windows module can execute
      ansible.windows.win_ping:

    - name: Read PowerShell version
      ansible.windows.win_powershell:
        script: |
          $PSVersionTable.PSVersion.ToString()
      register: ps_version
      changed_when: false

    - name: Report result containing only non-sensitive data
      ansible.builtin.debug:
        msg: >-
          Host {{ inventory_hostname }}:
          PowerShell={{ ps_version.output | first }},
          connection successful.
```

The `win_ping` task tests whether Ansible can execute Windows modules; it is **not an ICMP ping**. The `win_powershell` task is a read-only probe, so `changed_when: false` is set.

From the project directory:

```bash
# Preview scope before running.
ansible-playbook -i inventories/psrp.yml \
  playbooks/test_connection.yml --list-hosts

# PSRP with connection password entered interactively.
ansible-playbook -i inventories/psrp.yml \
  playbooks/test_connection.yml --ask-pass

# WinRM with local account over NTLM/HTTPS.
ansible-playbook -i inventories/winrm.yml \
  playbooks/test_connection.yml --ask-pass

# SSH key (private key path already configured).
ansible-playbook -i inventories/ssh.yml \
  playbooks/test_connection.yml
```

The `--ask-pass` option is used in examples where passwords are entered in the terminal. When an organization uses Kerberos tickets or a secret store, the credential delivery method may differ. `--syntax-check` confirms the playbook is valid, but does **not** guarantee listeners, certificates, passwords, or Windows permissions are correct; you must run real tasks on a canary host to verify connectivity.

Do not use `ansible.builtin.ping` to test Windows as on Linux; `ansible.windows.win_ping` is the appropriate module. POSIX modules such as `ansible.builtin.apt` do not magically run on Windows just by switching the plugin to SSH.

## 12. Key Inventory Variables and Their Differences

| Setting | PSRP | WinRM | SSH |
| --- | --- | --- | --- |
| Plugin | `ansible_connection: psrp` | `ansible_connection: winrm` | `ansible_connection: ssh` |
| Port | HTTP 5985, HTTPS 5986 | HTTP 5985, HTTPS 5986 | 22 |
| HTTPS/protocol | `ansible_psrp_protocol: https` | `ansible_winrm_scheme: https` | Uses SSH; no WinRM variables |
| Authentication | `ansible_psrp_auth: kerberos/ntlm/...` | `ansible_winrm_transport: kerberos/ntlm/...` | SSH key, SSH GSSAPI, or password |
| TLS validation | `ansible_psrp_cert_validation: validate` | `ansible_winrm_server_cert_validation: validate` | SSH host key/known_hosts |
| Custom CA | `ansible_psrp_ca_cert` | `ansible_winrm_ca_trust_path` | Does not apply the same mechanism |
| Timeout controls | `ansible_psrp_operation_timeout`, `ansible_psrp_read_timeout` | `ansible_winrm_operation_timeout_sec`, `ansible_winrm_read_timeout_sec` | SSH timeout variables |
| Shell | PowerShell Remoting | Windows over WinRM | **`ansible_shell_type: powershell`** or `cmd` |
| Controller Python dependency | `pypsrp` | `pywinrm` | OpenSSH client |
| Test module | `ansible.windows.win_ping` | `ansible.windows.win_ping` | `ansible.windows.win_ping` |

Do not tune timeouts by guesswork. Operation/read timeout pairs are related—read timeout generally needs to be larger than operation timeout; set values according to the documentation for the right plugin. When replacing `psrp` with `winrm`, **replace the variable names as well**, because neither plugin automatically understands all options of the other.

## 13. Passwords and Keys Must Be Managed Independently from Playbooks

In an automation system, `ansible_user` may be a shareable configuration account name, whereas `ansible_password`, SSH private keys, Kerberos keytabs, and privilege-escalation passwords must be tightly controlled.

Ansible Vault can store secret YAML files in encrypted form:

```yaml
# Illustrates content only while being edited inside the Vault editor:
vault_windows_password: "REPLACE_IN_PRIVATE_VAULT_EDITOR"
```

Inventory (or `group_vars`) references it:

```yaml
ansible_password: "{{ vault_windows_password }}"
```

When running, supply the vault password via `--vault-id` or a configured pipeline key source. Do not commit plaintext passwords or SSH private keys, do not pass secrets in CLI arguments that shell history may record, and do not enable `-vvvv` or `debug` output containing secret values on shared pipelines.

For SSH keys, the private key file stays on the **controller** in a protected location, while the public key is placed in the appropriate `authorized_keys` on Windows. SSH access does not equal administrator privilege; the Ansible account should only be granted permissions needed for its roles and playbooks.

## 14. When Connections Fail: Layer-by-Layer Diagnostics

| Error/symptom | Possible cause | Remediation path |
| --- | --- | --- |
| Port 5986 timeout or `UNREACHABLE` | Missing HTTPS listener, firewall block, wrong host/DNS. | Check `Get-Service WinRM`, `winrm enumerate winrm/config/Listener`, and TCP from controller. |
| `CERTIFICATE_VERIFY_FAILED` | Untrusted CA, wrong FQDN on cert, or expired cert. | Issue a valid CA/certificate and keep `validate`; do not disable server identity checks. |
| Kerberos SPN/realm errors | Using IP instead of hostname, wrong DNS/SPN, clock skew, or missing ticket. | Check FQDN, domain controller, time sync, and tickets with Kerberos tools. |
| `401 Unauthorized` or `Access denied` | Wrong password, locked account, UAC/network logon/WinRM endpoint policy. | Check user, Windows event logs, and actual account permissions. |
| `No module named winrm` or `pypsrp` | Missing dependency in the active Ansible environment. | Install `pywinrm`/`pypsrp` into the virtualenv/pipx running `ansible`. |
| PSRP not authenticating as configured | Used `ansible_winrm_transport` instead of `ansible_psrp_auth`. | Cross-check the variable table for the exact plugin. |
| SSH logs in but Windows modules fail | `ansible_shell_type` differs from `DefaultShell`, or unsupported OpenSSH version. | Read shell registry key, check `sshd`, and verify Ansible/Windows support matrix. |
| Valid SSH key but Windows rejects it | Wrong `authorized_keys` location/ACL, especially for Administrators members. | Check `sshd_config`, `C:\ProgramData\ssh\administrators_authorized_keys`, and NTFS permissions. |
| `win_ping` succeeds but SMB/DPAPI fails | Double-hop, network logon, or different service permissions. | Design least-privilege delegation or `become`; inspect task identity. |
| `ansible.builtin.ping` errors on Windows | Incompatible Linux/Python module used. | Use `ansible.windows.win_ping`. |
| Playbook works on canary but fails on other hosts | Inconsistent firewalls, proxies, OS builds, CAs, or shells. | Split inventory by connection characteristics; verify each group. |

For deep investigation, you can use `-vvv` or `-vvvv` on a canary, but protect logs because verbosity can expose connection metadata and sensitive values. Inspect the proper Windows Event Log/WinRM Operational log and `sshd` logs using methods approved by the administration team.

## 15. Migrating Connections in Batches

An environment already running `winrm` might want to move to `psrp` to evaluate performance or to SSH to unify administration. A reliable migration plan includes:

1. **Record baseline:** Ansible version, Windows/OpenSSH versions, controller libraries, authentication type, listeners, and representative playbooks.
2. **Create an isolated test inventory:** convert `ansible_winrm_*` variables properly to `ansible_psrp_*`, or prepare SSH keys/host keys and `ansible_shell_type`. Limit to a single canary host.
3. **Test connectivity and real tasks:** `win_ping`, PowerShell, file copy, services, registry, and network resource operations if applicable.
4. **Measure results:** compare runtime, timeout rate, permissions, and logging behavior; separate plugin bugs from certificate or AD errors.
5. **Roll out by group:** update inventory under review; if discrepancies appear, halt rollout and fall back to the verified connection method for unmigrated hosts.

Use explicit inventory groups to avoid conflicting connection variables:

```yaml
# Illustrative snippet: add authentication/certificate/port settings for real use.
all:
  children:
    windows_psrp:
      vars:
        ansible_connection: ansible.builtin.psrp
        ansible_psrp_protocol: https
      hosts:
        win-ad-01.example.test: {}
    windows_ssh:
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_shell_type: powershell
      hosts:
        win-ssh-01.example.test: {}
```

Do not place the same host in two groups with conflicting `ansible_connection` values without tightly controlling inventory precedence/merging. Having multiple hosts share the same Windows playbook while using different connection plugins is completely normal, provided each host receives the right variables.

## 16. Exercises and Self-Check Questions

**Exercise A — Verify support.** Record `ansible --version`, the OS version, and the OpenSSH version on a lab Windows Server. Determine whether SSH falls within official support scope. Explain why OpenSSH being available on Server 2019 is not enough to default to SSH.

**Exercise B — WinRM/PSRP against the same host.** Using an HTTPS listener and a CA-trusted certificate on a lab host, create `winrm` and `psrp` inventories following the examples, with the same account and test playbook. Record timings and any errors; do not automatically conclude one plugin is always faster than the other.

**Exercise C — Windows SSH shell.** On a supported host, read `DefaultShell`. Declare the exact `ansible_shell_type` and run `win_ping`. In the lab, temporarily change the shell variable to a mismatched value to observe the error, then restore the correct setting.

**Exercise D — Permissions and double-hop.** Describe a scenario where a playbook must read an SMB share on a third machine. Analyze why SSH keys and WinRM NTLM can connect successfully yet still lack credentials for SMB. Propose a least-privilege design without enabling unconditional delegation.

**Exercise E — Encrypt connection passwords.** Create an Ansible Vault file containing a simulated password, reference it from inventory, and test `win_ping` with the Vault key. Verify that Git contains no plaintext version or private key file.

Self-assessment questions:

1. Why can `psrp` and `winrm` share port 5986 without being the same connection plugin?
2. What minimum conditions must be met to claim SSH on Windows is officially supported by Ansible?
3. Does the `ansible_shell_type` value depend on whether Windows has PowerShell installed, or on OpenSSH's `DefaultShell`?
4. What conditions besides the password determine whether Kerberos works?
5. Why should TLS errors not be resolved with `cert_validation: ignore` in production?
6. Why can `win_ping` succeed while a task accessing SMB/DPAPI still fails?
7. When switching from WinRM to PSRP, which inventory variables must be changed?

## 17. References

- [Ansible — Managing Windows hosts](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html): introduces host scope and the three connection plugins.
- [Ansible — Windows Remote Management](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_winrm.html): listeners, authentication, HTTPS, and WinRM limitations.
- [Ansible — Windows SSH](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_ssh.html): official support starting in Ansible 2.18, OpenSSH version requirements, and shell configuration.
- [Ansible — `ansible.builtin.psrp` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/psrp_connection.html): PSRP options and dependencies.
- [Ansible — `ansible.builtin.winrm` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/winrm_connection.html): WinRM configuration and `ansible_winrm_*` variables.
- [Ansible — `ansible.builtin.ssh` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html): SSH options.
- [Ansible — `ansible.windows.win_ping`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_ping_module.html): testing module execution on Windows hosts.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): encrypting authentication credentials.

**Key takeaway:** Choose your Windows connection based on **supported versions, existing management infrastructure, authentication, and operational requirements**. PSRP and WinRM share the WSMan foundation but have distinct plugins and variables; SSH requires compatible Windows/OpenSSH and Ansible versions for official support, plus setting `ansible_shell_type` to match the real shell. A clear inventory and a `win_ping` test on a canary enable safe rollout of roles and playbooks across many machines.
