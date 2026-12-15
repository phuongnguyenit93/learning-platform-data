# On-Call IAM: Shift Operations, Incident Triage, and Identity Lifecycle Protection

## 1. What Is On-Call IAM and Why Is It Needed?

**On-call IAM** is an operational duty rotation enabling the **Identity and Access Management (IAM)** team to receive, evaluate, coordinate, and resolve identity, authentication, authorization, or access-revocation situations outside regular business hours. On-call responders do far more than "unlock accounts"; they protect systems when the IdP fails, credentials leak, provisioning breaks, or departed users retain permissions.

Within the **IAM operations** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, on-call ties into the entire **Joiner–Mover–Leaver (JML)** lifecycle—from identity verification, account creation/granting, and role-transfer updates through departure revocations. Shifts must understand dependencies across **Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, service accounts, PAM, auditing**, and prioritize minimizing **residual access**.

Three key outcomes of a well-run shift:

1. **Availability:** legitimate users and critical workloads authenticate/access per policy or via pre-approved emergency continuity plans.
2. **Security:** invalid permissions are blocked promptly; incidents are never "fixed" by turning off MFA, granting broad permissions unconditionally, or reactivating departed staff.
3. **Traceability:** every decision has an accountable owner, timestamp, incident ID, technical evidence, escalation path, and follow-up status.

**After this lesson, you can** structure Primary/Secondary rotations, build pre- and post-shift checklists, triage IAM alerts, classify P0–P3 by impact/risk, execute JML/SSO/provisioning/credential runbooks, and hand off open incidents without losing context.

> **Note:** Priority tiers, SLAs, response times, and alerting schemes here are reference models only. Live systems must follow organizational SLAs/SLOs, security policies, staffing structures, and tooling; never treat illustrative examples as universal mandates.

## 2. Scope of an IAM On-Call Shift

### 2.1. Typical On-Call Duties

| Category | Signals | Handling Goal |
|---|---|---|
| **IdP/SSO** | Mass login failures, OIDC/SAML failures, MFA provider down | Isolate fault, restore policy-compliant authentication |
| **Directory/account** | Account lockout storms, directory replication errors, wrong active flags | Pinpoint source, avoid mistaken unlocks |
| **Provisioning** | SCIM/API 401/403/409/429/5xx responses, queue backlogs | Restore sync, read back actual state |
| **JML Joiner** | New hire lacks account or essential permissions | Provision right roles after identity proofing/approval |
| **JML Mover** | Missing new rights, unrevoked old rights, SoD conflicts | Fix grant/revocation deltas, reduce residual access |
| **JML Leaver** | Departed staff/contractor stays active in SaaS, retains sessions/tokens | Prioritize blocking access paths and verifying |
| **Access compromise** | Credential exposure, suspicious logins, abused tokens or admin roles | Containment, coordinate SOC, and revoke |
| **Privileged/emergency** | PAM/JIT broken, break-glass needed for system recovery | Approved, bounded activation and post-review |
| **Service identity** | Workload fails token fetch, secret rotation causes outage | Safe recovery without using personal admin |
| **Audit/compliance** | Missing critical IAM logs, out-of-band permission edits | Preserve evidence, assign owners, and escalate |

### 2.2. Actions On-Call Must Never Take Unilaterally

- Self-granting admin permissions or skipping approvals because a ticket says "urgent."
- Re-enabling accounts marked **Terminated, Suspended, or under security hold** without valid orders from authoritative sources.
- Disabling MFA, Conditional Access, OIDC/SAML signature verification, or auditing tenant-wide to clear errors.
- Using someone else's password, OTP, recovery code, or token to "test," or asking users for credentials over chat.
- Bulk-deleting data/accounts without checking retention, legal holds, workload dependencies, and approvals.
- Altering shared policies outside on-call authority and incident/change boundaries.

When facing out-of-authority scenarios, on-call's job is **authorized containment, evidence preservation, and escalating to the right owner**—not forcing every task through at all costs.

## 3. Dependency Architecture to Master While On-Call

~~~mermaid
flowchart LR
    HR[HRIS / Sponsor] --> EVT[Joiner - Mover - Leaver Events]
    EVT --> IAM[IAM Orchestrator]
    POLICY[RBAC / ABAC / Approval] --> IAM
    IAM --> IDP[IdP / Directory]
    IDP --> MFA[MFA / Risk Engine]
    IDP -->|OIDC / SAML SSO| APP[SaaS / Internal Apps]
    IAM -->|SCIM / Connector| APP
    IAM --> PAM[PAM / JIT / Break-glass]
    IAM --> WORK[Service Accounts / Workloads]
    APP --> LOC[Local Role / Token / Session]
    IDP --> LOG[Audit / SIEM / Monitoring]
    APP --> LOG
    PAM --> LOG
    WORK --> LOG
    LOG --> PAGE[Alert Routing / On-call]
    PAGE --> IC[Primary / Secondary / SOC / SRE]
~~~

**Distinguish two primary flows:**

- **Authentication:** IdP/SSO/MFA verifies the user and issues tokens or assertions, then the app creates a session. SSO success does not guarantee the user was provisioned or holds right permissions in the app.
- **Provisioning/authorization:** JML, RBAC/ABAC, and SCIM/APIs create/remove accounts, groups, roles, and entitlements at targets. Connector `2xx` responses do not guarantee roles or sessions updated; **read back actual state** and verify **effective access** as needed.

This determines escalation routing: an IdP outage breaking authentication across many apps differs from **one SaaS returning 403** after the IdP issued a valid token; a user blocked for lacking a role differs from a user blocked by a security policy working as intended.

## 4. Shift Organization: Primary, Secondary, and Collaborating Roles

| Role | Responsibility | When to Escalate/Hand Off |
|---|---|---|
| **Primary On-call IAM** | Acknowledge pager, validate signals, triage, open incidents, run authorized playbooks | Out of scope, unverifiable, or high risk |
| **Secondary / Backup IAM** | Technical backup, cover if Primary misses ACK, peer-check sensitive edits | Primary overloaded, lacks permissions, or needs second pair of eyes |
| **Incident Commander (IC)** | Coordinate major incidents, set severity, comms, and state transitions | Multi-system, multi-team impact, or emergency changes needed |
| **SOC / Security Duty** | Verify attacks, preserve evidence, direct security containment | Credential leaks, account takeover, or anomalous activity |
| **SRE/Platform/Network** | Investigate infra, DNS, TLS, directories, queues, API availability | Root cause lies outside IdP config or is a platform outage |
| **Application Owner** | Inspect local accounts, roles, sessions, API keys, business impact | SCIM insufficient for revocation or app reports wrong rights |
| **HR / Contractor Sponsor** | Confirm identity origin, JML type, effective date, eligibility | Determining Leavers, Movers, rehires, or source errors |
| **PAM / Privileged Access Owner** | Manage privileged accounts, break-glass paths, privileged sessions | Controlled admin restoration needed |

### 4.1. Never Let One Person Both Request and Approve Privileges

For sensitive changes, preserve **separation of duties (SoD)** per policy: operators cannot self-approve by default. After hours, pre-define alternate approval channels (IC, Security Duty, app owner, or delegated duty approver) to avoid "nobody's around so I'll self-approve."

### 4.2. Out-of-Band Communication Paths

Runbooks must include phone/on-call bridge channels and escalation directories that work **even when IdP/SSO/corporate email fail**. Never store all recovery procedures solely inside a wiki gated behind the very IdP that could go down. Backup copies must protect readability, secrets, and undergo testing.

## 5. Designing On-Call Schedules and Shift Handover Principles

### 5.1. What Schedules Must Specify

- Shift windows with **explicit timezones**, holidays, and leave coverage; avoid UTC confusion.
- Separate **Primary** and **Secondary**, plus fallback plans if both are unreachable.
- Responsibility boundaries between IAM and SOC/SRE/Support.
- After-hours callout criteria, priority apps/states, and workload caps.
- Ownership of **open** incidents across shift boundaries.
- Primary and backup paging channels; how alert delivery to responders is confirmed.
- Handoff templates and locations for runbooks, dashboards, inventories, and access policies.

Never post personal contact numbers or security schedules in public channels. Restrict full schedules and emergency access guides to those needing them.

### 5.2. Pre-Shift Readiness Checklist

1. Confirm shift assignment, backup responder, contact methods, and duty scope.
2. Verify **normal** IAM access to dashboards, logs, and tickets; do not keep standing admin purely for on-call.
3. Safely verify pager/ack routing, incident bridge links, and Secondary contact lines.
4. Check IdP/SSO/MFA, SCIM provisioning, JML backlog, PAM, secret manager, and log pipeline dashboards.
5. Review open incidents, recent changes (IdP signing keys, policies, connector credentials, SCIM mappings), maintenance windows, and upcoming deployments.
6. Confirm **runbooks and emergency access paths** are reachable; never trigger break-glass to "test" outside approved exercises.
7. Review open target/owner exceptions, pending Leaver revocations, privileged drifts, and due deadlines during the shift.
8. Log baseline status and handed-over risks.

### 5.3. End-of-Shift Minimum Handoff

A shift ends only when the incoming responder **acknowledges** receipt of open items—especially incomplete Leaver revocations or open admin exceptions. Never drop a quick chat note and log off.

| Handoff Item | Example Content |
|---|---|
| Incident/ticket | ID, severity, owner, status, open timestamp |
| Impact | Which IdP region, apps, user groups affected |
| Known facts | Source data, symptoms, log/event IDs, uncertainties |
| Actions taken | Containment, rollbacks, retries, revocations, approvers, evidence |
| Residual access/exposure | Targets, sessions/tokens/credentials, risk tier, deadlines |
| Next steps | Who does what, next check time, escalation conditions |
| Contacts | App owners, IC/SOC/SRE, and backups |

## 6. Alert Routing and Signal Classification

### 6.1. IAM Alert Sources

| Source | Actionable Alerts | False-Positive Risks |
|---|---|---|
| **IdP sign-in logs** | Login failure spikes, MFA errors, token issuance failures | Users mistyping passwords, traffic shifts |
| **SAML/OIDC app telemetry** | Invalid signature, redirect mismatch, callback errors | Single app broken after release |
| **SCIM/API connectors** | Rising retries, HTTP 4xx/5xx/429, queue lag | Scheduled vendor rate limits |
| **JML orchestrator** | Un-deprovisioned Leaver, Mover retaining old rights | Delayed source events or mapping updates |
| **PAM/SOC** | Unexpected admin role, break-glass use, suspicious session | Approved drill missing event tag |
| **Directory** | Account lockout storm, replication lag, credential backend timeout | Scheduled job holding stale secret |
| **Secret manager/workloads** | Failed key rotation, token exchange 401/403, unusual secret reads | Workload deploying new version |
| **Reconciliation/access reviews** | Orphan accounts, excess entitlements, expired guests | Broken ID mapping, valid infrequent workload |

### 6.2. Preventing "Pager Fatigue"

Never page P0 for one user mistyping a password. Alerts need **baseline-calibrated thresholds**, time windows, scope, impact likelihood, and data quality filters. Low-urgency events can queue for business hours; high-risk security alerts maintain dedicated escalation routes.

Suggested tiering:

- **Page immediately:** active suspected admin compromise, urgent Leaver accessing sensitive data, widespread SSO outage, critical privilege revocation failure, anomalous break-glass use.
- **Page by impact:** SCIM backlog breaching JML deadlines, widespread MFA outage, connector down for essential apps.
- **Ticket/queue:** owned low-sensitivity drift, isolated user lockouts, periodic reviews without abuse signs.

Paging routes must separate **system availability failures** from **security detections**; when an event spans both availability and suspected attacks, IAM and SOC co-coordinate.

## 7. Severity: Priority Tiers and Escalation Decisions

| Reference Tier | Typical Scenario | Initial Action |
|---|---|---|
| **P0 / Critical** | Widespread IdP stops minting sessions for key services; admin takeover; urgent Leaver retaining active sensitive rights | Urgent ACK, engage IC/SOC/SRE per protocol, immediate authorized containment |
| **P1 / High** | MFA failure hitting multiple teams; Mover retaining old admin violating SoD; key SaaS deprovision failure | IAM + target owner handle as priority, monitor until verified |
| **P2 / Medium** | Single SAML app breaks post-cert swap; Joiner group missing role disrupting work | Triage, fix config/provisioning via change, verify and update users |
| **P3 / Low** | Isolated user lockout or owned drift lacking immediate security impact | Support ticket or business-hours queue |

**Note:** the table is illustrative, not mandatory response times. Severity combines **business impact, security impact, affected user/resource counts, data sensitivity, JML effective time, and ongoing unauthorized access likelihood**.

### 7.1. When to Upgrade Severity?

Escalate when spotting privilege escalation, exfiltration, suspected IdP signing key exposure, live Leaver sessions, single-app errors spreading tenant-wide, fixes triggering new outages, or broken break-glass paths. Never stay at P2 simply because the initial ticket said P2.

### 7.2. When to Downgrade Severity?

Downgrade only after containment evidence shows bounded impact—not merely because "tickets slowed down." **Service availability may recover** while **security remediation** remains open; retain child issues with clear owners/deadlines.

## 8. SOP-OC01 — Receiving Pages, ACKing, and Building Timelines

**Trigger:** pager, alert manager, support escalation, or urgent incident call from SOC/owners.

**Owner:** Primary IAM; Secondary assumes duty if Primary misses ACK per policy.

1. **ACK** in the on-call tool and record receipt time; inspect exact alert rule, target, window, and graphs.
2. **Verify validity:** real infra failure, affected users, or noisy telemetry? Never hammer logins on real user accounts causing lockouts.
3. **Open/attach incident:** avoid duplicate incidents for one root cause; bind `incident_id` and correlation/request IDs.
4. **Scope blast radius:** region, tenant, apps, user cohorts, service identities, privileges, data classes.
5. **Identify start time and recent changes:** IdP deploys, signing key rotations, policies, DNS, directories, SCIM, HR events, and PAM edits.
6. **Classify technically:** IdP/SSO, MFA, directory, SCIM/provisioning, authorization, credentials, cloud IAM, or JML source.
7. **Assess Security:** active Leaver, suspected exposed tokens/credentials, anomalous admin grants, or abuse signs?
8. **Assign severity and notify backup/IC/SOC/SRE/owners** per escalation matrix.
9. **Preserve evidence:** event IDs, timezone-aware timestamps, redacted logs, before/after states. Never paste tokens, cookies, passwords, OTPs, or sensitive HR details into tickets.
10. **Send initial status:** state confirmed facts, known scope, containment steps, unknowns, and next update cadence per org policy.

### 8.1. Minimum Timeline Template

~~~yaml
incident_id: IAM-ONCALL-EXAMPLE-901
timezone: Asia/Ho_Chi_Minh
event_type: SSO_FAILURE
first_observed_at: "2026-11-23T21:10:00+07:00"
alert_fired_at: "2026-11-23T21:11:00+07:00"
primary_ack_at: "2026-11-23T21:12:00+07:00"
scope:
  tenant: corporate-idp
  applications:
    - employee-portal
    - payroll-app
observed_symptoms:
  - oidc-token-endpoint-timeout
  - signin-new-session-failure
initial_severity: P1
owner: iam-primary-oncall
escalation:
  - sre-platform-oncall
  - soc-duty-officer
evidence_refs:
  - idp-signin-event-904
  - app-trace-211
status: INVESTIGATING
~~~

This is a mock example containing no secrets. Keep "facts" separate from "hypotheses"; never declare "IdP down" when only one application reports login errors.

## 9. SOP-OC02 — Five-Question Triage Workflow

1. **Who is affected?** Single account, role, application, region, full tenant, or service accounts?
2. **Where in the chain did it fail?** HR event, provisioning, IdP auth, MFA challenge, OIDC/SAML, app authorization, or API resource?
3. **What is the desired state?** Is the user Active/Mover/Terminated? What roles apply per RBAC/ABAC? Approvals/expiries/SoD?
4. **What are actual and effective access?** Account active, direct/inherited roles, local grants, live sessions/tokens, or API keys?
5. **What is the safe risk-reduction path?** Controlled retry, mapping fix, target revocation, approved emergency runbook, SOC escalation, or pausing provisioning?

### 9.1. Quick Diagnostic Matrix

| Symptom | Where to Read | Preliminary Conclusion & Owner Routing |
|---|---|---|
| All apps time out SSO | IdP health, network/DNS/TLS, MFA, directory | IAM + SRE/IdP owner |
| Only one app fails redirect | OIDC redirect URI, SAML ACS, cert, metadata | IAM + application owner |
| IdP login succeeds, app says user missing | SCIM provisioning, app account mapping | IAM connector + app owner |
| App returns 403 while user exists | RBAC/ABAC, claims, policies, local roles | App owner + IAM policy |
| Simultaneous lockouts across users | Retry source, stale credentials, SOC telemetry | IAM + SOC/Platform |
| Leaver stays active in app | HR state, IdP, SCIM revoke, local login/tokens | IAM + app owner + SOC if sensitive |
| Secret/service principal returns 401 | Vault rotation, tokens/credentials, scopes, trusts | Platform/Workload owner |
| Break-glass used off-schedule | PAM events, approvals, sessions/actor | PAM + SOC |

Never apply one hammer to every "Access denied." A **policy-compliant 403** is no reason to grant admin; an **expired connector secret 401** cannot be fixed by stripping user MFA.

## 10. SOP-OC03 — After-Hours IdP/SSO/MFA Incidents

### 10.1. Isolation

1. Inspect **sign-in logs** by request/correlation ID, failure code, timestamp, and app.
2. Contrast fresh logins with existing sessions; apps may still run on old cookies/tokens.
3. Test **another app sharing the IdP** via an authorized test account to separate platform faults from app bugs.
4. Check network/DNS/TLS, issuer, endpoints, JWKS/signing keys/certificates, SAML metadata, directories, and MFA providers.
5. Inspect recent changes: cert rotations, client secrets, Conditional Access, app registrations, clock skew, policy mappings.
6. For login failure spikes, coordinate with SOC to check password spraying/credential abuse rather than assuming an outage.

### 10.2. Layer-Specific Recovery

| Fault Layer | Approach |
|---|---|
| Network/DNS/TLS | SRE/Network owner restores connectivity via approved change; never disable TLS checks |
| Directory/backend | Inspect health/replication/password validation and account origins |
| MFA | Check provider/policies, use identity-proofed recovery; never disable MFA tenant-wide |
| OIDC | Check redirect URI, client auth, issuer, audience, signing keys, sessions |
| SAML | Check ACS, entity ID, audience, signatures/certs, assertion validity |
| App authorization | Verify SCIM user/role, groups, RBAC/ABAC, direct grants, stale sessions |
| IdP regional outage | Invoke tested failover/continuity plans; requires IC/Security and audits |

**Never** disable JWT/SAML signature, issuer, audience, or expiration checks just to cut login errors. If break-glass is required, follow emergency SOPs and verify revocation post-incident.

### 10.3. Service-Branch Closure Milestones

Canary fresh logins comply with policy → MFA and claims accurate → apps mint sessions and execute valid actions → error alerts normalize → process remaining JML backlog. Never declare IAM fully recovered merely because logins succeed while Leavers remain unrevoked.

## 11. SOP-OC04 — Handling Provisioning/SCIM Failures

**Signals:** FAILED jobs, stuck queue events, SCIM 401/403/409/429, 5xx or timeouts; users missing roles or holding accounts despite JML updates.

### 11.1. Four-Layer Inspection

1. **Source:** did HRIS/sponsor emit the right person, source version, effective time, and approvals?
2. **Policy:** are RBAC/ABAC mappings, SoD, role catalogs, or attributes broken?
3. **Connector:** was the request sent, correlation ID, status, retry count, API permissions?
4. **Target:** what are actual account/role/group/direct grants/sessions? API responses never replace readbacks.

### 11.2. Common Error Matrix

| Error | On-Call Decision |
|---|---|
| `400/422` | Bad payload/schema or business rule; route to owner to fix mapping/source; never infinitely retry same payload |
| `401/403` | Missing connector credential/scope; fix via vault/approved change; never widen permissions carelessly |
| `404` | Missing resource or wrong ID; check immutable mapping, readback before create |
| `409` | Identity/unique field collision; never merge accounts solely on email |
| `412` | ETag/version mismatch if target supports; re-read then recompute diff |
| `429` | Rate limit; honor `Retry-After`, bounded jittered backoff |
| `5xx/timeout` | Request outcome unclear; mark `UNKNOWN` and reconcile before retrying |
| `2xx yet permissions drift` | Async job, mapping, cache, local role, or nested group; check effective access |

### 11.3. Safe Retry Conditions

- Enforce `event_id`, `subject_id`, and `source_version` to guard against duplicates/out-of-order delivery.
- Stale Joiner/Mover events must never **re-enable newer Leavers**.
- On create timeouts, read actual state before POSTing potential duplicate accounts.
- Enforce retry budgets; over-budget failures move to owned, deadlined exceptions—especially Leavers.
- Never replay entire workflows causing already-VERIFIED targets to receive duplicate grants.

## 12. SOP-OC05 — Urgent JML During Shifts

### 12.1. Joiner: Accurate Rights Over "Account Exists"

New hires may face blocked onboarding due to IdP, MFA enrollment, or SCIM. On-call:

1. Confirm HR/sponsor, effective date, and identity proofing.
2. Separate apps mandatory during the shift from those deferrable to business hours.
3. Verify IdP, SSO, SCIM accounts and entitlements; never create local admins or grant unapproved roles.
4. If special onboarding is required, run an approved exception workflow with scope and expiry.
5. Post-recovery, reconcile duplicate accounts and manual grants; close once mandatory targets are VERIFIED.

### 12.2. Mover: Handle Both New and Old Permissions

Example: employee moves Support → Finance; Finance grants `finance-reader` while Support fails to drop `support-editor`.

On-call must check:

- Latest Mover event and effective date.
- `KEEP` / `GRANT` / `REVOKE` / `REVIEW` deltas.
- SoD and approvals for any temporary transition overlap.
- Groups, direct roles, inherited roles, and sessions/tokens in both old and new apps.
- That revocation is VERIFIED—not just an IdP group rename.

**Never** report Mover complete when a user accesses Finance while still reaching out-of-duty Support data.

### 12.3. Leaver: Prioritize Residual Access Containment

Once HR or contractor sources confirm an effective Leaver, on-call prioritizes:

1. Verify exact immutable subject ID, source, and effective time to avoid locking the wrong person.
2. Block IdP/SSO/VPN/PAM and controllable central entry points within authority.
3. Revoke across **SaaS, cloud, app-local accounts**, PATs/API tokens, SSH keys, and refresh tokens/sessions where supported and applicable.
4. When connectors fail, use **delegated** target operations with evidence; never wait for SCIM recovery before blocking local logins.
5. Guard against stale jobs re-enabling accounts by updating desired state/lifecycle guards.
6. Any unverified target stays `EXCEPTION_OPEN` with owner, risk, deadline, and interim containment.
7. Report fully offboarded only once mandatory paths verify per policy.

### 12.4. Contractors, Guests, Shared Accounts

Guests/B2B and contractors may **lack employee-style HR records**. On-call must verify sponsors, contract end dates, and app permissions; never delete valid guests merely for missing HRIS rows. For shared/legacy accounts, engage owners/PAM to preserve accountability and control credentials.

## 13. SOP-OC06 — Exposed Credentials, Account Takeover, and Anomalous Privileges

**Trigger:** secret scanner, user phishing report, anomalous logins, leaked PAT/API keys, lost service account keys, unapproved admin role grants.

**Shift focus:** authorized containment, preserving evidence, escalating suspected compromises to SOC. On-call never declares "safe" solely from a password reset.

### 13.1. Steps

1. Open an incident and classify the credential: password, refresh/access token, PAT, API key, SSH/private key, MFA recovery, or signing key.
2. Identify issuer, owner, apps/resources, scope, exposure window, and impact.
3. **Never paste secret/token values into tickets or chat**; use IDs, key fingerprints, and audit references.
4. Under SOC direction/delegated authority, disable/revoke at the **exact issuer or target**. IdP password resets rarely invalidate independent PATs/sessions.
5. Audit issued tokens/sessions, derived credentials, MFA methods, OAuth consents, new admin grants/roles, and local persistence.
6. If service secrets need rotation, coordinate owners/workloads, secret manager, and rollout plans to minimize disruption.
7. Verify old credentials fail per target mechanics and effective access aligns with desired state.
8. Keep timelines and evidence for SOC; assign owners to investigate data exposure and recurrence.

### 13.2. Never Turn a Security Incident Into a "Password Reset Ticket"

Phishing can yield account takeover where attackers added MFA factors, minted tokens, or granted rights to other accounts. Password resets address only one slice. Coordinate with SOC to examine **post-compromise spawned grants** and non-SSO tokens/sessions.

## 14. SOP-OC07 — Account Lockouts and Local Auth Failures

Single-user lockouts are rarely P0s; widespread lockouts may signal stale credentials, bots/attacks, or directory faults.

1. Verify requester via identity proofing, account, and JML status.
2. Locate lockout source: user typo, device/mail client caching old passwords, automation, VPN, directory, IdP MFA/risk policy.
3. Check multi-account/IP patterns for password spraying/compromise; engage SOC as needed.
4. **Never unlock** Terminated/Suspended/security-held accounts merely on Help Desk request.
5. For valid users, resolve retry sources before or alongside authorized unlocks to prevent instant re-locks.
6. If credential exposure is suspected, run incident response and revoke sessions/tokens instead of merely unlocking.
7. Confirm valid sign-in success and accurate roles; audit actor/timestamp.

Never ask users for current passwords, OTPs, or recovery codes. Never turn off tenant-wide lockout thresholds just to cut ticket counts.

## 15. SOP-OC08 — Service Accounts, Workloads, and Connector Secrets

Non-human accounts carry dedicated technical/business owners, cloud policies, tokens/secrets, and deployment lifecycles; failures can break services without appearing on human user login dashboards.

| Scenario | Check | Approach |
|---|---|---|
| API client 401 post-rotation | Vault version, credential rollout, scope | Deploy exact version via secret manager; revoke old key |
| Workload federation token failure | Issuer/trust, JWKS, service principal | Platform owner restores trust, tests at minimum scope |
| Service account 403 | RBAC/ABAC/cloud role, resource scope | Fix least privilege per approval; never grant project-wide admin |
| Silent job after owner Mover/Leaver | Technical/business owners and dependencies | Hand over owner, rotate secrets/revoke personal rights |
| Unowned cloud principal | CMDB/workload catalog, logs | Classify suspected orphan; verify dependencies before deletion |
| Exposed key/token | Issuer, scope, secret store, requests | SOC containment, rotate/revoke, audit derived credentials |

**Rule:** never replace service account credentials with an on-call responder's personal admin token. Never delete production automation accounts solely because their creator left; execute controlled ownership handover and strip lingering personal access.

## 16. SOP-OC09 — Emergency Access and Break-Glass

On-call may need privileges to recover the IdP or revoke Leaver access when normal IAM fails. Distinguish:

- **JIT/PAM elevation:** eligible users receive narrow, brief roles with approval and auditing.
- **Break-glass:** pre-designed/registered emergency path activated strictly under qualifying crises, with ownership, credential protection, logging, and post-reviews.
- **App-local emergency admin:** used only when an app has an approved mechanism with known revocation steps.

### 16.1. Activation Principles

1. Genuine incident, clear purpose, targets, and verified operator.
2. Operator is **Active**, not Leaver/security-held; requesters never self-approve when policy requires independence.
3. Minimal scope, explicit TTL, and owner; never default to Global Admin.
4. Retrieve credentials securely; never share in tickets/chat.
5. Record sessions/audits, monitor sensitive edits, notify SOC/PAM per policy.
6. Upon completion, revoke **grants, sessions, tokens/credentials, and local bypasses**, reconciling at targets.
7. During IdP/SSO outages, use tested fallbacks; never disable signature verification or MFA tenant-wide.

### 16.2. Break-Glass Used Without an Incident

An alert showing break-glass sign-in outside scheduled drills must escalate to SOC/PAM to verify actor, session, approvals, and actions. Never brush it off as "just an emergency account"; every use requires justification and post-review.

## 17. SOP-OC10 — Incident Coordination and Status Communications

### 17.1. Update Cadence

On-call communicates **fact → impact → action → risk → next update** concisely and consistently with the Incident Commander. Cadence follows severity and policy. Never declare "resolved" right after running a change without readback verification.

Sample internal update:

> Confirmed fresh SSO logins for two applications are hitting IdP timeouts. Users holding active sessions may remain unaffected. IAM and SRE are inspecting the token endpoint and recent configuration changes. Root cause is not yet verified. Urgent Leaver requests continue to be tracked via direct revocation at target systems.

### 17.2. Roles of IC and On-Call

- **IC:** governs severity, priority, cross-team alignment, and stakeholder updates.
- **IAM Primary:** delivers diagnosis, actions, risks, and evidence; coordinates IAM/PAM/app owners.
- **Secondary:** assists triage and peer-checks sensitive edits.
- **SOC:** drives security investigation, containment, and abuse evidence.
- **Application Owner/SRE:** verifies business transactions/availability post-change.

Avoid multiple responders editing the same policy, account, or group uncoordinated. Maintain an **incident change log and single executor per target**, logging actor/timestamps on all edits.

### 17.3. When Is an Escalated Decision Needed?

Escalate immediately when identity cannot be verified, policy exceptions are required, Leaver/credential revocation fails, audit integrity drops, signing keys leak, data loss looms, or emergency paths fail. Never stay silent or make random permission tweaks.

## 18. Technical Handoff for Unclosed Incidents

### 18.1. One-Page Handoff Template

~~~yaml
handoff_ref: IAM-SHIFT-EXAMPLE-902
timezone: Asia/Ho_Chi_Minh
shift_ending_at: "2026-11-23T22:00:00+07:00"
outgoing_primary: iam-primary-shift-a
incoming_primary: iam-primary-shift-b
incoming_ack_at: "2026-11-23T21:55:00+07:00"
open_incidents:
  - incident_id: IAM-INC-902
    severity: P1
    problem: SCIM_REVOKE_DELAY
    target_system: customer-saas
    affected_scope: terminated-contractor-account
    lifecycle_event_ref: leaver-event-402
    actual_target_state: DISABLE_PENDING
    containment: app-local-session-revoked
    evidence_refs:
      - scim-response-502
      - app-audit-211
    risk: LOCAL_API_KEY_PENDING_CONFIRMATION
    next_action: owner-verify-key-revocation
    owner: app-owner-oncall
    escalation: iam-secondary-and-soc
    next_check_at: "2026-11-23T22:15:00+07:00"
    exception_status: OPEN
pending_changes:
  - change-ref: connector-credential-rotation-103
    status: WAITING_FOR_VERIFICATION
known_gaps:
  - saas-token-inventory-not-complete
~~~

This is **illustrative data** without real names or secrets. Handoffs should follow a uniform schema with traceable IDs and matching owners.

### 18.2. Items Never to Drop Across Shifts

- An **accessible Leaver** outranks routine missing-access tickets.
- `UNKNOWN`/`EXCEPTION_OPEN` targets require dedicated tracking—never lump into "connector retried."
- Break-glass sessions/tokens/temp roles may stay live even after the IC declares service availability restored.
- Newly deployed but unverified changes can cause regressions on the next shift.
- Unconfirmed hypotheses must be flagged clearly so the incoming shift does not mistake them for root causes.
- Incoming responders must confirm via live channels; if ACK fails, escalate to Secondary/IC.

## 19. Reading Back Actual State and Closing Incidents With Evidence

**An IAM incident can succeed at the API layer yet fail at the effective-access layer.** For example, SCIM returns 204 disabling a user while SaaS retains local sessions/API keys; or the IdP is healthy while a SAML app keeps an old certificate.

### 19.1. Verification Matrix

| Event | Action Evidence | Outcome Evidence |
|---|---|---|
| Joiner | IdP/SCIM create and approvals | Right person's account, exact roles in mandatory apps |
| Mover | New grant and old role removal | New rights allowed, old rights denied, SoD intact |
| Leaver | IdP disable, app revoke, key/session actions | Zero unauthorized login/access paths left at targets |
| IdP outage | Service recovery, config change | OIDC/SAML canaries, MFA/Conditional Access, app sessions valid |
| Credential leak | Issuer revoke/rotate | Old credential denied; new key minimal scope |
| PAM break-glass | Grant/session logs and revocation | Zero leftover emergency rights/tokens, post-review done |
| Service account error | Vault/role edit and owner approval | Workload runs within right resource scope |

### 19.2. Distinguishing Three States

| State | Meaning | Ready to Close? |
|---|---|---|
| `REQUESTED` | Change request submitted | No |
| `APPLIED` | Connector/API/PAM reported execution | Not necessarily |
| `VERIFIED` | Target actual and effective access match desired state | Can close item |
| `EXCEPTION_OPEN` | Partial state unverified or risk remains | Never report fully resolved |

If exceptions remain while primary services work, you may close the availability branch and retain **security remediation** with an accountable owner, deadline, and monitoring. Never write "IAM safe" or "fully offboarded" while usable tokens/grants persist.

## 20. SLI/SLO Metrics, Shift Quality, and Post-Incident Improvement

### 20.1. Metrics Worth Measuring

| Metric | Meaning |
|---|---|
| **Page acknowledge latency** | From alert fire to confirmed responder accountability |
| **Time to triage** | From ACK to preliminary scope, severity, and routing |
| **Time to containment** | From risk detection to blocking dangerous access paths |
| **Time to verified recovery** | From incident until target sign-in/access verifies |
| **Leaver revocation latency** | From JML effective time until target rights and credentials verify revoked |
| **Provisioning backlog age** | Age of unfinished JML events and retrying/unknown targets |
| **Escalation accuracy** | Share of pages reaching right team/owner without multi-hop bouncing |
| **False-positive page rate** | Alerts waking responders unnecessarily, cutting pager fatigue |
| **Handoff completeness** | Open incidents holding owners, evidence, next actions, and incoming ACK |
| **Emergency privilege residue** | Emergency rights/credentials active past TTL or incident |
| **On-call burnout signals** | Page distribution and sleep-interrupting hours across shifts, per privacy rules |
| **Post-incident action closure** | Share of root action items with owners and verified completion |

**Never optimize closed-ticket volume at the expense of safety.** Fast ticket closures while Leavers retain PATs or Movers retain admin are bad outcomes. Report availability recovery and risk remediation separately.

### 20.2. From Incidents to Systemic Improvements

After P0/P1 or recurring incidents, run **blameless** post-incident reviews focusing on timelines, root causes, detection gaps, helpful actions, runbook holes, testability, and architectural fixes.

Improvement items may include:

- Sharpening alert quality by **service/target/JML risk**.
- Strengthening identity mapping with immutable IDs.
- Automating reconciliation for SCIM/app-local grants and sessions/tokens.
- Adding circuit breakers/backoff to prevent lockout storms.
- Cutting standing admin via PAM/JIT; testing break-glass on approved schedules.
- Standardizing dashboards and source-of-truth owners for service identities.
- Running game-days for IdP outages, SCIM revoke failures, and emergency access cleanup.

## 21. Phase-by-Phase Practice Checklists

### 21.1. Pre-Shift

- [ ] Correct Primary/Secondary, schedule hours, and comms channels.
- [ ] Pager, dashboards, and ticketing operate within standard daily rights.
- [ ] Runbooks, owner directories, and out-of-band contact paths reachable.
- [ ] Reviewed open incidents, connector retries, pending Leavers, and unclosed emergency grants.
- [ ] Clear owner assigned for every exception.

### 21.2. Upon Receiving an Alert

- [ ] ACKed and opened/linked incident ID.
- [ ] Verified alert, scope, source, timeline, and risk.
- [ ] Distinguished IdP/SSO, provisioning, RBAC/ABAC, credentials, and JML.
- [ ] Checked for Leaver/credential/privileged abuse needing immediate containment.
- [ ] Engaged right IC/SOC/SRE/app owners per severity.
- [ ] Preserved evidence by reference without copying secrets.
- [ ] Executed authorized runbooks with action logs.

### 21.3. Before Closing or Handing Off

- [ ] Target **actual/effective** states match desired state.
- [ ] Sessions/tokens/API keys/emergency PAM grants addressed where relevant.
- [ ] Zero known unauthorized Leaver access paths remain.
- [ ] Changes carry approvals, actors, timestamps, and evidence.
- [ ] Open exceptions carry owners, deadlines, next checks, and containment.
- [ ] Incoming shift ACKed handoff or Secondary/IC assumed control.
- [ ] Post-incident action items have owners and anti-recurrence plans.

## 22. On-Call Practice Scenarios

### Scenario A — 02:00, Multiple Apps Fail Sign-In

Portal and payroll both report sign-in timeouts while ticketing keeps some existing sessions working. The IdP status page has not updated.

**Approach:** ACK, inspect request IDs and safe canaries across apps, separate IdP/token endpoints from network/MFA, engage SRE/IC by scope. Confirm urgent Leavers still have app-side revocation paths; avoid declaring root cause prematurely. Post-recovery, run OIDC/SAML canaries and reconcile JML backlogs.

### Scenario B — 03:15, HR Emits Urgent Leaver While SCIM Returns 503

A contractor still accesses SaaS via PAT and local login despite a disabled IdP.

**Approach:** verify authoritative subject/Leaver event, engage app owner/SOC, block local user/PAT/sessions via delegated channels, retain the SCIM target exception, run bounded retries, and verify at the app. Never wait for connector recovery to block PATs; never report fully offboarded without readback.

### Scenario C — 22:20, Mass Account Lockouts

30 users lock out; dashboards show one job using an old password post-rotation, while SOC flags unusual external sign-in failures.

**Approach:** investigate automation retry sources and attack signals in parallel, curb retry storms via owners, and coordinate SOC on credential abuse. Never bulk-unlock before fixing causes; never disable tenant-wide lockout thresholds.

### Scenario D — 00:30, Service Account Cannot Fetch Tokens

A production connector returns 401 after secret rotation. A responder suggests running the job with a personal admin token.

**Approach:** check secret version, scope, issuer, owner, and workload deployment; fix via vault/approved change, roll out, and test in the right environment. Never use personal admin tokens or grant global admin as a workaround.

### Scenario E — Mover Receives New Rights While Retaining Old Admin

IdP granted `finance-reader`; Support app still keeps a direct admin role and session for the Mover.

**Approach:** confirm Mover version/time, prioritize revoking the old admin role and stale sessions, check SoD, fix mapping/workflow, then verify Support rights are gone and Finance remains intact. Base severity on data/impact; never treat as "minor" simply because the user can do their job.

### Scenario F — Break-Glass Triggered Without an Incident

A PAM alert logs after-hours emergency admin login with no ticket or changelog.

**Approach:** engage SOC/PAM, verify actor, session, approvals, actions, and whether a valid drill occurred. If unverified, contain per policy, preserve logs, investigate credentials, and audit. Never delete traces or dismiss because the account is named "emergency."

### Scenario G — Post-Shift, an Emergency Grant Lingers

Primary's shift ends, production incident recovered, PAM shows the JIT role expired yet an app still accepts a privileged access token.

**Approach:** hold `EXCEPTION_OPEN`, hand off with ACK and owner, revoke tokens/sessions or deny at target where supported, verify admin actions fail. Never close emergency access merely because portal TTL elapsed.

### Scenario H — Single User Blocked From One App

IdP sign-in works, MFA passes, yet the app returns 403. The user demands immediate admin for a demo.

**Approach:** check account provisioning, RBAC/ABAC, roles/mappings, policies/approvals, and sessions; resolve via valid access requests without granting admin to clear errors. If non-urgent per policy, route to support/owners under standard SLAs.

### Scenario I — Two Shifts Edit One Tenant Policy Simultaneously

The outgoing shift rolled back a Conditional Access rule; the incoming shift misses the log and starts editing another broad rule.

**Approach:** halt overlapping edits, align ownership and change logs, verify actual policy/versions, assess root cause and blast radius, and plan via IC/Security. Never deploy parallel uncoordinated IAM policy edits.

## 23. Conclusion: A Safe and Auditable IAM On-Call Shift

**On-call IAM** is not merely rapid troubleshooting when users cannot log in; it is the capability to uphold **the right identity, right permissions, and right timing** under high pressure. Responders must grasp links among HR/JML, IdP/SSO/MFA, SCIM provisioning, RBAC/ABAC, PAM, and independent credential/token paths—distinguishing availability failures from effective access drift.

A shift closes responsibly only when **every open item has an owner**, risky permissions are blocked or governed via explicit exceptions, changes have **readbacks and verification**, and incoming responders receive full context. Consistent execution reduces post-Mover/Leaver residual access, prevents weakening policies during outages, and preserves auditability across the entire identity lifecycle.
