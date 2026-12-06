# Choosing a Collection by Vendor, Platform, and Device Version

When using Ansible to manage network devices, knowing whether a device is made by **Cisco, Arista, or Juniper** is only the starting point. A single vendor may offer multiple product lines running **different network operating systems**; a single OS may span multiple firmware releases with differing features, CLI syntax, and APIs. Therefore, selecting a collection must answer three questions: **what platform does the device actually run, which protocol does it use to connect, and does that toolkit support the device version?**

This lesson belongs to the **Network Devices** chapter in the Ansible infrastructure configuration automation track. It connects with inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, and pre-change verification workflows. The ultimate goal is to choose the right set of plugins and modules to manage multiple devices consistently while avoiding pushing invalid configuration commands to production devices.

> **Principle:** Do not select a collection based solely on brand name, model name, or Ansible version. Cross-check **network OS → network OS version → transport/API → collection and collection version → ansible-core → specific module/feature** together.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Distinguish between **vendor**, **device family**, **network OS**, **network OS version**, and **collection version**.
- Select the appropriate collection for Cisco IOS/IOS XE, NX-OS, IOS XR, Arista EOS, Junos, or VyOS in common scenarios.
- Understand the role of `ansible.netcommon`, connection plugins, `ansible_network_os`, and module FQCNs.
- Locate the right documentation on platform support, `ansible-core` version requirements, dependencies, protocols, and supported modules.
- Pin versions in `requirements.yml`, verify with `ansible-galaxy`/`ansible-doc`, and validate before deployment.
- Recognize situations where you must stop and verify rather than applying a collection by guesswork.

## 2. Distinguishing Five Frequently Confused Details

For example, a network device might be described as follows:

```text
Vendor          : Cisco
Family/Model    : Catalyst (e.g., a model running IOS XE)
Network OS      : IOS XE
OS Version      : 17.x (illustrative only)
Protocol        : CLI over SSH
Collection      : cisco.ios
ansible_network_os : cisco.ios.ios
Example Module  : cisco.ios.ios_command
```

These are **distinct layers of information**:

| Concept | Question Answered | Examples |
| --- | --- | --- |
| Vendor | Who manufactures the device? | Cisco, Arista, Juniper |
| Hardware model/family | Which physical product family does it belong to? | Catalyst, Nexus, a Juniper line |
| Network OS/platform | Which operating system or API controls the device? | IOS XE, NX-OS, IOS XR, EOS, Junos |
| Device software version | What firmware/release is currently running? | IOS XE 17.x, NX-OS 9.x, EOS 4.x |
| Collection | Which package of Ansible modules, plugins, and content is installed on the **control node**? | `cisco.ios`, `cisco.nxos`, `arista.eos` |
| Collection version | Release version of the automation content | e.g., `cisco.ios` 11.6.0 |
| `ansible-core` version | The Ansible engine executing playbooks on the controller | e.g., 2.16 or another compatible version |

Do not confuse `cisco.ios` version **11.6.0** with IOS device version **11.6.0**: the first belongs to the **collection**, while the second (if any) belongs to the **device OS**. The two versioning schemes have separate lifecycles and compatibility matrices.

Similarly, a Cisco Nexus switch running NX-OS should not automatically be managed with `cisco.ios.*` modules just because the device carries a Cisco label.

## 3. Why Do Network Devices Need Specialized Collections?

Most network devices are unlike Linux servers with Python and a filesystem that Ansible can manipulate directly using standard Unix modules. Ansible typically runs network module logic **on the control node**, then interacts with the device via CLI, NETCONF, or HTTP API.

```mermaid
flowchart LR
    A["Playbook + inventory<br/>on control node"] --> B["ansible-core<br/>+ collections"]
    B --> C{"Connection plugin"}
    C -->|"network_cli / SSH"| D["Device CLI"]
    C -->|"netconf / SSH"| E["Device NETCONF"]
    C -->|"httpapi / HTTPS"| F["Device API"]
    D --> G["Device state and configuration"]
    E --> G
    F --> G
```

Each collection can provide:

- **Modules:** read state, save backups, or adjust configuration; for example `cisco.ios.ios_command` and `cisco.ios.ios_config`.
- **Cliconf plugins:** understand a platform's CLI interactions, detect prompts, and handle configuration modes.
- **Httpapi/netconf plugins:** integrate APIs or configuration protocols on supporting devices.
- **Resource modules:** manage a resource category such as interfaces, VLANs, BGP, or ACLs declaratively.
- **Documentation and metadata:** versions, `ansible-core` requirements, release notes, and supported capabilities.

**`ansible.netcommon`** is a collection providing shared communication components such as `ansible.netcommon.network_cli`, `ansible.netcommon.netconf`, `ansible.netcommon.httpapi`, and several generic CLI modules. This collection **does not replace** platform collections: you still typically need `cisco.ios`, `arista.eos`, etc., so Ansible understands device specifics.

Not every device is managed well with a generic module. If configuration changes require resource semantics, firmware differences, or vendor-specific APIs, prefer the platform collection/module documented by the maintainers for that use case.

## 4. Collection Selection Table by Network OS

The following table is a **starting reference**, not a guarantee that every model or release is compatible. Always check the collection documentation and support matrix at the time of use.

| Device or Operating System | Collection to Check | Common `ansible_network_os` | Read-Test Module |
| --- | --- | --- | --- |
| Cisco IOS, IOS XE | `cisco.ios` | `cisco.ios.ios` | `cisco.ios.ios_command` |
| Cisco NX-OS on Nexus | `cisco.nxos` | `cisco.nxos.nxos` | `cisco.nxos.nxos_command` |
| Cisco IOS XR | `cisco.iosxr` | `cisco.iosxr.iosxr` | `cisco.iosxr.iosxr_command` |
| Arista EOS | `arista.eos` | `arista.eos.eos` | `arista.eos.eos_command` |
| Juniper Junos | `junipernetworks.junos` | `junipernetworks.junos.junos` | `junipernetworks.junos.junos_command` |
| VyOS | `vyos.vyos` | `vyos.vyos.vyos` | `vyos.vyos.vyos_command` |

### Same Vendor Cisco, Three Different Platforms

- **IOS/IOS XE:** start with `cisco.ios`. Some IOS XE features have distinct APIs/data models and release behaviors; choosing the right collection does not guarantee every module works on every release.
- **NX-OS:** start with `cisco.nxos`; can communicate via CLI over SSH or NX-API when supported by the device and module.
- **IOS XR:** start with `cisco.iosxr`; CLI or NETCONF options depend on the module/platform.

Never change `ansible_network_os` to `cisco.ios.ios` on an NX-OS device just to clear a plugin error: that sets the wrong platform name and can cause prompts, commands, and parsing to break completely.

### Other Platforms Also Have Specific Options

- **Arista EOS:** `arista.eos` collection; can use SSH CLI or eAPI via the appropriate connection plugin.
- **Junos:** `junipernetworks.junos` collection; commonly uses NETCONF after enabling NETCONF on the device and installing dependencies on the controller. Some cases use SSH CLI.
- **VyOS:** `vyos.vyos` collection with `network_cli` connection for corresponding CLI modules.

**Note on Junos and Ansible distributions:** community documentation notes that `junipernetworks.junos` has been **removed from the Ansible 14 package**. This **does not mean** Junos devices can no longer be automated: you can still install the collection separately via `ansible-galaxy collection install junipernetworks.junos` if a compatible version exists. Be sure to verify maintenance status, deprecations, dependencies, and support before choosing it for a new project.

## 5. Choose the Connection Protocol Before Choosing a Module

Knowing the network OS alone is not enough to determine the connection path. One platform may support multiple protocols:

| Connection Plugin | Protocol | Use When |
| --- | --- | --- |
| `ansible.netcommon.network_cli` | CLI over SSH | The device supports SSH CLI and the collection provides a matching plugin |
| `ansible.netcommon.netconf` | NETCONF, usually over SSH | NETCONF is enabled on the device and supported by the module/plugin |
| `ansible.netcommon.httpapi` | HTTP/HTTPS API | An API such as eAPI or NX-API is enabled on the device and supported by the module |

Not every checkmark in a platform support table means **every module** in the collection works across every connection type. Check the **Requirements** section of the specific module and the **Platform Options** page.

Example for a Cisco IOS device group using SSH CLI:

```yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_user: netops
```

Example for Junos using NETCONF:

```yaml
---
ansible_connection: ansible.netcommon.netconf
ansible_network_os: junipernetworks.junos.junos
ansible_user: netops
```

These examples only declare **how Ansible connects**. To connect successfully, the device must also have the corresponding service enabled, routing/firewall access open, valid credentials, and controller dependencies (such as `ncclient` for NETCONF). **Do not confuse SSH CLI with NETCONF simply because both can run over SSH**.

### Distinguishing Three Key Identifiers

```yaml
- name: Get Cisco IOS version (read state)
  cisco.ios.ios_command:
    commands:
      - show version
```

In this example:

1. **`cisco.ios`** is the name of the installed collection.
2. **`cisco.ios.ios`** is the `ansible_network_os` value in inventory/group vars, selecting the platform plugin when using a compatible connection.
3. **`cisco.ios.ios_command`** is the **module FQCN** invoked in the playbook.

These three strings are related but **not interchangeable**. `ansible_network_os` is not where you put a module name such as `cisco.ios.ios_command`.

## 6. How Does the Device Version Affect Your Decision?

A collection may contain many modules for the same OS, yet individual modules can depend on:

- **CLI commands or API schemas** introduced in a specific firmware version.
- **Hardware generation and features/licenses**: a module for BGP or EVPN does not mean every model supports that feature.
- **Enabled protocols**: a device might support SSH CLI while lacking NETCONF/eAPI or having the endpoint disabled.
- **Parser behavior**: the same `show` command may produce slightly different output across releases; newer collections/modules may fix parsers or drop support for older releases.
- **Configuration application workflows**: commit, rollback/checkpoint, candidate configs, enable mode, or startup/running configs may differ.

For example, the **Cisco NX-OS Platform Options** documentation lists a support matrix by **Nexus family and minimum NX-OS version**. Thus, for a Nexus N9k running very old firmware, the right question is not only "is `cisco.nxos` installed?" but "**are the model, NX-OS release, protocol, and target module within the tested support range?**"

If the device version falls outside documented coverage:

1. **Do not assume compatibility** just because `show version` returns output.
2. Check release notes, support matrices, issue trackers, and collection/vendor upgrade guides.
3. Test the module in a lab or on a representative device with the exact model/firmware.
4. Without evidence, mark support as **unverified** and consult operations/vendor teams before making production changes.

**A working read module does not prove a configuration module is safe.** Read commands can succeed while configuration modules fail due to privileges, parser differences, or API version mismatches.

## 7. `ansible-core` and Collections Have Independent Lifecycles

Collections are released independently from `ansible-core`. Two Ansible installations set up in different ways may also include different collection sets:

- `ansible-core` contains the engine and builtin components; **it does not include all network collections by default**.
- The community `ansible` package bundles a set of collections, but **the list changes across releases**.
- Collections installed separately via `ansible-galaxy` have their own lifecycles and versions; upgrading `ansible-core` does not guarantee collections are upgraded too.

To choose the right versions, check all layers together:

| Layer | What to Verify |
| --- | --- |
| `ansible-core` | Controller version and versions supported by the collection |
| Platform collection | Release version, required modules, changelog/deprecations |
| `ansible.netcommon` | Version and compatible connection plugin dependencies |
| Controller | Python runtime and protocol libraries such as `ncclient` |
| Network OS | Model, firmware, API/CLI, and configuration specifics |
| Runtime/pipeline | Are exact versions installed in CI/execution environment, or only on the author's laptop? |

For example, at the time the reference documentation was checked, the `cisco.ios` collection page listed version **11.6.0** requiring `ansible-core` **2.16.0 or higher**. That number is **not a permanent rule for the future**: when using another collection version, check that specific version's page and actual compatibility metadata.

If your system runs an older `ansible-core`, do not blindly pick the **latest collection**. You may need a planned controller upgrade or a compatible, maintained collection version tested with the target devices.

## 8. Six-Step Collection Selection Workflow

Use the following workflow before onboarding a new device into automation scope:

```mermaid
flowchart TD
    A["1. Record vendor, model,<br/>network OS + release"] --> B["2. Identify protocol<br/>SSH CLI, NETCONF, HTTP API"]
    B --> C["3. Locate platform collection<br/>and target modules"]
    C --> D{"4. Compatibility matrix<br/>satisfied?"}
    D -->|No| E["Stop default selection;<br/>check docs/vendor, test in lab"]
    D -->|Yes| F["5. Lock collection version<br/>+ dependencies"]
    E --> D
    F --> G["6. Read-only test,<br/>check mode, and staging"]
    G --> H{"Results pass?"}
    H -->|No| E
    H -->|Yes| I["Add to standard inventory<br/>and review workflow"]
```

### Step 1 — Gather Device Information

With appropriate read access, the operator or asset management system records **hostname, vendor, model, network OS, firmware, serial number if allowed by policy, active features, and management protocols**. Commands like `show version` vary by platform; do not run a generic command across all vendors if a device does not support it.

### Step 2 — Verify Available Transports

Confirm SSH CLI, NETCONF, or HTTP API is enabled per policy. Verify routing, firewalls, ports, TLS, and authentication. Never enable an insecure API just because a sample playbook uses that protocol.

### Step 3 — Choose the Collection and Correct Module

For example, to manage VLANs on Cisco NX-OS: look up `cisco.nxos` and `cisco.nxos.nxos_vlans`, then read **each module's documentation page** for supported states, connection requirements, and compatibility. For EOS, find the corresponding module in `arista.eos` rather than swapping the Cisco module namespace and assuming parameters are identical.

### Step 4 — Cross-Check Versions and Support Policy

Read release notes, "Supported ansible-core versions", platform options, firmware/support matrices, and dependencies. If an old version is deprecated or unmaintained, plan an upgrade path and validate it in a lab.

### Step 5 — Record Dependencies and Pin Versions

Pin collection versions in `requirements.yml` and use the exact same set across developer machines, CI, and execution environments. Every version bump should go through a PR, changelog review, regression tests on critical tasks, and rollback validation.

### Step 6 — Validate on a Sample Device Before Configuring

Test inventory, module availability, connections, read-only commands, and backups before attempting small changes in staging. For production networks, evaluate connection-loss risk, rollback, and platform-specific commit/confirm mechanisms.

## 9. Hands-On: Selecting Collections for IOS and EOS

This lab demonstrates **collection selection, connections, and read-only status commands**. To actually execute it, you need suitable IOS/EOS devices or simulators, SSH access, and valid credentials; this **is not** a self-contained device-provisioning lab.

### Step 1 — Directory Structure on the Control Node

```text
network-lab/
├── requirements.yml
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           ├── ios.yml
│           └── eos.yml
└── show-versions.yml
```

### Step 2 — Declare Required Collections

File `requirements.yml`:

```yaml
---
collections:
  - name: ansible.netcommon
    version: "==8.7.1"
  - name: cisco.ios
    version: "==11.6.0"
  - name: arista.eos
    version: "==12.3.0"
```

These version numbers **illustrate how to pin versions listed in documentation at the time of writing**, not a recommendation to always use these exact numbers. Before installing, verify compatibility with your `ansible-core`, Python, dependencies, and network OS. If conflicts occur, adjust **the entire version set** and re-test rather than removing pins arbitrarily.

Install on the **control node**:

```bash
ansible --version
ansible-galaxy collection install -r requirements.yml
ansible-galaxy collection list

# Inspect syntax and requirements of the installed modules.
ansible-doc cisco.ios.ios_command
ansible-doc arista.eos.eos_command
```

If only `ansible-core` is installed, ensure `ansible.netcommon` and platform collections are present. In CI environments, install collections from the same requirements file and run inside a version-pinned Python/Ansible environment.

### Step 3 — Group Devices by OS

File `inventories/lab/hosts.yml`:

```yaml
---
all:
  children:
    ios:
      hosts:
        rtr-ios.lab.example.test:
          ansible_host: rtr-ios.lab.example.test
    eos:
      hosts:
        sw-eos.lab.example.test:
          ansible_host: sw-eos.lab.example.test
```

The `.example.test` names are **placeholders** only. They do not resolve to reachable devices. In real usage, replace them with addresses/hostnames of authorized lab devices.

File `inventories/lab/group_vars/ios.yml`:

```yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_user: netops
```

File `inventories/lab/group_vars/eos.yml`:

```yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: arista.eos.eos
ansible_user: netops
```

Because both platforms in this example expose SSH CLI, we choose `network_cli`. **What differs is `ansible_network_os` and the modules**. If EOS uses eAPI instead of CLI, you must check the `httpapi` connection, endpoint configuration, TLS options, and supported modules instead of swapping a single string arbitrarily.

This example assumes suitable SSH keys or SSH agent configuration. If using passwords, manage them via **Ansible Vault or a secret manager** with restricted read permissions; never store plaintext `ansible_password` in Git. Operators should grant only device privileges appropriate for testing.

### Step 4 — Read-Only Version Playbook per Operating System

File `show-versions.yml`:

```yaml
---
- name: Read version on Cisco IOS or IOS XE
  hosts: ios
  gather_facts: false
  tasks:
    - name: Run show version over CLI
      cisco.ios.ios_command:
        commands:
          - show version
      register: ios_version
      changed_when: false

    - name: Display output on controller
      ansible.builtin.debug:
        var: ios_version.stdout_lines

- name: Read version on Arista EOS
  hosts: eos
  gather_facts: false
  tasks:
    - name: Run show version over CLI
      arista.eos.eos_command:
        commands:
          - show version
      register: eos_version
      changed_when: false

    - name: Display output on controller
      ansible.builtin.debug:
        var: eos_version.stdout_lines
```

These tasks only execute **read-only status** commands. Output may contain models, serial numbers, versions, and internal management details; store and share output according to organizational policy.

### Step 5 — Pre-Execution Checks

```bash
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml \
  show-versions.yml --syntax-check
ansible-playbook -i inventories/lab/hosts.yml \
  show-versions.yml --list-hosts
```

Once inventory, credentials, and lab devices are confirmed:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  show-versions.yml --limit ios

ansible-playbook -i inventories/lab/hosts.yml \
  show-versions.yml --limit eos
```

**Expected observation:** one control node reads information from two different network operating systems, with each group using an appropriate network OS plugin and module. If no physical or lab devices are available, stop at the static checks; do not claim connectivity was verified.

## 10. Comparison Example with Junos and NETCONF

For a Juniper device running Junos with NETCONF support, a typical group configuration might look like:

```yaml
---
ansible_connection: ansible.netcommon.netconf
ansible_network_os: junipernetworks.junos.junos
ansible_user: netops
```

Additional preparation required:

1. Ensure NETCONF is enabled and reachable on the device (typically over SSH on the configured NETCONF port).
2. Install `ncclient` in the control node's Python environment if required by the connection/plugin.
3. Install **`junipernetworks.junos`** via `ansible-galaxy collection install` if it is not included in your Ansible distribution.
4. Verify the collection version is compatible with `ansible-core` and the device's Junos release.
5. Choose Junos modules and check their docs to see whether CLI or NETCONF is required, especially for configuration modules.

Example commands to verify dependencies and collections on the controller:

```bash
python -m pip show ncclient
ansible-galaxy collection list
ansible-doc junipernetworks.junos.junos_command
```

Do not switch a Junos device to `ansible.netcommon.network_cli` merely because a NETCONF connection fails before finding the root cause: the NETCONF backend may be disabled, blocked by the network, or missing a dependency. Connection settings must align with device capabilities, policy, and the specific module.

## 11. Using Resource Modules Within Their Scope

When managing VLANs or interfaces, prefer checking the documentation of the corresponding **resource module** in the collection rather than sending a generic CLI command string across all devices.

Illustrative example showing how to **gather** VLAN state from Cisco IOS using a resource module (requires supporting collection, device, and version):

```yaml
---
- name: Gather VLANs on IOS devices
  hosts: ios
  gather_facts: false
  tasks:
    - name: Retrieve current VLAN configuration
      cisco.ios.ios_vlans:
        state: gathered
      register: vlan_state

    - name: Display gathered data structure
      ansible.builtin.debug:
        var: vlan_state.gathered
```

Here `state: gathered` reads data **without modifying VLANs**; actual behavior still depends on firmware, module version, and access privileges. When writing tasks to create/update/delete VLANs, carefully review module-supported states such as `merged`, `replaced`, `overridden`, or `deleted` (if available), because some states have a very broad impact scope.

**Never assume** `cisco.ios.ios_vlans` shares identical parameters or behavior with `arista.eos.eos_vlans` or `cisco.nxos.nxos_vlans`. They may follow a similar resource model yet still differ in support matrices and platform specifics.

### Is a Generic Collection Enough?

`ansible.netcommon.cli_command` can run certain CLI commands across multiple platforms over `network_cli`. It is useful for simple observational tasks, but does not eliminate differences in configuration syntax, parsers, or semantics.

Example:

```yaml
- name: Read version via generic CLI if platform supports it
  ansible.netcommon.cli_command:
    command: show version
  register: device_version
  changed_when: false
```

For devices without a `show version` command, this approach does not fit. For complex configuration changes, platform-specific modules usually provide clearer control.

## 12. Prioritize Compatibility and Maintainability When Choosing Versions

Do not look only at whether `ansible-galaxy collection install` succeeded. A reliable selection requires:

- **Version policy:** use an explicit release with documented `ansible-core` support and no critical deprecations for required modules.
- **Clear dependencies:** verify `ansible.netcommon`, Python libraries, connection plugins, and APIs are compatible.
- **Platform documentation:** check hardware family, network OS release, transport, and specific features.
- **Reproducibility:** record `requirements.yml`, Python/`ansible-core` versions, and execution environment configuration.
- **Regression testing:** before upgrading a collection, test status reads, backups, and key configuration tasks on a representative device.
- **Trusted distribution sources:** use Ansible Galaxy/Automation Hub or an approved internal registry, verifying source/integrity where supported.

### Pinning Versions and Managing Upgrades

`ansible-galaxy` supports version specifiers, for example:

```bash
# Illustrates syntax for installing a pinned version.
ansible-galaxy collection install 'cisco.ios:==11.6.0'

# Check currently installed collections and their versions.
ansible-galaxy collection list
```

In Linux/macOS shells, single quotes around the version expression prevent the shell from interpreting special characters. In `requirements.yml`, you can write `version: "==11.6.0"` without relying on shell quoting.

Never upgrade a collection to the latest version in production without reading the release notes. A new release can add modules, change parsers, remove old APIs, or raise `ansible-core` requirements. Likewise, upgrading switch/router firmware may require re-testing existing playbooks.

## 13. Deployment Verification and Check-Mode Limitations

A verification pipeline should span multiple tiers:

| Tier | Tool | Question Answered |
| --- | --- | --- |
| 1 | `ansible --version`, `ansible-galaxy collection list` | Does the controller have the right engine and collections? |
| 2 | `ansible-doc <FQCN>` | Does the module exist, and what are its requirements and options? |
| 3 | `ansible-inventory --graph`, `--list-hosts` | Which hosts/groups will be targeted? |
| 4 | `--syntax-check` and linting | Does the playbook have obvious syntax, formatting, or rule errors? |
| 5 | Read-only modules like `ios_command` | Do SSH/NETCONF/API and the module work on a **sample device**? |
| 6 | Backups and `--check --diff` where supported by the module | Predict impact before changing configuration |
| 7 | Canary/staging + post-run checks | Did the system reach desired state and retain connectivity? |

**Note:** not all network modules fully support `check_mode` and `diff_mode`. Many network changes can drop management sessions or require commit/confirm, reboots, or routing process restarts. A `--check` run reporting no changes **does not prove** the device will be unaffected during a real run.

In addition, `--diff` and configuration backups may expose hostnames, network addresses, keys, or hashed passwords; protect artifacts, repositories, CI logs, and read permissions. Never publish full running configurations as proof of lab completion.

When modifying production devices, prepare a platform-based rollback plan (checkpoint/rollback, commit confirmed, or appropriate config backups), choose a maintenance window, and scope targets with `--limit`/`serial` when necessary. **Git reverting a playbook does not automatically revert device configuration.**

## 14. When Must You Stop and Verify Further?

Situations requiring caution:

| Situation | Sound Decision |
| --- | --- |
| Vendor is known, but network OS/release is unknown | Gather platform and firmware details first |
| New Cisco device runs NX-OS, playbook uses `cisco.ios.*` | Switch to evaluating `cisco.nxos` and corresponding modules |
| Collection installs, yet module reports feature unsupported | Check support matrix, firmware, module version, and licensing |
| No SSH CLI, but NETCONF is available | Evaluate `netconf` and supporting collection/plugin; do not force `network_cli` |
| `junipernetworks.junos` is not bundled in the current Ansible package | Install and manage the collection separately if appropriate; check maintenance status |
| New collection requires a newer `ansible-core` than current controller | Choose a compatible version set or plan a controller upgrade |
| Read command succeeds, but configuration task fails | Check privileges, configuration mode, API, and module docs |
| Firmware falls outside published support range | Do not assume compatibility; test in lab and consult vendor/maintainers |
| Test run risks disconnecting the target device | Prepare an out-of-band management channel and rollback beforehand |

## 15. Common Troubleshooting Scenarios

### `couldn't resolve module/action 'cisco.ios.ios_command'`

This is usually a **control node** issue: the `cisco.ios` collection is not installed, is missing from the collection search path, or has a version/path mismatch. Check:

```bash
ansible-galaxy collection list
ansible-doc cisco.ios.ios_command
```

### `network os cisco.ios.ios is not supported` or Plugin Load Failure

Verify that `ansible_network_os` matches the exact plugin name in the installed collection, that `ansible.netcommon` is present, and that collection versions are compatible with `ansible-core`. Never swap in another OS's plugin name just to bypass the error.

### Connection Timeout or Authentication Failed

This is usually a transport or authentication issue: wrong inventory host/port, SSH/API not enabled, firewall block, incorrect key or password, or insufficient user privileges. Before blaming the module, verify the connection type and real device endpoint.

### `show version` Succeeds, Yet Configuration Module Fails

Read commands may succeed while configuration tasks require **enable** mode, additional privileges, a different API, or a matching parser. On platforms supporting enable mode, you may need:

```yaml
ansible_become: true
ansible_become_method: enable
```

These settings **do not apply blindly to all platforms**; read the platform documentation to confirm enable-mode support and how to provide `become_password` securely. If the device does not use this model, use the specific method documented by the collection.

### Playbook Behaves Differently After Upgrading a Collection

Review changelogs, porting guides, `ansible-core` version, dependencies, and syntax or plugin changes. Test the same playbook on a lab device before upgrading production. Pinning back to a compatible version is only a temporary measure if paired with a plan to address the underlying cause.

## 16. Scenario Exercises

### Scenario A — One Vendor, Two Operating Systems

The operations team manages:

- Device A: Cisco Catalyst running IOS XE 17.x.
- Device B: Cisco Nexus running NX-OS 9.x.
- Both allow CLI management over SSH.

**Question:** should you select one collection or two, and which `ansible_network_os` values should you use?

**Suggested answer:** typically choose `cisco.ios` with `cisco.ios.ios` for Device A, and `cisco.nxos` with `cisco.nxos.nxos` for Device B; both can use `ansible.netcommon.network_cli` if supported by the modules/platform. You must still check the support matrix for the **exact model and firmware**.

### Scenario B — Junos with NETCONF, Controller Just Upgraded Ansible

After upgrading the Ansible package, a Junos playbook reports `junipernetworks.junos.junos_config` is missing.

**Question:** is this definitely caused by the Junos firmware?

**Suggested answer:** not necessarily. Run `ansible-galaxy collection list`, verify whether the collection was installed separately (since it is no longer bundled in Ansible 14), and inspect `ansible-doc` and dependencies; only then check NETCONF connectivity, `ncclient`, and the device.

### Scenario C — Module Exists, Yet the Device Is Old

The latest collection includes a BGP management module. A router runs old firmware outside the published support matrix, though `show version` works.

**Question:** can you conclude the BGP module will run safely?

**Suggested answer:** no. Cross-check the support matrix and module capabilities, test in a lab with the exact model/firmware, and establish rollback and access controls. Succeeding with `show version` only proves basic communication works.

### Scenario D — Two Different CI Environments

A laptop uses `cisco.ios` 11.x while CI uses 9.x; device firmware is identical, yet the output parser behaves differently.

**Question:** how should you make results reproducible?

**Suggested answer:** standardize and pin `ansible-core`, collections, and Python dependencies in requirements/execution environments; test together in a lab and promote version updates through PRs. Never assume "same collection name" means "identical behavior."

## 17. Pre-Production Collection Approval Checklist

- [ ] Accurately identified the **vendor, model, network OS, and firmware** of the device group.
- [ ] Confirmed the active management protocol (SSH CLI/NETCONF/HTTP API) and network policy.
- [ ] Looked up the matching platform collection, `ansible_network_os`, and **module FQCN** for the task.
- [ ] Read the **support matrix, module requirements, release notes**, and relevant deprecations.
- [ ] Verified `ansible-core`, Python, and `ansible.netcommon`/dependency requirements.
- [ ] Pinned versions and standardized the runtime across developer machines, CI, and deployment controllers.
- [ ] Verified device permissions, credential storage, and Ansible Vault/secret backend.
- [ ] Executed lint/syntax/inventory checks, read-only status verification, and backups on a test device.
- [ ] Evaluated `--check --diff` support, rollout blast-radius limits, and the rollback plan.
- [ ] Recorded test results **on the exact model and firmware**, rather than equating collection installation with compatibility.

## Key Takeaways

- **Collections align with network platforms**, not generic vendor names. Cisco IOS/IOS XE, NX-OS, and IOS XR use different collections.
- **Firmware version, collection version, and `ansible-core` are three independent versioning systems**; verify compatibility for each pair and specific feature.
- **`ansible.netcommon` provides common connection plugins**; platform modules and plugins normally reside in dedicated collections.
- **`ansible_network_os`, `ansible_connection`, and module FQCN are three distinct concepts**.
- **Pin versions, test read-only commands, validate in a lab, and review changes** before configuring production devices; never treat a clean install as proof of support.

### References

- [Ansible — How Network Automation is Different](https://docs.ansible.com/projects/ansible/latest/network/getting_started/network_differences.html): controller architecture, connection plugins, and platform collections.
- [Ansible — Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_index.html): network OS matrix, `ansible_network_os`, CLI/NETCONF/HTTP API.
- [Ansible — Cisco IOS collection](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/index.html): module index and Ansible version requirements.
- [Ansible — Cisco NX-OS Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_nxos.html): connections and hardware/firmware support matrix.
- [Ansible — Arista EOS collection](https://docs.ansible.com/projects/ansible/latest/collections/arista/eos/index.html): EOS module catalog.
- [Ansible — Juniper Junos collection](https://docs.ansible.com/projects/ansible/latest/collections/junipernetworks/junos/): distribution status notice and standalone installation instructions.
- [Ansible — NETCONF-enabled Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_netconf_enabled.html): NETCONF requirements and `ncclient`.
- [Ansible — ansible.netcommon](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/): common connections and network modules.
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): pinning versions, `requirements.yml`, and `ansible-galaxy`.
