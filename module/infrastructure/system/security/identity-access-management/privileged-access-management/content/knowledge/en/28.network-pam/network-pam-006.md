# Command allowlist

## 1. What problem does a command allowlist solve?

A command allowlist is a list of administrative operations permitted within a defined scope. In Network PAM, it is commonly used to limit the commands a user or automation system can run on routers, switches, firewalls, and other network components.

An account allowed to log into a device does not necessarily need permission to change configuration, open an OS shell, transfer files, or pivot to another device.

For example, network operations staff need to view the status of two uplink ports. That need can be satisfied with a parameter-restricted set of observation operations rather than granting full device administrative privileges.

A good allowlist must answer:

- Who may perform the operation?
- On which devices and environments?
- In which CLI mode or context?
- Which commands, subcommands, and parameters are permitted?
- Are there limits on returned data or operational impact?
- Is enforcement at the device, AAA, or proxy?
- When policy fails or AAA is unavailable, what is the behavior?
- How is activity traced and how are privileges terminated?

The objective is to permit the exact work required, not merely write an expression matching a few text strings.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish command authorization from login and logging.
2. Design allowlists by operation, parameter, device, and context.
3. Identify risks from wildcards, abbreviations, and alternate management paths.
4. Verify rejection behavior, AAA failures, caching, and privilege revocation.
5. Manage versioned policies and evidence under PAM workflows.

## 2. Login, command authorization, and accounting are different tasks

### 2.1. Authentication

Authentication establishes identity upon access. It may involve individual authentication, MFA at the appropriate access layer, or workload mechanisms.

A successful login does not prove the user is permitted to run every command in the CLI.

### 2.2. Authorization

Authorization decides whether a specific request is permitted.

Some designs assign a privilege tier for the whole session; others evaluate each command. Know the real model, because a role granted at login may not recheck grant status at each operation.

TACACS+ separates authentication, authorization, and accounting functions; protocol documentation also describes authorization per session or per command. [RFC 8907 — TACACS+](https://www.rfc-editor.org/rfc/rfc8907.html).

### 2.3. Accounting

Accounting records events supported and configured by the system, such as command requests, timestamps, or related status.

Logging does not by itself block out-of-scope commands. Conversely, a command blocked by proxy policy before reaching the device may not generate the same event at the device.

Combine evidence sources rather than assuming one source holds the entire chain.

### 2.4. Command authorization is not a network firewall rule

A network ACL controls connection paths. It does not understand what operations an SSH-authenticated user is running inside the CLI.

Command allowlists and network controls complement each other: one layer restricts access paths, while the other restricts work along that path.

## 3. Identifying control enforcement points

```mermaid
flowchart LR
    U["User or workload"] --> P["PAM broker or proxy"]
    P --> D["Network device"]
    D --> A["AAA and policy source"]
    P --> L["Session evidence"]
    D --> L
    A --> L
```

The diagram is a generalized architecture. Some systems use only a subset of these components.

### 3.1. Enforcement at the device

The device uses roles, login classes, privilege levels, or authorization mechanisms to evaluate operations.

The boundary advantage is that decisions sit close to where commands execute. However, effectiveness depends on device type, version, mode, access channel, and exact configuration.

A policy existing in AAA that is not applied to the right management path does not yet establish full control.

### 3.2. Enforcement at the proxy

A proxy can hold credentials, inspect requests, and restrict forwarded operations.

Identify which model the proxy uses to understand commands. A filter looking only at input strings or screen contents may not fully understand the mode, parameters, or syntax executed by the device.

If users hold sufficiently strong credentials and connect directly to the device over another path, an optional proxy policy does not control that path.

### 3.3. Combining multiple layers

Both proxy and device-side authorization can be used together.

However, define what happens when two layers hold different policy versions: which layer blocks, which decision appears in logs, and how configuration drift is detected.

Do not use multiple layers as an excuse to skip verifying each layer.

### 3.4. The decision point must have sufficient context

A request should be evaluated with:

- Verified identity.
- Stable target device.
- Compatible software type and version.
- Access path.
- CLI mode or configuration context.
- Command and parameter ordering.
- Grant and duration.
- Active policy version.

If required context cannot be determined, do not guess a low-risk context and permit it.

## 4. From business request to granted operations

### 4.1. Start from the work

A request to "allow using `show`" is too broad for a task such as:

> View status and error counters for two specified uplink ports on a group of devices during on-call incident triage.

Identify which data suffices for the work and which data does not need to be exposed.

### 4.2. Classify by impact

| Operation group | Function examples | Points to inspect |
|---|---|---|
| State observation | View an interface or adjacency | Exact target, data, and detail level |
| Active diagnostics | Connectivity tests | Target, source, VRF, count, and load |
| Configuration changes | Modify approved parameters | Diff scope and before–after state |
| Operational impact | Reset, clear, or state toggle | Disruption and cascading effects |
| File or shell access | Read, write, run other tools | Paths to operating system and data |
| Security administration | Edit AAA, users, policy, or logging | Privilege expansion and activity hiding |

A read-only-sounding command name does not prove its output is non-sensitive. A broad diagnostic function may gather more information than the task requires.

### 4.3. Restrict both objects and parameters

An interface viewing operation may require limiting the port set. A connectivity check may require limiting destinations and load parameters.

Do not grant wildcards for all parameters merely because the command name is on a safe list.

### 4.4. Separate observation and maintenance

An observation role should not automatically have permission to switch to configuration or perform maintenance.

If incident resolution requires a state-changing operation, issue a separate grant with appropriate scope, approver, and time limit.

## 5. Structured policy model

The following example describes internal authorization intent. It is not a configuration to load directly into a router, TACACS+ server, or PAM product.

```yaml
policy_reference: NETWORK-OBSERVE-DEMO-12
policy_version: "4"

subjects:
  approved_group_references:
    - network-observers-demo

targets:
  device_group_reference: edge-devices-demo
  software_profile_reference: approved-cli-profile-demo
  access_path_reference: managed-pam-cli

default_decision: DENY

rules:
  - action_reference: interface.read-state
    cli_mode_reference: operational
    parameters:
      interface_reference:
        type: enumeration
        allowed_values:
          - uplink-demo-1
          - uplink-demo-2
      detail_level:
        type: enumeration
        allowed_values:
          - summary

conditions:
  active_grant_required: true
  target_match_required: true
  verified_command_mapping_required: true

evidence:
  decision_record_required: true
  execution_correlation_required: true
```

### 5.1. Separate intent from device syntax

The `interface.read-state` action must map to real commands per platform.

One action may have different syntax across two network operating systems. Manage mappings and test separately rather than swapping command names via rough string patterns and calling them equivalent.

### 5.2. Each rule must be self-contained in scope

Know what the rule permits:

- Which mode.
- Which devices.
- Which objects.
- Which detail level.
- Which syntax variants.
- Which optional flags.

If a rule does not define an option that can broaden impact, do not treat that option as implicitly permitted.

### 5.3. Default deny must be genuinely implemented

The `default_decision` field in the example only states intent.

The enforcement system must deny when no matching allow rule exists and explicitly handle unrecognized requests.

Do not call a policy an allowlist if unmatched commands fall through to a broad default privilege.

## 6. Match the whole operation rather than prefixes

### 6.1. The prefix problem

A check for "string starts with `show`" fails to distinguish:

- Which object is viewed.
- Whether output contains configuration or sensitive data.
- What effects syntax extensions have.
- Whether additional operations are recognized by the parser on the same input.
- Which mode and context the command belongs to.

Do not use the first word of a command as the entire decision.

### 6.2. Regex can help but needs exact semantics

Suppose a custom lab grammar has only the form:

```text
inspect interface uplink-demo-1
inspect interface uplink-demo-2
```

These are hypothetical commands to explain the model, not vendor syntax.

An illustrative expression could be:

```text
^inspect interface (uplink-demo-1|uplink-demo-2)$
```

Even in this simple example, verify whether the regex engine performs a full match or substring search, how line endings are handled, and how multiline inputs behave.

Do not treat the presence of `^` and `$` as proof that every case is handled across every engine.

### 6.3. Do not normalize in ways that alter meaning

A normalizer should not arbitrarily:

- Lowercase all parameters.
- Strip brackets or quotes.
- Collapse multiple lines into one.
- Drop characters that the device actually interprets.
- Trim leading or trailing parts assumed "unimportant."

Object names and values may be case-sensitive or quote-dependent. Preserve semantics per the target parser.

### 6.4. Syntax variants must be verified

Devices may support abbreviations, completion, aliases, or alternative forms.

Verify which form the enforcement point sends or evaluates: raw input, expanded command names, or separate argument fields.

Do not assume the filter and the device parser see the exact same string.

### 6.5. Parameter order can matter

TACACS+ defines `cmd` and `cmd-arg` for commands and arguments; multiple `cmd-arg` entries are ordered. Thus, evaluating only the command name while ignoring arguments or ordering may fail to reflect the real request. [RFC 8907 — Authorization Arguments](https://www.rfc-editor.org/rfc/rfc8907.html).

During integration, inspect what the specific device actually sends rather than reading only server policy templates.

## 7. CLI modes and configuration contexts

### 7.1. The same keyword can mean different things

A network operating system may have operational mode, configuration mode, and contexts by interface, routing instance, or other objects.

A command allowed in one context is not automatically allowed in another.

If a proxy infers mode solely from prompt characters, evaluate how reliable that detection is. An observed prompt is not always authoritative state data.

### 7.2. Switching modes is also a privilege

For an observation-only role, check the ability to enter configuration, escalate privilege, open a shell, or invoke another management mechanism.

Do not block only known modification commands while still allowing a transition into an environment with broader capabilities.

### 7.3. Candidate configuration and commit

On platforms with candidate configuration or similar mechanisms, permission to edit an object and permission to commit must be analyzed together.

Identify which changes a commit will apply, including changes outside the current job.

Being permitted to type a `commit` command does not prove the final content holds only the approved diff.

### 7.4. Do not copy defaults across device families

For example, Cisco Catalyst 1300 documentation describes specific conditions for including configuration commands in authorization. This illustrates why you must verify actual configuration coverage rather than assuming it from enabling one form of command authorization. [Cisco — Catalyst 1300 AAA Commands](https://www.cisco.com/c/en/us/td/docs/switches/campus-lan-switches-access/Catalyst-1200-and-1300-Switches/cli/C1300-cli/aaa_commands.html).

Syntax and defaults in this example must not be applied as a universal rule across all Cisco devices or other vendors.

## 8. Output data and side effects

### 8.1. Observation commands can expose data

Output may contain:

- Authentication configuration or secret references.
- Management addresses and network topology.
- Session, user, or connection information.
- Firewall or routing policies.
- Customer-related diagnostic data.

Classify outputs and restrict according to need. Permitting a command to run does not make its output broadly shareable.

### 8.2. Detail or export options require separate review

A detailed or comprehensive variant may return far more data than a summary variant.

Mechanisms to save, download, or redirect output to another destination must be treated as separate data capabilities under platform-supported syntax.

Do not assume every operator or special character behaves like a Unix shell. Verify the device's real grammar.

### 8.3. Active diagnostic commands generate traffic

Connectivity testing functions can emit traffic. Restrict appropriate parameters such as target, source, network context, count, and size to the job.

An allowlist permitting any destination and any load level can exceed normal observation needs.

### 8.4. Some minor operations still mutate state

Clearing counters, resetting sessions, or similar actions can affect investigations or services depending on type.

Classify by real impact rather than treating all diagnostic commands as read-only.

## 9. Behavior on deny, error, or AAA loss

### 9.1. DENY differs from ERROR

A deny decision means policy evaluated the request and refused it.

An error or timeout means no valid decision arrived along the expected path.

The two cases must not be collapsed into "AAA failed" and automatically switched to a broad local privilege.

### 9.2. Know actual method lists and fallbacks

Cisco IOS documentation describes authorization method lists distinguishing no response from an authorization source returning denial. Methods like `if-authenticated` or `none` are also not equivalent to a per-command allowlist. [Cisco — Configuring Authorization](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_aaa/configuration/15-mt/sec-usr-aaa-15-mt-book/configuring_authorization.html).

In operations, verify the exact product and version; do not take a fallback snippet from another family and apply it to active devices.

### 9.3. Failure policy must be defined beforehand

A design for an observation role may require denying commands if grants or policies cannot be verified.

Emergency work requires a dedicated break-glass path with clear identity, scope, alerts, and post-incident review.

Do not turn central AAA unavailability into standing admin privileges for all logged-in sessions.

### 9.4. Caches require a lifecycle

If the device or proxy caches privileges, know:

- What data the cache holds.
- How long it lasts.
- When new policy takes effect.
- How revocation affects active sessions.
- Which mechanisms can invalidate the cache.
- How to detect a device still using stale policy.

Do not promise instant revocation if the real architecture has a caching window.

### 9.5. Verify failure modes in a lab

Test separately:

- Valid allow decision.
- Valid deny decision.
- Server unresponsive.
- Interrupted connection.
- Missing or mismatched policy version.
- Device unsupported attribute.
- Warm cache and expired cache.

Do not induce AAA outages in production just to test without an operational plan and proper recovery path.

## 10. Management paths outside the CLI

### 10.1. APIs are not automatically bound by CLI regexes

Devices may have NETCONF, RESTCONF, proprietary APIs, web interfaces, or other management protocols.

A CLI allowlist does not prove these paths share the same limits.

NACM is an access control model for protocol-based network operations and data, built on different concepts from CLI string matching. Map each management path to its real mechanism. [RFC 8341 — Network Configuration Access Control Model](https://www.rfc-editor.org/rfc/rfc8341.html).

### 10.2. Local accounts and console

Local users, console, or out-of-band ports may follow different policies than normal SSH paths.

Inventory who holds credentials, scope, and usage procedures. Emergency accounts must be governed as a separate privileged path, not ownerless exceptions.

### 10.3. Shells, scripts, and automated tasks

If a command allows running scripts, invoking other tools, or changing automated jobs, evaluate the capabilities opened by that path.

Restricting only the launch command is insufficient if script content or load sources remain arbitrarily controlled by the user.

### 10.4. Controllers or orchestrators

Someone may not connect directly to the device yet have rights to edit templates or pipelines executing under a strong account.

Therefore, anyone editing automation code, parameters, and execution identities is also on the management path requiring PAM control.

## 11. Comparing with vendor models

### 11.1. Junos login class

Junos provides login classes, permission flags, and allow/deny mechanisms for commands or configuration hierarchies.

Documentation also distinguishes statement types with different search and matching behavior. Do not copy regexes directly across types and assume identical results. [Juniper — Defining Login Classes](https://www.juniper.net/documentation/us/en/software/junos/cli-reference/topics/ref/statement/class-edit-system-login.html).

### 11.2. Combination rules must match exact configuration

Read how base permissions, allow, deny, exact match, and regex combine on the active version.

Do not apply a blanket "deny always wins" or "allow always narrows" rule across every platform and statement type.

### 11.3. Supported commands change across software versions

A new release can add subcommands, aliases, or options.

If a policy uses wildcards, new capabilities may fall into unintended match ranges. Regression-test upon software upgrades or command mapping changes.

### 11.4. No single configuration fits every device

Examples in this lesson are design models, not directly applicable AAA command sets.

Before changing management configuration, prepare a baseline, impact scope, recovery path, and verification on representative devices.

## 12. JIT workflow for an observation task

### 12.1. Illustrative grant contract

```yaml
grant_reference: NETWORK-GRANT-DEMO-208

actor_reference: engineer-demo-lan

target:
  device_group_reference: edge-devices-demo
  allowed_device_references:
    - edge-device-demo-a

task:
  reference: inspect-uplink-errors
  incident_reference: INCIDENT-DEMO-319
  action_profile_reference: NETWORK-OBSERVE-DEMO-12
  policy_version: "4"

parameters:
  allowed_interface_references:
    - uplink-demo-1
    - uplink-demo-2
  allowed_detail_level: summary

validity:
  not_before: "2030-09-10T02:00:00Z"
  expires_at: "2030-09-10T02:20:00Z"

approval:
  decision_reference: APPROVAL-DEMO-81
  owner_reference: network-operations-lead
```

This is governance data, not a device resource that enforces expiration on its own.

### 12.2. Required checks before each decision

An illustrative logic model:

```text
function authorizeCommand(authenticatedSession, deviceContext, rawRequest):
    actor = trustedIdentity(authenticatedSession)
    grant = loadGrantFromTrustedSource(authenticatedSession.grantReference)

    require grant.isActiveAt(trustedNow())
    require grant.actorReference == actor.reference
    require grant.allowsDevice(deviceContext.stableReference)
    require grant.allowsAccessPath(authenticatedSession.accessPath)

    mapping = loadApprovedMapping(
        deviceContext.platform,
        deviceContext.softwareProfile,
        grant.policyVersion
    )

    parsed = mapping.parseCompleteRequest(rawRequest, deviceContext.mode)

    if parsed.isUnknown or parsed.isAmbiguous:
        return DENY

    require grant.allowsAction(parsed.action)
    require grant.allowsAllParameters(parsed.parameters)
    require contextPolicy.allows(actor, deviceContext, parsed)

    recordAuthorizationDecision(
        actor,
        grant.reference,
        deviceContext,
        parsed,
        ALLOW
    )

    return ALLOW
```

Functions only describe controls to implement. They do not guarantee an arbitrary proxy can accurately parse every CLI.

### 12.3. Evaluation and execution must bind to the same request

Once approved, device, mode, or parameters must not change while reusing the old decision.

The system must ensure the exact evaluated operation is what reaches execution.

If confirmation prompts alter or complete impact, manage that state properly rather than auto-answering every prompt with a fixed template.

### 12.4. When requirements exceed the allowlist

A blocked command may indicate the job needs another capability. Document the operation, target, and reason, then go through appropriate approval workflows.

Do not switch to a shared admin account or add wildcards merely to finish the task quickly.

## 13. Audit: allow decision differs from execution outcome

### 13.1. Evidence chain

Link:

1. Authenticated actor.
2. Grant and approval.
3. Device and session.
4. Policy and version.
5. Evaluated operation.
6. Allow or deny decision.
7. Device receipt and execution per available evidence.
8. Read-back results if changes occurred.
9. Privilege termination.

An `ALLOW` decision does not prove the command ran. An accounting record must also be interpreted by event type and product capability.

### 13.2. Illustrative normalized record

```yaml
event_reference: COMMAND-EVENT-DEMO-701
event_type: command-authorization

actor:
  original_principal_reference: engineer-demo-lan
  device_account_reference: network-session-account-demo

context:
  device_reference: edge-device-demo-a
  software_profile_reference: approved-cli-profile-demo
  mode_reference: operational
  session_reference: SESSION-DEMO-109

authorization:
  grant_reference: NETWORK-GRANT-DEMO-208
  policy_reference: NETWORK-OBSERVE-DEMO-12
  policy_version: "4"
  action_reference: interface.read-state
  parameter_reference: approved-interface-parameter-record-demo
  decision: ALLOW

execution:
  state: not-yet-confirmed
  correlation_reference: EXECUTION-DEMO-104
```

If the actor is linked from the broker rather than directly verified by the device, preserve the source and confidence of the join.

### 13.3. Protecting command content and output

Commands can contain sensitive values; outputs can also contain configurations or restricted data.

Specify protection of raw and operational copies, read rights, retention duration, and handling of secret values.

Do not strip all necessary evidence merely to avoid sensitive data, yet do not write passwords, tokens, or confidential configs into widely shared reports.

### 13.4. Accounting is not a full screen recording

Depending on the product, accounting may log command metadata and events without storing full output.

Session recording can supplement it, yet does not prove all API or automation channels are covered.

Know which source records what and what goes unobserved.

## 14. Policy lifecycle and policy admin privileges

### 14.1. Policy is privilege-affecting code

Manage versioning, review, and testing for:

- Allow rules.
- Command mappings.
- Regexes.
- Rule order and combination logic.
- Device scope.
- Attributes received from AAA.
- Error and fallback behavior.

A single character change in a regex can widen scope far beyond the change description.

### 14.2. Separate allowlist users from allowlist editors

If a restricted user can edit policies or granted groups, boundaries are easily bypassed through the administrative path.

Inventory repositories, pipelines, AAA servers, and device admin accounts as related privileged paths.

### 14.3. Roll out to representative groups

Test across actual in-scope platforms, versions, and modes.

Do not conclude "tested on switch" if the environment also has routers, firewalls, or software lines with different parsers and authorization.

### 14.4. Read back and detect drift

After deployment, verify actual policy or mapping at enforcement points.

A correct change on a central server does not prove every device received it, holds no stale cache, or lacks local configuration widening privileges.

### 14.5. Rollback must preserve other valid changes

If policy must be reverted, identify the exact revision and scope.

Do not pull a full old snapshot and overwrite other approved changes without reconciliation. Keep desired state and authoritative config sources clear.

## 15. Verifying allowlists in a lab

### 15.1. Test permitted paths

Use real principals or accurately verified simulations, representative devices, and scoped grants.

Test all legitimate operations the job requires, not only the first command.

### 15.2. Test prohibited paths

Choose valid device operations outside grant scope to prove policy denies them.

A syntactically invalid string rejected by the CLI does not prove the allowlist properly blocked the privilege.

### 15.3. Test parser and parameters

Include variants supported by the platform:

- Whitespace and quoting.
- Abbreviations or expanded command names.
- Reordered parameters if allowed.
- Detail-level options.
- Other network contexts or objects.
- Multi-line inputs or command batches when supported by the protocol.
- Relevant syntax extensions.

No dangerous production actions are needed. Use lab resources and low-impact functions.

### 15.4. Representative matrix

| Case | Expectation | Required evidence |
|---|---|---|
| Right action, port, and device | Allow | Decision with matching outcome |
| Right action but unlisted port | Deny | Parameter scope rule effective |
| Right port but unapproved detail level | Deny or per defined policy | No implicit expansion |
| Right command on wrong device | Deny | Grant target binding |
| Switching to out-of-task mode | Creates no new privilege | State and decision |
| Modification command under observer role | Deny | Correct authorization reason |
| Parser cannot understand request | Deny per design | Not forwarded blindly |
| AAA returns DENY | Preserve denial | No fallback to broad privilege |
| AAA unresponsive | Approved failure policy | Not confused with DENY |
| Stale cached policy | Detected or handled per design | Actual version and delay |
| APIs outside CLI | Separately controlled or blocked | Accurate access path inventory |
| Grant expiration | No privilege continuation past window per stated mechanism | Tested at enforcement point |

### 15.5. Evaluate coverage

Reports must state platforms, versions, channels, modes, principals, and untested cases.

Do not use a blanket PASS result to hide unverified paths.

## 16. Terminating grants and admin sessions

### 16.1. Expiration does not have identical effect everywhere

Identify what stops when a grant expires:

- Ability to open new sessions.
- Ability to request credentials.
- Permission to run subsequent commands.
- Existing CLI connections.
- Authorization caches.
- Already-created background tasks.
- Other generated credentials or privileges.

If a device only assigns roles at login, an appropriate mechanism is required to handle active sessions per requirement.

### 16.2. Do not treat closing the proxy as complete containment

If a credential can be used directly outside the proxy, address that path.

Credential rotation must also be tested against existing sessions and the account type in use; do not assume every device immediately drops authenticated connections.

### 16.3. Configuration changes persist after sessions

Ending privileges does not revert committed configuration or created jobs.

Reconcile diffs, candidates, jobs, or related changes against approved content. If recovery is needed, act according to actual scope and state.

### 16.4. Break-glass must have closure

An emergency account requires usage evidence, an accountable owner, and a plan to return operations to the standard management path.

Do not allow temporary fallback to become an unmonitored standing path with full privileges.

## 17. Scenario: NOC team inspecting uplink errors

The NOC team is tasked with viewing the status of two uplinks on an edge device for 20 minutes.

Initial design:

- Users authenticate through a central system.
- The proxy allows every line starting with an observation command prefix.
- No validation on interface parameters or detail levels.
- Devices hold local accounts with broad privileges.
- When AAA does not respond, an untested fallback is used.
- Management APIs were not inventoried.
- Reports record only successful logins.

### 17.1. Shortcomings

Login does not control operations. Prefixes do not restrict objects, data, and options.

Local accounts and APIs may act as alternate paths bypassing the proxy. Unclear fallback leaves AAA-loss behavior without evidence.

Login logs do not reveal which commands ran or on which ports.

### 17.2. Task-based design

Specify the observation action, two ports, device, detail level, and duration.

CLI mappings are tested on exact software. API and local paths are controlled under the same objective, with break-glass separated.

Each decision links actor, grant, policy, and parameters; execution outcomes are reconciled across available log sources.

### 17.3. Out-of-scope change need

During inspection, NOC realizes a state-changing operation is required.

The observation role does not automatically unlock that privilege. Submit a separate maintenance request specifying port, impact, timing, and verification plan.

Do not edit the entire group's shared allowlist just to handle a single case.

## 18. Detecting anomalous usage

Monitor for:

- Many out-of-allowlist requests in one session.
- Selecting devices or interfaces outside the task.
- Attempts to switch modes, open shells, or use alternate execution paths.
- API or local account usage mismatching workflows.
- Increasing detail levels or exporting data beyond need.
- Modifying policy, AAA, or logging during an observation session.
- Devices continuously relying on cache or fallback.
- Activity after revocation by actual event time.
- Policy version mismatching the approved version.

A blocked request may be an operator mistake or an unmodeled need. Correlate context rather than treating every deny as an intrusion.

Conversely, a series of successful operations still needs review if it traversed a path absent from the baseline.

## 19. Analysis exercise

A company uses command allowlists for operations accounts. The deployment team claims the system achieved JEA because:

- MFA exists at the PAM portal.
- Policy allows a broad CLI prefix.
- Users cannot edit policy in the UI.
- Device accounts can invoke a script execution mechanism.
- The same credentials are usable via management APIs.
- When AAA times out, devices can fall back to another source's privileges.
- Expiration only prevents opening new sessions.
- Users can still modify the repository of the pipeline deploying allowlists.

Analyze:

1. What portion does MFA control?
2. Why do prefixes fail to adequately describe privileges?
3. Which management paths can bypass JEA scope?
4. Does lacking UI policy edit access equate to separation of duties?
5. What must be tested when AAA denies vs. does not respond?
6. How do you confirm privileges ended in an active session?

### Analysis guidance

MFA is an authentication control, not per-operation authorization.

Policy must understand commands, parameters, contexts, and targets. Script execution capabilities and separate APIs must be inventoried and constrained via each path's mechanisms.

Anyone able to edit the deployment repository can still affect allowlists. Separation of duties must cover configuration sources and pipelines, not just the management UI.

DENY and timeout must be tested separately, with evidence of actual method lists, fallbacks, and caches.

If expiration only prevents new sessions, a mechanism is needed to address privileges inside existing sessions per requirement. Tasks and created changes must also be reconciled rather than merely closing status in PAM.

## 20. Key takeaways

A command allowlist constrains administrative work via a set of operations with clear scope, parameters, and context.

Authentication, command authorization, and accounting are distinct controls. A logged login session does not prove commands are restricted.

Verify parsers, wildcards, modes, parameters, AAA failures, fallbacks, caches, and non-CLI management paths on exact platforms.

In PAM, JEA is meaningful only when limits are enforced across every in-scope path; JIT is complete only when privilege and session lifecycles are verified against real mechanisms.
