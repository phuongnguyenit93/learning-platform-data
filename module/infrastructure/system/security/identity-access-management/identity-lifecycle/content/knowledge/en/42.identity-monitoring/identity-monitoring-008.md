# Alert Triage in Identity Monitoring and IAM Lifecycle

**Alert triage** is the process of evaluating anomalous signals related to identities and access to determine **confidence, impact, handling priority, and next actions**. The goal is not merely closing alerts fast, but reaching evidence-based decisions: legitimate activity, false positive, monitoring gap, policy violation, or an incident requiring containment.

Example: HRIS confirms a **Leaver** employee, the IdP disabled the account, yet the ERP logs `invoice.approve=PERMIT` from an old session. Looking only at IdP status leads to falsely concluding all permissions were revoked. Triage must cross-reference identity, Leaver effective time, ERP account, tokens/sessions, local roles, and API outcomes. If out-of-policy access persists, revoke it, verify **Deny at the target system**, and record execution times.

This lesson belongs to the **Identity monitoring** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The topic connects **Joiner–Mover–Leaver (JML)** lifecycle management, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and account reconciliation to detect and reduce residual access. **Triage is an assessment and orchestration step, never replacing authentication, authorization, or provisioning.**

## 1. Outputs Triage Must Produce

A sound workflow must establish:

1. Was the alert generated from real data, accurate timestamps, and the right rule?
2. Which **identity, account, workload, application, tenant, resource, and action** are involved?
3. Is the event a behavioral anomaly, policy violation, or collector failure?
4. What were the Joiner/Mover/Leaver status and desired permissions at event time?
5. How strong is evidence of actual action: attempted, Permit, or business side effect?
6. Are there signs of credential exposure, token theft, or privilege escalation?
7. Do impact, confidence, and urgency warrant immediate containment?
8. Which team holds authority to act, and who owns remediation?
9. Post-remediation, is the target state accurate?
10. Which unverified limits and detection improvements must be logged?

**Never close an alert merely because log lines stopped appearing.** Seeing no new requests may mean the user stopped trying or the log pipeline dropped data—it does not prove access was blocked.

## 2. Distinguishing Terminology

| Term | Meaning | Example |
|---|---|---|
| **Signal** | Initial observation | Login failed, role granted |
| **Anomaly** | Deviates from expected pattern or state | New IP, bot calling new API |
| **Alert** | Notification requiring triage | High-risk sign-in |
| **Finding** | Confirmed deviation or missing control | Local role outside IAM |
| **Incident** | Event requiring coordinated security response | Stolen token used to export data |
| **False positive** | Alert not reflecting assumed risk | VPN shifts location |
| **Benign anomaly** | Unusual yet validly grounded | Break-glass drill |
| **Unresolved** | Insufficient evidence to conclude | Missing API authorization logs |
| **Verified closure** | Remediation verified effective | Old credential can no longer call API |

An alert can accurately detect unusual behavior without being an incident. Conversely, **hard violations** like a Leaver receiving API Permit can be severe even when behavior looks routine.

## 3. Alert Sources in IAM

| Source | Signal | Limitation |
|---|---|---|
| **HRIS/partner register** | Contract expiry, Mover, Leaver | Lacks target API state |
| **IdP/Directory** | Logins, MFA, lockouts, group changes | Misses some local sessions |
| **SSO/OIDC/SAML** | Federation, token/session events | IdP logout may not close RP sessions |
| **SCIM/connector** | Create, Patch, Disable, errors | Success does not prove runtime rights |
| **IAM/IGA** | Entitlement requests/approvals | Desired state can drift from observed |
| **Resource server/ERP** | Permit/Deny, business actions | Requires lifecycle correlation |
| **Cloud IAM/PAM** | Privileged grants and activations | Requires checking scope/expiry |
| **Vault/PKI** | Secret retrieval, certificate lifecycles | Misses copied credentials |
| **CI/CD/Kubernetes** | Workload principals and trusts | Requires owner/purpose linkage |
| **SIEM/UEBA** | Behavioral risk, sequence alerts | Depends on coverage, models, data |
| **Reconciliation** | Orphans, excess roles, stale accounts | Does not block access by itself |

**Login Success is AuthN evidence, not AuthZ for every resource.** An account can log in validly yet lack business permissions; or fail new logins yet still hold API-accepted access tokens.

## 4. End-to-End Triage Workflow

```mermaid
flowchart TD
 A[Alert] --> B[Validate source, schema, time, duplicates]
 B --> C[Correlate identity, account, workload, JML]
 C --> D[Enrich entitlement, approval, token, resource]
 D --> E{Impact + confidence + urgency}
 E -->|Active compromise| F[Contain per incident authority]
 E -->|Unclear| G[Investigate and contact owner]
 F --> H[Revoke, reduce, isolate]
 G --> I{Finding?}
 I -->|Benign| J[Close with reason]
 I -->|Violation| H
 I -->|Unresolved| K[Escalate, SLA, missing evidence]
 H --> L[Target readback + negative test]
 L --> M{Verified?}
 M -->|No| K
 M -->|Yes| N[Verified closure + audit]
 J --> O[Detector feedback]
 N --> O
```

**Containment may precede full investigation** if credentials leaked or dangerous impacts are active. Yet for production service accounts, analysts must weigh blast radius and continuity plans where time permits; blind blocking causes outages.

## 5. Validating Alert Quality

Before assessing risk, check:
- **Event time** and **ingestion time**: was the event backfilled or clock-skewed?
- Event ID/correlation ID: did the collector send duplicates?
- Source: IdP, RP, API, or connector—is it within trust scope?
- Schema: are account ID, tenant, action, and reason code complete?
- Detector version: did thresholds/rules just change?
- Coverage: did a region or app stop sending logs?
- Source permissions: does the collector have rights to read all events?
- Log pipeline: are queues backed up or dropping data?
- Secret redaction: did tokens/cookies leak into payloads?
- Source status: did 5xx/timeouts inflate login failures artificially?

A spike after enabling logging may simply reflect **increased coverage**. A log gap may reflect a broken source rather than an attacker stopping.

## 6. Identity Correlation: Identifying the Right Subject

| Field | Meaning | Note |
|---|---|---|
| `identityId` | Canonical identity in IAM | Links HRIS/JML |
| `accountId` | Account at specific app | Must pair with issuer/tenant |
| `principalId` | Machine/cloud identity | Never infer from display name |
| `clientId` | OAuth client | May differ from end-user |
| `workloadId` | Running job/service | Needs dedicated owner |
| `claimedUsername` | Name submitted at login | **Does not prove actor** |
| `authenticatedSubjectId` | Authenticated identity | Only when authn is valid |
| `sessionRef`, `tokenRef` | Masked references | Never hold bearer values |
| `tenantId` | Resource boundary | Prevents cross-tenant confusion |
| `ownerId` | Responsible person/team | May require backup owner |

One person holds regular, privileged, and local SaaS accounts; one workload holds multiple clients/credentials. **Joining solely on email or username is insufficient**, as names change, collide, or get recycled.

## 7. Enriching with the JML Lifecycle

Questions that cannot be skipped:

- **Joiner:** has the identity passed proofing, start date, MFA, and approvals?
- **Mover:** which roles must be added vs removed; did SoD policies change?
- **Leaver:** relationship end time, which secondary accounts, sessions/tokens, and target rights remain?
- **Partner:** are contract/sponsor valid, and which tenants are allowed?
- **Workload:** does the service have an owner/purpose, production dependencies, and retirement status?
- **Session:** were tokens issued pre- or post-event; how do TTL/cache/revocation behave?
- **Authorization:** direct/inherited roles, ABAC resource/environment, and API outcomes?
- **Exceptions:** is there a valid approval, scope, and expiry?

Never equate **successful MFA** with valid entitlements. Leaver users must be denied per policy regardless of trusted devices or low risk scores; Movers must not retain Finance roles merely because sessions have not expired.

## 8. Assessing Severity, Confidence, and Urgency

Tiers like **Critical/High/Medium/Low** help, though no single universal threshold fits every enterprise.

| Criterion | Priority Increases When |
|---|---|
| Privilege | Global admin, IAM policy writer, secret administrator |
| Data | PII, financials, cross-tenant data |
| Lifecycle | Leaver or retired workload still Permits |
| Credential | Token theft, refresh reuse, exposed key |
| Evidence | API Permitted and business action completed |
| Reachability | Multiple resources/tenants affected |
| Urgency | Activity ongoing or spreading |
| Controls | No additional enforcement layers |
| Dependency | Containment affects critical workloads |
| Policy | Operation bypasses SoD or uses expired approvals |

For example, **admin role used post-Leaver** outranks **new IP with valid MFA login and zero odd actions**. When multiple signals derive from the same IP, avoid double-counting weights that inflate severity.

## 9. Building a Timeline and Separating Three Outcomes

```text
T0: HR/owner updates JML or policy takes effect
T1: IAM computes desired state
T2: IdP/SCIM/connector processes
T3: Target account/entitlement changes
T4: Old session/token calls API
T5: PDP decision, PEP enforcement, business outcome
T6: SIEM alert and analyst triage
T7: Containment executed
T8: Negative test shows API Deny
```

Three layers to separate:
- **Policy decision:** PDP returns Permit/Deny or error.
- **Enforcement outcome:** did the PEP actually block or pass the request?
- **Business outcome:** did the action create side effects or fail validation?

A PDP `DENY` log is insufficient if an endpoint bypassed middleware. A PDP `PERMIT` does not prove data changed. Cross-check resource servers and business audits when assessing impact.

## 10. Triaging Login and MFA Alerts

For failed or anomalously successful login alerts, check:
1. Were many accounts tried or just one?
2. Single network source or distributed IPs/ASNs?
3. Bad password, MFA deny, policy block, SSO misconfiguration, or `invalid_client`?
4. Was there a login success right after multiple failures?
5. Did device change, or route via VPN/NAT/remote work?
6. Unusual repeated MFA pushes, recovery, or method downgrade?
7. Post-success role grants, secret reads, or data exports?
8. Valid onboarding wave, deployment, or change?
9. Is the account Leaver, disabled, or privilege-elevated?
10. Do logs cover all endpoints or is telemetry missing?

**Impossible travel or new IPs are signals, not definitive proof.** Password spraying tries few attempts per account, evading per-user failure counters. Triage combines behavior and context.

## 11. Triaging Residual Mover Access

Scenario: employee left Finance yet ERP still grants `invoice.approve`.

1. Confirm employee/identity ID and ERP account ID.
2. Check HR Mover effective time and before/after role status.
3. Read ERP entitlements, including direct grants, groups, and inherited roles.
4. Check SCIM/connector operations, retries, or delayed events.
5. Inspect RP sessions, old JWT claims, role caches, and refreshes.
6. Separate PDP Permit from executed business approval.
7. Check for any exceptions, approver, and expiration.
8. Block unauthorized roles/sessions per authority.
9. Read back and run **negative authorization tests** using test data.
10. Record time-to-deny, owner, and remediation.

**Step-up authentication does not replace revoking old permissions.** The goal is not just granting Analytics roles but **Denying expired Finance operations**.

## 12. Triaging Leaver Access and Residual Tokens

| Access Path | Post-Leaver Verification |
|---|---|
| IdP login | Cannot authenticate anew outside policy |
| Refresh token | Does not mint new access tokens against policy |
| JWT access token | Resource server Denies per mechanism/SLA |
| RP/local session | Cannot execute sensitive actions |
| SaaS local account | Disabled/deprovisioned at target |
| Privileged accounts | Roles/eligibility revoked |
| Personal API key | Revoked if no longer needed |
| Partner integration | Contract, sponsor, and scope still valid |
| Credential custody | Leaver lost vault/CI access |
| Reconciliation | Zero accounts/rights violating desired state |

**SCIM `active=false` does not instantly invalidate every access token and RP session.** Self-contained JWTs can stay valid until `exp` unless resource servers check revocation/state. Disclose residual windows explicitly and measure at APIs.

## 13. Triaging Service/Machine Identities

| Alert | Possibilities and Investigation Questions |
|---|---|
| Rising `invalid_client` | Broken rotation, expired cert, or probed secret? |
| Service client requests new audience | Purpose/deployment shift or credential theft? |
| Old API key used post-rotate | Consumer missed cutover or leaked copy? |
| OAuth grant stays active post-retirement | Which client, tokens, trusts, roles remain? |
| Workload federation subject changes | Are issuer/subject/audience and branch valid? |
| Cloud principal receives admin role | Who granted it, under which policy/approval? |
| Kubernetes ServiceAccount calls odd API | Workload, namespace, and bindings? |
| NHA owner departed | Who took over; what about former owner's vault rights? |

Never default to MFA pushes for cron jobs. **Machine identities** require inspecting issuers, credentials, trusts, principals, tokens, and resource permissions. For production systems, weigh continuity before revoking, though active compromise runbooks may mandate immediate blocking.

## 14. Privileged, SoD, and Break-Glass Alerts

Cross-check:
- Under which approval was the admin role activated via PAM/JIT?
- Do role TTL and scope match the exact app/tenant?
- Did the user self-approve their own request violating SoD?
- Are break-glass incident ID, custodian, and valid reason present?
- Did the privileged session have matching audit and alerts?
- Were IAM policies, vault ACLs, or logging modified?
- Post-emergency, were roles/sessions revoked and post-reviewed?
- Are there unlinked secondary admin accounts?

**Rarely used break-glass accounts are not automatically unneeded**, yet every use must be monitored, bounded, and post-reviewed. Never let MFA completion substitute for business approvals or SoD.

## 15. Authorized Containment Actions

Depending on severity and blast radius:
- Disable accounts at IdP and target apps.
- Revoke refresh tokens, sessions, and access tokens per capabilities.
- Rotate/revoke client secrets, API keys, or certificates at the issuer.
- Remove roles, ACLs, groups, policy bindings, or federation trusts.
- Restrict resources/actions at the PEP for rapid blocking.
- Isolate compromised devices or workloads.
- Mandate re-authentication or step-up per policy.
- Preserve logs, incident evidence, and correlation IDs.
- Deploy controlled replacement identities for essential services.
- Watch for IaC/connectors re-granting permissions.

**Deleting a secret from vault does not revoke copies outside vault. Password resets do not guarantee issued JWTs are invalidated.** Urgent blocks require inspecting both issuers and resource servers.

## 16. Case Schema and Processing States

An illustrative record:

```json
{
  "caseId": "iam-triage-demo-008",
  "alertId": "alert-test-155",
  "detector": "LEAVER_API_PERMIT",
  "ruleVersion": "3",
  "subjectId": "identity-test-77",
  "targetAccountId": "erp-test-18",
  "tenantId": "tenant-test",
  "lifecycleEventId": "leaver-test-71",
  "resourceAction": "invoice.approve",
  "decision": "PERMIT",
  "confidence": "HIGH",
  "severity": "HIGH",
  "ownerTeam": "iam-operations",
  "status": "REMEDIATION_PENDING",
  "verification": "NOT_YET_VERIFIED"
}
```

| Status | Meaning |
|---|---|
| `NEW` | Unassessed alert |
| `VALIDATING` | Verifying source/schema |
| `INVESTIGATING` | Gathering context and evidence |
| `ESCALATED` | Routed to authorized team |
| `CONTAINMENT_IN_PROGRESS` | Reducing ongoing risk |
| `REMEDIATION_PENDING` | Deviation awaiting fix |
| `VERIFYING` | Reading back state and testing Deny |
| `CLOSED_FALSE_POSITIVE` | Risk hypothesis unconfirmed |
| `CLOSED_BENIGN` | Valid activity backed by evidence |
| `CLOSED_VERIFIED` | Remediation and verification complete |
| `UNRESOLVED` | Missing evidence; assigned owner and deadline |

Production cases must include **event time, triage decision, evidence references, remediation actions, approver, and audit**. IDs above are illustrative; never store bearer tokens, cookies, or raw secrets in tickets.

## 17. Reconciliation and Preventing Privilege Resurrection

A logical model:

```text
desired = active_identities + approved_entitlements + valid_workloads
observed = target_accounts + effective_permissions + credential_paths
drift = observed_access_outside_desired_policy
```

This comparison is conceptual: with RBAC, nested groups, and ABAC contexts, compute **effective permissions per resource/action** rather than comparing two role strings.

Cases can uncover:
- Un-disabled local SaaS accounts after Leaver.
- Movers retaining direct grants in ERP.
- Retired service principals whose tokens still Permit.
- Admin roles granted outside approvals.
- IaC/GitOps recreating revoked accounts or roles.
- Credential trusts working after partner contracts expire.
- Stale session caches or old access tokens retaining rights.
- Stale ABAC attributes causing erroneous policy Permits.

Fixes must update the **desired-state source** where needed. Deleting a target grant only for Terraform/connectors to recreate it is unsustainable remediation.

## 18. Verified Closure and Negative Authorization Testing

A permission-revocation case achieves `CLOSED_VERIFIED` only when evidence matches goals:

1. Issuers mint no new credentials/tokens outside policy.
2. Target accounts/roles/ACLs match desired state.
3. Sessions/refresh tokens are handled per tech capabilities.
4. Protected APIs reject actions no longer permitted.
5. Old keys, certs, or trust bindings stop granting access.
6. No IaC/connector jobs auto-regrant.
7. Other valid workloads remain unbroken.
8. Evidence carries timestamps, owner, policy version, and test references.
9. Residual risk windows from JWTs/caches/multi-region are explicitly noted.
10. Follow-up is scheduled if parts remain unverifiable.

**Connector HTTP 200/204 does not prove APIs Deny.** Absence of new request logs likewise does not prove tokens fail. Negative tests must send controlled requests to protected resources, not merely load UI pages.

## 19. Triage Metrics

```text
T0: JML policy effective or dangerous event
T1: Detector alert
T2: Analyst accepts case
T3: Containment takes effect
T4: Unauthorized API action returns Deny

Detection latency = T1 - T0
Triage response = T2 - T1
Containment delay = T3 - T0
Time to deny = T4 - T0
```

These timestamps are **illustrative definitions**; clearly document your system's KPI units. For Leavers, T0 should be relationship/permission expiry; for login anomalies, T0 is event occurrence.

| KPI | Used to Evaluate |
|---|---|
| Median/P95 time to triage | Analyst intake speed |
| High-severity unowned cases | Unassigned critical cases |
| Backlog age | Unresolved aging |
| True/false-positive rate | Detector quality |
| Escalation accuracy | Routing to the right team |
| Time to contain | Risk-reduction latency |
| Time to deny | Permission loss at API |
| Verified closure rate | Share with readback/tests |
| Reopen rate | Incomplete remediation |
| JML residual access | Mover/Leaver leftover rights |
| Telemetry freshness | Source recency and coverage |

Never optimize **Closed alerts per hour** by rushing closures without checking real permissions.

## 20. Escalation and Accountability

| Role | Expertise |
|---|---|
| IAM/IGA team | JML events, identity correlation, desired entitlements |
| IdP/SSO administrators | Authentication, MFA, federation, issuers |
| App/resource owners | Local roles, API authorization, data |
| SOC/Incident Response | Credential compromise, active abuse |
| PAM/Cloud Security | Privileged grants, cloud roles, key custody |
| Platform/SRE | CI/CD, workload identities, availability |
| HR/Partner governance | Employment and contract status |
| Privacy/Legal | Sensitive data and applicable obligations |

Escalation must define **owners, SLAs, handoff evidence, and decision authorities**. If a service account owner departed, reassign to backup owners or responsible ops teams rather than leaving cases orphaned.

## 21. False Positives, Benign Activity, and Tuning

Scenarios to recognize:
- VPNs/proxies shifting IPs and geolocation.
- Onboarding waves generating login retries.
- Broken secret rotations causing `invalid_client`.
- New deployments changing workload API calls.
- DR drills using rarely active break-glass accounts.
- Maintenance windows with valid privileged elevations.
- SIEM backfills creating ingestion-time spikes.
- Bad SSO metadata causing simultaneous login failures.
- Valid rehires requiring lifecycle-version separation.
- Policy updates generating legitimate Deny surges.

When closing benign/false positives, record **basis, reviewer, rule version, and tuning proposals**. Any exceptions need scope and expiry. Never disable post-Leaver Permit detection rules globally just to reduce alerts.

## 22. Privacy and Protecting Evidence

Alerts may hold HR data, IPs, behaviors, privileged resources, and token references. Require:

1. Data minimization: collect only fields needed for triage.
2. Stable IDs and pseudonymization where possible.
3. Role-based access over case/audit exports.
4. Encryption in transit and at rest.
5. Integrity protection, retention, and legal holds.
6. Auditing access to cases and logs.
7. Never logging passwords, OTPs, session cookies, bearer tokens, API keys, or private keys.
8. Redacting at the source before shipping to SIEM when feasible.
9. Distinguishing claimed usernames from authenticated actors.
10. Avoiding attributing personal blame when correlation is weak.

**An alert containing a raw access token is its own security risk**, not an acceptable debugging aid.

## 23. Triage Workflow Test Matrix

| Scenario | Expected |
|---|---|
| Password spraying across accounts | Correlate by source and account dispersion |
| VPN produces impossible travel | Inspect context, avoid automatic verdicts |
| MFA fatigue | Escalate and protect sessions |
| SCIM deprovision succeeds yet local role stays | Do not close; read back target |
| Mover carries stale JWT role | Old API actions Deny within SLA |
| Leaver disabled at IdP yet ERP session Permits | Confirmed violation, containment |
| Unexpired JWT after revocation | Document residual window and verify enforcement |
| Service secret rotation failure | Triage deployment/issuer before mass disablement |
| Old key used after service retirement | Locate consumer/compromise |
| Break-glass used in valid incident | Post-review, not malicious by default |
| Privileged role granted outside workflow | Check policy/approval/SoD |
| Collector drops logs | Telemetry-gap case |
| Late or duplicate event | Use event time and event ID |
| Credential inside audit payload | Redaction failure |
| IaC regrants permission | Reopen case and fix desired state |
| Target API still Permits after HTTP 204 | Verified closure fails |
| Rehired account | Check identity/lifecycle version |
| Orphan service account | Assign owner and investigate dependencies |
| Active user lacks role despite MFA success | AuthZ still Denies |
| Alerts stop yet API untested | Insufficient evidence for verified closure |

Use **test identities, synthetic events, and test data**; never manipulate real user credentials or simulate dangerous attacks in production merely to test detectors.

## 24. Triage Workflow Pseudocode

```text
function triage(alert):
    validate_source_schema_time_and_duplicates(alert)

    if telemetry_missing:
        create_quality_case(owner, deadline)
        return UNRESOLVED

    identity = correlate_stable_ids(alert)
    context = enrich(JML, approvals, entitlements, owner, workload)
    priority = assess(impact, confidence, urgency)

    if active_compromise_likely(priority):
        execute_authorized_containment()

    evidence = collect_issuer_target_and_api_state()
    decision = investigate(alert, context, evidence)

    if decision == CONFIRMED_VIOLATION:
        remediate_and_reconcile()
        require_target_readback_and_negative_test()
    else if decision == BENIGN:
        record_reason_and_detector_feedback()
    else:
        escalate_with_owner_and_deadline()
```

This is **pseudocode**, not production logic. Automation requires least privilege, blast-radius controls, and safeguards preventing a low-confidence alert from auto-disabling mass accounts.

## 25. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Reading title and risk score only | Lacks basis | Correlate and investigate sources |
| Treating claimed username as logged-in actor | Wrongful blame | Authenticated subject ID |
| Treating Login Success as allowing every action | Conflates AuthN/AuthZ | API authorization checks |
| Assuming IdP disable revokes all sessions | Residual access | RP/token/target tests |
| Inspecting direct roles only | Misses inherited rights | Effective permissions |
| Ignoring JML effective timestamps | Misjudged state | Lifecycle timeline |
| Locking every anomaly | False positives/outages | Risk-based containment |
| Leaving NHA unowned | Cases sit unaddressed | Ownership inventory |
| Mixing `invalid_client` with bad passwords | Wrong root cause | Flow classification |
| Trusting SCIM HTTP success | Local roles persist | Target readback |
| Not fixing IaC | Permissions resurrect | Desired state reconciliation |
| Closing because alerts stopped | Does not prove Deny | Verified closure |
| Not monitoring collectors | Missed incidents | Telemetry health |
| Logging tokens in tickets | Secret leaks | Redaction |
| Omitting policy versions | Hard to audit | Versioned evidence |

## 26. Analyst Checklist

- [ ] Validate source, rule version, event time, and ingestion lag.
- [ ] Distinguish missing, duplicate, and schema-invalid events.
- [ ] Identify identity/account via stable ID, issuer, and tenant.
- [ ] Separate claimed from authenticated subjects.
- [ ] Identify human, privileged, partner, or machine identity.
- [ ] Check JML effective time, owner, and purpose.
- [ ] Check roles/groups/ACLs and nested/inherited permissions.
- [ ] Check approvals, exceptions, incidents, and valid changes.
- [ ] Inspect sessions/tokens, credentials, trusts, and API audiences.
- [ ] Check PDP decisions, PEP enforcement, and business outcomes.
- [ ] Assess severity by impact, confidence, and urgency.
- [ ] Execute containment within proper authority and scope.
- [ ] Escalate with owner and deadline.
- [ ] Read back at issuer and targets post-remediation.
- [ ] Run negative API tests when proving Deny is required.
- [ ] Verify IaC/connectors do not regrant.
- [ ] Document cache/token TTLs and unverifiable portions.
- [ ] Never store raw credentials in cases.
- [ ] Close with evidence, timestamps, and reviewer.
- [ ] Submit feedback to improve detections.

## 27. Self-Check Questions

**Scenario A:** IdP blocks a Leaver's login yet ERP Permits `invoice.approve`. What must be done? **Triage ERP sessions/tokens/local roles, contain, and verify API Deny**, rather than closing because IdP shows disabled.

**Scenario B:** Login from a foreign IP after a user enables VPN. Definitely an attacker? **No.** Check device, MFA, session, and related actions.

**Scenario C:** SCIM returns HTTP 204 for revoke, yet SaaS retains admin roles. Is the case verified? **No**, remove permissions at SaaS and read back.

**Scenario D:** Service client logs `invalid_client` after rotation. Should MFA pushes be sent to the bot? **No**, check issuer, secret/cert, deployment, and owner.

**Scenario E:** PDP logs Deny yet an endpoint bypassing PEP still processes requests. What is this? **Enforcement failure**, requiring backend remediation.

**Scenario F:** Zero requests appear after revocation. Can we conclude old tokens cannot be used? **No**, negative tests or equivalent proof are required.

**Scenario G:** Terraform recreates a role after IAM revoked it. How to fix? **Fix the desired configuration, check event versions, and reconcile**.

**Scenario H:** A user completes step-up MFA yet lacks a role. Should access be granted? **No**, authentication assurance never replaces authorization.

## Key Takeaways

**Alert triage in IAM** is the chain of **validating signals → correlating identities/JML → enriching entitlements and context → prioritizing risk → investigating/containing → target readback and negative authorization testing → evidence and closure**. Separate **AuthN, AuthZ, provisioning, and tokens/sessions**, curbing false positives without missing **post-Leaver Permits, post-Mover stale rights, privileged grants, and residual service identities**. Coordinate **IdP/SSO, SCIM, RBAC/ABAC, service/machine identities, auditing, and reconciliation** to assign clear accountability and **prove revocation took effect at target systems**.
