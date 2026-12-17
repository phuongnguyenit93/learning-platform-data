# Designing for Users to Do the Right Thing: Human Factors in Secure Design

## 1. Why Is User Behavior Part of Security Design?

An employee needs to share a report with a project team. The interface sets **“Anyone with the link”** as the default option, while **“Invited people only”** is buried in advanced settings. The employee finishes the task quickly but accidentally makes the data public. The system has access control, yet the interaction design made the dangerous action the easiest path.

This is not merely individual error. Users have goals, time pressure, limited attention, habits, and expectations shaped by other products. A design that requires everyone to read every warning carefully and memorize all policies will fail in real-world operations.

**Designing for users to do the right thing** means organizing systems, interfaces, and workflows so that legitimate, secure, goal-aligned actions become the clear, easy choices. When users make mistakes, the system must limit harm and support detection and recovery. Backend controls must still enforce policy if a user chooses wrongly, is tricked, or bypasses the interface.

In the **Secure Design Principles** module, this topic connects human factors with **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, **trust boundaries**, and **attack surface reduction**. Good interaction design is part of secure architecture, not just making an interface look nice.

### Learning Outcomes

After this lesson, learners can:

1. Identify erroneous behaviors caused by interfaces, permission models, wording, or workflows.
2. Model user goals, safe operations, and misuse cases.
3. Design secure defaults, contextual warnings, and risk-based confirmations.
4. Connect interfaces to backend authorization, authentication, and recovery paths.
5. Evaluate effectiveness using task-based tests and security outcome metrics.

## 2. What Are Human Factors in Security?

**Human factors** studies how cognition, behavior, environment, and work organization affect a person’s ability to perform a task. In security, common mechanisms include:

- **Cognitive load:** too much information forces users to guess or skip important details.
- **Selective inattention:** users focus on sending a document or deploying a service and pay little attention to permission boundaries.
- **Mental model mismatch:** users think “private” means no one else can read it, while administrators may still access it under policy.
- **Habituation:** repeated similar dialogs turn clicking confirm into a reflex.
- **Workload pressure:** tight deadlines push users to take shortcuts, share accounts, or bypass hard-to-use approval processes.
- **Social influence:** requests from someone claiming to be an admin, colleague, or executive lead users to grant unintended permissions.
- **Context confusion:** operating in production instead of staging, picking the wrong tenant, or picking an email with a similar name.

Human factors does not mean concluding “the user is the weakest link” and stopping at an awareness course. A more useful approach is to **anticipate common errors and design systems that withstand them**.

### Three Lines of Defense Aligned with Behavior

| Line of Defense | Goal | Example |
| --- | --- | --- |
| Error prevention | Reduce probability of wrong choices | Default to group sharing, describe permissions next to the option |
| Impact containment | Limit scope and duration when users err | Read-only access, tenant isolation, expiring links, operation quotas |
| Detection and recovery | Shorten the lifetime of mistakes | Auditing, permission management page, revoke button, unusual activity alerts |

All three lines must operate together. An interface with nice warnings is still insufficient if the API allows self-privilege escalation.

## 3. Defining What “Doing the Right Thing” Means

The right action must be defined by business goals and system constraints, not by the designer’s habits.

For example, a user wants: **“Let the legal team read the document for seven days.”**

From this we derive:

1. **Subjects:** the identified legal team, within the organization or under external sharing policy.
2. **Scope:** only the selected document, in the right tenant and version.
3. **Actions:** view; does not automatically include editing, downloading, resharing, or deleting.
4. **Duration:** seven days before expiration, renewable through a valid process.
5. **Evidence:** who granted access, which recipients, when, and under which policy.
6. **Recovery:** ability to revoke access and view access history.

For public marketing materials, broad sharing may be valid. For sensitive customer data, the same action may be prohibited. **Secure defaults depend on data classification, users, environment, and applicable policy.**

### Classifying Errors to Choose Controls

| Type | Manifestation | Helpful Design |
| --- | --- | --- |
| **Slip**: accidental action | Picking the wrong recipient with a similar name | Show email/department, confirm recipient, support undo |
| **Mistake**: misunderstanding | Thinking “Editor” can only comment | Clearly describe granted actions, direct examples |
| **Workaround**: bypassing process | Sending data via personal account when internal flow is too hard | Build a faster legitimate sharing path, bound exportable data |
| **Misuse/abuse**: intentional misuse | Calling API directly to bypass roles | Server-side authorization, auditing, alerting, incident response |

Interfaces can reduce unintentional errors. For intentional abuse, the system must still enforce permissions at trust boundaries.

## 4. Risk-Based Analysis of the User Journey

Do not review only an “Allow” button. Trace from the initial goal to the final state, including when the network fails or the user stops mid-flow.

~~~mermaid
flowchart TD
    A["User has a work goal"] --> B["Select resource and action"]
    B --> C["UI shows recipients, permissions, duration"]
    C --> D{"Backend: does policy permit?"}
    D -->|No| E["Stop safely, explain, and suggest valid path"]
    D -->|Yes| F{"High impact?"}
    F -->|No| G["Execute with least privilege"]
    F -->|Yes| H["Verify intent or require additional approval"]
    H --> G
    G --> I["Return actual status and evidence"]
    I --> J["Monitor, revoke, remediate"]
~~~

At every step in the flow, ask five questions:

1. **What does the user see?** Are the target, environment, impact, and status clear?
2. **What could the user misunderstand?** Could wording, icons, defaults, or permissions mislead?
3. **What will they do in a hurry?** Is the most convenient action also the valid action?
4. **What impact does an error cause?** Data leak, integrity loss, privilege escalation, outage, or tenant violation?
5. **Who can bypass the UI flow?** Does the backend independently evaluate permissions, trusted data, and execution timing?

### Permission Granting Journey Map

| Step | Failure Mode | Recommended Design |
| --- | --- | --- |
| Select document | Wrong document/tenant | Show full name, classification, and tenant |
| Enter recipients | Wrong email or external partner | Show email, domain, organization, external target warning |
| Choose role | Grant Editor when only read is needed | Default to Viewer, describe concrete permissions |
| Choose duration | Leave access indefinite | Suggest policy-compliant duration, allow renewal when needed |
| Confirm | Unaware of scope | Summarize resource, recipients, role, duration |
| Wait for result | Assume failure and resubmit | Clear status, request ID, idempotency |
| Post-grant | Forget who has access | Management page, revoke, audit, and review reminders |

## 5. Secure Defaults Must Support Completing Work

**Secure defaults** are decisions that protect users before they change any configuration. The default state should minimize privileges, data scope, and exposure duration.

Examples:

- New documents are private by policy and shared only with explicitly authorized individuals.
- New accounts lack admin privileges or full-data export capabilities.
- New API tokens carry only truly needed scopes and a valid expiration.
- For data filters, default to the user or team scope rather than all tenants.
- When a permission grant fails, never fall back to broader permissions just to finish the action.
- When policy cannot be evaluated, sensitive actions stop safely; the interface clearly states the status.

### Evaluating a Default Value

| Criterion | Question |
| --- | --- |
| Blast radius | If the user leaves settings unchanged, what assets could be exposed? |
| Goal | Can common, legitimate actions be completed? |
| Transparency | Does the user know who can view/edit/delete? |
| Exceptions | When broader access is needed, is there a clear, checked request path? |
| Recovery | Are duration limits, revocation, and rollback available where appropriate? |

A design that simply locks everything down can push users toward personal email, shared accounts, or external tools. Create a **sufficiently usable legitimate path** so dangerous shortcuts become less attractive.

## 6. Reducing Cognitive Load: Tell Users What They Need to Know

### 6.1. Explain at Decision Time

Long policy guides on a separate page are rarely effective if users must remember and apply them steps later. **Just-in-time guidance** delivers information at the right moment, tied to the action underway.

**Insufficient message:** “This action may be risky. Are you sure?”

**Helpful message:**

> You are about to share **Q4 Report** with **ngoc@example.net** (outside organization). The recipient can **view and download** until **2026-12-18**. You can revoke access under **Manage sharing**.

This example provides all four elements: **subject, action, duration, and reversibility**. Sample data is illustrative; the real product must compute values from live data and permissions.

### 6.2. Use Action-Oriented Permission Names

Names like Viewer, Editor, Owner, and Admin do not inherently share the same meaning across products. The UI should explain allowed actions and stay consistent with underlying policy.

| Illustrative Role | View | Edit | Reshare | Change Others’ Permissions |
| --- | --- | --- | --- | --- |
| Viewer | Yes | No | No | No |
| Editor | Yes | Yes | Per policy | No |
| Owner | Yes | Yes | Per policy | Per policy |

This is a UI design example, not a universal permission standard. If the backend allows Viewer to download or disallows Owner from transferring ownership, UI descriptions must reflect those exact rules.

### 6.3. Organize Information by Relevance

- Put common, safe, legitimate options first.
- Use **progressive disclosure** for advanced settings, without hiding critical warnings.
- Avoid internal technical jargon where users simply need to know “who gets access”.
- Do not rely on color alone as a signal; pair with text and specific descriptions.
- Do not place two nearly identical buttons for “Save draft” and “Apply org-wide”.
- Keep terminology, role names, and action placement consistent across screens.

## 7. Risk-Proportional Confirmation, Avoiding Alert Fatigue

Constant warnings train users to click confirm by habit. **Security friction** is only useful when it prevents mistaken actions or improves informed decision-making.

| Impact Tier | Example | Design Approach |
| --- | --- | --- |
| Low, easily reversible | Changing personal display preferences | Clear feedback, offer Undo |
| Medium | Granting view access to an internal document | Summarize permissions, recipients, duration |
| High | Sharing sensitive records externally | Verify recipients, data-type warning, approval policy |
| Very high, hard to reverse | Deleting production database, granting global admin | Step-up authentication, explicit resource confirmation, separation of duties |

### Contextual Confirmation

Example for a production deletion:

> You are preparing to delete **orders-prod-eu-1**. This action may affect approximately **2.4 million records** (hypothetical example). The latest backup was verified at **09:15 UTC**. Deletion requires Operations team approval. Enter the exact database name to confirm the request.

Re-typing the name only reduces slip errors; it **does not replace** backend authentication, authorization, or approval. If the action is irreversible, state so clearly. Never promise undo when backups and restore procedures have not been verified.

Avoid dark patterns: pre-selecting “Allow all”, hiding the decline button, using artificial urgency messages, or deliberately making revoking permissions harder than granting them.

## 8. Designing Task-Scoped Least-Privilege Grants

If a system only offers “no access” and “full control”, users struggle to follow least privilege. Grant **specific capabilities**, bounded by resource scope and duration.

Example of a scheduling app requesting free/busy availability:

~~~text
Team Scheduler wants to:

  View your free/busy availability for the next 30 days
  Scope: Work calendar

The app will not be able to:
  View meeting details or attendees
  Edit, create, or delete events

[Allow free/busy view]    [Decline]
~~~

This flow is only meaningful if the access token and backend actually restrict the scope accordingly. You cannot display “read-only” in the UI while issuing a token with write privileges.

### Principles for Permission Grants

1. Request permissions at the **moment the feature is needed**, avoiding broad upfront grants.
2. Choose the narrowest scope and shortest duration that completes the task.
3. Explain recipients, data, and allowed actions in familiar words.
4. Use temporary permissions, approvals, and just-in-time access for administrative activities.
5. Provide an easy-to-find page to review, reduce, and revoke permissions.
6. Check permissions **on every request**, by resource, identity, and tenant.

## 9. Usable, Phishing-Resistant Authentication

An overly complex authentication experience drives users to work around security; a permissive flow opens account takeover paths. Design should favor strong yet convenient mechanisms, such as **passkeys/WebAuthn** where appropriate. Properly configured, WebAuthn binds authentication to the origin, defending against many common phishing techniques.

### Practical Guidelines

- Use login prompts that clearly state the product, requesting session, and next action.
- Limit MFA push loops; counter **MFA fatigue** with rate limiting, challenge-bound verification, and reporting paths.
- Never ask users to share OTPs, recovery codes, or secrets during support calls.
- Enforce **step-up authentication** for high-impact actions and require fresh authentication proof.
- Let users view active sessions and devices; support logging out or revoking where appropriate.
- Protect account recovery workflows at a level commensurate with primary login mechanisms.

**Poor prompt:** “Someone wants to sign in, allow?”

**Better prompt:** “Did you just request to sign in to **Admin Portal** on **Windows/Chrome**? If this wasn’t you, choose **Deny** and report.” Device or location info can sometimes be approximate and should not be the sole proof of legitimacy.

Clicking “Approve” does not prove intent was unmanipulated. The backend must verify the challenge, session, origin, and authentication policy for the method used.

## 10. Recovery Must Be Safe for Both Users and Support Staff

Users may lose a phone, switch devices, forget backup codes, or get locked out during an incident. If recovery is too hard, they find workarounds; if too easy, attackers simply social-engineer support staff.

A sound flow should:

1. Encourage setting up secure backup methods while the account is in good standing.
2. Clearly display recovery steps, timelines, and policy-required evidence.
3. Avoid easily guessed security questions or public information as sole proof.
4. Prevent enumeration, rate-limit, detect anomalies, and verify via multiple independent channels when needed.
5. For privileged accounts, require approvals, log audits, and grant temporary permissions.
6. Notify about recovery-method changes via existing trusted channels; support disputing or temporary locking.
7. Test break-glass runbooks before incidents and revoke special privileges after use.

Every phone number, backup email, support account, and device is a **trust boundary**. If changing a phone number only requires giving a birth date over a support call, the MFA layer in front can be bypassed completely.

## 11. Fail Secure: Helping Users Without Expanding Privileges

A “Something went wrong” message does not clarify whether any permissions were granted. Users may retry repeatedly, switch to broader actions, or send data through out-of-band channels.

### Error Messaging Rules

- State which task failed; indicate how far the system progressed.
- Point to valid remediation paths: retry, contact the owner, or request approval.
- Never print secrets, tokens, stack traces, internal policies, or sensitive account details.
- Avoid disclosing whether an account exists when unnecessary, such as during password resets.
- Never automatically expand permissions when the policy engine or connection fails.
- Support retries and idempotency so duplicate requests or re-executed destructive actions do not occur.

Example when the policy engine is unavailable:

~~~text
Unable to complete sharing

The system cannot verify your sharing permissions right now.
No new permissions were granted for this request.
Please try again later or contact an administrator with code REQ-82F3.
~~~

**Critical condition:** claim “no permissions were granted” only if the backend knows for certain the request did not commit. For asynchronous processing with unknown results, display **“Verifying request status”**, allow lookup by request ID, and discourage duplicate submissions. The UI must never report state based on guessing from a timeout.

## 12. Interfaces Guide Decisions, Backends Enforce Policy

A hidden button is not access control. APIs can be called directly, requests can be modified, replayed, or raced between confirmation and persistence.

**Correct flow:** the interface helps users select and understand; the backend obtains the verified identity, authoritative resource state, and policy; then enforces authorization right at the execution boundary.

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as Interface
    participant API as Backend API
    participant P as Policy Engine
    participant DB as Data Store
    U->>UI: Invite collaborator
    UI->>U: Display target, permissions, and duration
    U->>UI: Confirm
    UI->>API: Send permission grant request
    API->>P: Evaluate principal, tenant, resource, scope
    P-->>API: Permit / Deny
    alt Allowed and conditions still hold
        API->>DB: Safely commit permission grant
        DB-->>API: Committed state
        API-->>UI: Success + grant ID
    else Denied or policy error
        API-->>UI: Do not grant permission
    end
    UI-->>U: Display final state
~~~

### Illustrative Server-Side Pseudocode

~~~typescript
type GrantRequest = {
  documentId: string;
  recipientId: string;
  role: "viewer" | "editor";
  expiresAt: string;
  idempotencyKey: string;
};

async function createShare(request: GrantRequest, user: AuthenticatedUser) {
  const document = await loadDocument(request.documentId);
  const recipient = await loadRecipient(request.recipientId);
  if (!document || !recipient) return safeNotFound();

  const result = await policy.evaluate({
    actorId: user.id,
    action: "share",
    documentId: document.id,
    tenantId: document.tenantId,
    recipientId: recipient.id,
    role: request.role,
    expiresAt: request.expiresAt
  });

  if (result !== "permit") return safeDenied();

  // Real transactions must recheck conditions that may have changed,
  // guarantee idempotency, and follow audit recording rules.
  const grant = await commitGrantWithPolicyChecks({
    document, recipient, request, actorId: user.id
  });

  await recordSecurityEvent("document.share", user.id, grant.id);
  return { status: "created", grantId: grant.id };
}
~~~

This is an **illustrative pattern**, not complete production code. Real systems must validate inputs, permission bounds, identity and tenant, atomicity, reliable auditing, rate limits, network errors, and state changes between check and write (TOCTOU).

Clear UI confirmation **reduces mistakes**; accurate backend authorization **prevents privilege bypass**. Both are needed.

## 13. Designing for High-Privilege Operators

Human factors affect developers, SREs, DBAs, support staff, and administrators alike. These roles perform rare operations with massive consequences.

### Helpful Controls

- **Explicit textual environment indicators:** production/staging, region, tenant, and resource ID appear in headers, previews, and confirmations.
- **Account/privilege separation:** routine permissions are insufficient to delete production; elevate per session for approved purposes.
- **Preview/dry run:** show which records, resources, or policies will change before applying.
- **Blast radius limits:** phased rollouts, count thresholds, and blocking anomalous bulk actions.
- **Evidenced rollback:** snapshots/versioning and tested restore procedures; never promise reversibility without basis.
- **Audit and change attribution:** who acted, why, in which environment, before and after states.

For example, a dashboard has a “Clear cache” button in the exact same spot on staging and production. Using different background colors alone can still cause mistakes. Good design shows **environment and resource names**, checks permissions, bounds operations, and confirms according to scope.

### Runbooks Are Also an Interface

A runbook forcing operators to manually substitute placeholders across many commands can cause errors just as severe as a bad screen. Runbooks should have start/stop conditions, explicit target parameters, pre/post checks, sample output, escalation paths, and safe rollback steps. Environment names should be verified by tooling rather than relying on operator memory.

## 14. When Attackers Exploit Legitimate Flows

Social engineering can turn a valid workflow into an attack vector:

| Scenario | Exploited Mechanism | Design Controls |
| --- | --- | --- |
| Consent phishing | Users trust an app name and grant broad scopes | Show provider, specific scopes, revocation capability |
| MFA prompt bombing | Users tap approve to stop notifications | Rate-limit prompts, phishing resistance, accessible reporting |
| Support impersonation | Users trust someone claiming to be admin | Independent verification channel, never collect OTP/secrets |
| Lookalike emails/URLs | Users only glance at a few characters | Display full domain, verify recipient identity |
| Fake “urgent” requests | Users skip process under pressure | Approved break-glass, temporary permissions, and audit |
| Continuous warnings | Users ignore all alerts | Warn contextually only, prioritize high-impact events |

An “I understand the risks” checkbox is not sufficient to grant broad administrative rights. Even if a user confirms, the backend must still enforce scope, approval, duration, activity logs, and revocation.

## 15. Accessibility Is Also a Security Requirement

A system only helps users do the right thing if they **can perceive and interact with it**. Users may rely on keyboards, screen readers, small devices, weak networks, or localized interfaces.

Practical controls:

1. Clear labels and logical focus order; keyboard support for approve/deny actions.
2. Never use color as the sole indicator of “safe” or “dangerous”.
3. Important warnings are readable by assistive tech and not clipped on small screens.
4. Appropriate reading time for notices, advance warning before session expiry, and safe continuation options.
5. Consistent translation of terms like “public”, “internal”, “external”, “owner”, and “revoke”.
6. On input errors, guide correction without forcing users to redo the entire flow unnecessarily.
7. Design appropriate recovery when users cannot use a specific device or authentication factor.

If a user cannot read a warning or select “Decline”, the fact that the system “displayed a notice” does not constitute an **informed decision**.

## 16. Testing and Measuring Real-World Effectiveness

Design quality cannot be judged solely by how many people click “Agree” or enable MFA. The goal is **completing legitimate work without creating excessive permissions or unintended consequences**.

### Observable Metrics

| Category | Example Metric | Interpretation Notes |
| --- | --- | --- |
| Effectiveness | Legitimate task completion rate, completion time | Excessive friction may drive workarounds |
| Permission errors | Rate of over-privileged grants or immediate post-grant revocations | Distinguish valid exceptions |
| Decision quality | Rate of users accurately identifying recipients, roles, and impact | Should be tested with tasks, not inferred from clicks |
| Warnings | Degree to which users understand notices and change decisions | High dismissal rates may indicate poor warnings |
| Defense | Count of properly denied requests, blocked bypass attempts | Do not use a single isolated number as the benchmark |
| Recovery | Time to detect/revoke wrong permissions, scope of exposed data | Revoking does not erase access that already occurred |
| Accessibility | Keyboard/screen-reader operation errors, abandonment rates | Segment by flow and context |

### Verification Methods

1. **Task-based usability test:** give participants a concrete goal without step-by-step instructions and observe their actions.
2. **Cognitive walkthrough:** at each step, check whether users recognize the right choice and post-action state.
3. **Misuse-case test:** intentionally select the wrong tenant, destination, role, environment, or duration.
4. **Security review:** test direct API calls, request tampering, races, retries, timeouts, and permission denials.
5. **Accessibility test:** test keyboard, screen reader, contrast, small viewports, and localized content.
6. **Monitoring:** track alerts, revoked permissions, support tickets, and post-release incidents.

When A/B testing a security change, establish **safety guardrails** first. Never put real users into a variant that weakens authentication or increases data exposure risk. Simulated data and controlled scenarios can be used instead.

## 17. Three Practical Scenarios

### Scenario A — Sharing a Document with a Partner

**Context:** An employee wants an external partner to read a contract for 48 hours. The UI only has “Create link”, defaulting to anyone with the link viewing, with no expiration.

**Improved Design:**

1. Allow entering specific recipients, show domain, and warn about external recipients.
2. Default to Viewer and a short policy-compliant duration.
3. Summarize permissions, allowed actions, recipient count, and duration before confirmation.
4. Backend checks document classification, tenant, inviter permissions, and external sharing eligibility.
5. Return accurate status, log the event, and provide a revocation path.

**Measurement:** observe whether users complete the exact task without granting broader permissions; attempt direct API calls to verify limits cannot be bypassed.

### Scenario B — Production Network Change

**Context:** An SRE edits a firewall, but staging and production dashboards look very similar. The new rule risks exposing an administrative port to the Internet.

**Improved Design:**

1. Clearly display production, region, and resource at every step.
2. Use policy-as-code to block unauthorized public rules in the pipeline/backend.
3. Show plan/diff and impact; require approval for sensitive changes.
4. Use deployment permissions scoped by environment and time.
5. Roll out in phases, monitor health checks, and roll back when possible.

**Measurement:** even if an operator ignores the UI warning, does the pipeline block policy-violating configurations?

### Scenario C — Administrator Loses MFA Device

**Context:** An administrator loses their phone while needed for incident response. Support currently allows changing the phone number using only a date of birth.

**Improved Design:**

1. Register trusted recovery methods in advance.
2. Require multiple independent proofs and verified contact channels.
3. Separate the requester and approver for privileged account recovery.
4. Grant time-bounded emergency permissions strictly for the required scope.
5. Notify and log; revoke temporary access and review after the incident.

**Measurement:** can an impersonator exploit the helpdesk to bypass MFA? Can operations meet RTO when primary approvers are unavailable?

## 18. Design Review Checklist

- [ ] Business goals, right actions, and common errors are documented.
- [ ] Assets, trust boundaries, environments, tenants, and blast radius are analyzed.
- [ ] Safe paths support completing common work without needing workarounds.
- [ ] Defaults follow least privilege and never expand automatically on error.
- [ ] Interfaces clearly state resource, recipients, role, duration, and consequences.
- [ ] Warnings are contextual and do not appear overly frequently.
- [ ] Hard-to-reverse actions have commensurate confirmation, authentication, or approval.
- [ ] Backend independently checks authorization, even when requests bypass the UI.
- [ ] Timeouts, retries, idempotency, and TOCTOU are handled safely.
- [ ] Users can review, edit, and revoke within permitted bounds.
- [ ] MFA, recovery, and support processes do not weaken primary authentication.
- [ ] Error messages do not leak secrets or report unverified states.
- [ ] Key flows work with keyboards, screen readers, and small screens.
- [ ] Tested with legitimate tasks, common mistakes, and intentional bypass attempts.
- [ ] Outcome monitoring, accountable owners, and post-release improvement loops exist.

## 19. Design Evaluation Exercise

**Prompt:** A SaaS service has a customer list export screen as follows:

~~~text
Export Data

Format: CSV
Scope: All customers (pre-selected)
Include email, phone number, address: [x]

[Export Now]  [Cancel]
~~~

Users mostly only need to export lists within their own sales team. The generated file has a download link valid for 30 days. The API only checks for an authenticated session.

**Task:** Identify at least six risks. Propose a solution covering UI, backend, and operations. Point out measures to reduce mistakes and measures to prevent privilege bypass.

### Sample Answer

| Risk | Recommendation |
| --- | --- |
| Default scope is all customers | Default to authorized team and display record count |
| PII fields pre-selected | Select only fields required for the goal |
| Unclear what data is exported | Preview field names, filters, tenant, count, and sensitivity level |
| API allows exporting all tenants | Enforce role/tenant authorization and export policy on the backend |
| Download link lives too long | Short-lived URL, verify permissions on download, support revocation |
| Downloaded to unmanaged devices | Check device/DLP policy and provide legitimate export channel |
| Anomalous behavior unlogged | Audit, rate limit, volume cap, and alerting |
| Repeated clicks during network errors | Use idempotency and clear job statuses |

**Evaluation:** Normal users must export the exact dataset needed; an attacker tampering with request parameters cannot view unauthorized data; administrators can trace and mitigate impact if a mistake occurs. UI confirmation does not replace server-side permission checks.

## 20. Conclusion

Secure design must treat humans as part of the system, with predictable goals, attention limits, habits, and error modes. Products should help users understand impact at the right moment, choose narrow defaults, grant task-scoped permissions, and provide error-correction paths. Backend, IAM, logging, and operational layers must continue protecting the system when the UI is bypassed, users choose wrongly, or social engineering occurs.

Two questions to test every sensitive feature are: **Can users achieve their legitimate goal through the safest, clearest path? If they make a mistake, how does the system limit damage, detect it, and recover?** Answers must be proven through design, trust-boundary checks, and observation of real behavior.
