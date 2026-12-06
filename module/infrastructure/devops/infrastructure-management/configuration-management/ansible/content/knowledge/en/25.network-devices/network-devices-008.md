# Designing Pre-Checks, Post-Checks, and Network Configuration Recovery with Ansible

Changing a single line of configuration on a switch or router can drop management connectivity, disrupt routing, break VLANs, or cut off access for large numbers of applications. Therefore, network configuration deployment requires more than a playbook that merely pushes commands: operators must know the **pre-change state**, **prerequisites authorizing the change**, **expected post-change outcomes**, and **how to recover if checks fail**.

This lesson belongs to the **Network Devices** chapter of the Ansible infrastructure configuration automation module. Skills in inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, and pre-change validation combine into a safe, verifiable network change workflow that runs consistently across multiple devices.

## 1. Learning Objectives

After this lesson, you will be able to:

- Design **pre-checks** to validate devices, network state, and deployment prerequisites before sending configuration.
- Define **post-checks** covering both configuration verification and live operational state checks.
- Store baselines, backups, diffs, check outputs, and change metadata for auditing and recovery.
- Build an Ansible playbook with stop conditions, per-device execution, and rollback attempts when post-checks fail.
- Distinguish **automated rollback via inverse commands**, **restoring from backup**, and **platform-native commit-confirm/rollback mechanisms**.
- Recognize the limitations of `--check`, `--diff`, `block/rescue`, and management connectivity during network changes.

## 2. Three Phases of a Network Change

| Phase | Questions to Answer | Expected Outcome |
| --- | --- | --- |
| **Pre-check** | Right device? Correct baseline? Network healthy enough to change? Recovery path ready? | Approve change or halt with a clear reason |
| **Apply** | Which exact config lines/objects change? Which device runs first? | Small, bounded change with execution records |
| **Post-check** | Does config match desired state? Are connectivity, protocols, and business flows normal? | Confirm pass; otherwise halt rollout and trigger recovery |

Overall flow:

~~~text
 Inventory + change request + approved variables
                      |
                      v
         Verify permissions/connectivity
                      |
                      v
           Gather network baseline
                      |
             +--------+--------+
             | Checks pass?    |
             +--------+--------+
                   /       \
                 No         Yes
                 |           |
                 v           v
               Stop     Backup + diff
                             |
                             v
                      Bounded change
                             |
                             v
                        Post-check
                       /          \
                     Pass         Fail
                      |            |
                      v            v
               Record result   Halt rollout
               and continue   Recover/rollback
                                    |
                                    v
                             Verify recovery
                           + escalate if needed
~~~

**Principle:** Never use the exact same check for every change. When editing an interface description, verify the right interface and description; when editing a BGP neighbor, verify neighbors, routes, convergence, and service traffic across that path. A playbook task returning `changed: true` does not mean the network is healthy.

## 3. Designing Pre-Checks: Know Exactly What You Are About to Change

### 3.1. Target and Scope Validation

Before making changes, confirm:

- Device, management IP, environment, and inventory group match the change request.
- Platform/OS and firmware version are supported by the configuration module.
- Target interface, VRF, VLAN, routing process, or policy is exact; never confuse interface naming across hardware models.
- Administrative access and maintenance window remain valid; responders have out-of-band/console access ready if needed.
- No conflicting change is running concurrently on the same device or configuration object.

Example inventory scope check:

~~~bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml playbooks/change-interface.yml \
  --limit edge_lab --list-hosts
~~~

`--list-hosts` shows which hosts will be affected. Use `--limit` and small batches to avoid accidentally deploying across the entire fleet. The group name `edge_lab` and paths above are illustrative, not a live system.

### 3.2. Gathering Configuration Baseline

Pre-checks should read the relevant configuration and verify **current values** before writing new ones. For example:

| Change Type | What to Know Beforehand |
| --- | --- |
| Interface description | Interface name and current description |
| Access VLAN change | Switchport mode, old VLAN, trunk/port-channel, and dependencies |
| ACL change | Attachment point, rule order, traffic to permit/deny |
| Routing change | Current routes, next-hop, VRF, metric, and backup paths |
| BGP/OSPF change | Neighbor state, expected/advertised prefixes, failover path |
| SSH/AAA admin change | Active connection path and backup management path |

If the live baseline diverges from the plan, **stop** and investigate drift. Never proceed simply because the configuration commands are syntactically valid.

### 3.3. Gathering Operational State

Valid configuration alone is not enough. A device might already be running without redundancy prior to the change, meaning a minor edit could cause a total outage. Operational baselines should measure meaningful indicators:

- Interface `up/down` status, speed, CRC errors, discards, and port-channel state.
- BGP/OSPF/IS-IS neighbor counts and stability of critical peers.
- Key routes/prefixes present in the right VRF with expected next hops.
- Ping/TCP probes or application-flow tests from the **right vantage point**, not just from the switch to itself.
- HA, VRRP/HSRP status, redundant paths, and capacity to handle traffic if one node temporarily drains.
- Pre-existing monitoring alerts, so old issues are not blamed on the new deployment.

Avoid naive byte-for-byte comparisons of two `show` outputs: uptime, counters, ordering, and dynamic fields naturally vary. Compare **key fields and critical invariants** against agreed thresholds.

### 3.4. Defining a "Go / No-Go" Criteria Table

| Criterion | Go | No-go |
| --- | --- | --- |
| Inventory matches change request | Right device, right interface/VRF | Wrong model, interface does not exist |
| Baseline matches assumptions | Existing values match design | Unexplained drift detected |
| Management path | SSH/API healthy, OOB ready if needed | Risk of lockout with no rescue path |
| Network health | Neighbors/routes/HA within thresholds | Redundancy lost or pre-existing critical faults |
| Backup and recovery plan | Saved, usable, responder ready | No backup or untested recovery procedure |
| Window, approval, communication | Within schedule, operator watching | Operational prerequisites incomplete |

These checks can be expressed via `ansible.builtin.assert`, monitoring API queries, or CI/CD pipeline gates. Criteria that cannot yet be automated still require sign-off by a responsible operator before rollout.

## 4. Connections and Collections in Ansible Network

Network devices do not behave like Linux servers running Python over SSH. Ansible provides dedicated connection plugins:

| Connection | Use When | Examples |
| --- | --- | --- |
| `ansible.netcommon.network_cli` | Device exposes CLI over SSH supported by a network platform plugin | Cisco IOS/IOS XE routers/switches, various CLI platforms |
| `ansible.netcommon.netconf` | Device supports NETCONF with matching config structure | Many Junos devices and NETCONF platforms |
| `ansible.netcommon.httpapi` | Device/management API over HTTP(S) supported by collection | Selected network OS/API platforms |

Configuration modules and fact gathering are **vendor-specific**. For example, `cisco.ios.ios_config`, `cisco.ios.ios_command`, and `cisco.ios.ios_facts` belong to `cisco.ios`; Junos or Arista EOS use their own collections and modules. Never copy IOS commands to another platform without verifying syntax—especially for rollback operations.

### 4.1. Example Inventory for Lab Cisco IOS

~~~yaml
# inventories/staging/hosts.yml
---
all:
  children:
    edge_lab:
      hosts:
        edge01.example.invalid:
          ansible_host: 192.0.2.10
      vars:
        ansible_connection: ansible.netcommon.network_cli
        ansible_network_os: cisco.ios.ios
        ansible_user: automation
        ansible_become: true
        ansible_become_method: enable
        # ansible_password and ansible_become_password sourced from Vault/secret manager
~~~

`192.0.2.10` and the `.invalid` hostname are documentation placeholders; replace them with authorized lab devices. `enable` depends on actual privilege policies; not every device needs or supports the same mechanism. Grant accounts least privilege sufficient for the planned tasks rather than sharing overly broad accounts.

Controller / Execution Environment dependencies:

~~~yaml
# requirements.yml
---
collections:
  - name: ansible.netcommon
  - name: cisco.ios
~~~

~~~bash
ansible-galaxy collection install -r requirements.yml
ansible-doc -t module cisco.ios.ios_command
ansible-doc -t module cisco.ios.ios_config
~~~

For production playbooks, select and pin tested collection versions inside your EE. Connection libraries and controller tools must also be present in the Ansible runtime; installing a collection alone does not configure SSH, AAA, or management protocols on devices.

## 5. Designing Post-Checks: Verify Configuration *and* Operations

After applying changes, verify at least two layers:

1. **Configuration check:** were commands/objects written to the exact interface, VRF, ACL, or routing process? Was anything outside scope touched accidentally?
2. **Operational check:** do interfaces/neighbors/routes/services hold expected states? Do live traffic flows and monitoring show normal behavior?

Example table:

| Change | Configuration Post-Check | Operational Post-Check |
| --- | --- | --- |
| Interface description update | New description on exact interface | Interface and critical links show no degradation |
| Access VLAN change | Correct VLAN/mode on port, matching trunk | MAC learning works; client connects on right VLAN |
| ACL change | Rules in right order, applied in right direction | Permitted traffic passes; denied traffic is blocked |
| Static route change | Right prefix/next-hop/VRF | Route selected and traffic traverses expected path |
| BGP neighbor change | Matching neighbor config and policy | Session Established; prefixes and reachability within thresholds |
| Management ACL change | Correct ACL scope and addresses | Management works from primary and backup paths |

Example quantitative criteria defined **before** making changes:

~~~yaml
# Illustrates custom check criteria for a pipeline; not a built-in module schema
change_checks:
  required_bgp_neighbors:
    - "192.0.2.1"
    - "192.0.2.2"
  required_routes:
    - "198.51.100.0/24"
  max_new_critical_alerts: 0
  management_ssh_must_remain_reachable: true
~~~

This is a **requirements model**, not configuration directly understood by `ios_command`. Implementers must write collection, parsing, and `assert` tasks or integrate monitoring APIs to evaluate each criterion. Never treat seeing `up` or `Established` anywhere in command output as proof for a specific interface or neighbor.

## 6. Backing Up and Recording Change Evidence

Before sending configuration, capture a reliable backup. On IOS with a supporting collection, `cisco.ios.ios_config` can back up the running configuration:

~~~yaml
- name: Back up running-config before change
  cisco.ios.ios_config:
    backup: true
  register: ios_backup
~~~

The backup is saved on the **controller** or Ansible execution environment per module behavior. Its file path is returned in the task result; retain and link it with the change ID, hostname, timestamp, version, approver, and recovery plan.

**Caution:** a `running-config` backup may contain sensitive strings, communities, accounts, key material, or masked/encrypted values depending on platform. Enforce access controls, retention limits, encryption at rest when required, and never push plaintext configs to Git or logs. Never assume an Ansible backup can be restored verbatim across all device models.

A solid evidence package includes:

- **Before:** change ID, device list, relevant config, operational baseline, backup file, measurement timestamp.
- **During:** intended commands/config, diffs, host count processed, per-task results, errors, and operator on duty.
- **After:** applied config, operational check results, monitoring metrics, and keep/rollback decision.
- **Recovery:** restored version or snapshot, post-recovery checks, and final state.

Log structured summaries and check results selectively; never dump admin passwords or secret-bearing configs into public CI logs.

## 7. Complete Example: Updating a Description on a Cisco IOS Interface

We use a **low-impact change**—editing an interface description in a lab. Real deployments may require deeper checks on routing, VLANs, or ACLs; this sample emphasizes **pre-check, apply, post-check, and rollback attempt**.

Assumptions verified beforehand via CLI:

- Device supports `cisco.ios` and `network_cli` works.
- Interface `GigabitEthernet1` exists with current description `WAN-PRIMARY-OLD`.
- Target description is `WAN-PRIMARY-NEW`, changing no IPs, shutdown state, VLANs, or policies.
- Device supports `show running-config interface GigabitEthernet1`; `show` syntax differences across IOS/models must be verified in the lab.
- An operator is watching with an alternate access path ready if management connectivity fails.

### 7.1. Sample Playbook

~~~yaml
# playbooks/change-interface.yml
---
- name: Pre-check, update description, and verify
  hosts: edge_lab
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    managed_interface: GigabitEthernet1
    expected_old_description: WAN-PRIMARY-OLD
    desired_description: WAN-PRIMARY-NEW

  tasks:
    - name: Read interface config and status before change
      cisco.ios.ios_command:
        commands:
          - "show running-config interface {{ managed_interface }}"
          - "show ip interface brief"
      register: before_state

    - name: Stop if pre-state differs from plan
      ansible.builtin.assert:
        that:
          - >-
            ("description " ~ expected_old_description) in before_state.stdout[0]
          - managed_interface in before_state.stdout[1]
        fail_msg: "Interface baseline mismatch; halting to inspect drift"

    - name: Back up running-config before writing
      cisco.ios.ios_config:
        backup: true
      register: before_backup
      when: not ansible_check_mode

    - name: Apply, post-check, and recover if needed
      when: not ansible_check_mode
      block:
        - name: Update interface description
          cisco.ios.ios_config:
            parents: "interface {{ managed_interface }}"
            lines:
              - "description {{ desired_description }}"
            match: line

        - name: Re-read interface config and status
          cisco.ios.ios_command:
            commands:
              - "show running-config interface {{ managed_interface }}"
              - "show ip interface brief"
          register: after_state

        - name: Verify target description and interface presence
          ansible.builtin.assert:
            that:
              - >-
                ("description " ~ desired_description) in after_state.stdout[0]
              - managed_interface in after_state.stdout[1]
            fail_msg: "Post-check failed; initiating recovery"

      rescue:
        - name: Revert description change using verified baseline
          cisco.ios.ios_config:
            parents: "interface {{ managed_interface }}"
            lines:
              - "description {{ expected_old_description }}"
            match: line

        - name: Re-read configuration after recovery
          cisco.ios.ios_command:
            commands:
              - "show running-config interface {{ managed_interface }}"
          register: restored_state

        - name: Confirm old description is restored
          ansible.builtin.assert:
            that:
              - >-
                ("description " ~ expected_old_description) in restored_state.stdout[0]
            fail_msg: "Recovery unconfirmed; manual intervention required"

        - name: Fail to halt rollout even after recovery
          ansible.builtin.fail:
            msg: "Post-check failed; attempted description recovery and halted rollout"
~~~

Commands to preview scope and syntax:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/change-interface.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/change-interface.yml --syntax-check

# Check mode only reads baseline in this sample; config-writing block is skipped
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/change-interface.yml --check
~~~

Only after verifying all prerequisites and using an authorized lab inventory should you run the playbook normally from an Ansible environment with appropriate credentials.

### 7.2. Why Is the Sample Structured This Way?

1. **Read and verify baseline first:** proceeds only if the old description matches assumptions. If someone already changed the interface, the playbook halts to avoid overwriting unexplained drift.
2. **Backup before apply:** keeps evidence for reference and recovery. Backups are not auto-applied on failure.
3. **`serial: 1`:** processes one device sequentially, limiting impact if one host runs into trouble.
4. **Apply via `ios_config`:** writes inside the exact interface block and one description line instead of using `shell` with raw command strings.
5. **Explicit post-check:** confirms the new description is present. `show ip interface brief` gives extra visibility, though the assertion here **only checks the interface is listed**, not line-protocol status or reachability.
6. **`block/rescue`:** if any task in the block fails, Ansible attempts to push the inverse command and re-verify configuration.
7. **`ansible.builtin.fail` in rescue:** even after recovery succeeds, the playbook fails explicitly so subsequent devices do not proceed without root-cause review.

**Limitations to understand accurately:**

- The sample assumes the old description is **known precisely**. If the interface originally had no description, rollback would be `no description`; never hardcode `WAN-PRIMARY-OLD` across arbitrary devices.
- Substring matching on `show` output is for demonstration only. In production, parse structured configuration lines or gather resource facts and validate the exact interface to avoid false substring matches.
- `rescue` only works while Ansible can still execute recovery tasks. Losing management connectivity can prevent tasks from running, and `unreachable` errors behave differently from standard task failures in `rescue`.
- `ios_config` in this example modifies **running-config**. Saving to `startup-config` is a separate post-check decision; never persist unverified changes. Moreover, reverting running-config does not restore already dropped traffic.
- `--check` in this sample **skips the apply/post-check block** because of `not ansible_check_mode`. This is a preliminary check, not a full simulation. Actual check/diff support depends on module and collection version.

## 8. From Interface Descriptions to Real Network Post-Checks

When changes impact traffic, post-checks need **business and topology gates** instead of simple string matching.

For example, for a BGP change, define targets:

~~~text
Pre-check:
  neighbor A: Established
  neighbor B: Established
  prefix P: present in routing table
  management SSH: reachable
  failover path: healthy

Apply:
  update policy on exact neighbor/AFI

Post-check:
  neighbor A/B: Established within allowed convergence window
  prefix P: present in exact VRF with expected next-hop
  probe from client/network monitoring: passing
  new critical alerts: zero
~~~

To automate this, pick reliable data sources:

- Use `*_facts` and resource modules where the platform provides suitable structured facts.
- For CLI `show` commands, use tested parsers or OS/firmware-specific patterns rather than matching keywords anywhere in output.
- Query observability APIs/telemetry to check from multiple network vantage points and catch failures invisible from the router itself.
- Use bounded `retries` and `delay` for protocol convergence; never wait indefinitely if a protocol refuses to come up.
- Define clear **acceptable thresholds** and rule out measurement artifacts caused by noise, monitoring outages, or resetting counters.

A design might allow BGP a bounded convergence window while halting immediately if management reachability or a critical route drops. For ACLs, test both **permitted** and **denied** traffic from the proper vantage points.

## 9. Three Approaches to Network Configuration Recovery

| Approach | Best Suited When | Advantages | Risks / Limitations |
| --- | --- | --- | --- |
| **Inverse commands** | Small changes with an exact baseline | Fast, narrow scope | Requires live CLI session; may fall short for complex changes |
| **Restore from snapshot/backup** | Multi-line changes needing return to known config | Clear reference point | Restore syntax varies by platform; backups may carry stale data or OS-version coupling |
| **Commit confirmed / native rollback** | Device supports transactions and auto-reverts if unconfirmed | Reduces management-lockout risk | Not available on every OS; timers, checkpoints, and commit semantics vary by model |

### 9.1. Inverse Commands Matching the Baseline

If you changed `description WAN-PRIMARY-OLD` to `description WAN-PRIMARY-NEW`, the inverse command restores the old value on **that exact interface**. For an ACL edit, you cannot blindly run `no ip access-group ...`: you must account for rule order, attachments, and active security policy.

Inverse commands must be **authored and lab-tested beforehand**. The broader the change, the more you need a tested rollback script or platform-native recovery mechanism with confirmation.

### 9.2. Restoring from Backup

Ansible creates backups, yet **does not automatically know how to restore safely** from an arbitrary snapshot file. On IOS, `running-config`, `startup-config`, and archive/replace mechanisms have version-specific limits and syntax. Never replay an entire backup by feeding lines into `configure terminal` without verifying how old lines are replaced or removed.

General procedure:

1. Locate the exact snapshot matching the device, timestamp, and change ID.
2. Choose a vendor-supported restore mechanism; test on an identical platform and OS version.
3. Assess impacts on management, routing protocols, ACLs, users, and any independent edits made after the snapshot.
4. Restore over a working path or OOB/console with an operator on hand.
5. Re-verify configuration **and** network health after restore. Mark recovery complete only after health criteria return to normal.

### 9.3. Commit Confirmed and Rescue Channels

Some platforms like Junos provide **commit confirmed**: if a configuration is not confirmed within a configured window, the device automatically reverts to the previous state. This is especially valuable when modifying the management plane. Never assume IOS, NX-OS, or every router offers an identical mechanism.

Even when a device has native rollback, keep backup management paths, console, or out-of-band access verified—hardware failures, firmware bugs, transit issues, and AAA outages can exceed what playbooks alone can handle.

## 10. Check Results Act as Rollout Gates

Never deploy across 50 devices before checking a dashboard. A safe rollout sequence typically follows:

~~~text
1. Lab / simulated device
2. One low-risk canary device
3. Verify config + routing/traffic + monitoring
4. Small batch of devices
5. Verify again
6. Expand rollout per approved plan
~~~

With Ansible:

- `serial: 1` or fixed batch sizes reduce simultaneous device changes.
- `any_errors_fatal: true` halts remaining batches on unhandled failures; if `rescue` catches an error, explicitly `fail` whenever post-checks fail.
- `--limit` narrows scope and `--list-hosts` confirms targets before execution.
- Read-only verification tasks run first; configuration tasks sit behind the gate.
- Rollback is a conditional branch, **not a guarantee** that Ansible can always fix an unreachable device.

HA architectures must ensure redundant pairs are never updated simultaneously. `serial: 1` only caps batch size; it does not replace topology awareness, active/standby ordering, or traffic draining.

## 11. When Should Configuration Be Saved to Persistent Memory?

Many IOS devices distinguish between:

- **Running configuration:** active runtime state.
- **Startup configuration:** state loaded after reboot.

Saving to startup too early risks making broken configuration survive a reboot; failing to save after verification risks losing valid changes on reboot. Explicitly define **when to persist configuration** in the change plan.

On IOS, `cisco.ios.ios_config` offers `save_when` to control conditional saving:

~~~yaml
# Example run in a separate step after verification passes
- name: Save approved configuration on IOS
  cisco.ios.ios_config:
    save_when: modified
~~~

`save_when: modified` saves running-config whenever it differs from startup-config—including unrelated drift from prior manual edits. Control drift, concurrent changes, and config governance policies before using it. This task is omitted from the `block/rescue` playbook in section 7 to avoid persisting unverified state.

## 12. Check Mode, Diff Mode, and Insufficient Evidence

### 12.1. Syntax Checks and Host Listing

~~~bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/change-interface.yml \
  --syntax-check
ansible-playbook -i inventories/staging/hosts.yml playbooks/change-interface.yml \
  --list-hosts
~~~

These catch basic mistakes, but neither prove device connectivity nor guarantee network convergence.

### 12.2. `--check` and `--diff`

~~~bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/change-interface.yml \
  --check --diff
~~~

Check/diff support varies across modules, OSes, and configuration styles. Some network resource modules predict changes against live state, while arbitrary CLI commands may not simulate accurately. In section 7's example, `not ansible_check_mode` skips the entire apply/post-check block, so a `--check` run does not test rollback logic.

Additionally, network config diffs may contain sensitive lines. Protect artifacts/logs and output only fields needed for review. For commands risking disconnection, testing in lab/canary with a rescue path remains mandatory.

### 12.3. Distinguishing Ansible Task Status from Network Health

| Signal | What You Can Conclude | What You Cannot Conclude |
| --- | --- | --- |
| `ios_config` task succeeds | Device accepted the config step per module | Protocols or traffic are healthy |
| Diff matches expectations | Target config lines changed | No unintended side effects elsewhere |
| Interface shows `up` | Physical/logical link layer reports up | End-to-end applications work cleanly |
| BGP neighbor Established | BGP session is up | All prefixes, policies, and traffic paths are correct |
| Ping from controller succeeds | One ICMP path reaches target | All client flows and all VRFs work |
| Rollback task succeeds | Ansible executed recovery commands | Entire device/network state returned to normal |

## 13. Troubleshooting When Pre-Checks, Post-Checks, or Rollback Fail

| Symptom | Possible Cause | Approach |
| --- | --- | --- |
| `network_cli` fails to connect | SSH, AAA, ACL, inventory, enable rights, host key | Check management network, account, privileges, and OOB path |
| "Could not resolve module/action" | Wrong or missing collection/FQCN in EE | Check `requirements.yml`, `ansible-galaxy collection list`, `ansible-doc` |
| Pre-check reports drift | Live config differs from change request baseline | Stop, verify real state, and revise plan |
| `show` command rejected | Wrong syntax for model/IOS version or insufficient privileges | Test read command in lab and verify exact CLI syntax |
| Config applied yet post-check fails | Config semantics, convergence delay, network dependency, bad parser | Inspect specific state and convergence thresholds; halt rollout |
| Device unreachable after change | Management path impacted | Use OOB/console or platform-native rollback |
| `rescue` fails to recover | CLI lost, failure bypassed rescue, wrong rollback command | Recover manually via runbook; re-verify full state |
| Backup unusable | Wrong snapshot, wrong platform/OS, missing restore details | Check metadata and test supported restore method beforehand |
| Config reverts after reboot | Startup-config not saved | Verify post-check save step |
| Routes remain broken after rollback | Dynamic state changed or incomplete restore | Inspect neighbors, routes, FIB, traffic, and concurrent changes |

**Evidence-driven investigation:** capture device, timestamp, commands/objects, pre-check/post-check results, diffs, and recovery path. Avoid "quick manual fixes" without updating playbooks or sources of truth, as that introduces drift and makes future runs unpredictable.

## 14. Scaling to Multi-Device Environments

Suppose a network team prepares to update a management ACL across 12 switches in three sites. Two risks stand out: the new ACL could lock out the SSH session Ansible is using; updating all switches together could cut off all rescue access simultaneously.

A sound plan:

1. Lock down the source of truth for old/new ACLs, allowed management IPs, and OOB paths. Validate syntax and rule order in a lab.
2. Run pre-checks on every switch: current ACLs, admin access, connectivity from both controller and rescue network, and active alerts.
3. Back up running-config tagged with change ID; verify OS-supported restore procedures.
4. Run a canary on one switch with console/OOB ready. If the platform supports confirmed commit/rollback timers, use them per tested runbook.
5. After apply, test both SSH access from allowed IPs and blocking from disallowed IPs; confirm telemetry and transit services remain healthy.
6. If checks pass, roll out in topology/HA-aware batches; if checks fail, stop and recover. Record final state per switch.
7. Save persistently only after verification and per operational policy. Review evidence, update the source of truth, and close the change.

Because network changes can have immediate wide-area impact, **backups, rollback procedures, and OOB-capable operators** must be ready before the very first apply.

## 15. Practice Exercises

1. **Write check criteria:** choose an access VLAN or interface description change; list at least five pre-checks and five post-checks, separating configuration checks from operational checks.
2. **Test the baseline gate:** on a lab router/switch, intentionally set a description different from `expected_old_description` and run the pre-check portion of the playbook. Confirm execution halts before apply.
3. **Exercise rollback logic:** on a simulator or lab with OOB, trigger a failing post-check condition and observe `block/rescue`. Verify the playbook still reports failure even when inverse commands succeed.
4. **Design backup metadata:** specify snapshot storage paths, hostname, timestamp, change ID, checksum, and access policies to support auditing without exposing secrets.
5. **Routing verification:** modify a lab route attribute; build checks verifying routes/neighbors using structured facts or a platform-appropriate parser, including bounded timeouts and convergence thresholds.
6. **Design a rollout:** given one HA pair and six access switches, define canary/batch ordering, stop gates, and a rollback plan if management connectivity drops.
7. **Analyze limitations:** explain why `--syntax-check`, `--check --diff`, `changed: true`, and `rescue` individually fail to guarantee a safe network change.

## 16. Knowledge Self-Check

**Q:** Why are pre-checks needed even when an Ansible playbook is idempotent?

**A:** Idempotency converges toward a target state, yet does not verify the device matches the planned baseline or that the network is healthy enough to modify. Pre-checks guard against drift, wrong targets, and pre-existing faults.

**Q:** Can post-checks rely solely on comparing before/after configuration?

**A:** No. Valid syntax can still break routes, neighbors, VLANs, or live traffic. Post-checks must verify operational state and critical flows from appropriate vantage points.

**Q:** Having a backup means `rescue` can always restore configuration, right?

**A:** No. A backup is reference data; restoration requires a device-compatible mechanism and a working management connection. Connectivity loss may require OOB, console, or native platform rollback.

**Q:** Why use `any_errors_fatal: true` and still call `fail` after a successful rollback?

**A:** `rescue` handles the initial failure, which would otherwise allow the play to continue. Calling `fail` forces an explicit failure status to stop the rollout and require root-cause investigation.

**Q:** When should `running-config` be saved to `startup-config`?

**A:** After changes pass verification and persistence is authorized by policy. Saving too early persists broken configs; saving too late or forgetting loses changes upon reboot.

**Key takeaway:** A reliable network change combines a **verified pre-change baseline**, **explicit target configuration**, **post-checks proving live operation**, a **tested recovery path**, and **failure stop/logging controls**. Ansible executes these steps consistently across many devices, paired with solid knowledge of topology, access management, monitoring, and each platform's real rollback mechanisms.
