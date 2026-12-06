# Using Network Resource Modules and Input Data Models

When automating switch, router, and firewall configurations with Ansible, administrators often start with CLI commands such as `interface Loopback123`, `description ...`, or `shutdown`. This works at small scale, but makes it hard to compare state across multiple devices, verify changes, and reuse logic across environments. **Network resource modules** solve part of this problem by modeling **network resources as structured data**, letting the module translate that data into device-appropriate operations.

This lesson belongs to the **Network Devices** chapter and focuses on choosing network resource modules, understanding the `config`/`state` model, preparing YAML/Jinja2 data, validating offline with `rendered` and `parsed`, reading state with `gathered`, and applying changes only after assessing scope. Examples use **Cisco IOS in a lab** via the `cisco.ios` collection; the general concepts apply to other device collections, though **schemas across different modules are not automatically identical**.

## 1. What Types of Configuration Do Network Resource Modules Manage?

A resource module targets **one logical resource category** rather than the entire device configuration. For example:

| Resource Category | Cisco IOS Module Example | Data Scope |
| --- | --- | --- |
| Interface attributes | `cisco.ios.ios_interfaces` | Interface name, description, admin enable/disable, MTU, and module-supported attributes. |
| L3 addressing | `cisco.ios.ios_l3_interfaces` | IPv4/IPv6 addresses assigned to interfaces. |
| L2 attributes | `cisco.ios.ios_l2_interfaces` | Access VLAN, trunking, and switching attributes. |
| VLANs | `cisco.ios.ios_vlans` | List of VLANs and related attributes. |
| Routing configuration | `cisco.ios.ios_static_routes` | Static routes and next hops per module schema. |

This separation means changing a port description may live in `ios_interfaces`, while IP addresses belong in `ios_l3_interfaces`. A single interface on a device may be managed simultaneously by **multiple resource modules**, each responsible for one slice of its configuration.

Not every device type offers all of the modules above. Module names, parameters, supported states, and constraints depend on the **collection**, **collection version**, **network OS**, and **device capabilities**.

### From Declarative Data to Device Configuration

```mermaid
flowchart TD
    A["Inventory + group_vars / host_vars"] --> C["Desired data: config"]
    B["Git: YAML / Jinja2 / rules"] --> C
    C --> D["Network resource module + state"]
    D --> E{"Which mode?"}
    E -->|"rendered"| F["Expected commands, offline"]
    E -->|"parsed"| G["Structured data from sample CLI"]
    E -->|"gathered"| H["Structured data read from device"]
    E -->|"merged / replaced / ... "| I["Apply config changes on device"]
    H --> J["Compare / audit"]
    I --> K["Re-read and verify operations"]
```

The resource module model separates three concerns: **desired data**, **the behavior requested via `state`**, and **observed results**. This forms a foundation for managing configuration consistently across many devices, detecting drift, and reviewing changes before applying them.

## 2. Two Core Fields: `config` and `state`

General form:

```yaml
- name: Configure a network resource
  namespace.collection.resource_module:
    config: <resource_data>
    state: merged
```

Where:

- `config` supplies data matching the **input schema (argspec)** of the specific resource module. For multi-instance resources such as interfaces, `config` is usually a **list of dictionaries**; for global resources, it may be **a single dictionary**.
- `state` instructs the module **which behavior to perform** on the resource: merge/add, replace, delete, gather, render CLI, or parse CLI into structured data.
- `namespace.collection.resource_module` is the Fully Qualified Collection Name (FQCN), such as `cisco.ios.ios_interfaces`. The FQCN clarifies which collection owns the module and avoids naming collisions across vendors.

### Input Model of `ios_interfaces`

Example of valid YAML data for interface attributes:

```yaml
---
ios_interfaces_desired:
  - name: Loopback123
    description: "LAB - monitored by Ansible"
    enabled: true
  - name: Loopback124
    description: "LAB - backup test interface"
    enabled: true
```

Reading the structure layer by layer:

| Path | Data Type | Meaning |
| --- | --- | --- |
| `ios_interfaces_desired` | List | Project variable holding the desired interfaces. |
| `ios_interfaces_desired[0]` | Dictionary | A specific interface to manage. |
| `name` | String, required per item | Exact platform interface name, e.g., `Loopback123`. |
| `description` | String | Operational description of the interface. |
| `enabled` | Boolean `true` or `false` | Administrative state: `true` enables the port, `false` shuts it down. |

Each list item corresponds to one interface; `name` serves as the key matched against existing device resources. **Exact names and data types matter**: for instance, `enabled: "false"` is a **string**, not a boolean, which can trigger parameter validation errors or unexpected behavior. Always use `enabled: false` when you genuinely intend to disable an interface.

These fields represent only part of the `cisco.ios.ios_interfaces` argspec. Before adding `speed`, `duplex`, `mtu`, `mode`, or vendor-specific fields, check the module documentation and hardware capabilities. **Do not place IP addresses in `ios_interfaces`**; for Cisco IOS, use `cisco.ios.ios_l3_interfaces` to manage L3 addressing.

Example configuring L3 addressing independently on a lab loopback:

```yaml
- name: Configure L3 address on loopback
  cisco.ios.ios_l3_interfaces:
    config:
      - name: Loopback123
        ipv4:
          - address: 192.0.2.123/32
    state: merged
```

`192.0.2.0/24` is a documentation range; use this example only in an appropriate test environment. IP configuration can impact live routing, so never copy this directly onto production devices.

### Why Is the Model Not Completely Vendor-Independent?

Ansible provides a **consistent user experience** (`config`, `state`, `gathered`, `rendered`, `parsed`), but each module defines its own schema reflecting device features. For example, data structured for `cisco.ios.ios_l3_interfaces` is not guaranteed to work unchanged with `arista.eos.eos_l3_interfaces` or `junipernetworks.junos.junos_l3_interfaces`. When switching vendors or resource modules, check field names, address formats, valid values, supported states, and behavioral differences.

## 3. Understanding Resource Module States

Commonly supported states:

| `state` | How Does the Module Behave? | Modifies Device Config? | When to Use? |
| --- | --- | --- | --- |
| `merged` | Merges declared fields into existing resources; generally preserves unmentioned attributes. | Possibly. | Adding or updating a few attributes within a narrow scope. |
| `replaced` | For listed resources, replaces configuration within the **module-managed scope** using declared data. | Possibly. | Controlling all attributes for specific interfaces. |
| `overridden` | Treats the input list as the authoritative state for the **entire resource group** managed by the module. | Can alter/remove broadly. | Only when scope is fully understood and recovery paths exist. |
| `deleted` | Deletes or resets configuration attributes within the module's supported scope. | Possibly. | Cleaning up managed configuration with approval. |
| `gathered` | Reads resource configuration from the device and returns structured data. | **No.** | Auditing, snapshots, drift detection. |
| `rendered` | Converts `config` into native device commands offline. | **No.** | Previewing how data translates into CLI commands. |
| `parsed` | Parses native config text supplied via `running_config` into structured data. | **No.** | Normalizing backups or CLI configs for comparison. |

Some resource modules support additional states such as `purged`; **do not assume every module supports the exact same set of states**. Check `ansible-doc <FQCN>` for actual `choices`. In some global modules, `replaced` and `overridden` behave identically because only one global configuration object exists.

### Comparison Example on an Existing Interface

Suppose `Loopback123` currently has:

```text
interface Loopback123
 description old-lab-description
 no shutdown
```

Input provided:

```yaml
config:
  - name: Loopback123
    description: "LAB - monitored by Ansible"
state: merged
```

`merged` updates `description` as declared while generally leaving unmentioned attributes—such as the interface `shutdown` state—untouched. With `replaced`, other attributes within **that same managed scope** may be reset to defaults if omitted from input. With `overridden`, interfaces **not listed** may also be affected.

**Never test `overridden` with a list containing only one loopback on a device carrying live traffic.** Some modules can strip configuration from other interfaces, including management ports; losing SSH/`network_cli` at that point prevents the playbook from fixing anything further. Use console/out-of-band management and formal change approval whenever broad changes are unavoidable.

**`deleted` does not mean removing hardware or always deleting the physical interface.** It removes or resets attributes within the module's scope. Exact behavior for loopbacks, VLANs, physical ports, or routes depends on the module and platform.

## 4. Preparing the Collection and Cisco IOS Connection

### Step 1. Install and Inspect Collections

On the **control node**:

```bash
ansible --version
ansible-galaxy collection install cisco.ios ansible.netcommon
ansible-galaxy collection list
ansible-doc cisco.ios.ios_interfaces
ansible-doc cisco.ios.ios_l3_interfaces
```

`cisco.ios` provides Cisco IOS modules; `ansible.netcommon` provides widely used network connection plugins such as `network_cli`. They may already exist if you installed the full `ansible` package, but **do not assume they ship with `ansible-core`**. In CI/CD, pin compatible collection versions in `requirements.yml` and install the tested versions consistently.

### Step 2. Configure Inventory

Example structure:

```text
ansible-network-lab/
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       └── ios.yml
├── desired_interfaces.yml
├── offline-render.yml
├── offline-parse.yml
├── sample-running-config.txt
├── gather.yml
└── configure.yml
```

**`inventory/hosts.yml`**:

```yaml
---
all:
  children:
    ios:
      hosts:
        ios-lab-01.example.internal:
          ansible_host: 192.0.2.10
```

**`inventory/group_vars/ios.yml`**:

```yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_user: netops
ansible_become: true
ansible_become_method: enable
```

Addresses, hostnames, and accounts are lab examples; `192.0.2.10` is a documentation address that must be replaced with the real address of a device you manage.

Unlike typical Linux hosts, network devices use specialized connection plugins. For Cisco IOS over SSH CLI, `ansible_connection: ansible.netcommon.network_cli` and `ansible_network_os: cisco.ios.ios` tell Ansible how to communicate and which platform plugin to load. `become_method: enable` enters privileged mode on IOS if required by the device.

**Do not store plaintext login or enable passwords** in inventory. Use SSH keys where supported, Ansible Vault, secret managers, and automation platform credentials. The control node needs network reachability to the device; verify SSH fingerprints/host keys per policy before connecting.

### Step 3. Separate Data from Playbook Logic

**`desired_interfaces.yml`**:

```yaml
---
ios_interfaces_desired:
  - name: Loopback123
    description: "LAB - monitored by Ansible"
    enabled: true
  - name: Loopback124
    description: "LAB - backup test interface"
    enabled: true
```

This is the input *source of truth* for the lab. Across environments, you can organize variables by group and host:

- `group_vars/ios.yml`: connection settings, network OS, and group-wide values.
- `host_vars/<device>.yml`: device-specific configurations, interface names, and host-level variables.
- `vars_files` in the playbook: explicit project datasets that are easy to inspect.
- Jinja2 templates or filters constructing data from inventory, provided the final output **matches the module's argspec**.

For interfaces, ensure `name` values are exact and unique, and never accidentally coerce `true`/`false` booleans into strings. Across environments, keep desired state in Git distinct from `gathered` device snapshots: **never automatically overwrite your source of truth with live device state**.

## 5. Offline Command Rendering with `state: rendered`

Before touching a device, inspect what commands the module will generate from your planned data.

**`offline-render.yml`**:

```yaml
---
- name: Preview interface configuration without connecting to devices
  hosts: localhost
  gather_facts: false
  connection: local
  vars_files:
    - desired_interfaces.yml

  tasks:
    - name: Convert interface model into IOS commands
      cisco.ios.ios_interfaces:
        config: "{{ ios_interfaces_desired }}"
        state: rendered
      register: interface_preview

    - name: Display rendered commands
      ansible.builtin.debug:
        var: interface_preview.rendered
```

Run on the control node:

```bash
ansible-playbook offline-render.yml
```

`interface_preview.rendered` returns the list of Cisco IOS configuration lines generated from `config`. Exact output varies by collection, version, and input data; it may look like `interface Loopback123`, `description ...`, `no shutdown`. **Do not guess exact command ordering or full output without viewing actual results.**

`rendered` **does not connect to devices or compare against existing configuration**. It answers "what CLI does this YAML input translate into?", not "which commands actually need to run compared to the live device?" To determine the real delta, fetch actual configuration and run the module in the appropriate state.

## 6. Offline CLI Parsing with `state: parsed`

When you have a `running-config` captured from a lab or backup, you can convert an IOS configuration section into structured data using the same schema.

**`sample-running-config.txt`** (interface section excerpt used as a sample):

```text
interface Loopback123
 description Previous lab setting
 no shutdown
!
interface Loopback124
 shutdown
!
```

**`offline-parse.yml`**:

```yaml
---
- name: Convert IOS configuration sample into interface data model
  hosts: localhost
  gather_facts: false
  connection: local

  tasks:
    - name: Read and parse interface config from sample file
      cisco.ios.ios_interfaces:
        running_config: "{{ lookup('ansible.builtin.file', 'sample-running-config.txt') }}"
        state: parsed
      register: parsed_config

    - name: Print parsed structured data
      ansible.builtin.debug:
        var: parsed_config.parsed
```

Run:

```bash
ansible-playbook offline-parse.yml
```

`parsed` reads the **native configuration string in `running_config`** and returns `parsed_config.parsed`, typically a list of dictionaries containing `name` and recognized attributes. For `cisco.ios.ios_interfaces`, the input should match the format returned by `show running-config | section ^interface`. The sample includes only valid interface lines to keep the focus on the data model.

**Do not use `parsed` as a way to fetch live data from a device**: the module makes no network connections in this state—it parses the string you supply. Moreover, a parser recognizing a subset of attributes does not guarantee every line in running-config is preserved. Attributes outside `ios_interfaces` scope may require another resource module.

### Useful Data Cycle

```text
Sample CLI config  --parsed-->  YAML/JSON structure
                                       |
                                 inspect / edit
                                       |
Desired data       --rendered--> expected IOS commands
```

You can combine `parsed`/`rendered` in offline tests to learn schemas, design Git data structures, and compare datasets. However, **render-parse is not proof that a real device will accept the commands** or that runtime operational state is healthy.

## 7. Gathering Live Configuration with `state: gathered`

When ready to access the IOS lab, run the same module with `state: gathered`.

**`gather.yml`**:

```yaml
---
- name: Gather and verify IOS lab interface configuration
  hosts: ios
  gather_facts: false

  tasks:
    - name: Read interface resource configuration from device
      cisco.ios.ios_interfaces:
        state: gathered
      register: observed_interfaces

    - name: Display structured data
      ansible.builtin.debug:
        var: observed_interfaces.gathered

    - name: Select Loopback123 from gathered data
      ansible.builtin.set_fact:
        target_loopback: >-
          {{
            (observed_interfaces.gathered
             | selectattr('name', 'equalto', 'Loopback123')
             | list
             | first)
            | default({})
          }}

    - name: Verify Loopback123 description
      ansible.builtin.assert:
        that:
          - target_loopback | length > 0
          - target_loopback.description | default('') == 'LAB - monitored by Ansible'
        fail_msg: "Loopback123 does not match desired description"
```

Run against the lab inventory:

```bash
ansible-playbook -i inventory/hosts.yml gather.yml \
  --limit ios-lab-01.example.internal
```

`observed_interfaces.gathered` reflects **actual configuration at collection time**, bounded to the `ios_interfaces` schema. It does not provide full operational link state such as link up/down, error counters, BGP neighbors, or route convergence. Those operational checks require dedicated modules or `show` commands.

Example read-only operational check:

```yaml
- name: View interface address and status summary
  cisco.ios.ios_command:
    commands:
      - show ip interface brief
  register: interface_operational

- name: Display read output
  ansible.builtin.debug:
    var: interface_operational.stdout_lines
```

Only run `ios_command` on devices you are authorized to manage; output may be sensitive depending on the command. Never expose sensitive data or credentials in uncontrolled CI/CD logs.

### Notes When Comparing `gathered` Against Desired YAML

Not every field is always returned explicitly. Default settings may be omitted, and device values may be normalized (casing, formatting, or implicit defaults) depending on the parser. Consequently, comparing `gathered == ios_interfaces_desired` directly can trigger false positives.

When auditing an attribute, look up the exact resource by `name`, normalize comparison values, and explicitly distinguish between "this attribute must match" and "every attribute must match identically." The `assert` above checks only one condition on `description` and does not imply full device compliance.

## 8. Applying Data with `state: merged` in the Lab

After offline previews, live device inspection, and confirming interface names, run the apply playbook. This example permits only the two **lab loopbacks** and avoids touching management or uplink ports.

**`configure.yml`**:

```yaml
---
- name: Configure IOS loopbacks from declarative data model
  hosts: ios
  gather_facts: false
  serial: 1
  vars_files:
    - desired_interfaces.yml

  pre_tasks:
    - name: Allow only approved lab interfaces in input data
      ansible.builtin.assert:
        that:
          - ios_interfaces_desired | length > 0
          - >-
            (ios_interfaces_desired
             | map(attribute='name')
             | list
             | difference(['Loopback123', 'Loopback124'])
             | length) == 0
        fail_msg: "Only Loopback123 and Loopback124 are permitted in this lab"

  tasks:
    - name: Merge description and admin state as declared
      cisco.ios.ios_interfaces:
        config: "{{ ios_interfaces_desired }}"
        state: merged
      register: interface_change

    - name: Display whether changes occurred
      ansible.builtin.debug:
        msg: "changed={{ interface_change.changed | bool }}"

    - name: Re-read interface configuration for verification
      cisco.ios.ios_interfaces:
        state: gathered
      register: interface_readback

    - name: Verify Loopback123 data after deployment
      ansible.builtin.assert:
        that:
          - >-
            (interface_readback.gathered
             | selectattr('name', 'equalto', 'Loopback123')
             | selectattr('description', 'defined')
             | selectattr('description', 'equalto', 'LAB - monitored by Ansible')
             | list
             | length) == 1
        fail_msg: "Loopback123 data has not reached desired configuration"
```

Validation and rollout steps:

```bash
# Check syntax, inventory, and host scope
ansible-playbook -i inventory/hosts.yml configure.yml --syntax-check
ansible-playbook -i inventory/hosts.yml configure.yml --list-hosts

# Predict changes if the module version fully supports check mode
ansible-playbook -i inventory/hosts.yml configure.yml \
  --check --diff --limit ios-lab-01.example.internal

# Apply for real on the designated lab device
ansible-playbook -i inventory/hosts.yml configure.yml \
  --limit ios-lab-01.example.internal

# Re-run to observe idempotency
ansible-playbook -i inventory/hosts.yml configure.yml \
  --limit ios-lab-01.example.internal
```

**Reading the output:** `changed=true` on the `ios_interfaces` task indicates the module detected and applied changes during the real run. Once desired state is reached, subsequent runs typically report no changes—though this depends on module version, device behavior, schema coverage, and out-of-band changes between runs.

`--check --diff` is a helpful preview when supported by the module, yet **it does not replace inspecting rendered commands, taking backups, testing in a lab, and verifying post-change state**. Some module versions or network operations have simulation constraints unlike Linux file modules.

### Return Keys When Applying Changes

Many network resource modules return:

| Key | Meaning |
| --- | --- |
| `before` | Resource configuration prior to the operation, per module schema. |
| `after` | Resource state after the operation, when provided by the module. |
| `commands` | CLI commands applied or prepared by the module, depending on state/version. |
| `changed` | Ansible flag indicating whether the module recorded a change. |
| `gathered` | Data read from the device under `state: gathered`. |
| `rendered` | Native commands generated from `config` under `state: rendered`. |
| `parsed` | Structured data parsed from `running_config` under `state: parsed`. |

Do not assume every key is present in every state. When writing reporting tasks, guard with `is defined` or `default` and check `Return Values` in the specific module docs. Command logging can be enabled per policy, but strip sensitive information before sending to shared reports.

## 9. When to Use `merged`, `replaced`, `overridden`, or `deleted`?

### `merged`: Small, Bounded Changes

Use when adding or updating a subset of attributes while intentionally preserving the rest. This is usually the right starting point when onboarding network infrastructure to declarative configuration management.

Example: updating only `Loopback123`'s description. Pick the right module, inspect `rendered` offline, and read `gathered` before running.

### `replaced`: Tight Control Over Specific Objects

Use when synchronizing **all module-managed attributes** for the specified objects; omitted fields may be reset to defaults. On critical interfaces, check whether the module manages `enabled`, `mtu`, `mode`, or other attributes you did not specify.

Never apply `replaced` with only `description` unless you know how the remaining attributes will be handled. What looked like "changing a single field" could modify multiple attributes on an interface carrying live traffic.

### `overridden`: Only When Authoritative Across the Entire Resource Category

`overridden` can treat the supplied list as the **complete set of managed resources** and delete or reset configurations on unlisted entities. For interfaces, this can hit management interfaces and sever connectivity.

Minimum prerequisites before considering it:

- Captured snapshots and stored configuration backups.
- Verified **console or out-of-band access** along with a recovery procedure.
- Accounted for every interface in module scope, including unlisted ones.
- Reviewed offline output and tested the scenario on an equivalent lab device.
- Obtained change approval, tight host scoping, and a rollout halt mechanism.

### `deleted`: Know the Exact Deletion Scope

Exact behavior varies by module. For interfaces, it may reset descriptions or managed attributes; for VLANs/routes, it may remove resources altogether. Read the `deleted` examples for the specific resource module and map dependencies before running. In production, avoid empty configs or deletion states just to "clean up."

## 10. Designing Scalable Data Across Multiple Devices

To keep playbooks reusable, structure data by responsibility:

```text
network-project/
├── inventory/
│   ├── staging/
│   │   ├── hosts.yml
│   │   ├── group_vars/
│   │   │   └── ios.yml
│   │   └── host_vars/
│   │       └── ios-lab-01.yml
│   └── production/
│       ├── hosts.yml
│       ├── group_vars/
│       │   └── ios.yml
│       └── host_vars/
│           └── ios-core-01.yml
├── roles/
│   └── network_interface_baseline/
│       ├── defaults/main.yml
│       └── tasks/main.yml
├── requirements.yml
└── configure.yml
```

Helpful conventions:

1. **Split variables by resource type.** For instance, `ios_interfaces_desired` for interface attributes, `ios_l3_interfaces_desired` for IPs, `ios_vlans_desired` for VLANs. Avoid a generic `config` variable with an ambiguous schema.
2. **Separate shared vs. host-specific settings.** Group variables hold shared parameters; host variables hold port names and real addresses. Never assume `GigabitEthernet0/1` plays the same role on every switch.
3. **Pin collection versions in the repo.** Install from `requirements.yml` so CI, staging, and production use the same tested schemas; changing module versions can alter parsing, rendering, or supported fields.
4. **Validate inputs before touching devices.** Check for non-empty lists, unique names, allowlisted interfaces, valid data types, and peer-reviewed data.
5. **Maintain snapshots and change history.** Use `gathered` or device backups for before/after evidence; keep observed snapshots separate from Git-approved sources of truth.
6. **Separate secrets from routine configuration data.** Use Ansible Vault or secret managers for credentials; enforce `no_log` and sanitize CI/CD logs. Never put passwords into YAML examples or debug output.
7. **Roll out in small scopes.** Use `--limit`, `serial: 1`, maintenance windows, and verify network health (routing, links, adjacencies), not only module status.

With roles, `tasks/main.yml` can invoke resource modules using clearly named `config` variables. However, **do not wrap roles in a way that hides `state` behavior**: operators must know whether a call will `merged` a few fields or `overridden` an entire resource category.

## 11. Drift Evaluation and Post-Change Verification

Recommended workflow:

```mermaid
flowchart TD
    A["Desired config source in Git"] --> B["Validate schema and scope"]
    B --> C["state: rendered (offline)"]
    C --> D["state: gathered (read device)"]
    D --> E{"Drift from policy?"}
    E -->|No| F["Record compliant status"]
    E -->|Yes| G["Review diff / obtain approval"]
    G --> H["Controlled state: merged or replaced"]
    H --> I["Re-read state via gathered"]
    I --> J["Operational check via show / telemetry"]
    J --> K["Save config if required by device"]
```

**Configuration drift** is the divergence between the desired model and live configuration within a resource module's scope. However, sources may omit defaults, contain fields outside module recognition, or reflect collection-version differences. Therefore, define **which attributes must match** and normalize values before comparing.

**Operational drift** can still occur even when configuration matches: an interface with `enabled: true` might remain physically down, a routing peer may drop, or a VLAN might be missing from an uplink. After running a resource module, verify live operational state with `ios_command`, telemetry, or suitable facts modules.

**Saving configuration:** on many IOS devices, updating running-config does not guarantee persistence across reboot. Follow the platform's backup/commit/persist workflow; for example, `cisco.ios.ios_config` offers `save_when` where appropriate. Never save startup-config before verifying the change and confirming a rollback plan.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | Diagnostic Step |
| --- | --- | --- |
| `couldn't resolve module/action cisco.ios.ios_interfaces` | Missing collection, different Ansible env, wrong FQCN. | Check `ansible-galaxy collection list`, `ansible-doc`, and collection paths. |
| `Connection type network_cli is not valid` or plugin not found | Missing `ansible.netcommon` or broken installation. | Check collections, versions, and `ansible_connection`. |
| Cannot enter enable mode | Insufficient privileges or wrong enable credential. | Check `ansible_become_method: enable` and authorized secret source. |
| Errors on `config` or `enabled` | Wrong YAML type, unsupported argspec field, bad interface name. | Compare against `ansible-doc` and run `state: rendered` offline. |
| `parsed` omits expected attributes | Input does not match `running_config` format or attributes are out of scope. | Supply exact `show running-config` excerpt and use the matching resource module. |
| `gathered` succeeds yet interface is down | `gathered` reads config, not operational link state. | Run `show ip interface brief` and check logs/links/telemetry. |
| `changed` repeats on every run | Unstable input, default/normalization mismatch, module/platform mismatch. | Compare `before`/`after`, `gathered` output, and collection version. |
| Lost SSH after running `overridden` | Management interface removed or reset. | Recover via console/OOB; review state scope and approval rules. |
| Changes vanish after reboot | Only running-config updated; device save procedure skipped. | Check startup-config/commit and platform persistence policy. |

## 13. Pre-Production Checklist for Resource Modules

- [ ] Identified the exact platform, network OS, collection, and resource module.
- [ ] Read the module argspec, especially `config` type and required keys per item.
- [ ] YAML data has a clear source of truth, version control, exact resource names, and no duplicates.
- [ ] Did not reuse one vendor's schema on another vendor without checking compatibility.
- [ ] Evaluated the exact semantics of `merged`, `replaced`, `overridden`, and `deleted`.
- [ ] Ran `rendered` offline, reviewed generated commands, and verified management ports are untouched.
- [ ] Ran `gathered` to inspect live config, understanding comparison limits and omitted defaults.
- [ ] When using `parsed`, formatted input according to the module's `running_config` requirements.
- [ ] Verified inventory, `ansible_connection`, `ansible_network_os`, and enable privileges.
- [ ] Secured SSH/enable secrets with Vault or a secret manager.
- [ ] Captured backups, confirmed console/OOB access, scoped devices, and prepared a connectivity-loss recovery plan.
- [ ] Executed syntax checks, host listing, and single-device lab testing.
- [ ] Verified both resource configuration and live network operational state post-change.
- [ ] Saved startup-config/committed only after confirming health checks per device procedure.

Network resource modules turn network configuration management from ad-hoc command strings into **testable, reusable input data models**. `config` expresses desired state; `state` specifies how Ansible applies it; and `rendered`, `parsed`, and `gathered` separate design, observation, and mutation. With strict validation and clear scoping, DevOps teams can manage multiple network devices consistently while retaining drift visibility and incident recovery readiness.

### Official Documentation

- [Ansible — Network Resource Modules](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_resource_modules.html)
- [Ansible — Developing network resource modules: config and state](https://docs.ansible.com/projects/ansible/latest/network/dev_guide/developing_resource_modules_network.html)
- [Ansible — cisco.ios.ios_interfaces](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_interfaces_module.html)
- [Ansible — cisco.ios.ios_l3_interfaces](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_l3_interfaces_module.html)
- [Ansible — Cisco IOS platform options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_ios.html)
- [Ansible — Network connection options](https://docs.ansible.com/projects/ansible/latest/network/getting_started/network_connection_options.html)
