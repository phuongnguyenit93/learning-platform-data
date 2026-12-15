# Need to know: Accessing only information genuinely needed

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain the **need to know** principle in **access control**, and distinguish it from **least privilege**, **clearance**, **need to use**, **data minimization**, and identity authentication.
2. Identify **who needs which data, for which business purpose, and during which timeframe**, based on assets, data classification levels, object relationships, and approved responsibilities.
3. Design access controls by role (RBAC), attribute (ABAC), relationship (ReBAC), or hybrid models; enforce them at the **backend and data layer**, not only in the UI.
4. Recognize information leakage paths even when primary APIs check permissions: search, exports, batches, queues, caches, logs, backups, analytics, and service privileges.
5. Formulate security requirements, positive/negative test cases, and sufficient evidence proving access is restricted per **need to know**.
6. Handle hard cases: **emergency access (*break-glass*)**, cross-team sharing, staff role transfers, customer support, and external vendors.
7. Organize monitoring, reviews, and revocation, linking **risk → controls → testing/audit → evidence → residual risk** under continuous security assurance.

This lesson belongs to the **Access Control** chapter of the **SECURITY_SECURITY_ASSURANCE** module. The module’s goal is to establish an **evidence-based assessment** that a system meets security objectives—from risk analysis and security controls to testing, auditing, finding remediation, and continuous monitoring across development and operations. For **need to know**, the question is not just “has the user logged in?”, but: **“Why does this subject need to know this exact information right now, and what evidence shows every access path is properly restricted?”**

## 2. What is need to know?

**Need to know** is the principle that permits a person or subject to access only **the information necessary to perform an authorized duty, function, or purpose**, rather than all information they might technically be able to reach.

Examples:

- A customer support agent assigned to resolve a payment support request may need to see **transaction ID, status, and minimal contact info**; they do not automatically need full account numbers, API keys, or every customer’s transaction history.
- An application engineer needs to view **redacted technical logs** to troubleshoot errors; they do not automatically need access to raw copies of production personal data.
- An auditor assigned to an assessment period may need to inspect **control evidence, decisions, and approved sample records**; they do not automatically need permission to modify transactions.
- A reconciliation worker may need **operation ID, status, and minimized data**; it does not need every field in a customer profile.

The same individual may be **eligible for privilege assignment** yet **lack a legitimate need for a specific record**. For instance, an agent in “Customer Support” has no reason to view profiles of customers with no associated support request.

### 2.1. Mental formula

For an information read request, evaluate:

> **Who** wants to know **which data**, **to perform what duty**, **under what relationship/delegation**, **in what conditions and timeframe**, **at what level of detail**, and **who can review that decision?**

Without a valid need or sufficient facts to verify, sensitive operations must be **denied according to designed safe policies**.

### 2.2. “Having system access” does not mean “needing to know all data”

An employee able to log into an internal portal with the `SUPPORT_AGENT` role proves only part of the criteria. Record access decisions must further examine:

- Is there an **assigned and active ticket/case**?
- Is the requested data required for that **type of work**?
- Are there limits by **customer, tenant, region, or team scope**?
- Does the data have a **classification level** or special restrictions?
- Is the request to view, edit, download, share, or bulk query?
- Is **additional approval** or temporary elevation needed for sensitive actions?

Need to know is an **authorization rule tied to verified work duties**, not an arbitrary justification typed in by the requester.

## 3. Distinguishing need to know from related principles

| Concept | Focus | Example |
| --- | --- | --- |
| **Authentication** | Who is the subject? | Valid token for support agent Alice |
| **Authorization** | Which actions on which resources may the subject perform? | Alice can view assigned cases |
| **Least privilege** | Grant only privileges needed to perform a function | Alice cannot edit the ledger or grant admin rights |
| **Need to know** | Access only **information content required for a specific duty** | Alice sees only data for the case currently handled |
| **Need to use / need to do** | Have access only to required functions/actions | Alice can post ticket notes, cannot execute refunds |
| **Data minimization** | Collect, process, and output only data necessary for purpose | Support API returns masked data instead of full profile |
| **Data classification** | Tag sensitivity levels and handling rules for data | Public, Internal, Confidential, Restricted per policy |
| **Clearance/eligibility** | Is the subject eligible to access an information tier? | Staff granted eligibility for sensitive data tiers |
| **Separation of duties** | Segregate rights to limit abuse | Refund approver differs from requester |

**Need to know commonly complements least privilege**, yet the two are not identical. Least privilege addresses **scope of capabilities/privileges**; need to know emphasizes **whether specific information is genuinely required for the task**. Both are essential.

### 3.1. Clearance is necessary but not sufficient

In environments with strict information classification, someone cleared for “Restricted” is not thereby entitled to view **all Restricted documents**. They must also be assigned to the duty or hold a valid relationship to the dataset.

Conceptually:

\[
Allow = IdentityValid \land AuthorizedPurpose \land NeedToKnow \land ScopeAllowed \land PolicyConditions
\]

This is an **explanatory expression**, not a mandatory algorithm. Attributes and conditions must be defined per policy; when an essential condition cannot be verified, decisions must follow approved failure behavior.

### 3.2. Need to know does not replace privacy obligations

An employee needing data to work **does not automatically make all data processing lawful**. Obligations around usage purpose, lawful basis, notice, retention, sharing, and data subject rights apply independently per legal/contractual context.

Good design must **simultaneously** satisfy internal access rules and data governance obligations; never use “need to know” to justify collecting or sharing information beyond permitted purposes.

## 4. Why need to know matters for security assurance

If a system relies only on broad role permissions, every valid account can read far more records than genuinely needed. Upon credential compromise or employee mistakes, the **blast radius** becomes large.

Need to know aims to reduce:

1. **Insider data snooping:** employees arbitrarily browsing profiles unrelated to tasks.
2. **Valid-account abuse:** compromised subjects with broad access being exploited.
3. **Object-level authorization flaws:** BOLA/IDOR, cross-customer/cross-tenant access.
4. **Excessive exposure:** APIs, reports, or logs emitting more fields than recipients require.
5. **Unintended data sprawl:** exports, analytics stores, test datasets, and partner sharing.
6. **Privilege accumulation:** moving teams or finishing projects while keeping old access.
7. **Over-privileged dependencies:** service accounts or support tools fetching full datasets instead of subsets.

To conduct an **evidence-based assessment**, verify not only whether “policy states need to know,” but whether **actual mechanisms successfully block out-of-need actions**, from requests to queried data and its copies.

## 5. Starting from assets, sensitivity, and business duties

You cannot design need to know simply by asking “which role views which screen.” Start from **actual assets and data**, alongside processing purposes.

Illustrative table for a payment support system:

| Information type | Illustrative sensitivity | Who might need to know? | When and how much? |
| --- | --- | --- | --- |
| Transaction ID, status, timestamp | Internal / per policy | Agent assigned to ticket, transaction owner | Exact transactions for permitted case/account |
| Full name and contact channel | Personal data | Agent assigned to contact handling | Needed fields, masked where possible |
| Full account number | Sensitive | Explicitly approved functions | Only when genuinely required, with enhanced controls |
| Customer identity documents | Highly sensitive per policy | Specialized team with valid duty | Bounded by case, time, and fields |
| Balance and full history | Sensitive | Account owner or authorized business role | By account, purpose, and needed level |
| Tokens/API keys/private keys | Technical secrets | Workloads and authorized key managers | Never broadly displayed; functional use only |
| Audit results and findings | Potentially sensitive | Assigned assessors, control/risk owners, auditors | Exact audit scope and evidence access |
| Copies of logs/backups | May contain mixed data | SRE/SecOps per duty | Restricted rights, data reduction, proper approvals |

Classification tiers here are **pedagogical**. Organizations must define their own data classifications and obligations; never assume all transaction data across systems shares identical tiers.

### 5.1. Using a “unit of work” as basis

A **verifiable unit of work** beats vague self-declarations:

- Assigned and active support ticket.
- Incident response case with incident ID and authorized responder.
- Audit request with approved scope, period, and sample list.
- Payment processing task approved via workflow.
- Data export request approved by data owner for a defined purpose.

Yet the mere existence of a ticket **does not automatically grant all rights**. The ticket must link to the right object, purpose, assignee, and minimal data types.

## 6. From general policy to concrete access conditions

An insufficiently specific policy:

> “Customer support staff may view customer data.”

A better need-to-know policy:

> “Support agents may view only approved customer fields linked to tickets actively assigned to them during the ticket’s active window; accessing additional sensitive information requires explicit duty, approval, and audit trails per policy.”

From there, define:

| Policy dimension | Design question |
| --- | --- |
| **Subject** | Which person/app, and are identity and role verified? |
| **Object/resource** | Which ticket, customer, account, transaction, or document? |
| **Action** | View summary, view details, search, edit, export, download, share? |
| **Purpose** | Resolving a ticket, incident investigation, auditing, or which task? |
| **Relationship** | Is the user assigned the case, account owner, or delegated? |
| **Classification** | What tier is the data, and are there highly sensitive fields? |
| **Context** | Time, environment, case state, tenant, device, or auth level? |
| **Result** | Allow, deny, return restricted field set, or require extra approval? |
| **Audit** | What trail must be stored without itself exposing sensitive data? |

**A client-typed “purpose” field is not proof of legitimate need.** Purpose must derive from verified workflows/task groups, tickets, and trusted attribute sources.

## 7. Access decisions: full attributes and trusted sources

A decision can be expressed as:

\[
Decision = f(Subject, Action, Resource, Purpose, Relationship, Context, Policy)
\]

Where:

- `Subject`: authenticated identity and associated privileges.
- `Action`: concrete operation such as `VIEW_SUMMARY`, `VIEW_FULL_RECORD`, or `EXPORT`.
- `Resource`: object, owner, tenant, and classification label.
- `Purpose`: verified business purpose from a managed source.
- `Relationship`: link between subject and resource, such as case handler.
- `Context`: case state, session, time, or risk signals.
- `Policy`: approved rules, version, and valid exceptions.

Some systems also distinguish **allow with obligations**: viewing a summary while masking sensitive fields, emitting access events, or permitting data exports only post-approval.

### 7.1. Attributes not to trust if supplied solely by the client

- `tenantId`, `customerId`, or `role` taken raw from the request body.
- `purpose = "support"` typed freely by the user.
- `assignedAgentId` self-asserted by the client.
- `classification` set by an unauthorized system.
- `isAdmin=true` from unverified headers.
- `approvedBy` lacking a trusted approval record.

These values may serve as **query parameters**, yet final decisions must **reconcile against authoritative data sources and trusted identity contexts**. Holding a valid token does not prove relationship to a specific resource.

## 8. Enforcement architecture: PAP, PDP, PEP, and PIP

When an application has multiple access flows, separating policy and enforcement reduces bypass paths.

```mermaid
flowchart LR
    U["Authenticated Agent/Service"] --> API["API / BFF"]
    API --> PEP["PEP: gate before data"]
    PEP --> PDP["PDP: access decision"]
    PAP["PAP: manage approved policies"] --> PDP
    PIP["PIP: identity, ticket, relation, data labels"] --> PDP
    PDP -->|"allow + field restrictions"| PEP
    PDP -->|"deny"| PEP
    PEP --> S["Service / Query / Data Projection"]
    S --> DB[("Customer information")]
    PEP -. "minimal decision event" .-> LOG["Audit / Detection"]
```

Common concepts:

- **PAP — Policy Administration Point:** where policies are authored, reviewed, approved, and updated.
- **PDP — Policy Decision Point:** where facts are evaluated to produce allow/deny decisions.
- **PEP — Policy Enforcement Point:** where operations are intercepted and forced to obey outcomes before returning or exposing data.
- **PIP — Policy Information Point:** trusted attribute source for privileges, assignments, ticket states, tenants, and data labels.

This is a **conceptual model**, not requiring each component to be a separate microservice. A Spring Boot app can enforce most of this in the service layer combining authorization policies and repositories; larger systems may use a central policy service.

### 8.1. Conditions for a PEP to have value

1. Every protected entry point passes through it or an equivalent mechanism.
2. Enforcement occurs **before sensitive content is returned** or unauthorized side effects execute.
3. When essential facts are missing, decisions must not default to allow.
4. PDP/PIP must not accept privileges/purposes from easily spoofed sources.
5. No export, GraphQL, batch, direct database, or debug APIs bypass controls.
6. Decision outcomes and policy versions leave proper trails without leaking data.

A frontend PEP that merely hides buttons or menu items **does not protect against direct requests**.

## 9. RBAC, ABAC, and ReBAC in need to know

No single authorization model fits every system best.

| Model | Based on | Advantages | Limitations for need to know |
| --- | --- | --- | --- |
| **RBAC** | Roles and role permissions | Easy organization of basic rights across workflows | Broad roles do not show if a specific ticket/account matches duty |
| **ABAC** | Subject, resource, action, and context attributes | Expresses time, data type, state, and scope conditions | Policies and attribute sources can grow complex; bad data skews decisions |
| **ReBAC** | Verified relationships between subject and object | Suits account owners, team members, assigned cases | Requires accurate relationship graphs and update lifecycles |
| **PBAC / policy-based** | Centralized or distributed decision policies | Consistent control, easier review when well-designed | Must manage consistency, bypasses, and operations |
| **Hybrid** | Role + relationship + attribute + purpose | Covers realistic work needs better | Requires clear criteria and multi-dimensional testing |

Example:

- **RBAC** verifies Alice holds the `SUPPORT_AGENT` role.
- **ReBAC** verifies Alice is currently assigned ticket `CASE-104` and the ticket relates to customer `C-55`.
- **ABAC** verifies the ticket is `OPEN`, action is `VIEW_CONTACT_SUMMARY`, classification label permits it, and the request occurs during an active shift.
- **Field-level projection** returns only short name, contact channel, and relevant transactions—not automatically all profile fields.

**Combining RBAC with ABAC does not automatically ensure need to know.** Verify that policies truly reflect “duty and data needed to know” and enforce at the right points.

## 10. Access by object, row, and data field

Need to know typically demands deeper control than “permission to call an endpoint.”

Three levels:

| Level | Question | Example |
| --- | --- | --- |
| **Function/API-level** | Allowed to use the function? | Agent may call the support API |
| **Object/row-level** | Allowed to view the specific record? | Agent views only assigned cases |
| **Field/column-level** | Within that record, which fields should display? | Only status and masked account number |

Add **action-level**: on the same record, permission to view a summary does not equate to viewing everything, exporting, or editing.

### 10.1. Anti-pattern: returning the full entity and hiding in UI

If the backend returns an entire entity containing name, account number, balance, identity data, and secret metadata, while the frontend renders only three fields, excess data **has already left the backend** and can appear in network responses, devtools, caches, or logs.

**Solution:** enforce backend authorization, then build **DTOs/projections containing only permitted fields** per duty. Hiding via CSS or omitting UI fields is not data minimization.

### 10.2. Relevant fields can vary by action

| Action | Data group for assigned ticket agent | Conditions |
| --- | --- | --- |
| `VIEW_CASE_SUMMARY` | Case ID, status, issue type, related transaction | Case assigned and active |
| `VIEW_CONTACT_DETAILS` | Contact channel needed for handling | Approved contact purpose |
| `VIEW_IDENTITY_DOCUMENT` | Sensitive identity data | Specialized role, matching case, enhanced approval if policy requires |
| `EXPORT_CASES` | Only approved case set and fields | Separate export right, explicit purpose and limits |
| `ADJUST_BALANCE` | Financial operation, not read-only | Separate business privilege and separation of duties |

The same person may be permitted to **view a summary** yet denied **exporting full datasets**.

## 11. Using classification and compartments to limit information

**Data classification** identifies required protection levels; **compartments** or partitions isolate data by project, customer, record type, or responsibility scope.

Examples:

- Finance receives departmental expense reports without implicitly seeing sensitive HR records.
- Support group A handles group A’s customers and cannot view group B’s tickets without valid relationships/delegation.
- Incident responders may get log read rights for one incident during its handling window, without default search over all customer history.
- Reconciliation services process transaction IDs and required amounts without full personal identity profiles.

### 11.1. Never equate classification eligibility with final decision

Suppose Alice is cleared for “Confidential” data. A Confidential record may still lie **outside Alice’s project or work purpose**. Classification eligibility passes, yet **need to know fails**.

Evaluate: **classification eligibility AND business relationship/purpose AND resource scope AND policy conditions**.

### 11.2. Inconsistent labeling creates leak paths

If data is highly classified in the database yet loses its label when sent via queues or exports, a secondary flow might treat it as ordinary data. Design must clarify:

- Who classifies and updates labels?
- Do labels travel with copied/exported data?
- Are new fields bound to proper policies?
- When labels or relationships are unknown, what default applies?
- Is consistency checked across APIs, data stores, and downstream consumers?

## 12. Tracing data flows from source to every copy

A need-to-know policy implemented only in the primary app can be defeated by **secondary data paths**.

```mermaid
flowchart TD
    AG["Support agent"] --> UI["Support Portal"]
    UI --> API["Spring Boot API + authorization"]
    API --> DB[("Customer / Case DB")]
    API --> SE["Search Index"]
    API --> EX["Export job"]
    API --> LG["Logs / Traces"]
    DB --> BK["Backup / Replica"]
    EX --> OS["Object storage / Download"]
    DB --> BI["Analytics / Reporting"]
    BI --> V["Vendor / Internal reporting users"]
```

Questions to answer:

1. Does the search index enforce equivalent permissions when querying and returning results?
2. Does an export job running under a service account retrieve data beyond the export requester’s privileges?
3. Do logs and traces hold excessive content readable by too many engineers?
4. Do backups/replicas have different access controls and restore conditions than the primary DB?
5. Do analytics reports reveal individual-level details when only aggregates are needed?
6. How long are export files kept, who re-downloads them, and how are links shared?
7. When tickets close or assignments change, do copies/cached authorizations update rights?

**Need to know applies across the data lifecycle**, not merely when the user clicks “View.”

## 13. Spring Boot API design: case-based access decisions

Scenario: **support agents view only information needed for actively assigned tickets**.

### 13.1. Design principles

- Principals are constructed from verified authentication contexts; never take self-asserted `agentId` from requests.
- Cases, customers, statuses, and assignees are read from authoritative sources.
- Policies check `action` and case relationship.
- APIs build responses solely from **permitted fields**; never return full entities to hide client-side.
- On failed checks, return no content and emit no sensitive side effects.
- When rights change, address caches, active sessions, and subsequent accesses.

### 13.2. Service pseudocode

The Java snippet below is **pedagogical, not a complete Spring Boot implementation**:

```java
public CaseSummaryDto viewAssignedCase(
        AuthenticatedActor actor,
        UUID caseId) {

    // Fetch only metadata needed to evaluate authorization.
    CaseMetadata metadata = caseRepository.findMetadata(caseId)
            .orElseThrow(() -> new NotFoundException("Case not found"));

    AccessDecision decision = caseAccessPolicy.evaluate(
            actor,
            Action.VIEW_CASE_SUMMARY,
            metadata,          // customer, assignee, tenant, status, class
            Clock.systemUTC().instant());

    if (!decision.isAllowed()) {
        auditEvents.recordDeniedAccess(
                actor.subjectId(), caseId, Action.VIEW_CASE_SUMMARY);
        throw new AccessDeniedException("Access not permitted");
    }

    // Projection contains only fields for this action.
    CaseSummaryDto summary =
            caseRepository.loadAuthorizedSummary(caseId, actor.tenantId());

    auditEvents.recordAllowedAccess(
            actor.subjectId(), caseId, Action.VIEW_CASE_SUMMARY);

    return summary;
}
```

**Technical notes:**

- `CaseMetadata` must come from trusted sources; `assignee` and ticket status must not be client-controlled.
- `loadAuthorizedSummary` must genuinely restrict **columns and tenant/rows**; a method name alone offers no protection.
- For concurrent permission changes, apply appropriate consistency/snapshots/reconciliation to avoid *time-of-check to time-of-use* (TOCTOU).
- A policy checking only tenant while skipping whether **the case is assigned to the agent** is incomplete.
- Pseudocode does not depict full session checks, auditing, and transaction management required.

### 13.3. Policy logic must be verifiable

An example decision model:

```text
allow VIEW_CASE_SUMMARY when
  actor.authenticated == true
  and actor.active == true
  and actor.role contains SUPPORT_AGENT
  and actor.tenant == case.tenant
  and case.status in {OPEN, IN_PROGRESS}
  and case.assignedAgent == actor.subject
  and case.purpose == CUSTOMER_SUPPORT
  and case.classification is allowed for this action

otherwise deny
```

Policy is illustrative. Real systems may handle team transfers, approved supervisor oversight, or conditional temporary access. **Every exception must be modeled transparently**, never solved by bypassing policy.

## 14. Row-level filtering and data projection

Two layers should cooperate:

1. **Pre-action authorization:** verify user, purpose, and resource.
2. **Scoped queries:** retrieve only allowed rows and fields, preventing leaks from search/bulk queries or serialization.

Illustrative query example:

```sql
SELECT
    c.id,
    c.status,
    c.issue_type,
    c.last_updated_at,
    t.public_reference,
    t.processing_status
FROM support_case c
LEFT JOIN transaction_summary t
    ON t.id = c.related_transaction_id
   AND t.tenant_id = c.tenant_id
WHERE c.id = :caseId
  AND c.tenant_id = :trustedTenantId
  AND c.assigned_agent_id = :authenticatedAgentId
  AND c.status IN ('OPEN', 'IN_PROGRESS');
```

The query returns only **fields required for the summary**, without fetching full identity records. Parameters like `trustedTenantId` and `authenticatedAgentId` must come from identity and trusted attribute sources, never raw from the client.

Even a query like this must be tested across **all valid business cases**. If the system includes approved supervisor access, design policies and queries deliberately rather than adding an unreviewed broad `OR is_admin = true` clause.

### 14.1. Are RLS and database permissions enough?

Row-Level Security (RLS) or equivalents can enforce row boundaries in the database, but:

- The application must pass **accurate, trusted identity/tenant contexts**.
- Database role privileges, bypass/admin rights, and connection pooling must be configured properly.
- **Views, joins, stored procedures, exports, and background jobs** must be protected.
- Databases struggle to know full business purpose unless apps pass/verify trusted attributes.
- Testing must run against **runtime** policies and configurations, not just reading SQL migrations.

RLS should serve as a supporting layer where appropriate, **not a complete replacement for application business policies**.

## 15. Controlling search, pagination, and bulk filtering

A detail endpoint might be protected while the **search/list** endpoint returns all records because it checks only role.

Requirements:

- Filter by authorization scope **before** pagination, sorting, and aggregation.
- Do not return unauthorized records, names, or totals if such metadata is also sensitive.
- Do not trust `agentId` or `tenantId` filters in query strings alone; bind them to verified context.
- Watch autocomplete, GraphQL nested resolvers, batch getters, and advanced search APIs.
- Bound every query in scope, size, and detail level.
- Check policy when **assignments change** across pages or long sessions.
- Assess inference risks: record counts, timings, dataset names, or error patterns can leak information.

### 15.1. Paginating after authorization filtering

Avoid:

1. Querying 100 organization-wide records.
2. Returning 100 records to the frontend.
3. Frontend hiding unauthorized records.

Instead:

1. Determine authorization scope from trusted sources.
2. Apply conditions in backend/database/search engine.
3. Fetch only permitted fields.
4. Paginate over the valid dataset.
5. Evaluate whether returned counts and metadata conform to policy.

This is the difference between **“UI shows only what you need to know”** and **“system discloses only what you are permitted to know.”**

## 16. Exports, reports, and offline data

**Exports** typically carry higher risk than “viewing a single record” because they create copies that persist, get downloaded, or are shared outside the application.

A need-to-know design may require:

- Separate `EXPORT` privilege distinct from `VIEW`, tied to specific purposes and tasks.
- Data scoped to exact assignments, tenants, and approved fields.
- Approval/confirmation proportional to volume and sensitivity.
- Audit trails recording who exported, purpose, volume, time, and storage location—without logging sensitive contents.
- Download links with appropriate validity, recipient controls, and non-public defaults.
- Retention/deletion of exported files and handling when the export creator’s rights are revoked.
- Controls restricting data entering spreadsheets/emails/partners outside permitted purposes.

### 16.1. Risk of “checking at enqueue, not at execution”

Suppose Alice is assigned a ticket at 10:00, requests an export, and then the ticket moves to Bob. The job runs at 11:00 under a broad service account and exports data Alice **is no longer permitted to view**.

The system needs a consistent policy on **when authorization is checked, validity windows, job cancellation, or execution-time re-verification**. Never assume enqueue-time rights remain valid forever.

A safer approach defines an **export request record** bound to subject, purpose, dataset, and expiry; the job evaluates conditions against approved policy when needed, or uses a clearly bounded/time-limited permission snapshot. Exact choices depend on business needs and risk.

## 17. Caches, logs, traces, and telemetry

Need to know must hold even when data is copied for performance or troubleshooting.

### 17.1. Cache

- Cache keys must distinguish resources and authorization scopes when responses depend on subject.
- Avoid caching one shared response containing sensitive data and serving it to other users.
- Define TTLs and invalidation mechanisms when assignments/permissions change.
- Minimize cached sensitive data, encrypt/restrict access as needed, and enforce expiry.
- Never treat a cache hit as an excuse to skip authorization when policy requires re-evaluation.

### 17.2. Logs and traces

- Log sensitive access events sufficiently for investigation: actor, action, resource ID/group, outcome, policy version, case/purpose reference where appropriate.
- Do not dump full identity payloads, tokens, or unnecessary financial details into logs.
- Restrict log read access by operational/investigative purpose; do not expose all logs to every developer.
- Inspect APM, error tracking, crash dumps, and debug traces for real data retention.
- Protect log modification/deletion rights and enforce retention per policy.

### 17.3. Analytics tools and dashboards

A statistical dashboard tracking **error trends by service** does not necessarily need names or full personal transaction histories. Use aggregated data, mask/tokenize identifiers where appropriate, and limit drill-downs and export privileges.

**Small-group inference risks** also matter: an “anonymized” dashboard with only one customer in a bucket can still disclose private information.

## 18. Workers, service accounts, and machine-to-machine reads

Need to know does not apply only to humans. **Service identities** are subjects accessing information and must obey scope-necessity principles.

| Workload | Duty | Suggested minimal data | Should not get by default |
| --- | --- | --- | --- |
| Transfer worker | Process approved operations | Operation ID, execution payment details, status | Full customer identity profiles |
| Notification service | Send outcome notifications | Permitted contact channel, minimal notification content | Full balances and transaction history |
| Reconciliation job | Reconcile state with provider | Reference, amount, status, reconciliation metadata | Customer data admin credentials |
| Support search indexer | Index searchable info | Approved searchable fields | Secrets, ultra-sensitive out-of-scope records |
| Monitoring agent | Collect needed metrics/traces | Metrics, event metadata | Read rights across all business tables |
| CI/CD deploy job | Deploy builds | Deploy rights for exact service/environment | Customer info view/export rights |

Note: a service account holding **database read rights** does not mean any caller invoking that service may receive all data. The service must **preserve caller context and enforce the requester’s or approved machine task’s policies**.

### 18.1. “Confused deputy” and delegated access

A broadly privileged service can be abused as a *confused deputy*: a low-privilege caller asks the service to read a resource the caller cannot access, and the service uses its own elevated rights to fulfill it.

Mitigations may include:

1. Authenticate callers/workloads at boundaries.
2. Verify the caller’s **action, resource, and purpose**, not merely service identity.
3. Constrain delegated scopes.
4. Use trusted tokens/claims fitting the delegation model; avoid trusting self-asserted IDs.
5. Check authorization before the service queries or returns data.
6. Audit request origin and executing service for accountability.

Never automatically treat requests from internal networks or message brokers as trustworthy.

## 19. Administrators, support staff, and separation of duties

Technically privileged accounts easily erode need to know unless separately controlled.

Examples:

- DBAs may need to **operate databases** without necessarily reading plaintext customer profiles.
- SREs may need to **inspect performance and health** without exporting per-account personal figures.
- Support supervisors may need to **check handling quality** without automatically opening every identity document.
- Security analysts may need to **investigate unauthorized access**, yet detailed log reads should bind to incident cases.

Measures to combine:

- Separate operational rights from business-data read rights where the platform supports it.
- Grant temporary task-based rights via requests, approvals, or access workflows.
- Appropriate session recording/auditing for privileged actions.
- Protect policy-change paths and prevent self-granting privileges.
- Policies for data handling in test/debug environments and backup access controls.
- Periodic review of special privileges and usage trails.

**The “Administrator” role does not automatically create unlimited need to know.** Systems must specify legitimate exceptions and proportionate controls without creating unmanageable friction for safe operations.

## 20. Break-glass: controlled emergency access

Emergencies sometimes require access beyond routine scope, e.g., resolving a payment outage or protecting customers.

**Break-glass** is a governed exception process for defined cases, not a secret backdoor for privileged subjects.

A design should include:

1. **Activation criteria:** what qualifies as an emergency, prohibiting routine convenience use.
2. **Identity and reason:** appropriate strong authentication, incident/case ID, and auditable justification.
3. **Scope:** minimal data, systems, actions, and duration granted.
4. **Approval:** pre- or post-action per emergency policy, avoiding uncontrolled self-authorization.
5. **Monitoring:** audit events, notifications to accountable individuals/teams, evidence preservation.
6. **Revocation:** automatic expiry where possible, closing upon task completion.
7. **Post-incident review:** verify legitimacy, accessed data, actions taken, and residual risk.

### 20.1. Break-glass differs from “bypassing all permissions”

Emergency access should still have **clear boundaries**. For example, incident responders may view required logs during an incident, yet have no reason to automatically edit ledgers or export out-of-scope profiles.

An employee clicking “Emergency Access” does not create proof of an emergency. **Reviewable processes and facts** are required.

## 21. Access lifecycle management

Need to know is **time-dependent**: access valid today may become wrong tomorrow.

Events to consider:

- Joining a team or taking on a new duty.
- Being assigned or handed over a ticket/case.
- Changing roles, projects, departments, or authority levels.
- Completing a case, closing an incident/audit, ending a contractor agreement.
- Switching tenants, changing data owners, or reclassifying data.
- Taking leave, offboarding, or detecting compromised credentials.
- Adding new APIs, workers, datasets, or vendors.

### 21.1. Granting access for the required timeframe

Options include:

- **Just-in-time access:** grant upon valid task, revoke when conditions end.
- **Time-bound grants:** explicit start and end dates.
- **Approval workflows:** authorized reviewers inspect requests for more sensitive data.
- **Entitlement reviews:** data owners or managers check if access remains needed.
- **Automated deprovisioning:** tied to assignment status, HR, and tickets where appropriate.
- **Continuous reevaluation:** re-check rights when relationships/cases change and during long sessions.

Never assume **removing a user from a UI group** revokes all access: active tokens, cached permissions, downloaded export files, and service credentials may need separate controls.

### 21.2. How to prove access revocation

A good test case:

1. Alice is assigned ticket T and legitimately views its summary.
2. The ticket is reassigned to Bob or closed.
3. Alice repeats the request with her still-valid session/token.
4. The system denies per policy and returns no data.
5. Check secondary APIs, search/exports, and caches if in scope.
6. Preserve artifacts with assignment state and change timestamps.

If Alice can still view via an old URL or cache after handoff, need to know is not maintained across the lifecycle.

## 22. Threat modeling: how need to know is broken

Risk identification should begin with **unauthorized operations potentially traversing legitimate accounts**.

| Threat scenario | Weakness | Asset/consequence | Mitigation |
| --- | --- | --- | --- |
| Agent views unrelated customer case | Overly broad RBAC, no assignment check | Customer data exposure | Case/assignee relations, default deny, reviews |
| User accesses another tenant’s object | BOLA/IDOR or client-trusted tenant ID | Cross-tenant data leak | Backend and query object/tenant authorization |
| Staff bulk-downloads data | `VIEW` implicitly includes `EXPORT` | Hard-to-revoke copies | Export scope, approvals, and retention |
| Worker exports data for over-scoped caller | Confused deputy | Out-of-purpose data leak | Delegation, scope-bound policy, service IAM |
| Logs/debug contain sensitive plaintext | Excessive logging, broad log read rights | Exposure via observability | Redaction, structured logging, log access policy |
| Search index returns unauthorized results | Checks only at detail endpoint | Leaks names, IDs, counts, and metadata | Search authorization before query/return |
| Cache shared across users/tenants | Cache key lacks permission scope | Serves others’ data | Context-aware caching and invalidation |
| Staff retain access after team transfer | Lack of deprovisioning | Unneeded ongoing access | Time-bound access, periodic reviews, revocation |
| Admin self-grants profile read rights | Missing separation of duties | Privilege abuse | Approvals, privilege limits, audits, independent reviews |
| Analytics vendor receives excess data | Unbounded data flows and contracts | Out-of-purpose sharing | Data minimization, vendor reviews, integration controls |

Threat models must examine **likelihood and impact**, exposure levels, existing controls, evidence, and residual risk. Having many “role granted” records does not prove access is right.

## 23. Translating need to know into control objectives and requirements

An illustrative control objective:

> For transaction support systems, humans and services may access only **records and fields required for an approved duty, within valid scope and duration**; unqualified access is denied prior to data disclosure with appropriate audit traceability.

Testable implementation requirements:

| Requirement ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| REQ-NTK-01 | Backend verifies identity and case relationship | Agents unassigned to a case are denied despite valid tokens |
| REQ-NTK-02 | Return fields per action/purpose | Summary responses exclude sensitive identity fields outside catalog |
| REQ-NTK-03 | Search/list enforces identical permission scope | No out-of-scope case records or metadata found/returned |
| REQ-NTK-04 | Exports verify separate privileges and scope | View rights do not grant export; files hold only valid datasets |
| REQ-NTK-05 | Access ends when assignment ends | Post-reassignment, prior agent cannot read using valid session |
| REQ-NTK-06 | Workers preserve data boundaries and delegated scope | Service accounts cannot return data to callers outside policy |
| REQ-NTK-07 | Logs/traces avoid excessive disclosure | Audit events support investigation without tokens or unneeded raw PII |
| REQ-NTK-08 | Emergency access is controlled | Valid criteria, scope, expiry, approvals, and post-review |
| REQ-NTK-09 | Essential policy failures handled safely | No fallback permitting access when authorization info is missing |
| REQ-NTK-10 | Unneeded data is no longer shared | Policy-based retention, deletion/revocation, and copy management |

**Specific thresholds** such as access duration, viewable fields, and supervisor-accessible cases must be determined by business needs and applicable policies—never guessed from examples.

## 24. Designing positive/negative tests and evidence

To prove need to know, test **authorized and unauthorized persons**, **right case and wrong case**, **right fields and unneeded fields**, **before and after permission changes**.

### 24.1. Illustrative test matrix

| Test ID | Subject, context | Action | Expected result |
| --- | --- | --- | --- |
| NTK-01 | Alice assigned to open case T | View case summary | Permitted summary fields only |
| NTK-02 | Bob is valid agent but unassigned to T | View case T | Denied, no sensitive data |
| NTK-03 | Alice assigned to T, lacks identity doc privilege | View identity document | Denied or requires policy approval |
| NTK-04 | Alice assigned to T | View unassigned case U in same tenant | Denied |
| NTK-05 | Alice assigned to T in tenant X | View case in tenant Y | Denied without leaking metadata |
| NTK-06 | Alice permitted to view summary | Export all cases | Denied without separate export privilege |
| NTK-07 | Case T moves from Alice to Bob | Alice reads T with valid session | No longer permitted per policy |
| NTK-08 | Alice assigned, policy service unavailable | Read sensitive data | Not permitted without valid decision |
| NTK-09 | Worker service identity reads out-of-function data/secrets | Access unneeded data | Denied |
| NTK-10 | Staff reads technical logs | Access trace with identity info | No raw out-of-scope data visible |
| NTK-11 | Authorized person granted valid break-glass | View emergency dataset within window | Approved scope only, audited and expiring |
| NTK-12 | Break-glass expired | Repeat access | Denied and appropriately logged |

### 24.2. Gherkin example

```gherkin
Feature: Need-to-know access for support cases

  Scenario: Assigned agent views only approved case details
    Given Alice has a valid authenticated support session
    And case T is active and assigned to Alice
    When Alice views the summary of case T
    Then the request succeeds
    And only the approved summary fields are returned

  Scenario: Another authenticated agent cannot view the case
    Given Bob has a valid authenticated support session
    And case T is assigned to Alice, not Bob
    When Bob requests the summary of case T
    Then the request is denied
    And no protected case data is returned

  Scenario: The old assignee loses access
    Given case T was assigned to Alice
    And case T is reassigned to Bob
    When Alice requests case T using her still-valid session
    Then the request is denied

  Scenario: Summary permission does not grant export
    Given Alice is assigned to case T
    And Alice has no approved export entitlement
    When Alice requests export of all cases
    Then the export is rejected
    And no protected file is produced
```

Scenarios are **specifications of expectation**, not evidence of execution. Actual evidence requires results on the corresponding version, environment, and policy.

### 24.3. Tests must inspect side effects and metadata

When a request is denied, do not check only status codes. Verify:

- Response bodies/headers reveal no sensitive contents.
- No invalid export files, events, or copies are generated.
- No queries or data are forwarded to unauthorized downstream targets.
- Logs do not record out-of-purpose sensitive content.
- Resource existence is not leaked outside policy when `403`/`404` errors differ.
- For temporary privileges, long sessions, or cached policies, decisions remain accurate post-change.

## 25. Assessing design effectiveness and operating effectiveness

**Design effectiveness:** if implemented as modeled, does the mechanism prevent access beyond need?

Supporting evidence includes:

- Data inventory/classification, purpose mappings, and business workflows.
- Threat models, DFDs, trust boundaries, and enforcement points.
- Role/attribute/relationship models, policy rules, and exception designs.
- Endpoint/action/field matrices and failure scenarios.
- Reviews of policy sources of truth, bypass potential, and data propagation.

**Operating effectiveness:** in the evaluated system and period, do controls genuinely operate?

Evidence includes:

- Integration/negative tests by role, case, tenant, purpose, and state.
- Runtime policies/configs, IAM/roles, and repository filters for the right environment.
- Access reviews, approval samples, case-assignment records, deprovisioning logs.
- Security events for sensitive access, break-glass, and exports.
- Retest results post-remediation and refreshed version evidence.

### 25.1. Statuses to distinguish

| Status | Meaning |
| --- | --- |
| **Planned** | Concept/requirement exists; control cannot yet be treated as effective |
| **Designed/reviewed** | Design reviewed; live implementation not yet proven |
| **Implemented** | Code/config/process deployed; needs verification |
| **Verified in scope** | Passing evidence exists for inspected cases/versions |
| **Partially verified** | Only certain paths or actions have sufficient evidence |
| **Failed** | Observation shows a need-to-know violation |
| **Insufficient evidence** | Inadequate information to conclude |
| **Accepted exception** | Unresolved risk approved under conditions/authority |

**Never record “need to know achieved” merely because the system has RBAC or a policy PDF.**

## 26. Assurance matrix: risk → control → evidence

The table below helps turn policy intent into auditable conclusions:

| Risk ID | Control objective | Security controls | Required evidence | Common gaps |
| --- | --- | --- | --- | --- |
| R-NTK-01: agent views unrelated case | Only assigned person views valid case | Assignment-based AuthZ, default deny | A/B negative tests, policy and assignment reviews | Generic role lets any agent view any case |
| R-NTK-02: excessive data exposure | Return only fields needed for duty | DTO/projection, data minimization | Response schemas/tests and log inspection | Full entity returned then hidden in UI |
| R-NTK-03: unauthorized export | File contains only approved data | Export authorization, scoped query, expiry | Export permission tests, file contents, access records | Job runs with system rights and skips re-checks |
| R-NTK-04: leaks via search | Search sees only permitted scope | Search filtering, index policies | Search/metadata tests, config reviews | Detail API protected while search index is open |
| R-NTK-05: access lingers post-handoff | Access bound to current duty | Entitlement lifecycle, cache invalidation | Reassignment tests, audits, policy snapshots | Tokens/caches hold old rights |
| R-NTK-06: engineers read data via logs | Operational access leaks no out-of-duty PII | Redaction, log IAM, retention | Log samples, permission tests | Debug tracing contains raw payloads |
| R-NTK-07: vendor receives excess data | Purpose/contract-bound sharing | Data mappings, vendor access controls | Data-flow reviews, payload tests, contracts | Integration sends full customer object |
| R-NTK-08: emergency privileges abused | Emergency access scoped, bounded, post-reviewed | Time-bound grants, approvals, audits | Grant/revoke tests, sampling, incident records | “Break-glass” is an unbounded shared account |

Conclusions must rest on **collected evidence**, not planning columns. If a critical risk lacks evidence, state **uncertainty and the owner responsible for closing the gap**.

## 27. Case study: Need to know in a transaction support platform

### 27.1. Context

A hypothetical bank operates:

- **Transfer API** in Java/Spring Boot, transaction database, scheduler/broker, and workers.
- **Support Portal** used to handle transaction tickets.
- **Identity Provider** issuing employee and workload identities.
- **Customer/Case Database** storing profiles, linking cases to transactions and handlers.
- **Search Index**, export service, centralized logs, and analytics.
- **Payment Provider** as an external dependency.

The team must ensure customer support staff **view only data sufficient to support transactions**, without arbitrary access to all customers.

### 27.2. Assets and objectives

| Asset | Objective | Consequence if violated |
| --- | --- | --- |
| Customer profiles and contact data | Confidentiality, purpose-bound use | Personal data exposure, loss of trust |
| Transaction history | Confidentiality, integrity | Unauthorized access or financial behavior inference |
| Tickets and assignments | Authorization decision integrity | Mis-assignment or spoofed assignment to read data |
| Search index and exports | Limit copies/volume | Bulk data leakage |
| Logs, traces, and backups | Protect copied information | Operational data leaks |
| Credentials and service privileges | Least privilege | Bulk leakage if a service is compromised |
| Evidence, audits, and decisions | Integrity/auditability | Inability to prove who accessed what and why |

### 27.3. Case study policies

**P1 — Regular agents:** may view summaries and contact fields needed for actively assigned tickets matching tenant and permitted business type.

**P2 — Unassigned agents:** cannot view cases or sensitive metadata despite holding Support roles and valid tokens.

**P3 — Viewing detailed identity data:** requires specialized role/duty, conditions, and policy approval; ordinary Support roles do not hold it automatically.

**P4 — Exports:** separate privilege, strictly within approved business scope, audited, with retention and recipient limits.

**P5 — Technical monitoring:** engineers view redacted operational metadata; raw data access goes solely through proper workflows.

**P6 — Emergency:** incident/case-bound access with duration, scope, approvals, and post-review; no unlimited rights.

### 27.4. Cases that must be tested

1. Alice is assigned ticket T with customer C’s transaction and sees only the summary.
2. Bob is on the same team but unassigned to T; Bob is denied.
3. Alice directly queries C’s identity document URL; denied without duty/approval.
4. Alice uses search queries targeting another customer C; search discloses no unauthorized data.
5. Alice can view T yet cannot export all cases in the tenant.
6. Ticket T is closed or reassigned to Bob; Alice loses access per approved policy/expiry bounds.
7. An export job starts after assignment changes; it exports no out-of-scope data.
8. Support API returns a minimal DTO; browser receives no raw profile.
9. Error logs with malformed payloads print no unnecessary account numbers/PII.
10. Workers/service accounts cannot read customer data outside business duties.
11. Emergency grant expires; holder can no longer view data.
12. Permission-source failure cases follow designed safe behavior.

### 27.5. Hypothetical finding and response

Testing discovers `GET /support/search?q=...` checks role `SUPPORT_AGENT` without filtering by assignment. Valid agents can search and find IDs, names, and transactions of other customers.

**Analysis:**

- **Finding:** search endpoint exposes metadata outside need-to-know scope.
- **Risk:** large-scale data exposure or customer enumeration via valid/compromised employee accounts.
- **Missed objective:** only duty-relevant information is shown.
- **Root cause:** role-based authorization lacked row/relationship constraints.
- **Treatment:** add assignment/case-scoped search; minimize fields; verify caches and pagination.
- **Verification:** positive/negative tests across agents, tenants, owner changes, multiple pages, and secondary APIs.
- **Evidence:** new build results, policy/config/index mappings, safe response samples.
- **Decision:** risk owner assesses current risk and release gate within authority.

Never mark “remediated” immediately upon merging code. **Retesting must prove search truly returns no unauthorized data** on the target environment/version.

### 27.6. Post-release changes

Suppose product lets supervisors view team cases. This is not merely a UI change; you must:

- Define supervisory purpose and data fields supervisors need.
- Verify team relationships and regional/tenant scopes.
- Distinguish summary views from identity document views and exports.
- Add policies, negative tests, and audits.
- Assess impacts on search, caches, batch/reporting, and external systems.
- Update risk registers, threat models, and evidence for the new release.

Never turn the “Supervisor” role into a total need-to-know bypass just to ship fast.

## 28. Governance: owners, approvals, and reviews

Need to know is a **business policy enforced by technology**, requiring both data-accountable and system-accountable roles.

| Role | Primary responsibility |
| --- | --- |
| **Data Owner** | Defines info types, legitimate purposes, detail levels, and sharing conditions |
| **Business/Service Owner** | Describes duties, workflows, impacts, and exceptions |
| **Risk Owner** | Accountable for risk treatment/acceptance decisions within authority |
| **Security Architect** | Designs trust boundaries, policies, and anti-bypass measures |
| **IAM/Identity Team** | Supplies identities, roles, permissions, lifecycles, and trusted attribute sources |
| **Engineering** | Implements PEPs, resource-level policies, scoped queries, DTOs, and secondary-path checks |
| **Platform/SRE** | Manages service IAM, logs, backups, caches, export/storage, and configs |
| **AppSec/QA/Assessor** | Verifies via negative tests, evidence, limitations, and assurance conclusions |
| **Privacy/Compliance/Legal** | Clarifies data processing/sharing obligations where applicable |
| **Audit/Security Operations** | Reviews records, monitors anomalous access, and handles incidents |

### 28.1. Separating policy issuance from access requests

- **Data owners** define which data serves which duty.
- **System owners/engineering** translate rules into testable implementations.
- **Authorized approvers** review requests exceeding routine access.
- **Assessors** evaluate effectiveness and note limitations.
- **Risk owners/authorized authorities** decide treatment or residual risk acceptance.

Requesters must never self-approve scope expansion merely due to seniority.

## 29. Operating need to know under a continuous assurance model

A practical program embeds policy into the development lifecycle:

```mermaid
flowchart TD
    R["Risk / Data classification / Business task"] --> P["Need-to-know policy + owner"]
    P --> D["Design: actor, object, purpose, scope"]
    D --> I["Implementation: PEP + scoped data"]
    I --> T["Security tests + code/config review"]
    T --> E["Versioned evidence + assurance conclusion"]
    E --> G{"Meets criteria and sufficient evidence?"}
    G -- "No" --> F["Finding, remediation, retest or risk decision"]
    F --> T
    G -- "Passes in scope" --> O["Operate: monitor + access review"]
    O --> C{"Role, case, data flow, vendor change or finding?"}
    C -- "Yes" --> R
    C -- "No" --> O
```

### 29.1. In design and development

- Attach need-to-know requirements to user stories touching sensitive data.
- Review request/response data, roles, relationships, and enforcement points.
- Check API schemas, search/exports, and workload identities.
- Write security tests for users with identical roles yet different assignments.
- Check whether any new flow bypasses policies or leaks data into logs/caches.

### 29.2. In release

- Confirm build, endpoint, policy, data schema, and configuration scopes.
- Run negative tests, field-level checks, and revoke/reassignment tests.
- Identify evidence gaps and above-threshold risks.
- Ensure go/no-go or exception decisions are made by authorized owners.

### 29.3. In operations

- Monitor anomalous queries, large exports, break-glass, and entitlement drift.
- Review permissions by duties, cases, teams, projects, and services.
- Address findings, policy changes, or data sensitivity updates.
- Refresh evidence when code, data flows, IAM, analytics systems, or vendors change.

A dashboard reading “100% employees have valid roles” does not prove need to know if **relationship/purpose checks** remain unassessed.

## 30. Measuring effectiveness and metric limitations

You can track:

| Metric | Usefulness | Caveat |
| --- | --- | --- |
| % of sensitive APIs with row/field-level authz review | Design coverage | API inventory may omit secondary paths |
| Count of negative tests by role × assignment × tenant × action | Verification coverage | Duplicate scenarios do not equal full coverage |
| Privileges no longer tied to active duties | Detects privilege creep | Task/assignment sources may lag or err |
| Time to revoke after duty ends | Access lifecycle control | Must include tokens, caches, exports, and copies |
| Export counts and abnormal export volume | Identifies exfiltration risk | High volume can be valid; context needed |
| Break-glass uses with valid justification and post-review | Exception governance | Having a justification does not mean it was valid |
| % of evidence valid for current release | Assurance quality | Fresh evidence can still test the wrong condition |
| Access-denied events with proper context | Monitors policy enforcement | Spikes may stem from attacks or policy edits |
| Unretested/overdue findings | Prioritizes remediation | Closing tickets does not mean risk dropped |

**Never turn “deny counts” into the sole KPI.** A system rejecting everyone yields many blocks yet fails business operations. Need to know must **protect out-of-duty data while enabling valid duties**.

## 31. Common mistakes

| Mistake | Why dangerous | Improvement |
| --- | --- | --- |
| “Anyone with Support role views all customers” | Role proves no case-level need | Check assignments, purpose, and object scope |
| Hiding info only on the frontend | Data remains in responses | DTO/projections and backend enforcement |
| Protecting only the detail API | Search, autocomplete, and exports still leak | Review all data flows/entry points |
| Trusting `purpose` from requests | Users self-declare valid purposes | Bind purpose to verified workflows/tickets |
| Using client-sent tenant IDs | Enables crossing tenant boundaries | Take tenant/context from identity and authoritative sources |
| Treating high clearance as reading everything | Lacks need-to-know conditions | Combine classification with relationships/duties |
| Letting service accounts read all data | Confused deputy and large blast radius | Workload IAM least privilege, delegated scope |
| Exports reusing view rights | Enables large-scale sensitive copies | Separate export rights and distribution controls |
| Skipping re-evaluation after reassignment | Prior assignee retains access | Revocation/cache invalidation and tests |
| Letting logs retain raw PII | Bypasses entire app policy | Redaction, access policies, and log checks |
| “Break-glass” without expiry or review | Becomes a privileged backdoor | Time-bound access, approvals, audit/post-review |
| Ignoring permissions on backups/replicas | Copies accessed outside main policy | Data-flow mapping and dedicated copy rights |
| Testing only unauthenticated requests | Tests authentication, not need to know | Test two validly authenticated users with different relationships |
| Using HTTP `403` as sole evidence | May deny for unrelated reasons | Verify exact reason and zero data/side-effect leaks |
| Omitting versions/configs on tests | Old tests extrapolated to new production | Versioned evidence and environment checks |
| Marking “fixed” upon code merge | Bugs may persist post-deploy | Retest, verify runtime/config, and review risk |
| Not scoping data-admin privileges | DBAs/SREs may access outside duties | Separate ops rights from data-read where appropriate |
| Writing “need to know satisfied” from a policy PDF | Unclear if runtime controls work | Design/operating effectiveness assessment |

## 32. Need-to-know inspection checklist

- [ ] Are assets, data, sensitivity levels, and owners identified?
- [ ] Are **permitted duties/purposes** documented per information type?
- [ ] Are subject, action, object, relationship, scope, and decision conditions defined?
- [ ] Are roles and clearances distinguished from **specific need to know**?
- [ ] Are client-asserted roles/tenants/purposes/assignments untrusted?
- [ ] Do enforcement points reside on the backend or trusted boundaries before disclosure?
- [ ] Are object-, row-, and field-level checks verified per business rules?
- [ ] Do responses return only permitted fields, never serializing full entities?
- [ ] Do search, pagination, bulk/GraphQL, autocomplete, export, and downloads obey policy?
- [ ] Are caches, logs, traces, search indices, analytics, backups, and replicas examined?
- [ ] Are workers/service accounts prevented from holding or leaking out-of-duty data?
- [ ] Is access re-evaluated upon case/role/tenant/purpose changes or expiration?
- [ ] Does break-glass have appropriate criteria, expiry, audit, approval, and post-review?
- [ ] Do positive/negative tests use two subjects **both validly authenticated** with different needs?
- [ ] Are field-level exposures, metadata leaks, and post-denial side effects tested?
- [ ] Does evidence record builds/configs, environments, policy revisions, test data/roles, and limits?
- [ ] Do findings and evidence gaps have owners, deadlines, retests, and residual risk?
- [ ] Do review triggers fire when systems add data flows, vendors, or workflows?
- [ ] Do assurance conclusions stay strictly within verified scope?

Checklists assist design and assessment; they **do not replace** specific system policies, data obligations, and security reviews.

## 33. Applied exercises

**Exercise 1 — Distinguishing principles.** An employee holds the Support role, is signed in, and holds Confidential clearance. They request full identity data for an arbitrary customer. Distinguish authentication, authorization, least privilege, clearance, and need to know in this scenario.

**Exercise 2 — Building policy.** For a payment support case, write rules for `VIEW_SUMMARY`, `VIEW_CONTACT`, `VIEW_IDENTITY_DOCUMENT`, and `EXPORT` by actor, assignment, tenant, purpose, state, approval, and field limits.

**Exercise 3 — Designing tests.** Alice and Bob both hold the Support role. Ticket T is assigned to Alice. Design at least eight positive/negative cases covering details, search, export, reassignment, and sensitive fields.

**Exercise 4 — Excessive data.** The backend returns a full entity while the UI shows three fields. Describe leak paths, design a DTO/projection, and write a test verifying responses exclude unneeded data.

**Exercise 5 — Async export.** Alice queues an export job while assigned a ticket, yet the job runs after reassignment to Bob. Define policies for validity windows, worker rights, exported data, and required evidence.

**Exercise 6 — Cached authorization.** The system caches responses by `caseId` without authorization scope. Design a test demonstrating cross-user disclosure risk and propose caching/invalidation fixes.

**Exercise 7 — Confused deputy.** A worker can read all customers; a low-privilege agent sends a message requesting export of an unrelated customer. Design identity/purpose sourcing, authorization, and audits to prevent abuse.

**Exercise 8 — Break-glass.** During an outage, an SRE must read a dataset to recover. Propose criteria, scope, expiry, approval, monitoring, revocation, and post-review; contrast with standing admin privileges.

**Exercise 9 — Supervisor expansion.** The organization allows team leads to view members’ cases. Write policies avoiding org-wide access, add requirements, and assess which data flows must update.

**Exercise 10 — Audit and assurance.** A report states “All support access is need-to-know” while evidence contains only an IAM role list. Explain why this conclusion fails and design an evidence plan with scope, versions, tests, access reviews, and findings.

**Exercise 11 — Data lifecycle.** The transaction service copies subsets to a search index, data warehouse, vendor analytics, and backups. Draw a DFD and build a matrix showing who needs what info, when, and how copies are deleted or protected.

**Exercise 12 — Release decision.** Twenty tests pass except an authorized agent viewing unassigned cases via search. Write an assurance statement, risk level to assess, treatment, and retest criteria prior to release approval.

## 34. Conclusion

**Need to know** restricts access to **information genuinely needed for an authorized duty** within a specific scope, purpose, and timeframe. It complements least privilege, authentication, authorization, and data minimization without replacing them. Holding the right role, clearance, or network connection **is insufficient** to prove need for a specific record or field.

In **SECURITY_SECURITY_ASSURANCE**, this principle becomes an assessable control when linking **assets and data → legitimate duties → authorization policies → object/field enforcement → testing and audit → versioned evidence → residual risk and decisions**. If search, export, worker, cache, log, or backup paths still leak out-of-scope data, the system fails desired outcomes even when the main UI hides things properly. **Credible assurance conclusions must prove that people on duty get the right info, those without need are blocked, and access is revisited as work or systems change.**
