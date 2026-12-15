# Detecting PAM bypass attempts

## 1. What is a PAM bypass attempt?

In privileged access management, a **PAM bypass attempt** is an effort to use administrative privileges outside the mandatory controls of an approved PAM model. Those controls can include strong authentication, request approval, time-bounded grants, vault credential checkout, broker traversal, session recording, or target-side action limits.

The key question is **which controls are actually mandatory for a given access path**. Not every administrative connection outside a jump host is a bypass. A workload using short-lived credentials under machine-to-machine policy can be completely valid; conversely, an admin who already opened a PAM session might still use another account to act outside that session.

Example: policy on server `db-prod-07` requires every interactive admin session to be brokered by PAM, bound to an active request, and recorded. Someone attempting to log in directly with a local admin account from a personal workstation creates a signal worth investigating. If the target blocks the connection, it may be a prevented attempt. If the target accepts the privileged login, risk and priority rise—though exceptions and evidence reliability must still be checked before concluding.

This lesson focuses on designing detections, collecting evidence, and triaging alerts. The goal is answering four questions:

1. Which human or workload is using what privileges on which resource?
2. Were that access path and privilege permitted by policy at occurrence time?
3. What evidence do PAM, OS, network, and control plane provide?
4. Is this a blocked attempt, a successful policy-violating access, a valid exception, or a visibility gap?

## 2. Defining PAM boundaries before writing rules

### 2.1. Turning governance requirements into verifiable conditions

Saying "all access must go through PAM" is too vague to build detections. For each resource group, determine which access types fall in scope and what evidence proves compliance.

| Policy component | Question to answer | Condition example |
|---|---|---|
| Resource | Which targets are in scope? | Production servers with stable asset identifiers |
| Principal | Human user, service account, or workload? | Interactive admins use individual identities |
| Privilege type | Which rights count as privileged? | Admin logins, elevation, role edits, credential reads |
| Access path | Is a broker, gateway, or endpoint control mandatory? | Interactive SSH sessions must originate from an authorized broker |
| Privilege grant | For what duration and to whom are rights granted? | JIT for a specific account and target set |
| Approval | What conditions establish valid usage rights? | Request approved and not revoked |
| Visibility | Which events must be recorded? | Target logs sessions; broker emits start and end events |
| Exceptions | When may an alternate path be taken? | Break-glass with accountable owner, expiration, and post-event review |

A policy might mandate vaulting and JIT without mandating a session proxy for APIs. In that case, lacking a proxy session is not automatically a bypass. Conversely, someone checking out a password does not legitimize a direct connection if policy still requires the broker.

### 2.2. Distinguishing control layers

These layers relate to one another without replacing one another:

- **Credential management:** who can retrieve or use passwords, keys, or tokens and for how long.
- **Privilege management:** who can activate roles or elevate, with what scope and lifetime.
- **Access-path management:** whether connections must traverse an approved control point.
- **Session and command management:** which sessions are observed, recorded, or command-restricted.
- **Exception governance:** when emergency paths are allowed, how they alert, and how they reconcile afterward.

A session using valid credentials over the wrong path can still violate policy. A session traversing the broker using revoked privileges also warrants investigation. Detections should specify the affected control layer rather than applying one generic "bypass" label to every PAM failure.

## 3. Common indicator groups

### 3.1. Direct administrative access to protected resources

A typical indicator is a privileged login on a target whose policy mandates a broker, while the observed connection path sits outside permitted paths.

Combine at least three facts: the resource is in policy scope, an actual target session or connection occurred, and path info is reliable enough. A single IP address often falls short because NAT, gateways, proxies, or regional brokers alter visible addresses.

A firewall-blocked connection only proves traffic reached a blocked path. It does not prove the sender held admin credentials or intentionally evaded PAM. Alerts should reflect exact evidence strength—such as "attempted access to admin port via unapproved path"—rather than claiming a privileged session occurred.

### 3.2. Using credentials outside expected issuance relationships

A vault-managed credential can appear in activity misaligned with the recipient, resource, time, or allowed usage mode. Notable cases include:

- An account checked out yet logging in from a source not belonging to the receiving person or workload.
- A credential continuing to spawn new sessions past its policy-allowed window.
- A shared account used concurrently across targets outside issuance scope.
- An account meant solely for broker use appearing in direct interactive sessions.

Never log passwords, private keys, or bearer tokens to prove usage. Use credential object IDs, credential versions if provided, audit IDs, and issuance bindings. For shared accounts, matching account names alone cannot attribute to one human; additional linking evidence is needed.

### 3.3. Continuing or expanding privileges beyond JIT/JEA scope

JIT limits grant duration; JEA limits needed admin capabilities. Related signals include elevation requests on targets outside approved scope, using roles other than the granted one, or opening new sessions after expiration or revocation.

Distinguish **window allowed to open a session** from **duration an open session may persist**. JIT expiration does not automatically mean every existing session must close immediately; that depends on design and policy. Rules must check the right timer rather than applying one timestamp to every decision.

### 3.4. Interfering with enforcement or recording components

Changes like stopping session-recording services, altering audit policies, disabling endpoint controls, changing gateway configs, or removing elevation limits can signal bypass preparation.

A configuration change event alone is insufficient to conclude malice. Check executor, approved change, scope, maintenance window, post-change state, and subsequent privileged activity. A chain of "disable control → login via unapproved path → sensitive operation" carries far more investigative value than isolated events.

Log loss does not necessarily mean tampering. Lost connectivity, collector bugs, schema shifts, or backed-up queues look similar. Control-modification events and unhealthy log-source events must be classified separately.

### 3.5. Altering privileges or identities to leave PAM scope

Someone may create another admin account, add an SSH key, add an app credential, or edit privileged group membership. These changes warrant detection, yet become bypass-related evidence only when tied to policy and subsequent usage.

Example: a new admin account is not onboarded to PAM, then logs directly into a broker-required resource. This chain exposes a control gap more clearly than detecting the new account alone.

Do not limit detection to OS logins. Cloud consoles, management APIs, database control planes, container platforms, and remote admin tools are all privileged surfaces. Each surface requires its own authorization model and telemetry.

## 4. Data sources and evidence quality

### 4.1. Sources to correlate

| Source | Useful evidence | Limitations to know |
|---|---|---|
| PAM/vault | Requests, approvals, checkouts, grants, revocations, broker sessions | Does not necessarily see non-PAM connections |
| Managed target | Logins, auth outcomes, elevations, account changes | Account names can be shared; IPs may be gateways |
| Identity provider | Stable identities, authentications, token issuance, role activity | Issued tokens do not prove all subsequent uses are valid |
| Firewall/flow/gateway | Connection path, source, target, protocol, allow/deny decision | Does not prove user identity or session privileges |
| EDR/endpoint audit | Processes, user sessions, service and policy edits | Coverage and tamper resistance vary across targets |
| Cloud or platform audit | Principals, roles, resources, admin actions, outcomes | Can lag and involve multi-role delegation chains |
| Asset inventory/policy | PAM scope, owner, criticality, exceptions, policy version | Wrong inventory breaks rule applicability |
| Change/incident system | Maintenance, break-glass, accountable person, timeframe | An existing ticket ID does not mean an action was allowed |

Not every rule needs every source, yet every conclusion must name which sources support it. Concluding successful privileged access requires an authoritative success event from the target or control plane—not merely a network firewall allow event.

### 4.2. Normalizing on stable identifiers

A minimal event model can include:

```json
{
  "event_id": "target-evt-7841",
  "event_time": "2026-10-15T02:12:05Z",
  "ingest_time": "2026-10-15T02:12:09Z",
  "source_type": "target_audit",
  "principal_issuer": "corp-idp",
  "principal_id": "person-1042",
  "target_account_id": "local-admin-17",
  "asset_id": "asset-db-prod-07",
  "action": "privileged_login",
  "outcome": "success",
  "access_mode": "interactive",
  "observed_connection_id": "conn-5810",
  "observed_source_zone": "admin-workstation",
  "policy_version": "pam-path-prod-v12"
}
```

This is an illustrative analytics-normalized schema, not a specific product's log format. Populate `principal_id` only with valid mapping evidence. If only the target account is known, keep human identity unresolved; never guess from the latest checkout user.

Preserve additional relationships when available:

- Broker session ID, target session ID, and how the two IDs were linked.
- Request ID, granted privileges, resources, and approved access modes.
- Validity intervals for sessions, grants, exceptions, and path configs.
- Original identity, intermediate identities, and final role in delegation chains.
- Pre/post-NAT IPs, ports, protocols, and flow IDs when matching network data exists.
- Mapping source, confidence, and normalization version.

A session ID self-reported in a client field is not trustworthy grounds to suppress an alert. Session bindings must be confirmed by the broker, target, gateway, or an authoritative source. Never use arbitrary string matching in a process name to treat a session as valid.

### 4.3. Timing, latency, and completeness

Correlation must use `event_time` to evaluate policy at activity time and `ingest_time` to track late-arriving data. Clock skew, dropped events, inverted ingestion order, and delayed session-end events can all skew results.

For example, target logs arrive at 02:12:09 while the 02:12:04 broker event reaches analytics only at 02:14:20. At 02:12:10, concluding "no PAM session" is premature when normal latency allows this delay.

Every pipeline should have:

1. Per-source latency budgets and re-evaluation for late-arriving events.
2. Collector health, clock skew, and audit-stream continuity monitoring.
3. Retention long enough for extended sessions and investigative decisions.
4. Policies for handling windows lacking sufficient evidence rather than treating missing data as confirmed absence.

A watermark passing the reconciliation timestamp shows the pipeline processed data up to expected levels, yet **does not prove the source never dropped events**. Therefore, source health and path evidence must still be assessed separately.

## 5. Designing evidence-driven detection, not absence-only detection

### 5.1. Two complementary detection directions

**Positive-evidence direction:** observing behavior explicitly violating a rule—such as a target logging a successful privileged login over a connection path verified as forbidden by active policy. This provides strong grounds for detecting an access-path violation.

**Missing-relationship reconciliation direction:** target logs a privileged session while no matching broker session or grant is found yet. Useful for surfacing gaps, though initially treated as a candidate for reconciliation. After the wait window, if sources are healthy and the relationship remains missing, raise investigation priority; never turn absence alone into absolute proof of intent.

Separating both directions tells operations which alerts address an out-of-policy connection and which clarify visibility gaps.

### 5.2. Conditions matching valid activity

Activity can be considered compliant when it satisfies mandatory conditions in the applicable policy:

```text
valid_activity =
    policy_applies_at(event_time)
    AND principal_binding_is_valid
    AND target_and_account_are_in_scope
    AND access_mode_is_allowed
    AND required_grant_is_valid_at(event_time)
    AND required_path_is_verified
    AND required_session_is_bound_to_target_activity
    AND no_applicable_revocation_before(event_time)
```

This is a conceptual model. Non-mandatory policy conditions must not be forced. For instance, a workload API needs no interactive session if its policy specifies workload identity and API audits instead of a session proxy.

Time intervals should be defined consistently—such as `[start, end)` inclusive of start and exclusive of end. Without a session-end event, treat a session as active only under trusted leases or heartbeats with bounded timeouts; never assume infinite validity.

For validly opened sessions, subsequent activity must match session-maintenance policy. Do not mechanically enforce "grant valid to open session" on every mid-session event if approved mechanisms specify different rules.

### 5.3. Illustrative decision flow

```text
Privileged activity observed
    |
    +-- Policy does not require corresponding PAM control
    |      -> Route to appropriate rule set; do not label bypass here
    |
    +-- Valid exception matching subject/target/time/scope
    |      -> Monitor and reconcile per exception workflow
    |
    +-- Positive evidence shows forbidden access path
    |      -> Violation alert; distinguish blocked vs succeeded
    |
    +-- Fully matches mandatory PAM relationships
    |      -> Record successful reconciliation
    |
    +-- Missing mandatory relationship
           |
           +-- Data incomplete or source unhealthy
           |      -> Pending or telemetry gap
           |
           +-- Reconciliation ready, still unmatched
                  -> Suspected bypass alert for investigation
```

An "unknown" access path does not equal a "forbidden" access path. Rules must separate at least three states: allowed, forbidden, undetermined.

### 5.4. Pseudocode for session reconciliation

The snippet describes classification logic, not commands for targets or a SIEM-specific query:

```text
for activity in normalized_privileged_activities:
    policy = effective_policy(activity.asset_id, activity.event_time)

    if policy is missing or asset_binding_is_uncertain(activity):
        emit("policy_or_inventory_gap", activity)
        continue

    requirements = policy.for_mode(activity.access_mode)
    if requirements is not applicable:
        continue

    exception = matching_exception(activity, policy)
    if exception is valid:
        emit("exception_activity_for_review", activity, exception)
        continue

    path = verify_observed_path(activity, policy)
    if path == "explicitly_forbidden":
        emit("suspected_pam_path_violation", activity,
             evidence=path.evidence,
             result=activity.outcome)
        continue

    if not reconciliation_window_ready(activity):
        defer(activity)
        continue

    if not required_sources_healthy(activity, requirements):
        emit("telemetry_gap", activity)
        continue

    binding = resolve_required_pam_binding(activity, requirements)
    if binding == "verified_valid":
        record_reconciliation_success(activity)
    elif binding == "verified_invalid":
        emit("suspected_pam_authorization_violation", activity,
             evidence=binding.evidence)
    else:
        emit("unmatched_privileged_activity", activity)
```

`resolve_required_pam_binding` must evaluate requests, grants, paths, and sessions within exact scope. Finding one PAM session for the same user in the same hour is insufficient. One person can hold a valid session to host A while accessing host B directly at the same time.

When late data alters conclusions, update the existing alert with new evidence while retaining decision history. Never wipe initial alert traces or spawn endless duplicates for the same event.

## 6. Specific rules to build

### 6.1. Rule: access outside permitted admin paths

**Condition:** resource is within broker-mandatory scope; administrative activity is observed over a path verified as disallowed.

**Evidence to include:** active policy, target or network event, source/target relationship, access mode, outcome, and exception check.

**Classification:** blocked connection, failed authentication, or successful privileged login. These three cases must never carry the same impact conclusion.

**Tuning:** regional brokers, known NAT, gateway routing, IPv6, alternate admin protocols, and approved cloud management mechanisms. Allowed path lists must draw from owned inventories with change history—not static hand-entered IP lists with no expiration.

### 6.2. Rule: activity not matching mandatory grant

**Condition:** privileged operation requires a specific grant, yet that grant is invalid for the corresponding subject, resource, account, action type, or timeframe.

**Evidence to include:** target operation audit, grant record and revocation history, identity relationships, and active policy. For assume-role or delegation chains, preserve the full chain rather than comparing only the final role name.

**Tuning:** session-opening deadlines differ from session-retention deadlines; resource-group grants must evaluate group memberships effective at activity time. Today's inventory does not necessarily match yesterday's granted scope.

### 6.3. Rule: control modification followed by out-of-scope activity

**Condition:** sensitive modification to auditing, agents, gateways, or elevation mechanisms, followed by related privileged activity within an appropriate window.

**Evidence to include:** change actor, modified object, before/after state if present, maintenance ticket, privilege-use events, and telemetry health.

**Tuning:** time windows and relationships must be meaningful. Two nearby events touching unrelated resources, users, and infrastructure must not be stitched solely for sharing close timestamps.

### 6.4. Rule: new unmanaged administrative account or credential

**Condition:** new account, key, or credential with special privileges created outside approved workflows, followed by usage on a PAM-scoped resource.

**Evidence to include:** creation/permission-edit events, onboarding status at usage time, owner, and first-use audit.

**Tuning:** a valid synchronization lag may exist between provisioning and onboarding. Policy must define, monitor, and bound that window; never treat every new account as an open-ended exception.

### 6.5. Rule: break-glass failing conditions

**Condition:** using emergency accounts or paths without matching exceptions, outside timeframe/scope, lacking an accountable owner, or continuing after the emergency ends.

Break-glass exists to preserve recovery capability when normal systems fail. Therefore, lacking an online approval step may conform to emergency policy. Rules must check break-glass-specific workflows, including local evidence and post-event reconciliation mandates when central systems are down.

Never suppress all emergency-account activity. Valid exceptions still require tracking alerts, owners, and closure checks.

## 7. End-to-end correlation scenario

Suppose resource `asset-db-prod-07` requires interactive sessions via the broker unless an emergency exception is granted for that exact account and resource. Records below are synthetic learning data.

| Event time | Event | Initial meaning |
|---|---|---|
| 02:00:00 | Grant `grant-402` issued for person A, resource X | Permits only that grant's exact scope |
| 02:03:10 | Broker opens session `pam-610` to resource X | Does not prove activity on other resources |
| 02:12:05 | Target `db-prod-07` logs successful admin login | Activity requiring reconciliation |
| 02:12:06 | Gateway confirms connection came directly from workstation zone | Access-path evidence |
| 02:12:12 | Both target and broker collectors are healthy | Supports data-quality assessment |
| 02:14:30 | Wait window per example config expires with no valid binding | Current reconciliation pass can finalize |

Accurate analysis is not "A has a PAM session, so all of A's accesses are allowed." The existing grant and session point only to resource X. Verify whether `db-prod-07` falls in that scope, which target account was used, and whether any trusted session binding ties to the 02:12:05 activity.

If policy at 02:12:05 mandates the broker and the gateway proves direct paths are prohibited, emit a path-violation alert as soon as evidence suffices. Wait windows remain helpful for extra reconciliation, yet must not force delaying response to an active risky connection already confirmed by positive evidence.

If gateway telemetry is absent and broker logs are unusually delayed, narrow the conclusion: this is unreconciled privileged activity amid missing telemetry. Operations must address both target activity and the data gap—rather than closing the alert as a false positive or asserting confirmed bypass.

Durations in the scenario are illustrative only. Real wait times and priorities must reflect log sources, response requirements, and organizational system design.

## 8. Alert prioritization and investigation playbook

### 8.1. Separating confidence from potential impact

**Confidence** reflects what available evidence suffices to prove. **Potential impact** reflects the value of touched resources and exercised privileges. An alert with an unresolved actor may still demand urgent action if it represents a successful admin session on a critical system.

Prioritize using factors such as:

- Whether the activity was blocked or succeeded; whether sensitive post-login actions occurred.
- Criticality and sensitivity of the resource.
- Local admin, domain-wide, cloud, or credential-vault privileges.
- Evidence of forbidden paths, revoked grants, or tampered controls.
- Lateral spread across multiple resources or accounts.
- Identity-mapping quality and data-source health.

Never downgrade severity merely because the mapped actor is a familiar admin account. That account may be experiencing unexpected misuse.

### 8.2. Triage sequence

1. **Verify rule conditions:** which policy applied at event time, is the resource in scope, and which controls are mandatory?
2. **Verify raw event:** do authoritative source, action, outcome, timestamp, and target ID match?
3. **Identify actor:** stitch original identity, target account, grant, session, and connection; explicitly mark unresolved pieces.
4. **Check valid flows:** broker sessions, JIT grants, credential checkouts, workload policies, changes, and break-glass.
5. **Inspect telemetry:** late logs, collector outages, parser shifts, NAT, or stale inventory.
6. **Assess related activity:** elevation, account edits, audit changes, secret reads, and actions on other assets.
7. **Select response per evidence and playbook:** restrict paths, revoke rights, or terminate sessions where fitting; preserve needed evidence.
8. **Record outcome and fixes:** confirmed violation, blocked attempt, valid exception, misconfiguration, or visibility gap.

Investigative queries must retain evidence-backed causality. One shared source IP is insufficient to attribute every action from that IP to one individual. When actor attribution fails, report using verified accounts and sessions instead of filling in guessed names.

### 8.3. Scoped response

For active out-of-policy sessions, execute playbooks to close the specific session, revoke related grants, or block the specific path. For suspected exposed credentials, check remaining live sessions and tokens, service account dependencies, and corresponding rotation procedures.

Rotating passwords does not guarantee previously authenticated sessions stop. Revoking grants may also require separate actions to end sessions or revoke tokens. Detections should watch post-response evidence: session closed, path blocked, privilege revoked, and whether activity persists.

For break-glass, preserving system recovery capability is an operational requirement. Responses must follow agreed emergency playbooks with accountable owners and evidence—avoiding blanket disabling of all admin methods based on a single missing-log alert.

## 9. Minimum content of a useful alert

An alert should tell responders what has been proven and what remains unclear. Example:

```yaml
alert_type: suspected_pam_path_violation
activity_result: privileged_login_success
asset_id: asset-db-prod-07
target_account_id: local-admin-17
principal_resolution: unresolved
policy_version: pam-path-prod-v12
required_control: brokered_interactive_access
observed_path: verified_direct_connection
exception_check: no_matching_exception_at_event_time
pam_binding: not_found_after_reconciliation_window
source_health: healthy_with_known_coverage
confidence_basis:
  - authoritative_target_login_event
  - verified_gateway_connection
  - effective_path_policy
evidence_refs:
  - target-evt-7841
  - gateway-evt-5820
open_questions:
  - resolve_human_or_workload_origin
  - determine_post_login_activity
```

Do not infer perfection across all sources from this template: `healthy_with_known_coverage` only means sources passed defined checks inside observed scope. Areas lacking telemetry must appear in evidence or open questions.

Fields like passwords, secrets, private key contents, or full bearer tokens do not belong in alert payloads. Link to access-controlled evidence instead of copying sensitive data unnecessarily.

For a candidate missing only a binding, switch `alert_type` to `unmatched_privileged_activity`, mark observed path `unknown` unless verified, and state source health clearly. Never reuse `verified_direct_connection` without direct-path evidence.

## 10. False positives, false negatives, and tuning

| Scenario | Error risk | Handling |
|---|---|---|
| New broker missing from inventory | Alerts on valid access paths | Update config with owner, effective time, and data checks |
| Late PAM session logs | Treats missing binding as bypass | Reconcile by event time with wait windows and update history |
| NAT overlaps multiple sources on one IP | Misattributes actors or paths | Use connection IDs, flows, and authoritative gateway mappings |
| Non-interactive service accounts | Forces machine-to-machine flows through human rules | Apply policies by access mode and principal type |
| Valid break-glass | Alerts on violations improperly | Match exact exceptions and maintain post-event review |
| Valid open session outlasts JIT window | Confuses session-open deadline with session lifetime | Separate admission policy from session lifetime |
| User traverses a trusted host | Missed by IP allowlists | Require session, actor, and grant bindings; do not trust network source alone |
| New admin account not onboarded | Absent from PAM account lists | Combine effective-privilege inventory and privilege-change audits |
| Target collector drops logs | Misses activity or misreads absence | Monitor source health and cross-check control plane/network |
| Alternate admin protocols or paths | Watching only SSH/RDP misses activity | Inventory all admin surfaces, APIs, and remote tools in use |

Good tuning increases precision while preserving detection coverage. Never exclude broad admin groups, entire internal subnets, or all emergency accounts just to reduce alert volume. Exceptions need matching conditions, owners, rationales, expirations, and re-verification mechanisms.

An exception meant solely to silence technical noise must not quietly become a new access right. If operations diverge from policy, update policy or paths through governance rather than tweaking rules to ignore discrepancies.

## 11. Testing detections with synthetic data and test environments

Testing confirms rules distinguish scenarios properly, preserve evidence, and handle out-of-order arrivals. Start by replaying synthetic events, then verify with controlled administrative sessions in a suitable test environment.

| Test case | Input | Expected outcome |
|---|---|---|
| Normal session | Target, grant, and broker fully match | Successful reconciliation |
| Off-path connection attempt | Network blocks admin connection | Blocked-attempt alert; do not record success |
| Successful direct login | Policy mandates broker; direct-path evidence exists | Path-violation alert with raw evidence |
| Wrong grant scope | Same user, different granted resource | Do not let unrelated grant pass |
| Late broker log | Target arrives first; broker arrives within delay budget | Pending then reconciles; avoid duplicate alerts |
| Lost broker log | Unhealthy source, missing binding | Telemetry gap or alert with explicit conclusion limits |
| Active exception | Matches actor, account, target, mode, and time | Track exception; do not fire violation on this rule |
| Expired exception | Activity occurs after end time | Do not suppress via stale exception |
| Valid workload API | Machine-to-machine policy requires no interactive proxy | Do not force missing session proxy into bypass |
| Valid long session | Opened within limit, sustained under separate policy | Evaluate against proper session lifetime |
| Fake session ID in client metadata | ID string exists with no trusted binding | Do not accept as valid session |
| Control edit then access | Tampering event plus related activity | Correlate exact asset/actor and raise priority |

Test time boundaries too: just before grant start, exact start, just before expiry, and exact expiry. Test duplicate data, out-of-order events, broker failover, and IP changes to expose hidden pipeline assumptions.

Passing criteria go beyond "rule fired." Verify payloads state accurate outcomes, evidence is traceable, identity links are never guessed, exceptions are bounded, and responses do not disrupt valid sessions.

## 12. Operational metrics and continuous improvement

Track both detection capability and data quality:

- **Reconciliation coverage:** ratio of in-scope privileged activity with sufficient sources and relationships to evaluate. Denominators must name the observed activity set—never claim it covers unseen real-world activity.
- **Resource coverage:** PAM-scoped resources with target auditing, policy inventory, and active PAM sources.
- **Detection latency:** from event time to emitting a qualified alert, separating correlation waits from ingestion lag.
- **Unreconciled alert rate:** activities lacking bindings post-wait-window, broken down by source and cause.
- **Investigation outcomes:** confirmed violations, blocked attempts, exceptions, misconfigurations, and telemetry gaps.
- **Exception hygiene:** overdue exceptions, unowned exceptions, or exceptions used out of scope.
- **Response effectiveness:** time to verify sessions, time to restrict access, and proof activity halted post-action.

Never optimize solely for lower alert volume. Dropping collection on a source or suppressing entire account groups destroys detection capability. After every incident or architecture change, update policy mappings, inspect remaining admin paths, and add corresponding test cases.

## 13. Self-assessment exercises

### Scenario A: one PAM session does not justify all activity

An administrator holds a brokered session to host A. Simultaneously, host B records a login using a shared admin account from a shared gateway. Can we conclude that person bypassed PAM on host B?

Attribution cannot be assigned from these facts alone. Check B's policy, actual connection path, grants, and session bindings at B. Shared accounts and shared gateway IPs cannot map unambiguously to one individual. Open an investigation into unreconciled privileged activity on B while clearly recording the actor as undetermined.

### Scenario B: checkout exists without broker

A user checks out the right credential, then logs directly into a broker-mandatory machine. Does checkout make the activity legitimate?

Not automatically. Checkout proves part of credential issuance; access-path rules still apply. If direct paths are prohibited and evidence confirms direct connection, the activity may violate policy despite valid credential issuance.

### Scenario C: log source drops during an alert

Target records privileged rights used, yet the broker lacks a matching event and its collector is disconnected. What should be concluded?

There is activity needing investigation alongside a telemetry gap, yet missing broker events do not prove bypass. Cross-check target, network, grant, exception, and related activity data; manage risk on available evidence and re-evaluate once sources recover.

### Scenario D: grant expires while session remains active

Grant expires at 10:00; a session opened at 09:55 still runs actions at 10:02. Is this always a bypass?

No. Check session-duration policy. If policy mandates halting all usage at 10:00 yet actions succeed, that is a violation to investigate. If the grant only bounds session-opening time and open sessions persist under separate leases, 10:02 activity may be valid. Rules must reflect the exact approved model.

## 14. Key takeaways

PAM bypass attempts are detected by checking **privileges, identities, access paths, timeframes, and resources** against effective policy. Missing PAM logs are a signal to reconcile—not standalone proof of intent or successful unauthorized access.

A valuable detection identifies which mandatory control is suspected bypassed, which sources prove activity, what the actual outcome was, and what evidence remains missing. Separating blocked attempts, successful policy violations, valid exceptions, and telemetry errors enables operations teams to choose scoped responses while uncovering architectural PAM gaps that need fixing.
