# Preparing PowerShell, Connectivity, and Authentication Mechanisms

> **Chapter:** Windows  
> **Module scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — mastering infrastructure configuration automation with Ansible through inventories, connections, playbooks, modules, and Jinja2 variables; combining roles, collections, Ansible Vault, change previews, and consistent multi-host operations.

## 1. Why Does Windows Require Separate Preparation?

Before Ansible can install Windows Server features, create directories, edit the Registry, or manage Windows Services, the controller must be able to **connect, authenticate, and execute tasks on the Windows machine**. Unlike Linux systems that typically use SSH, Windows systems are commonly managed remotely using **Windows Remote Management (WinRM)** and **PowerShell**.

An `ansible.windows.win_ping` command succeeds only when all dependent layers align properly:

1. The controller has Ansible, the `ansible.windows` collection, and connection support libraries.
2. The inventory points to the correct hostname/FQDN, port, and connection plugin.
3. The WinRM service/listener on the Windows host is running, and the firewall permits the source address.
4. A valid TLS certificate is in place if connecting over HTTPS.
5. Windows authenticates the declared identity via NTLM, Kerberos, or another permitted method.
6. The account has permission to use the remoting endpoint and run PowerShell modules.

This lesson focuses on **preparing PowerShell, connectivity, and authentication mechanisms**. We will build a verifiable lab configuration and then analyze scenarios that arise in production. This lesson does not yet modify application configuration on Windows.

### Learning outcomes

After this lesson, you will be able to:

- Distinguish PowerShell, WinRM, PSRP, SSH, and the corresponding Ansible plugins/modules.
- Inspect PowerShell and WinRM on Windows, and prepare an HTTPS listener and firewall scope.
- Choose NTLM or Kerberos on solid grounds, and understand the limits of Basic, CredSSP, and certificate authentication.
- Configure inventories, secrets with Ansible Vault, and the `ansible.windows` collection on the controller.
- Verify `win_ping` and read-only PowerShell tasks without altering machine configuration.
- Classify network, TLS, authentication, authorization, and runtime errors without making sweeping security relaxations.
- Establish a verification workflow before deploying across multiple Windows hosts.

## 2. Layers in Ansible Architecture for Managing Windows

~~~mermaid
flowchart LR
    A["Ansible controller (Linux)\nansible-core + ansible.windows"] --> B["Connection plugin\nwinrm / psrp / ssh"]
    B -->|"HTTPS, typically TCP 5986"| C["WinRM listener on Windows"]
    C --> D["NTLM / Kerberos authentication"]
    D --> E["PowerShell executes Windows modules"]
    E --> F["Services, files, Registry, features"]
    G["Inventory + Vault"] --> A
~~~

In this lesson's primary model, a Linux controller runs Ansible, opens a connection to the Windows machine over WinRM HTTPS, and executes Windows modules. The inventory holds the host list and connection parameters; Ansible Vault protects sensitive data at rest.

| Component | Responsibility | Example |
|---|---|---|
| Inventory | Selects hosts, connection, user, port | `hosts.yml` and `group_vars/windows` |
| Connection plugin | Establishes session from controller to target | `ansible_connection: winrm` |
| Authentication | Proves the Windows account identity | NTLM, Kerberos |
| PowerShell | Executes most Windows modules | Windows PowerShell 5.1 on modern Windows Server |
| Collection | Supplies Windows modules for playbooks | `ansible.windows.win_ping` |
| Ansible Vault | Encrypts data such as passwords in the repository | `vault_windows_password` |

**Distinguishing three commonly confused mechanisms:** authentication determines who you are; authorization decides what you are allowed to do; transport encryption (TLS) protects the connection and helps verify the server's identity. Enabling HTTPS does not automatically grant Administrator rights, and entering the right password does not fix a TLS certificate error.

### 2.1. WinRM, PSRP, and SSH

| Option | Connection plugin | Key requirements | When to consider |
|---|---|---|---|
| **WinRM** | `winrm` | Windows WinRM service/listener; `pywinrm` on controller | Common choice when managing Windows from Ansible |
| **PSRP** | `psrp` | PowerShell Remoting; typically uses `pypsrp` | When you want a connection plugin based on the PowerShell Remoting Protocol |
| **SSH** | `ssh` | OpenSSH Server on Windows; compatible shell | Infrastructure already standardized on Windows access over SSH |

**WinRM** implements WS-Management for remote administration. **PSRP** is the PowerShell Remoting protocol that can run over WinRM infrastructure; the two connection plugins have their own configuration variables and dependencies. **SSH** is a separate option that does not use the WinRM 5986 listener. Do not mix approaches just to bypass an undiagnosed error.

Common ports:

- `5985/TCP`: WinRM HTTP.
- `5986/TCP`: WinRM HTTPS.
- `22/TCP`: SSH.

These are common defaults and may be changed according to network policy. Using port 5986 does not by itself guarantee TLS is verified or the account has access rights.

## 3. Preparing PowerShell on Windows

### 3.1. Checking version and execution environment

Modern Windows Server releases usually include **Windows PowerShell 5.1**. A machine may also have **PowerShell 7** (`pwsh.exe`) installed alongside it; these two environments are not identical. Installing PowerShell 7 does not imply that all Ansible WinRM sessions automatically switch to PowerShell 7.

On the Windows lab machine, open **Windows PowerShell as Administrator** and run read-only commands:

~~~powershell
# PowerShell information currently in use
$PSVersionTable
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
(Get-Process -Id $PID).Path

# Windows operating system
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber

# WinRM service and existing listeners
Get-Service WinRM
Get-ChildItem WSMan:\localhost\Listener
~~~

Inspect service status further:

~~~powershell
Get-Service WinRM | Format-List Name, Status, StartType
~~~

If WinRM is not running or lacks an appropriate listener, run the modifying configuration steps in the next section only after confirming your environment's policy. A machine may be governed by Group Policy, centralized configuration, or security controls such as AppLocker/WDAC.

Minimum supported PowerShell and Windows versions depend on the **specific `ansible-core` and `ansible.windows` collection versions**. Lock and test the version set before production rollout; a valid `$PSVersionTable` value alone does not prove every module in the collection will work.

### 3.2. Execution Policy

Use a read-only command:

~~~powershell
Get-ExecutionPolicy -List
~~~

Execution Policy controls certain conditions for running PowerShell scripts; it is **not a security boundary replacing Windows permissions or application execution policies**. Do not set `Unrestricted` machine-wide just to resolve an Ansible error. Read the actual error and determine whether it relates to PowerShell, WinRM, Group Policy, AppLocker, or WDAC.

### 3.3. Remote management account permissions

The Windows account Ansible uses to open a session can be a domain service account or a local account. It must have permission to use the remoting endpoint; operations such as managing Windows Services, installing Windows Features, or modifying the Registry usually require privileges higher than a standard user.

Map permissions by task before granting Administrator:

| Requirement | Permission to consider | Notes |
|---|---|---|
| Connect and run read-only info commands | Permission to use PowerShell Remoting endpoint | Success here does not prove administrative privileges |
| Manage Windows Services | Permission to manage the relevant service | May require Administrator or delegated ACLs |
| Install Windows Features | OS administrative privileges | Runs on supported Windows Server |
| Write to an application-specific folder | ACL on the target directory | Can be granted narrower permissions than machine admin |
| Access a network share from target host | Identity and permissions on the second machine | May encounter the double-hop issue |

**UAC remote restrictions** can cause a local account to authenticate yet receive a filtered token when accessing remotely. Analyze UAC/token policies and task needs; do not disable UAC or grant broad permissions arbitrarily. When privilege escalation is needed on Windows, `runas` in Ansible differs from `sudo` on Linux.

## 4. Configuring WinRM over HTTPS

Make changes only on a lab host or an authorized host, using administrative privileges and following organizational policy. In Active Directory, configuring WinRM, certificates, and firewalls may be managed via GPO.

### 4.1. Initializing remoting when not yet configured

In an Administrator Windows PowerShell session:

~~~powershell
# Enable remoting in the lab when permitted
Enable-PSRemoting -Force

# Re-check service and listeners
Get-Service WinRM
Get-ChildItem WSMan:\localhost\Listener
~~~

`Enable-PSRemoting` may create or update an **HTTP listener**, the service, and firewall rules depending on the Windows version, network profile, and GPO. **This command does not fully configure production WinRM HTTPS.** Do not disable the entire firewall if a Public profile or GPO restricts changes.

### 4.2. Preparing the server certificate

For WinRM HTTPS, use a certificate issued by a CA trusted by the controller, with:

- A DNS name in the Subject Alternative Name (SAN) matching the connection FQDN.
- A usable private key on the Windows machine.
- Usage appropriate for **Server Authentication**.
- Valid expiration, CA chain, and renewal plan.

Inspect certificates in the computer store:

~~~powershell
Get-ChildItem Cert:\LocalMachine\My |
  Select-Object Subject, Thumbprint, NotAfter, HasPrivateKey
~~~

If the system does not yet have an HTTPS listener, an administrator can bind a verified certificate to a new listener. Example **for an authorized lab only**:

~~~powershell
# Replace placeholder with the approved certificate thumbprint
$thumbprint = "<APPROVED_CERTIFICATE_THUMBPRINT>"

# Run only when no HTTPS listener exists and PKI/hostname are correct
New-Item -Path WSMan:\localhost\Listener -Transport HTTPS -Address * -CertificateThumbprint $thumbprint

# Verify the listener is attached
Get-ChildItem WSMan:\localhost\Listener
~~~

Do not repeatedly run listener creation commands on machines where listeners are already managed by GPO. In production, deploy PKI and bindings through centralized configuration processes. If a certificate is replaced, re-check the listener after renewal; having a new certificate in the store does not guarantee WinRM is using it.

**Do not treat `ansible_winrm_server_cert_validation: ignore` as a standard configuration.** If the controller reports a certificate error, check the FQDN, CA trust, chain, and certificate binding. Disabling validation prevents the controller from verifying the server's identity as intended.

### 4.3. Source-restricted firewall

The controller needs to reach TCP 5986. Example creating an inbound rule only for the controller IP in the lab:

~~~powershell
New-NetFirewallRule -DisplayName "WinRM HTTPS for Ansible Controller" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5986 -RemoteAddress 10.20.0.10
~~~

The IP above is only an example. **A narrow rule does not override existing broad rules**; inspect the entire Windows Firewall policy, network firewalls, and GPOs. Never expose the WinRM listener to the Internet.

Check port and listener on the host:

~~~powershell
Get-NetTCPConnection -LocalPort 5986 -State Listen
Get-ChildItem WSMan:\localhost\Listener
~~~

From a Windows management workstation with network access to the host:

~~~powershell
Test-NetConnection -ComputerName win-app-01.example.net -Port 5986
Test-WSMan -ComputerName win-app-01.example.net -UseSSL
~~~

`Test-NetConnection` mainly verifies TCP; `Test-WSMan` probes WS-Management. Neither proves the Ansible user authenticates or has permission to run modules. Testing directly from the actual controller is more meaningful than testing from a machine on a different network.

## 5. Preparing the Controller and Connection Libraries

Examples use a managed Linux/WSL controller with Ansible installed in an appropriate Python environment.

### 5.1. Ansible and the Windows collection

~~~bash
ansible --version
ansible-galaxy collection list

# Collection providing win_ping, win_file, win_service, etc.
ansible-galaxy collection install ansible.windows
~~~

`ansible-core` and `ansible.windows` are versioned independently. In real projects, pin tested versions in dependency configuration, such as `requirements.yml`:

~~~yaml
---
collections:
  - name: ansible.windows
    # Specify a concrete version tested in production.
~~~

Pinning versions ensures CI and team members' environments use the same APIs. Do not blindly pull the latest release without checking the compatibility matrix against your controller and Windows versions.

### 5.2. Libraries for the connection plugin

With `ansible_connection: winrm`, the controller needs `pywinrm` installed in the **same Python environment** that Ansible actually runs in:

~~~bash
python3 -m pip install pywinrm
~~~

For Kerberos authentication, additional Kerberos dependencies may be required:

~~~bash
python3 -m pip install 'pywinrm[kerberos]'
~~~

Depending on the OS, Kerberos client packages, realm, DNS, and KDC configuration must also be prepared. Do not install these Python dependencies onto the Windows managed node just because the controller uses WinRM.

If using `ansible_connection: psrp`, you need the corresponding library—typically `pypsrp`—instead of assuming `pywinrm` covers all connection plugins.

### 5.3. Infrastructure checks before logging in

From the controller or a test machine in the same network zone:

- Hostname/FQDN resolves accurately and matches the certificate.
- The controller can reach port 5986.
- The CA signing the server certificate is trusted by the controller.
- Clocks on the controller, domain controller, and Windows host are synchronized, especially for Kerberos.
- No proxy, NAT, or firewall rule breaks the connection path.

**An open TCP port does not mean authentication succeeds.** You must still verify TLS and Ansible module execution.

## 6. Choosing NTLM, Kerberos, and Other Authentication Methods

| Method | Typical suitable scenario | What to control |
|---|---|---|
| **Kerberos** | Active Directory with DNS/SPN, KDC, and synced clocks | Tickets, realm, SPN, endpoint permissions, delegation only when truly needed |
| **NTLM** | Local/domain accounts in networks permitting NTLM, when Kerberos is unavailable | NTLM policy, HTTPS, user permissions, no reliance on double-hop |
| **CredSSP** | Reviewed requirement to delegate credentials through an intermediate host | Credentials are delegated to the target host; requires high trust and least privilege |
| **Basic** | Tightly governed exceptional cases | Never use over unencrypted HTTP; prefer stronger methods |
| **Certificate authentication** | Environments mapping client certificates to Windows accounts | Do not confuse client certificate authentication with the TLS server certificate |

**Recommendation for lab exercises:** NTLM over WinRM HTTPS with a verified certificate and a least-privilege account. For domain environments with standardized Kerberos, prefer Kerberos per organizational policy.

### 6.1. NTLM over HTTPS

Windows group configuration in Ansible:

~~~yaml
# inventory/group_vars/windows/connection.yml
---
ansible_connection: winrm
ansible_port: 5986
ansible_winrm_scheme: https
ansible_winrm_transport: ntlm
ansible_winrm_server_cert_validation: validate

# Use YAML single quotes for domain\user to preserve the backslash
ansible_user: 'EXAMPLE\svc_ansible'

# Real data resides in a protected secret source
ansible_password: "{{ vault_windows_password }}"
~~~

The account `EXAMPLE\svc_ansible` and domain name are examples. The Windows host must allow NTLM and the account must be authorized to access WinRM. Do not store the Windows password in plaintext inside `connection.yml`.

When using a local account, the username format may be `HOSTNAME\svc_ansible` or `.\svc_ansible` depending on context and authentication method; test in your actual environment and watch for UAC remote filtering.

### 6.2. Kerberos in Active Directory

With domain accounts and Kerberos infrastructure ready, the connection group variables can change to:

~~~yaml
---
ansible_connection: winrm
ansible_port: 5986
ansible_winrm_scheme: https
ansible_winrm_transport: kerberos
ansible_winrm_server_cert_validation: validate
ansible_user: "svc_ansible@EXAMPLE.NET"
~~~

The controller needs a valid Kerberos ticket or authentication source. If your organization manages tickets manually, you can check:

~~~bash
kinit svc_ansible@EXAMPLE.NET
klist
~~~

`kinit` acquires a ticket per Kerberos client configuration; `klist` lists tickets. Conditions for Kerberos to function include: accurate DNS and FQDN, appropriate Service Principal Name (SPN), reachable realm/KDC, synchronized clocks, and an account permitted by Windows. Depending on plugin configuration, the controller may manage tickets automatically or use an existing ticket; avoid mixing the two mechanisms without control.

**Kerberos does not automatically enable all access to a third machine.** If a task on Windows needs to read a network share using the user's identity, *double hop* can occur. Design specific delegation/identity handling or change the artifact delivery flow.

### 6.3. CredSSP, Basic, and sensitive options

CredSSP can forward credentials to the target Windows machine for certain tasks needing delegation. That increases risk if the target host is compromised. Consider CredSSP only after evaluating alternatives and meeting trust, least-privilege, and network-scope requirements.

Basic authentication is not a default solution, especially over unencrypted HTTP. Do not enable `AllowUnencrypted` or disable TLS validation just to "get past" a 401/TLS error. Identify the exact failing layer: credentials, account policy, TLS channel, SPN, or remote management permissions.

## 7. Complete Practice: Inventory, Vault, and PowerShell

### 7.1. Project structure

~~~text
windows-automation/
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       └── windows/
│           ├── connection.yml
│           └── vault.yml       # Entire file encrypted with Ansible Vault
└── playbooks/
    └── verify-windows.yml
~~~

Inventory:

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    windows:
      hosts:
        win-app-01.example.net:
        win-app-02.example.net:
~~~

Ansible uses the inventory name as the target host if `ansible_host` is not set separately. When `ansible_host` must be declared, choose the FQDN validated by the WinRM HTTPS certificate; using an IP can cause a hostname mismatch if the certificate only contains DNS names.

`connection.yml` uses the NTLM HTTPS sample from Section 6.1. `vault.yml` when decrypted has a structure similar to:

~~~yaml
# Illustrative schema only; DO NOT commit plaintext
vault_windows_password: "<PLACEHOLDER_ONLY>"
~~~

Create the Vault file from a secure editor on the controller, enter the real Windows password in the file body, and save the **encrypted** version:

~~~bash
ansible-vault create inventory/group_vars/windows/vault.yml
~~~

This command asks for the **Ansible Vault** password to encrypt `vault.yml`; the YAML content holds the **Windows account** password. These are two different secrets with separate lifecycles and authorization policies. For larger systems, a secret manager/Automation Controller can inject credentials at runtime instead of storing Windows login credentials in the repository.

Do not enable debug output that prints passwords, do not pass credentials in shell arguments, and do not store plaintext in Git or CI logs. Even the editor workflow requires a secure workstation and secure temporary file storage.

### 7.2. Check the inventory and run `win_ping`

~~~bash
# From the windows-automation/ directory
ansible-inventory -i inventory/hosts.yml --graph

# Enter the Vault password at the prompt to read vault.yml
ansible -i inventory/hosts.yml \
  windows \
  -m ansible.windows.win_ping \
  --ask-vault-pass
~~~

When the connection succeeds, output looks like:

~~~text
win-app-01.example.net | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
~~~

**`win_ping` does not send ICMP packets.** It verifies that Ansible can establish a connection, authenticate, execute a Windows module, and receive the result. If the machine answers ICMP but `win_ping` fails, check WinRM, TLS, account, permissions, and PowerShell.

### 7.3. Verification playbook that does not alter configuration

~~~yaml
# playbooks/verify-windows.yml
---
- name: Verify PowerShell and identity on Windows hosts
  hosts: windows
  gather_facts: false

  tasks:
    - name: Verify Ansible can run a Windows module
      ansible.windows.win_ping:

    - name: Read PowerShell version
      ansible.windows.win_shell: |
        $PSVersionTable.PSVersion.ToString()
      register: windows_ps_version
      changed_when: false

    - name: Read process identity
      ansible.windows.win_command: whoami
      register: windows_identity
      changed_when: false

    - name: Display non-sensitive results
      ansible.builtin.debug:
        msg:
          - "PowerShell: {{ windows_ps_version.stdout | trim }}"
          - "Windows identity: {{ windows_identity.stdout | trim }}"
~~~

Run against a single canary host:

~~~bash
ansible-playbook -i inventory/hosts.yml \
  playbooks/verify-windows.yml \
  --limit win-app-01.example.net \
  --ask-vault-pass
~~~

`changed_when: false` indicates the two read-only commands do not modify desired state. `ansible.builtin.debug` displays the version and user, not the password. `gather_facts: false` keeps this test focused on connection and PowerShell; real management playbooks can enable `gather_facts: true` and use the corresponding Windows modules.

A successful connection **does not prove** the user has permission to install Windows Features or modify services. That must be tested via purposeful tasks on a canary host with approved permissions.

## 8. Two Other Options: PSRP and SSH

### 8.1. PSRP

If using `psrp`, the controller needs `pypsrp` and plugin-specific configuration:

~~~yaml
---
ansible_connection: psrp
ansible_psrp_protocol: https
ansible_psrp_port: 5986
ansible_psrp_auth: negotiate
ansible_user: 'EXAMPLE\svc_ansible'
ansible_password: "{{ vault_windows_password }}"
~~~

`negotiate` allows selecting an appropriate method based on environment configuration. When using it, verify the exact certificate validation and auth transport variable names in the documentation for your plugin version. Do not convert all `ansible_winrm_*` variables to `ansible_psrp_*` simply by swapping prefixes, as not every variable maps one-to-one.

### 8.2. SSH to Windows

Windows machines with OpenSSH Server and a compatible default shell can use:

~~~yaml
---
ansible_connection: ssh
ansible_port: 22
ansible_shell_type: powershell
ansible_user: "svc_ansible"
~~~

You must configure the SSH service, host-key verification, account permissions, PowerShell environment, and verify Ansible version compatibility. The SSH path does not use the WinRM 5986 listener, so firewall rules and authentication setup differ from WinRM.

### 8.3. Double hop

Suppose Ansible logs into `win-app-01` successfully, and then a task tries to access `\\fileserver\releases` using the current credentials. The second machine may reject access because credentials are not delegated across the next hop.

Before enabling CredSSP or broad delegation, consider alternatives such as pushing the artifact from the controller to the target, using an authorized repository/package endpoint with an application identity, or scoped Kerberos delegation if permitted by policy. Authenticating successfully on the first hop does not guarantee access to resources on the second hop.

## 9. Layer-by-Layer Error Diagnostics

| Symptom | Possible cause | Priority check |
|---|---|---|
| `UNREACHABLE` or timeout | DNS, routing, firewall, WinRM service/listener | Check FQDN, TCP 5986, service, and listener |
| No HTTPS listener visible | Cert/binding not configured or overwritten by GPO | Check `WSMan:\localhost\Listener` and centralized configuration |
| TLS certificate verification failed | Wrong FQDN, expired, untrusted CA, missing chain | Check SAN, thumbprint, CA store, and listener cert |
| HTTP 401 / login failed | Wrong password/user/domain or auth blocked by policy | Check account, NTLM/Kerberos policy, and Vault source |
| Kerberos SPN/realm error | DNS, SPN, KDC, or clock skew | Check FQDN, realm, `klist` ticket, time sync |
| Connects but `Access is denied` | Endpoint permission, UAC, ACL, or insufficient token | Check user permissions and the specific task |
| `couldn't resolve module/action` for `win_ping` | `ansible.windows` collection missing or wrong path | `ansible-galaxy collection list`, module FQCN |
| Python fails to import `winrm` | Missing dependency on controller | `ansible --version`, Python environment, `pywinrm` |
| PowerShell script fails | Runtime/edition, policy, syntax, or environment | Check `$PSVersionTable` and task error message |
| Connects but cannot read network share | Double hop or missing ACL on second machine | Identify actual identity and artifact distribution method |
| CI passes but developer machine fails | Different versions, CA trust, inventory, DNS, secrets | Compare each controller configuration layer |

An effective diagnostic workflow:

~~~mermaid
flowchart TD
  A["DNS and port reachable?"] -->|No| N["Fix DNS/firewall/network"]
  A -->|Yes| B["TLS verified?"]
  B -->|No| C["Fix cert/SAN/CA trust"]
  B -->|Yes| D["WinRM accepts authentication?"]
  D -->|No| E["Check user, NTLM/Kerberos, Vault"]
  D -->|Yes| F["PowerShell and endpoint have enough permissions?"]
  F -->|No| G["Check policy/UAC/authorization"]
  F -->|Yes| H["ansible.windows.win_ping returns pong"]
  H --> I["Test read-only tasks on canary"]
~~~

Working layer by layer avoids enabling Basic auth, disabling TLS verification, or granting Administrator rights when the true cause is just a wrong hostname or missing `pywinrm`.

### 9.1. Testing changes before running broadly

After read-only checks pass, the actual configuration playbook can be tested on a canary host:

~~~bash
# Illustrative playbook name for the subsequent configuration step
ansible-playbook -i inventory/hosts.yml \
  playbooks/configure-windows.yml \
  --check --diff \
  --limit win-app-01.example.net \
  --ask-vault-pass
~~~

`configure-windows.yml` is an **illustrative file not yet created in this lesson**. `--check` only simulates modules that support it; `--diff` may display sensitive data in diff output. Therefore ensure tasks handling secrets are protected with `no_log` and proper logging policies. Once verified in the lab, deploy using `--limit` or `serial` to control multi-host scope.

## 10. Multi-Host Rollout Checklist

| Item | Pass criteria |
|---|---|
| Inventory | Windows group and hostnames/FQDNs are accurate |
| Runtime | Windows PowerShell compatible with `ansible-core`/collection |
| WinRM | Service, HTTPS listener, and certificate binding are correct |
| Network | Only controller/bastion permitted to required ports |
| TLS | Server cert is valid, SAN matches name, CA is trusted |
| Authentication | NTLM/Kerberos allowed by policy; user and password/ticket valid |
| Authorization | Account has sufficient task permissions; avoid broad Administrator grants |
| Controller | `ansible.windows` and `pywinrm`/`pypsrp` in the right environment |
| Secrets | Windows passwords do not appear in plaintext in Git/logs |
| Testing | `win_ping` and read-only PowerShell tasks pass on canary |
| Rollout | Review, monitoring, and batched host limits are in place |

## 11. Practice Exercises

**Scenario:** A DevOps team needs to manage two Windows Servers `win-app-01.example.net` and `win-app-02.example.net` in the `EXAMPLE.NET` domain. The Ansible controller runs Linux; network policy requires WinRM HTTPS with certificates issued by an internal CA.

### Tasks to complete

1. Inspect PowerShell edition/version, WinRM service, listeners, and certificate status on the lab host using read-only PowerShell commands.
2. List the FQDNs of both machines and explain why using an IP absent from the SAN can cause TLS verification to fail.
3. Define firewall scope allowing only the controller to reach 5986; compare `Test-NetConnection` output with `win_ping`.
4. Write an inventory with a `windows` group, configuring `winrm` over HTTPS and certificate validation.
5. Separate the NTLM account from the password protected by Ansible Vault; do not commit plaintext.
6. Install the `ansible.windows` collection and `pywinrm` on the controller, then run `ansible.windows.win_ping` against **one** host.
7. Use `win_shell` to inspect PowerShell version and `win_command` to inspect `whoami`, marking read-only tasks with `changed_when: false`.
8. If switching to Kerberos, state what DNS, SPN, KDC, time sync, and ticket source conditions must change.
9. Simulate a certificate verification failure and describe how to diagnose it; do not use `ignore` to hide the error.
10. If files must be read from `\\fileserver\releases`, explain double hop and propose a safer artifact deployment approach.
11. State what additional checks are needed before running a service-installation playbook across both machines.

**Self-assessment criteria:** You can distinguish connectivity, authentication, and authorization; configure WinRM HTTPS with verified TLS; protect passwords; run `win_ping` and read-only PowerShell; identify the right diagnostic point on failure; and test on a canary before expanding.

## 12. Key Takeaways

Managing Windows with Ansible starts with **compatible PowerShell, an appropriate WinRM/PSRP or SSH channel, valid TLS certificates, proper authentication, and task-scoped permissions**. The FQCN `ansible.windows.win_ping` verifies in practice that the controller can run a module on Windows; it is not simply an ICMP ping and does not prove the account has administrative rights over all resources.

When integrating inventories, Jinja2 variables, Ansible Vault, roles, collections, and properly scoped `--check --diff` verification, a DevOps team can apply the same management workflow consistently across many Windows hosts. Keep secrets in controlled sources, fix DNS/TLS/authentication issues directly, and verify on a canary before broad execution.
