# Privileged Access Requests

## 1. Access Requests Are the Starting Point of Controlled Privilege

In Privileged Access Management (PAM), an access request is a proposal to use a sensitive privilege to complete a specific task. The request must clarify who will perform the action, on which resources, using what privileges, during which time window, and for what reason.

For example, "need production admin access" is not sufficient to make a decision. An auditable request describes: an on-call engineer needs to read payment service status on two registered production hosts, within an incident-handling window, through a session broker, using a diagnostic role that does not allow configuration changes.

In the Approval workflow chapter, a request is the input to the review process, not an executable grant of access. It connects business need with asset inventory, least privilege, Just-in-Time (JIT) provisioning, Just Enough Administration (JEA), vaulting, credential management, and session monitoring.

Four distinct objects must be differentiated:

| Object | Meaning | What cannot yet be inferred |
|---|---|---|
| Request | A subject proposes an access scope | Access has been permitted |
| Decision | An authorized person or policy approves or rejects a specific request revision | A credential has been issued or a session has been opened |
| Grant | The system records a specific privilege along with enforcement conditions and expiration | Every session can continue indefinitely |
| Session/use | An actual use of the privilege at an enforcement point | All activity outside the session is controlled |

A good workflow does not merely collect explanations. It translates a need into a scope that can be evaluated, enforced, revoked, and reconciled with evidence.

## 2. Who Requests, Who Uses, and Who Is Accountable?

These three roles may belong to different parties:

- **Requester:** the person or service creating the request.
- **Privilege beneficiary (acting subject):** the identity that will be permitted to activate and perform the work.
- **Business or resource owner (accountable party):** the party confirming that the purpose and scope fall within their responsibility.

When a manager submits a request on behalf of a vendor engineer, the manager logging in does not prove the engineer is permitted to use the privilege. The system must separately identify the requester, the beneficiary engineer, the relevant organization, and the authorization basis for submitting on someone's behalf. If there is a chain of callers and intermediary services, the audit trail must preserve the relationship among the parties instead of collapsing everything into a single technical account.

Regular users must not be allowed to arbitrarily pick another person's identity to receive privileges. On-behalf-of request capabilities must have dedicated permissions, target restrictions, and corresponding audit trails.

For service accounts and workloads, the using subject may be a maintenance job, pipeline, or automated service. The request creator may still be human, but the grant must be bound to the workload identity and an appropriate execution scope. Do not place an administrator's credential into a pipeline merely to simulate a workload identity.

Accepted identities must come from an authoritative authentication source. Display names, emails, or labels entered by a client are only descriptive data until verified. A random request ID likewise does not replace authorization checks for viewing and acting on a request.

## 3. Describing the Need Before Choosing Privileges

### 3.1. Write the Task Using Verbs and Resources

A useful description has three parts:

> Perform **a specific action** on **a defined set of resources** to achieve **a verifiable business outcome**.

Example:

> Read process status and scoped logs on two payment application hosts to determine the cause of queue growth during incident INC-241.

This statement helps reviewers evaluate whether log-read access, service-restart access, or configuration-edit access is required. It also helps exclude sensitive data from scope when the task only requires operational metrics.

Access justification should not merely be "support", "troubleshooting", or a ticket link. A ticket is reference data; the system still needs to verify whether the requester is authorized to associate that ticket with those resources and that task. An open incident does not automatically grant administrative privileges to every team member.

### 3.2. Select Roles from a Managed Privilege Catalog

Predefined privilege profiles should be offered: read-only diagnostics, restarting a specific service, managing a configuration group, or running a maintenance task. Each privilege profile must specify its actual capabilities, applicability conditions, owner, and version.

Do not judge a privilege by its name alone. A role labeled "read-only" might allow reading secrets, customer data, or information sufficient to escalate privileges. A seemingly diagnostic command might include a subcommand execution or file modification feature depending on how it is invoked. Restrictions must be based on capabilities enforced at the target, not merely labels on a form.

If the work does not match an existing profile, a dedicated scope-review workflow may be required. Do not automatically fall back to full administrative access just because the catalog is missing a narrower option.

### 3.3. Consider Indirect Privilege Paths

The privilege scope must account for practical impact:

| Proposed privilege | Question to clarify |
|---|---|
| Read a secret from a vault | Which systems does the secret grant access to, and can it be copied and used outside the session? |
| Modify deployment configuration | Can the change cause the workload to run under a stronger identity? |
| Manage permission groups | Can the subject add themselves or others to a privileged group? |
| Operate a service | Can the subject replace the executable, startup parameters, or service run-as identity? |
| Access a console | Can the subject reach disks, credentials, or other administrative paths? |

The request must expose significant capabilities to the decision maker, rather than merely describing the interface the user will open.

## 4. Minimum Dataset of a Request

Specific fields depend on the system, but an evaluable request typically needs the following groups:

| Group | Required data | Purpose |
|---|---|---|
| Identity | Requester, beneficiary subject, relevant organization or tenant | Verify permission to submit, receive, and activate |
| Work | Purpose, task, incident/change reference if applicable | Establish need and basis |
| Resources | Resource reference, environment, owner | Bind to the exact target and route review |
| Privileges | Role profile, actions, account profile if needed | Bound the privileges that can be granted |
| Time | Activation window, absolute deadline, session duration | Prevent privileges from outliving the need |
| Access method | Permitted broker or channel, applicable device conditions | Bind the decision to the enforcement path |
| Evidence | Recording, task audit, required correlation data | Ensure post-hoc inspectability |
| Lifecycle | Cancellation, revocation, expiration, and task completion conditions | Ensure the privilege has an endpoint |

### 4.1. Distinguish Proposed Data from Verified Data

The requester may propose resources, roles, and times. The server must reconcile them against authoritative inventory and current policy before using them as decision inputs.

For example, a client sending `resource_ref=payments-app-01` does not mean that resource belongs to the user's tenant. The server side must resolve the resource, verify tenant association, environment, owner, and permission to request access.

Do not trust client-supplied fields such as `approved=true`, `risk=low`, `owner_confirmed=true`, or `recording_optional=true`. Verification results, risk classification, and decisions belong to authoritative parties.

### 4.2. Resources Must Be Sufficiently Precise and Have Stable Meaning

Display names and IP addresses can change or be reused. Requests should reference resource identities in the asset inventory, along with attributes relevant to the decision.

For dynamic resource groups, the meaning of selecting a group must be clearly defined. A decision for the set of members at approval time differs from a decision for all current and future resources carrying that label. Do not allow adding a member to a group to silently expand an already-approved grant.

Handling options include freezing the resolved target set or using an approved dynamic group policy with change controls on membership. Whichever option is chosen, the decision maker and enforcement point must share the same understanding of scope.

### 4.3. Do Not Put Secrets in Requests

A request form is not a place to send passwords, private keys, access tokens, or copies of secrets from a vault. When credentials are needed, the request should only reference an account profile, secret reference, or permitted credential-issuance mechanism.

Reasons and attachments should also avoid sensitive data that does not serve the decision. For example, describing an error via an incident ID and relevant operational metrics is usually more useful than pasting raw logs containing customer data.

Masking a field in the UI is insufficient if the content still appears in notifications, exports, or audit logs. Access controls for viewing each piece of data must be defined, and unnecessary copying channels must be restricted.

## 5. Designing Explicit Time Bounds

JIT is only meaningful when timestamps and limits are defined and enforced. "Grant 30 minutes" does not specify whether the 30 minutes start at submission, approval, or session opening.

A model can distinguish:

| Timestamp or limit | Meaning |
|---|---|
| Submission time | When the server accepts a valid request |
| Decision deadline | After this point, the stale request is no longer eligible for approval |
| Activation window start | Earliest time the grant may begin to be used |
| Activation window end | After this point, no new uses may be opened |
| Absolute access deadline | All privileges within that scope must terminate per enforcement policy |
| Maximum duration per session | Limit measured from when the session is actually accepted |
| Use or session count | Can limit to single-use, multi-use, or concurrency caps |

Timestamps require explicit timezones and must be evaluated by the server using a trusted time source. An example session deadline:

```text
effective_session_deadline =
    min(session_started_at + session_max_duration,
        grant_absolute_deadline,
        other applicable mandatory limits)
```

This is an illustrative formula, not a rule for every product. If the design allows a session to continue beyond the session-opening window, that must be stated explicitly and remain subject to the absolute access deadline.

If an approver approves too late, the system must not automatically shift the entire access window forward. The user may need to modify or recreate the request per workflow, because the new timeframe may fall under a different shift, change schedule, or risk condition.

For recurring tasks, do not use an indefinitely open request as a substitute for standing privilege management. If a periodic or automated mechanism is needed, scope, schedule, identity, policy expiration, and per-run issuance conditions must be defined.

## 6. Request Lifecycle and Checkpoints

An illustrative flow:

```mermaid
flowchart TD
    A[Draft] --> B[Submit request]
    B --> C[Verify identity, resources, and scope]
    C -->|Missing or invalid data| D[Return error or request clarification]
    D --> A
    C -->|Valid| E[Pending decision]
    E -->|Rejected| F[End: rejected]
    E -->|Requester cancelled| G[End: cancelled]
    E -->|Timed out| H[End: expired]
    E -->|Specific revision approved| I[Decision recorded]
    I --> J[Check conditions and issue grant]
    J --> K[Activate via enforcement point]
    K --> L[Session or use]
    L --> M[Terminate and reconcile]
```

State names depend on the system. What matters is preserving business meaning and not confusing request state with privilege or session state.

### 6.1. At Request Submission

The server must check at minimum:

1. The caller is authenticated and authorized to create this type of request.
2. The beneficiary subject is valid; any on-behalf-of relationship has been verified if applicable.
3. The resources and privilege profile exist and fall within permitted scope.
4. Purpose and required fields are sufficient for evaluation.
5. Time bounds are valid and do not exceed applicable limits.
6. No client-supplied fields impersonate an authoritative decision.
7. The request carries a revision so subsequent actions bind to the exact content.

A valid validation result means the request is eligible to enter the decision workflow, not that it has been approved.

### 6.2. While Pending Decision

Users need to see who or what decision type the request is waiting on, remaining time before expiration, and how they can supplement data. They should not be forced to submit duplicate requests just because progress is invisible.

A notification is only a reminder. A link or button in an email does not by itself prove the clicker has approval authority. The server must still authenticate the actor, check authority, and verify current state before recording a decision.

When an identity is disabled, a resource is removed from scope, or a mandatory policy changes, pending requests must be handled according to clear rules. Do not let an old request become a way to bypass current conditions.

### 6.3. After the Decision

The issued grant must be bound to the decided request and revision, the beneficiary subject, resource set, privileges, time bounds, and relevant conditions.

The enforcement point must verify the grant upon activation. An approved user must not reuse that decision for other resources, other accounts, or an access path that bypasses mandatory controls.

Being approved to enter a session broker does not imply permission to read the administrative password. If the task only requires a broker-mediated session, the vault can supply the credential to the broker via integration rather than exposing the secret to the user.

## 7. Modifying Requests and Preserving Decision Meaning

A decision must remain bound to the content the authorized party reviewed. If the request changes afterward, "approved" cannot continue to represent every version.

Material changes typically include:

- Changing the beneficiary subject or on-behalf-of relationship.
- Adding resources, changing environments, or expanding target groups.
- Changing the account profile, actions, or privilege level.
- Extending duration, increasing session counts, or changing the usage window.
- Switching to a channel with weaker controls.
- Removing recording or changing mandatory device conditions.

One design closes the old revision and sends the new revision back for re-decision. Another creates a new request referencing the prior one. Both must ensure an old decision is never applied to unreviewed scope.

Even narrowing scope requires deliberate rules. A system may allow granting a subset if policy permits and the audit trail makes it explicit, but it must never assume every edit preserves decision validity.

If an approver opens revision 3 while the request has meanwhile advanced to revision 4, an approval action targeting revision 3 must be detected as stale. Do not silently record it as a decision for revision 4.

### Example of Improper Scope Modification

Initially, a request proposed reading logs on one staging host for 15 minutes. After approval, the requester changed the target to production and added restart permission.

This changes environment, resource, and action. The grant must not retain approved status based on the old content. The system must reject using the old decision and route the new scope through the appropriate workflow.

## 8. Handling Duplicate Submissions, Concurrency, and State Changes

### 8.1. Retries Must Not Create Unintended Grants

Clients may retry due to timeouts or repeated clicks. Deduplication must distinguish retrying the same operation from submitting a new work request.

An idempotency key can be scoped to the caller, tenant, and submission operation per system policy. If the same key is sent with different content, the server must detect a conflict rather than silently altering the old request's scope.

Request deduplication alone is not enough to prevent duplicate privilege issuance. Grant creation, session activation, and event processing must also check object identity, state, and corresponding usage limits.

### 8.2. Cancellation and Approval Can Occur Concurrently

Suppose a user cancels a request while an approver has the decision page open. The server must enforce deterministic state transitions and check revision or equivalent preconditions when writing.

If cancellation has taken effect, a late approval must not resurrect the request. If a grant was already issued prior to cancellation, handling must transition to revoking the grant across its scope rather than merely relabeling the request as "cancelled".

### 8.3. Late Events Do Not Supersede Authoritative State

An "approved" notification may arrive after a cancellation or revocation event. A consumer must not re-provision privileges simply because it just received that message.

Before creating a grant or provisioning access at the target, the system must check the authoritative revision, current state, expiration, and scope. When grant or revocation outcomes cannot be confirmed, keep an unconfirmed state and reconcile; do not report success merely because a command was dispatched.

## 9. End-to-End Example: Payment System Diagnostic Request

### 9.1. Context and Scope

An on-call engineer needs to read service status and scoped operational logs on two application hosts in the payment system. The work does not require modifying configuration, restarting services, reading secrets, or opening a full administrative shell.

The organization already has a suitable diagnostic privilege profile, and the session broker can enforce the necessary conditions. If the actual integration cannot enforce that scope, the system must treat it as an unmet condition rather than merely recording limits on the form.

The illustrative window is 2026-11-26, timezone UTC+07:00:

| Item | Proposed value |
|---|---|
| Subject | On-call engineer with an individual identity |
| Targets | Two resource references selected from production inventory |
| Actions | Read service status and permitted logs |
| Activation | From 14:00 until before 14:15 |
| Session duration | Maximum 20 minutes |
| Absolute access deadline | 14:30 |
| Session count | One broker session with a session-controlled target set |
| Conditions | Required authentication strength, compliant device, mandatory recording |
| Basis | INC-241 and task description |

If the session starts at 14:05, the duration-based deadline is 14:25. If it starts at 14:14, the deadline is capped at 14:30. Once the activation window closes, having an approved request does not allow opening a new session.

### 9.2. Illustrative Proposed Payload

```json
{
  "request_type": "privileged_diagnostic_session",
  "beneficiary_ref": "principal-oncall-17",
  "resource_refs": [
    "asset-payments-app-01",
    "asset-payments-app-02"
  ],
  "permission_profile_ref": "payments-diagnostics-v3",
  "purpose": "Doc trang thai dich vu va log van hanh de dieu tra hang doi tang",
  "work_reference": "INC-241",
  "requested_window": {
    "not_before": "2026-11-26T14:00:00+07:00",
    "activate_before": "2026-11-26T14:15:00+07:00",
    "absolute_access_until": "2026-11-26T14:30:00+07:00",
    "session_max_seconds": 1200,
    "session_limit": 1
  },
  "requested_channel_ref": "payments-session-broker"
}
```

This is synthetic data to illustrate the model, not a product API. Reference values and time fields do not carry authorization weight simply by appearing in JSON.

The requester is derived from the verified authentication context. The server must also validate the beneficiary subject, resources, privileges, channel, and incident. Users must not supply their own approver list to bypass routing policy.

### 9.3. Server-Enriched Data

After validation, the system may append:

- Server-generated request ID, revision, and receipt timestamp.
- Authenticated requester identity and on-behalf-of relationship, if any.
- Resolved resource set, owners, and profile version.
- Mandatory conditions and applied policy basis.
- Pending decision state, decision deadline, and authorized decision makers.
- Audit references to track changes and outcomes.

This data is not proof that a session ran. When grants and sessions are created, they carry their own references and lifecycle events for correlation.

### 9.4. Decision and Enforcement

The authorized party reviews the fixed revision, purpose, production targets, and actual profile capabilities. If only one host is approved, the workflow must accurately represent the decided subset and how the requester accepts or adjusts the scope.

At activation, the broker verifies the subject and active grant. Credentials are retrieved or issued via vault integration without appearing in the request payload. Target permissions and session controls must enforce the approved limits.

If the engineer needs to restart a service after reading logs, they must request a new scope through the workflow. A note saying "also need to restart" does not elevate an active session.

## 10. Emergency Requests and Third-Party Access

### 10.1. Emergency Is a Request Type with Dedicated Rules

Critical incidents may require an expedited or pre-staged break-glass path. The request must state the emergency reason, impact, scope, identity, and duration.

The organization must define who may initiate it, which conditions trigger it, which controls remain mandatory, who is notified, and how post-event review occurs. Selecting "emergency" must not automatically waive authentication, expand scope, or skip auditing.

If an emergency path permits grant-first with post-event review, that decision must fall under an authorized policy and be truthfully reflected in evidence. Do not label it as pre-approved by someone who never reviewed the request.

### 10.2. Vendors Need Individual Subjects and Accountability

Third-party requests should identify the performing engineer, vendor organization, internal sponsor, supported resources, and relevant contract or engagement expiration.

Do not grant access to a shared identity and write the performer's name in the reason box as a substitute for individual attribution. If the engineer changes, treat it as a change of beneficiary subject and handle it under the corresponding rules.

Remote connectivity paths, PAM privileges, and target privileges must be evaluated separately. An active VPN account must not extend an expired administrative grant.

## 11. Cancellation, Expiration, Revocation, and Completion

These four outcomes may be related but are distinct:

| Outcome | When it occurs | What must be verified |
|---|---|---|
| Request cancellation | Request is no longer needed before or during processing | Have any grants or sessions already been spawned? |
| Request/grant expiration | The corresponding deadline has passed | Does the enforcement point block activation or continuation on time? |
| Revocation | Access must end due to a new decision or risk event | Have new uses been blocked and existing sessions handled? |
| Task completion | Work reached its outcome or was closed | Have related privileges, sessions, and credentials been cleaned up? |

Closing a ticket does not guarantee target privileges were cleaned up. Likewise, closing a broker session does not automatically revoke a credential the user already read or a token issued via another path.

If the model involves credential disclosure, rotation, expiry, dependent consumers, and operational impact must be assessed by credential type. Do not assume rotating every secret after every request or assume changing request status automatically rotates target passwords.

The system should separately record revocation intent, dispatch of the command to the enforcement point, and confirmed outcome. When an integration has not responded, operators must see the unconfirmed portion for reconciliation.

## 12. Evidence Must Link Need to Action

The evidence chain should be able to answer:

```text
Who submitted and on whose behalf?
    -> What task, resources, privileges, and timeframe were requested?
    -> Which revision was validated and decided?
    -> Which decision produced which grant?
    -> Which subject activated the grant and at which point?
    -> Which sessions or uses actually occurred?
    -> How did privileges and sessions terminate?
```

Significant events may include draft creation, submission, return for clarification, revision change, decision, cancellation, expiration, grant creation, activation, activation denial, and revocation. Each event needs sufficient actor, server timestamp, object reference, revision, and outcome data to link the chain accurately.

Do not correlate events solely by person name or IP address. One person can have multiple concurrent requests; IPs can be shared or change over time. Request ID, grant ID, and session ID help distinguish them, though reading those records must still remain access-controlled.

Evidence must also record observability limits. Request logs show the proposed scope, not proof the user stayed within it. Recordings show activity inside the recorded access path, and do not automatically cover actions outside that path.

People authorized to submit or approve requests must not implicitly have permission to modify or delete evidence. Access to logs, recordings, and exports must be governed on a need-to-know and accountability basis to prevent turning the audit system into a leak vector for secrets or sensitive data.

## 13. Common Design Mistakes

| Mistake | Consequence | Correction |
|---|---|---|
| Only a "reason" box and an "request admin" button | Actual privilege scope cannot be determined | Add resources, profile, actions, and time bounds |
| Using a ticket in place of all checks | Ticket is misused as false proof of authorization | Verify linkage to the work and resources |
| Trusting client-supplied owner or risk level | Routing and decisions rely on spoofed data | Resolve from authoritative sources |
| Submitting on behalf without storing the beneficiary | Unknown who is authorized to activate | Separate requester, beneficiary subject, and delegation basis |
| Keeping a decision when scope expands | Granted privileges exceed what was reviewed | Bind decisions to revisions and edit rules |
| Only writing "30 minutes" | Undefined start and end times | Define activation window and absolute deadline |
| Closing a request instead of revoking | Grants or sessions remain active | Track lifecycle and outcomes at each layer |
| Allowing passwords in descriptions | Secrets leak into notifications, audits, and exports | Use references and appropriate vault integrations |
| Auto-opening direct access when the broker fails | Controls used for the decision are lost | Handle unmet conditions according to policy |
| Resubmitting creates extra grants | More privileges exist than permitted | Enforce deduplication and limits at issuance and use |

## 14. Practice: Modeling a Request

This can be practiced on a lab system or with a written request specification, without production credentials.

1. Choose a specific task, such as reading the status of a test service.
2. Identify the requester, beneficiary subject, and resource owner.
3. Select a resource reference and profile sufficient for the task, explicitly stating out-of-scope capabilities.
4. Define the activation window, session duration, absolute deadline, and use count.
5. Choose the access path, credential usage method, and required evidence.
6. Write out a complete revision along with the server-verified fields.
7. Describe what happens when the request is returned, edited, cancelled, or expired.
8. Describe how the request, decision, grant, and session are linked when access is actually provisioned.
9. Describe how termination of access is confirmed, including unconfirmed portions if an integration fails.

A useful output is a request where the authorized party understands the task and impact, the enforcement point can translate it into concrete permissions, and a later reviewer can connect the decision to actual usage. A fully populated request whose scope cannot be enforced is not yet a controlled grant.
