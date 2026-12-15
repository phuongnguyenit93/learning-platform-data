# Business justification

## 1. Business Justification in Privileged Access Requests

Business justification is the explanation of why a task requires privileged access, what outcome must be achieved, and what boundaries make granting access appropriate for that need. In Privileged Access Management (PAM), this serves as input for responsible parties to evaluate the necessity of the requested privilege.

A strong justification connects three elements: **assigned work → required actions → minimum privilege to grant**. Without this link, approvers only see a role name and a request statement, making it difficult to assess whether the privilege is reasonable.

After this lesson, learners can:

- Write access justifications specific enough for others to verify.
- Distinguish justification, work evidence, approval decision, and provisioning mechanism.
- Evaluate alignment among purpose, resources, accounts, actions, and duration.
- Design form fields and validation rules for PAM requests.
- Link an approved justification to privilege-use sessions and work outcomes.

Forms, durations, ticket IDs, and rules in this lesson are design examples. They are not default requirements for every organization or every PAM product.

## 2. Scenario: A Single "Troubleshooting" Line Is Not Enough

On-call engineer An requests administrative access to the entire production application cluster for eight hours. The reason field states:

> Urgent incident handling, need admin access.

The approver does not yet know which service has an incident, whether An is assigned, whether reading logs or changing configuration is needed, why the entire cluster is required, or why eight hours are needed. The word "urgent" describes priority, not privilege scope.

Upon clarification, the actual need is to read logs of two instances belonging to the payment service for 20 minutes to identify the root cause of an error. If the organization already has service-scoped log-read access, granting cluster-wide admin access exceeds the need.

Business justification is valuable when it changes decisions like this: narrowing privileges, clarifying time bounds, or routing the request to a more appropriate execution method. A required text box only guarantees that characters were submitted; it does not guarantee justification quality.

## 3. Four Concepts That Must Not Be Conflated

| Component | Question answered | Example |
|---|---|---|
| Business justification | Why must this work be done and why is this privilege needed? | Diagnose payment errors by reading logs on two instances |
| Reference evidence | What verifiable basis supports the work? | Active incident, assigned owner, relevant runbook |
| Approval decision | Who or which policy authorizes which scope? | Service owner approves log-read access for 20 minutes |
| Enforcement mechanism | How does the system grant and constrain the privilege? | PAM issues a JIT grant and revokes per configuration |

The existence of a ticket does not prove every privilege listed in the request has been approved. Conversely, a coherently written justification does not prove the requester holds a valid assignment. Both the explanation content and independent evidence must be evaluated.

This separation also appears in real-world products. Microsoft Entra PIM has separate settings for requiring business justification, ticket information, and approval upon activation. Its documentation also notes that the ticket field is reference information and does not automatically enforce verification against a ticketing system. Therefore, enabling the ticket field must not be mistaken for ticket verification. [Microsoft documentation on PIM role settings](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-how-to-change-default-settings#require-justification-on-activation).

## 4. Structure of an Evaluable Justification

A request does not need to be long. It needs sufficient detail for an approver to verify the relationship between need and privilege. The following structure can be used:

| Element | What must be clarified | Sign of insufficiency |
|---|---|---|
| Objective and outcome | What work must be completed, and what indicates completion? | "System support" |
| Work basis | Ticket, maintenance schedule, service request, or relevant assignment | Writing only an ID without relation to the request |
| Acting subject | Which person or workload performs it, under whose accountability? | "Operations team" without identifying the user |
| Resources and environment | Which host, service, tenant, database, or account? | Generic "Production" |
| Actions and privileges | Read, modify, restart, or which credential retrieval? | "Need admin for convenience" |
| Time | When does it start, how long is needed, why is that sufficient? | Requesting maximum duration out of habit |
| Risk and conditions | Expected impact, stop conditions, recovery plan if needed | Omitting impact of write operations |
| Verification method | What evidence shows completion within scope? | Writing only "will report when done" |

The level of detail should be proportional to risk. A status read on a lab host does not require the same dossier as a production configuration change affecting multiple services. However, even low-risk requests must clearly specify scope and duration.

Do not turn business justification into a copy of an entire runbook. You can reference the runbook version and explain only the required privileges, unusual steps, and conditions relevant to the grant decision.

## 5. Concise Yet Meaningful Writing Template

A sentence template usable in forms:

```text
I am assigned to perform [task] under [reference].
Need to [action] on [resource/environment] to achieve [outcome].
Requesting [scoped privilege or task] within [window/duration].
Current permissions are insufficient because [specific gap].
Execution and verification conditions: [conditions, evidence, termination method].
```

Not every line needs to be manually retyped by the user. If the system already knows identity and resources from structured fields, free-text should focus on causal reasoning and anything not inferable from that structured data.

### Example: Reading Logs to Diagnose an Incident

> I am assigned to diagnose transaction errors in the payment service under incident INC-LAB-214. Need to read application logs on app-pay-01 and app-pay-02 in production to correlate errors within the incident timeframe. Requesting service-scoped log-read access for 20 minutes; current observability access only shows aggregated metrics without error details. No file modification, service restart, or credential retrieval is requested. Outcome is a summary of probable causes and references to evidence handled according to organizational data rules.

This example is only valid if an enforcement mechanism exists for sufficiently narrow log-read access and the incident genuinely applies. If the selected role still carries system-wide configuration edit rights, the justification text does not strip away those excess permissions.

### Example: Restarting a Service After a Change

> Performing post-deployment verification under CHG-LAB-082 and the approved version of runbook RB-PAY-07. Need to restart only the payment-worker service on app-pay-01 during the 14:00–14:30 maintenance window, Asia/Ho_Chi_Minh timezone. Requesting a restart task scoped to 10 minutes and status-read access to verify queue recovery. If health checks fail, stop work and execute the change rollback plan; do not expand to other instances.

Real forms require a specific date, not just time of day. If the exact action needed is not yet known, separate diagnosis and remediation into distinct privilege requests rather than requesting every potentially useful privilege upfront.

## 6. From Work Need to Least Privilege, JIT, and JEA

Business justification helps approvers question the selected privileges, but final boundaries must be translated into enforceable conditions.

For example, "just need to view configuration" should lead to specific configuration-read access, not a `root` session accompanied by a promise not to modify anything. "Just need to restart a service" aligns with a scoped administrative task rather than a general-purpose administrative shell.

Three common narrowing dimensions are:

- **Least privilege:** reduce resources, actions, and data within the privilege scope.
- **Just-in-Time (JIT):** grant access only for the needed duration instead of standing privileges.
- **Just Enough Administration (JEA):** provide just-enough tasks or administrative capabilities, where supported by the platform.

Described scope must be distinguished from effective scope. If the justification names one host while the role applies to an entire host group, the approver must recognize that gap. Options include using another role, splitting resources, adding enforcement restrictions, or handling an explicitly evaluated exception. Do not treat prose in the request as a technical permission filter.

If no narrower option exists during an incident, the justification must state the excess privileges, why they are unavoidable, and accepted compensating controls. This provides data for exception review and role improvement, rather than turning broad access into "least privilege".

## 7. Structured Data and Free-Text Explanation

Form design should separate machine-verifiable data from explanatory prose. The example below is an illustrative data model, not a specific product's payload:

```json
{
  "request_id": "PAM-LAB-214",
  "revision": 1,
  "requester_subject": "user-an",
  "request_type": "incident-diagnosis",
  "ticket": {
    "system": "internal-itsm",
    "id": "INC-LAB-214"
  },
  "resources": ["asset-app-pay-01", "asset-app-pay-02"],
  "environment": "production",
  "requested_capability": "payment-log-read",
  "requested_duration_minutes": 20,
  "business_justification": "Đối chiếu lỗi giao dịch theo incident được phân công; số liệu tổng hợp hiện có chưa đủ để xác định nguyên nhân.",
  "expected_result": "Tổng hợp nguyên nhân khả dĩ và tham chiếu bằng chứng",
  "runbook_reference": "RB-PAY-DIAG-03",
  "constraints": ["no-configuration-change", "no-service-restart"]
}
```

The requester's identity must come from the server-verified authentication context. Do not trust a client-sent `requester_subject` field as proof of who is requesting. Similarly, resources and capabilities must be resolved against catalogs and policies, not treated as arbitrary strings.

Outcomes such as "ticket verified", "user eligible", approver, and policy version are generated by authoritative components. Do not accept an `approved: true` or `ticket_verified: true` flag from a user form and treat it as a check result.

For vault credential requests, reference a managed account identifier or credential object. Do not enter passwords, private keys, or secret values into the justification to prove the requester knows what they need.

## 8. Multi-Layer Justification Validation

### 8.1. Completeness Checks

The system can check required fields, formats, purpose categories, resource scopes, and durations. It can prompt users for more detail when the justification only reads "work", "test", or "as requested".

Minimum character length is only a crude signal. A long paragraph repeating vague phrases still fails to explain the need; a short sentence with complete references may suffice for a standardized task. Do not design quality criteria solely around character count.

### 8.2. Work-Evidence Verification

If integrated with a ticketing system, validate against defined rules: does the ticket exist, which system is it in, is its status still valid, are the resources related, and is the requester assigned or authorized to execute it?

Ticket existence and ticket approval of a change are two different things. An incident may permit diagnosis without permitting destructive data operations. An approved change likewise does not implicitly allow every employee to use any privileged account.

When a reference source cannot be verified, the system must explicitly show "unverified" and handle it per policy. An ITSM connection failure must not silently convert into "valid ticket". In emergencies, follow only the exception workflow designed for that situation.

### 8.3. Privilege-Alignment Checks

The approver or policy component compares the objective against the selected privileges. Points to examine include: is only read or also write needed, which resources are actually relevant, is a shared account necessary, is the duration reasonable, and does a narrower standardized task exist?

Do not use keywords like "incident", "emergency", or "customer" as sufficient conditions for auto-approval. If automation is used, decisions must rely on trustworthy conditions such as identity, assignment, work status, standardized capability, scope, and approved policy.

Language analysis tools may assist in spotting missing elements or summarizing justifications. User-entered text remains untrusted input and must never become directives for tools to bypass checks or self-grant privileges.

## 9. What Must Approvers Evaluate?

Approvers need sufficient information and accountability for the scope they approve. The workflow should present justification, effective privilege scope, and work basis side by side; showing only an "Approve" button next to a requester's name degrades decision quality.

Evaluation can be structured into four questions:

1. **Necessity:** Is the work valid and does it require special privileges?
2. **Appropriateness:** Do the privileges, resources, and duration match the explained actions?
3. **Eligibility:** Do the actor, approver, and execution conditions satisfy policy?
4. **Reconcilability:** After the session, can we verify the work stayed within scope?

Processing outcomes are not limited to approve or reject. Requests can be returned for clarification, narrowed in scope, or routed to an appropriate authority. If scope changes, what the user accepts and what the approver approves must match the actual privileges to be granted.

Feedback should pinpoint specific gaps. For example, "Specify the two resources needing log reads and expected duration; role admin-cluster is broader than diagnostic actions" is more helpful than "Insufficient justification". Conversely, do not coach users to just add keywords to pass filters.

## 10. Binding Approval to the Exact Request Revision

An approved justification loses meaning if the content or scope changes afterward. The workflow should bind decisions to a specific request revision, encompassing both the explanation and fields that affect privileges.

```mermaid
flowchart TD
    A[Draft request and justification] --> B[Validate data and basis]
    B --> C{Sufficient to evaluate?}
    C -->|Insufficient| D[Supplement or adjust scope]
    D --> B
    C -->|Sufficient| E[Evaluate request revision]
    E --> F{Approved?}
    F -->|Yes| G[Re-verify conditions before grant]
    F -->|No| H[Close or return request]
    G --> I[Issue bounded grant and link session]
    I --> J[Reconcile outcome with purpose]
```

Changes such as adding resources, increasing duration, switching from read to write, or changing accounts can alter risk. For such changes, do not silently reuse old decisions; re-evaluate according to policy.

Typo corrections may be handled differently from scope expansion, yet still require proper history tracking. Later auditors must see what the approver saw at decision time, not only the latest revision.

Between approval and grant issuance, a ticket may be cancelled, assignments may change, or a user may lose eligibility. Conditions that must be re-checked at activation should be defined. Approval yesterday is not a guarantee that all conditions remain valid tomorrow.

## 11. Common Weak Justifications and How to Clarify Them

| Initial justification | What is unclear | Useful addition |
|---|---|---|
| "Routine maintenance" | What maintenance, where, when? | Reference schedule, resources, runbook, and tasks requiring privilege |
| "Need root to debug" | Debug via what actions, why are current rights insufficient? | State data to read, commands to run, and narrower options |
| "Manager requested" | Who assigned it, for what purpose and scope? | Cite verifiable basis; still evaluate privileges per policy |
| "INC-LAB-214" | How does the ticket relate to the role? | Explain the specific task and privilege needed for that task |
| "Grant all day to avoid re-requesting" | Is duration based on actual need? | Break into work windows and describe extension needs if they arise |
| "Same as last time" | Are work, scope, and conditions still identical? | Use a template reference but update current basis and scope |

Users should be assisted with contextual prompts. Selecting purpose "restart service" can prompt for service name and health-check conditions; selecting "read logs" can ask for data scope and expected output. Avoid forcing every request type through the same long generic form.

## 12. Emergency Requests, Recurring Work, and Workloads

### 12.1. Emergency Situations

During severe incidents, requests may require shorter content so response is not impeded. A minimal design may require incident identifier, affected service, intended action, privilege scope, and coordinating accountable owner.

If break-glass is used, it must be recorded accurately as emergency access under the corresponding procedure. Supplementing records after the event aids accountability and investigation, but does not convert prior provisioning into a standard pre-approval.

After the event, append the timeline and explain actions exceeding initial expectations. Preserve both original content and post-event additions so reviewers understand what was known when the decision was made. Do not rewrite the original justification to make it match every action that occurred afterward.

### 12.2. Recurring Work

For standardized tasks, predefined purposes and capabilities tied to runbooks, owners, and usage conditions can be used. Users only supply variable parts such as work ID, resources, and specific window.

This reduces copy-pasting and increases consistency. However, a standard purpose should not become an open-ended blank check. Review is needed whenever the runbook, service scope, or capability content changes.

### 12.3. Service Accounts and Automation

Workloads do not have justifications the way a person types into a form. Work basis may be an approved deployment, pipeline identity, artifact version, and service owner. Privileges should be granted to the right workload identity with appropriate scope and duration.

Do not use a static string like "automation" instead of binding each run to valid work. Likewise, do not spoof an approver by placing their name in the text field of a machine-submitted request.

## 13. Protecting Justification Content and Evidence

Business justifications may contain internal host names, vulnerability descriptions, or incident details. Collect only information necessary for the decision and traceability; link to managed evidence rather than copying sensitive data wholesale into the reason box.

Do not place passwords, tokens, private keys, unnecessary personal data, or raw logs containing customer data into forms. If sample evidence is needed, use a sanitized version per internal rules and maintain a reference to the access-controlled source.

Technically, treat justification text as untrusted input. Render safely, never execute content, never concatenate directly into commands, and never automatically fetch arbitrary user-provided URLs. When integrating with ticketing systems, use configured systems and identifiers, check read permissions of the integration account, and handle errors explicitly.

Notifications sent to approvers also need data minimization. A notification can carry the request ID and a link to the access-controlled record rather than broadcasting the entire incident description. Permission to view justifications, edit requests, and approve should be designed separately by role responsibility.

## 14. Linking Justification to Privilege Usage

Justification only becomes useful evidence when connected to actual granted privileges and post-grant activity. A reconciliation chain should identify:

```text
Work reference
  → request and justification revision
  → decision with policy version
  → granted privilege or credential lease
  → access session / task run
  → outcome and revocation event
```

If a shared privileged account is used, maintain linkage to the individual performer's identity. Having only the shared account username in logs is insufficient to explain who used the privilege under which request.

After the session, actual resources, action types, duration, and outcomes can be compared against the approved purpose. Do not conclude behavior was compliant solely from the initial justification sentence; conversely, an observed deviation warrants contextual review rather than automatically equating to misconduct.

When new needs arise during work, operators must request an expansion or create a new request per policy, rather than treating "incident handling" as a license for any related action. For vault-retrieved credentials, request closure must also link to lease handling, rotation, or revocation per the active mechanism.

Archived records should indicate who edited what and when. Integrity protection, retention periods, and read permissions for evidence must follow organizational design; do not apply one universal number to all data types.

## 15. Measuring Quality Without Incentivizing Gaming

A workflow can track metrics such as rate of requests returned for justification clarification, rate of privilege narrowing after review, rate of unverifiable references, and rate of sessions lacking request linkage. Break metrics down by task type and resource group to spot design issues.

For instance, many requests saying "need admin" may reflect that users are unaware of narrower capabilities, role catalogs are confusing, or the system lacks suitable tasks. Improving forms or roles can be more effective than raising minimum character-length requirements.

Do not use high approval rates or short approval times as sole proof of quality. Those numbers can rise when approvers rubber-stamp requests. Conversely, longer justifications do not automatically produce better decisions.

Sample records should be reviewed and compared against actual privileges, user feedback, and post-session outcomes. The goal is accurate decisions with necessary minimal friction, not pretty prose that nobody verifies.

## 16. Practice: Completing a Request

Hypothetical input:

```text
Requester: An, payment service on-call
Reference: INC-LAB-214
Current justification: Need admin to handle incident
Selected scope: entire production cluster
Selected duration: 8 hours
Identified need: read logs of two instances for 20 minutes
```

Complete the dossier by specifying the exact resources, log-read capability, concrete timeframe, assignment basis, and expected output. Document why existing observability tools are insufficient. If scoped log-read access does not yet exist, explicitly document this gap for responsible parties to evaluate rather than assuming an admin role is approved.

Then test the following scenarios:

| Scenario | Required behavior in design |
|---|---|
| Ticket exists but belongs to another service | Do not treat as valid basis without clarification |
| Justification states log-read but role allows cluster modification | Clarify and address privileges exceeding the need |
| Requester adds hosts after approval | Re-evaluate the modified revision per policy |
| ITSM does not respond | Indicate unverified and follow proper error branch |
| Ticket cancelled prior to activation | Re-verify whether eligibility conditions still hold |
| User pastes token into justification | Handle exposed secret per procedure; stop propagating via notifications |
| Access session lacks linked request ID | Record evidence gap and remediate linkage mechanism |

The practice output should contain a concise yet verifiable justification, scope fields consistent with the justification, properly evaluated work basis, and linkage to the usage session. A record meets requirements when the approver understands why the privilege is needed, the system knows exactly which privileges are granted, and future reviewers know what information the decision relied upon.
