# Evaluating `merged`, `replaced`, or `overridden` State by Module

## 1. Why Must You Evaluate the Exact State Before Configuring Network Devices?

In Ansible, a **network resource module** manages a *structured resource type* on a network device: interfaces, interface IP addresses, VLANs, VRFs, NTP, BGP, and more. Instead of pushing raw CLI strings blindly without knowing the current configuration, these modules read existing state, compare it against `config`, and compute the required changes. Most implementations provide a **`state`** parameter with three notable mutation modes: `merged`, `replaced`, and `overridden`.

These three words are not mere synonyms for "apply configuration": they define **what scope of existing data is preserved or removed**. Picking the wrong state can wipe port descriptions, reset port speeds to defaults, or even sever the device's management path.

After this lesson, you will be able to:

- Read `config` according to **each module's specific schema**, distinguishing modules that manage a list of objects from global configuration modules.
- Predict the differences between `merged`, `replaced`, and `overridden` against the same running configuration.
- Understand why `overridden` can impact management ports even when those ports are **absent from the `config` list**.
- Use `gathered`, `rendered`, `parsed`, `before`/`after`/`commands`, check mode, and backups to evaluate a change plan.
- Build a safe, consistent workflow for choosing modules, testing, and deploying across multiple devices.

> **Key rule:** The general semantics of `state` are standardized by Ansible, yet the exact resource scope, defaults, deletion behavior, and attribute resets **depend on the specific resource module, OS, platform, and collection version**. Never extrapolate one module's behavior directly to another.

## 2. Understanding the Boundaries Managed by Each Resource Module

A single interface spans multiple configuration layers. On Cisco IOS, for instance, attribute groups can be managed by separate modules:

| Resource Module | Example Managed Data | Consequence When Selecting `state` |
|---|---|---|
| `cisco.ios.ios_interfaces` | `description`, `enabled`, `speed`, `duplex`, selected interface attributes | Evaluated within the **interface attributes** supported by this module |
| `cisco.ios.ios_l2_interfaces` | Layer 2 interface properties (e.g., switchport config) | Affects L2 resources; does not automatically replace L3 configuration on the port |
| `cisco.ios.ios_l3_interfaces` | IPv4/IPv6 interface addresses | Under `replaced`, existing addresses on a listed interface may be removed if omitted from `config` |
| `cisco.ios.ios_vlans` | VLANs, keyed by `vlan_id` | `overridden` can alter or remove VLANs omitted from desired data, per module behavior |
| `cisco.ios.ios_ntp_global` | Global NTP configuration on the device | Module docs explicitly state **`replaced` and `overridden` behave identically** |

Two common schema shapes:

```yaml
# Multi-object model: config is a list of interfaces keyed by name
config:
  - name: GigabitEthernet2
    description: Uplink-web
  - name: GigabitEthernet3
    description: Uplink-app
```

```yaml
# Global configuration model: config is a dict
config:
  logging: true
  servers:
    - server: 192.0.2.123
```

The second snippet illustrates parameters from **`cisco.ios.ios_ntp_global`**; `192.0.2.123` is for demonstration only and must be replaced with a real NTP server in operation. **There is no rule that every module takes a list for `config`.** Inspect `ansible-doc <FQCN>` and the module documentation page to verify data types, supported states, and field-level effects.

Resource modules operate over an appropriate network device connection; their logic usually executes on the **Ansible controller**, without requiring Python on the router or switch. When using `cisco.ios.*`, the controller must have `cisco.ios` and normally `ansible.netcommon` installed for `network_cli`.

## 3. Comparing the Three States at a Conceptual Level

| State | Entries Declared in `config` | Existing Items Not Declared | When to Choose |
|---|---|---|---|
| `merged` | Adds/updates supplied fields | Usually **preserves** remaining values on the resource | Controlled additions without managing the entire object |
| `replaced` | Brings **listed objects/sections** to desired state per module schema | Older fields inside selected objects may revert to defaults; unlisted objects are typically untouched | Managing all module attributes on a **specific subset of objects** |
| `overridden` | Treats supplied data as desired configuration for the **entire resource scope** managed by the module | Unlisted objects/attributes may be removed, disabled, or reset to defaults | Complete inventory of the **entire** module scope exists and intentional drift removal is desired |

Common impact scope diagram:

```mermaid
flowchart LR
  A[Current resource state] --> B{state}
  D[Desired config] --> B
  B -->|merged| E[Update declared fields]
  B -->|replaced| F[Align listed objects to desired config]
  B -->|overridden| G[Synchronize entire resource scope]
  G --> H[Objects outside config may also change]
```

**Do not interpret `replaced` as wiping the entire device running-config.** Replacement applies to the resource defined by the module; for example, `ios_interfaces` does not manage IP addresses or routing policies. Similarly, `overridden` does not overwrite every feature on a switch: it overrides **the resource category owned by that module**, which can still be critical for connectivity.

Beyond these three states, many modules also support:

- `gathered`: reads existing resource configuration into structured data, **making no device changes**.
- `rendered`: compiles `config` into native device commands, **running offline** without connecting to devices.
- `parsed`: parses native configuration input into structured data, **without accessing devices**.
- `deleted`: deletes configuration within the resource scope, resetting certain attributes to defaults; exact behavior varies by module.

Not every module supports every state. Some modules define additional states such as `purged`; always verify `state` choices in the specific module's documentation.

## 4. Walkthrough Example: Interfaces Before Applying Ansible

Suppose you are working on **Cisco IOS in a lab** with three interfaces. The CLI excerpt below shows an *illustrative* starting state, not every device attribute:

```text
interface GigabitEthernet1
 description MANAGEMENT - do not touch
 no shutdown
!
interface GigabitEthernet2
 description Legacy web uplink
 speed 100
 shutdown
!
interface GigabitEthernet3
 description Existing backup link
 no shutdown
```

Assume the approved change only asks to give `GigabitEthernet2` a new description and administratively enable it:

```yaml
# Desired data matching the cisco.ios.ios_interfaces schema
config:
  - name: GigabitEthernet2
    description: Managed web uplink
    enabled: true
```

`GigabitEthernet1` is the management port; `GigabitEthernet3` is a backup link. The desired config **says nothing about speed on GigabitEthernet2**. That omission is key to distinguishing `merged` from `replaced`.

### 4.1. `merged`: Modifies Only Declared Fields

```yaml
- name: Merge requested interface configuration
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet2
        description: Managed web uplink
        enabled: true
    state: merged
```

In principle, Ansible updates the description and removes `shutdown` on `GigabitEthernet2`. The existing `speed 100` setting **is preserved**, because `speed` was not mentioned in `config`. `GigabitEthernet1` and `GigabitEthernet3` are not targeted for modification.

### 4.2. `replaced`: Replaces Managed Config of Listed Interfaces

```yaml
- name: Replace attributes of specified interface
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet2
        description: Managed web uplink
        enabled: true
    state: replaced
```

`GigabitEthernet2` is aligned for all `ios_interfaces`-managed attributes using the new data. The old `speed 100` value **may be removed or reset to default**, since it is absent from desired state. The two unlisted interfaces remain outside the normal replacement scope.

Why say "may"? Exact generated commands depend on what existing configuration the module parses, default policies, and the platform model. On some port types, speed configuration also depends on hardware capabilities and auto-negotiation. Never guess exact CLI output without testing the module and device.

### 4.3. `overridden`: Input Data Must Cover the Entire Scope

```yaml
# LAB ANALYSIS EXAMPLE ONLY; DO NOT RUN verbatim on a live network.
- name: Synchronize entire interface state within module scope
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet1
        description: MANAGEMENT - do not touch
        enabled: true
      - name: GigabitEthernet2
        description: Managed web uplink
        enabled: true
      - name: GigabitEthernet3
        description: Existing backup link
        enabled: true
    state: overridden
```

Do not assume only those three interfaces exist in reality. On a switch with dozens of interfaces, loopbacks, and SVIs, `overridden` in `ios_interfaces` can push **every interface omitted from the list** into an unintended state. Official `cisco.ios.ios_interfaces` examples show that interfaces omitted from `config` can receive `shutdown`; that is enough to kill monitoring or management access even though the interfaces are not physically "deleted."

If you genuinely intend to use `overridden`, you must **capture the current config of the entire resource scope**, build a complete per-device desired list, identify management ports, uplinks, loopbacks, and critical SVIs, and verify the plan in a lab with an independent control path. Never treat a three-interface documentation snippet as complete for a real switch.

### 4.4. Comparison Table of Expected Outcomes

| Pre-Change Component | `merged` with One Interface | `replaced` with One Interface | `overridden` with an Incomplete List |
|---|---|---|---|
| Old `Gi2.description` | Changed to `Managed web uplink` | Changed to `Managed web uplink` | Changed to `Managed web uplink` |
| `Gi2.shutdown` | Enabled | Enabled | Enabled if `enabled: true` is declared |
| Unmentioned `Gi2.speed 100` | Preserved | May revert to default | May revert to default |
| Management `Gi1` omitted from input | Preserved | Preserved | **May be affected; risk of losing control session** |
| Backup `Gi3` omitted from input | Preserved | Preserved | **May be affected** |

This table assumes the same starting state, same module, and input listing only `GigabitEthernet2` to compare **scope**. Actual `overridden` impact must be verified against the specific module version and device output. Section 4.3 included `Gi1` and `Gi3` solely to illustrate **preserving critical interfaces in a full desired list**, not as a guarantee of covering every interface on a real device.

## 5. Why Does the Same `state` Differ Across Modules?

### 5.1. `ios_interfaces` vs. `ios_l3_interfaces`

`description`, `enabled`, and `speed` belong to `cisco.ios.ios_interfaces`. Port IPv4/IPv6 addresses are managed by `cisco.ios.ios_l3_interfaces`. Therefore, if `ios_interfaces` runs with `replaced` and `config` omits IP fields, **do not assume IP addresses are automatically deleted**; that module does not manage all interface properties.

Conversely, with `ios_l3_interfaces`, if an interface holds an existing IPv4 address while desired `config` for that interface specifies only IPv6, `merged` can keep the IPv4 address whereas `replaced` can generate commands removing IPv4. Ansible's Network Resource Modules documentation illustrates this exact case using `Loopback100`. That makes sense when your goal is managing **all L3 addresses** on the listed interface, but not when you simply want to add IPv6 while retaining IPv4.

### 5.2. Global Resources May Not Distinguish `replaced` and `overridden`

`cisco.ios.ios_ntp_global` manages **a single global NTP configuration as a dict**, not a list of independent NTP objects. The module's official documentation explicitly states **`replaced` and `overridden` behave identically**. Hence, the claim "overridden is always riskier than replaced" **does not hold for every module**.

Example NTP data model:

```yaml
- name: Configure global NTP per approved requirements
  cisco.ios.ios_ntp_global:
    config:
      logging: true
      servers:
        - server: 192.0.2.123
    state: merged
```

This example uses `merged` to add/update NTP settings; a real NTP server and compatibility check are required before running. **Never switch `state` to `replaced` or `overridden`** without knowing which existing NTP settings will be removed.

### 5.3. Never Assume Every Module Shares Identical `state` Behavior

When moving to `arista.eos.*`, `cisco.nxos.*`, `junipernetworks.junos.*`, or `vyos.vyos.*`, schemas and resource boundaries may differ despite identical state names. Your evaluation order should be: **platform → collection and version → specific module → `config` schema → supported states → expected impact**.

```bash
# Check installed module collections and actual schema docs
ansible --version
ansible-galaxy collection list
ansible-doc cisco.ios.ios_interfaces
ansible-doc cisco.ios.ios_l3_interfaces
ansible-doc cisco.ios.ios_ntp_global
```

In CI/CD repositories, pin `cisco.ios` and `ansible.netcommon` versions in `requirements.yml` and review release notes when upgrading. Avoid short names like `ios_interfaces` when multiple collections coexist; use FQCNs instead.

## 6. Preparing a Lab Device Connection to Evaluate Changes

Minimal project layout:

```text
network-lab/
├── inventory.yml
├── group_vars/
│   └── ios/
│       ├── main.yml
│       └── vault.yml         # file encrypted with Ansible Vault
├── inspect.yml
├── apply_merged.yml
└── offline_render.yml
```

Inventory targeting only the lab group, never mixing production devices:

```yaml
# inventory.yml
---
all:
  children:
    ios:
      hosts:
        ios-lab-01:
          ansible_host: 192.0.2.10
```

```yaml
# group_vars/ios/main.yml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_user: automation_lab
ansible_password: '{{ vault_ssh_password }}'
ansible_become: true
ansible_become_method: enable
ansible_become_password: '{{ vault_enable_password }}'
```

`192.0.2.10` and the username are illustrative and not reachable hosts. `vault_ssh_password` and `vault_enable_password` must come from an encrypted Vault file or an approved secret store; never write real values in code, plaintext inventory, or CLI arguments. Create the Vault file via:

```bash
ansible-vault create group_vars/ios/vault.yml
```

In the Vault editor, define those two variables with your **lab device** passwords and save to encrypt. If using SSH keys or another privilege scheme, adjust connection variables accordingly. `network_cli` typically drives CLI over SSH, and `become_method: enable` escalates privileges on many Cisco IOS devices—unlike `sudo` on Linux.

Verify host targeting before running modules:

```bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml inspect.yml --list-hosts
```

## 7. Capturing Existing State with `gathered` Before Choosing `state`

Evaluating configuration is most reliable when looking at **live device data before making changes**. `state: gathered` reads the module-supported resource slice and returns it in `gathered` without modifying the device:

```yaml
# inspect.yml
---
- name: Inspect interface attributes on IOS lab device
  hosts: ios
  gather_facts: false
  tasks:
    - name: Read configuration within ios_interfaces scope
      cisco.ios.ios_interfaces:
        state: gathered
      register: interface_snapshot

    - name: Display name and description of discovered interfaces
      ansible.builtin.debug:
        msg: >-
          {{ item.name }}:
          {{ item.description | default('(no description)') }}
      loop: '{{ interface_snapshot.gathered | default([]) }}'
```

```bash
ansible-playbook -i inventory.yml inspect.yml --ask-vault-pass
```

Key questions to verify: **how many interfaces exist?** Which are management or uplinks? Are there unmanaged interfaces that must remain intact? Which attributes fall outside the `ios_interfaces` schema? On switches with hundreds of interfaces, store snapshots for comparison without flooding broad logs with secrets or sensitive details.

`gathered` **does not read the entire running-config**; it returns only attributes covered by the resource module. Before choosing `overridden`, especially where management interfaces or routes are involved, cross-check native configuration and the live control path. Where authorized, you can inspect raw CLI with `cisco.ios.ios_command`:

```yaml
- name: Read interface config for lab review
  cisco.ios.ios_command:
    commands:
      - show running-config | section ^interface
  register: raw_interfaces
```

Raw output can reveal internal details; restrict log output and store only in access-controlled locations. Other platforms or IOS releases may require an equivalent `show` syntax.

## 8. How Far Do `rendered`, `parsed`, and Check Mode Go?

### 8.1. `rendered`: Preview CLI Generated from Desired Input Without Touching Devices

`rendered` is well suited to **verifying schemas and command syntax from desired configuration** before accessing devices. Example running locally with the collection installed:

```yaml
# offline_render.yml
---
- name: Render IOS commands only on controller
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false
  tasks:
    - name: Compile interface config into expected CLI
      cisco.ios.ios_interfaces:
        config:
          - name: GigabitEthernet2
            description: Managed web uplink
            enabled: true
        state: rendered
      register: preview

    - name: Inspect rendered CLI lines
      ansible.builtin.debug:
        var: preview.rendered
```

```bash
ansible-playbook -i localhost, offline_render.yml
```

**Critical limitation:** `rendered` does not read live switch configuration and **omits deletion/reset commands that depend on comparing against actual device state**. Clean rendering does not prove `overridden` is safe. Actual CLI commands depend on prior device state, module version, and device capabilities.

### 8.2. `parsed`: Turn a `running-config` Excerpt into Structured Data

Many resource modules support `state: parsed` alongside `running_config` containing native CLI text. Parsing runs offline without device connections. However, parser input must match **the exact format required by the module documentation**, such as output from a specific `show` command. Never assume arbitrary `show running-config` snippets work in every module.

### 8.3. `--check --diff`: Estimating Changes Against Device State

After capturing snapshots and selecting `state`, run the change playbook with `--check --diff`, scoped to a lab device:

```bash
ansible-playbook -i inventory.yml apply_merged.yml \
  --ask-vault-pass --limit ios-lab-01 --check --diff
```

Check mode relies on module and device support; its output **does not replace lab testing or post-run snapshot verification**. Over network transports, controller connectivity can drop if management, routing, or ACLs change; secure console/out-of-band access and recovery plans before trying high-impact states.

## 9. Controlled Deployment Example and Result Analysis

The following playbook targets **`merged` on a verified lab interface**:

```yaml
# apply_merged.yml
---
- name: Merge configuration for a selected Cisco IOS port
  hosts: ios
  gather_facts: false
  serial: 1
  tasks:
    - name: Update lab interface attributes
      cisco.ios.ios_interfaces:
        config:
          - name: GigabitEthernet2
            description: Managed web uplink
            enabled: true
        state: merged
      register: apply_result

    - name: Report whether changes occurred
      ansible.builtin.debug:
        msg: 'changed={{ apply_result.changed }}'
```

Initial run after verifying inventory and lab prerequisites:

```bash
# Preview hosts first
ansible-playbook -i inventory.yml apply_merged.yml --list-hosts

# Forecast if the module supports check mode
ansible-playbook -i inventory.yml apply_merged.yml \
  --ask-vault-pass --limit ios-lab-01 --check --diff

# Execute for real only when authorized to modify the lab
ansible-playbook -i inventory.yml apply_merged.yml \
  --ask-vault-pass --limit ios-lab-01
```

Resource module results typically provide:

| Result Field | What to Inspect | Notes |
|---|---|---|
| `changed` | Whether Ansible detected a change | `false` on a second run signals idempotency, not necessarily healthy network function |
| `before` | Resource data prior to execution | Commonly populated for mutating states per module spec |
| `after` | Resource data after execution | May appear only when changed; check module docs |
| `commands` | CLI commands computed/pushed to the device | Do not confuse with full running-config; sanitize logs |
| `gathered`, `rendered`, `parsed` | Structured data or CLI for the three read/render states | Present only when invoking the corresponding state |

Before switching from `merged` to `replaced`, inspect **every existing field on the target interface**: which attributes are absent from desired data? Before switching to `overridden`, inspect **every interface** within the resource scope: which interfaces are omitted from the list? Performing that review matters far more than merely seeing `changed: true`.

### Saving a Backup Before Making Changes

You can use `cisco.ios.ios_config` to save `running-config` to a backup directory on the **controller** before any major change:

```yaml
- name: Back up running-config before lab changes
  cisco.ios.ios_config:
    backup: true
  register: backup_info
```

This can be added as an extra task on devices where permissions allow. Backups may contain device-encrypted passwords, hashes, network addresses, or other secrets; **enforce strict permissions on the controller**, never commit them to Git, and establish a tested restore procedure. A backup alone cannot restore connectivity if a change severs access without an independent console port.

## 10. Choosing `state` by Operational Goal

Decision matrix:

| Operational Requirement | Usually Appropriate Choice | Rationale |
|---|---|---|
| Update description and enable one port while keeping other settings | `merged` on `ios_interfaces` | Does not treat omitted attributes as items to clear |
| Fully manage attributes on **a few listed ports** | `replaced` on `ios_interfaces` | Synchronizes specified ports within the module schema |
| Standardize all instances of a resource with a **complete Source of Truth** | Consider `overridden` | Eliminates drift across the resource, but requires complete inventory and risk controls |
| Add IPv6 on a port without removing existing IPv4 | `merged` on `ios_l3_interfaces` | Adds L3 config without wiping unmentioned entries |
| Reset all L3 addresses on listed ports to a standard list | `replaced` on `ios_l3_interfaces` | Desired data represents the full address list for chosen ports |
| Read before/after state only | `gathered` | Makes no device changes |
| Preview commands generated from YAML | `rendered` | Needs no device, though it does not diff against live state |

**Multi-device systems:** When multiple switches/routers serve one environment, store reviewed `desired config` in `group_vars`/`host_vars`, define each module's scope, and select devices via inventory. However, applying `overridden` with the exact same interface list across all switches is dangerous because port counts, names, and roles vary. Desired data must be **tailored per device type or host** from a reliable Source of Truth.

## 11. Evaluation Workflow Before Using `overridden`

```mermaid
flowchart TD
  A[Select resource module FQCN] --> B[Verify schema and supported states]
  B --> C[Check connectivity and host list]
  C --> D[Gather snapshot of all objects in resource]
  D --> E[Compare source of truth with reality]
  E --> F{Full resource scope covered?}
  F -->|No| G[Use merged or replaced for narrow scope]
  F -->|Yes| H[Verify management ports and out-of-band path]
  H --> I[Backup and lab / check-mode preview]
  I --> J{Verified and approved?}
  J -->|No| K[Adjust desired state]
  J -->|Yes| L[Deploy per device and run post-checks]
```

Practical steps:

1. **Determine module scope:** read the `config` schema, resettable fields, and `state` docs for your installed collection version.
2. **Gather before deciding:** capture a resource snapshot, identify unmanaged objects and active defaults, and cross-check CLI if needed.
3. **Construct desired state:** for `replaced`, specify every field for each target object; for `overridden`, specify **every resource in scope**, including items to preserve—never use a truncated sample list.
4. **Inspect contextual diffs:** `rendered` only checks commands from input; use check mode or a lab with existing config to catch removal commands. Keep backups and a recovery path ready.
5. **Control rollout:** target the right inventory, limit hosts, get approval, roll out in small batches, and verify services/network paths after each batch.
6. **Post-check:** run `gathered` afterward, compare critical fields against the Source of Truth, and confirm management access, routing, VLANs, and dependent applications.

On switches carrying production traffic, never treat `state: overridden` as a quick way to "clean up drift." Whenever any critical interface's role remains unclear, the safer option is **avoiding full-resource sync until inventory is complete**, or limiting `replaced` to a verified interface list.

## 12. Common Pitfalls and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `overridden` disconnects management port | Management interface missing from desired `config`; module synced entire resource | Inventory all interfaces and use OOB/rollback; never run `overridden` with a partial list |
| `replaced` drops active port settings | Resource-module fields omitted from desired input | Re-gather all fields and include settings to keep, or use `merged` |
| `merged` leaves old settings behind | Merge intentionally preserves unmentioned fields | If removal is desired, evaluate `replaced`/`deleted` per module instead of expecting merge to delete |
| Editing `ios_interfaces` leaves port IP unchanged | IP addresses lie outside that module's scope | Use `ios_l3_interfaces` for L3 addressing |
| `replaced` and `overridden` produce identical output | Resource is global, or module documents both states as equivalent | Check module docs specifically, e.g., `ios_ntp_global` |
| `rendered` omits commands to delete active config | Render never reads device state | Use snapshots plus check mode or a lab device to find real diffs |
| `couldn't resolve module/action` | Missing collection or wrong FQCN | Check `ansible-galaxy collection list`, `ansible-doc`, and collection paths |
| SSH connects, yet config task fails | Wrong `network_cli`, `network_os`, enable password, or privileges | Verify inventory, network OS, privilege escalation, and secret-redacted logs |
| Same playbook emits different commands across switch models | Hardware/IOS version defaults and features differ | Split data by model/host and test on equivalent hardware/firmware |
| Second run still reports `changed: true` | Non-idempotent field or unstable rendered formatting | Inspect `before`/`after`/`commands`, read release notes, and normalize inputs |

## 13. Guided Practice Exercises

### Exercise 1 — Predict Scope of Impact

Starting from the state in section 4, desired state contains only `GigabitEthernet2.description` and `enabled: true`:

1. Which state keeps the old `speed 100`?
2. Which state can remove speed configuration on the specified port itself?
3. Which state can alter interfaces not listed in `config`?

**Answer:** (1) `merged`; (2) `replaced` (and potentially `overridden`); (3) `overridden`. Verify actual native commands with your `ios_interfaces` version and platform.

### Exercise 2 — Evaluate State on a Global Module

Inspect `ansible-doc cisco.ios.ios_ntp_global`. Answer: do the docs state whether `replaced` and `overridden` differ? Why does that conclusion not automatically apply to `ios_interfaces`?

**Answer:** For `ios_ntp_global`, the documentation states the two states behave identically. `ios_interfaces` manages **multiple interfaces** and can affect unlisted interfaces when using `overridden`; the two modules have different resource scopes.

### Exercise 3 — Non-Mutating Gathering and Comparison

On an authorized IOS lab device, run `inspect.yml` and review the interface list. Run `offline_render.yml` on the controller and compare: which output reflects **live state**, and which represents only **desired input**? Explain why you should not choose `overridden` solely from `rendered` output.

### Exercise 4 — Plan Multi-Device Configuration Management

A team has three switches: one with uplink `Gi1`, one managed via an SVI, and one using a loopback for automation access. Propose a `group_vars`/`host_vars` structure and `state` strategy to standardize access-port descriptions without impacting management paths. Explain why `merged` or `replaced` on an **explicit port list** is safer to control than `overridden` before a full resource inventory exists.

## 14. Key Takeaways

- `merged` **adds/updates** declared values and typically preserves unmentioned settings.
- `replaced` **synchronizes specified objects**, potentially removing existing fields omitted from desired state.
- `overridden` **synchronizes the entire resource scope** and can affect unlisted objects—especially dangerous for management interfaces.
- **Check per module:** `ios_interfaces` differs from `ios_l3_interfaces`; for `ios_ntp_global`, documentation confirms `replaced` and `overridden` are equivalent.
- `gathered` and `rendered` aid evaluation, but do not replace checking diffs against real devices and maintaining a rollback plan.
- Multi-device Ansible management demands accurate inventories, clear FQCNs, pinned collections, protected secrets, proper backups, and controlled rollouts.

## Official References

- [Ansible — Network Resource Modules](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_resource_modules.html): state meanings, `ios_l3_interfaces` examples, and warnings on `overridden` with management connectivity.
- [Ansible — `cisco.ios.ios_interfaces`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_interfaces_module.html): schema and `merged`, `replaced`, `overridden` examples with `before`/`after`/`commands`.
- [Ansible — `cisco.ios.ios_l3_interfaces`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_l3_interfaces_module.html): L3 addressing resource and address synchronization.
- [Ansible — `cisco.ios.ios_ntp_global`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_ntp_global_module.html): global scope and note on identical `replaced`/`overridden` behavior.
- [Ansible — IOS Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_ios.html): `network_cli`, `ansible_network_os`, enable mode, and backups.
- [Ansible — `cisco.ios.ios_config`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_config_module.html): backing up running-config and managing CLI changes when needed.
