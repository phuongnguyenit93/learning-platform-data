# Gathering Device Facts and Backing Up Configurations

Automating network infrastructure with Ansible is not just about sending a list of configuration commands to a switch or router. Before modifying VLANs, interfaces, routing, or access policies, operators need to **know the exact current state of the device** and **capture the current configuration** for comparison, auditing, or recovery if needed. These are two foundational steps in network device configuration management.

This lesson belongs to the **Network Devices** chapter of the Ansible infrastructure configuration management module, tying together inventory, connection protocols, playbooks, modules, Jinja2 variables, roles/collections, Ansible Vault, and pre-change verification workflows. The focus is on:

1. **Gathering facts:** retrieving structured information such as hostname, network OS version, model, serial number, or interface status using vendor-appropriate modules.
2. **Backing up configuration:** capturing the active configuration (*running configuration*) and storing it securely on the control node.
3. **Verifying evidence:** checking that the backup file exists, is non-empty, has a checksum, and is tagged with the right host and change ID before running impactful configuration changes.

Throughout the examples, devices run **Cisco IOS/IOS XE** over the **network_cli** connection. Module syntax, facts, and backup mechanisms vary by platform; do not copy IOS examples verbatim onto Junos, EOS, NX-OS, or other firewalls.

## 1. How Do Facts and Configuration Backups Differ?

| Aspect | Network Facts | Configuration Backup |
| --- | --- | --- |
| Purpose | Describe device attributes and status per module schema | Preserve a point-in-time snapshot of the configuration |
| Typical data | Hostname, OS version, model, serial number, interface facts | Active configuration lines |
| Format | Structured variables in Ansible task results | Text file or format artifact provided by the device/module |
| Example tool | **cisco.ios.ios_facts** | **cisco.ios.ios_config** with **backup: true** |
| Used for | Checking device type, support prerequisites, baselines, inventory reporting | Comparing configs, change tracking, supporting recovery workflows |
| Limitations | Covers only data supported and collected by the module | Does not guarantee automated restore; may contain secrets |

A facts result is not a complete copy of the configuration. Conversely, a configuration file may not tell you the exact live operational status at collection time—for example, whether an interface is currently up or down, or which image the device booted from.

### Running Configuration and Startup Configuration

On platforms with **running-config** and **startup-config** concepts:

- **Running-config** is the configuration currently active in device memory at read time.
- **Startup-config** is the configuration loaded on reboot, if the platform maintains one.

The two may diverge if an administrator modified running-config without saving. Therefore, a requirement to "back up configuration" must specify **which type to back up**. For instance, **ios_config backup: true** captures **running-config**; never assume it is the startup-config or a one-click restorable backup.

## 2. Prerequisites Before Connecting to Devices

For IOS/IOS XE devices, prepare:

- **Control node:** compatible Ansible/`ansible-core` and collections; install **cisco.ios** and **ansible.netcommon** at versions tested by your organization.
- **Connectivity:** management path permitting SSH from the control node to the device; device supports the CLI session used by the connection plugin.
- **Identity:** an account authorized to read facts, read running-config, and escalate into enable mode if needed.
- **Inventory:** accurate hostname, management address, **ansible_connection**, and **ansible_network_os**.
- **Security:** SSH passwords and enable secrets stored in Vault or a credential manager; never commit them in source code.
- **Backup storage:** dedicated control node directory with restricted access, sufficient disk space, and a retention policy.

Example collection installation in a learning environment:

~~~bash
ansible-galaxy collection install cisco.ios ansible.netcommon
ansible-galaxy collection list
~~~

In production, pin collection versions in a requirements file and install from an approved source. Compatibility across **ansible-core**, collections, network OS, and devices must be verified against your organization's test matrix; a collection may exist even if an older release does not support your device.

### The `network_cli` Connection Mechanism

Network devices running specialized operating systems generally lack Python unlike Linux servers. Therefore, do not assume **ansible.builtin.setup** or standard SSH executing Python modules on the device will work.

For IOS over CLI:

~~~yaml
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
~~~

**network_cli** manages the CLI session over the network; **ansible_network_os** lets Ansible select how to handle prompts, commands, and platform quirks. On platforms supporting NETCONF/HTTPAPI, the appropriate connection plugin and modules may differ.

## 3. Organizing Inventory and Credentials for a Device Group

Suppose a project has two lab network devices:

~~~text
network-automation/
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           └── ios/
│               ├── main.yml
│               └── vault.yml
├── collect-and-backup.yml
└── artifacts/
    └── device-config/
~~~

**inventories/lab/hosts.yml**:

~~~yaml
---
all:
  children:
    ios:
      hosts:
        ios-sw01:
          ansible_host: 192.0.2.51
        ios-rtr01:
          ansible_host: 192.0.2.52
~~~

Both **192.0.2.x** addresses are reserved for documentation, not real devices. Use **inventory_hostname** such as **ios-sw01** consistently for backup directories and reports; **ansible_host** is the actual management endpoint.

**inventories/lab/group_vars/ios/main.yml**:

~~~yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_user: networkops
ansible_become: true
ansible_become_method: enable
~~~

If accounts are already granted the required privilege level, organizations may not need enable mode; verify your device authorization model. On IOS, commands like **show running-config** often require elevated privileges.

**inventories/lab/group_vars/ios/vault.yml** holds secrets **once encrypted**, using keys such as:

~~~yaml
# Variable name example only, not a real secret
---
ansible_password: "DEMO_ONLY_CHANGE_ME"
ansible_become_password: "DEMO_ONLY_CHANGE_ME"
~~~

The snippet above only illustrates **variable names before encryption** with placeholders; in real projects, encrypt the file with Ansible Vault **before saving to the repository**, or use a managed secrets source. Never commit any unencrypted credential, even in a single historical commit.

Example encrypting a newly created file containing test values:

~~~bash
ansible-vault encrypt inventories/lab/group_vars/ios/vault.yml \
  --vault-id net@prompt
~~~

When running the playbook, pass **--vault-id net@prompt** so Ansible can decrypt the variable file. Vault protects secrets at rest in the file; it does not automatically protect passwords from logging, module output, or backup files containing sensitive information.

## 4. Gathering Network Facts with `cisco.ios.ios_facts`

Do not use **gather_facts: true** like a standard Linux play. Instead, invoke the network facts module tailored to the device OS:

~~~yaml
---
- name: Gather IOS device information
  hosts: ios
  gather_facts: false

  tasks:
    - name: Read basic and hardware facts
      cisco.ios.ios_facts:
        gather_subset:
          - min
          - hardware
      register: device_facts

    - name: Print non-sensitive summary
      ansible.builtin.debug:
        msg:
          inventory_host: "{{ inventory_hostname }}"
          device_hostname: "{{ device_facts.ansible_facts.ansible_net_hostname | default('unknown') }}"
          os_version: "{{ device_facts.ansible_facts.ansible_net_version | default('unknown') }}"
          model: "{{ device_facts.ansible_facts.ansible_net_model | default('unknown') }}"
~~~

This example uses two subsets, **min** and **hardware**, to avoid collecting excessive unneeded data. Returned fields vary by platform, collection version, and account privileges; use **default** to handle missing fields. If a module/platform does not support the chosen subset, adjust according to the documentation of your installed collection version.

### Network Facts vs. Ansible Setup Facts

**ansible.builtin.setup** targets hosts with Python and a supported OS. In contrast, **cisco.ios.ios_facts** sends IOS-specific commands over the network connection to build network facts.

Commonly published attributes include:

| Typical Fact Variable | Content |
| --- | --- |
| **ansible_net_hostname** | Hostname reported by the device |
| **ansible_net_version** | Network OS version |
| **ansible_net_model** | Device series/model |
| **ansible_net_serialnum** | Serial number, if supported by platform and privileges |
| **ansible_net_interfaces** | Interface data if the corresponding subset is gathered |

These fields are **schema examples**, not a guarantee that every IOS/collection version populates all of them. When checking interfaces, use subsets or resource modules supported by the collection; choose targeted subsets and avoid **gather_subset: all** across hundreds of devices unnecessarily.

### Using Facts to Catch Inventory Mismatches

For example, detecting when the returned hostname differs from the expected name:

~~~yaml
- name: Verify device hostname
  ansible.builtin.assert:
    that:
      - device_facts.ansible_facts.ansible_net_hostname is defined
      - device_facts.ansible_facts.ansible_net_hostname == inventory_hostname
    fail_msg: >-
      Actual hostname does not match inventory.
      Stopping to verify management address or naming convention.
~~~

This condition only fits if your organization enforces **inventory_hostname matching the device hostname**. If the inventory uses aliases, compare against an independently managed **expected_device_hostname** variable.

Be cautious when printing serial numbers, management addresses, topology, or full facts: they may not be passwords, yet can still constitute sensitive infrastructure data.

## 5. Backing Up `running-config` with `cisco.ios.ios_config`

For IOS/IOS XE, **cisco.ios.ios_config** supports **backup: true**, retrieving the active configuration and saving it to a file on the **control node**. A backup task does not require manually calling **show running-config** and copying stdout.

Basic example:

~~~yaml
---
- name: Back up IOS device running-config
  hosts: ios
  gather_facts: false

  tasks:
    - name: Back up current configuration
      cisco.ios.ios_config:
        backup: true
      register: backup_result
      no_log: true
~~~

When no destination is specified, the module uses a default backup folder relative to the playbook/role context. For auditability, explicitly specify **backup_options.dir** and **backup_options.filename**.

~~~yaml
- name: Save running-config with consistent naming
  cisco.ios.ios_config:
    backup: true
    backup_options:
      dir: "{{ playbook_dir }}/artifacts/device-config/{{ inventory_hostname }}"
      filename: "running-{{ change_id }}.cfg"
  register: backup_result
  no_log: true
~~~

**backup_options.dir** specifies a path **on the control node**, not on the switch/router. The generated file may contain local usernames, auth strings, SNMP communities, keys, or sensitive config details. To reduce risk:

- Use a directory accessible only to operations accounts.
- Run Ansible with an appropriate file permission policy/umask, and tighten permissions on the backup file after creation.
- Never publish backups as public CI artifacts or commit plaintext automatically to Git.
- Include **host + change ID/backup session** in filenames; avoid overwriting older snapshots.
- Enforce checksums, encrypted storage policies, retention lifecycles, and tested recovery procedures.

### Pre-Change and Post-Change Backups

Distinguish between:

1. **Pre-change backup:** captured before touching the device, supporting comparison and recovery workflows.
2. **Post-change backup:** captured after applying and verifying the configuration, providing evidence of the resulting state.

Use distinct filenames such as **pre-CHG123.cfg** and **post-CHG123.cfg**. Reusing the same filename risks overwriting the pre-change snapshot. When a deployment spans multiple hosts concurrently, store each host in its own directory with a unique run ID.

**Caution:** **backup: true** saves configuration text; it does not validate new configuration, create an atomic restore point, or copy running-config into startup-config on the device.

## 6. Combined Playbook: Gathering Facts, Backing Up, and Verifying Artifacts

The **collect-and-backup.yml** example below combines the previous steps into a verified workflow. **change_id** must be unique within the backup directory to prevent overwrites. In production, source it from a change request or CI run and validate uniqueness.

~~~yaml
# collect-and-backup.yml
---
- name: Inventory snapshot and IOS device backup
  hosts: ios
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    change_id: "CHG-DEMO-001"
    backup_root: "{{ playbook_dir }}/artifacts/device-config"

  tasks:
    - name: Validate change ID format
      ansible.builtin.assert:
        that:
          - change_id is string
          - change_id is match('^[A-Za-z0-9._-]+$')
          - change_id | length > 0
        fail_msg: change_id may only contain letters, digits, dots, hyphens, or underscores.

    - name: Create per-device backup directory on control node
      ansible.builtin.file:
        path: "{{ backup_root }}/{{ inventory_hostname }}"
        state: directory
        mode: '0700'
      delegate_to: localhost
      become: false

    - name: Prevent overwriting backup file from a previous run
      ansible.builtin.stat:
        path: "{{ backup_root }}/{{ inventory_hostname }}/running-{{ change_id }}.cfg"
      register: previous_backup
      delegate_to: localhost
      become: false

    - name: Require an unused change ID
      ansible.builtin.assert:
        that:
          - not previous_backup.stat.exists
        fail_msg: Backup file for this change_id already exists; use a new ID.

    - name: Gather device facts
      cisco.ios.ios_facts:
        gather_subset:
          - min
          - hardware
      register: device_facts

    - name: Back up running-config to control node
      cisco.ios.ios_config:
        backup: true
        backup_options:
          dir: "{{ backup_root }}/{{ inventory_hostname }}"
          filename: "running-{{ change_id }}.cfg"
      register: backup_result
      no_log: true

    - name: Verify module returned backup path
      ansible.builtin.assert:
        that:
          - backup_result.backup_path is defined
          - backup_result.backup_path | length > 0
        fail_msg: Missing backup_path; check module behavior and permissions.

    - name: Restrict backup file permissions
      ansible.builtin.file:
        path: "{{ backup_result.backup_path }}"
        state: file
        mode: '0600'
      delegate_to: localhost
      become: false

    - name: Stat backup file on control node
      ansible.builtin.stat:
        path: "{{ backup_result.backup_path }}"
        checksum_algorithm: sha256
        get_checksum: true
      register: backup_stat
      delegate_to: localhost
      become: false

    - name: Confirm backup exists, is non-empty, and has checksum
      ansible.builtin.assert:
        that:
          - backup_stat.stat.exists
          - backup_stat.stat.isreg
          - backup_stat.stat.size > 0
          - backup_stat.stat.checksum is defined
        fail_msg: Invalid backup; do not mark backup as complete.

    - name: Write manifest with metadata excluding config contents
      ansible.builtin.copy:
        dest: "{{ backup_root }}/{{ inventory_hostname }}/manifest-{{ change_id }}.json"
        mode: '0600'
        content: "{{ backup_manifest | to_nice_json }}\n"
      vars:
        backup_manifest:
          schema_version: 1
          change_id: "{{ change_id }}"
          inventory_host: "{{ inventory_hostname }}"
          network_os: "cisco.ios.ios"
          device_hostname: "{{ device_facts.ansible_facts.ansible_net_hostname | default('unknown') }}"
          os_version: "{{ device_facts.ansible_facts.ansible_net_version | default('unknown') }}"
          config_kind: "running-config"
          backup_filename: "running-{{ change_id }}.cfg"
          backup_sha256: "{{ backup_stat.stat.checksum }}"
          backup_bytes: "{{ backup_stat.stat.size }}"
          status: "verified"
      delegate_to: localhost
      become: false

    - name: Report redacted verification summary
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          backup_file: "running-{{ change_id }}.cfg"
          backup_size: "{{ backup_stat.stat.size }}"
          checksum_sha256: "{{ backup_stat.stat.checksum }}"
          result: verified
~~~

**Reading the workflow:** tasks that create directories, inspect files, set permissions, compute checksums, and write the manifest use **delegate_to: localhost** to execute on the control node. **ios_facts** and **ios_config** run over the network connection to the devices. **serial: 1** reduces concurrent device sessions in the example; actual concurrency should match device and management-system limits.

**any_errors_fatal: true** is an option to halt the play on failure, fitting controlled change workflows. For scheduled backups across hundreds of devices, you may prefer letting independent hosts continue and aggregating errors separately; never assume backup jobs are atomic.

The manifest serves as an audit trail: hostname, run ID, network OS, version, checksum, and size. An existing, non-empty file with a checksum **only proves data was captured**; proving it is complete or restorable requires content/restore checks following vendor-specific procedures.

### Limitations of This Example

- A hardcoded **CHG-DEMO-001** works only for a single demonstration run. Subsequent runs need a unique ID; never delete older backups automatically.
- Checking filename existence prevents casual overwrites, but does not replace locks/atomic writes if concurrent pipelines reuse the same **change_id** for one host. Concurrent environments require safe ID allocation and artifact storage.
- **backup_path** is returned by modules supporting backup; if a module/collection API changes, verify the contract before relying on it.
- Never send configuration contents to **debug**, manifests, or CI stdout. **no_log** reduces sensitive task output in logs, but artifacts still need protection at rest and in backup storage.
- Setting **file mode 0600** after the backup step does not replace **umask 077** or control-node permissions during the window right after file creation.

## 7. Pre-Connection and Pre-Backup Checks

From the project directory, confirm the device list:

~~~bash
# View hosts and groups in inventory
ansible-inventory -i inventories/lab/hosts.yml --graph --vault-id net@prompt

# List hosts targeted by the playbook
ansible-playbook -i inventories/lab/hosts.yml \
  collect-and-backup.yml --list-hosts --vault-id net@prompt

# Verify playbook syntax and module resolution
ansible-playbook -i inventories/lab/hosts.yml \
  collect-and-backup.yml --syntax-check --vault-id net@prompt
~~~

Once target hosts, connection privileges, and secure storage are confirmed, run on a single canary device:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  collect-and-backup.yml \
  --limit ios-sw01 \
  --vault-id net@prompt
~~~

If the canary succeeds, expand scope:

~~~bash
ansible-playbook -i inventories/lab/hosts.yml \
  collect-and-backup.yml \
  --vault-id net@prompt
~~~

To re-run across all devices, **you must supply a new change_id** or pass an ID generated by your pipeline. Re-running the example verbatim intentionally FAILS when the existing file is detected.

**Do not treat `--check` as proof that a backup succeeded.** Check mode may simulate or skip operations depending on the module; after running with **--check**, check whether the artifact file was actually created. For backup requirements, the true criteria are an actual file, checksum, secure storage location, and verified readability/restorability in a controlled environment.

## 8. CLI-Based Backup When a Platform Lacks a Native Backup Workflow

Not every device has a **\*_config** module supporting **backup** like IOS. On platforms using `network_cli`, you can use **ansible.netcommon.cli_command** to run an appropriate show-configuration command and save stdout to a file on the control node. This is a **fallback**, not a reason to bypass a collection module that already offers dedicated backup functionality.

Example reading output on IOS:

~~~yaml
- name: Read running-config via CLI
  ansible.netcommon.cli_command:
    command: show running-config
  register: running_config_output
  no_log: true
~~~

To save it, create a secure directory and use **ansible.builtin.copy** with **delegate_to: localhost**, **content: "{{ running_config_output.stdout }}"**, mode `0600`, and **no_log: true**. Verify that the captured string is complete rather than paginated, truncated, or polluted with control characters or unexpected headers; some devices require disabling pagination beforehand.

**Important:** Never apply **show running-config** blindly across all vendors. Other devices have different syntax, privilege models, and backup formats; some expose configuration only through NETCONF, HTTPAPI, or management APIs.

Reference examples of facts modules for platform alignment:

| Device Family | Example Facts Module | Notes |
| --- | --- | --- |
| Cisco IOS/IOS XE | **cisco.ios.ios_facts** | Primary example in this lesson |
| Cisco NX-OS | **cisco.nxos.nxos_facts** | Verify NX-OS connection and backup options |
| Arista EOS | **arista.eos.eos_facts** | Verify EOS version and corresponding collection |
| Juniper Junos | **junipernetworks.junos.junos_facts** | Typically uses NETCONF and different backup mechanisms |

Exact names and capabilities must be verified against the installed collection/version; do not assume all modules share identical facts schemas or backup parameters.

## 9. Protecting Sensitive Data and Managing Backups Safely

**Running-config is normally sensitive data.** It can contain internal addresses, hostnames, SNMP communities, firewall policies, user accounts, authentication strings, or secrets that can be cracked or abused. Even when a device stores password hashes, the configuration still must not be exposed publicly.

| Risk | Recommended Control |
| --- | --- |
| SSH/enable passwords stored in Git | Ansible Vault or secret manager, per-environment credentials |
| Running-config printed to stdout | Avoid debugging full output; set **no_log** during backups |
| Backups stored in shared public folders | Directory mode 0700, file mode 0600, encrypted storage, access control |
| CI uploading full artifacts | Store artifacts only in controlled storage with permissions and retention limits |
| Backups altered or overwritten | Unique run identifiers, checksums, immutability/versioning policies |
| Lost keys/devices requiring recovery | Store backups and decryption keys in an independent recovery workflow |
| Out-of-band changes outside Ansible | Periodic checksums, reviewed diffs, drift detection |
| Snapshots deleted too early | Retention policies aligned with audit and rollback requirements |
| Backup files on untrusted hosts | Use hardened control nodes/runners with audited access |

### Checksums Do Not Replace Configuration Verification

SHA-256 detects byte-level changes between two artifacts. When checksums differ between two backups, determine why: real configuration edits, line ordering, comments, timestamps, or device-inserted metadata. Matching checksums confirm identical bytes within hash guarantees, but do not prove routing is healthy or SSH sessions work.

Do not publish hashes of low-entropy secrets publicly if policy considers that risky; metadata and checksums should also follow organizational access controls.

### Should You Commit Backup Files to Git?

For real network device configurations, **do not commit plaintext running-configs** to shared repositories just for convenient diffs. Git retains history, clones easily, and makes purging leaked secrets difficult. If versioned configuration management is needed, use a dedicated backup vault with encryption at rest, access control, retention policies, and secret-redacted diffing.

**Ansible Vault** encrypts sensitive variables stored alongside Ansible, but does not automatically encrypt artifacts written by **ios_config backup**. To encrypt backups at rest, add an explicit encryption step or use a secure storage system aligned with your key management policy.

## 10. From Backup to Drift Detection and Change Preparation

A safe workflow for network devices:

~~~mermaid
flowchart TD
    A[Select inventory and target devices] --> B[Verify OS, connection, read access]
    B --> C[Gather network facts]
    C --> D[Back up running-config]
    D --> E{Valid artifact and stored safely?}
    E -- No --> F[Stop and resolve error]
    E -- Yes --> G[Compare against baseline and change plan]
    G --> H[Apply controlled configuration]
    H --> I[Verify connectivity and network services]
    I --> J[Capture post-change backup under new name]
    J --> K[Record change ID, checksum, verification results]
~~~

A backup serves as a pre-change checkpoint, alongside:

- **Scope validation:** right host, site, device type, and functional group.
- **Expected diff review:** before configuring, use the diff/check mechanism supported by the selected network module; do not assume check-mode behavior is uniform across devices.
- **Reachability checks:** SSH, management, VLAN/routing, or ACL edits can sever access to the very device being configured.
- **Out-of-band (OOB) recovery path:** console access or an independent management channel whenever an operation risks dropping connectivity.
- **Vendor-specific rollback plan:** never assume a running-config file can be pushed back directly to restore state cleanly on every firmware; test restore methods beforehand.
- **Post-checks:** interfaces, neighbors, routes, reachability, and the exact services impacted by the change.

To compare two configurations, run diff tools in a restricted environment and **redact sensitive lines** before pasting into tickets or public reviews. Unexpected discrepancies should be investigated rather than blindly overwritten by a baseline.

## 11. Common Pitfalls When Gathering Facts and Backing Up

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| SSH timeout | Wrong management IP, ACL, routing, SSH port, overloaded device | Check inventory, network path, SSH service, and concurrency limits |
| Unrecognized prompt | Wrong **ansible_network_os**, incompatible firmware/prompt | Verify platform, plugins, and collection version |
| Privilege error reading config | Account lacks permissions or wrong enable secret | Grant appropriate least privilege, verify become configuration |
| **gather_facts: true** fails like a Linux host | Invoked setup mechanism incompatible with network device | Disable gather_facts and use a network facts module |
| Facts missing model/interfaces | Subset not requested or not provided by platform | Select appropriate subset and handle missing fields cleanly |
| Backup saved under wrong device name | Wrong inventory alias or ansible_host | Compare facts hostname with baseline and record inventory_hostname |
| Backup file empty or truncated | CLI pagination, session timeout, module/transport error | Check file size, checksum, contents, and module warnings |
| Pre-change backup overwritten | Reused filename/change_id | Enforce unique IDs and overwrite-prevention checks |
| Backup leaked in CI logs | Printed config stdout or debugged registered var | Apply no_log and restrict artifact/logging access |
| Backup valid yet cannot restore | Restore workflow untested or wrong config type | Establish a vendor restore procedure and test in lab |
| Backup is stale | Out-of-band edits occurred after snapshot | Take a fresh snapshot before the next change |
| `--check` finished with no backup created | Module skips side effects in check mode | Run real backup and verify the artifact |
| Running/startup mismatch | Changes not persisted to startup-config | Document config type and verify save policy |

## 12. Practice Exercises

**Exercise 1 – Facts or Configuration?** Given three requirements: checking the IOS version, saving the entire running-config before maintenance, and determining whether a port is up/down. Choose the right data type/module for each and explain the limitations of each measurement.

**Exercise 2 – Inventory Design.** Write an inventory for three IOS devices across two sites; use group vars for connection and network OS, and host vars for management addresses. Show how to supply login/enable passwords without committing plaintext to Git.

**Exercise 3 – Selective Fact Gathering.** Write tasks collecting **min** and **hardware** subsets and print hostname, model, and OS version. Add an assertion verifying the OS type or hostname against an approved baseline before running backups.

**Exercise 4 – Overwrite-Safe Backups.** For two maintenance windows **CHG001** and **CHG002**, design directory/file paths per device and per run. Compute a checksum after backup and mark completion only when the file exists, is non-empty, and matches the run ID.

**Exercise 5 – Spotting Secret Risks.** Someone adds a task debugging the entire **backup_result** and uploads the backup folder as a public CI artifact. Identify the risks and propose controls for logs, file permissions, encrypted storage, and retention.

**Exercise 6 – Explaining Drift.** Running-config and startup-config on a router differ after a configuration task. Explain why, which one should be backed up for rollback purposes, and why save behavior on the device must be stated explicitly.

**Exercise 7 – Rollback Readiness.** An ACL edit risks cutting SSH from the control node. Outline a workflow covering management path verification, pre-change backup, post-change connectivity checks, and console/OOB recovery if automated revert is impossible.

## 13. Key Takeaways for Multi-Device Operations

- **Facts describe the device**; **backups preserve configuration** at capture time. Both are needed for context and auditability.
- For IOS/IOS XE, use **ansible.netcommon.network_cli** and **cisco.ios.ios_facts** to gather information, and **cisco.ios.ios_config backup: true** to save running-config.
- Organize inventory and Vault by platform, privilege model, and host group; never output credentials or plaintext running-config to logs.
- Backup filenames must identify the **device, run ID, and snapshot type**. Confirm completion only after verifying file existence, non-zero size, and checksum.
- Backups support rollback, **not a universal cross-vendor restore command**. Test recovery procedures and maintain safe management access.
- Before fleet-wide changes, validate on a canary device, confirm network health/behavior, and expand in controlled batches with pre-change and post-change backups.

Combining facts, backups, artifact verification, and controlled execution enables Ansible to manage network device configurations consistently, maintain clear history, and reduce risk across multi-device infrastructure changes.
