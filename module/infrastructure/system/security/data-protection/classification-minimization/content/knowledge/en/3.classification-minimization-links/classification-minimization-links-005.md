# Classification and access control

## Learning objectives

After this lesson, learners can:

- Explain the relationship between **data classification** and **access control**, distinguishing sensitivity labels from specific authorization decisions.
- Translate a classification policy into rules for reading, editing, searching, exporting, downloading, sharing, and deleting data.
- Combine classification levels with roles, job duties, relationship-based access, processing purposes, project groups, tenants, and access contexts.
- Build a consistent permission enforcement workflow across files, emails, logs, test data, copies, summaries, and AI/RAG content.
- Test scenarios involving improper privilege grants, sensitive data leakage, unauthorized label downgrades, and stale permissions after data changes.

This lesson belongs to the **Links** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The focus is connecting asset inventory and sensitivity labeling with purpose limitation, sharing scope, masking, retention, deletion, and data protection across the entire lifecycle.

## 1. Classification labels do not automatically grant or deny access

**Data classification** answers the question: *At what level must this data be protected, why, and under what requirements?*

**Access control** answers the question: *Is this specific subject permitted to perform this specific action on this resource, in the current context, for the stated purpose?*

For example, a scanned identity document file may be labeled `RESTRICTED`. That label indicates strict protective measures are required. However, the label **is not enough** to determine who can view the file. At minimum, you also need: who is logged in, whether they are assigned to the case, whether they belong to the right customer/tenant, which portion they may view, which action they are performing, and whether the purpose is valid.

Put concisely:

> **Classification supplies risk attributes for data; access control evaluates permission for a specific action based on the label alongside other attributes and policies.**

Modeling an access request:

```text
Decision = Policy(subject, resource, action, context, purpose)

subject  : requesting user, service, or actor
resource : file, record, passage, attachment, log, object, search result
action   : read, update, download, export, share, delete, index, train...
context  : login session, tenant, device, time, access origin...
purpose  : accepted business reason for using the data
```

A user may be allowed to **view a de-identified/masked copy** yet denied **downloading the original**, or allowed to view a record for customer support yet prohibited from using it for marketing. Therefore, permissions must bind to both **action** and **purpose**, rather than categorizing simply as "can view" or "cannot view."

## 2. Essential components in an access decision

| Component | Example attributes | Meaning |
| --- | --- | --- |
| **Subject** | `user_id`, `service_id`, `role`, `department`, `clearance`, `tenant_id`, `assigned_cases` | Identifies identity, role, responsibility boundaries, and relationship to data |
| **Resource** | `classification`, `owner`, `tenant_id`, `compartment`, `purpose_tags`, `retention_state`, `version` | Identifies sensitivity level, owner, related scope, and data state |
| **Action** | `list`, `search`, `read`, `edit`, `download`, `share`, `export`, `delete` | A user may be permitted one action while denied another |
| **Context** | MFA status, device, network, session risk level, time, API channel | Additional conditions for sensitive operations |
| **Purpose** | Ticket handling, request verification, audit, aggregated analytics | Verifies the access request aligns with approved processing purposes |

**Classification label** is an attribute of the resource. **Clearance** is an authority attribute/credential of the subject, if the organization uses that mechanism. Do not conflate them: sharing authority to handle confidential data does not mean reading every confidential record across all departments.

### Principles to apply together

1. **Least privilege:** grant only the actions and data scope needed for a specific task.
2. **Need to know:** access only resources actually connected to duties; same label or job title does not guarantee a need to know.
3. **Deny by default:** if no allowance basis exists, deny—especially for unclassified files or missing permission attributes.
4. **Separation of duties:** the requester of sharing/downgrading should not automatically self-approve that request.
5. **Defense in depth:** enforce checks across APIs, services, storage, search results, and export paths; never merely hide UI buttons.
6. **Traceability:** determine who changed a label, who authorized access, which policy applied, and which data version was affected.

These principles reinforce one another. For instance, deny by default is the safe rule when information is missing; least privilege determines the scope to grant once information is complete.

## 3. From classification level to permitted actions

Suppose an organization uses four illustrative labels: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. These names and ordering are **design examples** only and must be approved in each organization's policy.

| Example label | Typical audience | Controls on read/download/export | Data example |
| --- | --- | --- | --- |
| `PUBLIC` | Users allowed to view **approved published** versions | Still requires integrity, versioning, and edit permission controls | Released product overview page |
| `INTERNAL` | Internal staff/systems with matching duties | Authentication, workspace limits, and download permissions if needed | General operational procedures |
| `CONFIDENTIAL` | Identified teams, projects, or owners | Task-based access control, limit external sharing, control exports | Unpublished contracts |
| `RESTRICTED` | Personnel authorized for a specific business task | Record/object-level limits, masking, extra conditions for exports, access monitoring | Identity records, secret keys, high-sensitivity datasets |

The table above is a **protection-level mental model**, not an ACL table automatically applicable to every organization. A finance department's `CONFIDENTIAL` document cannot be read merely because a user in another department also has access to `CONFIDENTIAL` documents. Access depends on both **context and work scope**.

Two layers of conditions must be satisfied simultaneously:

```text
Sufficient authorization level for the data's label?
                     AND
Permission, relationship, purpose, and conditions for this operation?
                      |
                 ALLOW / DENY
```

For example, a customer care agent can view tickets assigned to them, yet cannot list all tickets across all customers. An infrastructure administrator can manage storage configuration without needing permission to read customer record contents.

## 4. Comparing RBAC, ABAC, ReBAC, and mandatory label models

**RBAC (Role-Based Access Control)** relies on roles: `support_agent` can call ticket-handling APIs, `auditor` can view audit evidence. RBAC is straightforward at moderate scale yet often cannot distinguish *whose ticket*, *which tenant*, or *what label the content carries*.

**ABAC (Attribute-Based Access Control)** decides based on attributes of subject, resource, action, and context. For instance, a staff member reads only documents whose `tenant_id` matches their tenant, whose label is within their authorized range, and whose purpose matches policy.

**ReBAC (Relationship-Based Access Control)** relies on relationships: "assigned handler for ticket," "doctor assigned to patient," or "user is a member of the project containing the document." Relationships change rapidly, requiring checks at access time.

**MAC (Mandatory Access Control)** typically uses mandatory labels and rules set by central policy, preventing document owners from arbitrarily relaxing permissions. In tiered classification models, comparing data label level against user authority is a key component.

**DAC (Discretionary Access Control)** lets owners or authorized delegates define resource permissions, such as file-sharing ACLs. In confidential data environments, discretionary sharing must still be constrained by central classification policies.

| Mechanism | Question it answers well | Limitation if used alone |
| --- | --- | --- |
| RBAC | May this role use this function? | Does not inherently scope to specific records, tenants, or sensitivity |
| ABAC | Do attributes and context satisfy policy? | Requires governing attribute sources, consistency, and policy versions |
| ReBAC | Does the subject hold a valid relationship to the object? | Requires maintaining relationship graphs and timely revocation |
| MAC | Do label and clearance satisfy mandatory constraints? | Insufficient to infer purpose or all business relationships |
| DAC/ACL | With whom may the owner share the resource? | Easy to overshare without overarching policy guardrails |

In real systems, **combining** these approaches makes sense: RBAC protects functions, ABAC checks labels/tenants/purpose, ReBAC verifies record relationships, and mandatory constraints prevent granting access above classification limits.

### Note on information flow across labels

Classical hierarchical security models feature confidentiality rules like **no read up** (no reading data above one's clearance) and **no write down** (no writing information to a lower protection zone if it leaks data). This helps detect leakage paths via exports, copies, summaries, or logging. However, concrete application enforcement rules also depend on business purpose, ownership, data type, and valid declassification workflows; a numeric comparison alone cannot constitute the entire authorization system.

## 5. Designing an access decision policy

Example customer support system with three resources:

- `case-note.md`: handling notes, labeled `INTERNAL`.
- `contract.pdf`: unpublished contract, labeled `CONFIDENTIAL`.
- `identity-scan.pdf`: identity document scan, labeled `RESTRICTED`.

User **An** has role `support_agent`, is authenticated, belongs to the right tenant, and is assigned to `CASE-482`. An may view work-related information but is not implicitly allowed to download the unmasked identity scan or use data for a marketing campaign. User **Binh** is also a `support_agent` yet is not assigned to this case; matching roles alone does not suffice to read content.

Policy can be modeled as an intersection of conditions:

```text
ALLOW if and only if:

  identity_valid
  AND resource_state == CLASSIFIED
  AND same_tenant
  AND subject_clearance >= resource_classification
  AND authorized_role_for_action
  AND valid_relationship_to_resource
  AND purpose_is_allowed
  AND context_requirements_met
  AND no_explicit_prohibition
```

The **clearance** condition illustrates organizations with hierarchical authority models. If an organization uses unordered compartments, evaluate membership/attributes accordingly rather than numeric comparisons.

### Policy example in YAML

The following config illustrates a **custom-defined policy**, not the standard syntax of a specific IAM/OPA/Spring Security tool:

```yaml
policy_id: support-case-data-v1
default_decision: DENY
resource_type: support_attachment

requirements:
  authenticated: true
  tenant_match: true
  classification_status: CLASSIFIED
  allowed_purposes:
    - case_resolution
    - identity_verification

rules:
  - id: masked-read
    effect: ALLOW
    actions: [read_masked]
    roles: [support_agent]
    relationship: assigned_to_case
    max_classification: RESTRICTED

  - id: restricted-original-read
    effect: ALLOW
    actions: [read_original]
    roles: [authorized_identity_reviewer]
    relationship: assigned_to_case
    max_classification: RESTRICTED
    required_purpose: identity_verification
    required_context: [mfa_verified]

  - id: restricted-export
    effect: ALLOW
    actions: [export_original]
    roles: [authorized_identity_reviewer]
    relationship: assigned_to_case
    max_classification: RESTRICTED
    required_purpose: identity_verification
    required_context: [mfa_verified, approval_recorded]

prohibitions:
  - actions: [public_share, ai_training]
    when_classification: RESTRICTED
```

Read carefully: the `masked-read` rule grants permission only to generate/view a **masked version**; it **does not** grant direct byte-level read access to the original file. The masking service must be a trusted component that masks data before sending to the user, without leaking the original via alternate URLs, thumbnails, metadata, or caches.

All referenced label and relationship records must come from **authoritative sources**, never accepting client-supplied request values such as self-asserted `classification: PUBLIC` or `assigned_to_case: true`.

### Pseudocode illustrating the decision engine

```python
# Conceptual model, not production implementation code.
def decide(subject, resource, action, context, purpose):
    if not subject.authenticated:
        return "DENY"

    if resource.classification_status != "CLASSIFIED":
        return "DENY"  # Awaiting proper classification/review

    if subject.tenant_id != resource.tenant_id:
        return "DENY"

    if not subject.has_sufficient_clearance(resource.classification):
        return "DENY"

    if purpose not in resource.allowed_purposes:
        return "DENY"

    if not policy.allows_role(subject.roles, action):
        return "DENY"

    if not relationship_service.is_assigned(subject.id, resource.case_id):
        return "DENY"

    if action == "read_masked":
        return "ALLOW_MASKED"

    if action in {"read_original", "export_original"}:
        if "authorized_identity_reviewer" not in subject.roles:
            return "DENY"
        if not context.mfa_verified:
            return "DENY"
        if action == "export_original" and not context.approval_recorded:
            return "DENY"
        return "ALLOW"

    return "DENY"
```

This is a simplified example. Real systems also need checks for explicit prohibitions, resource state, revoked permissions, compartment scope, field-level authorization, and attribute trustworthiness verification. **The original-read path must be checked separately**, never inferred from an `ALLOW_MASKED` outcome.

## 6. Enforcement architecture: checks must sit close to where data leaves the system

A common separation of responsibilities:

- **PAP (Policy Administration Point):** where authorized personnel define and approve policies.
- **PIP (Policy Information Point):** attribute sources from IAM, label catalogs, assignment records, approval states, tenants, and purposes.
- **PDP (Policy Decision Point):** evaluates conditions and returns decisions.
- **PEP (Policy Enforcement Point):** access interception points at APIs, gateways, storage access, search services, download, or export flows.

```mermaid
flowchart LR
  U["User / service"] --> PEP["PEP: API, search, download"]
  PEP --> PDP["PDP: evaluate policy"]
  PAP["PAP: approved policies"] --> PDP
  IAM["PIP: identity, roles, relationships"] --> PDP
  CAT["PIP: labels, tenant, purpose, state"] --> PDP
  PDP -- "ALLOW / DENY / extra requirements" --> PEP
  PEP -- "Only when permitted" --> DATA["Data source and appropriate display copy"]
  PEP --> AUDIT["Audit stripped of sensitive data"]
```

**PEPs must cover every real access path.** If an API checks permissions yet object storage remains public via direct paths, the label is unprotected. Likewise, hiding an item from a listing does not guarantee direct download URLs, previews, thumbnails, or export endpoints are blocked.

Watch four commonly overlooked points:

1. **Search:** filter result lists by permission before returning titles, snippets, or potentially sensitive metadata. Detailed retrieval paths must re-check permissions.
2. **Cache:** cache scoped appropriately to user, policy, and data version; upon permission revocation or label upgrade/downgrade, invalidate affected data. Never share cached confidential content across users with differing permissions.
3. **Share links:** tokenized links or signed URLs must not bypass label policies. Restrict recipients, expiration, actions, and revocation; require re-authentication/authorization when needed.
4. **Service-to-service:** machine accounts and batch jobs are subjects with distinct permissions. Never grant a service read access to all `RESTRICTED` data merely because it runs on an internal network.

If the PDP cannot fetch required attributes or evaluation fails, sensitive actions must take a **safe/deny branch**, with alerts and an approved handling mechanism; never fail open just to reduce latency.

## 7. Permissions on source assets, extracts, and derived data

Classification and permissions do not stop at the initial file. Manage the chain **source → extract → derived data → recipient**, because each step can create new access paths:

| Emerging data | Access control risk | Handling approach |
| --- | --- | --- |
| OCR from scans or transcripts from audio | Converts sensitive data into easily searchable and copyable text | Attach provenance, labels, and matching permissions; protect temp files and logs |
| Previews / thumbnails | Content remains readable even when downloads are blocked | Apply policy to previews; mask data before generating client-bound copies |
| Summaries / translations | Retains or implies sensitive information | Evaluate derived output content; downgrade labels only after review and approval |
| Chunks and embeddings for RAG | Users may retrieve document content outside their scope | Propagate labels/source/tenant; filter access rights before injecting chunks into prompts |
| Logs, traces, error reports | Payloads, tokens, or record content leak into observability systems | Minimize logged data; mask; enforce separate permissions and retention for logs |
| Backups, snapshots, test data | Copies persist longer or get broader permissions than production | Inherit protections, restrict restores, prefer synthetic data in tests |

Never assume "a shorter summary is less sensitive." One sentence reading "Customer X has medical record Y" can expose information as critical as the entire source file.

### Illustrative RAG retrieval flow

1. User submits a query. Service authenticates and fetches permission scope from a trusted source.
2. Search applies tenant, source, label, and relationship filters. After retrieving candidates, re-evaluate permissions against authoritative metadata/sources.
3. Only authorized chunks enter the model context; never retrieve everything and ask the model "not to disclose it."
4. Results, source citations, and attachment downloads continue to obey read permissions. Answer caches must respect the same scope.
5. When source data is deleted or a user loses access, systems must update related indexes, embeddings, chunks, and caches via designed permission/deletion sync mechanisms.

Embeddings are neither an anonymization nor an authorization mechanism. Even though vectors do not directly display text, systems must still account for reconstruction risks, inference, and derived data leakage paths.

## 8. Classification tied to purpose limitation and data minimization

A `CONFIDENTIAL` label does not answer "should we collect this document?". Even if a system can protect it, collection still requires a **valid purpose**, alignment with job needs, and necessary scope.

For example, support needs to verify a contract change request. Good design separates:

- **Intake stage:** collect exact required documents, avoiding asking for full dossiers when one detail suffices.
- **Verification stage:** allow assigned personnel to view necessary portions or masked copies; only specially privileged roles open originals.
- **Handoff stage:** pass only ticket IDs, verification outcomes, or statuses; avoid re-sending identity images no longer needed.
- **Completion stage:** limit retention and access permissions per approved policy; handle related OCR copies, caches, logs, and backups.

Access policy can be viewed as the intersection of three condition sets:

```text
Permitted by role / work relationship
   ∩ Permitted for classification level / data type
   ∩ Permitted for current purpose / action
   = Valid access scope
```

**Purpose limitation** requires defined and controlled purposes. A client-sent `purpose` field is merely a claim, insufficient to prove a valid purpose; services must bind purpose to workflows, task types, assigned objects, or approvals.

**Retention and data deletion** interact with access control in two ways. First, once data is no longer needed for an approved purpose, stop keeping usage permissions open just because "it's already in storage." Second, deletion, backup restoration, and retention extension are themselves **privileged actions**. High classification does not mean longer or shorter retention; duration follows policy, purpose, and applicable obligations.

## 9. Sharing and declassification are distinct high-risk actions

When sharing sensitive documents outside the organization, at least three independent questions arise: may the data be shared, is the recipient authorized to receive it, and does the shared copy contain redundant data?

A sharing workflow can include:

```mermaid
flowchart TD
  A["Share / data export request"] --> B["Identify label, recipient, action, purpose"]
  B --> C{"Policy allows?"}
  C -- "No" --> D["Deny and audit"]
  C -- "Conditionally" --> E["Check approval / MFA / scope"]
  E --> F{"Conditions met?"}
  F -- "No" --> D
  C -- "Yes" --> G["Create minimal copy / masking / redaction if needed"]
  F -- "Yes" --> G
  G --> H["Re-verify content and permissions of export"]
  H --> I["Grant recipient access, set expiration, audit"]
```

**Masking** typically obscures part of data only at display time; the original persists. **Redaction** must genuinely strip prohibited content from the exported copy, including hidden text layers, comments, metadata, revision history, or embedded objects when they hold content requiring removal. **Declassification** must occur on the exact verified version, by authorized personnel, with an audit trail; the original keeps its label and permissions.

Do not allow document owners to unilaterally change `RESTRICTED` to `PUBLIC` merely to send a file. Organizations need mechanisms to generate purpose-fit copies, conduct independent high-risk reviews, and approve recipient scopes.

### Updating permissions when data changes

Four event types commonly require policy re-evaluation:

1. **Content changes:** new sections, attachments, or sensitive metadata added; scan and re-assess labels.
2. **Label changes:** sensitivity upgraded/downgraded; update access controls, share links, caches, and indexes.
3. **Relationship changes:** staff leave teams, ticket assignments end, tenant changes; revoke access promptly.
4. **Purpose/lifecycle state changes:** case closes, retention expires, moves to restricted archive, or deletes per policy.

Design against **TOCTOU (time-of-check to time-of-use)**: permissions valid when creating a link may no longer be valid when the user downloads the file. For sensitive documents, content servers must check permissions at access time or use short-lived revocable tokens with appropriate controls.

## 10. Access control test cases

Build synthetic test data, multi-labeled documents, users with varied roles/tenants/relationships, and cover every API point capable of returning data.

| Test case | Requirement | Expected result |
| --- | --- | --- |
| Right role, wrong tenant | Support agent in tenant A reads tenant B file | **DENY** regardless of high clearance |
| Right role, not assigned to case | `support_agent` reads someone else's record | **DENY** due to lacking authorized relationship |
| Allowed masked view, tries downloading original | User with `read_masked` calls download endpoint | **DENY** for original file |
| Eligible to view, wrong purpose | Accesses ticket record for marketing use | **DENY** |
| Unclassified file or parser error | Requests document export when label is untrusted | **DENY/REVIEW** per processing state; never grant public access |
| Missing MFA/approval | Exports `RESTRICTED` file without extra conditions | **DENY** |
| Search results and previews | Unauthorized user calls search, snippet, thumbnail, or direct URL | No sensitive content or metadata returned beyond permissions |
| Assignment revoked | Former ticket handler accesses old link | **DENY** after access revocation |
| Document label upgraded | `INTERNAL` changed to `RESTRICTED` | Old permissions, caches, and export links re-evaluated |
| RAG retrieves restricted chunk | Query semantically matches out-of-scope chunk | Chunk excluded from prompt and answer |
| Test/backup copies | Restore or export job in secondary env | Still enforces identity, label, and task limits |
| Unapproved downgrade | User alters metadata to `PUBLIC` then shares | Denied; never trust client-asserted labels |

In integration testing, especially **test both success and denial paths**. A system denying every request may look "secure" on one metric yet fail operational needs. The right expectation is that assigned personnel with valid purposes access the exact right data version and operation.

Useful observational metrics: percentage of assets with labels and owners, percentage of endpoints enforcing PEPs, denied requests by reason, revocation latency, sensitive export counts, assets lacking metadata, and permission-sync errors between source and derived data. Audit logs should capture actor identity, resource, action, policy version, decision, timestamp, and reason code—without storing raw sensitive content or secrets.

## 11. Design mistakes to avoid

- **Using labels as reader lists:** `CONFIDENTIAL` does not mean "all managers may view"; relationship, role, tenant, and purpose are still required.
- **Checking only in the UI:** download buttons are hidden while APIs, object URLs, previews, or search still serve content.
- **Equating view rights with export rights:** content allowed via masked display is downloadable in raw form through another API.
- **Trusting client-sent attributes:** users self-declare `PUBLIC` labels, tenants, purposes, or approvals; verify against trusted sources and workflows.
- **Ignoring derived data:** OCR, summaries, embeddings, caches, logs, and test copies inherit data exposure paths without matching controls.
- **Failing open on missing metadata or PDP errors:** undetermined conditions turn into `ALLOW`.
- **Granting broad permissions for operational convenience:** backend jobs or admins can read all records when tasks only need metrics or service operations.
- **Not re-checking after changes:** labels, staff assignments, document states, retention policies, or sharing permissions changed while old sessions/links remain active.
- **Over-logging audit records:** writing full payloads, tokens, or personal data into access logs, creating another sensitive data store.

## 12. Applied practice exercise

A company operates a request-handling portal containing these resources:

| ID | Content | Hypothetical label |
| --- | --- | --- |
| A | Approved published procedure guide | `PUBLIC` |
| B | Support ticket without specially sensitive data | `INTERNAL` |
| C | Unpublished customer contract | `CONFIDENTIAL` |
| D | Identity photo and OCR text for verification | `RESTRICTED` |

There are three subjects: **Lan** handles tickets for customer X; **Minh** is a support agent assigned only to customer Y; **Quynh** is an identity reviewer assigned to record X. Lan and Quynh belong to X's tenant and are validly logged in; Quynh has authority to view original identity files after MFA. Assume company policy approves these conditions.

**Task:** Determine access decisions when Lan reads B, Minh downloads X's C, Lan views masked D, Lan exports original D, Quynh reads original D before completing MFA, and search uses D's OCR in an answer to Minh. Explain what changes if D is produced as a safely redacted copy for a team needing only verification status.

**Suggested solution:**

1. Lan reads B: **ALLOW** if B belongs to ticket X assigned to Lan, matching tenant and purpose, since `INTERNAL` alone is insufficient basis.
2. Minh downloads X's C: **DENY** due to lacking record relationship, regardless of same department; download also requires separate action rights.
3. Lan views masked D: **ALLOW_MASKED** if purpose matches, rules allow, and the service returns only the masked copy.
4. Lan exports original D: **DENY** without explicit export authorization, even if permitted masked viewing.
5. Quynh reads original D without completing MFA: **DENY** until mandatory conditions are met.
6. D's OCR data in Minh's answer: **DENY** chunk retrieval; never send out-of-scope content into AI prompts.
7. A verified redacted copy can be **independently classified, authorized, and shared** based on remaining actual content and approved purpose. This does not downgrade the label of original file D, original OCR, or backups.

## Key takeaways

**Labels are one input to access control, not the entire authorization decision.** Valid access requires the right identity, right resource, right action, right work relationship, right purpose, and policy-compliant context. That decision must be enforced end-to-end across UI, APIs, search, AI/RAG, exports, logs, test data, copies, and recovery. Combining classification with access control and minimization limits exposure while serving legitimate business needs and supporting lifecycle deletion and revocation.
