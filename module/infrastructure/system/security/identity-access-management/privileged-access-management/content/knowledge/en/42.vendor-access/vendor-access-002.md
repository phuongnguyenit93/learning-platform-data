# Vendor approval — Approving privileged vendor access

## 1. What does vendor approval actually approve?

In Privileged Access Management (PAM), **vendor approval** is the decision authorizing an individual or service identity belonging to a vendor to perform a specific task, on specific resources, with a specific set of privileges, within a bounded time window. The decision must be bound to the accountable identity, usage conditions, and execution evidence.

"This company has signed a contract" does not answer "is this engineer allowed to use administrative privileges on this server tonight?". Contracts, vendor assessments, and onboarding workflows establish the foundation for cooperation; they do not automatically create per-engagement access privileges. Similarly, a vendor's successful login only proves part of their identity, not that they have been authorized to perform privileged operations.

For example, a vendor is hired to support a payment application. An engineer needs to restart a service on two application servers during a maintenance window. A valid approval must specify the two servers, permitted actions, access mechanism, timeframe, and supervisor. A message saying "approved for vendor to enter the system" leaves too many privileges open-ended: can the engineer read the database, change network configuration, create new accounts, or retrieve credentials for use outside PAM?

Vendor approval in this lesson is situated within the PAM lifecycle: privilege inventory, least privilege, Just-in-Time (JIT), Just Enough Administration (JEA), vaulting, credential rotation, session monitoring, and evidence retention. The goal is to produce an enforceable and verifiable decision, not just a signature on a ticket.

After this lesson, learners should be able to:

- Distinguish approval of a vendor relationship, identity provisioning, connectivity provisioning, and privilege authorization.
- Draft an access request complete enough for an authorized approver to decide.
- Design risk-based approval routing, enforce segregation of duties, and prevent self-approval.
- Bind decisions to the exact request version, time window, and privilege scope.
- Handle rejections, request modifications, expiration, revocation, and emergency situations.
- Reconcile from ticket to actual session, remaining privileges, and revocation evidence.

## 2. Four authorization layers to distinguish

| Decision layer | Core question | Example outcome | Must NOT be inferred as |
|---|---|---|---|
| Vendor approval | Is this organization eligible to provide services? | Active contract, designated contacts, and security terms | Every vendor employee is permitted to access systems |
| Identity approval | Is this individual or workload the right subject, still assigned, and sponsored? | Named individual identity, tied to vendor, with expiration date | Can use any administrative account |
| Access path approval | Where and from which device or environment may the subject connect? | Through a managed access portal with authentication and device checks | Holds administrative rights across the entire target network |
| Task privilege approval | Who may do what, on which assets, when, and under what conditions? | JIT privilege to inspect and restart a service on two servers | Allowed to extract secrets, create backdoors, or do other work |

A vendor may be approved at the first layer while one of their engineers is still denied at the fourth layer. An existing vendor account is also not a reason to skip approval for new work.

For service accounts or automated tasks operated by a vendor, do not impersonate a human identity to bypass the workflow. The request must identify the workload, internal owner, vendor representative, purpose, authentication method, and execution scope. An automated authorization policy can be pre-approved for a recurring task with clear boundaries; each execution must still satisfy policy conditions and leave an audit trail.

## 3. Modeling an approvable request

A good request describes both the business need and the effective privileges. A role bundle named "Vendor Support" is too vague if the approver cannot see what it actually permits.

The scope requiring approval can be represented by the following set of information:

```text
Subject + Vendor organization + Task + Resources + Actions
+ Privileged identity + Access path + Time window
+ Execution conditions + Accountable parties + Request version
```

### 3.1. Identity and accountability

The request must include the vendor ID, the operator's named individual identity, the vendor point of contact, and the internal sponsor. Do not use a shared group email address as a single identity for multiple engineers. A session must be traceable to an authenticated person or workload, even when the account on the target system is a shared account brokered by PAM.

The internal sponsor confirms the vendor remains assigned and has a valid need. The resource owner confirms the privilege level is appropriate for the asset they are responsible for. Both responsibilities may belong to the same person if policy permits, but conflicts of interest and risk levels must be evaluated rather than assuming all requests are alike.

Identifying information should be minimal yet sufficient to distinguish the subject, verify the organization, and make contact during an incident. Do not include passwords, private keys, or unnecessary personal data in the request description.

### 3.2. Task and privilege scope

Important fields include:

- Ticket or change ID, business justification, and expected outcome.
- Stable resource identifiers, environment, and sensitivity level.
- Permitted actions, excluded actions, and enforcement mechanisms.
- Effective account or role on the target; the privileges of that account itself.
- Whether viewing or checking out credentials is allowed, or only use via a brokered session.
- Whether file transfer, clipboard use, port forwarding, data download, or running external tools is allowed.
- Outcome verification plan, monitoring contact, and stop-work conditions.

If a `root` or system-wide administrator account is selected for a task that only needs a service restart, the approver must see that discrepancy. A line stating "restart service only" does not turn a full-privilege account into least privilege. Switch to an appropriate privilege-constraining mechanism, or route the excess privilege through an exception approval path.

Resource scope must also be meaningful at the time of grant issuance. A dynamic group like "all application servers" may change after approval. Policy must specify whether approval applies to a fixed resource set or a dynamic group with controlled criteria. Do not allow a group membership change to silently turn privilege on two hosts into privilege across the entire cluster.

### 3.3. Time and conditions

Clearly distinguish the following milestones:

| Milestone | Meaning | Example |
|---|---|---|
| Decision deadline | Unapproved requests must expire by this milestone | End of maintenance prep shift |
| Access start window | When a session may be opened or privileges activated | 22:00–22:45, with time zone |
| Effective privilege end | Time when privileges must end | 23:00, even if the session started late |
| Maximum session duration | Limit on a single session from its start | Maximum 45 minutes |
| Credential or token lifetime | Lifespan of the privilege-bearing artifact | May be shorter than the work window |
| Vendor relationship & identity end | Baseline condition to remain eligible | Contract or assignment ends |

Do not use a single "duration = 1 hour" field to replace all these milestones. If a session starts at 22:50 while privileges expire at 23:00, a 45-minute maximum session duration must not automatically allow the session to run until 23:35.

Whether temporary disconnection, reconnection, or moving to a second server consumes a new grant must also be specified. Single-use approval and multi-session approval within the same window are two different policies; the approver must know which policy they are authorizing.

## 4. Who approves and on what basis?

### 4.1. Minimum roles

| Role | Responsibility | Boundary to maintain |
|---|---|---|
| Requester / vendor | States task, subject, and privilege need | Cannot self-approve their own request |
| Internal sponsor | Confirms assignment, relationship, and accountable contacts | Does not replace the resource owner's privilege assessment without authority |
| Resource owner or delegate | Approves purpose and scope on the resource | Decides only within assigned domain |
| Security approver when required by policy | Evaluates exceptions or risks needing extra controls | Does not legitimize privileges beyond business authority |
| PAM system and enforcement engine | Checks conditions, grants and revokes privileges, logs events | Does not treat ticket "Approved" status as sufficient to skip checks |
| Monitor or incident responder | Observes, requests termination, handles anomalies | Interventions must also be logged |

Not every request requires all roles to sign off every time. Approval routing should reflect risk and control capability while avoiding excessive ceremonial steps that drive users toward workarounds.

### 4.2. Segregation of duties and independent approval

Segregation of duties (SoD) must be based on real identity, not just account names. One person holding two accounts is still one person; they must not both submit a request and issue an "independent approval" using the second account.

For high-risk access, two independent decisions may be required, such as the service owner and a security approver. "Two people belonging to the same group with approve permissions" does not guarantee two independent accountabilities have been satisfied. The system must verify role types, resource domains, and specific conflicts.

Approval delegation must have scope, expiration, and an audit trail. If the resource owner is on leave, an arbitrary person must not become an approver simply because they reply to emails quickly. The delegate must also satisfy the segregation of duties rules for the request under review.

Modifying privilege-granting policies typically has broader impact than an individual request. Separate policy modification rights from self-approval of access and log policy changes so workflow administrators cannot silently alter approval routing and grant access to themselves.

### 4.3. Risk-based routing

The following table is a design example, not a mandatory formula for every organization:

| Scenario | Suggested approval route | Enforcement conditions |
|---|---|---|
| Read status in test environment, no sensitive data | Per policy pre-approved by resource owner, if eligible | Read-only role, short window, valid identity |
| Planned production service restart | Service owner or authorized delegate | Change ticket, JIT/JEA, pre-session checks, evidence retention |
| Broad admin rights or sensitive data access needed | Resource owner and security route per policy | Justification for excess privilege, time limit, data controls, enhanced monitoring |
| Emergency task outside normal window | Pre-defined emergency route | Justified activation, alerts, strict expiration, post-event review |

Automated approval is only suitable when policy has clear boundaries: subject type, resource set, actions, duration, denial conditions, and policy owner. A policy stating "all engineers from vendor A get production admin" is a broad standing privilege, even if the UI calls it auto-approval.

If data required to evaluate conditions is missing—for example, identity status cannot be checked—do not interpret "no result" as "satisfied". Default handling and exception paths must be explicitly defined.

## 5. From request to active session

```mermaid
flowchart TD
    A[Request with specific identity and scope] --> B{Valid and complete data?}
    B -- No --> C[Return or reject, record reason]
    B -- Yes --> D[Assess risk and select approval route]
    D --> E{Sufficient valid decisions?}
    E -- Rejected --> C
    E -- Expired --> F[Close request, do not grant privilege]
    E -- Yes --> G[Approval bound to request version]
    G --> H{Re-check prior to granting}
    H -- Failed --> I[Block or require re-approval]
    H -- Passed --> J[Grant JIT privilege and open controlled session]
    J --> K[Monitor behavior and privilege conditions]
    K --> L[End, expire, or revoke]
    L --> M[Check residual privileges and reconcile evidence]
```

### 5.1. Intake and validation

The system checks that the identity is active, the vendor relationship is valid, the ticket exists, the resource has an owner, requested privileges belong to the catalog, and timing is applicable. Incomplete requests are returned noting missing fields; do not "approve first and fill in later".

The list of approvers must be determined from an authoritative, managed source. Do not take the approver solely from a free-text field typed by the requester.

### 5.2. Context-aware decision making

Approvers must see the request content, effective privileges, gap from stated need, relevant history, and additional conditions. Approval justifications do not need to be long, but they must clearly connect to the task and risk. Repeating "OK" on every ticket helps little in investigations because it fails to show what the approver actually consented to.

If an approval condition is "two servers only, no file transfer", that condition must become an enforceable part of the scope. Do not leave conditions in a comment while the privilege bundle still enables file transfer on all hosts.

Rejection is also a valid outcome. The reason should pinpoint the issue: wrong subject, excessive privilege, outside permitted hours, missing resource owner, or unassured evidence. Do not automatically reroute a rejected request to another approver to shop for someone more willing to say yes.

### 5.3. Checking immediately before use

The gap between approval time and session start creates risk that conditions have changed. Before granting privileges, re-verify at least:

- The authenticated subject matches the exact approved person or workload.
- The identity, vendor relationship, and internal sponsor remain valid.
- The request has not been modified, cancelled, expired, or revoked.
- The approval decision remains valid with sufficient required roles under policy.
- Resources, effective role, access path, and conditions do not exceed scope.
- Current time falls within the window, and component clocks are sufficiently trustworthy.
- Mandatory controls for this access attempt are ready.

For example, a vendor is approved at 17:00, but the engineer is offboarded at 18:00. A ticket still labeled "Approved" must not allow the engineer to open a session at 22:00.

For high-risk requests, policy may require step-up authentication close to grant time. An existing login session from earlier that morning does not automatically satisfy this requirement.

## 6. Binding approval to the exact request version

A common flaw is storing the approval decision at the ticket level while ticket contents remain editable. A requester asks for read access on one host, gets approved, and then changes it to administrative rights on an entire host group. If the decision is not bound to a version, the system may grant a scope nobody reviewed.

The following changes typically invalidate an earlier decision or require a new approval request:

- Changing the operator or service identity.
- Adding resources, changing environments, or modifying resource groups in a way that expands privileges.
- Changing roles, target accounts, actions, or credential retrieval methods.
- Extending the time window, duration, or usage count.
- Enabling file transfer, data export, clipboard, or additional connection paths.
- Removing monitoring, evidence capture, or secondary approval conditions.

A typo correction in a description might not require re-approval if the system distinguishes non-privilege-affecting fields and retains history. This rule must be formally defined; do not let the requester unilaterally declare a change "minor".

One design can use `request_id`, `request_version`, `scope_digest`, and `policy_version` to bind decisions. `scope_digest` is a fingerprint of normalized privilege-affecting fields, not a substitute for approver identity proof. If used, participating fields, normalization rules, and record integrity protection must be precisely defined.

```text
A decision may only be used if:

decision.request_id      = request.id
decision.request_version = request.version
decision.scope_digest    = digest(request.effective_scope)
decision has not been revoked and is still within expiration
required approval roles under current policy are satisfied
current subject and conditions remain valid
```

The snippet above is a verification model, not configuration that can be loaded directly into a PAM product.

If policy changes after approval, determine whether existing requests carry forward or require re-evaluation. A new policy may need to block access immediately, especially when tightening privileges or during an incident. Merely logging `policy_version` without rules for handling changes leaves the gap unresolved.

Concurrent race conditions must also be handled: one operation is granting access while another revokes the request. The enforcement engine should check the version or revocation generation at grant issuance and re-verify state after creating the grant. A stale grant just created must be revoked and logged. The consistency characteristics of each integration must be verified; do not assume a ticket status update propagates instantaneously to every target system.

## 7. Approval, grant, and session are three distinct objects

**Approval** is a conditional authorization decision. **Grant** is the concrete privilege realized—such as JIT group membership, a time-bound role, a certificate, or a scoped token. **Session** is the activity using that privilege over a connection or working session.

One approval may produce one or more grants per policy. One grant may cover multiple sessions. Thus, simply recording "approval closed" does not prove all sessions have stopped and all privileges have disappeared.

States can be managed independently:

| Object | Illustrative states | Evidence required |
|---|---|---|
| Request | Draft, Submitted, Pending, Approved, Rejected, Cancelled, Expired | Content of each version, state-changing actor, timestamps |
| Decision | Active, Superseded, Expired, Revoked | Approver, scope, conditions, and version binding |
| Grant | Provisioning, Active, Revoking, Revoked, Failed | Target privilege identifier, expiration, grant/revoke outcomes |
| Session | Starting, Active, Terminating, Closed, Failed | Subject, resource, activity, timestamps, and termination reason |

Exact state names vary by system. What matters is not collapsing everything into a single flag `Approved = true`.

### 7.1. Privilege issuance must have evidence

When enabling privileges, the system should be able to link:

```text
vendor_id
  -> subject_id
  -> request_id + request_version
  -> decision_id
  -> grant_id
  -> session_id
  -> target_resource_id + target_account_or_role
```

Do not rely solely on display names because names can collide or change. If the target account is a shared account brokered by PAM, maintain the link between the authenticated human, the session, and the target account.

### 7.2. Revocation must reach effective privileges

Upon expiration or revocation, handle the privilege layers that actually exist:

- Block opening new sessions and creating new grants.
- Revoke granted JIT groups or roles.
- Terminate sessions within the scope requiring termination per policy.
- Revoke short-lived tokens or credentials where supported by the platform.
- Handle exposed credentials, including rotating when needed and verifying outcomes.
- Check for persistent changes created during the session, such as accounts, keys, scheduled tasks, or new privileges.

Not every token revokes instantaneously; not every protocol supports terminating an established session. Procedures must reflect these limitations and compensating controls, such as short token lifetimes, continuous checks, network path blocking, or target-side controls. When a static credential has been exposed to a user, closing the brokered session does not invalidate that credential.

Rotating secrets can impact dependent applications, so a managed procedure with target-side verification is required. "Rotation request sent" differs from "rotation succeeded and old credential is no longer usable".

## 8. End-to-end example: vendor maintaining a production service

### 8.1. Need and initial request

Hypothetical vendor `VENDOR-A` supports a transaction processing service. Engineer `vendor-a.eng17` needs to verify a patch and restart the service on `app-pay-01` and `app-pay-02`.

The initial request reads "give admin to vendor tonight". The intake reviewer returns it for lacking an individual identity, server scope, actions, timing, and access method.

After clarification, the content is modeled as follows:

```yaml
# Business data example; not a PAM product schema.
request_id: VREQ-042
request_version: 3
vendor_id: VENDOR-A
subject_id: vendor-a.eng17
internal_sponsor: sponsor-payment
change_ticket: CHG-1842
purpose: Verify deployed patch and restart service
environment: production
resources:
  - app-pay-01
  - app-pay-02
allowed_actions:
  - xem_trang_thai_dich_vu
  - xem_log_van_hanh_da_loc
  - khoi_dong_lai_dich_vu_duoc_chi_dinh
privilege_profile: payment-service-maintainer
access_path: managed-session-gateway
credential_disclosure: false
file_transfer: false
clipboard_export: false
window:
  timezone: Asia/Ho_Chi_Minh
  not_before: '2026-12-01T22:00:00+07:00'
  latest_start: '2026-12-01T22:45:00+07:00'
  hard_end: '2026-12-01T23:00:00+07:00'
max_session_minutes: 45
approval_requirements:
  - payment-resource-owner
required_controls:
  - xac_thuc_tang_cuong_truoc_phien
  - ghi_su_kien_va_bang_chung_phien
  - gioi_han_quyen_tren_he_thong_dich
  - co_dau_moi_noi_bo_trong_ca
```

The action list here describes business intent. During implementation, these must be mapped to verifiable roles or enforcement points; the YAML itself does not restrict commands on the server.

### 8.2. What does the approver need to review?

The service owner cross-checks the ticket against the two servers and inspects the `payment-service-maintainer` profile. The profile must genuinely restrict operations to what is needed, without allowing the vendor to open a full shell via a utility capable of shell escape or editing configuration files to run arbitrary commands.

The approver confirms that viewable logs have appropriate sensitive-data filtering, file transfer is unnecessary for this task, the maintenance window is agreed upon, and an internal point of contact is assigned. If the target system cannot enforce operational restrictions, adjust the design or route the request through the exception path for broader privileges; do not label it "JEA" merely to make the record look good.

The approval decision is bound to version 3. At 22:05, the engineer authenticates and the system re-checks conditions before granting privileges. The session is linked to `VREQ-042`, the approval decision, the JIT grant, and the two resources.

### 8.3. Mid-session changes

At 22:20, the engineer discovers a need to access database server `db-pay-01`. This resource is outside the approved scope and requires different privileges. The supervisor must not add the server to the session via a verbal "ok" in chat.

An addendum or new request version with clear scope must be created, routed to the appropriate resource owner, and re-assessed for risk. The earlier decision remains valid only for the original scope if policy permits continuing the independent portion of the work. Do not use "already having one approval" to legitimize new privileges.

If the engineer starts another valid session at 22:40, the hard deadline remains 23:00. Task completion status at 22:50 can trigger early revocation rather than waiting for the window to expire.

### 8.4. Closing the work

After confirming the service is healthy, the system closes the session, revokes the grant, and reconciles target-side privileges. The record stores service verification results, the confirming party, actual sessions, revocation outcomes, and any exceptions.

If removing the JIT group fails, the ticket must not simply display "revoked successfully". Record the error, alert the point of contact, apply defined mitigation measures, and monitor until effective privileges are confirmed terminated. Business task completion and revocation completion are two distinct outcomes that must be reconciled.

## 9. Approval conditions must have enforcement points

| Approved condition | Potential enforcement point | What must be verified |
|---|---|---|
| Exact vendor engineer | Identity provider and access portal | Individual identity, authentication, active status |
| Exact two servers | Broker policy and network/target controls | No alternate paths to out-of-scope resources |
| Designated service actions only | Target-side role or restricted management endpoint | Effective privileges and escape paths from restrictions |
| No secret exposure | Vault and session credential injection mechanism | Secrets do not appear in UI, logs, or user-accessible files |
| No file transfer | Session channel and tool policy | Alternative channels remain within the control model |
| Ends at 23:00 | Grant, session, and target privilege enforcer | Open sessions, tokens, and JIT groups are handled properly |
| Session evidence captured | Event logging / session recording system | Activity capture, integrity, retrievability |

A UI control is insufficient if a direct access path bypasses the UI. For example, disabling the file download button in the PAM portal does not automatically stop data exfiltration through an unrestricted shell. Design must start from actual privileges and access paths.

If evidence capture is a mandatory condition and the session recorder fails, execute the defined behavior: block new sessions, terminate in a controlled manner, or trigger an authorized emergency exception. Do not silently proceed and mark the record as fully compliant.

Session monitoring supports detection and investigation, but it does not replace least privilege. A user can cause damage faster than a monitor can react. Preventive conditions should be placed at the enforcement point whenever possible.

## 10. Emergencies, system failures, and out-of-band approvals

### 10.1. Emergency approval

Production incidents may require rapid response. Emergency paths should be pre-designed with on-call roles, activation criteria, privilege sets, durations, and evidence requirements. They should not become a standing administrative path that vendors opt into whenever standard workflows feel slow.

An emergency request still requires identifying the operator, resources, purpose, and accountable party. Approval routing may be streamlined per pre-approved policy, paired with heightened alerting and mandatory post-event review.

Post-event review serves to assess validity, actions taken, revoked privileges, and needed improvements. It does not retroactively convert unauthorized access into pre-approved access. Clearly distinguish the initial decision timestamp from the review timestamp.

### 10.2. Do email or chat count as approval?

An out-of-band channel should only be used if fallback procedures clearly define how to authenticate the approver, specify the approved content, prevent tampering, and bind to enforcement. A screenshot of an "approved" reply lacking identity and scope is insufficient for arbitrary privilege issuance.

Once primary systems recover, reconcile fallback records against actual sessions and grants. Record the original decision timestamp; do not fabricate records as if the decision occurred at a different time.

### 10.3. Failure scenarios to anticipate

- **Approver unreachable:** use pre-defined on-call escalation or delegation; do not let the requester swap approvers themselves.
- **PAM fails to provision privileges:** report a provisioning error; approval does not mean the grant exists.
- **Partial provisioning:** record each created grant, revoke what should not exist, and continue only if remaining scope is valid.
- **Connection drops mid-session:** check target-side session and active privileges; do not infer closure solely from browser status.
- **Revocation fails:** alert, restrict access per plan, and re-verify on the target.
- **Vendor contract terminated during approved window:** block new sessions, handle active sessions/grants, and preserve evidence per procedure.

Every failure mode needs an accountable handler and completion criteria. An unmonitored retry queue can leave privileges active longer than the entire approved window.

## 11. Evidence to retain for audit and investigation

A strong record enables event reconstruction: who requested, who decided, what scope they saw, which privileges were granted, what activities occurred, and when privileges ceased.

Typical evidence categories include:

1. **Request source:** ticket, purpose, vendor, identity, resources, and request version.
2. **Decision:** approver identity and role, timestamp, outcome, reason, conditions, expiration, delegation if any.
3. **Enforcement basis:** applicable policy, pre-session checks, effective privilege scope, and grant issuance result.
4. **Privilege usage:** which session, which resource, which target account, timestamps, operational events, and session evidence links.
5. **Closure:** closure reason, per-layer revocation outcomes, errors and mitigations, and completion verifier.

Timestamps should include time zones or a unified time standard. Clock skew between the approval system, PAM, and target systems can make a session appear to start before approval or end outside the window. Monitor time synchronization health and retain enough context for reconciliation.

Logs must be protected against unauthorized modification or deletion, have appropriate access controls, and follow organizational retention policies. Access administrators should not be able to silently erase all evidence of their own sessions.

Do not log passwords, private keys, bearer tokens, or raw secrets in tickets and audit logs. When linking a credential is necessary, use the credential record identifier or managed version rather than the secret value. Session evidence may contain sensitive data; viewing permissions, masking methods, and retention durations must fit the job.

A useful audit question is: "Pick a random vendor production session and show the version-matched approval decision, actual privileges, expiration, and revocation evidence." If you can only export a list of approved tickets, the evidence chain is incomplete.

## 12. Common design flaws

### 12.1. Approving by company name, ignoring the individual

"Vendor A is approved" does not tell you which engineer is authorized or whether they are still employed. Require an individual identity or dedicated workload, vendor association, and internal sponsor.

### 12.2. Approving broadly to avoid re-requesting

A month-long approval for a network-wide admin account creates standing privileges, even when the vendor only handles a few short tickets. For recurring work, model a bounded policy and evaluate conditions per privilege issuance.

### 12.3. Approving one scope, executing another

The ticket states "read-only" while the target account holds modification rights; the approver cannot see the difference. Display effective privileges and bind decisions to specific privilege bundles.

### 12.4. Treating approval as reason to skip live checks

The identity is locked, the device no longer meets requirements, or the request was revoked, yet the session still opens. Re-verify at time of use and maintain control over existing grants/sessions.

### 12.5. Closing the ticket while leaving credentials or JIT groups behind

Completing a business workflow does not automatically strip target-side privileges. Reconcile grants, sessions, tokens, and secrets according to the technical behavior of each system.

### 12.6. Using monitoring to justify excessive privileges

Recording a full-privilege session does not make every action valid. Reduce privileges upfront, monitor during use, and verify closure afterward.

### 12.7. Implicit extension on reconnect

Each reconnect spawns a fresh duration without enforcing an overall hard end. Calculate expiration from the original approval/grant and distinguish usage counts from per-session duration.

### 12.8. Self-approval via another account or group

SoD checks that only compare account names allow the same person to request and approve. Link to real human identities and verify delegation rights, resource domains, and mandatory roles.

## 13. Operating the process and measuring quality

The workflow must be fast enough to support operations without encouraging rubber-stamping. Clear privilege catalogs, complete request data, and accurate routing usually reduce wait times better than dropping controls.

Metrics that can be tracked:

| Metric | What does it help detect? | Caveats for interpretation |
|---|---|---|
| Approval wait time by risk level | Routing bottlenecks or on-call gaps | Do not compare sensitive production requests with simple test requests |
| Rejection rate for missing data | Unclear forms or guidance | A low rate does not automatically prove strong controls |
| Sessions unlinked to valid decisions | Out-of-band access paths or integration failures | Must reconcile target systems, not just PAM logs |
| Privilege revocation latency | Privileges lingering past the window | Measure from required revocation time to verified termination of effective privileges |
| Extensions and scope expansions | Poor planning or scope creep | Examine reasons and impact; do not automatically assume every extension is wrong |
| Emergency path usage rate | Flawed standard workflow or emergency abuse | Cross-check against real incidents and post-event reviews |
| Vendor identities without valid sponsor | Identity lifecycle gaps | Address both the identity and active grants |

Do not optimize solely for "fast approval rate". If every request is approved in seconds without anyone reviewing effective privileges, the workflow became faster without improving control.

Assign owners for the privilege catalog, approval routing, and revocation integrations. When resource owners, vendor personnel, or architectures change, update these components. Approver lists and stale vendor accounts can become orphaned privileges if only internal accounts are reviewed.

## 14. Scenario exercises

### Scenario A — Shift-change engineer

Engineer one is approved, but the vendor sends a different person at maintenance time. The replacement holds the same title and works for the same company.

**Handling:** do not transfer approvals by company name. Identify the new person, verify their relationship and eligibility, update scope per policy, and obtain a valid decision before granting access. Do not share the approved person's login account.

### Scenario B — Approver edits window after approval

The service owner approves 22:00–23:00, then edits the ticket to 22:00–02:00 because work is running late.

**Handling:** the editor having approval authority does not mean the old record automatically represents a new decision. Record the new version and extension decision explicitly, verify approval routing, and apply the new deadline at the grant/session if approved. Preserve the audit trail of the original window.

### Scenario C — Session closed but group membership remains

PAM reports session closure succeeded, yet the vendor account remains inside the JIT administrative group.

**Handling:** treat privilege revocation as incomplete. Block further usage as feasible, remove target privileges, check whether the account opened other sessions, and log the integration error. Do not mark all controls complete based solely on the session-closed event.

### Scenario D — Session recorder unavailable

Production requests require session recording, yet the recorder fails just before the access window opens.

**Handling:** apply the defined failure behavior. If shifting to an emergency path is necessary, involve an authorized approver, compensating controls, and an exception record. Do not record "recording enabled" when no evidence exists.

### Scenario E — Approved but unused

The vendor is approved for a maintenance window, work is cancelled, and no session is opened.

**Handling:** cancel or let the request expire per policy, verify no pre-provisioned grant remains active, and record the unused outcome. Approvals must not remain indefinitely reusable for another ticket.

## 15. Self-check

1. Why is an active vendor contract insufficient to grant administrative privileges to an engineer?
2. Which request fields require a version change when edited?
3. Why must identity and conditions be re-verified after an approval already exists?
4. If a task only requires restarting a service, what proves privileges were genuinely constrained?
5. May a session that starts late exceed the overall hard end time?
6. How should an approval that is revoked while a token remains usable for a short period be handled and represented?
7. What evidence is needed to prove a vendor session's effective privileges have ended?

Reference guidance: answers should connect business need, identity, privilege scope, decision authority, timing, enforcement points, and evidence. Mentioning only ticket status means the model has not completed the access lifecycle.

Vendor approval achieves its value when decisions are bound to the right subject and work, translated into minimal time-bound privileges, and reconciled until actual privileges terminate. A solid process enables accountable external support while preserving explainability and intervention capability throughout the session lifecycle.
