# What is Psychological Acceptability

> **Chapter:** Human factors  
> **Lesson:** What is psychological acceptability  
> **Scope:** Secure Design Principles — designing security mechanisms so that humans can understand, correctly use, and maintain secure behavior in daily work.

## Learning Objectives

After this lesson, learners can:

1. Explain **psychological acceptability** in security and why this principle belongs to secure system design, not only UI design.
2. Analyze cases where users accidentally select wrong permissions, ignore warnings, share accounts, or look for workarounds because security processes are hard to use.
3. Apply **secure defaults, least privilege, fail secure, defense in depth, complete mediation** when designing login, MFA, authorization, data sharing, and administration flows.
4. Design notifications, error feedback, dangerous action confirmations, revocation, and recovery mechanisms so that they are easy to understand without bypassing policy.
5. Incorporate user behavior and information trustworthiness requirements into threat models, API contracts, and architectural decisions.
6. Evaluate security experience quality through comprehension, permission selection accuracy, and actual server-side impact, rather than just click counts or completion rates.
7. Use checklists and practical scenarios to review designs before deployment.

## 1. Core Concept

**Psychological acceptability** is a security design principle requiring that protection mechanisms be **easy to understand, easy to use correctly, and aligned with how humans perform their work**. Users are more likely to comply when the secure action is the natural, logical action with predictable outcomes. Conversely, if security is too difficult to use, lacks information, or causes confusion, they may accidentally make wrong choices, ignore warnings, or find ways to work around it.

This principle is tied to the system protection principles of **Jerome Saltzer and Michael Schroeder**. The idea is not to eliminate all obstacles, but to design the interaction with protective measures so that humans use them **consistently and accurately**.

Consider comparing two ways of sharing a document:

- Interface A has a single “Copy link” button. Clicking it automatically makes the document public. A user wants to send the URL to two colleagues but accidentally opens access to anyone with the link.
- Interface B keeps the document private by default, lets the user invite two colleagues with view permissions, and clearly displays who has access. Sharing outside the organization requires an intentional decision and must pass permission checks.

Interface B may require an extra step, but the user is **much more likely to complete the secure goal accurately**. That is psychological acceptability in practice.

### 1.1. What This Principle Does Not Claim

| Misconception | Accurate Interpretation |
|---|---|
| “Secure means as few steps as possible” | Additional steps may be necessary for high-risk actions if they have a clear purpose and explanation. |
| “User preference is enough” | High completion rates do not prove permissions were granted correctly or assets were protected. |
| “Having a warning popup makes it secure” | Generic warnings can be ignored; permission checks must be enforced independently. |
| “This is only the UX designer’s job” | APIs, policy engines, business states, recovery flows, and access controls determine actual outcomes. |
| “Users must read the documentation first” | The system should make secure choices easy to recognize and correct by default, rather than relying entirely on memory. |
| “If an action is blocked, UX has failed” | Denying policy-violating actions is necessary; messages must help users understand and resolve them through legitimate channels. |

### 1.2. Why Is It Important for Secure Design?

Secure design must protect data and systems under real-world conditions, including work pressure, limited attention, varying skill levels, and social engineering attempts. A mechanism that is algorithmically sound can still create risk if humans repeatedly operate it incorrectly.

Psychological acceptability helps close the chain:

1. **Policy:** who is allowed to do what on which resource.
2. **Presentation:** do users see and understand those permissions?
3. **Selection:** can they achieve their goal with only the necessary level of access?
4. **Enforcement:** does the server verify identity, tenant, and actual policy?
5. **Feedback:** do users receive accurate status and know how to fix mistakes?

Therefore, this principle directly relates to trust boundaries, minimizing attack surface, secure defaults, and failing securely.

## 2. Humans Are Part of the Threat Model

A threat model typically describes assets, threat actors, data flows, and trust boundaries. With human factors, we must also ask: **which human makes a security decision, what information is presented to them, what might they misunderstand, and what consequences does the system suffer?**

| Interaction Point | Decision to Make | Risk When Poorly Designed |
|---|---|---|
| Login | Can the user recognize the legitimate page and authentication request? | Phishing, accidentally approving MFA prompts. |
| Inviting members | Which recipients and what permissions? | Granting Editor/Admin instead of Viewer. |
| Sharing documents | Internal or public, and for how long? | Unintended broad access, inability to revoke downloaded copies. |
| Configuration changes | Which environment/tenant is affected? | Enabling dangerous configurations in production. |
| Account recovery | Through which channel is ownership proven? | Weak recovery paths undermining MFA effectiveness. |
| Handling alerts | Stop, investigate, report, or proceed? | Ignoring real risks due to vague or noisy alerts. |
| Emergency access | When to use break-glass, and for how long? | Privilege abuse, lack of approval and audit trail. |
| CLI/API operations | Which targets and environments are impacted? | Deleting data or changing permissions in the wrong scope. |

### 2.1. Distinguishing Mistakes, Workarounds, and Abuse

**Unintentional mistake:** a user thinks “Anyone with the link” means colleagues with the link, when in fact people outside the organization can access it.

**Workaround behavior:** the partner sharing process takes days, so employees send data via personal accounts to get their work done.

**Manipulation:** an attacker repeatedly sends MFA push requests until the user approves one just to stop the notifications.

**Intentional abuse:** an administrator uses emergency privileges to access data unrelated to their duties.

The first three categories highlight the role of guidance, working conditions, and interface design; the last category requires access controls, auditing, and separation of duties. All require human-behavior-informed design, yet **none replace server-side security controls**.

## 3. User Mental Models and Cognitive Load

A **mental model** is how a user believes the system works. A secure interface must keep that mental model aligned with actual permissions and effects.

If someone sees “Editor” without knowing whether an Editor can delete, download, or reshare, they cannot choose permissions accurately. If a “Saved” button appears while a permission change is still pending approval, they may assume the document is already protected or shared.

### 3.1. Common Causes of Misunderstanding

- Using technical terms like scope, principal, tenant, or role without explaining real-world outcomes.
- Role names that sound similar but have different capabilities.
- Not displaying recipient counts, organizational boundaries, or permission expiration.
- Multiple confirmation steps with identical text leading to habitual clicking.
- Reporting success prematurely before a transaction or asynchronous job completes.
- Generic error messages that leave users unsure what to do next.
- Multiple paths for the same goal with inconsistent policies, causing surprises.

### 3.2. How to Improve

| Issue | Appropriate Design |
|---|---|
| Confusing permission names | Display concrete capabilities: “Can view and download, cannot edit”. |
| Unclear scope | Show tenant, recipients, resource, duration, and current permissions. |
| Too many choices | Make the secure option the default; show advanced options only when legitimately needed. |
| Repeated warnings | Warn only at meaningful risk boundaries; state concrete consequences. |
| Unclear status | Distinguish submitted requests, pending approval, applied, failed, and denied. |
| Unclear error recovery | Allow reviewing, revoking, or submitting modification requests within permitted bounds. |

The goal is to reduce how often users must guess security meanings. For high-risk operations, the system may require confirmation, but it must help users know exactly what they are confirming.

## 4. Seven Criteria for Evaluating Psychological Acceptability

### 4.1. Clarity

Users understand who gets access, which permissions are granted, and what happens after confirming. Button labels describe the outcome, rather than just saying “OK” or “Continue”.

### 4.2. Secure Defaults

New documents are private; suggested roles carry minimal permissions; administrative privileges are not enabled automatically; external sharing channels are restricted. Users expand permissions only intentionally and when conditions are met.

### 4.3. Risk-Proportional Friction

Reading an already-authorized document does not need multiple dialogs. Granting Admin privileges or exporting sensitive data may require re-authentication, detailed confirmation, or an independent approver.

### 4.4. Accurate Feedback

The system distinguishes allowed from completed, queued from delivered, and saved from committed. Do not report “Shared” simply because the API accepted a request before permissions were applied.

### 4.5. Easy Correction and Recovery

Users can inspect granted permissions, revoke them when authorized, cancel pending requests, and know how to recover an account securely. Do not promise to revoke data that recipients have already downloaded.

### 4.6. Consistency

The same permission type has the same meaning across web, mobile, CLI, and API. Policy enforcement is consistent across user screens, the admin console, and background jobs.

### 4.7. Accessibility

Protection mechanisms work with keyboards, assistive technologies, small screens, slow networks, and authentication methods suited to diverse user groups. Do not force everyone to rely on a single device or sensory/motor capability when sufficiently protective alternatives exist.

## 5. Relationship to Other Security Principles

| Secure Design Principle | Role of Psychological Acceptability | Example |
|---|---|---|
| **Least privilege** | Makes minimal permissions easy to select and understand. | Suggest Viewer for newly invited users; clearly display Editor capabilities. |
| **Secure defaults** | When undecided, the state remains secure. | Only invited users can view a document. |
| **Fail secure** | On error, do not grant access; give users a valid remediation path. | If the policy engine times out, do not perform the permission grant. |
| **Defense in depth** | Humans can err; multiple technical layers still limit impact. | Server authorization, MFA, permission bounds, audit logging. |
| **Complete mediation** | No UI/CLI/API path bypasses controls. | A direct share request via API still checks resource and tenant. |
| **Separation of duties** | Requesters and approvers clearly understand roles and responsibilities. | Sensitive permission changes require independent approval. |
| **Minimize attack surface** | Avoids forcing users toward uncontrolled sharing tools or paths. | Integrate legitimate permission workflows directly into the product. |

Psychological acceptability **does not replace enforcement**. Good UI guides choices; the trusted layer decides whether those choices are applied.

## 6. Central Scenario: Document Sharing

Consider a multi-tenant document storage platform with three options:

1. Invited people only.
2. All members of the organization.
3. Anyone with the link, if organization policy permits.

If a “Copy link” button automatically enables the third option, users may unintentionally make data public. Proper design must separate **copying the link** from **changing the access scope**.

### 6.1. Proposed Flow

~~~mermaid
flowchart TD
    A["Open Share"] --> B["Default: Invited people only"]
    B --> C{"Select scope"}
    C -->|Invite specific people| D["Enter recipients and choose minimal permission"]
    C -->|Internal organization| E["Clearly display internal scope"]
    C -->|Public via link| F["State risks clearly and set expiration"]
    D --> G["API verifies actor, tenant, resource, and policy"]
    E --> G
    F --> G
    G --> H{"Allowed?"}
    H -->|No| I["Deny and offer legitimate alternative"]
    H -->|Yes| J["Apply change, record evidence"]
    J --> K["Display effective permissions and how to revoke"]
~~~

To keep the flow secure:

- Start with private access; suggest Viewer when appropriate.
- Display the description “People outside the organization with the link can access” instead of the label “Public”.
- When sharing externally, guide users to an intentional decision; if prohibited by policy, do not allow bypassing via a Continue button.
- Limit permissions and duration when business requirements allow.
- The server verifies the authenticated identity, tenant, resource, and policy.
- Feedback confirms success only after the change is actually applied.
- Provide a place to view recipients and revoke access within technical limits.

### 6.2. Outcome Comparison

| Factor | Poor Design | Proper Design |
|---|---|---|
| Default | Anyone with link | Invited people only |
| Permissions | Unexplained Editor | Viewer, capability description, and expansion options |
| Impact visibility | Unclear who can access | Displays organization, recipients, expiration |
| Authorization | Frontend hides button and assumes safety | Server checks on every execution path |
| Errors | Reports saved successfully even when API fails | Reports not applied and provides remediation path |
| Revocation | Hard to find access list | Dedicated screen to review and revoke |
| Audit trail | Logs only clicks | Audit of committed permission changes |

**Limitation to state clearly:** revoking new access does not mean downloaded copies can be recalled. Security notifications must reflect actual impact.

## 7. Warnings and Warning Fatigue

**Warning fatigue** occurs when users pay less attention after encountering many similar, repetitive, or low-value warnings. A system with dozens of popups can be less secure than one that warns only at the right moment.

Weak warning:

> This operation may be unsafe. Do you want to continue?

More helpful warning:

> You are about to allow people outside the organization to view the HR report. Recipients can save copies. Please verify recipients and expiration before sharing.

When the operation is permitted, provide “Review recipients”, “Cancel sharing”, and a confirmation button describing the specific action. If policy prohibits sharing, present only valid options, with no policy-override button.

### 7.1. Designing Friction by Risk

| Risk | Example | Appropriate Interaction |
|---|---|---|
| Low | View an already-authorized document | Few steps, standard feedback. |
| Medium | Invite a colleague as Editor | Show effective permissions and recipients; allow editing before confirming. |
| High | Public sharing, large data export | Verify purpose, scope, duration; may require re-authentication or approval. |
| Very high or prohibited | Delete audit evidence, grant policy-violating permissions | Deny or enforce mandatory approval workflow; no ad-hoc bypass. |

These tiers are examples; the system must base its controls on its actual threat model and policies.

### 7.2. Avoid Pressuring Users

Do not use artificial countdowns, overly prominent continue buttons, hidden cancel buttons, or fear-inducing phrasing to push users into granting broad permissions. Those are **dark patterns** that produce uninformed decisions.

Security systems should help humans make **informed choices**, not exploit haste or confusion.

## 8. Login, MFA, and Account Recovery

Strong authentication mechanisms must be convenient enough for legitimate users to use properly while resisting manipulation.

### 8.1. Login Journey

- Help users recognize the trusted application and authentication request source.
- Support password managers or passkeys when appropriate to reduce manual secret entry.
- When MFA is required, clearly state which action is being confirmed.
- Allow denying and reporting unrecognized authentication requests.
- After login, display the session and privilege level appropriate to the context.

### 8.2. MFA Does Not Automatically Solve All Risks

Some methods like OTP can be phished into fake pages. Push approvals can be abused when attackers flood notifications. Solutions like passkeys/FIDO2/WebAuthn, when properly implemented, provide stronger phishing resistance due to origin binding, though device support and recovery must be considered.

Avoid designing context-free “Approve?” prompts. Provide relevant details about the ongoing action and a clear way to deny. Limit repeated requests, detect anomalous behavior, and protect fallback methods.

### 8.3. Recovery Can Become the Primary Attack Path

A strong MFA policy is undermined if support staff can disable MFA using only a user’s public information. Recovery mechanisms need to:

1. Verify ownership proportionally to account sensitivity.
2. Rate-limit attempts and defend against social engineering and guessing.
3. Provide a path for users who lost a device or have difficulty accessing the primary method.
4. Communicate status and safe next actions.
5. Log changes to authentication methods and sensitive recovery events.

Psychological acceptability includes **failure scenarios**: lost devices, poor networks, expired tokens, or inability to complete a security step.

## 9. Least Privilege Must Be Expressed as Understandable Capabilities

Roles like Viewer, Editor, and Admin do not necessarily mean the same thing across systems. Users may not know whether an Editor can reshare or delete.

| Label | Details to Clarify |
|---|---|
| Viewer | Can they view, download, print, copy, or reshare? |
| Editor | Can they edit, delete, change permissions, or export data? |
| Admin | To what extent do they manage users, policies, billing, audit, and data? |

A good design lets users select narrow permissions scoped to a **specific resource**, time-bounded when needed, and reviewable. If someone only needs to edit one report for a week, the system should not encourage requesting workspace-wide admin rights.

### 9.1. Just-in-Time Permission Requests

Applications can request permissions when the user begins using a feature that needs them, explaining the purpose and scope instead of requesting all permissions upon launch. When a user declines, the related feature may not function, and the UI should explain this honestly.

### 9.2. Permission Fatigue

If an app repeatedly requests camera, clipboard, file, location, or external sync permissions unrelated to immediate needs, users may accept out of habit.

Reduce risk by requesting permissions in context, asking only for the required scope, showing duration, and allowing review/revocation. Do not gate an unrelated feature behind unnecessary permissions solely to increase acceptance rates.

## 10. Fail Secure with Helpful Feedback

Suppose the policy engine stops responding when a user tries to change a member’s role. Under the **fail secure** principle, the system must not permit the operation if permissions cannot be verified.

However, a message saying “Something went wrong” may push users toward out-of-band workarounds. Good feedback must:

- State the actual status: permissions **have not been changed** if the transaction did not commit.
- Explain at a safe level: unable to verify permissions, or policy does not allow it.
- Provide next actions: retry later, check status, or contact support through the official channel.
- Avoid exposing internal service names, stack traces, tokens, or other users’ information.
- Avoid allowing permission overrides from the frontend.

| Scenario | Appropriate Message |
|---|---|
| External sharing disallowed | “Organization policy does not allow sharing this document externally. You can submit an approval request.” |
| Policy engine error | “Unable to verify permissions right now. No changes were made.” |
| Request pending approval | “Request submitted and pending approval. Permissions have not been granted yet.” |
| Permissions committed | “View access granted to two members within the organization.” |

The corresponding status must be verified by an authoritative source, not solely based on a button click.

## 11. Trust Boundary: UI Guides, Server Enforces

The frontend can help users pick the right permissions, but it is not a trusted enforcement point. Users or attackers can tamper with requests, call APIs directly, or use tools outside the UI.

~~~mermaid
flowchart LR
    U["User"] --> UI["UI: explains permissions and consequences"]
    UI --> API["API: authenticates, validates input"]
    API --> P["Policy: principal, tenant, resource, action"]
    P --> D{"Allowed?"}
    D -->|No| X["Deny and return safe feedback"]
    D -->|Yes| DB["Execute change, record evidence"]
    DB --> UI
    X --> UI
~~~

Guarantees to uphold:

- Principal and tenant are derived from the authenticated context; never trust client-supplied `actor_id` or `tenant_id`.
- APIs check permissions against the actual resource, not merely the role displayed in the UI.
- Every execution path—web, mobile, CLI, background jobs, and admin tools—enforces the same required controls.
- The UI cannot use arbitrary fields like `is_approved` or `bypass_policy` to grant permissions.
- Result feedback reflects actual transaction and business state.
- Sensitive security/audit events are recorded according to durability policy.

### 11.1. Pseudocode: Granting Share Permissions

~~~python
# Illustrative pseudocode, not a complete implementation.

def share_document(request):
    principal = authenticate_and_verify(request)

    document = load_document_in_tenant(
        document_id=request.document_id,
        tenant_id=principal.tenant_id,
    )
    if document is None:
        raise NotFound()

    proposal = validate_share_proposal(
        recipients=request.recipients,
        permission=request.permission,
        expiration=request.expiration,
    )

    decision = authorize(
        principal=principal,
        action="document.share",
        resource=document,
        proposal=proposal,
    )

    if not decision.allowed:
        record_security_denial(
            principal_id=principal.id,
            resource_id=document.id,
            reason_code=decision.safe_reason_code,
        )
        raise Forbidden()

    with database.transaction() as tx:
        effective = tx.apply_permissions(
            document_id=document.id,
            tenant_id=principal.tenant_id,
            proposal=proposal,
        )
        tx.insert_security_outbox({
            "action": "document.share",
            "actor_id": principal.id,
            "tenant_id": principal.tenant_id,
            "resource_id": document.id,
            "outcome": "committed",
        })

    return {
        "status": "applied",
        "effective_permissions": effective.safe_summary,
    }
~~~

In this example, the interface guides permission selection, while the server makes the decision. A production implementation must handle authentication errors, policy timeouts, resource versioning, and specific audit storage obligations. Never mark success before the permission change is actually committed.

## 12. Designing Confirmations for Dangerous Actions

Operations like bulk user deletion, granting Admin, rotating security keys, or opening public sharing may require added friction. **Meaningful friction** must answer what users need to know:

1. Which resource, tenant, and environment is being modified?
2. Which users or data will be affected?
3. Is it reversible? If so, how?
4. Which permissions are required and who approved it?
5. What concrete action will this confirmation trigger?

Examples:

- Vague: “Are you sure? OK / Cancel”.
- Clear: “Permanently delete 14 documents from the Accounting workspace. They cannot be recovered from the interface after this action. Delete 14 documents / Cancel”.

If backup recovery is possible, explain it accurately according to design rather than overpromising. Requiring users to re-type a resource name only reduces accidental clicks; **it does not replace permissions, policy checks, or independent approvals**.

### 12.1. Two-Person Approval

For sensitive operations, the requester and approver may need to be two independent principals. The interface must clarify scope, reason, duration, and evidence for the approver to evaluate. Showing dozens of “Approve” requests without sufficient context encourages rubber-stamping.

The server must enforce separation-of-duties conditions when policy requires it; UI-only checks are insufficient.

## 13. Break-Glass: Usable Emergency Access Without Becoming a Shortcut

Break-glass allows handling emergencies when standard processes cannot respond in time. Usability must be paired with clear boundaries.

A sound flow includes:

1. Only eligible personnel see and are permitted to use the feature.
2. Display temporary permissions, resource scope, duration, and risks.
3. Require a reason/ticket and additional authentication or approval if policy specifies.
4. Grant minimal permissions, auto-expiring whenever possible.
5. Log the real actor, action, resource, and outcome; alert the monitoring team.
6. Enforce post-session review and provide a way to end the session immediately once work is done.

If break-glass is used frequently simply because routine processes are too slow, that is a signal to improve design and operations. Emergency privileges must not become the default convenient path.

## 14. Accessibility Is Part of Practical Security

Someone who cannot use MFA or confirmation controls due to accessibility barriers may have to share another person’s account or ask a stranger to complete the step for them. That creates identity and accountability risks.

Scenarios to consider:

- OTP codes expiring too quickly for people needing extra time or assistive technology.
- Error/approval states conveyed solely via color.
- Critical buttons inoperable via keyboard.
- CAPTCHAs lacking suitable, sufficiently secure alternatives.
- Error messages disappearing before a screen reader finishes reading them.
- Recovery flows requiring a smartphone when a user group lacks suitable devices.
- Security wording left untranslated or translated in ways that misrepresent permission scope.

Solutions include keyboard and assistive technology support, readable labels and statuses, reasonable timeouts, reviewable instructions, and alternative recovery methods with commensurate assurance.

**Accessible design does not mean lowering security.** The goal is to provide valid ways for diverse user groups to meet the same security requirements.

## 15. Psychological Acceptability for Administrators and Engineers

This principle is not just for end-user web UIs. Developers, SREs, and administrators also make mistakes when interfaces or tools lack critical context.

### 15.1. Admin Console

- Clearly distinguish test, staging, and production environments using multiple cues.
- Allow previewing configuration diffs, new permissions, and the count of affected resources.
- Bound privileges and duration of administrative sessions.
- Provide approvals and rollback where policy, change type, and system characteristics allow.
- Record change audits at an authoritative source, not just UI click events.

### 15.2. CLI and Automation

- Command names express concrete actions; avoid ambiguous flags.
- Destructive commands display resource ID, tenant, region, count, and environment before confirmation when risky.
- Provide appropriate preview/dry-run modes for multi-object changes.
- Do not default to production for high-impact commands unless genuinely necessary.
- Avoid requiring secrets to be pasted where terminal history or logs easily capture them.
- APIs return errors with safe reason codes and remediation steps.

Authorization rules are still enforced on the server, even when invoked by scripts or service accounts. An error-prone CLI can directly cause data integrity incidents.

## 16. Measuring Effectiveness Beyond Click Counts

A fast flow is not necessarily a secure flow. If users can grant Admin in one click without understanding the scope, a high completion rate can be a bad sign.

| Metric | Question to Answer | Limitation |
|---|---|---|
| Task success | Did the user complete the **legitimate** task? | Success must include the right permissions and right resource. |
| Decision accuracy | Did the user select the right recipients, role, and duration? | Requires clear task scenarios and checking server state. |
| Security error rate | How many accidental actions granted overly broad permissions? | Must distinguish approved broad access from mistakes. |
| Recovery effectiveness | Did the user notice and fix errors in time? | Revoking access does not recall downloaded copies. |
| Warning comprehension | Did users understand the warning and next action? | Do not infer comprehension from “Continue” click rates. |
| MFA usability | Do legitimate users enroll, log in, and recover successfully? | Do not weaken recovery checks just to boost completion rates. |
| Unsafe workarounds | Are shared accounts or external file transfers occurring? | Investigate why the process is hard to use, rather than only blaming users. |
| Support burden | How many tickets stem from confusing permissions, MFA, or approvals? | Few tickets may mean users do not know how or are reluctant to report. |

### 16.1. Testing with Realistic Tasks

A usability test prompt:

> “Allow only two colleagues from Accounting to view the report for seven days. Do not allow them to edit, reshare, or allow anyone outside the organization to view it.”

Have participants execute this on a test system; then inspect the **actual permissions stored on the server**. Observe where they pause, get confused, look things up, or ask for help. Ask them to explain who currently has access and how to revoke it.

Test with new users, frequent users, administrators, and users with diverse accessibility needs. Do not select only people who already know the product.

### 16.2. Guardrailed A/B Testing

Wording and layout variations in permission flows can be tested, but authorization, mandatory logging, and risk policies must remain intact. Never create an experiment group with public-by-default settings that expose real data.

Measure effects on actual permissions, comprehension, and operational errors; define stop criteria if unsafe behavior increases noticeably.

## 17. Scenario: Hard-to-Use Permission Process Drives Workarounds

**Context:** A project team needs to share a report with an external partner. Policy requires approval before opening access. The current workflow has multiple forms, lacks status visibility, and typically takes several days. Some employees send the report via personal email.

Analysis:

- The data protection policy has a valid purpose, but users lack a legitimate, viable path to achieve their goal.
- Unclear approvers, timelines, and status make it hard for users to plan.
- Lack of short-term sharing scoped to the exact partner or exact data.
- Sending files through external channels reduces revocation and access investigation capabilities.

### 17.1. Improvements

1. Initiate requests directly within the document, automatically resolving tenant/resource from a trusted source.
2. Suggest view permission and short duration; allow expansion only when needed and permitted by policy.
3. Display the approver, pending status, decision, and safe reason.
4. Let the approver inspect scope, impact, and relevant history.
5. The server grants permissions strictly matching the approved scope.
6. Provide an active-permissions list, revocation function, and security audit trail.
7. Measure approval time, abandoned requests, and indicators of external channel usage.

Improvements do not require abandoning policy. They turn compliance into a path that is easy to execute correctly and auditable.

## 18. Scenario: Accidental MFA Push Approval

**Context:** An administrator receives repeated MFA notifications because an attacker has their password and attempts to log in. The user eventually taps Approve to make the notifications stop.

The system has MFA, yet has not adequately addressed human factors.

### 18.1. Coordinated Controls

- Prefer phishing-resistant authentication where feasible, such as FIDO2/passkeys.
- Rate-limit requests and detect multiple denials or abnormal repeated prompts.
- Display action context that the user can cross-check.
- Provide visible deny and report buttons; never force sharing codes with support.
- Consider transaction/device-bound confirmation as supported by system capabilities.
- Protect recovery paths and support staff against social engineering.

### 18.2. What to Measure

Do not just count MFA enrollments. Track accidental approvals during testing, ability to recognize unfamiliar requests, report counts, account lockout incidents, and recovery quality.

## 19. Error Feedback and Asynchronous Task States

Many operations in modern systems are only **queued** when a user clicks a button. Exports, invitations, configuration changes, or deletions may be processed later by workers.

A UI with good psychological acceptability avoids confusion:

~~~text
requested  ->  authorized  ->  queued  ->  processing
                                          ->  completed
                                          ->  failed
                                          ->  cancelled
~~~

Depending on architecture, exact states may differ; what matters is honest representation.

| State | Message for the User |
|---|---|
| Requested | Request has been received. |
| Pending approval | No permissions/effects applied yet; awaiting decision. |
| Queued | Queued; not guaranteed to have executed yet. |
| Processing | System is processing; link to view status. |
| Completed | Effect confirmed according to business definition. |
| Failed | Not completed; show next steps and state of any partial processing. |
| Cancelled | Request cancelled; clearly state what cannot be undone, if anything. |

An export action marked “completed” may only mean the file was generated, **not necessarily downloaded**. A message like “Data sent securely” must have corresponding evidence, not be inferred from an HTTP 202 response.

## 20. Pre-Deployment Architecture Review Checklist

- [ ] Target users, legitimate workflows, and relevant trust boundaries are identified.
- [ ] Security decisions required of users, administrators, and support staff are enumerated.
- [ ] Least privilege and secure configurations are defaults; broad permissions require intentional decisions.
- [ ] Permission names describe actual capabilities rather than solely technical labels.
- [ ] Recipients, tenant, resource, duration, and operation consequences are accurately displayed.
- [ ] Clear feedback exists for pending, denied, failed, committed, and completed states.
- [ ] Warnings appear only for meaningful risks, with legitimate next actions.
- [ ] No manipulative UI patterns push users into granting overly broad permissions.
- [ ] MFA and recovery match risk levels; suspicious requests can be rejected.
- [ ] Legitimate users can complete work without shared accounts or uncontrolled sharing channels.
- [ ] Backend enforces authentication, authorization, tenant isolation, and policy independently of the frontend.
- [ ] When permissions cannot be verified, the system denies/defers via fail secure and explains accurately.
- [ ] Dangerous operations have impact confirmation, permission bounds, approvals, and policy-compliant audits.
- [ ] Permissions can be reviewed and revoked, while clearly stating revocation limits.
- [ ] Accessibility, localization, device support, and error states have been tested.
- [ ] Permission choices were verified against server state, not solely click logs.
- [ ] Metrics cover misgranted permissions, erroneous approvals, workarounds, and recovery quality.
- [ ] Residual risks and accountable owners are documented in architectural decisions.

### 20.1. Sample Architecture Decision Record

~~~text
Decision: Redesign external document sharing functionality.
Goal: Support legitimate collaboration while limiting data exposure.
Assets: Internal documents and per-tenant data.
Users: Employees, administrators, approvers.
Risks: Accidental public sharing, overly broad permissions, workarounds.
Defaults: Invited people only; suggest Viewer permission.
Interface: Display recipients, permissions, scope, duration, status.
Controls: Server authorizes by actor, tenant, resource, and policy.
High-risk actions: Additional authentication/approval per policy.
On error: Do not apply if permissions cannot be verified.
Feedback: Distinguish pending, denied, applied; support review and revocation.
Evidence: Audit of committed permission changes and sensitive accesses.
Accessibility: Keyboard, screen reader, clear notices, multi-language support.
Testing: Spoofed actor, cross-tenant, rollback, mis-selected scope.
Metrics: Misgranted permissions, legitimate completion time, workaround rate.
Owners: Product, Security, UX, Development, Operations.
Residual risk: Cannot revoke document copies already downloaded.
~~~

This is a reference template. Actual implementation details must align with the system’s data policy, permission model, durability requirements, and operations.

## 21. Applied Exercise

**Context:** You are building a multi-tenant SaaS platform. Administrators can invite users, grant Editor, export data, share links, and enable emergency support access. The product team wants every feature to be one click to boost completion rates.

Design the following:

1. Which operations should remain low-friction? Which require confirmation or approval steps?
2. What should the default permission be for invited users? How should Editor, Admin, and duration be explained?
3. What consequences must the external sharing UI state to avoid misunderstandings?
4. When the policy engine times out, how must the UI and API respond?
5. How do you mitigate push MFA fatigue and protect account recovery paths?
6. What break-glass flow supports emergency response while bounding privileges and preserving evidence?
7. How will you verify in a test environment that users understand and grant accurate permissions?
8. If employees continue sending data through external channels, where will you examine the process and system?

**Hints:** Keep legitimate read operations fast; suggest minimal permissions; place warnings and approvals on high-risk actions; verify permissions server-side; provide clear statuses and remediation paths; measure actual permission outcomes; investigate why users choose workarounds to improve the legitimate path.

## 22. Conclusion

**Psychological acceptability** is the principle requiring security measures to fit human comprehension and real-world behavior so people can **do the right thing naturally, consistently, and intentionally**. It shows up in defaults, permission names, risk notices, MFA, account recovery, access requests, administrative actions, and error correction.

Good design pairs **ease of correct use** with **reliable technical control enforcement**. The UI helps users choose; the server checks policy; workflows report accurate state; and remaining defense layers limit harm when humans err or are manipulated.

When reviewing a security mechanism, ask: **“What is the user trying to do, do they truly understand the permissions and consequences of this choice, is the secure path the easiest to follow, and what protects the system if they operate it incorrectly?”** The answers reveal whether psychological acceptability is built into the design or remains a source of risk.
