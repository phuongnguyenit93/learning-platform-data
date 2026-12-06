# Checking Diffs, Change Scope, and Management Connectivity Risks in Ansible Network Automation

When Ansible modifies a server configuration, a mistake usually breaks one service. With a **router, switch, or firewall**, a single configuration command can also **cut the very connection Ansible uses to manage the device**: changing the management IP, shutting down an uplink interface, deleting the route to the control node, altering a VTY ACL, or breaking AAA. Once SSH/NETCONF/HTTP API connectivity drops, Ansible can no longer issue recovery commands over that same management session.

Therefore, before applying configuration, operators must answer three questions: **which lines or resources will actually change; how wide is the blast radius; and if management connectivity drops, what recovery path remains?** Steps like `--check`, `--diff`, and backups are very helpful, yet form only part of the evaluation.

This lesson belongs to the **Network Devices** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. It applies inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, and Vault to automate multi-device infrastructure **consistently, with impact assessment, pre-run verification, and a recovery plan**.

> **Example scope:** This lesson uses Cisco IOS/IOS XE and the `cisco.ios` collection for illustration. Interface names, commands, commit/rollback mechanisms, and check/diff support vary by network OS, device model, and collection version. Only run configuration-writing commands in labs or authorized environments.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **running configuration**, **startup configuration**, **intended configuration**, and **candidate commands**.
- Use `ansible-playbook --check --diff` with realistic expectations, understanding why simulation has limits.
- Leverage `gathered`, `rendered`, and `parsed` states on network resource modules to inspect configs without altering devices.
- Compare `merged`, `replaced`, `overridden`, and `deleted` by impact scope; identify when to use `ios_config` for configuration blocks.
- Assess **blast radius** across commands, interfaces, VLANs, VRFs, devices, and entire network clusters.
- Use assertions to block accidental edits to management ports, verify pre/post connectivity, and roll out one device at a time.
- Organize backups, rollback plans, out-of-band (OOB) access, and startup-config save timing.
- Audit secret exposure risks when outputting diffs, running-configs, logs, or backups.

## 2. Distinguishing Configuration States

| Term | Meaning | Question Answered |
|---|---|---|
| **Running configuration** | Configuration state currently active on the device | How is the device configured **right now**? |
| **Startup configuration** | Configuration loaded when the device boots (platform-dependent) | Which configuration applies after a reboot? |
| **Intended configuration** | Desired state defined in Git, inventory, templates, or policy | What **does** the operations team want configured? |
| **Candidate configuration** | Proposed changes not yet committed/applied, if supported by the platform | How does the proposed change differ from current state? |
| **Rendered commands** | CLI commands generated from structured configuration data | Which commands does the module intend to generate? |
| **Diff** | Differences between two snapshots or configuration states | Within what scope do differences lie? |

A diff is only meaningful when you know **which two states are being compared**.

~~~text
Intended (Git) ---- compared with ----> Running (device)
                                            |
                                            | unsaved?
                                            v
                                         Startup
                                            |
                                  before/after write op
                                            |
                                            v
                                      Applied / After
~~~

Examples:

- **Running ↔ Startup:** detects active changes not yet saved or differing from boot configuration.
- **Intended ↔ Running:** detects deviation from configuration standards (drift).
- **Before ↔ After:** records what actually changed when a task executed.
- **Candidate ↔ Running:** where supported by module/OS, inspects proposed changes before commit.

**Common mistake:** seeing `changed: true` and assuming the configuration changed exactly as intended. `changed` is only a module status flag; it does not replace inspecting concrete commands, checking traffic impact, or verifying management connectivity.

## 3. Why Can a Small Change Lock Out the Management Path?

Suppose the control node SSHes to switch `sw01` over the management network:

~~~text
Control node 192.0.2.100
         |
         | SSH / network_cli
         v
    [Router / Firewall] ---- route path + management ACL
         |
         v
  sw01: GigabitEthernet1 (management)
         |
         +--> uplink / trunk / SVI / VRF
~~~

Examples that can disrupt management access:

| Modified Section | Direct Risk | Indirect Risk |
|---|---|---|
| IP/mask on management interface | Loses active SSH/NETCONF IP | Return route to control node and source IP change |
| `shutdown` on management interface/uplink | Drops interface and SSH session | Breaks multiple services sharing that link |
| Default route or route to control node | Drops return packet path | Routing reconvergence or blackholing |
| Management interface VRF | Alters routing table | Unreachable jump hosts or AAA servers |
| VTY or control-plane ACL | Blocks SSH/SNMP/NETCONF | Locks out backup jump hosts as well |
| AAA/RADIUS/TACACS+ | Fails authentication or enable mode | Locks out logins if AAA servers fail |
| VLAN/trunk/native VLAN | Breaks Layer 2 on uplink | Severs management SVI and downstream networks |
| BGP/OSPF/BFD | Resets neighbors/routing | Breaks management reachability even while interfaces stay up |
| Firmware/reload | Reboots or changes CLI behavior | Drops sessions and state during upgrade |

**Not touching an interface literally named `Management` does not make a change safe.** Edits to ACLs, default routes, STP, BGP, or uplinks can still cut reachability to `ansible_host`.

### Control Plane vs. Data Plane

- **Management plane:** SSH, NETCONF, APIs, TACACS+/RADIUS, SNMP, and operational access paths.
- **Control plane:** routing protocols, neighbor adjacencies, and control mechanisms.
- **Data plane:** application traffic flowing through routers, switches, and firewalls.

A change perceived as "only on a data port" can indirectly affect the control or management plane. Review **topology dependencies**, not merely interface names appearing in the diff.

## 4. Preflight: Locking Down Scope, Sources, and Connectivity

Before running configuration-writing playbooks, confirm:

1. **Authorized target hosts:** addresses, hostnames, sites, roles, hardware/OS, and maintenance window.
2. **Management connection sources:** which control node or jump host reaches each device, and via which interface/route/ACL.
3. **Change scope:** exact interfaces/VLANs/VRFs/ACLs; what must stay untouched; which device is the first canary.
4. **Current configuration backup:** OS version, running/startup state, secure backups, and checksum/timestamp validation.
5. **Fallback plan:** OOB console, secondary management path, or platform-supported rollback tested in a lab.
6. **Software dependencies:** compatible `ansible-core`, `ansible.netcommon`, platform collection, and plugin versions.

### YAML Inventory Example for Lab Cisco IOS

File `inventory.yml`:

~~~yaml
---
all:
  children:
    ios_lab:
      hosts:
        sw01:
          ansible_host: 192.0.2.11
          management_interface: GigabitEthernet1
          change_interface: GigabitEthernet2
      vars:
        ansible_connection: ansible.netcommon.network_cli
        ansible_network_os: cisco.ios.ios
        ansible_user: netops
        ansible_password: "{{ vault_ios_password }}"
        ansible_become: true
        ansible_become_method: enable
        ansible_become_password: "{{ vault_ios_enable_password }}"
~~~

`192.0.2.11` and `192.0.2.100` are documentation IPs, not live devices; replace them with approved addresses. The example assumes `GigabitEthernet1` is the actual management interface and `GigabitEthernet2` is an approved lab port. Verify this against topology and live device configuration.

Store `vault_ios_password` and `vault_ios_enable_password` in `group_vars/ios_lab/vault.yml` encrypted with **Ansible Vault**, or retrieve them from a secret manager. Never commit plaintext `ansible_password`. Backups and diffs can also contain passwords/hashes, keys, or community strings; never print full running-configs to shared logs.

`cisco.ios.ios_*` modules live in the `cisco.ios` collection and are not guaranteed in bare `ansible-core`. Before running, inspect:

~~~bash
ansible --version
ansible-galaxy collection list cisco.ios
ansible-galaxy collection list ansible.netcommon
ansible-doc -t module cisco.ios.ios_interfaces
~~~

For long-lived projects, pin tested collection versions in `requirements.yml` compatible with devices and `ansible-core`. Never reuse configs or snippets targeting other versions without testing.

## 5. Gathering Current State Without Modifying Devices

Start with **read-only** commands:

~~~yaml
---
- name: Inspect network device state before change
  hosts: ios_lab
  gather_facts: false
  serial: 1

  tasks:
    - name: Check relevant interface configurations
      cisco.ios.ios_command:
        commands:
          - show ip interface brief
          - show running-config | section ^interface
      register: baseline_show
      changed_when: false
      no_log: true

    - name: Gather interface parameters into structured data
      cisco.ios.ios_interfaces:
        state: gathered
      register: baseline_interfaces
      changed_when: false

    - name: Display only targeted interface names
      ansible.builtin.debug:
        msg:
          - "Host: {{ inventory_hostname }}"
          - "Management interface: {{ management_interface }}"
          - "Change interface: {{ change_interface }}"
~~~

**Why avoid printing `baseline_show.stdout`?** Even section-filtered `show running-config` output can expose sensitive infrastructure details. The task uses `no_log: true` to prevent accidental full output in callbacks. `baseline_interfaces.gathered` should also have restricted read access when persisted.

`state: gathered` on network resource modules **reads device data and returns structured output** without applying changes. `gather_facts: false` avoids relying on Linux/Python fact gathering on network appliances; `network_cli` handles device-specific transport.

**Note:** Not all platforms support identical `show` syntax or identical resource modules. For Junos, Arista, or NX-OS, use the modules and commands matching each platform.

### Pre-Change Backup

On Cisco IOS, `cisco.ios.ios_config` can save a copy of `running-config` to the **control node**:

~~~yaml
- name: Back up running-config before changes
  cisco.ios.ios_config:
    backup: true
  register: config_backup

- name: Display only saved backup path
  ansible.builtin.debug:
    msg: "Backup path: {{ config_backup.backup_path }}"
~~~

When `backup: true` is set, the module fetches existing configuration prior to running task edits. Here **no `lines` are passed**, so the task backs up state without configuring the device.

Backups may write files on the control node **even during a playbook preview**; separate backup tasks from dry runs if your test environment prohibits control-node side effects. Protect the backup folder, retention, encryption, and permissions because full configs can expose secrets and sensitive topology.

**Having a backup does not mean you can roll back remotely if SSH drops.** Know which channel restores it and verify restore commands work on that device and OS version.

## 6. Reading Diffs Properly: What Is Being Compared to What?

### 6.1. `--syntax-check` Does Not Read Live Device State

~~~bash
ansible-playbook -i inventory.yml change.yml --syntax-check
~~~

This flag checks statically parsable playbook/module syntax; **it does not prove** the config fits a real device, management routes are safe, or changes will succeed.

### 6.2. `--check --diff` Simulates Within Module Limits

~~~bash
ansible-playbook -i inventory.yml change.yml --check --diff --limit sw01
~~~

- `--check` asks modules to **predict** changes without applying them on managed nodes where check mode is supported.
- `--diff` displays before/after diffs **only when supported by both the module and connection plugin**.
- `--limit sw01` restricts scope to a single host, reducing preview blast radius; continue enforcing scope during real execution.
- Some modules predict only `changed` or command lists, while others lack full simulation; never treat empty diff output as proof of safety.
- Specifically, if a real command would sever the management session immediately, check mode cannot test recovery after losing connectivity.

Per Ansible docs, modules lacking check-mode support may skip tasks; exact behavior also depends on collection and platform plugin versions. Read your module's documentation before trusting projections.

### 6.3. Three Useful Read/Compile States on Resource Modules

| State | Connects to Device? | Modifies Device? | Primary Output |
|---|---|---|---|
| `rendered` | **No** device connection needed | No | `rendered`: native CLI list built from input |
| `parsed` | **No** connection needed to parse config string | No | `parsed`: structured data parsed from supplied `running_config` |
| `gathered` | **Yes**: reads live device config | No | `gathered`: current resource configuration on the device |

Example rendering a **description** update on a lab interface:

~~~yaml
- name: Generate expected CLI without configuring device
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet2
        description: "Uplink to lab switch - CHG-1042"
    state: rendered
  register: rendered_plan

- name: Inspect module-generated CLI
  ansible.builtin.debug:
    var: rendered_plan.rendered
~~~

`rendered` returns CLI built solely from your input data—**not a diff against running-config**. To predict exact delta commands, compare against live state (`gathered`/`parsed`) or use a module supporting check/diff. Never confuse `rendered` output with a guarantee that those exact lines will execute during apply.

### 6.4. Three Distinct Meanings of `ios_config diff_against`

`cisco.ios.ios_config` supports:

| `diff_against` | Comparison Source | Practical Meaning |
|---|---|---|
| `startup` | `running-config` vs. `startup-config` | Checks unsaved drift between active and saved configs |
| `intended` | `running-config` vs. `intended_config` | Compares against a standard config; **does not auto-remediate** just by passing intended |
| `running` | Before/after state when the module edits running config | Useful for observing diff during apply; does not guarantee preflight diff in check mode |

These options activate module diffing when `--diff` is passed. Example checking running vs. startup divergence only:

~~~yaml
- name: Compare running with startup without writing configuration
  cisco.ios.ios_config:
    diff_against: startup
~~~

Run with `--diff` to inspect output, then **check the sign direction (`+`/`-`) and before/after ordering** before making decisions. Running/startup differences are not necessarily caused by your upcoming change; pre-existing unsaved edits may already exist.

Example compliance check against an expected config:

~~~yaml
- name: Compare running against approved standard configuration
  cisco.ios.ios_config:
    diff_against: intended
    intended_config: "{{ lookup('ansible.builtin.file', 'approved.cfg') }}"
~~~

`approved.cfg` is an approved file on the control node; this lesson does not require creating it. Such diffs can be large or expose secrets. Never publish them on public pipelines, and do not blindly interpret every diff line as something to delete.

**Warning:** `ios_config diff_against: running` has documented check-mode limitations; it may warn that a before/after diff cannot be built because commands did not actually execute. Do not rely on that option alone as sufficient evidence for change approval.

### 6.5. `diff_ignore_lines` Only Filters Noise

Some lines in `running-config` update automatically over time, creating irrelevant diffs. `cisco.ios.ios_config` supports `diff_ignore_lines` to ignore specified lines/regexes:

~~~yaml
- name: Check running vs. startup diff with noise filtering
  cisco.ios.ios_config:
    diff_against: startup
    diff_ignore_lines:
      - '^ntp clock .*'
~~~

Only use patterns thoroughly understood in your specific version. **Never use broad filters to hide unexplained changes**, and do not assume all modules/vendors implement ignores identically. `diff_ignore_lines` is no substitute for full review or log secret protection.

## 7. Change Scope: From `merged` to `overridden`

Resource modules manage a **resource category** (interfaces, VLANs, L3 interfaces, ACLs, etc.). Common states:

| State | Intervention Level | Typical Use Case | Caution Level |
|---|---|---|---|
| `gathered` | Read-only from device | State snapshot | Low |
| `rendered` | CLI generation from input only | Preview planned commands | Low |
| `parsed` | Config-to-structured parsing only | Offline auditing | Low |
| `merged` | Adds/updates declared attributes | Adding a description or attribute to a resource | Usually narrower, yet still risky |
| `replaced` | Replaces **listed subsection/resource** with input data | Standardizing specific interfaces | Higher if required attributes are omitted |
| `overridden` | Synchronizes **entire resource type** to declared set; may remove unlisted resources | Managing full resource inventory under strict control | **Very high**; can wipe management config |
| `deleted` | Deletes/resets managed attributes in specified scope (module-dependent) | Intentional config removal | High when touching management/routing |

Example updating only one port's description:

~~~yaml
- name: Manage only GigabitEthernet2 description
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet2
        description: "Uplink to lab switch - CHG-1042"
    state: merged
~~~

`state: merged` limits scope to **attributes present in input**, not a "safe mode": putting `enabled: false` on a management interface still generates `shutdown` and drops connectivity.

### Why Can `overridden` Sever the Management Path?

Suppose a device currently has:

~~~text
interface GigabitEthernet1
 description MANAGEMENT - DO NOT CHANGE
!
interface GigabitEthernet2
 description Uplink to lab
!
interface GigabitEthernet3
 description Production transit
~~~

If you invoke `cisco.ios.ios_interfaces` with `state: overridden` supplying only `GigabitEthernet2`, the module may strip or reset managed interface attributes on other interfaces, including `GigabitEthernet1` and `GigabitEthernet3`. Modules differ in attribute scope, yet the **common risk** is that `overridden` affects resources **omitted from the input list**.

~~~yaml
# DO NOT RUN on live devices without a plan to replace the entire resource
- name: Example of overridden risk
  cisco.ios.ios_interfaces:
    config:
      - name: GigabitEthernet2
        description: "Uplink to lab switch - CHG-1042"
    state: overridden
~~~

Ansible documentation explicitly warns that `overridden` can break device accessibility when management interface settings are modified.

Some collections also offer `purged` to remove **specified logical interfaces**. Do not assume `deleted` and `purged` are identical; always check the current module/version spec.

### Text Config Modules: `parents`, `match`, `replace`

`cisco.ios.ios_config` can scope edits to a section:

~~~yaml
- name: Set description inside the exact interface block
  cisco.ios.ios_config:
    parents:
      - interface GigabitEthernet2
    lines:
      - description Uplink to lab switch - CHG-1042
    match: line
    replace: line
    save_when: never
~~~

- `parents` identifies the target configuration block.
- `lines` lists the lines expected inside that block.
- `match: line` compares line by line; `strict`/`exact` enforce stricter matching.
- `replace: line` pushes only changed lines; `replace: block` can re-send the entire block on mismatch.
- `save_when: never` prevents auto-copying running to startup inside the apply task; saving remains a separate post-test step.

Write commands **in full using running-config formatting**, including indentation for blocks/templates. Abbreviated CLI syntax can cause repeated `changed` reports due to mismatching live running-config lines.

Where stable resource modules and data schemas exist, evaluating scope is generally easier with resource modules than pushing large raw text blocks.

## 8. Guarded Deployment Example Touching Only a Lab Interface

This example enforces **never modifying the management interface declared in inventory**, fixing one target interface and one `description` attribute. Review actual topology too: comparing interface names is a **minimal guard** and does not prove another interface edit cannot impact management reachability.

Assuming the inventory from section 4 and approved OOB/rollback readiness, file `change.yml`:

~~~yaml
---
- name: Controlled description update on a lab interface
  hosts: ios_lab
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    new_description: "Uplink to lab switch - CHG-1042"

  tasks:
    - name: Guard interface scope before running
      ansible.builtin.assert:
        that:
          - change_interface is defined
          - management_interface is defined
          - change_interface != management_interface
          - change_interface is match('^GigabitEthernet[0-9/]+$')
          - new_description | length <= 80
        fail_msg: "Target interface is invalid or matches management port."

    - name: Gather current interface state
      cisco.ios.ios_interfaces:
        state: gathered
      register: before_interfaces
      changed_when: false

    - name: Render expected commands for review
      cisco.ios.ios_interfaces:
        config:
          - name: "{{ change_interface }}"
            description: "{{ new_description }}"
        state: rendered
      register: native_preview
      changed_when: false

    - name: Display rendered commands
      ansible.builtin.debug:
        var: native_preview.rendered

    - name: Apply description within single-interface scope
      cisco.ios.ios_interfaces:
        config:
          - name: "{{ change_interface }}"
            description: "{{ new_description }}"
        state: merged
      register: interface_change

    - name: Re-read interface configuration after operation
      cisco.ios.ios_interfaces:
        state: gathered
      register: after_interfaces
      changed_when: false
      when: not ansible_check_mode

    - name: Verify applied description matches target
      ansible.builtin.assert:
        that:
          - >-
            (
              after_interfaces.gathered
              | selectattr('name', 'equalto', change_interface)
              | map(attribute='description')
              | first
              | default('')
            ) == new_description
        fail_msg: "Post-change description does not match expected value."
      when: not ansible_check_mode

    - name: Verify management channel still responds
      cisco.ios.ios_command:
        commands:
          - show ip interface brief
      register: post_change_probe
      changed_when: false
      when: not ansible_check_mode
~~~

**Playbook conditions and limitations:**

- `serial: 1` processes one device at a time; `any_errors_fatal: true` halts subsequent devices on critical failures.
- `assert` performs no mutations; it blocks runs targeting the management interface or malformed port names. It is **one safeguard**, not a replacement for reviewing management path diagrams.
- `rendered` makes no device changes, allowing CLI review.
- `state: merged` modifies one attribute only; inspect diffs/CLI and approve before live execution.
- `gathered` + `assert` checks only `description`; it does not prove traffic, routes, or ACLs are healthy.
- Post-change `ios_command` checks from the active session and **does not prove** backup control nodes, OOB paths, or other users can still reach the device.
- If connectivity drops mid-apply, subsequent verification tasks cannot run over that channel. `any_errors_fatal` also **cannot restore** a broken management path.
- The playbook does not save to `startup-config`; persisting state is a separate operational decision after testing.

**Easy-to-miss detail:** Under check mode, `state: gathered` reads live state while the apply task only simulates; post-change checks are intentionally skipped. A check-mode `changed` result does not mean `after_interfaces` actually holds the new value on the device.

### Recommended Execution Sequence

~~~bash
# 1. Validate structure without connecting to change config
ansible-playbook -i inventory.yml change.yml --syntax-check

# 2. Pre-check against one authorized device
ansible-playbook -i inventory.yml change.yml --check --diff --limit sw01

# 3. Only after confirming OOB, backups, and change window: apply to one device
ansible-playbook -i inventory.yml change.yml --limit sw01

# 4. After measuring impact and confirming canary health: expand scope
ansible-playbook -i inventory.yml change.yml
~~~

These are **workflow-illustrating commands**, not instructions to run against live production systems. Step 4 executes only after change approval, host verification, and accepted blast-radius limits.

## 9. Evaluating Diffs with a Concrete Checklist

When reviewing a diff or `commands` list, do not merely count added/removed lines. Map each edit to its **real network impact**:

| Review Question | Example Warning Signs |
|---|---|
| Which hosts will change? | Incorrect `--limit`, inventory group includes production |
| What scope does the module manage? | `state: overridden`, `replace: block`, pushing a large template |
| Do commands toggle interface state? | `shutdown`, `no shutdown`, changing duplex/MTU/uplinks |
| Are addresses or routing touched? | `ip address`, default routes, BGP neighbors, VRFs |
| Is the security plane changed? | Interface/VTY ACLs, AAA, SSH keys, control-plane policies |
| Are there delete or reset commands? | `no ...`, `deleted`, `purged` |
| Is configuration persisted? | `save_when: always/changed/modified` or `copy running startup` |
| Are sensitive values in the diff? | User secrets, pre-shared keys, SNMP communities, certificates |
| Is this interface/route part of the management path? | Topology, traceroute, routing table, NMS, OOB mapping |
| Can we roll back if the session drops? | Verified OOB, platform commit-confirmed, console recovery plan |

### Example Diff to Reject

~~~diff
 interface GigabitEthernet1
  description MANAGEMENT
+ shutdown
~~~

A single `shutdown` on a management interface requires **halting the change** until an alternate/recovery management path is secured. A short, clean diff or `changed: true` does not make this change safe.

### Example Small Diff That Can Indirectly Sever Connectivity

~~~diff
-ip route 0.0.0.0 0.0.0.0 192.0.2.1
+ip route 0.0.0.0 0.0.0.0 192.0.2.254
~~~

Changing the default route can break the return path to the control node. Approving it requires verifying the new route, bidirectional management paths, and recovery mechanisms. Never assume SSH will keep working merely because interfaces show `up/up`.

### Special Caution with ACLs

ACLs may govern management traffic, data traffic, or both. Never judge by ACL name alone (such as `DATA_ONLY`). Verify **where the ACL is attached**, `in/out` direction, rule ordering, and implicit-deny hits against control-node traffic. Modifying one rule can block all new management connections.

## 10. Blast Radius Across Multiple Devices

Across a network, the same playbook may be harmless on a lab switch yet devastating on distribution or core switches. Structure inventory groups by **role and risk tier**, not only by vendor.

~~~text
network_devices
├── lab
│   └── sw01
├── campus_access
│   ├── sw-access-01
│   └── sw-access-02
└── core
    ├── core-a
    └── core-b
~~~

Ways to bound blast radius:

- `--limit sw01`: target the exact canary.
- `serial: 1`: one device per play batch rather than the entire cluster simultaneously.
- `any_errors_fatal: true`: halt remaining hosts/batches upon failure.
- `assert`: validate device role, allowlisted interfaces, OOB readiness, and change ID.
- Schedule maintenance windows, alert the NOC/network team, and identify routing protocols and redundant paths to watch.

`serial: 1` **does not prove the fleet is safe after the canary**. Some failures emerge only on the second device—such as HA pairs, redundant gateways, STP roots, or uplink redundancies. Review topology interactions before every batch.

**Never set `ignore_errors: true`, `ignore_unreachable: true`, or `force_handlers` just to "push through."** In networking, losing connectivity is a signal to halt and inspect, not an error to suppress unconditionally.

## 11. Plan for Preserving Management Access and Recovery

### Before Apply

1. Verify **out-of-band console** access works and an operator/procedure is ready.
2. Record **management IP, VRF, gateway, route to control node**, applied ACLs, and AAA settings.
3. Capture a live backup, confirming storage location and protection controls.
4. Test recovery steps in a lab matching the production model/firmware as closely as possible.
5. Isolate connectivity-risk changes into separate batches with explicit monitoring and approval.
6. Know how to verify from **outside the active SSH session**, such as an independent management host or console.

### During Apply

- Start with low-risk devices, wait for stabilization, and check health metrics.
- When changing management paths, establish alternate access before sending commands that could sever connectivity.
- Never rely on `block/rescue` or handlers to self-rollback if SSH drops: `rescue` still needs an active connection to send commands.
- If the device supports **candidate/commit-confirmed/automatic rollback timers**, consider using the **platform-native mechanism** per tested runbooks. Never assume all routers/switches share identical commit-confirmed syntax or guarantees.

### After Apply

1. Verify Ansible can reconnect using a **new session**, not merely the pre-existing persistent connection.
2. Check from an NMS/secondary jump host, inspecting routes and relevant routing protocols.
3. Verify business traffic or health checks defined in the change request.
4. Compare running configuration against intended configuration.
5. Only after all checks pass should you save to startup per organizational and platform policy.

**Important:** On IOS, changing running-config **without saving** does not equate to a safe rollback mechanism. Commands take effect immediately and can sever SSH while the device continues running that broken config. Rebooting to "revert to startup" causes wider impact and is not an acceptable fallback without OOB and planning.

## 12. Distinguishing Configuration Application from Persistent Saving

With `cisco.ios.ios_config`:

| `save_when` | Expected Behavior |
|---|---|
| `never` | Does not automatically copy running-config to startup-config |
| `changed` | Saves if the current task modified configuration |
| `modified` | Saves whenever running differs from startup, including prior edits |
| `always` | Always saves |

The configuration task in section 7 used `save_when: never`. Once operators verify state and intend to persist it, a separate task can run:

~~~yaml
- name: Save running-config after verifying all changes
  cisco.ios.ios_config:
    save_when: modified
~~~

**Consideration:** `modified` can persist **someone else's pre-existing unsaved changes** in running-config. Always inspect running-vs-startup diffs before saving and confirm all discrepancies are legitimate rather than persisting unapproved edits. Save/commit workflows on other platforms may differ from IOS; use the corresponding module.

Some devices support **commit confirmed** with an automatic rollback timeout if unconfirmed. That is a **platform capability**, not a generic Ansible `--check` or `--diff` flag. Read vendor/module docs to configure it accurately and test recovery before relying on it.

## 13. When Management Connectivity Drops Mid-Playbook

Logs may show errors like:

~~~text
FAILED! => network_cli connection lost
socket closed / timeout / unreachable
~~~

Do not jump to assuming a simple network timeout. Classify the failure:

| Condition | Likely Cause to Check | Initial Action |
|---|---|---|
| SSH drops right after interface/route/ACL task | Applied command severed management path | Halt rollout; inspect via OOB or fallback path |
| Only one device drops while peers remain healthy | Device-specific topology, ACL, wrong interface, missing route | Do not proceed with the same change across the fleet |
| Timeout while other management sessions still work | Connection plugin/session stall, high CPU, slow command | Verify live device state before tuning timeouts |
| Device rebooted or control plane busy | Reload, failover, routing churn | Check console/NMS, boot reason, and logs |
| SSH connects yet login/enable fails | AAA, local user, TACACS/RADIUS, privilege level | Use authorized recovery account and inspect policy |
| Ping succeeds yet NETCONF/SSH fails | Port ACL, management service, certificate/host key | Check each protocol independently |
| Config applied cleanly yet application traffic fails | Routing, VLANs, ACLs, MTU, STP, NAT | Inspect data plane and execute rollback plan |

Ansible exposes persistent connection timeouts such as `ansible_command_timeout` and `ANSIBLE_PERSISTENT_CONNECT_TIMEOUT`. Increase timeouts only after confirming the device remains reachable and the command genuinely takes longer. **Increasing timeouts never fixes broken routes, ACLs, or downed management interfaces.**

### Why `rescue` Is Insufficient

~~~yaml
# Illustrates limitation ONLY; DO NOT treat as guaranteed rollback
- block:
    - name: Apply configuration change
      cisco.ios.ios_config:
        parents:
          - interface GigabitEthernet2
        lines:
          - description Updated in change window
  rescue:
    - name: Record failure in playbook
      ansible.builtin.debug:
        msg: "Change failed; check OOB and device state."
~~~

`rescue` handles failed tasks, yet cannot establish a new SSH path if the management network was severed; host `unreachable` states also behave differently from normal task failures. Reliable rollback planning must account for **losing the exact control channel Ansible relies on**.

## 14. Protecting Secrets and Controlling Diff Output

Running-config, startup-config, or diffs can expose:

- Local user credentials/hashes, AAA shared secrets, SNMP communities.
- VPN keys, PSKs, credentials for integrated services.
- Management IPs, ACL designs, topologies, and backup links.
- Sensitive internal hostnames, paths, and systems.

Therefore:

1. Use Ansible Vault or a secret manager for `ansible_password`, enable passwords, and API tokens.
2. Restrict permissions on backup and artifact directories; rotate/purge per policy.
3. Enable `--diff` only on appropriate targets, avoiding publishing raw diffs in public CI logs or issue trackers.
4. Set `no_log: true` and/or `diff: false` on sensitive tasks as needed. Since that limits output review, pair it with separately approved checks.
5. Avoid `-vvv`/`-vvvv` in pipelines handling secrets; never enable transport debugging outside controlled diagnostics.
6. When tasks configure passwords, never print `register.commands`, `stdout`, or `running-config` freely.
7. If a secret leaks into logs, treat it as an exposure incident: restrict access, revoke/rotate credentials, and audit artifacts; removing a debug line from Git does not scrub saved logs.

`diff_ignore_lines` reduces configuration noise—**it is not a security substitute for `no_log`**; full diff output can still expose other sensitive values.

## 15. Pre-Change-Window Review Checklist

| Item | Mandatory Question |
|---|---|
| **Right devices** | Confirmed host group, IPs, models/OS, and versions? |
| **Right privileges** | Credentials protected and scoped to minimum required rights? |
| **Right scope** | Touching only approved resources, no unintended `overridden`? |
| **Clear diff baseline** | Clear whether diff compares running/startup/intended or before/after? |
| **Approved diff** | No unapproved changes to routes, management, AAA, ACLs, or critical interfaces? |
| **Incident response** | OOB console or alternate path tested? |
| **Backups** | Current snapshot captured, stored securely, with viable restore method? |
| **Recovery** | Rollback commands, owner, and trigger criteria defined? |
| **Post-change checks** | Fresh-session reconnect and traffic/route tests planned? |
| **Startup save** | Save timing defined and pre-existing running drift approved? |
| **Blast-radius limits** | Canary, `--limit`, `serial`, and stop-on-failure configured? |
| **Output security** | Diffs, backups, and logs protected from leaking secrets or topology? |

If you cannot answer the questions covering **management paths and recovery plans**, do not apply changes capable of dropping management sessions.

## 16. Practice Exercises and Review Scenarios

### Exercise 1 — Read and Classify a Diff

In the diff below, identify which lines could cause loss of management connectivity:

~~~diff
 interface GigabitEthernet1
- description MANAGEMENT
+ description MANAGEMENT - CHANGE 123
!
 interface GigabitEthernet2
+ shutdown
!
-no ip access-list standard MGMT-SOURCES
+ip access-list standard MGMT-SOURCES
+ deny 192.0.2.100
~~~

Hint: `description` rarely affects connectivity; `shutdown` is risky if that port carries traffic/management paths; an ACL denying the control node poses a direct risk if attached to VTY or the control plane. Check **where the ACL is applied** before concluding.

### Exercise 2 — Distinguish Resource States

Suppose a device has three interfaces, one of which is management. You only want to add a description to the third interface.

1. Would you choose `merged`, `replaced`, or `overridden`? Why?
2. What does `rendered` prove?
3. What does `gathered` provide?
4. When is `--check --diff` still insufficient to guarantee safety?

### Exercise 3 — Design a Playbook Guard

Using an inventory containing `management_interface` and `change_interface`, write an assertion that halts execution if they match; add a per-host allowlist of modifiable interfaces. Explain why checking interface names alone is insufficient when the management path also depends on routes, ACLs, or uplinks.

### Exercise 4 — Plan Canary and Rollback

You need to update an ACL across 12 switches in three sites. Propose:

- The first canary device and selection criteria.
- Required OOB channel and backup status before the change.
- Control-node and NMS checks after each batch.
- Stop conditions if one host drops SSH or a group drops traffic.
- When running-config may be saved to startup-config.

### Exercise 5 — Explain a Running/Startup Diff

A switch has existing differences between `running-config` and `startup-config` before Ansible runs. A new task changes only one port's `description`. Why can `save_when: modified` persist more changes than intended? What should you inspect before saving?

### Self-Check Questions

1. Can `--syntax-check` identify which command will drop SSH?
2. Does `state: rendered` read `running-config` from the device?
3. Why is `state: overridden` dangerous when passing only a single interface?
4. Which two configurations does `diff_against: startup` compare?
5. Why can `--check --diff` not fully guarantee that a route edit is safe?
6. If the link drops mid-SSH, can `rescue` reliably send revert commands?
7. What problem does `serial: 1` solve, and what does it not solve?
8. Why is a backup insufficient without OOB access?
9. How does `save_when: modified` differ from `changed`?
10. Why should full running-config or diffs not be logged in CI?

**Suggested answers:** (1) No; (2) no, it builds CLI from input; (3) it can reset/remove attributes on unlisted resources; (4) running vs. startup; (5) simulation cannot validate real session loss or routing effects; (6) no; (7) reduces batch size, but does not ensure HA safety or rollback; (8) no path remains to send recovery commands; (9) `modified` checks running vs. startup, whereas `changed` saves only when that task made changes; (10) can expose secrets and topology.

## 17. Conclusion

Validating changes on network devices requires far more than running `ansible-playbook --check --diff`. Operators must know **what the diff compares against**, assess the **change scope** of the module and state, trace topology for management-plane impacts, and prepare an **independent recovery path** in case the management channel drops.

A reliable operational workflow is: **capture live state → bound scope → render/diff → review → verify backup/OOB → run canary → confirm fresh reconnect and traffic → save under control → expand rollout**. Combine Ansible Vault with strict output controls so reviews never leak sensitive infrastructure data.

## Official Documentation for Further Reading

- [Ansible — Network Resource Modules](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_resource_modules.html): `merged`, `replaced`, `overridden`, `deleted`, `rendered`, `parsed`, `gathered` states and management connectivity warnings.
- [Ansible — `cisco.ios.ios_interfaces`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_interfaces_module.html): schema, states, and IOS interface management examples.
- [Ansible — `cisco.ios.ios_config`](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_config_module.html): `parents`, `match`, `replace`, `backup`, `save_when`, and `diff_against`.
- [Ansible — `ansible.netcommon.cli_config`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/cli_config_module.html): diff and check-mode support variations across platforms/cliconf plugins.
- [Ansible — Check Mode and Diff Mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): usage and limitations of `--check` and `--diff`.
- [Ansible — Network Connection Options](https://docs.ansible.com/projects/ansible/latest/network/getting_started/network_connection_options.html): `network_cli`, `netconf`, `httpapi`, and timeouts.
- [Ansible — Network Debug and Troubleshooting](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_debug_troubleshooting.html): diagnosing persistent connection errors, timeouts, and recommended troubleshooting steps.
- [Ansible — Network Best Practices](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_best_practices_2.5.html): inventory layout, network OS settings, `become: enable`, backups, and operational workflows.
