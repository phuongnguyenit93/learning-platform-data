# Network configuration proxy

## Lesson objectives

After this lesson, you will be able to:

- Explain the role of a proxy in privileged access to network devices.
- Distinguish a session-forwarding proxy from a system that understands and controls configuration changes.
- Design linkage among identity, approvals, credentials, and device sessions.
- Establish workflows for pre-change checks, application, verification, and recovery.
- Handle concurrent changes, timeouts, management path loss, and residual privileges.

## 1. What is a network configuration proxy?

In this lesson, a **network configuration proxy** is an intermediary component that enables users or automation systems to access and change network device configurations through a managed path.

Target devices can be routers, switches, firewalls, or network components administered via CLI or API interfaces. The intermediary can be deployed as a session gateway, broker, or change orchestration service.

This is an architectural pattern in Network PAM, not a single feature name with uniform behavior across all vendors.

A proxy can help:

- Authenticate the requester.
- Check approvals and time limits.
- Select the right device and privileges.
- Inject or use credentials instead of disclosing them to the user.
- Restrict access paths according to deployment capabilities.
- Record evidence and correlate actions.
- Orchestrate verification, recovery, and session closure.

Not every product called a proxy includes all of these capabilities.

### 1.1. Scope of this lesson

Content focuses on management paths and network configuration changes. It does not describe configuring forward proxies for user web browsing or reverse proxies serving applications.

A change through the proxy can affect both the management path and business traffic. Therefore, PAM must combine access control with configuration change management.

## 2. Three distinct capability tiers

| Tier | What does the proxy do? | Limitations to understand |
|---|---|---|
| Connection forwarding | Passes traffic to target device | May not understand commands or config content |
| Session management | Authenticates, opens sessions, manages credentials, records interactions | May not control every command impact |
| Configuration orchestration | Understands change objects, plans, state, and verification | Depends on protocol, model, and device capabilities |

### 2.1. Recorded sessions do not equal controlled changes

A CLI session with video or transcript can still allow a user to alter multiple unplanned parts of a configuration before detection.

Conversely, an API broker can inspect payloads before sending yet remain blind to operations performed over an out-of-band console if that path is not integrated.

State accurately what is blocked, what is merely recorded, and what falls outside coverage.

### 2.2. A proxy does not automatically create an exclusive access path

If user machines can still connect directly to management ports with appropriate credentials, requiring "everyone use the proxy" may remain merely procedural.

To ensure administration flows through intended controls, combine management network restrictions, device permissions, identities, and exceptions. At the same time, preserve a managed emergency path to recover when the primary path breaks.

## 3. Reference architecture

~~~text
Operator / pipeline
          │
          ▼
Identity authentication and access conditions
          │
          ▼
Change request + approval + plan
          │
          ▼
Proxy / broker / orchestrator
          │
          ├── Credential vault or identity provider
          ├── Privilege and scope policy
          ├── Job state and evidence
          └── Management channel to device
                        │
                        ▼
                Router / switch / firewall
                        │
                        ▼
            Check actual configuration and behavior
~~~

### 3.1. Two sides of a session

A proxy may terminate one session from the user and establish another to the device. In that case, upstream and downstream authentication are two separate steps to manage.

MFA on the user side does not prove the device recognizes that individual. The device may see only a service identity belonging to the proxy.

### 3.2. Three privilege layers must align

- What the user is permitted to request.
- What the proxy is permitted to perform on the user's behalf.
- What the device actually allows the downstream principal to do.

If the proxy uses a single full-privilege account for all tasks, blast radius from a proxy or policy bug can be severe.

When protocols and devices support it, restrict at the target side as well. NACM is a standard model for constraining NETCONF/RESTCONF operations and content by user. [RFC 8341: Network Configuration Access Control Model](https://www.rfc-editor.org/rfc/rfc8341.html).

### 3.3. The proxy is a privileged asset

A proxy can open sessions to many devices, fetch credentials, and modify configurations. Therefore, proxy administration, policies, execution software, and credential stores all fall within PAM scope.

Do not control only device operators while overlooking who can modify proxy policies.

## 4. Choosing protocol paths

### 4.1. SSH and CLI

CLI is convenient for interactive tasks yet can depend on context, device version, and command interpretation.

A string filter does not fully understand the effects of:

- Current configuration mode.
- Abbreviated commands or alternate representations.
- Importing or loading a configuration.
- Scripts, macros, or auxiliary tools.
- Switching to another management interface.
- Actions creating users or modifying authentication methods.

Command allowlists must be tested per platform. Do not call it full control merely because a regex blocks certain keywords.

### 4.2. NETCONF

NETCONF describes configuration operations via RPCs and advertises capabilities. Candidate, confirmed commit, and rollback-on-error are capabilities that must be checked; do not assume every device has them all. [RFC 6241: NETCONF](https://www.rfc-editor.org/rfc/rfc6241.html).

A design point for the proxy is selecting execution flows based on real capabilities rather than running one identical sequence across all devices.

### 4.3. RESTCONF or configuration APIs

RESTCONF provides an HTTP interface for YANG data. ETag and If-Match mechanisms can reject updates when the resource version no longer matches. [RFC 8040: RESTCONF](https://www.rfc-editor.org/rfc/rfc8040.html).

Structured APIs aid payload and object checking, yet do not by themselves guarantee business correctness or multi-device rollback.

### 4.4. Web interfaces and vendor-proprietary APIs

Control depth depends on product and version. A proxy that only records web screens may not understand configuration diffs; a proprietary API may have commit semantics differing from standard protocols.

Inventories must record supported paths, restricted operations, and unverifiable portions.

## 5. Identity, credentials, and accountability

### 5.1. Use individual identities on ingress

Every person must log in with an accountable identity. Do not share one proxy account across an entire shift.

Requests, approvals, and session openings must be linked to that identity via protected records.

### 5.2. Identity options at the device

Models may include:

- Individual identities recognized by the device.
- Temporary identities provisioned per request.
- Scoped proxy service identities.
- Shared credentials managed by the proxy when better options are unavailable.

Evaluate supportability and risk; do not assume one model works for every device.

### 5.3. When the device sees only the proxy identity

Maintain the linkage chain:

~~~text
Individual → request → approval → proxy job
        → downstream session → actions → device outcome
~~~

A username inserted into a description or command comment is only correlation metadata if the user can edit it themselves. It does not replace authentication evidence.

### 5.4. Avoid disclosing credentials unnecessarily

When architecture supports it, the proxy uses credentials without returning values to the user. However, this does not automatically narrow privileges or prevent a session holder from causing impact.

Downstream credentials must be protected in memory, logs, temporary files, and diagnostic dumps. Once a value has been disclosed, have a plan to address reuse.

## 6. Device and management path inventory

A device profile for configuration management should contain:

| Field | Meaning |
|---|---|
| Stable identifier | Avoid acting on the wrong device with a similar name |
| Environment and owner | Distinguish lab, staging, production |
| Network role | Understand impact of configuration errors |
| Management paths | CLI, API, console, or other paths |
| Capabilities | Supported check, commit, and recovery methods |
| Downstream identity | Which principal executes changes |
| Target permissions | Permitted configuration and operation scope |
| Credential vault | Reference, not the secret value |
| Audit sources | Proxy, device, and related monitoring systems |
| Emergency path | How to reach the device when management network fails |
| Desired configuration | Management source and reconciliation mechanism |
| Persistence behavior | How to verify changes survive reboot per device |

Do not rely solely on IP address as an identifier. Addresses can be reused, translated via NAT, or point to another component after changes.

The proxy must verify remote peer identity per protocol mechanisms, such as managed host key trust or certificates. Skipping identity checks to make sessions open easily can hand credentials to the wrong target.

## 7. Approving the right change

### 7.1. Do not approve login access alone

Someone permitted to open a session is not automatically permitted to modify all configurations.

A plan must state:

- Target devices.
- Configuration scope to edit.
- Reviewed payload or command set.
- Baseline and preconditions.
- Device ordering.
- Execution window.
- Success checks and stop conditions.
- Recovery plan.
- Executor and verifier.

### 7.2. Approve what is actually executed

If a template renders into per-device configuration, approvers need to see the actual rendered output or machine-enforced constraints.

Do not approve a template and then allow arbitrary changes to input variables, targets, or template versions afterward.

Approval can be bound to a versioned immutable plan. Digests help verify content integrity when properly implemented, yet do not by themselves create authority or replace plan record protection.

### 7.3. Configurations containing secrets need separate review handling

Diffs may contain keys, community strings, credentials, or values encrypted in forms that still need protection.

Approvers typically need secret references or metadata, not necessarily raw values. If full configurations must be stored, apply appropriate access controls and encryption.

### 7.4. Ordering can also be security content

Rule ordering in ACLs or policies changes behavior. Do not normalize by sorting all lines and concluding two configurations are equivalent.

Comparison must understand the device's model or specific rules.

## 8. Pre-change checks

### 8.1. Verify the current baseline

Configuration may have changed since approval. Compare current state against the baseline used for planning.

If significant divergence exists, halt or re-plan per procedure. Do not blindly overwrite newer configurations just to apply an older approved change.

### 8.2. Detect changes outside the job

If pending configurations or workspaces are in use by others, the proxy should not automatically clear or merge them without determining ownership.

A shared candidate or staged config may hold changes outside the current request. Committing everything can inadvertently apply unapproved items.

### 8.3. Check management paths and dependencies

An ACL, route, or DNS change can break connectivity to:

- Proxy.
- Credential vault.
- Authentication sources.
- Audit systems.
- Verification targets.
- Recovery paths.

Plans must evaluate those dependencies first, not merely test device reachability at the start.

### 8.4. Verify real recovery capability

A configuration backup does not guarantee recovery if no path remains to push it back to the device.

Know who holds out-of-band access, which credentials work, and whether recovery steps have been tested on the corresponding platform.

## 9. Controlled change flow

A reference workflow:

1. Authenticate user or pipeline.
2. Check request, scope, and time window.
3. Verify device and remote peer identity.
4. Check baseline and capabilities.
5. Coordinate change lock to avoid conflicts.
6. Prepare configuration and validate content.
7. Apply using appropriate mechanism.
8. Reconcile response and device state.
9. Verify management paths, network, and related functions.
10. Complete confirmation and persistence when required by design.
11. Release management resources respecting ownership.
12. Close session, privileges, and evidence record.

Steps represent a decision model, not a universal command sequence for every vendor.

### 9.1. Procedural limits vs. technical limits

Writing "only edit management ACL" in a ticket is a procedural limit. A downstream principal blocked by the device from editing anything else is a technical limit.

Combine both when possible. If the device does not support narrow permissions, explicitly document remaining limits and increase observation and verification accordingly.

### 9.2. Block out-of-plan operations

A configuration-aware proxy can validate schemas, objects, and parameters. However, test paths that bypass expected parsers, such as imports, alternate APIs, or secondary interactive sessions.

Do not label a proxy "configuration-aware" merely because it logs user-submitted text.

## 10. Properly understanding candidate, confirmed commit, and rollback

### 10.1. Candidate is not automatically isolated

With NETCONF, candidate can be shared across sessions. Capabilities and configuration locks must be considered to avoid affecting others' changes.

Confirmed commit has a mechanism to revert if unconfirmed within a timeout; behavior also depends on sessions and persist options. `rollback-on-error` handles errors within a single edit per capability scope, and does not replace full service recovery procedures. [RFC 6241, sections 8.3–8.5](https://www.rfc-editor.org/rfc/rfc6241.html#section-8.3).

### 10.2. Do not confirm solely because the session stayed up

A change can keep the proxy connection alive while breaking user traffic or other management paths.

Confirmation criteria should rely on planned checks: right configuration, right reachability, and right network behavior. Do not use a single success response as comprehensive proof.

### 10.3. Rollback timers are state to manage

When using timed confirmation mechanisms, know:

- Which timeout is active.
- Which session or component may confirm.
- What happens if the proxy crashes.
- What happens if the device reboots.
- Who acts if sufficient evidence is not ready before the deadline.

Do not blindly extend or confirm to avoid rollback while state remains unclear.

### 10.4. Configuration rollback does not undo all consequences

Exposed traffic, incurred outages, or external system state may not self-heal when old configuration is restored.

An older configuration may also reintroduce previously fixed security issues. Recovery decisions must consider current context rather than aiming solely to revert to any prior state.

## 11. Concurrent changes and overwrite prevention

### 11.1. Two coordination layers

The proxy can coordinate by device or job. The device may have its own locks or version-conditional mechanisms.

A lock in the proxy's database does not force users outside the proxy to obey it. Conversely, a datastore lock does not solve multi-device orchestration.

### 11.2. Enforce conditions at write time

When conditional updates exist, include baseline or version in the target system's write decision. Reading first and writing unconditionally still leaves a window where state changes between steps.

When unavailable, use appropriate coordination and reconciliation while documenting remaining assurances.

### 11.3. Stale processes can continue after losing coordination

In an HA deployment, a slow worker may resume after the system reassigned the job to another worker. Relying solely on lease expiration can allow two writers at once.

Design must prevent execution from stale owners or detect and reconcile before proceeding. Implementation depends on proxy and device capabilities.

### 11.4. Do not clean up changes you do not own

Releasing locks, discarding candidate areas, or restoring baselines must check ownership and current state.

A late cleanup step can wipe out valid newer changes if it relies only on job name or an old snapshot.

## 12. Timeouts, retries, and proxy recovery

### 12.1. Timeout does not prove failure

The device may have received configuration while the reply was lost. If the proxy resends everything, it can cause duplicate changes, overwrites, or unintended impacts.

Job state should distinguish:

- Not yet sent.
- Sent, outcome unknown.
- Target acknowledged receipt.
- Configuration observed.
- Actual operation verified.
- Pending confirmation or recovery.
- Completed or open exceptions.

State names are internal examples.

### 12.2. A job ID does not create exactly-once execution at the device

A request ID supports correlation and proxy-side deduplication when implemented properly. It does not guarantee the device executes an operation only once.

Verify state-querying capabilities, outcome determination, and target operation semantics.

### 12.3. HA proxies must persist enough state to resume

Before a standby worker takes over, it must know which devices were modified, baselines, responses, confirmation conditions, and remaining timeouts.

Do not merely fail over a login session to a new node and assume all configuration state remains intact. Recovery handles or tokens, if used, must be protected as sensitive data.

### 12.4. Do not automatically re-commit without understanding state

If a device is awaiting confirmation, a wrong retry can forfeit rollback capability or apply extra changes.

The first step after an error is observation and reconciliation, not always rerunning from the beginning.

## 13. Multiple devices do not form a single transaction

Network changes often span multiple devices. Success on each device does not guarantee the entire system transitions atomically.

Plan:

- Application order.
- Dependencies.
- Canary group or initial test scope.
- Criteria to proceed to the next device.
- Behavior when one device fails.
- Transitional compatibility configurations.
- Partial recovery methods.
- Expected state after all steps.

### 13.1. Do not mark an entire batch successful from one response

Record status per device and per stage. If two devices changed and the third's outcome is unknown, reporting must reflect mixed state.

### 13.2. Ordered rollback must also be designed

Reverting every device simultaneously can cause further disruption. Understand how rolling back one device affects control paths or traffic to remaining devices.

Do not treat individual configuration backups as a network-wide recovery plan.

## 14. Example: changing an ACL for a management path

A team needs to change an ACL on two lab devices to permit only selected management sources. The change could impact the proxy's own path to the devices.

### 14.1. Illustrative plan

~~~yaml
change_id: NET-LAB-042
plan_version: 3
purpose: Restrict management access on two lab devices
targets:
  - device_id: router-lab-a
    baseline_ref: baseline-lab-a-17
    change_ref: rendered-change-a-3
  - device_id: switch-lab-b
    baseline_ref: baseline-lab-b-09
    change_ref: rendered-change-b-3
execution:
  order:
    - router-lab-a
    - switch-lab-b
  stop_on:
    - baseline_mismatch
    - unknown_apply_result
    - management_health_failure
verification:
  - confirm_expected_configuration
  - confirm_allowed_management_path
  - confirm_disallowed_path_is_blocked
  - confirm_relevant_service_health
recovery:
  path_ref: approved-lab-out-of-band-runbook
~~~

This is a plan model, not a device or PAM product format. References must point to versions protected against unauthorized modification.

### 14.2. Before execution

The proxy verifies both devices, baselines, and out-of-band paths. Approvers review the final rendered output and checks used.

If the router's pending configuration contains items outside the plan, halt to establish ownership; do not discard them just to look "clean."

### 14.3. Executing on the first device

Select the apply mechanism matching capabilities. If a supported and tested timed recovery mechanism exists, use it per plan.

Check not only the path from the proxy, but also other valid management paths and one path that must be blocked. Evaluate related network functions.

### 14.4. Lost response

If connectivity drops after sending the change, record unknown state. Use prepared observation or recovery paths to verify.

Do not mark failed and automatically resend; nor confirm the change merely because one monitor stayed green.

### 14.5. Completing the batch

Move to the second device only when criteria are met. After both, reconcile actual configuration, persistence per device, and service state.

Reporting should state per-device outcomes, verified parts, and open exceptions.

## 15. Pseudocode for an orchestrator

~~~text
apply_network_change(actor, request_id):
    request = load_protected_request(request_id)
    plan = load_approved_plan(request.plan_version)

    authorize(actor, plan.targets, plan.actions)
    verify_approval_and_window(request, plan)
    establish_job_ownership(request)

    for target in plan.execution_order:
        verify_job_still_authorized(request)
        verify_remote_device_identity(target)

        capability = inspect_supported_operations(target)
        observed = inspect_configuration_and_pending_changes(target)

        require_expected_baseline(observed, plan)
        require_no_unowned_changes(observed)
        acquire_supported_coordination(target)

        mode = choose_preapproved_apply_mode(capability, plan)
        result = apply_approved_payload(target, mode)

        if result.is_uncertain:
            record_needs_reconciliation(target)
            stop_expansion_to_next_target()
            reconcile_before_retry()
            return

        verify_configuration_and_network_behavior(target)

        if mode.requires_confirmation:
            require_confirmation_conditions(plan, target)
            confirm_using_correct_job_context(target)

        verify_required_persistence(target)
        release_only_owned_coordination(target)
        record_target_result_without_secrets(target)

    close_temporary_access(request)
    verify_final_state_and_evidence(request)
~~~

This is pseudocode, not a script to run on devices. Real systems must handle errors at every step, including failures to store evidence, close sessions, or release management resources.

A mid-workflow error must not erase information about what was already applied.

## 16. Audit and protecting sensitive configurations

### 16.1. Required evidence chain

| Group | Contents |
|---|---|
| Identity | Requester, approver, executor |
| Plan | Approved version, devices, payload, and baseline |
| Authorization | Downstream identity, time limits, and correlation ID |
| Session | Open/close endpoints and protocol |
| Operation | Requests, responses, stage-by-stage outcomes |
| State | Before/after configuration within storable scope |
| Verification | Results of management path and service checks |
| Recovery | Decisions, outcomes, and unresolved items |
| Closure | Privileges, credentials, sessions, and exceptions |

### 16.2. Transcripts are not always final configuration

A sent command does not prove the device accepted it. A successful response may also prove only one step of a workflow.

Combine proxy audit, device audit, and state observation. If the device only sees the proxy account, preserve linkage to individual identities in a trusted store.

### 16.3. Configurations can be confidential data

Copies, diffs, and transcripts can contain secrets, topology information, or protection configurations. Do not store all of them in a single log store readable by everyone.

It may be necessary to separate operational metadata from full artifacts that are separately encrypted and access-controlled. Sanitizing data in analytics does not retroactively protect previously stored raw copies.

### 16.4. Useful alerts

- Operations outside approved devices or scope.
- Baseline differing right before application.
- Direct sessions outside managed paths.
- Changes to AAA, audit, or the proxy itself.
- Apply outcome remaining unknown past deadline.
- Device awaiting confirmation without an active owner.
- Temporary privileges or credentials left unclosed.
- Actual configuration drifting from desired state.

Every alert needs an owner and handling steps, not merely another line on a dashboard.

## 17. Closing privileges and emergency paths

### 17.1. Closing a session does not revert configuration

Ending a CLI or API session does not mean just-changed configuration vanishes. Conversely, a timed confirmation mechanism may revert configuration under its own conditions.

Runbooks must reflect the true model rather than treating logout as a universal rollback.

### 17.2. Handling credentials and new session creation

When work concludes, block new issuance outside the window, close related sessions, and handle disclosed or policy-due credentials.

Revoking at the proxy does not prove a previously copied credential cannot still be used directly on the device. Check the target side and permitted management paths as well.

### 17.3. Out-of-band paths still belong to PAM

Console servers, local accounts, or emergency management paths need owners, credentials, approvals, and appropriate audit.

Do not let all controls depend on the very network path being changed. Yet do not turn backup paths into unmanaged access corridors either.

### 17.4. Do not close records while state remains unknown

If configuration, persistence state, sessions, or recovery remain unverified, the report must note those parts and the accountable person.

A batch may be technically partially complete; overall status must accurately reflect open items.

## 18. Testing proxy deployments

Tests should use lab devices or approved changes within a controlled scope.

| Test case | Result to prove |
|---|---|
| Unapproved user opens session | Receives no out-of-policy privileges |
| Wrong device selected | Denied or caught before action |
| Host key/certificate mismatch | Does not silently supply credentials |
| Payload changed after approval | Request re-evaluated |
| Baseline modified by another session | Does not blindly overwrite |
| Candidate contains work from another job | Not automatically committed or deleted |
| Connectivity lost after send | Triggers reconciliation before retry |
| Proxy fails over HA node | Resumes with verified ownership and state |
| Management path lost due to config | Recovery mechanism works per plan |
| Device lacks expected capability | Halts or uses approved alternative |
| Mid-batch device failure | Reports per-device status and handles partial state |
| User tries alternate path | Privileges and monitoring cover per design |
| Transcript contains fake sensitive data | Does not leak to unauthorized storage |
| Job expires | No unaddressed out-of-policy capabilities remain |

Do not test only "can connect through the proxy." Boundaries and failure recovery must also be proved.

## 19. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating the proxy as a tunnel sufficient for PAM | Content and privileges uncontrolled | Define capabilities per layer |
| Recording screen then granting full-privilege accounts | Evidence exists yet severe blast radius remains | Restrict privileges at proxy and target |
| Blocking only a few CLI strings | May miss contexts or alternate paths | Test per platform and model |
| Skipping device identity checks | May act on or hand credentials to wrong target | Manage remote peer trust |
| Approving templates without input control | Actual payload diverges from plan | Bind approval to rendered output or concrete constraints |
| Committing a workspace containing others' edits | Applies unapproved changes | Check ownership and coordination |
| Assuming every device supports confirmed commit | Recovery fails as planned | Verify capabilities and drill |
| Confirming merely because connection stayed alive | Misses data plane failures | Verify relevant network behavior |
| Retrying immediately on timeout | Duplicate writes or overwrites | Reconcile state first |
| Treating multiple devices as one transaction | Misreports mixed states | Manage per-part outcomes and recovery |
| Backups exist without a path to apply them | Cannot recover on connectivity loss | Test emergency paths |
| Logging all configs in broadly readable storage | Leaks secrets and topology | Classify and protect artifacts |
| Closing session and assuming privileges ended | Direct credentials may still work | Verify at target and issuance paths |

## 20. Practice

### Exercise 1: Evaluate proxy capabilities

A system opens SSH, retrieves passwords from a vault, and records transcripts. It does not parse configurations.

Identify what the system controls and what it does not control. Propose checks needed before using it for production firewall changes.

### Exercise 2: Design an ACL change plan

A change may impact the path from the proxy to the router.

Specify preconditions, configuration to approve, post-change checks, and recovery path. Explain why pinging from the proxy alone is insufficient to confirm the entire goal.

### Exercise 3: Handle a timeout

The proxy loses response immediately after sending configuration. The device may have applied it and may be awaiting confirmation.

Design job states, information to reconcile, and actions that must not be executed blindly. Describe handoff if the proxy fails over to another node.

### Exercise 4: Detect concurrent changes

A plan was approved against baseline A, but before execution, someone else created change B.

Describe how to detect it, preserve the other person's work, and decide re-approval. Distinguish proxy locks from device-side coordination mechanisms.

### Exercise 5: Report a partial batch

Two devices reached expected state, the third has an unknown outcome, and the fourth was not processed.

Write a status report with owners and next steps without labeling the whole batch uniformly succeeded or failed.

## 21. Key takeaways

A network configuration proxy is valuable when it connects identity, privileges, change plans, and execution evidence. Forwarding traffic or saving transcripts alone is not enough to keep configurations within scope.

A complete PAM design verifies devices, capabilities, baselines, and ownership, then confirms both configuration and network behavior. Timeouts, concurrent changes, and management path loss must have clear states and recovery plans before the system is used for critical changes.
