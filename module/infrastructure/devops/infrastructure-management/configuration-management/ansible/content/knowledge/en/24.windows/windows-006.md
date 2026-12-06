# Using `become` on Windows with the Appropriate Mechanism

## 1. Purpose and Context

On Linux, Ansible administrators commonly use `become: true` with `sudo` to run tasks needing higher privileges. **Windows has no equivalent `sudo` mechanism for Ansible**: when connecting to Windows over WinRM, the appropriate `become` method is **`runas`** (`ansible.builtin.runas`). Ansible creates a Windows process using a token for the specified account via system APIs. This behavior is affected by User Account Control (UAC), logon rights, token type, and WinRM session limitations.

For example, Ansible connects successfully to a Windows host with an account in the `Administrators` group, yet an administrative command inside the WinRM session still hits `Access is denied`. On Windows, **belonging to the Administrators group does not guarantee every automated process gets a full administrative token**. Where appropriate, running a task under a `runas` context can produce a `High` token or allow using APIs restricted in normal WinRM sessions. Conversely, if the connection account is only a standard user, `become` is not a privilege-bypass mechanism to turn them into an Administrator.

After this lesson, you will be able to:

- Configure `become: true`, `become_method: runas`, `become_user`, and a separate password when needed.
- Distinguish the WinRM connection account, task execution account, UAC, and token privilege levels.
- Use `ansible.windows.win_whoami` to inspect tokens before making system changes.
- Choose regular `runas`, `SYSTEM`, `batch`, or `new_credentials` according to purpose.
- Troubleshoot `Access is denied`, missing logon rights, `seclogon`, and file-share access issues without weakening Windows security.

The examples use an **administrator-approved Windows lab**, an Ansible controller running on Linux, and `ansible_connection: winrm`. Passwords in this lesson are **referenced via Vault variables**, with no real secrets embedded in playbooks. Examples that modify machine state should only be run after verifying permissions and the target host list.

## 2. How `become` on Windows Differs from Linux

| Criterion | Common Linux/Unix | Windows over WinRM |
|---|---|---|
| Typical plugin | `sudo` | `runas` |
| Default account when becoming | Typically `root` | **Must specify `become_user`** |
| Can the connection account be a regular user? | Yes, if `sudo` policy allows | For `runas` on Windows, the connection account **must already be an Administrator** |
| Privilege mechanism | `sudoers`, UID/GID, PAM... | Windows access token, group membership, UAC, logon rights |
| Execution context | Process under another UID or root rights | Process under the token/logon session created by `runas` |
| Other uses of become | Switch user or elevate | Switch user, obtain a full token, and avoid certain WinRM session limits |
| Privilege verification | `id`, `whoami`, UID checks | `ansible.windows.win_whoami`, integrity label, groups/privileges |

On Windows, three directives commonly appear together:

```yaml
become: true
become_method: runas
become_user: 'LAB\ansible_ops'
```

`become: true` is the activation switch; **setting `become_user` alone does not enable become**. `runas` is the name of Ansible's become plugin, not a direct call to `runas.exe`; the plugin calls Windows APIs inside the module handler and does not use `become_exe`.

Attributes can be declared on a play, task, or via inventory variables:

| Play/task directive | Corresponding variable | Meaning |
|---|---|---|
| `become: true` | `ansible_become: true` | Enables become |
| `become_method: runas` | `ansible_become_method: runas` | Selects the Windows plugin |
| `become_user: ...` | `ansible_become_user: ...` | Account executing the task |
| `become_flags: ...` | `ansible_become_flags: ...` | Logon type, profile loading, network credentials |
| — | `ansible_become_password` | Target account password, if required by the method |

Connection variables can have different precedence from play directives; inspect effective configuration if results are unexpected. Do not set `become: true` for every task if only specific tasks require elevated privileges.

## 3. Prerequisites for `runas` to Work

Ansible does not create administrative rights out of thin air. With WinRM connections and `become_method: runas`, understand these requirements:

1. **The connection account is already a member of the Administrators group on the host.** Connecting over WinRM with an unprivileged account does not allow Ansible to use `runas` to elevate that account to Administrator.
2. **The Secondary Logon service (`seclogon`) must be running** for the `runas` mechanism to operate. Security policies or host hardening may disable this service.
3. **The `become_user` account must hold appropriate logon rights** for the `logon_type` used and not be blocked by policy. For instance, `interactive` requires interactive logon rights; an account subject to `Deny log on locally` may fail.
4. **To obtain a full token, the connection account needs `SeDebugPrivilege`.** By default, Administrators members typically hold this privilege; if removed by GPO or security policy, `runas` may fail to produce a full administrative token.
5. **The controller must have the right collections, libraries, and connection method.** `ansible.builtin.runas` ships in `ansible-core`; `ansible.windows.win_whoami` belongs to `ansible.windows` and must be installed if missing.

```bash
# On the Ansible controller (Linux), check the environment
ansible --version
ansible-doc -t become ansible.builtin.runas
ansible-galaxy collection list

# Only if ansible.windows is not yet present in the managed environment
ansible-galaxy collection install ansible.windows
```

In CI/CD, **pin collection versions** in `requirements.yml`, then install the tested version; the direct install command above illustrates initial preparation only. Do not weaken UAC or grant overly broad system rights just to make a test pass. Verify the account, token, `seclogon`, and logon rights first.

## 4. Connecting to the Windows Lab and Keeping Credentials Out of Code

Suppose the organization has a dedicated Windows lab host:

```text
windows-lab/
├── inventory.yml
├── group_vars/
│   └── windows/
│       ├── main.yml
│       └── vault.yml          # encrypted with Ansible Vault
└── check_become.yml
```

The inventory explicitly targets the Windows group:

```yaml
# inventory.yml
---
all:
  children:
    windows:
      hosts:
        win-lab-01:
          ansible_host: 192.0.2.50
```

`192.0.2.50` belongs to the documentation IP range and must be replaced with the real host address. Example connection using WinRM over HTTPS and NTLM authentication for a lab without Kerberos:

```yaml
# group_vars/windows/main.yml
---
ansible_connection: winrm
ansible_port: 5986
ansible_winrm_scheme: https
ansible_winrm_transport: ntlm
ansible_user: 'LAB\ansible_ops'
ansible_password: '{{ vault_winrm_password }}'

# Select only the plugin and identity here; enable become on tasks that need it.
ansible_become_method: runas
ansible_become_user: '{{ ansible_user }}'
ansible_become_password: '{{ vault_winrm_password }}'
```

`LAB\ansible_ops` is an illustrative name; replace it with the domain and account authorized in your lab. WinRM HTTPS **must use a certificate trusted by the controller**; do not disable certificate validation just to bypass TLS errors. In a domain, Kerberos is generally preferable to NTLM when supported; choose transport according to organizational policy. Do not use `ansible_connection: ssh` or assume a Linux plugin and expect `runas` WinRM examples to behave identically; support depends on the connection plugin and Ansible version.

Create the Vault file containing `vault_winrm_password` without writing passwords into Git in plaintext:

```bash
# Create encrypted file and enter variables via the editor opened by Vault
ansible-vault create group_vars/windows/vault.yml
```

Content **inside the Vault editor** has the form `vault_winrm_password: <actual password>`; the file saved to disk is ciphertext. Supply the Vault password via prompt or a secure secret source in CI. Do not create a plaintext password file first and commit it to the repository. If `become_user` differs from the connection account, define a **separate secret variable** for `ansible_become_password` and restrict decryption access accordingly.

Verify the host selection before connecting:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml check_become.yml --list-hosts
```

## 5. Inspecting Tokens Before and After `become` with `win_whoami`

`ansible.windows.win_whoami` returns the account name, logon session type, integrity label, groups, and privileges of the **running process**. This provides better visibility than merely observing whether a task returns `ok` or `failed`.

```yaml
# check_become.yml
---
- name: Check Windows tokens before modifying configuration
  hosts: windows
  gather_facts: false

  tasks:
    - name: View initial WinRM session token
      ansible.windows.win_whoami:
      become: false
      register: before_token

    - name: View token when using runas with the connection account
      ansible.windows.win_whoami:
      become: true
      become_method: runas
      become_user: '{{ ansible_user }}'
      register: after_token

    - name: Compare account name, logon type, and integrity label
      ansible.builtin.debug:
        msg:
          - 'Before: {{ before_token.account.account_name }} | {{ before_token.label.account_name }} | {{ before_token.logon_type }}'
          - 'After: {{ after_token.account.account_name }} | {{ after_token.label.account_name }} | {{ after_token.logon_type }}'
```

Run with the lab inventory and an authorized Vault password:

```bash
ansible-playbook -i inventory.yml check_become.yml --syntax-check
ansible-playbook -i inventory.yml check_become.yml --ask-vault-pass
```

This sample **only reads token information** and does not change Windows configuration. To inspect details, check fields returned by `win_whoami` such as `groups`, `privileges`, `rights`, `logon_type`, and `token_type`; restrict storing detailed output in sensitive environments because it reveals account and privilege information.

| Common values in `label.account_name` | Interpretation |
|---|---|
| `Medium Mandatory Level` | Medium-level token, typically lacking full administrative rights |
| `High Mandatory Level` | High-level token, able to exercise granted administrative privileges |
| `System Mandatory Level` | Token for the SYSTEM context (very high system privilege level) |

Do not infer all permissions from a single label alone: also inspect `groups`, `privileges`, `SeDebugPrivilege` state, and actual task behavior. A privilege marked `disabled` in a token may be **granted to the account but not currently enabled** at measurement time; it does not mean the right was removed from the account.

## 6. Common Pattern: `runas` with the Same Login Account

A typical scenario is that the connection account already belongs to Administrators, yet the WinRM session hits UAC restrictions or APIs disallowed under network logon. In that case, `become_user` **can be the same as `ansible_user`**.

```yaml
- name: Create administrative directory in Windows lab
  ansible.windows.win_file:
    path: 'C:\ProgramData\AnsibleLab'
    state: directory
  become: true
  become_method: runas
  become_user: '{{ ansible_user }}'
```

The directory creation task is an idempotent example: if the directory already exists in the right state, re-running normally reports no change. Only use a lab authorized to write to `C:\ProgramData`. You can also apply `become` at the `block` level when several consecutive administrative tasks run together:

```yaml
tasks:
  - name: Verify standard access rights
    ansible.windows.win_whoami:
    register: ordinary_token

  - name: Operations requiring runas
    become: true
    become_method: runas
    become_user: '{{ ansible_user }}'
    block:
      - name: Inspect elevated token
        ansible.windows.win_whoami:

      - name: Ensure lab directory exists
        ansible.windows.win_file:
          path: 'C:\ProgramData\AnsibleLab'
          state: directory
```

`block` groups tasks sharing elevated privileges; tasks outside the block still run under the default connection context. Keeping scope narrow makes code review easier, because running every task with excessive privileges magnifies the blast radius of configuration errors.

## 7. Using a Different Account to Run Tasks

`become_user` does not have to match `ansible_user`. When you need to run a command under an **authorized application or domain account**, declare:

```yaml
- name: Observe token of authorized operations account
  ansible.windows.win_whoami:
  become: true
  become_method: runas
  become_user: 'LAB\app_operator'
  vars:
    ansible_become_password: '{{ vault_app_operator_password }}'
  register: operator_token
  no_log: true
```

`vault_app_operator_password` must be provided via Vault or a secret manager. `no_log: true` helps keep account and token data out of playbook logs; still protect Vault files, environment variables, callback plugins, and debug outputs in other tasks. The WinRM connection account **still needs to belong to Administrators** for `runas` to work, even though the target `app_operator` account may have different permissions depending on the task. Grant least privilege to the target account according to real needs.

### Cases without specifying a `become_user` password

Under certain conditions, Ansible can create a token **without the target account's password** by duplicating an existing logon session or using Windows **S4U**. This does not mean the target account has an empty password.

Primary conditions: the connection account belongs to `BUILTIN\Administrators` and holds `SeDebugPrivilege`; the target account holds `SeBatchLogonRight` or `SeNetworkLogonRight`. When Ansible must fall back to S4U, the token can usually access **local machine resources only**, without credentials to reach other network resources. Therefore, for tasks needing SMB/UNC or domain resources, prefer supplying valid credentials through an approved mechanism instead of expecting a passwordless session to access the network.

An account that **truly has no password** is a different case, usually requiring Windows policy edits and introducing unnecessary risk; never use blank-password accounts to resolve become errors.

## 8. `become_user: SYSTEM`: When Is It Actually Needed?

Windows has built-in **service accounts** such as `System`, `NetworkService`, and `LocalService`. Ansible supports them in `runas`; no password is required for these special accounts. Example inspecting the SYSTEM context on a test host:

```yaml
- name: Inspect token under lab Windows SYSTEM account
  ansible.windows.win_whoami:
  become: true
  become_method: runas
  become_user: SYSTEM
  register: system_token
```

`SYSTEM` (`NT AUTHORITY\SYSTEM`) holds extremely high privileges on the local machine. Use it only for tasks verified to actually require a service-account token; many ordinary administrative tasks can use an Administrator account with a High token. Running an untested configuration role under SYSTEM can modify unexpected system areas.

Do not apply `logon_type=new_credentials` or `become_flags` intended for normal user accounts to `SYSTEM`/`LocalService`/`NetworkService`. For network resources, service accounts have a different identity and authorization model than domain users; SYSTEM on a domain-joined host typically uses the computer account's identity toward applicable network services and **does not automatically access another user's resources**.

## 9. `become_flags` and Windows Logon Types

`runas` lets you specify `become_flags` as space-separated `key=value` pairs. Two key parameters are `logon_type` and `logon_flags`.

| `logon_type` | Meaning | When to consider |
|---|---|---|
| `interactive` (default) | Creates a session similar to a local logon, bypassing many WinRM network logon limits | Installers, Windows Update API, DPAPI, or needing a user token |
| `batch` | Creates a batch-style session like a scheduled task | Account is denied interactive logon but granted appropriate batch rights |
| `new_credentials` | Keeps caller's local identity/rights while using specified credentials for outbound network access | Connecting to SMB/UNC with another network account; pair with `logon_flags=netcredentials_only` |
| `network` | Network logon session, lacking cached credentials | Special cases needing network logon semantics, rarely used to bypass WinRM limits |
| `network_cleartext` | Network logon preserving credentials for network resources | Only when the security model and requirement have been reviewed |

`logon_flags` options include `with_profile` (default: loads user profile) and `netcredentials_only` (uses target credentials for outbound network connections). Each logon type requires corresponding rights; for instance, an account denied interactive logon by policy can use `logon_type=batch` **if** it has batch rights, not as a policy bypass.

### Example: switching to batch only for an appropriate task

```yaml
- name: Inspect token under authorized batch logon
  ansible.windows.win_whoami:
  become: true
  become_method: runas
  become_user: 'LAB\batch_operator'
  become_flags: logon_type=batch
  vars:
    ansible_become_password: '{{ vault_batch_operator_password }}'
  no_log: true
```

If the user lacks `SeBatchLogonRight` or is denied batch logon by GPO, the task can still fail. Do not modify system rights arbitrarily before consulting Windows policy administrators.

### Example: reading SMB files with different network credentials

A `win_copy` task with `remote_src: true` pulls files from paths accessible **by the Windows host**, not local paths on the Ansible controller. To authenticate to a share under another domain account, `new_credentials` can be used:

```yaml
- name: Copy approved file from file share into lab
  ansible.windows.win_copy:
    src: '\\fileserver.lab.local\packages\agent.msi'
    dest: 'C:\ProgramData\AnsibleLab\agent.msi'
    remote_src: true
  become: true
  become_method: runas
  become_user: 'LAB\share_reader'
  become_flags: logon_type=new_credentials logon_flags=netcredentials_only
  vars:
    ansible_become_password: '{{ vault_share_reader_password }}'
  no_log: true
```

The snippet above **can run only** when the share, file, and account actually exist and read rights have been granted; this is an illustrative example and addresses should not be used verbatim. With `new_credentials`, privileges **on the local host are not elevated to `share_reader`**; it applies the alternate credentials **only to outbound connections**. The target directory must be created beforehand by a task with suitable rights, and all SMB traffic must comply with network security policy. Do not place SMB passwords as plaintext strings in `vars`.

If you simply want to reach the share using the current login identity, consider Kerberos with delegation or CredSSP within permitted boundaries; that is a connection authentication decision distinct from `become` and carries credential delegation risks that must be evaluated separately.

## 10. Why Do Permission Errors Occur Even When the Account Is Already an Administrator?

### UAC and filtered tokens

UAC can issue a lower-integrity token for an administrative logon session. When running commands inside a WinRM session, a module may lack permission to call administrative APIs or certain system mechanisms. Checking `win_whoami` **before and after** `become` reveals whether `High` appears after runas.

### Specific limitations of WinRM

WinRM creates non-interactive sessions and has restrictions, such as accessing the Windows Update API (WUA), DPAPI, or network resources without credential delegation. Some installers work normally on the console yet fail in a WinRM session. `become` with `runas` and an appropriate logon type can change the execution context to overcome these limits **if** permissions and credentials meet the prerequisites.

### Checking the Secondary Logon service

If `runas` reports errors related to the Secondary Logon service, inspect the `seclogon` service on the host before re-running. Through Ansible you can **read** service status with:

```yaml
- name: View Secondary Logon service status
  ansible.windows.win_service_info:
    name: seclogon
  register: seclogon_status

- name: Report service status
  ansible.builtin.debug:
    msg: '{{ seclogon_status.services | default([]) }}'
```

In environments governed by GPO or hardening, coordinate with administrators to determine the permitted service state. Do not alter policy or start prohibited services just to try bypassing a permission error.

## 11. Diagnosing by Symptom

| Symptom | Common possibilities | Proper direction to troubleshoot |
|---|---|---|
| `Missing become_user` or task tries to use `root` | Forgot to set `become_user` for Windows | Specify a Windows account explicitly and `become_method: runas` |
| Task connects yet `become` fails | Connection account not in Administrators; `seclogon` not running | Verify Administrators membership and Secondary Logon; do not assume `runas` elevates a standard user |
| Still lacks admin rights after become | Token stays Medium, missing `SeDebugPrivilege`, UAC/policy restrictions | Compare `win_whoami` before/after and inspect groups, privileges, policy |
| `The user has not been granted the requested logon type` | Account denied or lacks interactive/batch right | Pick a permitted logon type; coordinate GPO changes rather than disabling protections |
| `Access is denied` accessing SMB share | WinRM does not delegate credentials; S4U token works locally only | Use valid network credentials with `new_credentials` or permitted delegation |
| Console command works, WinRM fails | Blocked by network logon limits, WUA/DPAPI APIs, non-interactive session | Use `runas` with `interactive` where conditions hold; check app/installer capabilities |
| `ansible.windows.win_whoami` not found | Missing `ansible.windows` collection or wrong collection path | Check `ansible-galaxy collection list`, requirements, and controller environment |
| `new_credentials` cannot edit system files | Flags only swap network credentials, not local rights | Use an admin token for local edits; split share access and install tasks |
| Adding password to inventory still fails | Wrong password, locked account, logon policy, or wrong session rights | Check authorized event logs, account, transport, Vault, and token |
| Works in lab yet fails in CI | Different WinRM config, Vault key, collections, GPO, or CI identity | Standardize controller environment, inventory, credentials, and run `win_whoami` in an authorized job |

When an error occurs, raise Ansible verbosity selectively to inspect connection and token messages, while avoiding printing passwords or sensitive data into logs. `ansible_password` and `ansible_become_password` must be managed via Vault or a secret manager. `no_log: true` protects output from **Ansible tasks**, but does not replace log retention policies and controller security.

## 12. Verification Workflow Before Applying Configuration Across Many Windows Hosts

Follow this consistent sequence:

```mermaid
flowchart TD
    A[Select right Windows inventory] --> B[Verify host and WinRM TLS]
    B --> C[Verify connection account is in Administrators]
    C --> D[Verify seclogon and logon rights]
    D --> E[Read token before and after runas]
    E --> F{Expected privileges achieved?}
    F -->|No| G[Analyze GPO, token, and credentials]
    F -->|Yes| H[Check mode and test on lab host]
    H --> I[Roll out in batches]
    I --> J[Verify results and event logs]
```

Basic verification commands on the controller:

```bash
# Read-only steps: verify targeted hosts and syntax
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml check_become.yml --list-hosts
ansible-playbook -i inventory.yml check_become.yml --syntax-check

# Run token check on an authorized lab host
ansible-playbook -i inventory.yml check_become.yml --ask-vault-pass
```

When deploying real roles, use `--limit win-lab-01` first, then expand to Windows staging and production groups in batches. You can set `serial: 1` in management plays to modify one host per batch. `--check` is helpful where modules support check mode, yet **cannot guarantee accurate simulation of installers, reboots, every task's token, or Windows API interactions**. Test on an equivalent lab machine and have a proper rollback plan.

Avoid enabling `become` for an entire play when most tasks only read information. For tasks that modify system settings, set `become` per task or block with clear `tags`; isolate production credentials and grant access only to approved pipelines.

## 13. Controlled Practice Exercises

### Exercise 1 — Distinguishing login tokens and runas tokens

Create `inventory.yml`, `group_vars/windows/main.yml`, Vault, and `check_become.yml` as shown. Use a Windows lab with valid administrative rights and securely configured WinRM. Run the token-check playbook and record `account_name`, `label.account_name`, and `logon_type` before and after become. Explain why the same account name can have different tokens.

### Exercise 2 — Scoping become properly

Create a play with an un-elevated `win_whoami` task, followed by a `become: true` block containing `win_whoami` and `win_file` creating `C:\ProgramData\AnsibleLab`. Run it a first and second time, observing whether the directory creation task continues reporting `changed`. Do not write to other system paths without permission.

### Exercise 3 — Reading errors accurately

Suppose the WinRM account belongs only to `Users`, yet the playbook declares `become_user: Administrator`. Predict whether the `runas` task will work. **Answer:** `runas` cannot elevate an ordinary Windows connection account; you must connect with an account that already holds Administrator rights through an authorized mechanism.

### Exercise 4 — Selecting the method for specific scenarios

For these three requirements, select the method and explain: (a) edit the local registry with an admin token; (b) read an SMB file via a separate domain account; (c) run a service task that can only execute as SYSTEM. **Hint:** (a) `runas` with an admin account and verify a High token; (b) `runas` with `new_credentials` + `netcredentials_only` and protected credentials; (c) `become_user: SYSTEM` when genuinely required and approved.

## 14. Key Points to Remember

- Windows uses `runas` instead of `sudo`; always specify `become_user` when enabling become on Windows.
- `runas` **does not** turn a normal WinRM account into an Administrator; the connection account must already hold administrative privileges.
- Verify results with `ansible.windows.win_whoami`, especially the label, groups, privileges, and logon type fields.
- `seclogon`, `SeDebugPrivilege`, and logon rights directly affect whether the expected token can be obtained.
- `new_credentials` uses alternate credentials for **outbound network connections** only; it does not raise local privileges.
- SYSTEM holds very high privileges; use it only when needed, never as a playbook-wide default.
- Connection and become passwords must be protected with Vault/secret managers; never embed plaintext in YAML.
- Target the right inventory, check `--list-hosts`, test on a lab, and roll out in batches before operating across many Windows machines.

## Official References

- [Ansible — Understanding privilege escalation: become (Windows)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html#become-and-windows): `runas` requirements, token inspection, service accounts, S4U, and logon flags.
- [Ansible — ansible.builtin.runas become plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/runas_become.html): parameters, environment variables, privileges, and the `seclogon` service.
- [Ansible — ansible.windows.win_whoami](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_whoami_module.html): token, label, privileges, and rights output structure.
- [Ansible — Managing Windows hosts](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html): WinRM, PSRP, Windows modules, and network logon limits.
- [Ansible — Windows Remote Management](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_winrm.html): TLS, NTLM/Kerberos, delegation, and WinRM limitations.
- [Ansible — Protecting sensitive variables with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): creating, editing, and using secrets in Ansible.
