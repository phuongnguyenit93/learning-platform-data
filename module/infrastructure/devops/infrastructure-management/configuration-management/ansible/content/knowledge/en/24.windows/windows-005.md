# Managing Windows Files, Services, Features, and Software with Ansible

When automating Windows Server, the work does not stop at logging in remotely and running a PowerShell command. Operators must create directories, distribute configuration files, ensure services run in the right state, enable Windows Features, and install clearly versioned software. Ansible provides **Windows-specific modules** to describe these desired states and apply them consistently across many hosts.

This lesson belongs to the **Windows** chapter of the mastering infrastructure configuration management with Ansible learning path. Knowledge of inventories, connections, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, and pre-run change verification will be used to build a repeatable, easily auditable Windows workflow that minimizes unintended changes.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Choose the right module to manage **files/directories**, **Windows Services**, **Windows Features**, and **MSI/EXE software**.
- Distinguish requirements on the **Ansible control node** and the **Windows managed node**, and set up an inventory using WinRM/PSRP appropriately.
- Use `ansible.windows.win_file`, `win_copy`, `win_template`, `win_service`, `win_feature`, `win_package`, and `win_reboot` in a playbook.
- Use `register`, `when` conditions, handlers, checksums, and state checks to avoid redundant operations.
- Plan changes across multiple Windows hosts, handle reboot requirements, verify outcomes, and troubleshoot common errors.

## 2. Preparing the Environment to Control Windows with Ansible

### 2.1. Prerequisites

Ansible typically runs from a Linux/Unix **control node** or an Execution Environment; common Windows modules execute on Windows over **WinRM** or **PSRP**, primarily via PowerShell. Do not assume Windows managed nodes need Python installed like Linux hosts running Python modules over SSH.

Before using the modules in this lesson, prepare:

1. Windows machines with appropriate administrative privileges, PowerShell, and OS versions supported by the modules.
2. Configured and tested WinRM/PSRP connections; use HTTPS with validated certificates when deploying on real networks.
3. An operational account with the necessary permissions for target packages, services, Windows Features, files, and directories.
4. On the control node: `ansible-core`, the `ansible.windows` collection, and the corresponding connection library, such as `pywinrm` for WinRM or `pypsrp` for PSRP.
5. Accounts, passwords, and sensitive configuration data supplied via an appropriate secrets mechanism; do not store plaintext passwords in Git.

Example setup on a control node with an appropriate Python environment:

~~~bash
# Install the collection containing Windows modules
ansible-galaxy collection install ansible.windows

# When choosing WinRM, install the connection dependency in Ansible's Python environment
python -m pip install pywinrm

# Verify modules are found
ansible-doc -t module ansible.windows.win_service
ansible-doc -t module ansible.windows.win_package
~~~

In real projects, declare collection versions via `requirements.yml` and use a managed virtual environment/Execution Environment. If using the PSRP plugin instead of WinRM, prepare and test the corresponding connection library. Installing the collection by itself does not create a WinRM listener or grant permissions on Windows.

### 2.2. Sample inventory

~~~yaml
# inventories/staging/hosts.yml
---
all:
  children:
    windows_web:
      hosts:
        winweb01.example.invalid:
        winweb02.example.invalid:
      vars:
        ansible_connection: winrm
        ansible_port: 5986
        ansible_winrm_scheme: https
        ansible_winrm_transport: ntlm
        ansible_user: 'EXAMPLE\svc_ansible'
        # ansible_password is provided from Vault/secret manager
~~~

This is an illustrative inventory. `.invalid` hostnames are unreachable and must be replaced with real addresses; WinRM HTTPS must be properly configured on the host and trusted by the control node. In a domain environment, consider Kerberos with proper DNS/SPNs. Avoid disabling certificate validation to fix connection errors in production.

After configuring login details and connectivity, test:

~~~bash
ansible -i inventories/staging/hosts.yml windows_web \
  -m ansible.windows.win_ping
~~~

`win_ping` confirms Ansible can run Windows modules over the established connection; it is not an ICMP ping and does not yet guarantee the account holds all permissions needed to install software or configure services.

## 3. Map of Essential Windows Modules

| Requirement | Commonly used module | Primary role |
| --- | --- | --- |
| Create folders, delete paths | `ansible.windows.win_file` | Ensures file/directory state |
| Copy static files | `ansible.windows.win_copy` | Transfers content from controller or uses host source via option |
| Render files with Jinja2 variables | `ansible.windows.win_template` | Renders template on controller and distributes to Windows |
| Inspect file metadata | `ansible.windows.win_stat` | Checks existence, size, attributes, checksum |
| Search files by criteria | `ansible.windows.win_find` | Lists matching objects on target machine |
| Manage NTFS permissions | `ansible.windows.win_acl` | Sets access control entries when needed |
| Manage Windows Services | `ansible.windows.win_service` | Ensures start mode and running/stopped state |
| Read service info | `ansible.windows.win_service_info` | Checks whether service exists and reads returned info |
| Install/remove Windows Server Features | `ansible.windows.win_feature` | Enables/disables Windows Server-level roles/features |
| Install/remove Windows Optional Features | `ansible.windows.win_optional_feature` | Manages optional features appropriate to the OS |
| Install/remove supported MSI, MSP, EXE packages | `ansible.windows.win_package` | Installs software based on package metadata |
| Download files from URL to Windows | `ansible.windows.win_get_url` | Downloads installers/artifacts and verifies checksum |
| Controlled Windows reboot | `ansible.windows.win_reboot` | Reboots and waits for connectivity and system readiness |

The modules in this table belong to the `ansible.windows` collection; installation methods using other package managers, such as Chocolatey, live in separate collections and require their corresponding dependencies. Fully qualified names (FQCNs) make module origins explicit in playbooks and reduce confusion.

## 4. Managing Windows Files and Directories

### 4.1. Creating directories with `win_file`

~~~yaml
- name: Create Widget data directory
  ansible.windows.win_file:
    path: 'C:\ProgramData\Widget'
    state: directory
~~~

`state: directory` ensures the directory exists; running it again when the state is already right normally produces no change. To remove a path, `state: absent` can delete the target data and must be tightly controlled. Especially avoid dynamically computed paths that have not been validated.

Difference from `ansible.builtin.file` on Linux: read the parameters of **`win_file`**. For instance, `state: file` verifies that a file already exists and **is not a way to create new empty file content**; to create content, use `win_copy` or `win_template`.

### 4.2. Distributing static files with `win_copy`

~~~yaml
- name: Copy static config file to Windows
  ansible.windows.win_copy:
    src: files/widget-logging.ini
    dest: 'C:\ProgramData\Widget\logging.ini'
    backup: true
~~~

Normally `src` is a file on the controller, and `dest` is a path on the Windows host. `backup: true` can keep a copy of prior contents to aid investigation or recovery. Depending on the case, when the source already exists on the Windows host, check the `remote_src` option in the module documentation.

### 4.3. Rendering dynamic configs with `win_template`

Suppose each host group uses a different port. Create a template in the corresponding role/playbook folder:

~~~ini
; templates/widget.ini.j2
[server]
port={{ widget_port }}
environment={{ widget_environment }}
~~~

Rendering task:

~~~yaml
- name: Render environment-specific app config
  ansible.windows.win_template:
    src: templates/widget.ini.j2
    dest: 'C:\ProgramData\Widget\widget.ini'
    backup: true
    newline_sequence: '\r\n'
~~~

Values for `widget_port` and `widget_environment` can come from `group_vars` or role vars. Jinja2 is normally rendered on the controller side, and the resulting content is transferred to Windows. For files containing secrets, evaluate `no_log: true`, ACLs on the target file, and risks when enabling `--diff`.

### 4.4. Checking files before/after operations

~~~yaml
- name: Check that config file exists
  ansible.windows.win_stat:
    path: 'C:\ProgramData\Widget\widget.ini'
  register: widget_file_info

- name: Assert config file exists
  ansible.builtin.assert:
    that:
      - widget_file_info.stat.exists
    fail_msg: "widget.ini not found on Windows host"
~~~

`win_stat` checks existence or retrieves metadata; `win_find` is used when searching for multiple files. To handle NTFS permissions, use `win_acl` and inspect inheritance/ownership, especially for folders containing credentials. A file's existence does not prove the application can read it under its service account.

**YAML path note:** prefer single-quoted strings such as `'C:\ProgramData\Widget'` so backslashes are not interpreted as double-quoted escape sequences. Be careful with spaces, UNC paths, and access policies when reaching network shares.

## 5. Managing Windows Services

A Windows Service is a process managed by the Service Control Manager. This is a different layer from **Windows Features** and **installation packages**: a service usually exists only after the associated feature or software is installed.

Example managing the IIS web service:

~~~yaml
- name: Ensure IIS service is running and starts automatically
  ansible.windows.win_service:
    name: W3SVC
    start_mode: auto
    state: started
~~~

`W3SVC` is the **service name** of the World Wide Web Publishing Service, not the friendly display name shown in the Services UI. Run this task only after IIS has been installed via the appropriate Windows Server Feature.

Common state values:

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `state: started` | Ensures the service is running | Does not force a restart if already running |
| `state: stopped` | Ensures the service is stopped | May impact dependent services |
| `state: restarted` | Requests a service restart | Use conditionally, such as via a handler |
| `start_mode: auto` | Starts automatically with the system | Distinct from whether it is running right now |
| `start_mode: disabled` | Prevents the service from starting | Must assess dependency impact |

### 5.1. Using a handler when configuration changes

~~~yaml
tasks:
  - name: Update Widget service configuration
    ansible.windows.win_template:
      src: templates/widget.ini.j2
      dest: 'C:\ProgramData\Widget\widget.ini'
    notify: Restart WidgetService

handlers:
  - name: Restart WidgetService
    ansible.windows.win_service:
      name: WidgetService
      state: restarted
~~~

This is a **structural snippet of a task/handler inside a play or role**, not a complete playbook. `WidgetService` is a hypothetical service name created by an installer; verify the real name before use. A handler runs only when the notifying task reports changed, avoiding unconditional restarts on every run.

### 5.2. Checking whether a service exists

~~~yaml
- name: Read IIS service info
  ansible.windows.win_service_info:
    name: W3SVC
  register: iis_service_info

- name: Ensure IIS service exists
  ansible.builtin.assert:
    that:
      - iis_service_info.exists
    fail_msg: "W3SVC is not installed on Windows host"
~~~

If the service does not exist, install the corresponding feature/package rather than simply retrying `win_service`. If the service is running yet the application does not respond, check logs, configuration, ports, firewall, and dependencies; a `Running` state alone is not enough to prove application health checks pass.

## 6. Managing Windows Features

Windows Features are optional OS components, such as the Web Server (IIS) role on Windows Server. Distinguish:

- **Windows Server Feature/Role:** managed with `ansible.windows.win_feature`, typically using feature names like `Web-Server` or `Web-Mgmt-Tools`.
- **Windows Optional Feature:** managed with `ansible.windows.win_optional_feature` on supported Windows editions; feature names and distribution vary by OS.
- **Application software:** managed with `win_package`, a package manager, or a suitable deployment tool.

Example installing IIS on Windows Server:

~~~yaml
- name: Ensure IIS is installed
  ansible.windows.win_feature:
    name: Web-Server
    state: present
    include_management_tools: true
  register: iis_feature_result
~~~

The name `Web-Server` applies to Windows Server editions that include Server Manager. Check availability with PowerShell on a Windows Server host:

~~~powershell
Get-WindowsFeature -Name Web-Server
~~~

Do not mechanically apply `win_feature: name: Web-Server` to Windows clients; when enabling an optional component on a client OS, look up the exact feature name and use the module/approach appropriate for that OS version.

### 6.1. Rebooting after enabling a feature

Some Windows changes return `reboot_required`. Manage the restart before tasks that depend on the new feature:

~~~yaml
- name: Reboot if feature installation requires it
  ansible.windows.win_reboot:
    reboot_timeout: 1800
  when: iis_feature_result.reboot_required | default(false)
~~~

`win_reboot` initiates a reboot and waits for the host to reconnect using Ansible's mechanism; `reboot_timeout` must suit the environment and the time Windows takes to finish booting. Restarting disrupts service, so use `serial`, maintenance windows, and traffic draining if the host serves users.

### 6.2. Do not confuse Windows Features with Windows Update

`win_feature` enables/disables built-in components within Windows Server feature management. It is not a general-purpose tool for Windows security patching. OS patching typically needs its own workflow with `ansible.windows.win_updates`, update source policies, reboot schedules, and corresponding risk controls.

## 7. Installing and Removing Software with `win_package`

On Windows, software may be distributed as MSI, MSP, EXE, or other packaging formats. `ansible.windows.win_package` supports many common Windows installer formats, but **installed-state detection, silent arguments, and exit codes depend on the installer type**.

### 7.1. Downloading a checksum-verified package

~~~yaml
- name: Create staging directory for installers
  ansible.windows.win_file:
    path: 'C:\Staging'
    state: directory

- name: Download MSI from artifact repository
  ansible.windows.win_get_url:
    url: "{{ widget_agent_url }}"
    dest: 'C:\Staging\widget-agent.msi'
    checksum: "{{ widget_agent_sha256 }}"
    checksum_algorithm: sha256
~~~

Both variables must come from a trusted release manifest. **A checksum detects mismatched content**, yet if the checksum itself comes from a tampered source it does not prove publisher authenticity. In high-assurance environments, also verify digital signatures, download sources, and software approval policies.

### 7.2. Installing an MSI via `win_package`

~~~yaml
- name: Ensure Widget Agent MSI is installed
  ansible.windows.win_package:
    path: 'C:\Staging\widget-agent.msi'
    state: present
  register: widget_package_result

- name: Reboot if installer requests it
  ansible.windows.win_reboot:
    reboot_timeout: 1800
  when: widget_package_result.reboot_required | default(false)
~~~

For valid MSIs, Windows Installer embeds metadata such as ProductCode to help detect installed state; the module can use MSI metadata where appropriate. Some installers return a reboot-required exit code such as `3010`; do not treat installation completion as system readiness if the module reports `reboot_required`.

**For EXEs**, especially custom installers, consult vendor documentation for **silent arguments**, installed-state detection, and exit codes. You often must supply `product_id` or a detection mechanism such as `creates_path`/`creates_service`; otherwise the playbook risks reinstalling on every run.

Formal example for an EXE (use only after verifying parameters with the vendor):

~~~yaml
- name: Install application from EXE installer in silent mode
  ansible.windows.win_package:
    path: 'C:\Staging\vendor-setup.exe'
    arguments: /quiet /norestart
    product_id: '{11111111-2222-3333-4444-555555555555}'
    state: present
~~~

The GUID and filename above are **syntax placeholders**, not a real ProductCode. `/quiet /norestart` is also not universal across all EXE installers. Replace them with values valid for the exact product; an installer lacking silent mode support may launch a UI or hang the task.

### 7.3. Uninstalling

To remove software, `win_package` uses `state: absent` with a suitable identifier. Verify the product code and uninstall behavior on a test host before applying broadly:

~~~yaml
- name: Uninstall package by verified ProductCode
  ansible.windows.win_package:
    product_id: "{{ widget_product_code }}"
    state: absent
~~~

Here `widget_product_code` must come from valid metadata of the software to remove. Do not use the dummy GUID from the earlier example to uninstall any package.

### 7.4. Package managers like Chocolatey

If the enterprise uses Chocolatey, its package management modules live in the **`chocolatey.chocolatey` collection**, such as `chocolatey.chocolatey.win_chocolatey`; requirements for the Chocolatey client, sources, authentication, and module versions must be satisfied separately.

~~~yaml
- name: Ensure package is installed via Chocolatey
  chocolatey.chocolatey.win_chocolatey:
    name: git
    state: present
~~~

This is an **alternative approach when the organization has standardized on Chocolatey**. Do not mix manual MSIs and multiple package managers uncontrollably for the same product, as that can cause version-detection, upgrade, or uninstall conflicts.

## 8. Integrated Playbook Example: Preparing Two Windows Web Servers

Suppose the operations team needs to install IIS, create a config directory, install Widget Agent from an MSI, and ensure the IIS service is running. Machines are configured via the `windows_web` inventory with WinRM HTTPS and secure credentials.

Non-secret release settings can live in `group_vars` or pipeline variables:

~~~yaml
# Example variables; replace URL and SHA-256 from real manifest
widget_agent_url: 'https://artifacts.example.invalid/widget-agent/2.4.1/widget-agent.msi'
widget_agent_sha256: 'THAY_BANG_SHA256_64_KY_TU_HEX'
widget_environment: staging
widget_port: 8080
~~~

In this YAML example, the digest is an **invalid placeholder** to avoid implying the sample package can be verified. Run only after replacing the URL/digest with a trusted artifact source and verifying vendor requirements.

Create `playbooks/windows-web.yml`:

~~~yaml
---
- name: Configure IIS and Widget Agent for Windows Web Servers
  hosts: windows_web
  gather_facts: false
  serial: 1

  tasks:
    - name: Validate artifact metadata before applying
      ansible.builtin.assert:
        that:
          - (widget_agent_url | default('')) | length > 0
          - (widget_agent_sha256 | default('')) is match('^[0-9a-fA-F]{64}$')
        fail_msg: "Valid Widget Agent URL and SHA-256 are required"

    - name: Create application directory
      ansible.windows.win_file:
        path: 'C:\ProgramData\Widget'
        state: directory

    - name: Create staging directory
      ansible.windows.win_file:
        path: 'C:\Staging'
        state: directory

    - name: Render configuration from template
      ansible.windows.win_template:
        src: templates/widget.ini.j2
        dest: 'C:\ProgramData\Widget\widget.ini'
        backup: true

    - name: Install IIS
      ansible.windows.win_feature:
        name: Web-Server
        state: present
        include_management_tools: true
      register: iis_feature

    - name: Reboot if IIS requires it
      ansible.windows.win_reboot:
        reboot_timeout: 1800
      when: iis_feature.reboot_required | default(false)

    - name: Download Widget Agent MSI and verify checksum
      ansible.windows.win_get_url:
        url: "{{ widget_agent_url }}"
        dest: 'C:\Staging\widget-agent.msi'
        checksum: "{{ widget_agent_sha256 }}"
        checksum_algorithm: sha256

    - name: Install Widget Agent
      ansible.windows.win_package:
        path: 'C:\Staging\widget-agent.msi'
        state: present
      register: widget_install

    - name: Reboot if Widget Agent requires it
      ansible.windows.win_reboot:
        reboot_timeout: 1800
      when: widget_install.reboot_required | default(false)

    - name: Ensure IIS service is running
      ansible.windows.win_service:
        name: W3SVC
        state: started
        start_mode: auto

    - name: Read IIS service status
      ansible.windows.win_service_info:
        name: W3SVC
      register: iis_service

    - name: Confirm IIS service exists
      ansible.builtin.assert:
        that:
          - iis_service.exists
        fail_msg: "W3SVC not found after installing IIS"
~~~

The `templates/widget.ini.j2` template can use the content shown in Section 4.3. If running from `playbooks/windows-web.yml`, ensure the template sits where Ansible searches for it, such as `playbooks/templates/widget.ini.j2`, or move the tasks into a role with a matching `templates/` layout.

**Rationale for task order:**

1. Catch release input errors early, before modifying machines.
2. Create directories and render configuration idempotently without unnecessary edits.
3. Install the Windows Feature and reboot conditionally so the host is ready before the next step.
4. Download and verify the MSI; `win_package` installs the software and reports reboot needs.
5. Verify the service last; `serial: 1` limits simultaneous impact across both hosts.

This is an educational architecture example. It does not automatically configure IIS websites, TLS bindings, firewalls, application health checks, or verify the Agent is functioning, because those depend on product requirements and deployment architecture. If a real Widget Agent has its own service, check the service name and manage that specific service with `win_service`.

## 9. Verifying Before and After Applying

Run from a control node with connectivity and a valid secret source:

~~~bash
# Inspect inventory
ansible-inventory -i inventories/staging/hosts.yml --graph

# Check syntax and module resolution
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/windows-web.yml --syntax-check

# Simulate changes where modules support check mode
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/windows-web.yml --check --diff

# Test apply on an approved staging environment
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/windows-web.yml
~~~

`--syntax-check` does not prove WinRM works or that features exist on Windows. `--check` has limitations: simulating IIS/MSI installation does not necessarily create state expected by later tasks, so check mode may not accurately simulate a first-time install flow. `--diff` can also expose sensitive configuration; avoid printing secrets in templates or logs.

After applying, verify on the Windows host with PowerShell using appropriate permissions:

~~~powershell
# Directory and configuration file
Test-Path 'C:\ProgramData\Widget\widget.ini'

# IIS Feature (Windows Server)
Get-WindowsFeature -Name Web-Server

# Service status
Get-Service -Name W3SVC
~~~

For software, besides confirming `win_package` succeeded, verify the **actual installed version**, files/binaries/services created by the installer, signatures if required, and business health checks. Seeing the package name in the installed programs list is not enough to guarantee the service operates correctly.

## 10. Idempotency and Handling Restarts

A good Windows playbook describes the desired state rather than executing install or restart commands unconditionally.

| Task | Expectation when state is already right | Points to verify |
| --- | --- | --- |
| `win_file state: directory` | Does not recreate directory | Permissions/ACLs must be managed separately if needed |
| `win_copy` or `win_template` | Does not re-copy/re-render when content matches | Newlines, encoding, template variables, and backups |
| `win_feature state: present` | Does not reinstall existing feature | Pending reboot scenarios |
| `win_package state: present` | Does not reinstall already-detected software | Installer ProductCode/identifier, EXE detection |
| `win_service state: started` | Does not restart if already running | Start mode and service dependencies |
| `win_service state: restarted` | Restarts on demand | Should attach to a handler when config changes |
| `win_reboot` | Reboots when invoked | Invoke only conditionally on results or maintenance plan |

**Idempotency does not mean zero downtime.** A small change to an IIS feature, service configuration, or MSI can force a restart/reboot. Across multi-host systems, coordinate with load balancers and health checks to avoid taking all machines out of service at once.

## 11. Common Issues and Troubleshooting

| Symptom | First suspect | Resolution |
| --- | --- | --- |
| `win_ping` fails to connect | WinRM listener, DNS, firewall, TLS, credentials | Check port 5986, cert, authentication, reachability |
| Missing `winrm` or `psrp` on controller | Missing Python connection dependency | Install `pywinrm`/`pypsrp` in Ansible's environment |
| "couldn't resolve module" | Missing `ansible.windows` or wrong FQCN | Check `ansible-galaxy collection list`, `ansible-doc`, EE |
| `win_file` runs but config does not appear | Misunderstood `state: file` or missing copy/template | Use `win_copy`/`win_template` to create content |
| Template has wrong newlines/encoding | Line endings, encoding, or Jinja2 syntax | Check `newline_sequence`, encoding, and app reader |
| Cannot edit file or service | Missing permissions/UAC, ACL, file lock | Check account, permissions, ownership, process locking file |
| `win_service` reports name not found | Service not installed yet or wrong service name | Install package/feature first, check `Get-Service` |
| `win_feature` cannot find feature | Wrong Windows edition/feature name | Run `Get-WindowsFeature` on a compatible Windows Server |
| MSI reports success yet needs reboot | Installer exit code requires restart | Read `reboot_required`, schedule and run `win_reboot` |
| EXE re-runs every time | Missing installed-state detection | Verify `product_id` or `creates_path`/`creates_service` |
| CI passes yet second host fails | OS, runtime, policy, or package-source drift | Compare host, permissions, features, TLS, and installer source |
| Service running yet app fails | Dependencies, config, network, port, certificate | Check logs, health endpoint, and actual app state |

Before fixing anything, identify **which step** failed and **which machine** executed that step. For WinRM connection issues, the cause usually lies between controller and Windows; for software or services, it usually lies on the managed node. Avoid fixing problems by widening admin rights or disabling TLS verification without control.

## 12. Security and Multi-Host Operability

### 12.1. Protecting credentials and application secrets

Use Ansible Vault or a secrets management system to provide `ansible_password` and required secrets. Do not put plaintext in public inventories, CLI commands that enter shell history, or widely distributed configuration files. For tasks rendering secrets, evaluate `no_log: true`, NTFS permissions, and whether `--diff` output could expose contents.

### 12.2. Controlling machine modification privileges

Installing Windows Features, Windows Services, and software typically requires elevated privileges. Automation accounts should receive only needed rights and have their actions audited. Group hosts by environment, scope with `--limit`, roll out with `serial`, and review changes before touching production.

### 12.3. Planned reboots

After installing a feature or MSI, inspect the returned result. For machines serving users or critical services, apply sequentially, drain traffic if applicable, reboot, and verify connectivity, services, and health checks before continuing. `win_reboot` only verifies reboot/connectivity per module conditions and does not replace business checks.

### 12.4. Organizing logic into roles

A larger project might use:

~~~text
roles/
├── windows_baseline/          # Directories, ACL, monitoring, settings
├── windows_iis/               # Windows Features, IIS services
└── widget_agent/              # MSI version, config, service, health
~~~

For each role, document input variables clearly (`meta/argument_specs.yml` where appropriate), version details, and reboot conditions. Package modules in collections or use FQCNs when sharing across playbooks/operations teams.

## 13. Applied Scenario

An operations team manages 15 Windows Servers running IIS. Previously, technicians used Remote Desktop to create folders, enable IIS, copy configuration files, and install MSIs. After several months, some machines lacked IIS Management Tools, some ran older Widget Agent builds, and others had divergent configuration.

The team switches to Ansible management:

1. Inventory separates Windows staging and production groups; credentials are managed via a secret store.
2. A baseline role creates directories, applies policy-compliant ACLs, and installs IIS via `win_feature`.
3. An application role distributes templates via `win_template`, pulls the MSI from an artifact repository, verifies SHA-256, and installs via `win_package`.
4. Service and version verification tasks run after conditional reboots; production rolls out with `serial` and service/business checks.
5. When configuration changes are needed, the team edits variable/template sources and re-runs the playbook instead of manually editing individual hosts.

The desired outcome is a **describable, verifiable, and repeatable** configuration state. If a machine drifts, operators identify the relevant module/variable/installer and bring the host back to standard configuration.

## 14. Practice Exercises

1. **Files and directories:** Create `C:\ProgramData\TrainingApp` with `win_file`; distribute a static file and render an INI file with `win_template` using two different variable sets for staging and production. Verify with `win_stat`.
2. **Services:** On a test Windows Server with IIS, use `win_service_info` to inspect the IIS service name and `win_service` to enforce the desired state. Add a restart handler triggered only when the config file actually used by the service changes.
3. **Windows Features:** Use `Get-WindowsFeature` to find available features, install via `win_feature`, register `reboot_required`, and reboot conditionally. Explain why the same feature names cannot be used across all Windows clients.
4. **MSI:** With a test installer from a trusted source and SHA-256, use `win_get_url` followed by `win_package`; re-run and observe `ok`/`changed`. Verify the actual version and reboot requirement.
5. **Diagnostics:** Simulate a case where `win_ping` succeeds yet `win_service` reports the service does not exist. Determine the check order: feature/package, service name, permissions, and dependencies.
6. **Multi-host operations:** Write a playbook using `serial: 1` to configure two test machines. Identify where health checks, traffic drain/rejoin, and failure stop conditions are needed if installation or reboot fails.

## 15. Self-Check Questions

**Q:** Does installing `ansible.windows` on the control node mean Windows software gets installed on managed nodes?

**A:** No. The collection supplies Ansible modules. Features and software on target hosts must be installed via `win_feature`, `win_package`, or an appropriate mechanism.

**Q:** When should you use `win_copy` versus `win_template`?

**A:** `win_copy` suits static files. `win_template` is used when content contains Jinja2 expressions that must be rendered from host/environment variables.

**Q:** Does `win_service state: started` automatically install a service that does not exist yet?

**A:** It must not be treated as a software installation method. You must install the Windows Feature or package that creates the service first, and then ensure the service runs in the desired state.

**Q:** Why must `reboot_required` be checked after `win_feature` or `win_package`?

**A:** Some changes take full effect only after a reboot. Ignoring this signal can cause subsequent tasks to inspect an incomplete system state.

**Q:** Why is `--check` insufficient to prove an IIS and MSI installation playbook will succeed?

**A:** Check mode simulates changes supported by modules; it does not install packages or produce all state needed by subsequent tasks. Controlled testing and post-deployment verification on Windows are still required.

**Key takeaway:** In Ansible on Windows, **`win_file`/`win_copy`/`win_template` manage files**, **`win_service` manages service state**, **`win_feature` manages Windows Server Features**, **`win_package` manages installers**, and **`win_reboot` handles conditional reboots**. Choosing the right modules, supplying proper permissions, verifying checksums, and executing in batches keep multiple Windows Servers consistent and recoverable if errors occur.
