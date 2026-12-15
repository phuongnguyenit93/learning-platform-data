# Support service responsibility — Responsibility of the support service in account recovery

## 1. The support service is a security boundary

In account recovery flows, the **support service** manages interactions between help requesters, support agents, and review teams. It typically stores tickets, assigns agents, guides next steps, records review outcomes, and displays progress.

When users lose their password, MFA device, or passkey, support may be the last contact point they can still reach. That also makes support a prime target for impersonation, social engineering pressure, employee privilege abuse, and compromises via ticketing software vendors.

The critical boundary is: **permission to handle a support case does not automatically grant control over the supported account**. A ticket marked "resolved" is not proof that the ticket submitter passed identity verification requirements. An agent permitted to view progress is not implicitly allowed to remove MFA, change recovery addresses, or issue login sessions.

This lesson places the support service within secure account recovery: collecting the right information, coordinating the right steps, and forwarding requests to authoritative services while preserving single-use token controls, abuse prevention, and session management.

The service names below illustrate one way to divide responsibilities. A system may implement these boundaries using modules inside one application or across multiple microservices. What must be preserved is data ownership and where decisions are enforced, not the number of deployed processes.

## 2. Clear separation of ownership

An auditable design separates support case status from the security state of the recovery request.

| Component | Primary responsibility | Owned data or decisions |
|---|---|---|
| Support service | Intake tickets, assignment, communication, record reviews, and escalation | Tickets, operational notes, assignment history, link to recovery case |
| Recovery service | Orchestrate recovery workflow and enforce policy | Recovery case state, evidence requirements, deadlines, continuation decisions |
| Identity verification component | Check evidence per approved methods | Verification results, evidence provenance, confidence level, and result scope |
| Credential or identity service | Execute credential mutations | Passwords, authenticator enrollment or revocation, factor states |
| Session service | Manage sessions and related revocation mechanisms | Sessions, refresh tokens, or equivalent system session mechanisms |
| Notification service | Send notifications per authorized directives | Delivery status, templates, and delivery results; never selects who recovers |
| Audit and monitoring | Store trails and detect anomalies | Security event chains, execution provenance, and required operational evidence |

In practice, several responsibilities may live inside the identity service. Whether combined or separate, support should never write directly to credential tables, token stores, or session tables to "quick-fix" a case.

The recovery service may reference a ticket to explain why a manual review step exists. That reference direction does not make ticket status the source of truth for access privileges.

```mermaid
flowchart LR
    U[Help requester] --> S[Support service]
    A[Support agent] --> S
    S -->|Case and review submission| R[Recovery service]
    R -->|Verification request| V[Identity proofing and risk]
    V -->|Scoped result with provenance| R
    R -->|Authorized command| C[Credential service]
    R -->|Session control request| X[Session service]
    R -->|Policy-driven notification| N[Notification service]
    R -->|Viewable status| S
```

The diagram shows business coordination flow. Every call still requires caller authentication and authorization at the receiving service; an architectural arrow does not create unconditional trust.

## 3. What should support do and what should it delegate?

### 3.1. Intake and triage

Support must identify which situation the user faces: forgotten password with another method available, lost MFA phone, lost access to recovery email, lost device passkey, or suspected account takeover.

Triage helps choose the right guidance. It does not confirm the sender is the account owner. Details like display name, date of birth, order numbers, or screenshots may help understand the issue, yet do not automatically become strong enough evidence for every recovery action.

Support should guide users to existing self-service recovery methods when appropriate. Agents must never ask users to read passwords, OTP codes, backup codes, or secret keys over calls or send them in tickets. If a code must be entered, the user enters it in a verification interface built for that purpose.

### 3.2. Coordinating manual review

A manual support method needs a concrete procedure: which evidence types are accepted, who inspects them, within what scope results apply, when escalation is required, and who holds authority for the next step.

OWASP views contacting support with strict verification procedures as an MFA recovery option, while emphasizing that recovery paths can become MFA bypasses if weakly designed. [OWASP: Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa)

NIST SP 800-63B-4 describes recovery method categories and allows application-specific methods, such as agent interaction, based on documented risk analysis. Simply having contacted an agent does not replace the requirements of the chosen method. [NIST: Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

A checkbox saying "I verified the user" cannot describe that process. Outcomes must capture the method, evidence provenance, actor, timestamp, policy version, and applicable constraints.

### 3.3. Displaying progress and assisting continuation

Support needs to answer what users genuinely need to know: was the case received, which steps remain, is review pending, and where is the next step performed?

Displayed info does not need all underlying security data. For example, an agent may see "instructions sent via eligible channel" without viewing tokens or full destination addresses. Detail visibility depends on role duties and access context.

When a request expires or is denied, support guides retrying or escalating per policy. Agents must not reset deadlines, increase code attempt limits, or clear abuse flags to help a ticket move to a more favorable state.

### 3.4. Sensitive operations belong at the right enforcement point

| Support request | Controlled execution |
|---|---|
| User needs a new password | Recovery service enables password-setting step; user enters it directly in a dedicated UI |
| User lost MFA device | Apply the corresponding recovery method; credential service revokes or re-enrolls once eligible |
| User lost passkey | Support recovery flow and register a new credential; never promise restoring a private key the service does not hold |
| User wants to change recovery email | Evaluate as a security data mutation; proving control of the new email does not prove ownership of the old account |
| Signs of session hijack | Route to authoritative incident response, coordinate session control and owner verification |
| Urgent or exception request | Escalate per defined policy; urgency never grants permission to skip checks |

## 4. A well-bounded recovery support flow

Suppose a user loses their phone and can no longer use the MFA factor on that device. An illustrative flow consists of:

1. **Intake:** Support creates a ticket with issue category and minimal details. At this step, the submitter is still only claiming account ownership.
2. **Case linking:** Through an authorized API, support creates or links a recovery case. The recovery service validates linking permissions, tenant, and request eligibility.
3. **Method selection:** The recovery service determines which methods qualify. Support may guide the user, yet never adds a weaker method simply because the current one is inconvenient.
4. **Collection via appropriate channel:** The user submits evidence into a dedicated component if the method requires it. The ticket stores references or statuses instead of copying raw secrets and documents.
5. **Review:** An agent or dedicated team records findings within assigned scope. High-risk cases may require an independent reviewer per policy.
6. **Decision evaluation:** The recovery service cross-checks findings, deadlines, account state, and abuse controls. Support's recommendation is an input to be verified.
7. **Execution:** Once eligible, the credential-owning service performs the permitted mutation. Sessions and notifications are processed under the corresponding recovery plan.
8. **Outcome reflection:** Support displays the actual result and updates the ticket. Completing agent work must never be misrecorded as completing the security change.

If the account never underwent document-based identity proofing, requesting a new ID photo does not prove the person in the photo owns that account. A recovery method must establish linkage to the existing account rather than merely identifying the person contacting support.

Similarly, a caller proving control over a new phone number only proves something about the new number. That finding cannot be used to directly swap out the old number and then use that new number to recover the account.

## 5. Authorization must verify both service and agent

### 5.1. Two identities carry two meanings

A request from the support service to the recovery service can carry two identities:

- **Workload identity:** Which service is calling, is it allowed to call this API, and is the token intended for the right audience?
- **Operator identity:** Which agent initiated the action, do they have permission on this case, and have they met required authentication conditions?

Authenticating the workload via mTLS or service tokens does not fully answer the second question. Conversely, an agent name appearing in JSON does not prove the request came from an authorized service.

OWASP recommends every microservice enforce access control on protected operations, including internal calls; propagated user context must be verifiable and calling services authenticated independently. [OWASP: Microservices Security](https://cheatsheetseries.owasp.org/cheatsheets/Microservices_Security_Cheat_Sheet.html#service-level-authorization)

Self-declared headers like `X-Agent-Role: ADMIN` or `X-Verified-User: true` are insufficient basis. The receiving service must determine a trusted identity source, validate authenticity, and apply authorization by resource, tenant, and business state.

### 5.2. Granular, duty-bound permissions

A permission model can distinguish capabilities:

| Capability | Illustrative scope | Boundary to preserve |
|---|---|---|
| `support:case:read` | View permitted fields of assigned tickets | Does not mean viewing all evidence or account data |
| `support:review:submit` | Submit review commentary on a case | Does not automatically become recovery approval permission |
| `recovery:review:decide` | Specialized review team makes method-specific decisions | Still subject to policy, freshness, and separation-of-duties checks |
| `recovery:instruction:request` | Request sending instructions via existing flow | Cannot pick arbitrary addresses or read tokens |
| `security:incident:escalate` | Escalate suspected takeover | Cannot lock or unlock arbitrary accounts on its own |

Permission names are illustrative. Every permission must carry object constraints: which agent, which tenant, which case, which action, and during which window. Broad roles like `support_admin` easily obscure too many sensitive actions.

Agents also need appropriate login mechanisms, strong authentication for support tools, and re-authentication for sensitive operations when policy requires it. An agent holding an active console session does not prove every action inside that session is authorized.

When dual approval is used, the system must verify two independent principals per organizational rules. Two clicks by the same person or two accounts controlled by one person do not provide the intended protection. Two people agreeing also does not substitute for missing evidence.

## 6. Designing API contracts so support cannot grant indirect authority

### 6.1. Avoiding an overly broad "instant recovery" API

A dangerous contract might look like:

```http
POST /internal/accounts/account-482/reset
Content-Type: application/json

{
  "verifiedBySupport": true,
  "disableMfa": true,
  "newRecoveryEmail": "new-address@example.test"
}
```

If the receiving service merely trusts that the request came from the internal network and executes it, support becomes the authority mutating accounts. Someone compromising the support tool can use the exact same request to swap recovery channels and strip existing protections.

Fixing this takes more than renaming the endpoint. Action types, evidence requirements, and decision-owning services must be separated; caller-declared fields must never self-promote into verification results.

### 6.2. Submitting review results instead of issuing bypass commands

A more narrowly scoped illustrative API:

```http
POST /internal/recovery-cases/rc-731/review-submissions
Authorization: Bearer <access-token-for-recovery-service>
Idempotency-Key: review-submit-91
Content-Type: application/json

{
  "supportCaseId": "sc-204",
  "expectedCaseVersion": 12,
  "reviewRef": "review-91",
  "evidenceRefs": ["evidence-58"],
  "recommendation": "CONTINUE_REVIEW",
  "reasonCode": "ASSIGNED_REVIEW_COMPLETED"
}
```

IDs are illustrative data. The receiver must verify that the ticket and recovery case are genuinely linked, evidence belongs to the exact case, the review has valid provenance, and the submitter is authorized. A reference is not valid evidence merely because its format is well-formed.

Agent identity comes from an authenticated, verified context rather than trusting a browser-sent `agentId` field. In asynchronous flows, traceability data confirmed by an authoritative producer can be passed; never store an agent's raw access token in messages for later replay.

The acceptance response might be:

```json
{
  "submissionId": "submission-91",
  "recoveryCaseId": "rc-731",
  "status": "RECEIVED",
  "nextAction": "WAIT_FOR_POLICY_EVALUATION"
}
```

`RECEIVED` only confirms the submission was accepted per contract. It does not prove evidence is sufficient, does not mean the password changed, and is not permission to register a new passkey.

Next-step options must also be modeled by state. For example, `ADDITIONAL_EVIDENCE_REQUIRED` can return the category of step required without exposing detailed risk scoring rules that a requester could exploit to tune an attack.

### 6.3. Keeping recovery tokens out of tickets

When a user qualifies to proceed, the recovery service may create a narrow execution permission or restricted recovery session per system design. That permission must bind to the exact account, purpose, expiration, and usage conditions; delivery must follow an authorized channel.

Support may be informed "instructions generated" or "delivery request accepted." Agents do not need one-time tokens on screen or URL copies to paste into chat.

A URL containing only a ticket ID may be used to check progress under appropriate authorization. If a URL contains a bearer token permitting credential changes, copying it into the support system creates another place where access privileges can leak.

## 7. Ticket state is not recovery case state

A ticket may close because the user stopped responding, resolved the issue themselves, or was transferred to another department. None of those cases confirm that account access was recovered.

| Support case state | Meaning | What must not be inferred |
|---|---|---|
| `OPEN` | Issue has been received | Submitter has been verified |
| `ASSIGNED` | An agent is handling it | Agent has permission to change credentials |
| `REVIEW_SUBMITTED` | Review notes or findings submitted | Recovery case has been approved |
| `WAITING_FOR_USER` | Waiting on a user step | Allowed to extend tokens indefinitely |
| `ESCALATED` | Transferred to an authoritative group | Current controls are temporarily bypassed |
| `CLOSED` | Support work ended for the recorded reason | All security effects executed successfully |

The recovery service must manage its own states, such as `PENDING_EVIDENCE`, `UNDER_REVIEW`, `ELIGIBLE_TO_CONTINUE`, `EXECUTING`, `COMPLETED`, `REJECTED`, or `EXPIRED`. Specific names depend on the system; what matters is explicit state transition preconditions.

For instance, support may close a ticket after the user confirms receiving instructions while the recovery case still waits for the user to enroll a new factor. If the product needs both states, the UI must display them with clearly distinguishable labels.

If support stores a progress projection for UI rendering, that projection must carry a freshness timestamp and stale-data handling. Never use a lagging projection as the basis to perform subsequent security changes.

## 8. Consistency when multiple services participate

### 8.1. Resubmissions must not mint extra permissions

Agents may double-click, browsers may retry after timeouts, or messages may be delivered multiple times. Operations must support idempotency scoped accurately to subject and resource.

For example, an idempotency key must bind to tenant, operation type, case, and appropriate initiator. Reusing the same key with different content must be detected as a conflict. When returning a stored result, the current request must still pass authentication and read-authorization checks for that result.

The pseudocode below illustrates support saving a review and event within one local transaction:

```text
submitReview(authenticatedContext, ticketId, command):
    begin local transaction

    ticket = load ticket by authenticated tenant and ticketId, with lock
    require permission for this ticket and this review action

    previous = find idempotent result for scoped command key
    if previous exists:
        require payload matches the original command
        return previous result

    require ticket version matches expected version
    require this ticket is in a state that accepts review
    require evidence references belong to the linked recovery case

    review = store immutable review with verified actor context
    append outbox event with review ID and provenance references
    mark ticket as REVIEW_SUBMITTED
    store idempotent result

    commit local transaction
    return submission received
```

This pseudocode covers only the operation owned by support. The recovery consumer must still verify message origin, authorization, case linkage, versions, and result validity before using it in a decision. A "review submitted" event carries no authority to change credentials.

An outbox avoids saving a review while forgetting to publish the event within the same database boundary. It does not create an atomic transaction spanning all microservices. Consumers still need deduplication, error handling, and reconciliation mechanisms.

### 8.2. Evidence and decisions can go stale

Between support's review and system execution, the user may have already completed recovery elsewhere, canceled the request, changed the recovery channel, or triggered compromise indicators on the account.

Therefore, a review must bind to the version or context actually examined. Prior to sensitive actions, the authoritative service re-checks preconditions that must still hold. Never apply last week's "eligible to continue" conclusion to a new request solely because the account ID matches.

If a single-use permission exists for credential mutation, the executing service must ensure it cannot be reused when concurrent requests race. Consuming the permission and applying the mutation require consistency at the ownership boundary; split-service designs need an explicit protocol rather than checking a flag and then sending a command.

### 8.3. Handling failures without bypassing policy

| Incident | How to reflect and handle |
|---|---|
| Recovery API times out after submitting review | Keep indeterminate status; query by submission or idempotency key; never mint new recovery permissions |
| Verification service unavailable | Wait, retry under control, or escalate; never mark as verified |
| Credential changed, but ticket update failed | Reconcile and update projection; never revert security changes just to match ticket status |
| Session revocation incomplete | Display actual progress; apply restricted state if policy requires; never claim full revocation |
| Duplicate or out-of-order messages | Use event IDs, versions, and transition preconditions; never reopen completed cases |
| Notification delivery failed | Retry and monitor per policy; never equate queued with delivered |

Specifically, an event sent to the session service does not prove every access token is invalidated. Revocation effectiveness depends on how resource servers verify sessions, token lifetimes, caches, and active revocation mechanisms. The recovery workflow must define completion based on real system guarantees.

If the process requires blocking access during recovery, enforcement must occur at relevant access decision points. Text saying "recovering" inside a ticket creates no such enforcement.

## 9. Protecting data and support tools

### 9.1. Minimizing data appearing in tickets

Tickets are often searched, emailed, exported to reports, copied into analytics systems, or accessed by third-party vendors. Consequently, they are the wrong place to centralize sensitive evidence.

Store minimal metadata: case ID, issue category, missing steps, evidence references, and reason codes. When documents must be inspected, agents access the evidence store via separate, time-bounded, audited permissions. References must also undergo authorization checks; never rely on hard-to-guess IDs as the sole access control.

When sensitive documents are legitimately part of a recovery method, specify purpose, access scope, and retention. Do not collect extra identity documents merely because the ticket form has an attachment field. Uploaded files must also be treated as untrusted content to avoid attacking agent tooling.

Do not place the following into free-text notes, regular messages, or support logs:

- Users' current or new passwords.
- Password reset tokens, OTP codes, recovery codes, or TOTP seeds.
- Session cookies, refresh tokens, or private keys.
- Full copies of identity evidence when only outcomes or references are needed.

If a user accidentally sends secrets into a ticket, a process is needed to curb further exposure, clean copies in integrated systems, and rotate or revoke secrets as appropriate. Simply deleting text from the ticket UI does not prove all copies vanished.

### 9.2. Recording enough for action traceability

An audit event can include: service actor, human agent actor, tenant, support case, recovery case, action, reason code, policy version, outcome, timestamp, and correlation ID.

Example:

```json
{
  "eventType": "SUPPORT_REVIEW_SUBMITTED",
  "serviceActor": "support-service",
  "humanActorRef": "staff-27",
  "tenantRef": "tenant-08",
  "supportCaseRef": "sc-204",
  "recoveryCaseRef": "rc-731",
  "reviewRef": "review-91",
  "policyVersion": "assisted-recovery-v4",
  "result": "SUBMISSION_RECEIVED",
  "correlationId": "correlation-912"
}
```

These fields support traceability, not self-sufficient permission grants. Logs must be protected from unauthorized tampering; agents handling cases should not be able to delete corresponding trails. Editable conversation notes must be separated from immutable security action history.

### 9.3. Separating communication channels from recovery-eligible channels

A submitter may ask "please reply to this new email." Support may use that address for general correspondence if policy permits, yet must never promote it to a channel receiving account recovery authority.

Eligible channels must follow the recovery workflow and account state. Selecting notifications for a suspected compromised account must also consider which channels remain safe. Support must never divert all alerts to an address the requester just supplied.

## 10. Countering abuse of support workflows

A common scenario involves a caller knowing plenty of public details, claiming the account is critical, demanding urgent handling, and asking to change both email and MFA simultaneously. If an agent makes both changes based on that call alone, the caller gains full control over future login and recovery paths.

A boundary-preserving design records the request, routes to the proper review method, and lets the policy-owning service decide. Urgency can adjust queue priority, yet never lowers required evidence thresholds.

Other scenarios to anticipate:

- **Opening multiple tickets with multiple agents:** the system links abuse signals and recovery cases within permitted scopes, preventing each ticket from acting as an independent verification attempt.
- **Compromised employee account:** scope permissions by duty, require re-authentication as needed, control data access, and detect anomalous action sequences.
- **Retrying across channels to evade limits:** rate limits and abuse state belong to the shared workflow and do not reset when switching from chat to phone.
- **Claiming to be a manager, partner, or authority figure:** verify through defined organizational procedures; self-claims never translate into system permissions.
- **Asking an agent to log in on the user's behalf to test:** never issue user sessions to support as a standard part of recovery. Special support tools, if any, require separate scoping and auditing.

Denial-of-service vectors must also be avoided. Someone opening a ticket or reporting a lost account must not automatically suffice to lock the victim's account. Security restrictions require predefined conditions, limits, and authority.

Before verifying case access permissions, public responses must avoid leaking whether an account exists. Inside the internal console, account lookup and status viewing must also be duty-scoped rather than treating every support agent as authorized to look up any user.

## 11. Scenarios to verify during implementation

| Scenario | Expected outcome |
|---|---|
| Tenant A agent submits review for tenant B case | Rejected at receiving service, not merely hidden in console UI |
| Caller alters `agentId` or role in request | Identity and permissions come from verified sources; self-declared fields do not escalate privileges |
| Valid workload, but agent lacks permission on ticket | Requested action is not executed |
| Agent has permission, but service token has wrong audience | Call is rejected |
| Review references evidence from another recovery case | Rejected with appropriate audit trail |
| Retrying with same idempotency key and same payload | Returns corresponding result without creating extra submissions or recovery permissions |
| Reusing key with different payload | Conflict detected per contract |
| Case expires after review was submitted | Decision or execution does not use stale outcome to bypass expiration |
| Ticket marked `CLOSED` | Credentials and sessions do not change solely due to that status |
| Two agents act concurrently on stale case version | Concurrency handled; does not create two decisions or two unintended single-use permissions |
| Credential changed, but network response lost | Result queryable and reconcilable; does not mutate again or blindly mint more permissions |
| Verification or authorization service unreachable | Holds request or fails safely; never permits by default |
| User pastes OTP into ticket | Process exists to handle secret exposure and copies across integrations |
| Support request from unverified caller | Does not leak account existence or perform locks or credential changes outside permitted conditions |

These tests must cover internal APIs, message consumers, and data access permissions. Console testing only proves one UI restricts actions; it does not prove other call paths enforce the same boundary.

Operationally, monitor escalated case counts, submissions rejected for authorization errors, expired-evidence usage rates, review wait times, and status update lag. Fast ticket closure count should not be the sole metric, as it pressures agents to skip verification steps.

The support service fulfills its responsibility when users receive clear guidance, agents have proper tools to handle cases, and all account-control changes continue flowing through authoritative owners. That boundary ensures a compromised agent account, ticket, or support integration does not immediately become power over users' passwords, MFA, passkeys, and sessions.
