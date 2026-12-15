# Monitoring MFA Bypass

## 1. Monitoring Objectives in a PAM System

Monitoring MFA bypass means detecting and investigating cases where access paths or privileged operations fail to satisfy the multi-factor authentication requirements established by the organization. In Privileged Access Management (PAM), this scope covers sign-in, privilege activation, credential retrieval, opening administrative sessions, and modifying platform configurations.

The goal is not counting how many times MFA prompts appear. It is determining **which operations demand which authentication level, which evidence is accepted, and what the system allowed to happen**.

After this lesson, learners can:

- Distinguish control bypasses, approved exceptions, valid authentication reuse, and missing data.
- Inventory paths that can lead to special privileges, including secondary admin paths.
- Correlate authentication logs with PAM privilege decisions and usage sessions.
- Design well-founded alerts that handle delayed logs and guide investigation.
- Evaluate coverage, test detections, and verify remediation measures.

States, fields, and rules in this lesson are illustrative models. Before deployment, map them to actual system data and semantics.

## 2. Defining Bypass Through Control Requirements

A bypass conclusion must rest on requirements applicable at the time of the event. For example:

```text
Approved requirement:
  Personnel activating production administrative capability must hold
  authentication outcomes meeting specified method and freshness.

Actual observation:
  PAM granted that capability to a user.

Investigation question:
  Is there qualifying evidence or a valid exception for this exact
  person, operation, resource, and timestamp?
```

If authentication requirements were not met yet privileges were granted, a control gap can be confirmed. That alone does not prove an attacker compromised the account; distinguish misconfiguration, mis-scoped exceptions, and intrusion behavior.

A failed sign-in before reaching the MFA step is also not evidence of a successful MFA bypass. Similarly, an approved request not yet activated does not mean the privilege was used.

Monitoring must preserve levels: access attempt, allow decision, actual provisioning, and target-side activity. When reporting impact, assert only up to the level supported by evidence.

## 3. Cases Easily Mislabeled as Bypasses

| Observation | What Might It Mean? | What to Clarify |
|---|---|---|
| No new MFA prompt | Prior outcome still accepted | Method, freshness, and policy at the operation |
| Log records single-factor | Insufficient to conclude full context | Authentication details and prior outcomes |
| Policy not applied | Scope mismatch or other conditions | Does the approved requirement cover this operation? |
| Active exception exists | May be valid or mis-scoped/expired | Record, approver, resource, and timeframe |
| MFA log not found | Delayed logs, missing correlation, or missing collection | Data quality before concluding |
| Strange activity after MFA succeeded | Possible session or account risk | Do not assume all post-MFA activity is trustworthy |

In Microsoft Entra, some sign-ins may accept an already-present MFA claim. Documentation advises not relying solely on `authenticationRequirement`; initial authentication details may also be incomplete until aggregated. Thus, a single field or the absence of a prompt is insufficient to confirm a bypass. [Microsoft guidance on reading MFA events](https://learn.microsoft.com/en-us/entra/identity/authentication/howto-mfa-reporting).

Conversely, having a claim saying MFA occurred is insufficient for every operation. If policy requires a specific method or fresh authentication within a timeframe, verify those exact conditions. Understand which claims are verified by an authoritative source rather than merely searching for the string "mfa" in data.

## 4. Separating Four Conclusions During Investigation

A classification model can use:

- **Requirement satisfied:** qualifying authentication evidence exists or policy-compliant reuse applies.
- **Valid exception:** matches subject, scope, timeframe, and conditions of an authorized exception.
- **Insufficient evidence:** missing data, unable to correlate, or applicable policy not yet determined.
- **Confirmed control violation:** privilege or operation succeeded despite failing requirements without a valid exception.

Additionally, separately monitor related signals such as unusual MFA method resets, new credential enrollments, or suspected session hijacking. They can lead to unauthorized access even when a given authentication appears technically valid.

The "insufficient evidence" state needs an owner and resolution deadline. It is not a way to sweep hard-to-investigate sessions out of reports. If a log source drops, open an observability and risk-assessment issue instead of concluding all sessions are normal.

## 5. Inventorying Access Paths to Cover

Monitoring only the PAM web login portal misses other paths leading to equivalent privileges. Start from the resources and privileges to protect, then trace backward to identify access paths.

| Access Path | Events to Observe | Gaps That May Exist |
|---|---|---|
| IdP -> PAM web | Authentication, federation, PAM login | PAM accepts insufficient or wrong-context evidence |
| JIT role/capability activation | Decisions and actual granted privileges | Protects initial sign-in only, skips checking requirements at elevation |
| Vault or credential checkout | Retrievals, disclosures, or secret usage | Secret recipients use paths outside PAM |
| Admin proxy | Session opens, target accounts, duration | Equivalent direct SSH/RDP paths exist |
| Local admin accounts | Local logins and admin activity | Bypasses IdP or monitored policies |
| Admin CLI/API | Subject, credential type, permissions, tasks | Uses long-lived tokens instead of authentication-conditioned paths |
| Account recovery | Resets, adding/removing methods, temp methods | Relaxes requirements lacking checks and evidence |
| Emergency access | Every usage and subsequent activity | Confuses emergency accounts with routinely usable accounts |

User accounts, workloads, and emergency accounts must be clearly classified. Do not apply a "must have human MFA interaction" rule to every service principal; yet never allow a human account labeled "service account" to escape monitoring.

For paths that do not support the desired policy, document how they are blocked, replaced, or given compensating controls. Never treat the absence of IdP logs as proof that a path does not exist.

## 6. Reconciling Approved Policy with Effective Configuration

Two sources must stay separate:

1. **Approved requirement:** the authentication level the organization intends to enforce for subject type, operation, and resource at that time.
2. **Effective configuration:** which policies are enabled, which subjects excluded, which conditions match, and which components enforce them.

If current configuration alone defines the requirement, disabling a policy could make monitoring conclude "MFA not needed". Monitoring must detect drift between the approved baseline and running configuration while properly handling legitimate baseline updates.

Retain policy history, versions, enable/disable states, user/app scopes, and exclusion group changes. When investigating an older event, do not take today's configuration and assume it applied when the event occurred.

In Microsoft Entra, `Not Applied` means the sign-in did not match policy criteria in the described context; report-only evaluates impact before enforcement. Both states must be read alongside scope and actual requirements, never treated as standalone proof that MFA was enforced. [Documentation on sign-in log activity details](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/concept-sign-in-log-activity-details).

Also do not equate "Conditional Access success" with "completed the exact MFA method required for the PAM operation". Check the relevant policy and the evidence the system used.

## 7. Data Sources and Each Source's Responsibilities

A monitoring design should include at least the following data groups within protected scope:

| Source | Contributed Data | Limitations to Know |
|---|---|---|
| Identity system | Methods, outcomes, timestamps, and authentication context | May reuse outcomes; does not reflect all target tasks |
| Config audit | Policy, group, method, and recovery changes | Legitimate changes still require ticket reconciliation |
| PAM | Requests, decisions, grants, leases, sessions, and exceptions | UI state may not match permissions actually provisioned on target |
| Vault/proxy | Credential usage, session opens, target accounts | Needs credential type and visibility scope |
| Target systems | Actual logins and administrative activity | May use shared accounts requiring attribution back to subject |
| Work management | Incidents, changes, owners, permitted windows | A ticket ID alone does not prove a valid exception |
| Monitoring pipeline | Latency, collection errors, dropped events, schema shifts | Missing data can silently disable rules |

Sources must be protected commensurate with their power. If an administrator can modify policy and delete change traces within the same scope without independent reconciliation, event explainability weakens.

Do not send passwords, OTPs, private keys, full tokens, or session cookies into the SIEM for "easy investigation". Use event identifiers, evidence references, and minimal required attributes.

## 8. Illustrative Normalized Event Model

Privileged activity can be normalized to compare different access paths. The example below is not a vendor schema:

```json
{
  "event_id": "evt-lab-517",
  "occurred_at": "2026-12-01T07:20:00Z",
  "ingested_at": "2026-12-01T07:20:18Z",
  "subject": {
    "issuer_id": "idp-lab",
    "subject_id": "user-an",
    "principal_type": "human"
  },
  "action": "privilege-activated",
  "target_scope": "payment-production-status-read",
  "request_id": "PAM-LAB-517",
  "grant_id": "grant-lab-517",
  "pam_session_id": "session-lab-91",
  "expected_policy_version": "pam-auth-policy-v7",
  "effective_policy_reference": "policy-evaluation-lab-72",
  "authentication_evidence_reference": "auth-event-lab-104",
  "exception_reference": null,
  "outcome": "success"
}
```

Subject identifiers should include identity source scope, not only mutable display names or emails. Policy and authentication evidence data must come from verified sources rather than trusting client-sent `mfa_passed: true` flags as reliable conclusions.

Store event occurrence time and log ingestion time separately. This example also does not assume sources will always supply a perfect join key; mappings must be tested and provide representations when uncertain.

Do not treat an arbitrary correlation ID as sole proof. Combine subject ID, app/resource, session, verified references, and temporal relationships. When time-based correlation is unavoidable, note confidence levels and mis-pairing risks when multiple authentications occur close together.

## 9. Evaluating Authentication Evidence for the Exact Operation

For each in-scope activity, determine:

- Which policy requires MFA or a specific authentication level?
- Does evidence belong to the right subject, source, and accepted context?
- Does the method meet requirements, including phishing-resistant requirements if any?
- Does authentication timestamp satisfy freshness at the privileged operation?
- Does a valid exception exist for that exact activity?

Do not infer authentication time from the issuance time of an arbitrary token without understanding semantics. A new token can be issued based on an existing session; it does not prove the user just completed fresh MFA.

Nor should every access require a new prompt event if policy permits reusing results. The goal is complying with authentication requirements, not generating alerts for permitted SSO mechanisms.

If a specific hardware key or user verification is required, a generic MFA flag may not suffice to confirm it. The design must specify which evidence the identity service emits and how PAM interprets it. When data is insufficient to determine, keep an unverified state rather than guessing.

## 10. Detection Rule Categories

### 10.1. Privileged Activity Succeeded with Non-Compliant Evidence

Start from actual privilege grant or usage events, then reconcile against authentication requirements and exceptions. Separate confirmed non-compliant evidence from cases still missing sufficient logs.

Investigation priority scales with observed privilege scope and impact: viewing lab status differs from modifying PAM policies or retrieving sensitive infrastructure admin credentials.

### 10.2. Changes Reducing MFA Scope Followed by Privileged Activity

Monitor policy disabling, switching to report-only mode, editing conditions, or adding subjects to exclusion groups. Link those changes to subsequent privilege grants or usage to assess impact.

Do not search only for the string "disable MFA". A group membership edit or app mapping change can also alter effective scope even while the policy remains enabled.

### 10.3. Expired, Out-of-Scope, or Undocumented Exceptions

Exceptions need subject, resource, operation, justification, authorizing person or policy, start/end timestamps, and compensating controls. Usage outside scope or past expiration must be evaluated as a distinct anomaly.

Do not place all exception accounts onto a permanent alert allowlist. Exceptions remain a flow requiring evidence and reconciliation.

### 10.4. Recovery and Method Changes Before Sensitive Access

Resetting methods, adding new credentials, or altering recovery channels followed by activating privileges may be a valid support flow or warrant investigation. Reconcile support records, actor making changes, identity verification, and subsequent activity.

Do not conclude this is a bypass merely because a new method was used; instead, assess whether the re-issuance and usage chain complied with authorized procedures.

### 10.5. Access Paths Outside Control Points

Reconcile logins and privileged tasks on target hosts against PAM sessions or grants when policy requires going through PAM. Unauthorized direct paths defeat both authentication controls and identity attribution.

Check accounts permitted separate paths by design, such as workloads or emergency accounts, before labeling. Those accounts must still have corresponding controls rather than being unmonitored zones.

## 11. Event Classification Pseudocode

The example below is for rule design, not a query directly executable against vendor logs:

```text
for each successfulPrivilegedEvent e:
    expected = approvedRequirementAt(e.subject, e.action, e.scope, e.time)

    if expected is UNKNOWN:
        emit("coverage-gap", e, reason="expected-policy-unresolved")
        continue

    evidence = resolveTrustedAuthenticationEvidence(e)
    exception = resolveApprovedException(e)

    if expected.requiresMFA is false:
        record("outside-this-MFA-rule", e)
        continue

    if exception.coversExactEvent and exception.isValidAt(e.time):
        emitOrRecord("approved-exception-use", e)
        continue

    if evidence.isMissingOrIncomplete:
        queueRecheck(e, reason="authentication-evidence-pending")
        continue

    if evidence.meetsMethodAndFreshness(expected):
        record("requirement-satisfied", e)
    else:
        emit("control-violation-candidate", e,
             reason="evidence-does-not-meet-requirement")
```

`approvedRequirementAt` uses a baseline with clear history and scope. `resolveTrustedAuthenticationEvidence` must check relationship to subject and activity rather than merely finding the nearest event sharing an IP address.

Rules generate investigation candidates. Confirming a violation requires checking mappings, data semantics, and whether the privilege or task actually succeeded. Conversely, do not delay high-risk alerts solely because a secondary source has not arrived; preliminary alerts with clear evidence status can fire and update later.

Cases not requiring MFA under this rule may still fall under another rule, such as unauthorized baseline changes or workloads using unauthorized credentials. Do not treat `outside-this-MFA-rule` as concluding the entire activity is safe.

## 12. Delayed Logs, Missing Data, and False Alerts

Sources may ship logs asynchronously, update details later, or replay events. Pipelines must handle deduplication, late arrivals, and conclusion updates.

A reconciliation wait window can be used for data types with known latency, though values must rest on actual measurement. Past the deadline with insufficient data, open or escalate a missing-evidence issue; never automatically turn it into "MFA did not happen".

Monitor collection heartbeats, parser error rates, unmapped event counts, and per-source latency. A rule firing zero alerts while a PAM source stopped shipping logs is not a sign of a safe system.

IP addresses, geolocation, or device names are contextual data, not absolute identity join keys. Multiple users can share NAT or VPNs, and one user can change addresses. Use them to aid investigation rather than solely proving who completed MFA for a session.

## 13. Monitoring Emergency Accounts and Exceptions

Emergency accounts may be designed with methods and dependencies differing from routine admin accounts. Do not assume the name `break-glass` means no MFA or exemption from all controls.

Monitor every usage, activation purpose, accountable owner, and post-login activity. Even scheduled drills can trigger alerts and then be triaged as authorized testing rather than dropping events from the system.

Microsoft recommends monitoring sign-in and audit logs for emergency access accounts, alerting on use, and reviewing post-event. Specific authentication policies must follow the chosen architecture; being an emergency account does not imply weak methods. [Guidance on emergency access accounts](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

An exception record must suffice to verify the exact observed activity. For instance, an exception for an account to read status during an incident window does not permit that account to modify authentication policies all day.

After completion, reconcile exception closure, temporary privilege revocation, and handling of used credentials. Do not close only the ticket while exclusion configurations remain active.

## 14. Evidence-Based Investigation and Response

An investigation workflow can follow this order:

1. Confirm subject, operation, resource, and actual success level.
2. Determine authentication requirements applicable at event time.
3. Collect authentication evidence and verify correlation.
4. Reconcile exceptions, recovery, policy changes, and work records.
5. Assess prior/subsequent activity, privilege scope, and accessed data.
6. Classify root cause, execute authorized response, and verify remediation.

Response depends on risk type. It may require pausing new grants, revoking sessions or tokens, rotating exposed credentials, fixing policy conditions, or investigating devices. Do not assume a password reset revokes all sessions across all systems.

Nor should all accounts be automatically disabled from a single log branch missing fields. Response automation needs tested conditions, authorized scope, and rollback paths. For high-severity alerts, prioritize containing impact while preserving necessary data.

After remediation, re-test the exact access path and same operation class that created the gap. Screenshotting "policy enabled" does not prove CLI paths, old sessions, or local accounts are controlled.

## 15. Monitoring Metrics and How to Interpret Them

Useful metrics can include:

| Metric | Meaning to Track |
|---|---|
| Percentage of in-scope activity with classifiable evidence | Monitoring coverage, not merely percentage having logs |
| Count of confirmed control violations | Substantiated gaps; separated from unverified suspicions |
| Open insufficient-evidence cases | Debt in collection, mapping, or investigation capability |
| Exception usage by type and resource | Detecting exceptions becoming routine practice |
| Detection and resolution time | Response capability by severity tier |
| Unreconciled policy scope changes | Drift and configuration governance risk |
| Latency, schema errors, and lost sources | Health of the monitoring pipeline itself |

The denominator must be a well-defined activity set, such as successful privilege activations by users under the evaluated policy. Do not divide violation count by all logins across the entire organization and use a tiny ratio to conclude risk is low.

Display exception counts and insufficient-evidence counts separately. Hiding them from reports without disclosure can make compliance rates look better while blind spots grow.

The number of users enrolled in MFA also does not prove all their access paths enforce MFA. Enrollment reports, enforcement reports, and privileged activity reports answer different questions.

## 16. Lab Detection Test Suite

Test only with authorized accounts, data, and access paths. Use a lab environment or replay test event sets; never disable production MFA just to see if the SIEM alerts.

| Test Scenario | Expected Classification |
|---|---|
| Fresh policy-compliant MFA, PAM grants right privilege | Requirement satisfied |
| Valid policy-permitted reuse of outcome | Does not report bypass simply because no new prompt appeared |
| Policy requires fresh auth, evidence expired, grant succeeds | Violation candidate, verified and concluded per evidence |
| IdP log arrives after PAM log within expected delay | Wait for reconciliation and update state |
| IdP log fails to arrive past handling deadline | Evidence gap, not silently closed as normal |
| User added to exclusion group followed by privilege grant | Correlate change and activity to assess impact |
| Report-only mistaken for enforcement | Drift detected against approved baseline |
| Valid exception used within scope | Exception usage recorded, evidence still retained |
| Expired exception continues granting privileges | Alerted per violation condition |
| Recovery then new key added and sensitive rights used | Investigate recovery chain, not only MFA success |
| Sign-in fails at first step | Not concluded as successful bypass |
| Target has privileged activity unlinkable to PAM | Investigate access path and correlation gap |
| Valid workload without human prompts | Apply subject-type rule rather than misapplying human MFA rule |
| Parser drops all logs due to schema change | Pipeline health alert |

For each test, record inputs, expectations, actual results, detection timestamp, and analyst triage. Test both true alerts and non-alerting cases to prevent operators from ignoring overly noisy rules.

## 17. Practice Building a Complete Rule

Choose a PAM operation in the lab, such as activating simulated production service administration privileges. Define the authentication baseline, permitted exceptions, and data sources proving privileges were granted.

Design the correlation schema, violation-candidate rule, and insufficient-evidence rule. Describe how valid SSO, delayed logs, policy changes, and emergency accounts are handled. Specify who receives alerts, who verifies them, and who holds authority to execute responses.

Prepare three event sequences: one satisfying requirements, one where a grant succeeds with non-compliant evidence, and one with insufficient logs. Outputs must show the system distinguishes all three, preserves supporting evidence for conclusions, and verifies fixing the exact access path after investigation.
