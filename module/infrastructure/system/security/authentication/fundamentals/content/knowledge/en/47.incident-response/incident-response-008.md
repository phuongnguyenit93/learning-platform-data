# Post-incident review (Authentication post-incident review)

> **Chapter:** Incident response  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners know how to model trust boundaries, defend against phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Organizing post-incident reviews for authentication and identity incidents; reconstructing evidence-backed timelines, determining blast radius and contributing factors, evaluating detection/response/recovery, turning lessons into corrective actions with owners and verification criteria; building a learning culture without blaming individuals.

## Learning Objectives

After this lesson, learners can:

1. Explain the purpose of a post-incident review and distinguish it from technical forensic investigation, compliance reporting, and individual performance evaluation.
2. Identify when to hold a review for account takeover, MFA bypass, token/session compromise, federation, and workload identity incidents.
3. Collect, preserve, and correlate evidence from IdPs, RPs, gateways, session/token services, audit trails, and downstream APIs.
4. Construct a timeline with sources, timezones, confidence levels, and data gaps.
5. Assess blast radius across principals, tenants, credentials, sessions, tokens, resources, and data.
6. Distinguish direct triggers, systemic causes, and contributing factors without pinning all blame on an individual.
7. Evaluate effectiveness of detection, triage, containment, eradication, recovery, and communication.
8. Create corrective actions with owners, deadlines, priorities, dependencies, and verifiable completion criteria.
9. Measure post-remediation effectiveness and inspect recurrence risk.
10. Write clear post-incident reports that protect sensitive data and serve engineering, security, operations, and leadership.

## 1. What Is a Post-Incident Review?

A **post-incident review** is a structured activity conducted after an incident has been brought under control to understand what happened, why the conditions enabling the incident existed, how the system detected and responded, what the actual impact was, and what must change to reduce recurrence likelihood or future damage.

In the authentication module, reviews focus on incidents such as:

- User or administrator account takeover.
- Password spraying or credential stuffing leading to unauthorized access.
- MFA fatigue, recovery abuse, or abused authenticator enrollment.
- Passkey, certificate, or private key compromise.
- Access token, refresh token, or session theft/replay.
- Misconfigured OIDC/SAML federation trust or claim mapping.
- Spoofed workload identity or leaked service credentials.
- Deprovisioning/revocation failing to propagate to downstream services.
- Authentication service outages preventing user login or degrading policy.

### Reviews Aim at Systemic Improvement

A review does not aim to find one person to blame for the entire incident. It must understand how technical conditions, processes, permissions, interfaces, alerts, documentation, and operational decisions interacted.

This does not eliminate accountability. System owners still take responsibility for corrective actions, risk decisions, and verification. The goal is making systems and workflows safer rather than stopping at “the operator made a mistake.”

## 2. Distinguishing Incident Response, Forensic Investigation, and Post-Incident Review

| Activity | Primary Question | Timing | Deliverable |
| --- | --- | --- | --- |
| Incident response | What stops ongoing harm? | During the incident | Containment, eradication, recovery, and status updates. |
| Forensic investigation | What happened and what evidence proves it? | During and after the incident | Evidence, timeline, scope, and findings. |
| Post-incident review | Why did the system permit this and what needs improvement? | After appropriate containment/recovery | Review report, lessons, and corrective actions. |
| Compliance/legal review | What are notification, retention, and data handling obligations? | Per triggers and applicable deadlines | Assessment, notifications, and evidence package. |
| Performance review | How did an individual perform? | Separate HR process | Not an objective of post-incident review. |

Activities may run in parallel, but their purposes must not be confused. A post-incident review does not replace forensic investigation, breach notification workflows, or legal obligations.

## 3. When Should a Review Be Held?

Not every login error needs a full review session. Define criteria based on impact, risk, and learning value.

### Hold a Full Review When

- Confirmed account takeover or unauthorized access occurred.
- Privileged accounts, staff, or workload identities were affected.
- MFA, passkey, recovery, or federation controls were bypassed.
- Token signing keys, client secrets, certificates, or session stores were compromised.
- Revocation failed to take effect or deprovisioning exceeded SLA.
- Cross-tenant access or sensitive data exposure occurred.
- A misconfiguration affected many users/services.
- Slow detection or response significantly expanded blast radius.
- An incident recurred despite prior corrective actions.

### Lightweight or Operational Review

A shorter review suits incidents without unauthorized access that caused major disruption, such as an IdP outage, expired certificate, or audit pipeline stoppage. The objective remains identifying root causes and improving reliability.

### Review Thresholds

Organizations should define triggers by severity, account criticality, tenant count, data sensitivity, outage duration, and legal obligations. Do not apply a single rigid number across every system.

## 4. Types of Authentication Incidents to Analyze

| Category | Examples | Review Questions |
| --- | --- | --- |
| Password attacks | Brute force, spraying, credential stuffing. | Why did credential reuse or rate controls fail to stop access? |
| MFA abuse | Push fatigue, OTP replay, factor downgrade. | Were challenges properly bound to transaction and risk context? |
| Passkeys/authenticators | Unauthorized enrollment, lost private key, factor removal. | Did registration/removal and recovery flows have adequate assurance? |
| Sessions/tokens | Session theft, refresh reuse, wrong token audience. | How are tokens/sessions issued, bound, rotated, and revoked? |
| Federation | Wrong issuer/key/claim mapping, SAML replay. | Which trust configuration and validation boundaries failed? |
| Workload identity | Service credential leak, cloned certificate, over-scoped token. | How are workloads authenticated and authorized? |
| Account recovery | Compromised recovery channel, help desk bypass. | Is recovery weaker than login or lacking audit/approval? |
| Lifecycle/revocation | User deprovisioned yet APIs still allow access. | Are state propagation, caches, and token lifetimes appropriate? |
| Availability | IdP, KMS, session store, or database outage. | Did failure behavior preserve required security and availability? |

## 5. Roles and Responsibilities in a Review

An effective review needs a facilitator, system owners, and people who understand the evidence.

| Role | Responsibilities |
| --- | --- |
| Review facilitator | Keeps scope, guides discussion, ensures blamelessness, and records decisions. |
| Incident commander | Summarizes events, decisions, and response status. |
| Incident lead/investigator | Presents evidence, timeline, scope, and confidence levels. |
| Identity/authentication owner | Explains flows, credentials, sessions, tokens, policies, and trust boundaries. |
| Platform/SRE owner | Explains deployments, networking, logging, availability, and dependencies. |
| SOC/detection owner | Evaluates alerts, triage, escalation, and detection gaps. |
| Product/business owner | Evaluates user and business impact. |
| Privacy/legal/compliance | Identifies handling, retention, or notification obligations when needed. |
| Action owner | Owns corrective actions and verifies completion. |

Not every role needs to attend every review. Invite people with relevant knowledge or decision authority; avoid overly large meetings that restrict sharing sensitive evidence.

## 6. Preparing the Review and Preserving Evidence

Reviews should begin once response has stabilized enough for participants to analyze without disrupting containment. If forensic investigations or legal holds are ongoing, clarify which data may be used and who has access.

### Materials to Prepare

- Incident summary and severity.
- Detection/alert records with rule versions.
- Timeline and timestamp sources.
- Audit trails, authentication events, and session/token events.
- Redacted IdP/RP/gateway/service logs.
- Credential, key, certificate, or policy change histories.
- Related deployment/change tickets.
- List of affected accounts, tenants, services, and resources.
- Containment/recovery action logs.
- Communication and user support summaries.
- Confirmed or refuted hypotheses.

### Preserving Evidence

- Keep originals in access-controlled storage.
- Record source, collector, timestamp, and tools.
- Generate hashes/manifests for critical exports where appropriate.
- Use redacted copies for the review session.
- Explicitly document missing, sampled, or clock-skewed evidence.
- Never place passwords, OTPs, tokens, private keys, or raw recovery secrets in documents.
- Never edit originals to scrub data; create copies and document redactions.

### Confidence Levels

Distinguish:
- **Confirmed:** strong direct evidence.
- **Strongly supported:** corroborated by multiple independent sources.
- **Likely:** consistent with data yet gaps remain.
- **Unknown:** insufficient evidence to conclude.

Never present hypotheses as facts in the report.

## 7. Building a Verifiable Timeline

The timeline is the backbone of the review. It connects detection, authentication decisions, session/token activity, identity changes, and response actions.

~~~mermaid
flowchart LR
    A["Initial signal"] --> B["Detection / alert"]
    B --> C["Triage"]
    C --> D["Containment"]
    D --> E["Eradication"]
    E --> F["Recovery"]
    F --> G["Monitoring"]
    G --> H["Post-incident review"]
~~~

### Milestones to Record

- Earliest known or suspected suspicious activity.
- Earliest retained event.
- When detection rules fired.
- When alerts were created, assigned, and acknowledged.
- When the incident was declared.
- When affected accounts/sessions/tokens were identified.
- When containment started and finished.
- When credentials/sessions/grants were revoked.
- When services recovered.
- When no further unauthorized access was confirmed.
- When users/business were notified per policy.

### `occurred_at` and `observed_at`

An event may occur on service A yet reach the collector minutes later. Track `occurred_at` and `observed_at` separately; record timezone, clock source, and known skew. Do not blindly sort solely by timestamp if system clocks are unsynchronized.

### Sample Timeline

~~~text
09:10:12Z  First suspicious login failures observed
09:14:30Z  Password-spraying detection created alert
09:18:05Z  SOC acknowledged alert
09:26:40Z  Related login success identified
09:31:10Z  Account owner contacted through trusted channel
09:38:00Z  Session and refresh-token family revoked
09:45:20Z  Recovery method reviewed and reset
10:12:00Z  Downstream API access verified blocked
11:30:00Z  Monitoring shows no further accepted requests
~~~

This is an illustrative timeline. Real reports must link each milestone to an evidence reference rather than using example timestamps as evidence.

## 8. Determining Blast Radius

Do not ask only “how many accounts were affected.” Analyze principals, tenants, credentials, sessions, tokens, privileges, and data.

### Identity Scope

- Users, admins, service principals, or workloads.
- Active, suspended, or deprovisioned accounts.
- Tenants/organizations and external identity links.
- Authenticators, passkeys, certificates, or recovery channels.
- Sessions and refresh-token families.
- OAuth clients, grants, and delegated subjects.

### Access Scope

- Accessed APIs/resources.
- Read, write, export, delete, or privilege-change actions.
- Personal or sensitive data.
- Cross-tenant boundaries.
- Downstream services receiving tokens/identity context.
- Sessions or tokens still valid post-containment.

### Business Scope

- Locked-out users or blocked logins.
- Disrupted transactions or workflows.
- Impacted staff/admin operations.
- Organizations/tenants requiring notification.
- Support, recovery, and investigation costs.
- Privacy/legal/compliance obligations requiring assessment.

### Distinguishing Confirmed and Potential Impact

The report should separate:
- Confirmed unauthorized access.
- Probable access lacking logs.
- Resources accessible under permissions with no observed read evidence.
- Accounts/tokens potentially affected yet unverified.

Never state “no data was accessed” simply due to a lack of logs if the system does not comprehensively log read/export events.

## 9. Evaluating Detection: How Was the Incident Detected?

Analyze both signals that fired and signals that existed yet went undetected.

### Questions

- Which event was the earliest indicator?
- Which detection rule fired and which rule version was running?
- Were event sources complete and reliable?
- What thresholds, windows, groupings, and baselines did the rule use?
- Did false positives/noise cause analysts to overlook alerts?
- Did the alert reach the right owner at the right severity?
- Were events dropped, delayed, or uncorrelated?
- Did earlier signals appear without generating an alert?
- Did detection rely on low-quality IP/device signals?
- Were alerts overly suppressed or deduplicated?

### Detection Gaps

For example, a system detects high login failures yet fails to correlate subsequent login success, authenticator enrollment, and session creation. Alerts may show only brute force while missing the resulting account takeover.

### Evaluating Coverage

- Event coverage: are required events logged?
- Rule coverage: do threat use cases have rules?
- Context coverage: are actor, tenant, device, and auth method included?
- Routing coverage: do alerts reach responsible owners?
- Response coverage: do alerts have runbooks and appropriate actions?

Do not merely count rules. A rule may exist yet prove useless if events are missing or owners never receive the alert.

## 10. Evaluating Triage and Escalation

Even accurate alerts can widen blast radius if handled slowly or without context.

### Review Questions

- How long did alert acknowledgement take?
- Could analysts see actor, subject, tenant, and evidence references?
- Did they have to manually hunt logs across many systems?
- Did severity and confidence reflect real impact?
- Was an outage/misconfiguration mistaken for a credential attack (or vice versa)?
- Were escalation paths clear and effective after hours?
- Were any containment delays justified? On what basis?
- Was anyone with authority to act left unnotified?
- Was any information unshareable due to privacy or access boundaries?

### Improvement Signals

- Add correlation IDs across IdP, RP, session store, and gateway.
- Add tenant/account/session dashboards.
- Standardize reason codes.
- Assign owners to each alert family.
- Write runbooks for token/session revocation.
- Drill after-hours escalation.
- Reduce alert noise via controlled grouping.

## 11. Evaluating Containment and Eradication

Containment halts spread; eradication removes root causes or remaining footholds. Assess whether actions were properly scoped and timely.

### Authentication-Specific Containment

- Revoke sessions and refresh-token families.
- Disable compromised credentials or OAuth clients.
- Revoke certificates or workload identities.
- Suspend accounts or require step-up.
- Block suspicious recovery workflows.
- Revoke federation trust/keys per procedure.
- Block API principals at resource servers.
- Restrict sources/networks when evidence is strong.

### Questions

- Were the right subjects, actors, clients, and tenants revoked?
- Did APIs keep accepting issued tokens until `exp`?
- Did session stores and downstream caches receive the revocation?
- Did open connections/sessions continue operating?
- Were copies of keys/secrets present in CI, images, backups, or local configs?
- Did the attacker create secondary accounts, roles, or credentials?
- Did signing keys or client credentials require rotation?
- Did containment lock out legitimate users or cause an outage?

### Do Not Stop at Password Change

Changing a password does not automatically revoke all sessions, refresh tokens, OAuth grants, passkeys, recovery methods, or API keys. Inventory related credentials and token families, then revoke by type.

## 12. Evaluating Recovery and Safety Verification

Recovery is complete when the system returns to a safe state and business operations resume under policy.

### Post-Remediation Checks

- Compromised credentials are revoked.
- Old sessions/tokens/grants are no longer accepted within SLA.
- Authenticators and recovery channels are verified.
- Account/tenant memberships and roles are accurate.
- Downstream services received the updated state.
- Caches and replicas hold no stale state beyond bounds.
- Users can sign in again safely.
- Monitoring shows no ongoing suspicious activity.
- Data and transactions passed integrity checks.
- Support teams have consistent guidance.

### Recovery Must Not Introduce New Vulnerabilities

Never use support procedures that bypass MFA without audit/approval. Never send temporary credentials over insecure email/chat. Never recover accounts solely on caller self-attestation.

## 13. Root Cause and Contributing Factors

Root cause analysis must explain the systemic conditions that enabled the incident or amplified its consequences. Do not stop at describing the attacker's final action.

### Causal Layers

1. **Trigger:** initiating event, e.g., an exposed credential.
2. **Control failure:** protection that failed to prevent or detect properly.
3. **Contributing factor:** conditions making the incident easier to occur or harder to handle.
4. **Detection gap:** signals not logged, correlated, or alerted.
5. **Response gap:** slow or incomplete containment/recovery.
6. **Impact amplifier:** conditions increasing blast radius.

### Example

An account takeover should not conclude simply “the user used a weak password.” Examine:

- Password reuse from another service.
- Absence of phishing-resistant MFA on high-risk accounts.
- IP-only rate limiting permitting distributed password spraying.
- Low-assurance recovery channels.
- Alerts failing to correlate login success with authenticator enrollment.
- Sessions failing to rotate/revoke properly.
- Downstream APIs accepting tokens longer than necessary.

### Using 5 Whys with Limits

5 Whys can help explore causal chains yet tends to force stories into a single root cause. Combine timelines, causal graphs, fault trees, and evidence. Accept multiple contributing factors and explicitly record unknowns.

### Blameless Does Not Mean Ignoring Decisions

You can evaluate which information, policies, and pressures shaped an operational decision. Focus on conditions, guardrails, permissions, and workflows; do not assign motives or judge with hindsight.

## 14. Reviewing Authentication Trust Boundaries

After an incident, remap the path of identities and proofs to pinpoint misplaced trust.

~~~mermaid
flowchart LR
    U["User / device"] --> RP["Web RP / client"]
    RP --> IDP["IdP / Authorization Server"]
    IDP --> T["Token / assertion"]
    T --> G["Gateway"]
    G --> A["Application API"]
    A --> D["Downstream service"]
    A --> S["Session / token store"]
    IDP --> L["Audit / detection"]
    G --> L
    A --> L
    D --> L
~~~

### Boundary Questions

- Is the browser trusted when asserting actor, tenant, or role?
- Does the RP validate issuer, audience, `state`, `nonce`, and PKCE?
- Do APIs validate tokens at the resource boundary?
- Does the gateway strip client-supplied headers and authenticate backend hops?
- Do downstream services validate audience/delegation or accept broad tokens?
- Does session revocation propagate to every node?
- Are workload identities mapped to exact services and environments?
- Do recovery flows match account risk assurance?
- Do audit events come from authoritative sources with integrity?

## 15. Reviewing Specific Credential and Identity Domains

### Passwords and Credential Stuffing

- Where could credentials have leaked?
- Were there reuse or password spraying patterns?
- Were hashing/storage mechanisms appropriate?
- Were rate limits/challenges distributed across accounts/sources?
- Did resets revoke sessions and refresh tokens?

### MFA and Passkeys

- Did factor enrollment/removal require step-up?
- Did push approvals use number matching or transaction context?
- How did passkey registration validate challenge, origin, and RP ID?
- Could recovery bypass strong factors?
- Were users notified when authenticators changed?

### Tokens and Sessions

- Were issuer, audience, scope, and token type verified?
- Were token lifetimes excessive?
- Were refresh token rotation/reuse detection active?
- Did session IDs rotate after login/step-up?
- Did revocations take effect at all resource servers?

### Federation

- Were issuers and signing keys managed per trust domain?
- Could claim mapping grant overly broad roles?
- Were OIDC `state`/`nonce`/PKCE or SAML `InResponseTo`/replay validated?
- Did key rotation and emergency trust suspension have runbooks?

### Workload Identity

- Did each service have a distinct identity?
- Could secrets/keys be read by other workloads?
- Was certificate/short-lived token rotation operational?
- Were API scopes/audiences restricted per service?
- Did deprovisioning revoke downstream access?

## 16. Evaluating Communication and User Impact

Communication is part of response, especially when accounts or personal data are affected.

### Areas to Review

- When and through which channels were users/tenants notified?
- Were notifications accurate, clear, and free of details aiding attackers?
- Was safe reset/re-enrollment guidance provided?
- Did support teams have consistent scripts and escalation paths?
- Were legitimate users locked out or deprived of authenticators?
- Were leadership, privacy/legal, and partners updated per policy?
- Were chat/email channels kept free of tokens, passwords, or raw evidence?

### Principles

State clearly what is confirmed, what is under investigation, and what users need to do. Neither exaggerate scope nor claim zero impact when logs are missing. External communications require authorized review per organizational process.

## 17. Facilitating the Post-Incident Review Meeting

### Sample Agenda

1. Objectives, scope, and blameless principles.
2. Incident summary and confirmed impact.
3. Evidence-based timeline.
4. Detection and triage.
5. Containment, eradication, and recovery.
6. Root causes and contributing factors.
7. Trust boundary/control gaps.
8. What worked well and what created friction.
9. Corrective actions and owners.
10. Residual risks, decisions, and follow-up.

### Facilitator Practices

- Distribute pre-reads so participants come prepared.
- Separate facts, hypotheses, and opinions.
- Ask “what conditions made that action reasonable at the time?”
- Avoid leading questions that assign blame.
- Record disagreements and confidence levels.
- Lock in action owners, deadlines, and verification methods.
- Exclude unnecessary secrets/PII from meeting notes.

### Helpful Questions

- What did we expect the system to do?
- What did the system actually do?
- What information was visible to operators when making decisions?
- Which guardrails existed and which were missing?
- What would have enabled faster detection or containment?
- What would reduce blast radius next time?

## 18. Corrective Actions: Turning Lessons into Change

A review is incomplete if it ends with a list of generic recommendations.

### Good Actions Require

- **Specific description:** what code, policy, configuration, process, or training changes?
- **Risk addressed:** which contributing factor is mitigated?
- **Owner:** a single person/role accountable for coordination.
- **Priority:** based on impact and likelihood.
- **Due date:** realistic deadline.
- **Dependencies:** required teams, migrations, vendors, or approvals.
- **Verification:** tests, metrics, evidence, or drills proving completion.
- **Rollback/contingency:** how to handle failures caused by the change.
- **Status:** open, in progress, blocked, done, verified.

### Action Examples

| Finding | Corrective Action | Verification |
| --- | --- | --- |
| Refresh token reuse undetected | Enable family reuse detection and revoke grants per policy. | Replay test confirms reuse is detected and family is revoked. |
| Recovery method change lacks step-up | Enforce sufficient-assurance reauthentication and notification. | Test recovery change from old session/new device is blocked without step-up. |
| Slow revocation propagation | Add version invalidation and shorten cache TTL for sensitive sessions. | Measure revocation propagation below SLA on every API node. |
| Alert fails to correlate login success with passkey enrollment | Add correlation rule and event fields. | Replay incident fixture generates alert with full evidence. |
| Workloads share DB/API identity | Split principals and narrow per-service scopes. | Negative test confirms service A cannot call service B's API. |

### Avoid Vague Actions

“Improve monitoring,” “train staff,” or “be more careful” are not actionable. Specify which rule, control, doc, workflow, or test changes and how it is proven.

## 19. Prioritizing and Managing the Action Backlog

Not every action can finish immediately. Prioritize by risk reduction, scope, urgency, and cost.

### Categories

- **Immediate:** containment or control gaps immediately re-exploitable.
- **Near-term:** logic, policy, alert, or permission fixes in upcoming sprints.
- **Strategic:** architectural changes, federation models, identity platforms, or migrations.
- **Accepted risk:** has owner, rationale, expiry/review date, and approval.

### Tracking

- Never close an action merely because code merged.
- Verify rollout across all environments/replicas.
- Verify real metrics and tests.
- Document dependencies and blockers.
- Reopen if tests fail or incidents recur.
- Link actions to risks/findings and incident references.
- Review overdue actions in security governance.

### Completion vs. Verification

A ticket marked Done does not prove risk decreased. Require evidence such as test results, policy snapshots, before/after metrics, tabletops, or controlled production observations.

## 20. Measuring Post-Incident Effectiveness

Metrics help determine whether response and corrective actions improved.

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| MTTD | Mean Time to Detect. | Time from earliest signal to detection; requires defining the start anchor. |
| MTTA | Mean Time to Acknowledge. | Time from alert to owner acknowledgement. |
| MTTC | Mean Time to Contain. | Time until unauthorized access is blocked. |
| MTTR | Mean Time to Recover/Resolve. | Must explicitly distinguish recover vs. resolve in the organization. |
| Revocation propagation | Time from revoke until every resource server rejects. | Crucial for token/session compromise. |
| Scope discovery time | Time to determine affected accounts/tenants/resources. | Reflects inventory and correlation quality. |
| Evidence completeness | Share of key sources with usable logs/evidence. | Not merely event counts. |
| Alert precision | Share of alerts confirmed actionable per criteria. | Requires standardized dispositions. |
| Recurrence rate | Incidents recurring from the same cause. | Tests whether actions worked. |
| Action verification rate | Share of corrective actions with verification evidence. | Not merely counting Done tickets. |

Never optimize a single metric in isolation. Lowering MTTD while spiking false positives overwhelms the SOC. Lowering MTTR by locking out every account causes severe disruption to legitimate users.

## 21. Post-Incident Review Report Template

The template below can structure internal reports.

~~~text
1. Incident overview
   - Incident ID:
   - Title:
   - Severity:
   - Start / detection / containment / recovery times:
   - Services and tenants affected:
   - Review date and participants:

2. Executive summary
   - What happened:
   - Confirmed impact:
   - Current status:
   - Important uncertainty:

3. Scope and evidence
   - Affected principals/accounts:
   - Credentials/sessions/tokens involved:
   - Resources/data accessed:
   - Evidence sources and references:
   - Evidence limitations:

4. Timeline
   - Timestamp and timezone:
   - Event/action:
   - Source/evidence reference:
   - Confidence:

5. Detection and response
   - Initial signal and rule version:
   - Triage and escalation:
   - Containment:
   - Eradication:
   - Recovery and validation:

6. Causal analysis
   - Trigger:
   - Control failures:
   - Contributing factors:
   - Detection/response gaps:
   - Impact amplifiers:
   - Unknowns:

7. What worked / what was difficult
   - Effective controls:
   - Friction and missing context:

8. Corrective actions
   - Action / risk addressed:
   - Owner / priority / due date:
   - Dependency:
   - Verification evidence:
   - Rollback or contingency:

9. Residual risk and decisions
   - Accepted risk:
   - Approval and review date:

10. Follow-up
   - Action review date:
   - Detection regression test:
   - Tabletop or recovery drill:
~~~

Reports need audience-appropriate versions. Executive summaries need not contain raw forensic details; technical reports can link to the controlled evidence store.

## 22. Real-World Example: Account Takeover via Recovery Abuse

Learning Platform detects unauthorized access to a learner account. The attacker obtained an exposed password and attempted to change the recovery method.

### Confirmed Sequence

1. Multiple login failures appeared before a login success.
2. Login success used a password without step-up matching risk policy.
3. Recovery email was modified from the new session.
4. Password reset completed via the recovery channel.
5. The new session accessed the Enrollment and Transcript APIs.
6. An alert fired only after anomalous data export detection.
7. SOC revoked the session and refresh-token family, then suspended the recovery workflow to investigate.
8. The team scoped affected accounts and accessed resources.

### Contributing Factors Analysis

- Rate limiting was primarily IP-based, failing to detect multi-account patterns.
- Recovery method changes did not require sufficient-assurance step-up.
- Notifications for recovery changes were delayed.
- Alerts did not correlate login success, recovery changes, and data exports.
- Downstream APIs cached authorization state longer than targeted.
- The session revocation runbook lacked steps to verify every node received the revocation.

Do not blame the entire incident on the learner reusing a password. Address the systemic conditions that allowed one exposed credential to lead to recovery modification and data access.

### Corrective Actions

| Priority | Action | Verification |
| --- | --- | --- |
| P0 | Revoke sessions/tokens and verify downstream denial. | Test old sessions rejected on every API node. |
| P1 | Require step-up for recovery method changes. | Negative test from a fresh low-assurance session fails. |
| P1 | Correlate login, recovery, and export events. | Replay fixture triggers alert before export completes. |
| P1 | Improve rate limiting by account/source/tenant. | Password spraying test stays within detection window. |
| P2 | Update user notifications and support runbook. | Recovery abuse tabletop and support script review. |
| P2 | Measure revocation propagation. | Dashboard and SLO display real-time lag. |

## 23. Real-World Example: Signing Key or Federation Trust Compromise

An IdP signing key is suspected exposed. This incident can affect multiple RPs and tenants.

### What the Review Must Determine

- Which key, issuer, and environment were affected?
- Was the key used to sign unauthorized tokens/assertions?
- Which RPs trusted the key and during what timeframe?
- Were JWKS/cache refresh bounds or stale periods too long?
- Did token lifetimes and audiences increase blast radius?
- Were emergency key rotation and trust suspension mechanisms ready?
- Did RPs receive revocation/trust-change signals?
- Did audits record key accesses, rotations, and metadata changes?

### Recovery

- Suspend trust/key per incident plan.
- Issue a new key via KMS/HSM and verified workflows.
- Update metadata and caches at RPs.
- Revoke related sessions/tokens/grants per policy.
- Verify the old key is no longer accepted.
- Inspect events and tokens issued during the suspected compromise window.
- Monitor legitimate login errors post-rotation to prevent prolonged outages.

### Lesson

Do not ask only “was the key rotated?” Check all consumers, metadata caches, token lifetimes, audiences, incident communications, and verification that the old key is eliminated.

## 24. Testing the Post-Incident Review Process

| Scenario | Test Method | Expected Result |
| --- | --- | --- |
| Account takeover | Use tabletop fixture with login, MFA, and recovery events. | Timeline, scope, and actions have evidence. |
| MFA bypass | Simulate factor removal/recovery abuse. | Review identifies trust boundaries and corrective actions. |
| Session compromise | Revoke sessions/tokens, then check downstream. | Revocation propagation measured and verified. |
| Federation key incident | Tabletop key compromise and emergency rotation. | RPs, caches, tokens, and communications covered. |
| Workload identity leak | Simulate secret/certificate compromise. | Principal revocation, scope review, and downstream inventory complete. |
| Deprovisioning gap | User deprovisioned while one consumer retains stale cache. | Review detects propagation SLA and reconciliation gap. |
| Evidence gap | Disable one log source in fixture. | Report states unknowns/limitations without over-concluding. |
| Clock skew | Skew event timestamps across services. | Timeline separates `occurred_at`/`observed_at` and notes uncertainty. |
| Duplicate events | Replay events in audit pipeline. | Timeline avoids double-counting while retaining evidence references. |
| Privacy review | Inspect review report. | Free of passwords, tokens, OTPs, private keys, or excess PII. |
| Blameless facilitation | Tabletop includes simulated operator error. | Review focuses on conditions, guardrails, and improvements. |
| Action quality | Evaluate proposed corrective actions. | Each action has owner, deadline, risk, and verification. |
| Action verification | Close ticket before running tests. | Review process does not treat Done as Verified. |
| Recurrence | Replay same failure mode post-remediation. | Regression test detects or control blocks recurrence. |
| Stakeholder communication | Simulate user/tenant notification. | Accurate, approved, and free of exposed evidence. |
| Legal hold | Place hold on evidence fixture. | Retention workflow does not purge held data. |
| Recovery validation | Recover account post-containment. | User accesses safely; old sessions/credentials fail. |
| Executive summary | Request leadership summary. | States impact, status, risk, and actions without excess detail. |

## 25. Common Review Mistakes

| Mistake | Why Ineffective | Improvement |
| --- | --- | --- |
| Hunting for someone to blame | Ignores systemic conditions and guardrails. | Use blameless causal analysis. |
| Only narrating the timeline | Fails to explain why controls failed. | Analyze triggers, contributing factors, and impact amplifiers. |
| Over-concluding | Turns hypotheses into facts. | Attach confidence levels and evidence references. |
| Failing to scope | Misses tenants, tokens, or downstream resources. | Inventory principals, sessions, grants, and data access. |
| Only changing password | Other sessions/tokens/recovery or keys persist. | Credential inventory and per-type revocation. |
| Ignoring detection gaps | Similar incidents can persist undetected. | Review event coverage, rules, and routing. |
| Vague actions | Impossible to verify completion. | Owners, deadlines, tests, and measurable outcomes. |
| Closing actions on code merge | Actual rollout or behavior may be flawed. | Verify in environments and production observations. |
| Failing to audit communication | Users receive inaccurate or late info. | Review channels, approvals, and support readiness. |
| Putting raw evidence in docs | Increases credential/PII exposure risk. | Evidence references and redacted copies. |
| Failing to track recurrence | Unclear if remediation worked. | Regressions, metrics, and periodic reviews. |

## 26. Post-Incident Review Checklist

- [ ] Review trigger and scope defined.
- [ ] Facilitator, investigator, system owners, and action owners assigned.
- [ ] Evidence preserved with provenance and access controls.
- [ ] Timeline includes timezones, sources, confidence, and uncertainty.
- [ ] Impact analyzed by account, principal, tenant, credential, session, token, resource, and data.
- [ ] Confirmed impact separated from potential impact.
- [ ] Detection, triage, escalation, and response latency evaluated.
- [ ] Containment/eradication covers sessions, tokens, grants, authenticators, keys, and workloads as applicable.
- [ ] Recovery verified across all downstream trust boundaries.
- [ ] Root causes and contributing factors grounded in evidence, blameless.
- [ ] Trust boundaries and authorization assumptions examined.
- [ ] Communication and user recovery evaluated.
- [ ] Corrective actions specify risk, owner, priority, deadline, and dependencies.
- [ ] Every action has verification evidence and rollback/contingency.
- [ ] Residual risks have owner, approval, and review date.
- [ ] Audit/evidence reports free of raw secrets or unnecessary PII.
- [ ] Regression tests, tabletops, or recovery drills scheduled.
- [ ] Before/after metrics defined.
- [ ] Actions tracked to Verified, not just Done.
- [ ] Recurrence review and runbook/detection updates completed.

## 27. Self-Check

**Question 1.** What is the primary objective of a post-incident review?

**Answer:** Understand what happened, what conditions enabled the incident, its impact, and response effectiveness; convert lessons into verifiable improvements to reduce recurrence and blast radius.

**Question 2.** How does a post-incident review differ from a forensic investigation?

**Answer:** Forensic investigation collects and analyzes evidence to establish facts/scope; post-incident review uses those findings to improve systems, workflows, and response.

**Question 3.** Why distinguish confirmed impact from potential impact?

**Answer:** Because missing logs or evidence do not prove access did not happen. Classification accurately communicates certainty and avoids over-concluding.

**Question 4.** Can actor and subject differ in an identity incident?

**Answer:** Yes. For example, a help desk operator is the actor performing an authenticator reset; the learner is the affected subject.

**Question 5.** Why is changing a password unlikely to resolve an account takeover on its own?

**Answer:** Sessions, refresh tokens, OAuth grants, passkeys, recovery methods, or workload credentials may remain active. You must inventory and revoke each related type.

**Question 6.** Should root cause analysis end with “employee made a mistake”?

**Answer:** No. Analyze the information, permissions, guardrails, interfaces, processes, and systemic conditions that allowed the action; still maintain accountability for corrective actions.

**Question 7.** What must a good corrective action contain?

**Answer:** Specific description, risk addressed, owner, priority, deadline, dependencies, and verification evidence; plus rollback/contingency if appropriate.

**Question 8.** Why measure revocation propagation?

**Answer:** Tokens/sessions may be cached across many API nodes. Measuring the time from revocation until every resource server rejects validates real containment.

**Question 9.** Does an action ticket marked Done mean the risk is resolved?

**Answer:** No. Verify rollout and run tests/metrics/drills to confirm the control works; mark Verified only with evidence.

**Question 10.** Does an audit record prove the account owner actually controlled the device?

**Answer:** Not by itself. Records link actions to an authenticated principal and source; session theft, malware, or shared devices can mean the actual operator differs from the account owner.

## Key Takeaways

A **post-incident review** turns a contained incident into an opportunity for systemic improvement. For authentication, build timelines and scope from trustworthy evidence, examining credentials, MFA/passkeys, tokens/sessions, federation, workload identities, recovery, and revocation across trust boundaries.

Separate facts from hypotheses, confirmed impact from potential impact; look for contributing factors rather than blaming an individual. Corrective actions require owners, deadlines, priorities, and verification; a Done ticket does not mean risk decreased. Protect chain of custody, privacy, and secrets throughout the review. **A review succeeds when systems change in verifiable ways so similar incidents are less likely to recur or cause smaller harm.**
