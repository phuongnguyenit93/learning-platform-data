# Using `ansible.windows` and Companion Collections

## 1. The Role of Collections in Windows Automation

Ansible can manage Windows machines from a **control node** running Ansible over properly configured WinRM, PowerShell Remoting Protocol (PSRP), or SSH. Playbooks still use YAML, inventories, Jinja2 variables, and desired-state principles just like managing Linux, but **modules operating on Windows must match Windows**: services are managed by the Service Control Manager, files use Windows paths and ACLs, the registry replaces many configuration files, and installing OS features has its own mechanism.

In the **Windows** chapter of the infrastructure configuration automation path with Ansible, `ansible.windows` is the primary collection for common Windows tasks. Companion collections provide deeper capabilities such as directory synchronization with Robocopy, software installation via Chocolatey, or managing Active Directory objects. Choosing the right collection lets you deploy identical configurations across many machines consistently, verifiably, and reproducibly through roles.

After this lesson, you will know how to:

1. Distinguish `ansible-core`, `ansible.windows`, and related collections.
2. Search for, install, pin versions of, and inspect modules by **Fully Qualified Collection Name (FQCN)**.
3. Connect to a Windows inventory over WinRM HTTPS, verify connectivity, and protect secrets with Ansible Vault.
4. Write a Windows Server configuration playbook using `win_feature`, `win_file`, `win_template`, `win_service`, and `win_reboot`.
5. Choose `community.windows`, `chocolatey.chocolatey`, or `microsoft.ad` when requirements go beyond core modules.
6. Recognize risks around compatibility, reboots, authentication, check mode, and troubleshooting in fleet operations.

## 2. Distinguishing Ansible Core, Connections, and Collections

A Windows execution flow involves three distinct layers:

```mermaid
flowchart TD
    A[Control node: ansible-core + Python] --> B[Inventory, playbook, variables, Vault]
    B --> C[Connection plugin: winrm / psrp / ssh]
    C --> D[Windows managed node: PowerShell + proper permissions]
    E[Collections: ansible.windows, community.windows, chocolatey.chocolatey, microsoft.ad] --> A
    D --> F[Windows features, files, services, registry, AD]
```

- **`ansible-core`** provides the playbook executor, inventory, template engine, and connection plugins such as `ansible.builtin.winrm` or `ansible.builtin.psrp`. The control node needs the corresponding Python library for each connection type.
- **`ansible.windows`** contains many modules and plugins for managing Windows. It is a separate collection and is not bundled inside the minimal `ansible-core` package; the full community Ansible package may already include it.
- **Managed Windows nodes** process tasks using PowerShell and Windows APIs; standard Windows modules do not require Python on the host like many Linux modules do. Individual modules may have additional requirements for PowerShell, Windows features, or libraries.
- **Companion collections** have their own namespaces, release lifecycles, and support requirements. Collections must be installed in the **environment actually running `ansible-playbook`**, including the execution environment when using Controller/AWX.

Example task installing the IIS feature using the FQCN `ansible.windows.win_feature`:

```yaml
- name: Bao dam IIS duoc cai tren Windows Server
  ansible.windows.win_feature:
    name: Web-Server
    state: present
```

Here `ansible` is the namespace, `windows` is the collection name, and `win_feature` is the module. Writing the full name unambiguously identifies the module when multiple collections provide similar modules or when content moves between collections across versions.

## 3. Map of Commonly Used Windows Collections

| Collection | Suitable tasks | Representative modules | Notable requirements |
|---|---|---|---|
| `ansible.windows` | Managing Windows files, services, features, registry, updates, PowerShell | `win_file`, `win_copy`, `win_template`, `win_feature`, `win_service`, `win_regedit`, `win_updates`, `win_reboot` | Collection version must be compatible with `ansible-core` and Windows version |
| `community.windows` | Community features or specialized system utilities | `win_robocopy`, `win_psmodule`, `win_unzip`, `win_pester` | Check each module's documentation, maintenance status, and dependencies |
| `chocolatey.chocolatey` | Software management via Chocolatey | `win_chocolatey`, `win_chocolatey_source`, `win_chocolatey_config` | Depends on Chocolatey, package feeds, software policy, and install rights |
| `microsoft.ad` | Managing Active Directory objects and configuration | `user`, `group`, `computer`, `domain`, `domain_controller` | Requires an AD environment, the `ActiveDirectory` PowerShell module, and appropriate permissions |

**Some identically named modules appear in multiple collections.** For instance, documentation for current versions may list `win_firewall_rule` or `win_scheduled_task` under different namespaces. When maintaining older playbooks, do not assume a short name points where you expect: inspect `ansible-doc` by FQCN and review the migration guide for the version you are running.

### Choosing by use case

| Requirement | Initial choice | Why? |
|---|---|---|
| Create folder `C:\ProgramData\Demo`, copy configuration | `ansible.windows.win_file`, `ansible.windows.win_copy` | Modules understand Windows filesystem semantics |
| Render a configuration file with Jinja2 variables | `ansible.windows.win_template` | Renders template on control node and transfers to Windows |
| Install IIS on Windows Server | `ansible.windows.win_feature` | Manages Windows Server Roles/Features |
| Install an available MSI | `ansible.windows.win_package` | Interacts with Windows installers; needs proper package identifier |
| Install tools from an approved Chocolatey feed | `chocolatey.chocolatey.win_chocolatey` | Manages packages via Chocolatey |
| Synchronize two folders locally on Windows | `community.windows.win_robocopy` | Uses Robocopy on the target host |
| Create/modify users in Active Directory | `microsoft.ad.user` | Manages AD objects, distinct from local users |
| Create local users on a Windows machine | `ansible.windows.win_user` | Does not create AD domain accounts |

## 4. Preparing the Control Node and Installing Collections

Assume a Linux control node or a supported Ansible runtime environment with Python and network access to the collection source. The target Windows host must be a supported Windows version with compatible PowerShell, configured WinRM/PSRP or SSH listeners, firewall rules, and access rights. Examples in this lesson use **WinRM over HTTPS** on port 5986.

### 4.1. Checking available versions and modules

```bash
# View Ansible and ansible-core version on the control node.
ansible --version

# List installed collections across searchable paths.
ansible-galaxy collection list

# Check module documentation; errors if collection is missing.
ansible-doc -t module ansible.windows.win_feature

# View the WinRM connection plugin and its options.
ansible-doc -t connection ansible.builtin.winrm
```

Do not use `ansible-galaxy collection list` to search the Internet: it lists **already installed** collections. To look up releases and documentation, use [Ansible Galaxy](https://galaxy.ansible.com) or your organization's designated Automation Hub. Then check compatibility requirements for each version.

### 4.2. Installing required collections

```bash
# Install collections individually if missing from the environment.
ansible-galaxy collection install ansible.windows
ansible-galaxy collection install community.windows
ansible-galaxy collection install chocolatey.chocolatey
ansible-galaxy collection install microsoft.ad
```

The commands above suit exploration or lab work. They do not pin versions; in enterprise deployments, use a `requirements.yml` approved by the operations team:

```yaml
# requirements.yml - version numbers only illustrate a looked-up set.
---
collections:
  - name: ansible.windows
    version: '3.9.2'
  - name: community.windows
    version: '3.3.0'
  - name: chocolatey.chocolatey
    version: '1.6.0'
  - name: microsoft.ad
    version: '1.12.1'
```

The example versions were taken from collection documentation pages at the time of writing; **they are not guaranteed to be the latest, compatible with every `ansible-core`, or approved by your organization**. In real work, substitute a set of versions tested together and pin those exact versions. List only collections the project actually uses to minimize dependencies.

```bash
ansible-galaxy collection install -r requirements.yml
ansible-galaxy collection list

# Verify paths and docs for specific modules.
ansible-doc -t module ansible.windows.win_template
ansible-doc -t module community.windows.win_robocopy
ansible-doc -t module chocolatey.chocolatey.win_chocolatey
ansible-doc -t module microsoft.ad.user
```

If machines lack Internet access, install via an internal registry, Automation Hub, or approved collection artifacts. A collection can exist in multiple paths or across different execution environment images; verify **which version the runtime actually loads**, rather than relying on what was downloaded on a personal workstation.

### 4.3. Libraries for Windows connections

The `winrm` connection plugin runs on the control node and requires the **`pywinrm`** library; `psrp` requires **`pypsrp`**. These Python packages are separate from Ansible collections and do not appear automatically just by installing `ansible.windows`.

```bash
# Illustrative commands inside Ansible's Python environment.
python -m pip install pywinrm

# If using PSRP, install the matching dependency instead of relying on pywinrm.
python -m pip install pypsrp
```

In a standard setup, pin Python dependency versions, use a virtual environment or execution environment, and meet authentication requirements (such as Kerberos) per system documentation. Do not install ad-hoc packages into the global system Python on the control node.

## 5. Windows Inventory and Protecting Login Credentials

Project example:

```text
windows-ansible/
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       └── windows/
│           └── vault.yml       # File encrypted with Ansible Vault
├── templates/
│   └── banner.txt.j2
├── playbooks/
│   └── windows-baseline.yml
└── requirements.yml
```

Sample inventory using a Windows domain account with NTLM over HTTPS:

```yaml
# inventory/hosts.yml
---
all:
  children:
    windows:
      hosts:
        win01.example.test:
          ansible_host: 192.0.2.40
        win02.example.test:
          ansible_host: 192.0.2.41
      vars:
        ansible_connection: ansible.builtin.winrm
        ansible_port: 5986
        ansible_winrm_scheme: https
        ansible_winrm_transport: ntlm
        ansible_winrm_server_cert_validation: validate
        ansible_user: 'LAB\svc_ansible'
        ansible_password: '{{ vault_windows_password }}'
```

Hostnames, documentation-range IPs, and the `LAB` domain are all examples; real systems require valid DNS/addresses, users, certificates, and WinRM policies. The `vault_windows_password` variable must be loaded from the encrypted file `inventory/group_vars/windows/vault.yml` or supplied via an equivalent secrets management mechanism. Do not commit plaintext passwords in the inventory.

To create secret variables with Ansible Vault without creating a plaintext file in the repo:

```bash
ansible-vault create --vault-id windows@prompt inventory/group_vars/windows/vault.yml
```

In the Vault editor, enter YAML structured as follows and save it encrypted:

```yaml
# Logical content before encryption; do not store separately in plaintext.
vault_windows_password: '<mat-khau-duoc-cap-tu-kho-bi-mat>'
```

Then test connectivity:

```bash
ansible -i inventory/hosts.yml windows \
  -m ansible.windows.win_ping \
  --vault-id windows@prompt
```

`win_ping` checks connectivity and Windows module execution; it is **not an ICMP ping packet**. If it fails, inspect the WinRM HTTPS listener, server certificate, network/firewall, authentication, and Python libraries on the control node in order. Do not fix certificate errors by disabling TLS verification in production.

**Kerberos, NTLM, CredSSP, and PSRP:** With a domain and matching policy, Kerberos is usually a strong choice for authentication; NTLM can work in some cases but requires a protected connection. CredSSP/credential delegation should only be enabled when second-hop resource access is required and risks have been assessed. If using `psrp`, switch `ansible_connection` and configuration variables to match the `ansible.builtin.psrp` plugin; do not copy `ansible_winrm_*` parameters straight to PSRP without reading plugin docs. SSH is also an option on supported versions, provided OpenSSH and the PowerShell shell are configured properly.

## 6. Practice Exercise: A Complete Windows Server Playbook

**Lab objective:** On an authorized Windows Server group, create a data directory, generate a status file from Jinja2, ensure IIS Web Server is installed, start the IIS service, and handle a reboot if Windows reports one is needed. The exercise uses `ansible.windows` and the inventory from Section 5. Do not run this playbook verbatim on Windows 10/11 because `win_feature` is for Windows Server.

### 6.1. Preparing the template

```jinja2
{# templates/banner.txt.j2 #}
Managed by Ansible
Machine: {{ inventory_hostname }}
Environment: {{ windows_lab_environment }}
Release label: {{ windows_lab_release }}
```

The template file lives on the control node. The `win_template` module renders Jinja2 variables before transferring the output file to Windows. Values such as release, port, or service name can come from inventory or role defaults; secret values must still be protected with Vault or a secret store.

### 6.2. Configuration and state-verification playbook

```yaml
# playbooks/windows-baseline.yml
---
- name: Cau hinh Windows Server theo nhom nho
  hosts: windows
  gather_facts: false
  serial: 1
  vars:
    windows_lab_environment: training
    windows_lab_release: '1.0.0'
    windows_lab_data_dir: 'C:\ProgramData\AnsibleLab'

  tasks:
    - name: Kiem tra ket noi Windows
      ansible.windows.win_ping:

    - name: Tao thu muc du lieu cua lab
      ansible.windows.win_file:
        path: '{{ windows_lab_data_dir }}'
        state: directory

    - name: Ket xuat tep trang thai qua Jinja2
      ansible.windows.win_template:
        src: ../templates/banner.txt.j2
        dest: '{{ windows_lab_data_dir }}\banner.txt'

    - name: Cai Windows Server feature IIS
      ansible.windows.win_feature:
        name: Web-Server
        state: present
      register: iis_feature_result

    - name: Khoi dong lai neu IIS yeu cau
      ansible.windows.win_reboot:
        reboot_timeout: 1800
      when: iis_feature_result.reboot_required | default(false)

    - name: Dam bao dich vu IIS dang chay va tu khoi dong
      ansible.windows.win_service:
        name: W3SVC
        state: started
        start_mode: auto

    - name: Doc thong tin dich vu IIS sau trien khai
      ansible.windows.win_service_info:
        name: W3SVC
      register: iis_service_info

    - name: Xac nhan IIS service dang hoat dong
      ansible.builtin.assert:
        that:
          - iis_service_info.exists
          - iis_service_info.services[0].state == 'started'
        fail_msg: 'Dich vu W3SVC khong o trang thai started'
```

The parts of the playbook work together as follows:

1. `win_ping` confirms Ansible can invoke a module on Windows. It does not test ICMP.
2. `win_file` ensures the directory exists; `win_template` manages the file content via Jinja2 variables. Windows paths are placed in YAML single quotes so `\` is not interpreted as a double-quoted escape sequence.
3. `win_feature` installs the `Web-Server` role/feature (**Windows Server only**) and returns a `reboot_required` flag if Windows requires a restart.
4. `win_reboot` is invoked when needed and waits until the machine accepts connections again. For slow-booting machines, consider `post_reboot_delay` and dependent service checks.
5. `win_service` sets `W3SVC` to `started` with automatic startup. `win_service_info` + `assert` confirm the final state.
6. `serial: 1` processes one host at a time, reducing impact compared to configuring all Windows Servers simultaneously. In real deployments, use canary groups, maintenance windows, and application health checks.

This illustrative playbook requires administrative privileges to install IIS and manage services. It does not configure site content, HTTPS certificates, or firewall rules to expose an application; those belong in separate playbooks/roles aligned with policy.

### 6.3. Testing and running

```bash
# Check syntax before using credentials and connecting to targets.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --syntax-check

# Preview changes; remember some Windows modules only partially support check mode.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt --check

# Run against a lab Windows Server after reviewing changes.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt

# Re-run to verify idempotency.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt
```

Although many state-based modules are **idempotent**, do not assume every Windows task fully supports `--check`. Tasks that depend on a file or feature created earlier in the play may fail during an initial `--check` run. After a valid real run, inspect `changed`, reboot tasks, and service status on a repeat run. Run in a lab or an approved maintenance window before expanding the inventory.

## 7. Core Windows Modules and Choosing the Right One

| Need | Module from `ansible.windows` | Notes |
|---|---|---|
| Test connectivity | `win_ping` | Not an ICMP network ping |
| Gather Windows facts | `setup` | Available when `gather_facts` is enabled; overhead depends on host |
| Create/delete folder or file | `win_file` | Not identical to all options of `ansible.builtin.file` |
| Copy static file from controller | `win_copy` | Pick `win_template` if content needs Jinja2 |
| Generate config file from variables | `win_template` | Watch encoding, CRLF, and Windows paths |
| Download HTTP(S) file directly on Windows | `win_get_url` | Windows host must reach URL and have access rights |
| Install detectable MSI/EXE | `win_package` | Verify silent install flags and product identifier |
| Install Windows Server Features | `win_feature` | Do not use in place of Windows client optional features |
| Manage services | `win_service`, `win_service_info` | `started` differs from `restarted`; avoid unconditional restarts |
| Modify registry | `win_regedit`, `win_reg_stat` | Check data type and hive before writing |
| Manage local users or groups | `win_user`, `win_group` | Does not replace Active Directory management modules |
| Windows patches | `win_updates` | Can take significant time and require reboots |
| Reboot host | `win_reboot` | Manages waiting for connectivity after reboot |
| Run custom PowerShell | `win_powershell` | Produces structured output; set `changed` explicitly if needed |
| Run program/command | `win_command`, `win_shell` | Use only when no suitable state module exists |

### `win_copy` vs. `win_template`

```yaml
- name: Chep tep tinh vao may Windows
  ansible.windows.win_copy:
    src: ../files/readme.txt
    dest: 'C:\ProgramData\AnsibleLab\readme.txt'

- name: Ket xuat cau hinh co bien Jinja2
  ansible.windows.win_template:
    src: ../templates/banner.txt.j2
    dest: 'C:\ProgramData\AnsibleLab\banner.txt'
```

In this example, `src` is a path **relative to the playbook** (or resolved via role search rules if inside a role). Prepare `files/readme.txt` if running the snippet. `win_copy` normally copies from the control node to Windows; with `remote_src: true`, the source is read directly on Windows. For large files, consider downloading directly with `win_get_url` to avoid transferring over WinRM when network access permits.

### `win_powershell` and read-only operations

```yaml
- name: Doc trang thai W3SVC ma khong bao thay doi
  ansible.windows.win_powershell:
    script: |
      $Ansible.Changed = $false
      Get-Service -Name W3SVC | Select-Object Name, Status
  register: powershell_service_result
```

`win_powershell` is well suited when you need PowerShell logic and structured output. For query-only scripts, set `$Ansible.Changed = $false` so the task does not always report changed. If the script has side effects, design conditions, input validation, and `changed`/`failed` handling carefully; prefer a dedicated module whenever one already supports your goal.

### Windows Updates that may require reboot

```yaml
# Task minh hoa cho maintenance window rieng, KHONG mac dinh chay moi lan deploy.
- name: Cai cac ban va bao mat duoc Windows Update cung cap
  ansible.windows.win_updates:
    category_names:
      - SecurityUpdates
      - CriticalUpdates
    state: installed
    reboot: true
```

This module uses the update service configured on the machine (Windows Update/Microsoft Update/WSUS...). `reboot: true` allows the module to handle reboots itself as needed and may lengthen job runtime. Patching requires a maintenance window, approval workflow, suitable update sources, and post-reboot health checks. WinRM imposes restrictions on certain APIs and installers; consult Ansible's Windows documentation if an operation is blocked despite admin privileges.

## 8. `community.windows`: Extended Functionality and Sync Scenarios

When core modules do not cover a need, check `community.windows`. For example, **Robocopy** is useful when syncing between **two paths on the Windows host itself**:

```yaml
- name: Dong bo tep tu thu muc staging sang thu muc ung dung
  community.windows.win_robocopy:
    src: 'C:\AnsibleStaging\Content'
    dest: 'C:\App\Content'
    recurse: true
```

This module runs Robocopy on the Windows target; it **does not transfer data from the control node** like `win_copy`. The `purge: true` option can delete destination files absent from the source, so use it only with an explicit requirement and after verifying the destination path. For PowerShell modules, Pester testing, or ZIP handling, look into `community.windows.win_psmodule`, `community.windows.win_pester`, and `community.windows.win_unzip` in the docs for your installed collection version.

**Note on migration and duplicate names:** Do not rely on short names like `win_scheduled_task` or `win_firewall_rule` without a namespace. Some versions/ecosystems have corresponding modules in both `ansible.windows` and `community.windows`; use the FQCN supported in your pinned version set and inspect changes when upgrading.

## 9. `chocolatey.chocolatey`: Managing Software from Feeds

Windows Servers may need utility tools like 7-Zip or Git. If your organization uses **Chocolatey**, `chocolatey.chocolatey.win_chocolatey` can manage package state and package sources through approved feeds.

```yaml
# Giai doan nay gia dinh Chocolatey da duoc cai va source ten internal_repo da duoc cau hinh.
- name: Dam bao goi 7zip co mat tu Chocolatey feed noi bo
  chocolatey.chocolatey.win_chocolatey:
    name: 7zip
    state: present
    source: internal_repo
```

The example intentionally uses `internal_repo`, assuming it is already configured on the host; replace it with the source name created by your administrators. The module can bootstrap Chocolatey if not installed, but in enterprise environments you must govern the **bootstrap source, install permissions, checksums, licensing, and proxies** before allowing execution. Do not pull packages from public feeds automatically if organizational policy mandates an internal repository.

`state: present` ensures the package is installed according to Chocolatey semantics, which does not mean always upgrading to the newest release; `state: latest` can alter hosts as new versions appear and should be controlled separately. If you only have an MSI/EXE and do not use Chocolatey, prefer `ansible.windows.win_package` with proper parameters and state.

## 10. `microsoft.ad`: Managing Objects in Active Directory

`microsoft.ad` is designed for Active Directory operations (users, groups, computers, domains/controllers). Do not confuse it with `ansible.windows.win_user`, which manages **local accounts** on a single Windows machine.

Example creating a lab account in an existing OU:

```yaml
# Chi chay trong domain lab duoc phep, va OU=Training phai ton tai.
- name: Dam bao tai khoan AD lab ton tai
  microsoft.ad.user:
    identity: svc_training_app
    path: 'OU=Training,DC=example,DC=test'
    password: '{{ vault_ad_lab_password }}'
    state: present
  no_log: true
```

This snippet affects a real directory: use it only in an authorized environment with a protected `vault_ad_lab_password` variable. `microsoft.ad.user` must run on a Windows host that has the **`ActiveDirectory`** PowerShell module and appropriate AD permissions. If executed on a member server rather than a domain controller, credential delegation or separate AD authentication settings may be needed per module requirements. The WinRM connection password, AD operation password, and Vault secret may be **three distinct credentials**.

AD modules/roles that previously lived in older collections may have moved namespaces. When upgrading, review the official migration guide and check FQCNs, parameters, idempotency behavior, and target environment before running changes against a real domain.

## 11. Organizing Windows Collections into Shared Roles and Playbooks

Across many machines and environments, group configurations with shared responsibilities into **roles**. For example, a `windows_baseline` role can contain tasks to update the registry, ensure directories, configure services, and handle reboots; a separate `iis_webserver` role manages IIS features and site content. The playbook selects host groups and parameters while the role enforces desired state.

```text
windows-ansible/
├── inventory/
├── requirements.yml
├── playbooks/
│   └── site.yml
└── roles/
    └── windows_baseline/
        ├── tasks/
        │   └── main.yml
        ├── handlers/
        │   └── main.yml
        ├── templates/
        │   └── banner.txt.j2
        └── defaults/
            └── main.yml
```

A playbook can invoke the role as follows:

```yaml
---
- name: Quan ly cau hinh Windows
  hosts: windows
  serial: 1
  roles:
    - role: windows_baseline
      windows_baseline_environment: production
```

Inside a role, you can keep **FQCNs** for modules, such as `ansible.windows.win_file`. You can declare `collections:` at the play/role level to shorten module names in some cases, but doing so **does not install collections** and can make module resolution harder to trace as the codebase grows. FQCNs make reviews clearer, especially when combining modules from multiple namespaces.

Variables that operators need to customize—such as application directories, ports, or feature toggles—should live in the role's `defaults/main.yml`. Environment-specific values can live in inventory/`group_vars`. Sensitive variables belong in Vault or a secret manager, and connection permissions must be provisioned separately. Reboot/restart tasks should be conditioned on change results to avoid disrupting services on every run.

### Handlers for restarting services

```yaml
# roles/windows_baseline/tasks/main.yml (doan minh hoa)
- name: Trien khai tep cau hinh cho ung dung Windows
  ansible.windows.win_template:
    src: app.ini.j2
    dest: 'C:\ProgramData\DemoApp\app.ini'
  notify: Restart DemoApp service
```

```yaml
# roles/windows_baseline/handlers/main.yml
- name: Restart DemoApp service
  ansible.windows.win_service:
    name: DemoApp
    state: restarted
```

The example assumes `DemoApp` already exists and the target directory has been created. The handler is notified only when the template task reports `changed`, avoiding unnecessary restarts. If multiple tasks `notify` the same handler within one cycle, Ansible typically runs that handler once at the handler flush point. Do not use `state: restarted` in regular tasks on every play unless needed; unlike `state: started`, `restarted` actively restarts the service.

## 12. Windows Differences to Remember When Using Modules

### 12.1. Paths, quotes, and templates

Windows commonly uses paths such as `C:\ProgramData\App\config.ini`. In YAML, writing such paths in **single quotes** is usually clearer and prevents `\` from being interpreted as an escape sequence inside double quotes. When templates contain JSON/XML, use appropriate Jinja2 filters (`to_json`, proper escaping) and check encoding/BOM and newlines. Not every Windows application accepts the same line endings in configuration files.

### 12.2. Permissions are ACLs, not Unix modes

Do not mechanically apply Linux `owner`, `group`, or `mode: '0644'` parameters to Windows modules. Windows uses ACLs and inheritance; use `ansible.windows.win_acl`, `win_acl_inheritance`, and related modules when you actually need to manage permissions. Changing ACLs can lock service accounts or operators out of folders; verify SIDs, groups, and inheritance before rolling out widely.

### 12.3. Software installation differs from Linux packages

Windows Server Roles/Features (`win_feature`), Windows Optional Features (`win_optional_feature`), MSI/EXE installers (`win_package`), and Chocolatey packages (`win_chocolatey`) are **different resource types**. Do not replace everything with `win_shell` running manual installers. Choose dedicated modules for state awareness, reboot detection, and better error handling. Some installers executed over WinRM may be constrained by non-interactive sessions, tokens, network permissions, or Windows APIs.

### 12.4. Remote sessions and the double-hop problem

For example, Ansible connects to `win01` and then a task on `win01` accesses `\\fileserver\packages`. The credentials used by the WinRM session to log in **are not automatically delegated** to the second machine. This is the double-hop problem. Read the WinRM/PSRP authentication documentation to select suitable credential delegation, or change the design: transfer/copy packages via the control node or a trusted HTTP(S) repository. Do not enable CredSSP or share broad privileged accounts just to bypass a network access error.

### 12.5. Controlling repeat runs

Many modules such as `win_file`, `win_feature`, and `win_service` describe desired state and can be re-run without making changes when the system already matches. By contrast, commands run via `win_shell`/`win_command` may report changed on every run unless constrained. Use dedicated modules, `when`, `changed_when`, `creates` where supported, or check state before executing commands.

## 13. Verification Before Operating Many Machines

Recommended workflow for a Windows change:

```mermaid
flowchart LR
    A[Pin versions and check FQCN docs] --> B[Verify inventory, Vault, WinRM]
    B --> C[--syntax-check and --check]
    C --> D[Run on one lab Windows Server]
    D --> E[Review changed, reboot, service state]
    E --> F[Roll out serially or via canary]
    F --> G[Monitor and verify repeat run]
```

Useful commands:

```bash
# Verify connection and collection before making changes.
ansible -i inventory/hosts.yml windows \
  -m ansible.windows.win_ping --vault-id windows@prompt

# Check playbook syntax validity.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt --syntax-check

# Preview impact within check mode limitations.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt --check

# Actual deployment after approval.
ansible-playbook -i inventory/hosts.yml \
  playbooks/windows-baseline.yml --vault-id windows@prompt
```

`--syntax-check` only validates playbook syntax/parsing; it does not prove you have permission to control Windows. `--check` has per-module limitations and cannot guarantee accurate simulation of reboots, installers, or Windows Update. `--diff` can display configuration files or sensitive values, so consider `no_log` and avoid leaking secrets into stdout/artifacts. After a real run, verify the **final state** using info modules like `win_service_info` as well as application reachability, rather than merely reading task success counts.

For playbooks managing dozens of Windows Servers, start on one lab/canary host, then use `serial`, maintenance windows, reboot timeouts, and health checks. If an installation breaks a service, have a rollback plan for packages/configurations and data; a playbook reporting `ok` does not guarantee the application is serving users.

## 14. Diagnosing Common Errors

| Symptom | Common cause | Verification step |
|---|---|---|
| Cannot find `ansible.windows.win_feature` | Collection not installed, different runtime path, wrong version | `ansible-galaxy collection list`, `ansible-doc -t module ansible.windows.win_feature` |
| `UNREACHABLE` with WinRM | Listener, firewall, DNS, port, TLS, or auth wrong | Check HTTPS:5986 endpoint, CA cert, network, and credentials |
| Error importing `winrm`/`psrp` | Missing Python dependency on control node | Check `pywinrm` or `pypsrp` in Ansible's exact Python environment |
| Kerberos/NTLM auth error | Wrong user/domain, KDC, clock sync, transport method | Check account, policies, DNS, and connection plugin docs |
| `win_ping` succeeds but installer task fails | Permissions, UAC, non-interactive session, double-hop, or dependencies | Check admin rights, installer logs, `become` requirements, and package source |
| `win_feature` reports unsupported | Target is a Windows client or feature unavailable | Check Windows edition and feature name |
| Module reports undefined variable | `group_vars` mismatch, Vault not decrypted, or typo in variable name | Check inventory structure, Vault ID, and variable names; do not print secrets |
| `win_template` produces wrong content | YAML/Jinja2 escaping, CRLF, encoding, or wrong path | Check rendered file and target syntax; review `src` and `dest` |
| Playbook invokes module from wrong collection | Duplicate short names or module moved | Look up FQCN and migration guide; update dependencies and tasks |
| Job stalls after reboot | Timeout expired, WinRM not started yet, or service not ready | Adjust `reboot_timeout`, wait for services to settle, check listener |
| Fails accessing SMB share from host | Double-hop or no credential delegation | Check WinRM policy; use an alternative package source or controlled delegation |
| Second run still marks everything `changed` | Non-idempotent `win_shell` or unconditional restart task | Replace with state modules; check `changed_when` and handlers |

Do not use `ansible.builtin.ping` to test Windows—it is a POSIX host check module; use `ansible.windows.win_ping`. Also do not guess Vault errors when the true problem is TLS certificates or WinRM; divide diagnostics into layers: **collection/runtime → connectivity → authentication → permissions → module → application state**.

## 15. Practice Scenarios and Suggested Answers

### Scenario A — Choosing OS-appropriate modules

**Prompt:** A Linux playbook uses `ansible.builtin.service` and `ansible.builtin.copy`. You need to deploy a similar service and configuration file on Windows Server. Which two module choices fit better?

**Hint:** `ansible.windows.win_service` and `ansible.windows.win_copy` (or `win_template` if Jinja2 is needed). Verify the Windows Service Name, paths, and ACLs instead of copying Linux parameters verbatim.

### Scenario B — FQCNs and colliding collection names

**Prompt:** A legacy role calls `win_firewall_rule` without a namespace; after upgrading collections, the task changes behavior or cannot find the module. How do you determine the fix?

**Hint:** Run `ansible-galaxy collection list`, read `ansible-doc` for candidate FQCNs in `ansible.windows` and `community.windows`, review migration guides, then pin the tested FQCN and version.

### Scenario C — Installing internal software

**Prompt:** Your company has an approved internal Chocolatey feed. You want to install 7-Zip, but you are not allowed to download packages from public feeds. What should you use?

**Hint:** Use `chocolatey.chocolatey.win_chocolatey`, specify `source` pointing to the configured internal feed, and use approved versions. Protect feed access credentials via Vault or the runtime's secrets mechanism.

### Scenario D — Domain accounts vs. local accounts

**Prompt:** An administrator uses `win_user` to create an account, yet a colleague searches for it in Active Directory and cannot find it. Why is it missing?

**Hint:** `ansible.windows.win_user` manages **local** users. To manage directory users, use `microsoft.ad.user` on a Windows host with the AD PowerShell module and sufficient permissions—do not confuse the two scopes.

### Scenario E — WinRM works, share access fails

**Prompt:** `win_ping` succeeds, but a task on `win01` cannot read the UNC share `\\fileserver\deploy`. Is the `ansible.windows` collection broken?

**Hint:** Not enough evidence for that conclusion. Check double-hop and credential delegation, share/NTFS permissions, and authentication policies. You can distribute files via the controller or an authorized HTTP(S) store without widening WinRM privileges.

### Scenario F — Rollout and reboot

**Prompt:** A feature finishes installing and requires a reboot. The playbook runs across 40 Windows Servers concurrently and drops connectivity across the fleet. How should the design change?

**Hint:** Use `register` on the `win_feature` result, conditional `win_reboot`, `serial` in small batches, proper timeouts, and post-reboot health checks; deploy inside a maintenance window.

## 16. Real-Project Application Checklist

- [ ] Selected the right collection for the job: core Windows, community, Chocolatey, or Active Directory.
- [ ] Used FQCNs and checked documentation for the **exact version** loaded.
- [ ] Verified compatibility across `ansible-core`, collections, Windows, and PowerShell.
- [ ] Installed connection plugin Python dependencies on the control node/execution environment.
- [ ] Inventory uses properly configured WinRM/PSRP/SSH, trusted TLS certificates, and least-privilege accounts.
- [ ] Passwords, tokens, and domain credentials are protected with Vault or a secret store; avoided exposing data via debug or diff.
- [ ] Chose `win_file`, `win_template`, `win_service`, `win_feature` properly instead of copying Linux module habits.
- [ ] Checked reboot requirements, idempotency, and check-mode limitations for each module.
- [ ] Software comes from approved sources/package feeds, pinning versions when reproducibility is needed.
- [ ] Tested on lab/canary, rolled out in small batches, and established monitoring and rollback plans after changes.

## 17. Official Documentation References

- [Managing Windows hosts with Ansible](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html) — managed node requirements and Windows connection methods.
- [Windows Remote Management](https://docs.ansible.com/projects/ansible/latest/os_guide/windows_winrm.html) — WinRM, PSRP, authentication, and remote session limitations.
- [Collection `ansible.windows`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/index.html) — catalog of Windows modules and supported versions.
- [Collection `community.windows`](https://docs.ansible.com/projects/ansible/latest/collections/community/windows/index.html) — additional Windows modules.
- [`chocolatey.chocolatey.win_chocolatey`](https://docs.ansible.com/projects/ansible/latest/collections/chocolatey/chocolatey/win_chocolatey_module.html) — software installation via Chocolatey.
- [`microsoft.ad.user`](https://docs.ansible.com/projects/ansible/latest/collections/microsoft/ad/user_module.html) — managing Active Directory accounts, requirements, and connection conditions.
- [`ansible.windows.win_feature`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_feature_module.html) and [`ansible.windows.win_reboot`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_reboot_module.html) — installing Windows Server Features and handling reboots.

The links above point to current Ansible documentation; when a project pins a specific collection release, consult documentation matching that version rather than assuming every new parameter exists in an older environment.

**Conclusion:** `ansible.windows` provides most foundational operations for configuring Windows with Ansible, while `community.windows`, `chocolatey.chocolatey`, and `microsoft.ad` extend automation to specialized needs. Combining **FQCNs, verified versions, secure connection inventories, Vault, idempotent modules, and controlled rollouts** keeps Windows automation consistent across many hosts and reduces risk during system upgrades.
