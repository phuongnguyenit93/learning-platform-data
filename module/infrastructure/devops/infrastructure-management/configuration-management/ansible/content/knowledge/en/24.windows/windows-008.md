# Protecting Authentication Credentials and Diagnosing Double-Hop Authentication Limits on Windows with Ansible

When Ansible configures Windows, **connecting successfully to a Windows host does not mean processes on that host are allowed to use the same identity to access a third machine**. For example, the control node logs into `WINAPP01` over WinRM, yet a task installing from `\\files01.corp.example\packages` reports *Access is denied*. This error may involve **double-hop authentication**, rather than a wrong password or a missing share.

On the other hand, careless fixes—enabling credential forwarding everywhere, storing `ansible_password` in plaintext, or disabling WinRM certificate verification—increase the risk of credential exposure. This lesson shows how to **protect credentials, accurately identify remote logon boundaries, and diagnose hop by hop** before deciding whether to use Kerberos delegation, CredSSP, `become`, or a deployment design that avoids forwarding identity.

This lesson belongs to the **Windows** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Knowledge of inventories, connections, playbooks, modules, Jinja2 variables, roles, collections, and Ansible Vault is applied to manage multiple Windows hosts consistently while verifying changes and controlling access rights.

## 1. Learning Objectives

After this lesson, you will be able to:

- Recognize the difference between authenticating to Windows over WinRM/PSRP/SSH and authenticating onward to SMB/SQL/HTTP on a third machine.
- Understand *logon sessions*, *access tokens*, Kerberos tickets, and why NTLM typically hits double-hop limits.
- Compare Basic, NTLM, Kerberos, CredSSP, and each connection type's delegation capabilities.
- Organize `ansible_user`, `ansible_password`, and `ansible_become_password` in inventories and Vault without committing plaintext secrets.
- Choose WinRM over HTTPS with verified certificates, or configure message encryption per system policy.
- Execute diagnostic steps for DNS, ports, Kerberos/SPNs, accounts, SMB/NTFS permissions, and the second hop.
- Evaluate alternatives that reduce delegation needs, controlled Kerberos delegation, `runas` via `become`, and CredSSP.
- Establish safe logging practices, `no_log`, access controls, and secure credential incident handling.

## 2. What Is Double-Hop?

Suppose a system has three components:

~~~text
[Linux/CI Control node]  --(hop 1: WinRM, Kerberos/NTLM)-->  [WINAPP01]
                                                               |
                                                               | (hop 2: SMB)
                                                               v
                                                        [FILE01: \\FILE01\packages]
~~~

- **Hop 1:** Ansible authenticates from the control node to `WINAPP01`. If the account is accepted and WinRM permits logon, modules can execute on this Windows host.
- **Hop 2:** A module on `WINAPP01` needs to read `\\FILE01\packages\app.msi`. `FILE01` requires an identity authorized to read the network resource.
- **The problem:** The identity or authentication proof used in hop 1 may not be permitted or capable of being forwarded to perform hop 2.

Typical symptom: tasks operating on local files on `WINAPP01` work, whereas accessing a UNC share fails even though the same account can open the share when logged in interactively via Remote Desktop.

~~~mermaid
flowchart LR
    A["Ansible control node"] -->|"Hop 1: WinRM/PSRP"| B["WINAPP01<br/>Remote logon"]
    B -->|"Hop 2: SMB/HTTP/SQL"| C["FILE01 / internal service"]
    B -. "No delegated credentials?" .-> D["Access denied<br/>or re-authentication fails"]
    A -->|"Alternative:<br/>transfer artifact directly"| B
~~~

**Distinction to keep clear:** A double-hop error is a question of *whether the identity can be used on the next hop*. It differs from port 5986 being blocked, Kerberos failing to get a ticket on hop 1, or the file share ACL denying read access to the account even after successful authentication.

## 3. How Does Windows Manage Remote Logon Sessions?

When connecting remotely, Windows creates a **logon session** and an **access token** for the authenticated identity. The token governs local process privileges. However, having a local token does not imply holding a password or forwardable Kerberos ticket usable to prove identity to another machine.

Key concepts:

| Concept | Meaning in Ansible |
|---|---|
| **Remote/network logon** | Control session created by WinRM/SSH; may restrict interactivity, DPAPI access, and outbound network credential use |
| **Access token** | Represents identity/groups/privileges inside a Windows process; can have local rights yet lack credentials to authenticate to another host |
| **Kerberos TGT** | Ticket used to request service tickets; *forwardable* capability and AD policy govern delegation |
| **Service ticket / SPN** | Kerberos authenticates to a specific service, such as `HTTP/winapp01.corp.example` or `cifs/files01.corp.example` |
| **Credential delegation** | Grants an intermediate host the ability to use an appropriate identity when connecting to a downstream service |
| **UAC and local accounts** | Can filter tokens of local admin accounts during remote access; should not be confused with double-hop |

**A user who is a local Administrator on `WINAPP01` can still be denied on `FILE01`.** Administrative rights on the second machine do not grant permissions on an SMB share or filesystem of the third machine.

### When is it not double-hop?

If `ansible.windows.win_ping` cannot run yet, the error likely occurs **before** the second hop: DNS, WinRM listener, firewall, TLS, Kerberos, password, or logon rights. If only one UNC path is denied while other UNC paths work, inspect **share and NTFS ACLs, SMB configuration, or the resource name** before altering delegation settings.

## 4. Comparing WinRM/PSRP Authentication Mechanisms

Ansible uses the `winrm` or `psrp` connection plugin to run on Windows over WinRM. SSH can be used on supported Windows versions, though logon and delegation behavior must be examined separately.

| Mechanism | Typical identity | Second-hop delegation? | Usage guidance |
|---|---|---|---|
| **Basic** | Local account | No | Consider only over valid HTTPS; Basic itself does not encrypt passwords |
| **NTLM** | Local or domain account | **No** | Fits simple connections but does not solve double-hop; prefer HTTPS |
| **Kerberos** | AD/domain account | **Yes, if configured** | Usually preferred in domains; requires valid delegation and Kerberos setup |
| **CredSSP** | Local or domain account | **Yes** | Use only with genuinely trusted hosts and clear justification; credentials are forwarded to intermediate host |
| **Certificate** | Mapped to local account | No | Reduces password need on hop 1 but does not solve double-hop |
| **PSRP Negotiate** | Prefers Kerberos, may fall back to NTLM | Depends on actual mechanism | Verify whether Kerberos is actually used or fell back |

Configuration parameters differ by connection plugin:

~~~yaml
# Pick one matching pair; do not mix two plugins for the same host
# WinRM
ansible_connection: winrm
ansible_winrm_transport: kerberos

# Or use PSRP
# ansible_connection: psrp
# ansible_psrp_auth: kerberos
~~~

**Do not assume using Kerberos automatically grants second-hop rights.** Kerberos authentication can succeed while delegation was not requested, the user cannot be delegated, the ticket is not forwardable, the target resource SPN is invalid, or AD policy denies delegation.

### Transport protection options

- **WinRM over HTTPS** uses TLS and requires verifying server identity via a trusted certificate. Standard port is **5986**.
- **WinRM over HTTP** typically uses port **5985**; Kerberos and CredSSP provide message encryption, though that does not mean you can ignore connection security policy. NTLM over HTTP should not be preferred due to weaker protection.
- **Basic over HTTP** can expose credentials because Basic only Base64-encodes, rather than encrypts.
- Do not set `ansible_winrm_server_cert_validation: ignore` or `ansible_psrp_cert_validation: ignore` in production as a default TLS fix.
- Do not enable `AllowUnencrypted` on Windows hosts to fix connection errors, as it permits unprotected communication.

Inside enterprises, certificates issued by an internal CA trusted by the control node are standard for HTTPS. When specifying a custom CA, `winrm` uses `ansible_winrm_ca_trust_path`; `psrp` uses `ansible_psrp_ca_cert`.

## 5. Storing Credentials in Inventory and Ansible Vault

**Never commit passwords in plaintext inventory or tasks.** `inventory.ini` only needs to identify hosts:

~~~ini
[windows]
winapp01.corp.example
winapp02.corp.example
~~~

For the `windows` group, use a structure like:

~~~text
ansible-project/
├── inventory.ini
├── group_vars/
│   └── windows/
│       ├── connection.yml       # Contains no secret values
│       └── vault.yml            # Entire file encrypted by Vault
└── test-windows.yml
~~~

Contents of `group_vars/windows/connection.yml`:

~~~yaml
---
ansible_connection: winrm
ansible_winrm_transport: kerberos
ansible_winrm_scheme: https
ansible_port: 5986

# Illustrative account/identity in a hypothetical AD
ansible_user: "svc_ansible@CORP.EXAMPLE"
ansible_password: "{{ vault_windows_login_password }}"
~~~

Contents **before encryption** of `group_vars/windows/vault.yml`:

~~~yaml
---
# Illustrates structure only; populate real secret via secure channel
vault_windows_login_password: "MAT_KHAU_DUOC_CAP_AN_TOAN"
~~~

To create directly as Vault ciphertext:

~~~bash
mkdir -p group_vars/windows
ansible-vault create --vault-id prod@prompt group_vars/windows/vault.yml
~~~

Paste the YAML structure into the editor opened by `ansible-vault` and enter the real secret through your team's management process. **Never create a plaintext file and commit it before encrypting.** The Vault password used for decryption must also be supplied through a separate channel, not stored in Git alongside the ciphertext file.

Simple connectivity playbook:

~~~yaml
---
- name: Check connection to Windows
  hosts: windows
  gather_facts: false
  tasks:
    - name: Verify Windows module can run
      ansible.windows.win_ping:
~~~

Run on a control node with the required connection libraries/collections:

~~~bash
ansible-playbook -i inventory.ini test-windows.yml --vault-id prod@prompt
~~~

**Note:** `ansible.windows.win_ping` tests Windows module execution via Ansible, not ICMP ping; it only confirms basic connectivity and execution on **hop one**.

### Places secrets can leak even when using Vault

Vault encrypts **data at rest**. When Ansible decrypts values to connect, they can exist in memory and be passed to authentication plugins. Protect other surfaces too:

| Risk point | Mitigation |
|---|---|
| `ansible_password`/`ansible_become_password` in Git | Use Vault, a secret manager, or CI credential store |
| Vault password in same repository | Store separately; supply at runtime via prompt, managed password source, or job credential |
| Output, callbacks, CI logs | Do not print secrets, set `no_log: true` on sensitive tasks, restrict log access and retention |
| PowerShell scripts/installers | Avoid echoing sensitive arguments, avoid passing passwords on the command line |
| Extra-vars in shell history | Do not pass literal `-e ansible_password=...` |
| Windows config files | Use least-privilege NTFS ACLs; avoid leaving plaintext long-term unnecessarily |
| Credential cache / CI runner sessions | Restrict runner access, lifetime, and artifact read permissions |

`no_log: true` protects output from **Ansible tasks**; it does not scrub credentials from RAM or stop external scripts or software from writing their own logs.

## 6. Diagnosing Hop by Hop: Start Where It Fails

Suppose a playbook connects to `WINAPP01` successfully yet cannot read `\\files01.corp.example\packages\app.msi`. Investigate in order rather than immediately enabling CredSSP or delegation.

~~~mermaid
flowchart TD
    A["Ansible task fails"] --> B{"Does win_ping via Ansible succeed?"}
    B -- No --> C["Hop 1: DNS, listener, TLS, authentication, WinRM rights"]
    B -- Yes --> D{"Are local resources on WINAPP01 accessible?"}
    D -- No --> E["Local permissions, remote session, ACL, UAC, DPAPI"]
    D -- Yes --> F{"Are hop-2 DNS and service port reachable?"}
    F -- No --> G["DNS, firewall, SMB/HTTPS/SQL, routing"]
    F -- Yes --> H{"Can authentication succeed on hop 2?"}
    H -- No --> I["Double-hop: logon type, ticket, delegation"]
    H -- Yes --> J["Check share/NTFS ACLs and target resource"]
~~~

### Step 1 — Check hop 1 on the control node

~~~bash
# Run only in an authorized environment
ansible --version
ansible-galaxy collection list

# Check whether Ansible can talk to WinRM/PSRP
ansible windows -i inventory.ini -m ansible.windows.win_ping \
  --vault-id prod@prompt
~~~

If connection fails:

1. Verify `winapp01.corp.example` resolves via DNS accurately; avoid IP addresses when expecting Kerberos/SPN.
2. Verify Windows has an appropriate WinRM listener and the firewall permits connections to the selected port.
3. For HTTPS, inspect the certificate's issuer/hostname/validity; install the trusted CA on the control node if needed.
4. Check that the account exists, uses the right UPN/domain, is not locked, has remote logon rights, and is allowed to access WinRM.
5. Check Kerberos tickets and clock synchronization between client, KDC, and target machine.

On the target Windows host, **read-only** listener check commands:

~~~powershell
winrm enumerate winrm/config/Listener
Get-Service -Name WinRM
~~~

On the Linux control node, you can check TCP 5986 (does not prove login succeeds):

~~~bash
nc -zv winapp01.corp.example 5986
~~~

Do not confuse `Connection refused` or a hop-one timeout with double-hop.

### Step 2 — Identify the running session and local access

~~~yaml
---
- name: Read identity status on Windows
  hosts: windows
  gather_facts: false
  tasks:
    - name: Identity executing task
      ansible.windows.win_command: whoami.exe
      register: identity_result
      changed_when: false

    - name: Print identity name only, not credentials
      ansible.builtin.debug:
        msg: "Process identity: {{ identity_result.stdout | trim }}"
~~~

`whoami.exe` displays the user the process runs as; this is **not proof** that the session holds delegated credentials. You can run `whoami /all` in a controlled diagnostic session to view groups and privileges, though output can contain sensitive organizational or identity details.

### Step 3 — Check DNS and hop-2 connectivity from Windows

The following PowerShell commands must run **on `WINAPP01`**, not on the control node:

~~~powershell
Resolve-DnsName files01.corp.example
Test-NetConnection -ComputerName files01.corp.example -Port 445
~~~

- Port 445 is normally used for SMB; if unreachable, the issue may be firewall, routing, the SMB service, or DNS.
- An open port does not prove the user has permission to read the share.
- If using HTTP/SQL instead of SMB, check DNS/ports for that actual service.

### Step 4 — Probe hop 2 with a read-only task

~~~yaml
---
- name: Check UNC access from Windows
  hosts: windows
  gather_facts: false
  tasks:
    - name: Check whether artifact is visible on SMB
      ansible.windows.win_powershell:
        script: |
          $artifact = '\\files01.corp.example\packages\app.msi'
          [bool](Test-Path -LiteralPath $artifact -PathType Leaf)
      register: smb_probe
      changed_when: false

    - name: Print only true/false result
      ansible.builtin.debug:
        msg: "UNC artifact accessible: {{ smb_probe.output | first | default(false) }}"
~~~

`Test-Path` returns `False` when the path is not reachable, yet **does not distinguish** missing file, missing permission, inability to authenticate, or network failure. If finer classification is needed, examine appropriate logs and test under controlled conditions with the exact identity; avoid printing sensitive share information to CI logs.

**Key diagnostic milestone:** If `win_ping` succeeds, a local file is readable, port 445 is open, yet UNC fails, inspect both **delegation** and **ACLs on `FILE01`**.

## 7. Kerberos: Requirements for Delegation

Kerberos is a common choice in Active Directory–backed Windows environments, yet second-hop operation requires several conditions simultaneously:

1. The control node and connection account have Kerberos configured for the right domain/realm; DNS and clocks must align.
2. Hop-1 authentication actually uses Kerberos rather than falling back to NTLM.
3. The ticket and client/plugin configuration request delegation.
4. AD policies for both the user and receiving computer permit delegation. Users marked *Account is sensitive and cannot be delegated* or members of **Protected Users** cannot be delegated this way.
5. The second-hop host/service is accurately identified by an **SPN**, and second-hop authentication supports Kerberos.
6. AD/KDC delegation configuration complies with enterprise policy; do not broaden delegation rights just to fix one file copy error.

### Checking Kerberos on the control node

Example in a hypothetical domain:

~~~bash
# Acquire TGT per current Kerberos policy
kinit svc_ansible@CORP.EXAMPLE

# Check received ticket and expiration
klist

# Check ability to acquire a service ticket for the WinRM endpoint
kvno http/winapp01.corp.example
~~~

These commands apply only when the control node has a Kerberos client and matching realm/KDC config. Do not place passwords on the command line. SPN values and service naming conventions vary by environment; compare against real AD rather than assuming all organizations share the same prefixes or aliases.

If forwardable tickets are needed, the Kerberos client can request one with `kinit -f` (subject to KDC policy). Holding a forwardable TGT **is not enough** for delegation to succeed: AD delegation policy and plugin settings must also match.

### Configuring delegation in Ansible

Enable only after AD administrators/security approve the scope:

~~~yaml
# With winrm connection plugin and Kerberos
ansible_connection: winrm
ansible_winrm_transport: kerberos
ansible_winrm_kerberos_delegation: true
~~~

Or when using PSRP:

~~~yaml
# With psrp connection plugin and Kerberos
ansible_connection: psrp
ansible_psrp_auth: kerberos
ansible_psrp_negotiate_delegate: true
~~~

With these settings, Ansible requests forwarding of Kerberos credentials. **Adding configuration variables alone will not fix a wrong SPN or an AD policy denying delegation.**

**Security boundary:** Delegation is a sensitive capability. There are multiple models and AD-level controls (such as *constrained delegation* variants), but you should never enable **unconstrained delegation** domain-wide or on computer objects simply because a playbook needs SMB. Identify the exact target services needed and align with current system policy.

### SPNs and hostnames matter greatly

- Kerberos typically requires a hostname/FQDN matching a registered SPN.
- Using `\\192.0.2.20\packages` instead of `\\files01.corp.example\packages` can prevent Kerberos from being used as expected.
- DNS aliases may require configuring SPNs matching the actual name used to connect.
- For SMB, SPNs of the form `cifs/<server>` are typically involved; for WinRM, it is the HTTP service corresponding to the endpoint.

If only hop two fails, inspect both the **account** having read access on `FILE01` and the **service name** the intermediate host attempts to reach.

## 8. CredSSP: Overcomes Double-Hop but Increases Attack Surface

CredSSP allows the intermediate Windows host to receive credentials for onward authentication. It is an option when multi-hop interaction is genuinely required, but carries higher risk because **the intermediate host is trusted with credentials usable on the next hop**.

Example Ansible syntax:

~~~yaml
# Use only in environments where CredSSP is approved
ansible_connection: winrm
ansible_winrm_transport: credssp
ansible_winrm_scheme: https
ansible_port: 5986
ansible_user: "svc_ansible@CORP.EXAMPLE"
ansible_password: "{{ vault_windows_login_password }}"
~~~

Or with PSRP:

~~~yaml
ansible_connection: psrp
ansible_psrp_auth: credssp
~~~

**CredSSP is not enabled by default on all Windows hosts**; server/client settings and related libraries must be configured per connection documentation. Never enable it across the entire environment just to solve a single share access issue.

Requirements to evaluate before using CredSSP:

- Supply credentials only to genuinely managed and trusted Windows hosts with proper patching and hardening.
- Never use a broad domain-privileged account when only reading a single share is needed.
- Use WinRM HTTPS with certificate validation; do not switch to unvalidated TLS to work around config errors.
- Restrict which systems can connect, SMB/NTFS permissions, credential lifetime, and log access.
- Monitor account access and maintain a revocation/rotation plan if an intermediate host is compromised.

CredSSP can help with *double-hop* but **does not grant share ACLs**. If the account lacks permission to read `\\FILE01\packages`, access will still be denied.

## 9. `become` with `runas`: Explicit Credentials for Windows Tasks

Another approach is running a **specific task** under an identity with explicit credentials using Windows `become`. In Ansible, the Windows method is **`runas`**.

Example assuming `CORP\svc_deploy` has read access to the share, the password is supplied by Vault/secret manager, and the initial connection user holds sufficient administrative privileges on Windows to use `runas`:

~~~yaml
---
- name: Test SMB using a dedicated deployment identity
  hosts: windows
  gather_facts: false

  tasks:
    - name: Read UNC share under authorized identity
      ansible.windows.win_powershell:
        script: |
          $p = '\\files01.corp.example\packages\app.msi'
          [bool](Test-Path -LiteralPath $p -PathType Leaf)
      become: true
      become_method: runas
      become_user: 'CORP\svc_deploy'
      vars:
        ansible_become_password: "{{ vault_win_become_password }}"
      register: share_probe
      changed_when: false
      no_log: true

    - name: Display general status only
      ansible.builtin.debug:
        msg: "Completed UNC probe; review results in a controlled environment."
~~~

`vault_win_become_password` must be defined in an encrypted source loaded for the play, similar to the Vault variable in Section 5. The example sets `no_log: true` on the task handling credentials; this also hides output useful for debugging, so during testing use dummy data or design a step returning only a safe boolean.

**Benefits:** `runas` can create an appropriate logon session to access network resources when explicit credentials are supplied, rather than delegating credentials from the original WinRM session. It can also help programs constrained by remote network logons, such as operations depending on DPAPI or the Windows Update API.

**Limits and prerequisites:**

- The initial connection account typically must be an Administrator on the Windows host to use Ansible's Windows `runas`.
- The **Secondary Logon** service (`seclogon`) must be running.
- Logon rights of `become_user` must match the logon type; Windows policies may deny it.
- Only valid credentials with adequate permissions on hop two will resolve the issue; `become: true` alone does not grant access on `FILE01`.
- This still supplies credentials to a task on the intermediate machine; restrict privileges and control logs.

### Do not treat `become` as a universal skeleton key

If the error is DNS, blocked port 445, a missing file, or a share ACL denying the account, `become` will not fix the cause. Furthermore, overly broad privilege escalation adds risk. Apply it to the **tasks that need it** instead of enabling it unconditionally for the entire play.

## 10. Often Simpler Option: Avoiding the Second Hop

Many workflows do not actually require `WINAPP01` to authenticate to `FILE01`. If the artifact already resides on the control node or build server, consider transferring the file directly to the managed node:

~~~mermaid
flowchart LR
    A["Control node / CI<br/>approved artifact"] -->|"win_copy over management connection"| B["WINAPP01"]
    B --> C["Local path<br/>C:\Deploy\app.msi"]
    C --> D["Install from local file"]
~~~

For example, instead of asking Windows to read a UNC share inside a WinRM session:

~~~yaml
---
- name: Deliver MSI package directly to Windows hosts
  hosts: windows
  gather_facts: false
  tasks:
    - name: Create artifact staging directory
      ansible.windows.win_file:
        path: C:\Deploy
        state: directory

    - name: Transfer package from control node to managed node
      ansible.windows.win_copy:
        src: artifacts/app.msi
        dest: C:\Deploy\app.msi

    - name: Install MSI from local path
      ansible.windows.win_package:
        path: C:\Deploy\app.msi
        state: present
~~~

`artifacts/app.msi` must exist on the **control node** and be a verified MSI package. The example illustrates the flow only; in production, verify checksums/signatures, version, silent install options, and reboot handling. `win_copy` transfers content from the control node, eliminating outbound SMB from `WINAPP01` for this artifact fetch step.

Other options:

- Host artifacts on an HTTPS endpoint with a trusted certificate and use `ansible.windows.win_get_url` with dedicated least-privilege authentication.
- Use a service account/gMSA, authorization mechanism, or application-supported identity; verify behavior within the specific remoting session.
- Fetch the artifact on the control node via repository/API and then push it to Windows.
- Run network-dependent work via a controlled scheduled task when permitted by policy and separation from the WinRM session is needed.

These approaches can reduce or eliminate forwarding the **Ansible login identity** to a second hop. Still ensure connections, artifact sources, and target files remain protected.

## 11. Why Can SSH on Windows Also Encounter Double-Hop?

Some setups use the `ssh` connection plugin with Windows instead of WinRM/PSRP. This changes the transport and login mechanism, **without automatically eliminating outbound network credential limits**.

Basic inventory example:

~~~yaml
---
ansible_connection: ssh
ansible_shell_type: powershell
ansible_user: "svc_ansible@corp.example"
~~~

- SSH **public key authentication** typically does not provide Windows credentials to access network resources on a second hop.
- SSH **GSSAPI/Kerberos** can support delegation if the session holds tickets and is properly configured, subject to policy.
- SSH **password** authentication behaves differently regarding credentials, but organizational risks and rules must be weighed.
- Simply connecting over SSH does not mean you have permission to read SMB shares.

With SSH GSSAPI, Ansible can configure Kerberos credential delegation:

~~~yaml
# Use only when Kerberos/GSSAPI and appropriate delegation rights exist
ansible_ssh_common_args: "-o GSSAPIDelegateCredentials=yes"
~~~

Do not enable this option by default on every SSH connection: delegation scope must be reviewed. When using SSH with Kerberos on Windows, the controller needs a valid ticket; unlike some WinRM plugins, the `ssh` plugin does not automatically acquire a TGT from `ansible_user`/`ansible_password`.

## 12. Deep-Dive Diagnostics on Commonly Confused Errors

### Scenario A — `win_ping` fails with HTTP 401 or auth rejected

**This is a hop-one failure.** Check transport type, username, password/ticket, KDC, logon rights, account policy, WinRM listener, and certificate validation. Do not rush to switch to CredSSP.

Hint for Windows-side inspection if authorized access exists:

~~~powershell
# Read only the most recent failed logon events
Get-WinEvent -FilterHashtable @{ LogName='Security'; Id=4625 } -MaxEvents 5 |
  Select-Object TimeCreated, Id, ProviderName
~~~

Detailed event data may contain identities, source machines, and organizational information. Inspect only when authorized and avoid pushing raw logs to CI.

### Scenario B — `win_ping` works, yet `Test-Path '\\FILE01\packages'` fails

Check in sequence: `FILE01` DNS → TCP 445 → file/share exists → share ACL → NTFS ACL → current identity → delegated credential availability. Determine whether the error is **authentication** or **authorization** before changing AD settings.

### Scenario C — Kerberos is used yet hop two still gives Access denied

Ask: Is the ticket forwardable? Did the plugin request delegation? Is the user in Protected Users or marked sensitive/not delegatable? Is Kerberos actually used rather than NTLM? Are the second-hop SPN and hostname correct? Does the account hold permissions on the target resource?

Do not turn on unconstrained delegation just for a quick test; inspect logs and AD policy with authorized administrators instead.

### Scenario D — Installer works over RDP yet fails over WinRM

This may not be strictly double-hop. Some installers/APIs require an interactive logon session, DPAPI, or the Windows Update API, which WinRM network logons restrict. Evaluate `become`/`runas` or a controlled scheduled task, and check whether the installer supports silent/non-interactive execution.

### Scenario E — Adding CredSSP still fails to read the share

CredSSP enabled credential use on the intermediate host, yet the account may lack share access; DNS, SMB, or policy may also deny it. Check share permissions and NTFS permissions separately. Never use a higher-privileged credential just to bypass a wrong ACL.

### Scenario F — TLS certificate fails

The certificate name does not match the hostname or the control node does not trust the CA. Fix using accurate DNS/FQDN and a valid certificate/CA chain rather than disabling certificate validation. TLS errors occur **before** Ansible even attempts SMB on hop two.

## 13. Layer-Based Diagnostic Table

| Symptom | Priority layer to inspect | Evidence to gather | Reasonable action |
|---|---|---|---|
| Port 5986 unreachable | Network / firewall / listener | DNS, TCP test, WinRM listener | Restore hop-1 connectivity |
| TLS reports certificate verify failed | Trust / TLS | Hostname, issuer, CA chain | Use trusted CA and valid cert |
| HTTP 401, `win_ping` fails | Hop-1 authentication | Domain, UPN, KDC, account status | Fix identity/transport settings |
| `win_ping` ok, local file unreadable | Local permissions / logon session | `whoami`, ACLs, UAC, policies | Grant proper local permissions |
| SMB TCP 445 unreachable | Hop-2 network | DNS, firewall, SMB service | Fix connectivity to file server |
| SMB reachable yet UNC unreadable | Hop-2 authentication/authorization | Delegation, SPNs, share/NTFS ACLs | Distinguish double-hop from ACLs |
| Kerberos falls back to NTLM | SPN/DNS/KDC/transport | Tickets/diagnostic logs | Fix Kerberos, prevent silent fallback |
| Works in RDP, WinRM fails installer | Remote session/DPAPI limits | Installer behavior, logon type | Evaluate `runas`/scheduled task |
| Token appears in CI log | Secret exposure | Callbacks, scripts, artifacts | Revoke/rotate and fix output pipeline |

**Tip when collecting logs:** Record only information needed to classify the failure: host, timestamp, transport type, pass/fail status, and permissible error codes. Avoid printing raw `ansible_password`, tickets, tokens, HTTP Authorization headers, `PSCredential`, or sensitive data.

## 14. Secure Design Principles for Multi-Windows Environments

1. **Every permission type has a clear scope.** Ansible's connection identity does not need read access to every share or domain administrator rights.
2. **Separate credentials by environment.** Development, staging, and production should use distinct accounts, access policies, and secret sources—never one shared admin password across all.
3. **Pin transport and TLS policies.** In domains, prefer properly configured Kerberos; elsewhere use HTTPS with certificate verification. Do not silently fall back to weaker protocols on error.
4. **Grant delegation only when needed and approved.** Govern intermediate hosts, target services, account policies, and credential lifetimes.
5. **Prefer eliminating the second hop when possible.** Use `win_copy` from the controller or download via an appropriate HTTPS source instead of requiring every Windows host to authenticate to a share.
6. **Protect credentials across their entire lifecycle.** Vault only protects at rest; runtime needs secure transport, hardened runners, file permissions, `no_log`, and controlled logs/artifacts.
7. **Diagnose with minimal, read-only probes.** `win_ping`, `whoami`, DNS, TCP, `Test-Path`, tickets/SPNs, and ACLs before altering policies.
8. **Record findings per host.** When managing a fleet, do not generalize from one machine: hosts can differ in domain membership, SPNs, firewalls, share ACLs, or ticket caches.

## 15. Practice Workflow in an Authorized Lab

### Lab 1 — Separating hop one and hop two

Prepare a control node, `WINAPP01`, and `FILE01` in a test domain. Configure Ansible over WinRM HTTPS/Kerberos using a least-privilege lab account only. Never use production credentials.

Steps:

1. Run `ansible.windows.win_ping` to verify hop one.
2. On `WINAPP01`, check DNS for `FILE01` and TCP 445.
3. Use `Test-Path` against a benign file on the UNC share.
4. If it fails, identify whether the cause is port, account/ACL, or missing delegation before editing configuration.

### Lab 2 — Reducing double-hop needs

Using the same test artifact, compare a workflow reading `\\FILE01\packages\sample.msi` from `WINAPP01` with a `win_copy` workflow directly from the control node. Explain why the second approach requires no `WINAPP01` credentials for second-hop SMB.

### Lab 3 — Examining Kerberos

Use a lab account permitted by AD administrators. Run `klist` and inspect SPNs/tickets within authorized scope. Compare behavior when the plugin **does not request delegation** versus when **configured per lab policy**; do not alter delegated trust on a production domain.

### Lab 4 — Evaluating security design

A team considers enabling CredSSP on all Windows servers because one playbook needs to read an MSI file on a share. Draft two alternatives: keeping the artifact on the controller and using `win_copy`; or using a dedicated account with approved delegation. Compare privilege levels, risk surface, and operability.

### Lab 5 — Diagnosing a hypothetical error

A host yields these results:

~~~text
win_ping: SUCCESS
whoami: CORP\svc_ansible
Resolve-DnsName FILE01: SUCCESS
TCP 445: SUCCESS
Test-Path \\FILE01\packages\app.msi: FALSE
~~~

List **at least four hypotheses** to check next, ordered from least intrusive to most intrusive. Hints: whether the file exists, share/NTFS ACLs, identity used on hop two, Kerberos/SPN, whether the plugin enables delegation.

### Self-check questions

1. Why is `win_ping` succeeding insufficient to conclude Windows can read an SMB share on a third machine?
2. How do NTLM and Kerberos differ in delegation capability?
3. Why should CredSSP not be enabled across all hosts just to fix one failing task?
4. Does setting `ansible_winrm_kerberos_delegation: true` automatically grant permissions on the share?
5. What does `become_method: runas` change and what requirement applies to the connection user?
6. If `Test-NetConnection` to port 445 succeeds yet `Test-Path` fails, what causes remain?
7. Why should `ansible_password` never be stored in plaintext inside `group_vars`?
8. How can double-hop be eliminated during an MSI deployment step?
9. Why should `ansible_winrm_server_cert_validation: ignore` not be used as a long-term configuration?

**Suggested answers:** (1) Hop two requires separate authentication/authorization; (2) NTLM does not support delegation, whereas Kerberos can when configured properly; (3) CredSSP sends credentials to the intermediate machine, increasing exposure risk; (4) no—AD policy and ACLs still govern access; (5) creates a session running with the supplied identity/credentials, and the connection user typically needs local admin rights to use runas; (6) missing delegation, missing ACL/share/file, SMB policy, or wrong service name; (7) leaks secrets in Git; (8) use `win_copy` from controller or an appropriate HTTPS source; (9) removes TLS server identity verification.

## 16. Conclusion

In managing Windows with Ansible, **hop-one authentication and hop-two authorization/authentication are two separate problems**. NTLM can establish WinRM connectivity without providing delegation; Kerberos works across multiple hops only when tickets, SPNs, plugin configuration, and Active Directory policies allow it; CredSSP and `runas` can address specific cases but require assessing the credentials handed to intermediate machines.

A reliable workflow is **verify before changing permissions**: confirm Ansible connectivity, resolve names and service ports, identify execution identity, separate delegation failures from ACLs, and choose the minimal solution. Combining Ansible Vault, CI secret management, secure connections, `no_log`, and least-privilege accounts keeps multi-Windows configuration automation consistent without trading away credential security.

## Official Documentation

- [Ansible — Managing Windows hosts](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html): differences between Windows and Linux, handling network logons, and multi-hop limits.
- [Ansible — Windows Remote Management](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_winrm.html): Basic/NTLM/Kerberos/CredSSP protocols, TLS, certificate validation, WinRM limits, and diagnostic guidance.
- [Ansible — Kerberos Authentication](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_winrm_kerberos.html): tickets, SPNs, delegation, account prerequisites, and AD policies.
- [Ansible — Windows SSH](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_ssh.html): credentials in SSH sessions, GSSAPI delegation, and limits when using SSH keys.
- [Ansible — Understanding privilege escalation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): Windows `become`/`runas`, connection user privileges, and Secondary Logon service requirements.
- [Ansible — AD Authentication in Modules](https://docs.ansible.com/projects/ansible/latest/collections/microsoft/ad/docsite/guide_ad_module_authentication.html): authenticating to domain controllers and credential delegation needs.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): protecting sensitive data at rest.
