# Handling Reboots, Paths, and Character Encoding Differences

When automating configuration across many Windows hosts with Ansible, three error categories frequently disrupt workflows: **a machine needing a reboot after installing features or patches**, **Windows paths being misinterpreted in YAML/PowerShell**, and **accented Vietnamese text or output from legacy programs having broken encoding**. These issues often do not surface clearly when testing on a single machine, yet become hard-to-diagnose failures when the same playbook runs over WinRM/PSRP across multiple environments.

This lesson belongs to the **Windows** chapter of the Ansible infrastructure configuration management module. We will combine inventories, connections, playbooks, `ansible.windows` modules, Jinja2 variables, Vault, and pre-run checks to handle these three issues systematically.

After this lesson, you will know when `ansible.windows.win_reboot` is required, how to execute conditional reboots and wait for reconnection, how to declare drive or UNC paths safely, and how to distinguish file content encoding from stdout encoding produced by PowerShell or legacy Windows programs.

## 1. Key Differences When Controlling Windows

Ansible typically runs on a **Linux/Unix controller** (or corresponding supported environment) and manages Windows over **WinRM or PSRP**. This remote-control model differs from SSH into Linux hosts. Do not mechanically apply Linux module names, shell commands, and path assumptions to Windows.

| Need | Common on Linux | Windows with Ansible |
| --- | --- | --- |
| Connection | SSH | Properly configured WinRM or PSRP |
| Run command | `ansible.builtin.command`, Unix shell | `ansible.windows.win_command`, `win_shell`, `win_powershell` |
| Create directory | `ansible.builtin.file` | `ansible.windows.win_file` |
| Copy file | `ansible.builtin.copy` | `ansible.windows.win_copy` |
| Render template | `ansible.builtin.template` | `ansible.windows.win_template` |
| Inspect file | `ansible.builtin.stat` | `ansible.windows.win_stat` |
| Reboot host | `ansible.builtin.reboot` | `ansible.windows.win_reboot` |
| Manage service | `ansible.builtin.systemd_service` on systemd hosts | `ansible.windows.win_service` |
| System control tasks | Processes and distro services | Windows features, Windows Update, services, registry, pending reboots |

The `ansible.windows` collection provides dedicated Windows modules. Install a collection version compatible with Ansible Core and your actual environment; many minimal Ansible installations do not bundle all collections automatically.

**Do not treat Windows as just Linux with different paths**: `sudo`, `systemctl`, `chmod` permissions, environment variables like `$HOME`, and POSIX shells have no direct one-to-one equivalents in Windows PowerShell, NTFS ACLs, or the Windows Service Control Manager.

## 2. Sample Inventory and Connection Prerequisites

Suppose a test Windows Server has WinRM over HTTPS and a valid certificate. Here is an illustrative YAML inventory:

**`inventories/lab/hosts.yml`**

```yaml
---
all:
  children:
    windows:
      hosts:
        win-lab-01:
          ansible_host: 192.0.2.40
      vars:
        ansible_connection: winrm
        ansible_port: 5986
        ansible_winrm_scheme: https
        ansible_winrm_transport: ntlm
        ansible_winrm_server_cert_validation: validate
        ansible_user: 'LAB\automation'
```

The documentation-range IP address and account are examples only; replace them for your lab system. `ansible_password` should come from a Vault variable or secret manager—never store plaintext passwords in inventory. If your environment uses Kerberos or PSRP, configure the matching authentication method, controller dependencies, and network policies.

Before testing reboots, verify connectivity with the Windows module:

```bash
ansible -i inventories/lab/hosts.yml windows \
  -m ansible.windows.win_ping --ask-vault-pass
```

Use `--ask-vault-pass` when the password is stored in Vault and variables are loaded accordingly; if your organization uses `--vault-id` or a secret manager, substitute that mechanism. `win_ping` only confirms Ansible can execute basic Windows tasks; **it is not an ICMP ping test and does not prove applications are ready**.

Minimum prerequisites before exercises that modify machines:

- The host actually runs a Windows version supported by your tooling and has WinRM/PSRP configured per organizational policy.
- The controller has Ansible Core, the `ansible.windows` collection, and corresponding connection libraries.
- The account holds required permissions for the features, files, or reboots under test.
- The lab environment is authorized for management, has a recovery plan, and carries no production workload.

## 3. Why Is Rebooting a Special Step?

When installing Windows Features, applying system updates, changing drivers, or completing certain MSI installers, Windows may require a reboot before changes take effect. During a reboot, the WinRM/PSRP connection drops; if you simply run an arbitrary restart command and continue to the next task, the playbook may fail with lost connectivity.

`ansible.windows.win_reboot` is designed to **request a restart and wait for connectivity and Windows task execution capability to return** within configured timeouts.

```mermaid
flowchart TD
    A["Install / system change task"] --> B{"Result reports reboot needed?"}
    B -- "No" --> F["Continue configuration"]
    B -- "Yes" --> C["ansible.windows.win_reboot"]
    C --> D["Windows restarts, connection drops temporarily"]
    D --> E["Ansible retries connection and verifies"]
    E --> G{"Ready before timeout?"}
    G -- "Yes" --> F
    G -- "No" --> H["Task fails: check WinRM, boot, and logs"]
```

Simple example:

```yaml
- name: Reboot Windows host during approved maintenance
  ansible.windows.win_reboot:
    reboot_timeout: 1800
    post_reboot_delay: 30
```

This snippet **performs an actual reboot when the task runs**. It belongs at a deliberate orchestration point; avoid placing it unconditionally inside recurring playbooks. `reboot_timeout` and `post_reboot_delay` are in seconds; tune them for boot duration, update speed, and operational needs of the host.

Unlike `win_ping`, `win_reboot` coordinates both the reboot request and post-restart verification. Normally there is no need to write manual `sleep` loops or invoke `Restart-Computer` and hope the connection stays alive.

## 4. Understanding `win_reboot` Parameters and Limits

| Parameter | Effect | Considerations |
| --- | --- | --- |
| `reboot_timeout` | Time limit waiting across reboot/reconnection phases | Increase for slow-updating machines, while monitoring for hangs |
| `connect_timeout` | Timeout per connection attempt | Align with WinRM and network latency |
| `post_reboot_delay` | Extra wait after the machine is detected as rebooted | Use if system services need time to stabilize |
| `pre_reboot_delay` | Delay before initiating the reboot | Check real Windows and module behavior before relying on second-level precision |
| `test_command` | Verification command run after reconnecting | Pick an appropriate check instead of relying solely on session open |
| `boot_time_command` | How system boot time is determined | Customize only if the default does not fit |

Verify parameter names and support against your installed `ansible.windows` version. Do not set an enormous timeout just to mask issues such as startup stalls or WinRM failing to come back up.

### Reconnecting does not automatically mean the application is ready

After a reboot, Ansible may connect and run PowerShell before components like IIS, SQL Server, or internal services finish starting. Therefore, separate:

1. **Host is back:** handled by `win_reboot`.
2. **System services reach desired state:** checked with `ansible.windows.win_service_info` or an appropriate module.
3. **Application is business-ready:** run HTTP/TCP health checks, API queries, or specialized probes.

Only when required checks pass should the host return to traffic or proceed to dependent steps.

## 5. Conditional Reboot After Installing a Windows Feature

A practical example on **Windows Server** is installing the IIS Web Server feature. The `ansible.windows.win_feature` module can return a `reboot_required` flag when the system needs a restart.

**`playbooks/prepare-iis.yml`**

```yaml
---
- name: Install IIS feature on lab Windows Server
  hosts: windows
  gather_facts: false
  serial: 1

  tasks:
    - name: Ensure IIS Web Server is present
      ansible.windows.win_feature:
        name: Web-Server
        state: present
        include_management_tools: true
      register: iis_feature

    - name: Reboot when system requires it
      ansible.windows.win_reboot:
        reboot_timeout: 1800
        post_reboot_delay: 30
      when: iis_feature.reboot_required | default(false) | bool

    - name: Confirm Windows management session works
      ansible.windows.win_ping:

    - name: Read IIS service info
      ansible.windows.win_service_info:
        name: W3SVC
      register: iis_service

    - name: Confirm IIS service exists
      ansible.builtin.assert:
        that:
          - iis_service.exists
        fail_msg: "W3SVC service not found after installing IIS"
```

**How it works:**

- `win_feature` performs the change and stores its result in `iis_feature`.
- `when` triggers `win_reboot` only if `reboot_required` is true. If no reboot is needed, the task is skipped.
- `win_reboot` waits for the host to restart and resume executing modules.
- `win_ping` confirms the Ansible session post-reboot; `win_service_info` confirms the `W3SVC` service exists. To verify IIS serves pages, add an HTTP probe and appropriate site configuration.

`serial: 1` limits each play batch to **one host**. In production, this is only one piece of a maintenance plan: you still must coordinate connection draining, clusters, load balancers, allowed outage windows, and parallel activity from other systems.

**Environment note:** `win_feature` is for Windows Server; do not use this example to assume the same feature can be installed across all Windows client editions.

### Why not check `changed` and always reboot?

Not every change requires a restart. When a module provides `reboot_required`, that is the proper signal:

```yaml
when: iis_feature.reboot_required | default(false) | bool
```

A task can report `changed: true` without needing a reboot. Conversely, a host might already have a pending reboot from changes made prior to the playbook. Decide explicitly whether the playbook handles **reboots triggered by the current task** or also **pre-existing pending reboots**, and set policy accordingly.

## 6. Windows Update: Avoiding Two Overlapping Reboot Controllers

When using the Windows update module, `ansible.windows.win_updates` can handle reboots itself if configured:

```yaml
- name: Apply security patches during maintenance window
  ansible.windows.win_updates:
    category_names:
      - SecurityUpdates
    reboot: true
    reboot_timeout: 3600
```

This task **installs updates and may reboot multiple times**, so it is appropriate only for approved maintenance schedules and inventories. When `reboot: true` is set, the update module already handles any reboots needed within its update cycle. Do not add an unconditional `win_reboot` immediately afterward assuming every patch needs an extra restart.

If another software installation follows Windows Update, evaluate that task's reboot flag separately; do not assume one earlier reboot satisfies all subsequent pending restart requirements.

Some MSI installers return a success exit code accompanied by a reboot request, such as `3010`. Installation modules may expose that as a dedicated return field (depending on the module). Read the documented return values of the module you use instead of guessing reboot requirements solely from exit codes or `changed`.

## 7. Ordering, Downtime, and Failure Scenarios

When managing multiple Windows Servers in a cluster, the hard part is not triggering a reboot, but **choosing the right moment and verifying the host genuinely recovers before moving on**.

Example batched rollout structure:

```yaml
- name: Maintain Windows Servers one at a time
  hosts: windows
  serial: 1
  gather_facts: false

  pre_tasks:
    - name: Display host currently being processed
      ansible.builtin.debug:
        msg: "Maintaining {{ inventory_hostname }}"

  tasks:
    - name: Install IIS if needed
      ansible.windows.win_feature:
        name: Web-Server
        state: present
      register: feature_result

    - name: Reboot if feature requires it
      ansible.windows.win_reboot:
        reboot_timeout: 1800
      when: feature_result.reboot_required | default(false) | bool

  post_tasks:
    - name: Check connectivity after maintenance phase
      ansible.windows.win_ping:
```

In systems serving real traffic, add steps to remove the host from the load balancer pool, verify standby capacity, wait for readiness, and return the host to service only after checks pass. `serial: 1` **does not drain requests automatically**, guarantee sufficient active nodes, or replace a rollback plan.

If a task times out in `win_reboot`, check in order:

1. Did the host actually reboot, or is it still installing updates?
2. Are networking and DNS functioning again on the machine?
3. Did the WinRM/PSRP listener and firewall persist across the reboot?
4. Are connection credentials and certificates still valid?
5. Is the module waiting on an application error or `test_command` rather than OS boot?
6. Is there a boot failure or Windows Update state requiring attention via console or an independent management tool?

Do not increase `reboot_timeout` indefinitely: distinguish a **legitimate slow boot** from a **host unable to boot or reconnect**.

## 8. Windows Paths in YAML: Rules to Remember

Windows uses the backslash `\` as the common directory separator in paths, for example:

```text
C:\Program Files\ExampleApp\app.exe
C:\ProgramData\ExampleApp\config.json
D:\Deploy\packages\agent.msi
\\fileserver\share\packages\agent.msi
```

In YAML, **single quotes** are usually the cleanest way to preserve `\` literally:

```yaml
app_dir: 'C:\Program Files\ExampleApp'
config_path: 'C:\ProgramData\ExampleApp\config.json'
installer_path: 'D:\Deploy\packages\agent.msi'
share_path: '\\fileserver\share\packages\agent.msi'
```

**Do not carelessly put Windows paths inside double-quoted YAML strings**, because `\` starts an escape sequence:

```yaml
# Wrong: \P is not a valid escape in a double-quoted YAML string
bad_path: "C:\Program Files\ExampleApp"

# Correct: escape backslashes if intentionally using double quotes
good_path: "C:\\Program Files\\ExampleApp"

# Usually easier to read: use single quotes
preferred_path: 'C:\Program Files\ExampleApp'
```

In **unquoted** scalars such as `path: C:\Temp\file.txt`, YAML usually preserves backslashes as literal characters. However, spaces, colons followed by space, `#`, and special characters can create parsing pitfalls. Therefore, use single quotes consistently for Windows paths in Ansible configurations.

### 8.1. Distinguishing controller paths and Windows host paths

When using `win_copy` or `win_template`:

```yaml
- name: Copy package from controller to Windows
  ansible.windows.win_copy:
    src: files/agent.zip
    dest: 'C:\Deploy\agent.zip'

- name: Render configuration on Windows
  ansible.windows.win_template:
    src: templates/agent.json.j2
    dest: 'C:\ProgramData\ExampleApp\agent.json'
```

- `src` defaults to a **file on the controller**, so if the controller runs Linux, write the path using conventions matching the controller and repository layout.
- `dest` is a **path on the Windows host**, typically including a drive letter like `C:\` or `D:\`.
- For modules with a `remote_src` option, read the option's exact meaning before using it: it can switch the source interpretation from controller to target host.

Do not write controller `src` paths with Windows syntax just because the destination file lives on Windows.

### 8.2. Creating folders and checking destination files

```yaml
- name: Ensure configuration directory exists
  ansible.windows.win_file:
    path: 'C:\ProgramData\ExampleApp'
    state: directory

- name: Check existing configuration file
  ansible.windows.win_stat:
    path: 'C:\ProgramData\ExampleApp\agent.json'
  register: config_stat

- name: Display file status
  ansible.builtin.debug:
    msg: "File exists: {{ config_stat.stat.exists }}"
```

`win_file` and `win_stat` evaluate paths using Windows semantics. Do not use `ansible.builtin.file` on Windows as though the target were Linux.

## 9. UNC Paths, Network Rights, and the Double-Hop Issue

A UNC path starts with **two backslashes**, for example:

```text
\\fileserver\deploy\packages\agent.msi
```

Safe declaration in YAML:

```yaml
package_share: '\\fileserver\deploy\packages\agent.msi'
```

When controlling Windows over WinRM, accessing SMB/UNC shares on a **third machine** can fail even when the same account can open them during an interactive login. A common reason is **double-hop credential delegation**: the controller authenticates to the target Windows host, and then that Windows host must authenticate to the file server.

Choose remediation options according to organizational policy:

- Use `win_copy` to transfer the file from the controller to the Windows host before installing.
- Grant permissions and configure an organization-approved authentication delegation method if the Windows host truly must read UNC directly.
- Place artifacts on an HTTPS repository where the host downloads them with dedicated authentication rather than relying on login session credentials.
- Check share permissions **and** NTFS ACLs, DNS, firewalls, and the identity executing the task.

Do not enable broad credential delegation or disable TLS validation just to get past a UNC error. With sensitive data, Ansible logs and artifact paths must also be controlled.

## 10. Joining Paths in PowerShell and Jinja2

In PowerShell, `Join-Path` combines path segments according to filesystem provider rules:

```powershell
$root = 'C:\ProgramData\ExampleApp'
$configPath = Join-Path -Path $root -ChildPath 'agent.json'
Write-Output $configPath
```

Output:

```text
C:\ProgramData\ExampleApp\agent.json
```

When operating on paths containing special characters such as `[`, `]`, or `*`, use PowerShell's **`-LiteralPath`** parameter where cmdlets support it so they are not interpreted as wildcards.

Example with `win_powershell`:

```yaml
- name: Check file using LiteralPath
  ansible.windows.win_powershell:
    script: |
      $Ansible.Changed = $false
      $path = 'C:\ProgramData\ExampleApp\agent.json'
      if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
          throw "Missing configuration file: $path"
      }
```

`$Ansible.Changed = $false` indicates the script is read-only/verification, preventing Ansible from marking the task changed when nothing was modified.

When passing paths via Jinja2 variables:

```yaml
vars:
  app_config_dir: 'C:\ProgramData\ExampleApp'
  app_config_path: '{{ app_config_dir }}\agent.json'
```

Ansible renders `{{ app_config_dir }}` and preserves `\agent.json` inside the single-quoted YAML string. When path variables come from inventory or user input, validate paths and consider constraining allowed base directories to avoid writing to critical locations by mistake.

## 11. Three Encoding Layers You Must Distinguish

Corrupted display of accented Vietnamese characters does not always originate in the same layer.

| Layer | Example | Impact |
| --- | --- | --- |
| **Source file encoding in repository** | YAML, Jinja2 templates saved as UTF-8 | Ansible/Jinja2 reads variable names and contents accurately |
| **Written file encoding on Windows** | JSON, INI, XML, scripts for Windows apps | Target application must decode it properly |
| **Process output encoding** | PowerShell, `cmd.exe`, or legacy tools | Ansible must decode stdout/stderr using the right code page |

There are also **BOM** (*Byte Order Mark*) and **line ending** (LF or CRLF) factors. Two files displaying identical text in an editor can differ byte-for-byte, and a legacy application may accept only one specific format.

To handle it properly, determine:

1. In what encoding is the source content saved?
2. Which encoding does the consuming application expect when reading the target file?
3. Under which code page is the output-producing command emitting bytes?
4. Is the issue only in stdout display, or are the bytes inside the file actually corrupted?

Do not change code page, file encoding, and source data all at once before identifying which layer is failing.

## 12. UTF-8, BOM, and PowerShell 5.1 vs. PowerShell 7 Behavior

Windows PowerShell 5.1 and PowerShell 7 have **different encoding defaults** for several file-writing operations:

| Case | Typical Windows PowerShell 5.1 behavior | Typical PowerShell 7 behavior |
| --- | --- | --- |
| Default `Out-File` or `>` redirection | UTF-16 LE with BOM | UTF-8 without BOM |
| `Set-Content -Encoding UTF8` | UTF-8 with BOM | UTF-8 without BOM |
| General default text-writing operations | Can depend on cmdlet and system code page | Defaults to UTF-8, usually without BOM |
| Native/legacy programs | May use separate OEM/ANSI code pages | Still depends on program and environment |

This table states **common behaviors**, not guarantees for every cmdlet, application, or invocation. Never rely on PowerShell file-writing commands without specifying encoding, especially when pipelines and Windows hosts run different PowerShell versions.

Example PowerShell explicitly writing UTF-8 text **without BOM**:

```powershell
$path = 'C:\ProgramData\ExampleApp\message.txt'
$text = 'Kiểm tra tiếng Việt: Hà Nội, Đà Nẵng, Cần Thơ'
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($path, $text, $utf8NoBom)
```

This command requires the target folder to exist and the account to have write rights. In Ansible, prefer file or template modules to preserve idempotency; the PowerShell snippet here only illustrates explicit .NET encoding when a target app has strict requirements.

**Do not confuse with `powershell.exe -EncodedCommand`:** arguments to that mechanism are encoded as UTF-16 LE before Base64 per the invocation protocol; that does not mean every file PowerShell creates or stdout it returns must be UTF-16 LE.

## 13. Using `win_template` to Create Accented Unicode Files

Suppose the system needs a JSON configuration containing a Vietnamese display name. Create a UTF-8 source file and render it on Windows with `ansible.windows.win_template`.

**`templates/agent.json.j2`**

```jinja2
{
  "display_name": {{ agent_display_name | to_json(ensure_ascii=False) }},
  "listen_port": {{ agent_listen_port | int }},
  "environment": {{ environment_name | to_json(ensure_ascii=False) }}
}
```

The `to_json(ensure_ascii=False)` filter preserves readable Unicode characters and escapes special JSON characters properly; avoid assembling JSON strings manually with quotes because application names can contain `"`, newlines, or other characters needing escaping.

**`playbooks/write-agent-config.yml`**

```yaml
---
- name: Render Unicode configuration on Windows
  hosts: windows
  gather_facts: false

  vars:
    agent_config_dir: 'C:\ProgramData\ExampleApp'
    agent_display_name: 'Ứng dụng Hà Nội'
    agent_listen_port: 9090
    environment_name: 'staging'

  tasks:
    - name: Create configuration directory
      ansible.windows.win_file:
        path: "{{ agent_config_dir }}"
        state: directory

    - name: Render JSON as UTF-8
      ansible.windows.win_template:
        src: templates/agent.json.j2
        dest: '{{ agent_config_dir }}\agent.json'
        output_encoding: utf-8
```

`src` is resolved from where Ansible looks up templates on the controller; when placing playbooks under `playbooks/` as shown, put `templates/` in a searched location (such as `playbooks/templates/`), or provide a source path matching your project layout. Do not assume `src` is a Windows path.

Expected logical output:

```json
{
  "display_name": "Ứng dụng Hà Nội",
  "listen_port": 9090,
  "environment": "staging"
}
```

In real deployments, **the application consuming the file dictates the right encoding**. If legacy software reads only UTF-16 or a specific code page, choose `output_encoding` per its documented format and inspect actual bytes. Do not force every file to UTF-8 if the target application cannot read it.

### Verifying UTF-8 with `win_powershell`

After rendering, you can read the file and validate JSON/Unicode with a PowerShell script on Windows:

```yaml
- name: Verify JSON file decodes as strict UTF-8
  ansible.windows.win_powershell:
    script: |
      $Ansible.Changed = $false
      $path = 'C:\ProgramData\ExampleApp\agent.json'
      $bytes = [System.IO.File]::ReadAllBytes($path)
      $decoder = [System.Text.UTF8Encoding]::new($false, $true)
      $text = $decoder.GetString($bytes).TrimStart([char]0xFEFF)
      $config = $text | ConvertFrom-Json
      if ($config.display_name -ne 'Ứng dụng Hà Nội') {
          throw 'Application name mismatch: check encoding and source data'
      }
```

`UTF8Encoding(..., $true)` throws an error on invalid UTF-8 byte sequences. `TrimStart` strips a UTF-8 BOM if present. This task checks one specific value; in real systems, add schema validation or checks for required fields.

**Note:** If the JSON file contains secrets, do not print its entire contents to logs for debugging. Use non-sensitive test data while learning encoding handling.

## 14. When Legacy Tools Emit Stdout in a Non-UTF-8 Code Page

An older Windows executable may emit stdout in a specific code page independent of configuration file encoding. Characters may appear garbled in output even though files on disk are intact.

Modules such as `ansible.windows.win_command` provide `output_encoding_override` to specify how to decode the stdout/stderr bytes of the **program producing output**.

Example assuming an organization confirmed a legacy tool writes stdout in Windows-1258:

```yaml
- name: Read report from legacy tool with Windows-1258 output
  ansible.windows.win_command:
    cmd: 'C:\Tools\legacy-report.exe'
    output_encoding_override: windows-1258
  register: legacy_report

- name: Display report after decoding
  ansible.builtin.debug:
    var: legacy_report.stdout
```

The executable path and Windows-1258 encoding are **illustrative assumptions only**. Verify the program's actual code page; many legacy Windows tools use a different OEM code page even when the OS display language is set to Vietnamese.

This option **does not change file encoding** and does not alter application logic. It adjusts how stdout/stderr from the program are decoded. If the source file already stores corrupted bytes, changing `output_encoding_override` will not repair the data.

### When should you change the console code page?

Some programs alter output encoding according to the console code page (checked, for example, with `chcp`), while others do not. Forcing `chcp 65001` is not a universal fix and can introduce unintended differences in legacy tools.

If the application provides an explicit flag to emit UTF-8, prefer that official option. Otherwise, identify the active code page and configure the appropriate decoder. Never chain multiple encoding conversions blindly to mask corrupted source data.

## 15. CRLF Line Endings, Paths with Spaces, and Quotes

For text files, Windows traditionally uses **CRLF** (`\r\n`), whereas many Linux repositories use **LF** (`\n`). Most modern tools accept both, though some older programs or script formats require a specific line ending.

When an application requires CRLF/BOM or a specific encoding, check the configuration options of `win_template` in your installed collection version (such as text output/encoding parameters supported by the module) and inspect **actual file bytes** after deployment. Do not apply repo-wide LF/CRLF conversion policies if only one target program needs it.

**Paths with spaces** like `C:\Program Files\ExampleApp\app.exe` also involve two escaping layers:

- YAML must parse the path string correctly; single quotes suffice in variable values.
- PowerShell/cmd or the receiving executable must parse arguments containing spaces properly.

Example in PowerShell:

```powershell
$exe = 'C:\Program Files\ExampleApp\app.exe'
& $exe --version
```

The `&` symbol is PowerShell's **call operator**, running an executable whose path contains spaces. Do not concatenate `"C:\Program Files\ExampleApp\app.exe --version"` as one string expecting PowerShell to automatically split executable and arguments.

In Ansible, `win_command` fits when no shell pipeline is needed. `win_shell` or `win_powershell` fits when PowerShell syntax, environment variables, or pipelines are needed; choose the module based on requirements instead of relying on shell defaults.

## 16. Combined Playbook Pattern: Paths, Unicode Config, and Reboot

The following example illustrates a shared flow **without unconditional reboots**:

```yaml
---
- name: Prepare lab Windows configuration
  hosts: windows
  gather_facts: false
  serial: 1

  vars:
    app_config_dir: 'C:\ProgramData\ExampleApp'
    app_display_name: 'Dịch vụ thử nghiệm Đà Nẵng'

  tasks:
    - name: Create configuration directory
      ansible.windows.win_file:
        path: "{{ app_config_dir }}"
        state: directory

    - name: Write Unicode config from template
      ansible.windows.win_template:
        src: templates/app.json.j2
        dest: '{{ app_config_dir }}\app.json'
        output_encoding: utf-8
      register: app_config_result

    - name: Notify when configuration actually changed
      ansible.builtin.debug:
        msg: "Configuration file changed on {{ inventory_hostname }}"
      when: app_config_result.changed

    - name: Verify Windows still accepts tasks
      ansible.windows.win_ping:
```

**`templates/app.json.j2`** in the template path searched by Ansible:

```jinja2
{
  "name": {{ app_display_name | to_json(ensure_ascii=False) }},
  "config_version": 1
}
```

Determine which application owns `app.json` and **whether that application requires a restart**. For instance, do not reboot or restart blindly just because a normal JSON file changed—that does not mean Windows needs a reboot. If a preceding feature-installation task returned `reboot_required`, insert conditional `win_reboot` at the right point as in Section 5.

To make the workflow reusable across dev/staging/production, place `app_display_name`, paths, ports, or feature flags in environment-specific role defaults/group vars while keeping task logic inside a role. Protect sensitive values with Vault or a secret manager, and validate required variables before writing files.

## 17. Checking Changes Before Operating Many Hosts

A playbook containing a reboot must be treated as a **potentially service-disrupting operation**. Before running for real:

```bash
# List hosts only; neither connects nor reboots
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare-iis.yml --list-hosts

# Validate playbook structure
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare-iis.yml --syntax-check

# Simulate within module check-mode support
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare-iis.yml --check --diff --limit win-lab-01
```

`--check` support varies across Windows modules; simulated output cannot fully guarantee reboots, reconnection, or post-boot service status. When ready for a real run in the lab:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/prepare-iis.yml --limit win-lab-01
```

This is a **command that modifies the system and may reboot**. Run it only in an authorized maintenance window. `serial: 1` alone does not replace having console/rescue access if WinRM fails to come back.

With templates containing secrets, `--diff` can expose configuration contents. Configure `no_log`, permissions, Vault, and log/artifact policies before running pipelines with real secrets.

### Pre-production checklist

1. Does the inventory target the right hosts and environment? Were `--list-hosts` and `--limit` checked?
2. Are WinRM/PSRP connectivity, TLS, accounts, and reboot rights verified?
3. Which tasks **genuinely require a reboot**, and what signal proves it?
4. Are traffic draining, health checks, cluster monitoring, and a maintenance window in place?
5. Does the reboot timeout reflect real server restart duration?
6. Are controller and Windows paths clearly separated? Does YAML quote them properly?
7. Does the target file require UTF-8, UTF-16, or a legacy code page? Have bytes, BOM, and line endings been verified?
8. Is there any risk of logs containing secrets or diffs exposing tokens?
9. After reboot, what step confirms **application** readiness beyond `win_ping`?
10. If a host fails to reconnect, who has console access and a recovery plan?

## 18. Common Errors and Diagnostics

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| `win_reboot` times out even though host is up | WinRM not started, firewall/TLS error, or post-reboot probe failed | Check listener, network, event logs, and timeout; verify via console |
| Reboots repeatedly on every run | Unconditional `win_reboot` | Use `reboot_required` flag or a sound condition |
| Module reports YAML error writing `C:\Program Files` | Double-quoted string with invalid `\P` | Use single quotes or escape `\\` in double quotes |
| File copy fails due to path confusion | `src` evaluated on controller rather than Windows | Check `src`, `dest`, and `remote_src` semantics for the module |
| UNC access fails over WinRM | Double-hop or missing share/NTFS permissions | Copy from controller or use an approved delegation method |
| Paths with `[`/`]` fail to match | PowerShell interprets wildcards | Use `-LiteralPath` if cmdlet supports it |
| JSON file has broken Vietnamese text | Template outputs wrong encoding for app, or source saved incorrectly | Check UTF-8 source, `output_encoding`, and actual bytes |
| PowerShell 5.1 writes files differently from PowerShell 7 | Different BOM/UTF-16/UTF-8 defaults | Specify encoding explicitly when writing; verify output |
| Native tool logs have garbled accents while file is intact | Stdout uses OEM/ANSI code page | Confirm code page and set `output_encoding_override` accurately |
| Error persists after `chcp 65001` | Application ignores console code page or source data is already corrupted | Diagnose the encoding layer rather than blindly forcing code page |
| `win_ping` passes yet web app is down | Host accepts tasks but app is not ready | Add business-level health checks |
| `--check` passes yet real run fails | Check mode does not fully simulate reboots/new resources | Test on authorized VM/staging and verify recovery |

## 19. Practice Exercises

**Exercise 1 — Recognizing paths.** Write three YAML variables containing `C:\Program Files\Demo App`, `D:\Config\settings.json`, and `\\server\share\file.txt` using single quotes. Explain why `"C:\Program Files\Demo App"` can be invalid in YAML.

**Exercise 2 — Distinguishing source and destination.** Create a small UTF-8 file on the controller; use `ansible.windows.win_copy` to place it in `C:\Temp\AnsibleLab\` on a lab host. Verify with `win_stat`. Identify exactly which side reads `src` and which side writes `dest`.

**Exercise 3 — Conditional reboot.** On a lab Windows Server, install an authorized feature with `win_feature` and register the result. Run `win_reboot` only when `reboot_required` is true. Run `win_ping` afterward to verify connectivity.

**Exercise 4 — Unicode encoding.** Create a JSON template containing `"Máy chủ Hà Nội"` and render it with `win_template output_encoding: utf-8`. Use `win_powershell` to read the file with a strict UTF-8 decoder, parse JSON, and verify the accented name.

**Exercise 5 — Comparing PowerShell versions.** Across two permitted PowerShell versions/hosts, write the same string using default `Out-File` and explicit .NET `UTF8Encoding`. Compare leading bytes (BOM if present) and read back the Vietnamese name.

**Exercise 6 — Diagnosing legacy output.** With a tool whose code page has been confirmed, test `win_command` with matching `output_encoding_override`. Show that this change affects only output decoding and does not alter source file bytes.

**Exercise 7 — Multi-host workflow.** Create an inventory with two lab Windows VMs; use `serial: 1`, connectivity checks, reboot conditions, and post-checks. Explain why traffic draining and real application checks are still required.

### Self-assessment questions

1. How does `win_reboot` differ from `win_shell: Restart-Computer`?
2. Why should you not reboot solely based on `changed: true`?
3. After a reboot, what different things do `win_ping` and an HTTP health check verify?
4. Why is `'C:\Program Files\App'` usually safer in YAML than `"C:\Program Files\App"`?
5. How do you distinguish a controller path from a Windows target path in `win_template`?
6. How does double-hop affect a Windows host needing to read packages from a UNC share?
7. Do broken Unicode in a written output file and broken Unicode in stdout necessarily share the same root cause?
8. What encoding differences must be checked when moving from Windows PowerShell 5.1 to PowerShell 7?
9. Can `output_encoding_override` repair data already stored incorrectly inside a file?
10. Why does `serial: 1` not guarantee zero application disruption during reboots?

## Key Takeaways

- **Rebooting is part of Windows deployment:** use `ansible.windows.win_reboot` at deliberate points and rely on `reboot_required` signals where supported.
- **Reconnection is not enough:** verify WinRM/PSRP, services, and application readiness layer by layer.
- **Windows paths:** prefer single-quoted YAML strings for `\`; distinguish `src` on the controller from `dest` on Windows and watch for UNC/double-hop issues.
- **Character encoding:** separate source file, target file, and stdout encoding; inspect UTF-8/BOM/UTF-16, CRLF, and differences between PowerShell 5.1 and PowerShell 7.
- **Multi-host automation:** verify inventory, syntax, check/diff within supported limits, Vault permissions, and batched reboot strategy before real operations.
