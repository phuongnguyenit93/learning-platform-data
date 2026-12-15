# Privilege escalation: detecting privilege escalation in PAM systems

## 1. Objectives and scope

Privilege escalation is when a principal gains the ability to access resources or perform actions beyond its previous permission boundaries. In PAM monitoring, the questions to answer are: **who gained what privileges, via what path, on which resource, and whether it was authorized at that time?**

An engineer using application operator permissions to become a server administrator is an example of vertical escalation. An account acquiring a peer account's privileges to reach a different set of resources is often called lateral movement. Both situations can occur in the same attack chain, but this lesson focuses on detecting **increased effective privileges or crossed privilege boundaries**.

Not every use of administrative privilege is an attack. PAM can proactively grant temporary privileges via JIT, restrict actions via JEA, and record sessions. Conversely, a session traversing PAM does not guarantee every action inside that session is legitimate.

After this lesson, learners should be able to:

- Distinguish an elevation request, a granted privilege, an actually effective privilege, and the use of that privilege.
- Correlate PAM data with identity, process, operating system, and control-plane telemetry.
- Write evidence-backed detection hypotheses with data conditions and exception handling.
- Classify alerts by verification confidence and potential impact.
- Design controlled responses while preserving investigative evidence.

This lesson uses synthetic logs and rules to explain mechanisms. Illustrative field names, formats, and time thresholds are not drop-in configurations for any specific PAM, EDR, or SIEM product.

## 2. Accurately identifying privilege changes

### 2.1. Four states to keep separate

A privilege request can be denied. An approved request may not yet be applied. A change written to an identity directory may not yet exist in a current token or session. A principal holding a privilege may not have used it yet.

| State | Typical evidence | What can be concluded |
|---|---|---|
| Request or escalation attempt | JIT request, failed authentication, denied operation | Intent or attempt exists; success is not proven |
| Grant or permission change | Group membership addition, policy edit, binding creation | Permission configuration changed; verify scope and effective enforcement |
| Privileged context acquired | New session with privileged token, process with different effective UID, new role assumed | Principal holds a privileged context at the observation point |
| Privileged capability used | Sensitive configuration change, recorded administrative action | Privilege was exercised for a specific action |

Do not upgrade a conclusion from "attempt" to "success" solely because multiple attempts occurred back-to-back. When telemetry only shows a group-modification event, report "observed administrative privilege change" rather than claiming an administrative process ran.

### 2.2. Nominal privilege versus effective privilege

Nominal privilege is what configuration expresses: group membership, role assignments, ACLs, policies, or bindings. Effective privilege also depends on factors such as:

- The token, authentication ticket, logon session, or credential in use.
- Resource scope, policy conditions, and explicit deny constraints.
- Nested groups, inherited roles, or delegation mechanisms.
- Validity windows and synchronization latency.
- Host, tenant, namespace, container, or administrative domain boundaries.

Thus, a role named "read-only" is not safe by name alone if it allows modifying an object that can grant further privileges. Conversely, an account named "admin" does not prove the session in question holds full rights.

For detection, model capabilities with real impact: modifying access permissions, issuing credentials, altering privileged services, accessing secrets, or performing administrative actions on critical resources.

### 2.3. Legitimate elevation versus unauthorized escalation

A valid elevation must align across multiple dimensions, not just username:

- Right human or workload granted the privilege.
- Right account, role, and target resource.
- Right validity timeframe.
- Right operation type and JEA constraints if applicable.
- Right access source and policy-mandated path.
- Corresponding approval basis or policy basis.

For example, a 20-minute JIT grant to restart a service on an application server does not imply permission to add an account to a domain admin group. Having a real ticket ID does not make every action in that same session legitimate.

## 3. Paths to observe

### 3.1. From user session to privileged process on a host

On Linux, transitioning from a user UID to a privileged effective UID can be the legitimate result of `sudo`, a set-user-ID binary, or an intermediary service. Linux capabilities can also grant sensitive abilities without an effective UID of 0.

On Windows, observe tokens, integrity levels, effective accounts, and process trees. UAC elevation of an administrative account is a context change to inspect; it does not mean the process becomes `SYSTEM`. The distinction between the operator's original account and the account running the process must be preserved in telemetry.

Signals worth investigating include:

- A privileged process originating from a process chain inconsistent with the host's role.
- A service account appearing in an unexpected interactive session.
- A legitimate elevation tool invoked outside JEA scope or outside a JIT window.
- A process beginning to access administrative resources while grant telemetry cannot explain the change.

A familiar executable name is not sufficient to allow behavior. Check execution origin, identity, parent process, session type, resource, and action.

### 3.2. From configuration-edit permission to control

A principal may lack permission to log in with an administrative account yet hold permission to modify an object consumed by a privileged service—for example, service configurations, task definitions, sensitive config files, or automated deployment mechanisms.

The defensive hypothesis here is: **a low-privilege principal modifies an input affecting privileged execution, followed by related privileged execution or actions**.

Distinguish:

1. Having the ability to modify the object.
2. The object actually being modified.
3. The privileged component actually consuming the modified version.
4. Subsequent sensitive actions occurring.

Detecting only step 2 is valuable as a dangerous-change alert, but insufficient to assert steps 3 and 4.

### 3.3. From identity changes to administrative privileges

Events to watch include adding members to privileged groups, editing ACLs on identity objects, changing delegation rights, or modifying policies capable of granting access.

With nested groups, adding a member to a low-profile group can create indirect administrative rights. Evaluate the permission graph at the time of change rather than only checking a fixed list of group names.

New privileges may only materialize upon the next authentication or token issuance. During investigation, record both the configuration change timestamp and the timestamp when the new privilege context was observed.

### 3.4. From workloads to the control plane

In cloud or Kubernetes environments, pay attention to permissions that allow creating other permissions:

- Creating or modifying roles and policies.
- Assigning roles to another principal.
- Creating bindings to privileged roles.
- Using configured impersonation mechanisms.
- Accessing credentials or secrets broader than current permissions.
- Modifying workloads capable of running under a more privileged identity or context.

In Kubernetes, inspect `RoleBinding`, `ClusterRoleBinding`, referenced role objects, and namespace or cluster scope. Special permissions like `bind`, `escalate`, and `impersonate` must be evaluated under the system's actual RBAC semantics.

Do not assume root inside a container equals root on the host. Concluding host-boundary escape requires evidence involving host resources, namespaces, mounts, capabilities, or related host actions.

### 3.5. Misused credentials and privilege escalation

Using stolen administrative credentials can produce a privileged session with no permission-change event on the target host. In that case, detection based solely on "admin group just changed" will miss it.

Correlate additional data such as vault secret checkouts, admin session opens, target authentications, and follow-on actions. The absence of a vault checkout event is meaningful only when checkout is required and that data source is healthy.

One alert may simultaneously carry labels for unauthorized credential use, lateral movement, and privilege usage. Descriptive labels do not replace the evidence chain.

## 4. Designing data to link people, sessions, and privileges

### 4.1. Primary data sources

| Source | Data to collect | Value for detection |
|---|---|---|
| PAM | Requests, approvals, grants, revocations, sessions, target accounts, operation outcomes | Compares authorized permissions against actual behavior |
| IdP or identity directory | Authentications, group changes, roles, ACLs, target objects | Identifies who changed privileges and who received them |
| OS or EDR | Processes, effective accounts, tokens or UIDs, process trees | Proves execution context |
| Control plane | Policy changes, role assignments, bindings, impersonation | Reveals privilege-granting paths via API |
| Vault | Secret retrievals, issuances, changes, revocations | Connects credential retrieval to privileged usage |
| CMDB and change management | Owners, criticality, maintenance schedules, change purpose | Evaluates blast radius and exceptions |

PAM session recording is very useful, but does not cover every access path by default. Know clearly which resources still allow direct access, which APIs bypass proxies, and which workloads do not use interactive PAM workflows.

### 4.2. Normalized event model

A minimal schema may include:

```yaml
event_id: evt-005
event_time: "2026-11-20T02:03:04Z"
ingest_time: "2026-11-20T02:03:08Z"
source: host_audit
event_type: privileged_context_observed
outcome: success

actor_id: user:ops-17
effective_principal_id: account:root@app-01
beneficiary_id: user:ops-17
target_id: host:app-01
scope: host
action: service_restart

session_id: pam-session-417
host_session_id: app-01:boot-42:login-806
process_entity_id: app-01:boot-42:process-5329
parent_process_entity_id: app-01:boot-42:process-5310
grant_id: jit-208

privilege_before: app_operator
privilege_after: local_admin
raw_event_reference: evidence/host-audit/evt-005
```

Fields may not appear in every source. Do not populate `grant_id` or `actor_id` by guessing just to make a join succeed. When linking via inference, record the method, confidence, and potentially confusable candidates.

Keep three identities distinct:

- **Actor:** the human or workload performing the operation.
- **Effective principal:** the identity under whose authority the action actually runs.
- **Beneficiary:** the subject receiving privileges from the change.

If an administrator adds account B to a privileged group, the actor is the administrator and the beneficiary is B. If an engineer drives a session using a vault-issued administrative account, the operator and the target account are two separate entities.

### 4.3. Correlation keys and timing quality

Account names, PIDs, or IP addresses alone are rarely strong enough keys. PIDs are reused; IPs can be shared or change; identical usernames can exist across domains.

Prefer stable identifiers such as object IDs, SIDs, provider principal IDs, PAM session IDs, and EDR-generated process entity IDs. Local identifiers must be scoped with host, source scope, and lifecycle bounds such as boot ID.

Use `event_time` to analyze behavior sequences and `ingest_time` to evaluate log latency. Correlation window design must account for:

- Measured clock skew.
- Transmission and processing delay per source.
- Out-of-order event arrivals.
- Duplicate or re-sent events.
- Differences between approval time and privilege-application time.

Do not widen windows arbitrarily to compensate for poor data. Overly large windows easily link a valid request to an unrelated action.

## 5. Interpreting signals by environment

### 5.1. Linux

For `sudo`, preserve calling account, target account, command or action type, host, session, and outcome. Logs showing a `sudo` invocation was accepted are not always sufficient to prove every inner action completed successfully.

In audit or EDR data, values like real UID, effective UID, and login UID serve different roles. Login UID, when properly set and preserved, helps trace actions back to the initial login session; it is not absolute proof of the human actually controlling the session.

Keep these cases separate:

- A `root` service starting under normal configuration.
- An operator elevating privileges under an active grant.
- A user running an authorized tool but executing an out-of-scope action.
- A process holding sensitive capabilities even when effective UID is non-zero.
- A process transitioning to privilege unexplained by available telemetry.

Avoid a rule like "every root process is suspicious." Detect changes or paths anomalous relative to the resource's function while checking authorization scope.

### 5.2. Windows

Several Windows Security events are commonly used as correlation components:

| Event | Usage | Interpretation limits |
|---|---|---|
| 4624 | Identifies successful logon, account, and session context | Does not prove administrative actions occurred |
| 4648 | Identifies an attempt using explicitly specified credentials | Does not prove authentication succeeded at the target |
| 4672 | Identifies special privileges assigned to a logon | Routine for valid system or admin accounts; does not prove an attack |
| 4688 | Identifies new processes and process details provided by auditing | Availability of command line, token, and related fields depends on config, OS version, and collector |
| 4728, 4732, 4756 | Tracks member additions to global, local, or universal security groups respectively | Must evaluate target group, admin scope, and actual effective permissions |

Expect these events only when the corresponding audit policy, log source, and collection pipeline are configured. "No 4688" may be a visibility gap rather than proof no process ran.

When joining Logon ID, preserve host scope and appropriate lifecycle bounds. Do not join a Logon ID across multiple machines as a global ID. When richer process telemetry exists, prefer that source's durable process identifier.

Command lines can contain sensitive data. Collection and investigation workflows should restrict readers, avoid copying secrets into tickets, and prefer linking to controlled raw evidence.

### 5.3. Cloud and Kubernetes

For control planes, permission-change logs must indicate actor, beneficiary, modified policy or role, scope, outcome, and request ID. For assume-role or impersonation chains, preserve both the calling principal and the assumed principal.

A role-assignment change does not prove every target API has accepted the new privileges. Look for subsequent credential acquisition, token usage, or sensitive actions if the alert objective is "privilege used."

Authorization systems differ in conditions, deny rules, and inheritance mechanisms. Evaluate effective access according to the running environment. Do not equate a role named "Owner" or "Administrator" across different platforms.

## 6. Formulating detection hypotheses

A strong hypothesis specifies behavior, data prerequisites, scope, and verification methods. You can start with the following four groups.

### 6.1. Privileged context without a matching grant

**Hypothesis:** a session on a PAM-scoped resource acquires or uses privileges without a valid grant for the same subject, target, action, and timeframe.

Deployment prerequisites:

- Knowing which resources require PAM.
- Knowing grant and revocation sources are active.
- Having sufficiently reliable session or identity join keys.
- Having evidence of effective privileges or privileged actions.

Grant comparison results should include at least three states:

```text
MATCHED:
  A matching grant exists and data is sufficient to verify constraints.

UNMATCHED:
  Searched across complete data within scope and no matching grant exists.

UNKNOWN:
  Missing source, late-arriving data, unresolvable identity, or missing policy.
```

`UNKNOWN` must be investigated or routed to a data-quality alert. Do not automatically treat `UNKNOWN` as valid, nor describe it as definitive proof that a user bypassed PAM.

### 6.2. Privilege change followed by privileged usage

**Hypothesis:** a subject is added to a privileged group or role, followed by privileged context or action on related resources.

Correlation must link the **beneficiary** of the permission change to the subsequent effective principal or identity used—not merely link the actor who edited the group to the person logging in.

Also verify:

- Was the actor authorized to grant this privilege?
- Was the change part of an approved ticket or workflow?
- Is the privilege broader in scope than requested?
- Was it revoked on time?
- Did subsequent actions match the grant purpose?

Even a legitimate grant can raise an alert if the privilege exceeds scope or is not revoked.

### 6.3. Sensitive object modification followed by privileged execution

**Hypothesis:** a low-privilege account modifies an object affecting execution, and a privileged component subsequently consumes that object.

The evidence chain should include a stable object identifier, version or hash where appropriate, modifying actor, application timestamp, and affected process or action.

Relying solely on "two events close in time" easily produces false links. A valid deployment can update hundreds of objects before restarting services. You must link the exact modified object or config version consumed.

### 6.4. Privilege usage after expiration or revocation

**Hypothesis:** privileged actions continue after a grant expires or a revoke event occurs.

Distinguish:

- Grant expired in the management system.
- Group or policy removed.
- Credential or token invalidated.
- Running session closed or de-scoped.
- Target system actually rejecting new actions.

Depending on the platform, removing membership or changing a password does not immediately invalidate all issued tokens and sessions. Alerts should highlight the gap between revocation intent and observed enforcement rather than promising a single operation clears every context.

## 7. Illustrative correlation logic

The snippet below is pseudocode, not syntax for a specific SIEM:

```text
for each successful privileged_event:
    if duplicate(event_id, source):
        continue

    identity = resolve_actor_and_effective_principal(privileged_event)
    coverage = evaluate_required_source_coverage(
        target=privileged_event.target_id,
        event_time=privileged_event.event_time
    )

    grants = find_candidate_grants(
        identity=identity,
        target=privileged_event.target_id,
        event_time=privileged_event.event_time
    )

    match = evaluate_grant_constraints(
        candidates=grants,
        action=privileged_event.action,
        source_context=privileged_event.source_context,
        session_id=privileged_event.session_id
    )

    if identity.is_ambiguous or coverage.is_incomplete:
        emit_investigation(
            classification="authorization_unknown",
            observed_evidence=privileged_event,
            missing_evidence=coverage.missing_sources
        )
    else if match == "UNMATCHED":
        emit_alert(
            classification="unapproved_privileged_activity",
            observed_evidence=privileged_event,
            authorization_evidence=grants
        )
    else if violates_session_policy(privileged_event, grants):
        emit_alert(
            classification="privileged_activity_outside_scope",
            observed_evidence=privileged_event,
            authorization_evidence=grants
        )
```

In real implementations, matching must support policies that do not rely on a session ID, such as certain workload or non-proxied JIT flows. Do not drop necessary constraints simply because one key field is absent in a source.

For late-arriving data, you can emit a preliminary alert and update it once sufficient evidence arrives. Preserve evaluation history so investigators know why an alert's classification changed.

### Evidence package of an alert

A useful alert should contain:

- Observed behavior and maximum conclusion level: attempt, permission change, privilege acquisition, or privilege usage.
- Actor, effective principal, beneficiary, and target resource.
- Event timestamps and relevant data latency.
- Evaluated grant or policy with reasons for match or mismatch.
- Session, process, permission-object, and source-event identifiers.
- Data gaps, link confidence, and expected impact.
- Links to access-controlled raw evidence.

Do not embed credentials, tokens, or full sensitive session recordings in the alert description.

## 8. Hands-on exercise with synthetic logs

### 8.1. Context

Host `app-01` requires administration via PAM. Operator `ops-17` receives a grant to restart the `billing-api` service from 02:00 until before 02:20 UTC. The grant does not permit modifying identities or adding administrative accounts.

PAM, host audit, and identity directory sources are confirmed complete for the exercise timeframe. Timestamps are normalized and log latency falls within the correlator's wait window.

```yaml
events:
  - id: e1
    time: "2026-11-20T02:00:00Z"
    type: grant_activated
    grant_id: jit-208
    actor: user:ops-17
    target: host:app-01
    allowed_action: restart_service:billing-api
    valid_until: "2026-11-20T02:20:00Z"

  - id: e2
    time: "2026-11-20T02:05:00Z"
    type: privileged_action
    outcome: success
    actor: user:ops-17
    effective_principal: account:root@app-01
    target: host:app-01
    action: restart_service:billing-api
    session_id: pam-session-417
    grant_id: jit-208

  - id: e3
    time: "2026-11-20T02:08:00Z"
    type: privileged_group_member_added
    outcome: success
    actor: user:ops-17
    beneficiary: user:temp-ops
    target: group:local-admin@app-01
    session_id: pam-session-417

  - id: e4
    time: "2026-11-20T02:10:00Z"
    type: privileged_context_observed
    outcome: success
    actor: user:temp-ops
    effective_principal: account:temp-ops@app-01
    target: host:app-01
    privilege_after: local_admin
    host_session_id: app-01:boot-42:login-990
```

Here, `privileged_group_member_added` is a normalized event defined by the exercise. This name does not assume every operating system uses the same group mechanism or event IDs.

### 8.2. How to analyze

**Event e2:** action matches subject, target host, time, and operation type of `jit-208`. Assuming data and constraints in the exercise are complete, this is approved privileged usage.

**Event e3:** evidence exists of adding a member to an administrative group. Grant `jit-208` does not authorize this change. Detect the out-of-scope action even though `e3` shares the same PAM session as `e2`.

**Event e4:** the beneficiary of `e3` is `temp-ops`, matching the identity receiving administrative context in `e4`. The `e3 → e4` sequence raises confidence that the permission change took effect. Verify the relationship between `local-admin` group and `local_admin` privilege using the environment's authorization data rather than relying solely on the name.

There is not yet evidence that `temp-ops` read secrets, modified services, or compromised the server. An accurate report states that out-of-scope privilege assignment and subsequent administrative context were observed—not that every possible consequence occurred.

### 8.3. Variants to test

| Variant | Expected result |
|---|---|
| `e3` denied, no successful privilege change | Alert on attempt if required by policy; do not conclude privilege was granted |
| `e3` executed by a valid provisioning system with its own properly scoped grant | Match against the separate grant; do not misattribute to `jit-208` |
| Only `e3` present, `e4` missing | Report out-of-scope privilege change; do not claim the new context was used |
| `e4` present while PAM source lost logs in the window | Flag missing authorization evidence; investigate `authorization_unknown` |
| `e4` occurs on another host unaffected by the group in `e3` | Do not link directly; verify permission graph and resource scope |
| `e4` reaches SIEM before `e3` due to latency | Correlate by event time and update once full data arrives |
| `e2` occurs after 02:20 UTC | Check expiration, revocation enforcement, and active-session policy |
| `temp-ops` already had admin privileges, `e3` only adds another grant path | Do not claim first-time privilege acquisition; still evaluate out-of-scope change |

The exercise only needs synthetic data. There is no need to attempt escalation on real machines to test correlation correctness.

## 9. Triage and response

### 9.1. Verifying the alert

Analysts should determine in sequence:

1. Does the source event prove success or only record a request?
2. Are the original identity, effective identity, and beneficiary distinguished?
3. What were the privilege scopes before and after the change?
4. Which grant or policy explains the action, and does it satisfy all constraints?
5. Is there evidence the privilege was used?
6. Which sessions, credentials, hosts, and resources could still be affected?

Preserve both supporting and refuting evidence for the hypothesis. When data is insufficient, clearly state what is unknown and what sources must be collected.

### 9.2. Prioritizing by impact and confidence

Impact and confidence are two distinct axes. A privilege change on a central identity provider may have massive impact while actor linkage remains ambiguous. An out-of-scope action on a test machine may be high-confidence while having smaller blast radius.

Factors increasing priority include identity-infrastructure admin rights, ability to issue further credentials, secret-holding resources, number of affected targets, and active privileged sessions remaining open.

Do not pick an arbitrary score threshold and treat it as proof. If risk scoring is used, calibrate it with operational data and preserve each factor's contributing rationale.

### 9.3. Response actions

Responses can include revoking grants, terminating PAM sessions, invalidating tokens or credentials per platform capability, isolating hosts, removing improperly granted privileges, and blocking related access paths.

Select actions based on evidence strength, impact scope, and approved runbooks. Disabling a service account or killing a critical session can cause disruption, so identify owners and service continuity plans.

Before or alongside containment, preserve volatile evidence: session identifiers, process metadata, before/after policies, grant/revoke history, and raw log locations. Do not delay necessary containment just to finish an ill-fitting collection checklist.

After revocation, verify effectiveness at the target. "Revoke API returned success" and "no longer able to perform administrative actions" are two different things.

## 10. Noise reduction and blind-spot tracking

### 10.1. Scoped exceptions

Automated deployments, maintenance, backup operations, and emergency accounts can generate legitimate privileged behavior. Exceptions should bind to subject, target, action type, timeframe, and owner, with an expiration date.

Do not suppress all alerts just because an account is in an admin group or its name contains "service." Do not exempt an entire session when only one action was explained.

Break-glass is a monitored exception flow, not a detection-free zone. Cross-check activation rationale, usage scope, heightened monitoring, and post-incident privilege reclamation.

### 10.2. Blind spots to document

- Direct administrative access paths bypassing PAM.
- Workloads or APIs without session recording.
- Missing process telemetry or audit policies.
- Lost permission-change logs in identity directories.
- Issued credentials used outside observed sessions.
- Indirect permissions via nested groups or modifiable objects.
- Grant telemetry not reflecting still-valid tokens.
- Interrupted or tampered audit pipelines.

Maintain dedicated data-source health alerts. If coverage changes, update the confidence of detections relying on those sources.

### 10.3. Operational metrics

Track the percentage of privileged resources with adequate telemetry, percentage of events linking actor to effective principal, detection latency, and time from revocation to verified loss of privilege.

You can also measure alerts with complete evidence, `UNKNOWN` rate due to missing data, and overdue exceptions. A quiet alerting system is not necessarily healthy if data sources are dropping or visibility scope is too narrow.

## 11. Common design mistakes

| Mistake | Consequence | Adjustment |
|---|---|---|
| Treating a single privileged event as proof of attack | High noise, overstated conclusions | Combine context, grants, and action evidence |
| Joining on account name or IP alone | Misattributing subjects and sessions | Use stable identifiers with source scope |
| Checking only `root` or `SYSTEM` privileges | Misses capabilities, roles, and privilege-granting rights | Model sensitive capabilities by resource |
| Treating ticket existence as sufficient validity | Misses out-of-purpose actions | Verify subject, target, time, and operation |
| Treating missing grant in SIEM as certainty no grant exists | Wrong conclusions when logs arrive late | Evaluate coverage and use `UNKNOWN` state |
| Treating group removal or password change as full revocation | Leaves live tokens and sessions untouched | Verify enforcement at each relevant layer |
| Detecting only permission changes | Misses misused admin credentials | Monitor both context acquisition and privileged actions |
| Closing alerts once config is rolled back | Misses privileges created elsewhere | Check sessions, credentials, and follow-on changes |

## 12. Self-check criteria

A privilege escalation detection design is ready for testing when it clearly answers:

- What behavior is detected and what is the maximum conclusion supported by current evidence?
- How are before-privileges, after-privileges, and resource boundaries determined?
- What keys link actor, effective principal, and beneficiary?
- Which constraints validate a legitimate elevation?
- How are missing data, late logs, and ambiguous identities handled?
- Are valid behavior, out-of-scope behavior, failed attempts, and `UNKNOWN` cases all tested?
- Do alerts carry enough evidence references for another analyst to audit?
- Is revocation verified at the target and are remaining sessions or tokens checked?

Effective detection relies on the relationship among **authorized privilege, effective privilege, and executed action**. When these three layers are observed separately and joined accurately, PAM provides both the authorization baseline and the evidence to spot behavior stepping outside that baseline.
