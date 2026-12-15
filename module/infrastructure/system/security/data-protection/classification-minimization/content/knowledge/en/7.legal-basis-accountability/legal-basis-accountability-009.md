# Security owner review: accountable security review for data

A system may already have sensitive data labels, declared collection purposes, and deletion policies, yet if nobody verifies that **these rules are actually enforced**, policy documents may not reflect real risk. For instance, an account service only needs email for notifications, yet logs still record request bodies, the analytics warehouse keeps raw emails, and data copies sit in test environments lacking access restrictions. A **security owner** review is a control checkpoint that catches such gaps before and after systems enter operation.

This lesson belongs to the **Legal Basis and Accountability** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module scope covers designing data classification and minimization policies from inventory, sensitivity labeling, purpose definition, and sharing scope to masking, collection restriction, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle.

After this lesson, learners can explain the goal and boundaries of security owner review; compile a checklist of evidence to inspect; distinguish responsibilities among security, data owners, and legal-basis approvers; assess residual risk and record decisions and exceptions; establish pre-release checkpoints; and know when to re-review as data or systems change.

## 1. What is a security owner review?

A **security owner review** is a review led by a designated accountable person to determine whether a data flow or data asset adequately identifies and addresses **information security risks**, protection requirements, and relevant policies. The reviewer must examine **execution evidence**, identify gaps, impose conditions, and record a traceable decision.

In an organization, the *security owner* may be a product security lead, security architect, security team manager, or a delegated role. Job titles vary across organizations; what matters is that **authority, scope of responsibility, power to require fixes, and escalation paths** are clear.

A solid review answers:

1. **What is under review?** An asset, API, pipeline, export, copy, recipient, policy change, or new system?
2. **Which data and purposes are involved?** How is it classified, are sensitive fields present, and is there an approved purpose?
3. **Where are the risks?** Over-collection, label loss, log leaks, overly broad sharing, excessive retention, unverified deletion?
4. **Which protective controls are active?** Authorization, encryption, masking, flow limits, safe logging, retention, deletion?
5. **How was it verified?** Configs, test results, data map evidence, queries, sanitized logs, or operational workflows?
6. **What are the outcome and duties?** Approved within what scope, what must be fixed, who fixes it, and when is it re-checked?

Security owner review is a **decision-making and verification mechanism**. Having an approval signature alone does not prove data is safe.

### 1.1. Where review sits in data governance

```mermaid
flowchart TD
    A["Request to collect / process / share data"] --> B["Data owner defines need and scope"]
    B --> C["Privacy / legal checks applicable conditions"]
    C --> D["Engineering designs controls"]
    D --> E["Security owner reviews risks and evidence"]
    E --> F{"Meets security requirements?"}
    F -- "Yes" --> G["Record scoped approval, deploy"]
    F -- "Needs fixes" --> H["Remediate / re-test"]
    H --> E
    F -- "Unacceptable risk" --> I["Halt or escalate"]
    G --> J["Monitor, re-review on change"]
```

This diagram illustrates one viable organizational model, not a universal mandatory sequence. Roles may participate in parallel. One person may hold multiple hats, yet conflicts of interest must be controlled—especially when the change author also wants to self-accept residual risk.

## 2. Distinguishing the security owner from other roles

The security owner does not implicitly hold authority to decide that every form of data processing is lawful. Separate **decisions on purpose and legal basis**, **decisions on security risk**, and **authority to accept residual business risk**.

| Role | Typical responsibilities | Do not decide outside delegated authority |
|---|---|---|
| **Business/data owner** | Defines business purpose, needed dataset, recipients, and retention per workflow | Self-declare technical controls work without evidence |
| **Privacy/legal or processing-condition lead** | Assesses basis, notices, data rights, and applicable obligations | Substitute processing-condition sign-off for security testing |
| **Security owner** | Reviews classification, data paths, access controls, leaks, masking, logs, copies, deletion, and residual risk | Invent a legal basis or expand business purposes |
| **Engineering/technical owner** | Designs, implements, tests, and operates controls | Self-declare all policy exceptions approved |
| **Data steward / catalog owner** | Maintains metadata, lineage, labels, and inventory state | Override owners to alter purposes without authority |
| **Risk owner / delegated risk acceptor** | Decides whether to accept residual risk within allowed thresholds and duration | Accept exceptions for non-waivable obligations |

**Example:** the data owner proposes keeping support ticket content for 45 days to handle complaints; the processing-condition lead confirms applicable requirements; the security owner checks ticket view permissions, attachment encryption, logs, backups, and deletion jobs. If residual risk exceeds the security owner's threshold, escalate to the authorized decision-maker rather than simply flipping status to `approved`.

### 2.1. Illustrative RACI

In the table below, **R** is Responsible (executes), **A** is Accountable (ultimately answerable for that specific decision), **C** is Consulted, and **I** is Informed. This is a template to adapt to organizational structure.

| Activity | Data owner | Security owner | Privacy/legal | Engineering |
|---|---|---|---|---|
| Define purpose and minimum data | A/R | C | C | C |
| Confirm applicable processing conditions | C | C | A/R | I |
| Classify and describe asset | A | C | C | R |
| Design technical controls | C | A/C | C | R |
| Test masking, permissions, and deletion | I | A/C | C | R |
| Evaluate security findings | C | A/R | C | R |
| Accept risk beyond threshold | A or delegated risk owner | C | C | I |
| Operate retention/deletion jobs | A on policy | C | C | R |

On "design technical controls", the security owner may hold design-approval accountability within delegated remit while engineering holds implementation responsibility. Organizations should ensure **each decision has one clear A**, avoiding mechanical RACI setups with multiple final approvers for one decision.

## 3. When must a security owner review be performed?

Maintain **published trigger criteria** rather than waiting for an incident.

- **Adding collection sources:** new forms, analytics SDKs, webhooks, partner imports, or automated data collectors.
- **Adding sensitive data:** personal identifiers, precise location, financial data, free text, or inferred attributes.
- **Changing purpose:** reusing data for analytics, AI/ML, marketing, or a task different from the original purpose.
- **Expanding sharing:** adding vendors, CSV exports, public APIs, or sharing data with differently permissioned teams.
- **Changing flows/infrastructure:** ETL pipelines, message queues, data warehouses, replication, storage region moves, or observability tools.
- **Changing protections:** removing masking, altering authorization, changing encryption configs, extending log TTLs, changing backup schedules.
- **Changing retention/deletion:** modifying deletion rules, soft deletes, legal holds, restore mechanisms, or data deletion workflows.
- **Incidents or discovered gaps:** logs leaking payloads, out-of-scope exports, misclassified metadata, or chronically failing deletion tasks.
- **Scheduled review:** high-risk assets need periodic re-checks even without declared changes.

**Risk-proportional review depth** can apply: minor changes touching no sensitive data may take an expedited review; changes involving restricted data or new recipients demand deeper evidence. Criteria for selecting review tier must be explicit so development teams cannot downgrade their own changes.

## 4. Required intake package before review

The security owner cannot evaluate reliably if a ticket merely says "feature complete" or "uses customer data". A minimum **review package** should link to:

| Input | What must be clarified | Risk if missing |
|---|---|---|
| System scope | Service name, environment, architecture, entry/exit points | Missing trust boundaries |
| Data inventory | Asset ID, schema, owner, sensitive data | Unknown what assets need protection |
| Classification | Asset/field labels, provenance, approver | Applying overly lenient policies |
| Collection map | Forms, APIs, SDKs, webhooks, imports, derived data | Undetected over-collection sources |
| Purpose and processing conditions | Approved purpose, basis/conditions to verify, minimum fields | Data used out of scope |
| Data flows and recipients | Producers, consumers, boundaries, storage and sharing targets | Missed recipients or copies |
| Control design | Authorization, masking, encryption, validation, logging | Policies exist only on paper |
| Retention/deletion | Expiry triggers, jobs, backups, post-restore handling | Data persists past expiry |
| Evidence | Test results, configs, audit metadata | Cannot prove controls work |
| Owner and change | Implementer, approver, version, and release date | Unclear accountability when issues arise |

If a mandatory item is `unknown`, the proper outcome is **requesting additional information**. Never infer "no sensitive data" merely because "we haven't seen sensitive data yet".

### 4.1. Evidence quality

Evidence may include: versioned policy configs, verified data flow diagrams, access-denial test outcomes, masking tests, search-index purge results, object storage lifecycle policies, and backup-restore deletion workflows.

Do not put real data into review records. Use asset IDs, synthetic test data, de-identified outputs, and links to permissioned reports. Evidence containing internal diagrams or sensitive security details must itself be protected with its own retention.

## 5. What the security owner must inspect

### 5.1. Data inventory and classification

The security owner must confirm **assets, sensitive fields, and storage locations** are completely inventoried. API payload fields may differ from form descriptions; automated events, logged request bodies, and CSV exports may be absent from business diagrams.

Checklist questions:

- Do assets have approved IDs, owners, and classifications?
- Could free-text fields unexpectedly carry sensitive data?
- Is sensitivity preserved across copying, aggregation, and exports?
- Do missing, mismatched, or unverified labels result in blocks or reviews?

Classification labels are policy inputs; **labeling does not replace access control and encryption**.

### 5.2. Collection and usage purposes

Examine each `field + purpose`: is data genuinely needed, are lower-granularity options available, do endpoints reject fields outside schema, do SDKs auto-capture extra attributes, and have all downstream purposes been assessed?

The security owner should check that **processing conditions are confirmed by competent roles** and test blocking wrong-purpose access. Deciding legal bases belongs to the corresponding competent function, not the security owner's unilateral judgment.

### 5.3. Access and sharing

Verify permissions by account/service/role, record and field boundaries, authentication, purpose conditions, and recipients. An account authorized to operate a database is not implicitly allowed to export customer emails for analytics or marketing.

Check side doors too: CSV exports, BI, notebooks, debug shells, backup consoles, vendor accounts, ops dashboards, and staging tables. Paths enabling bulk copying often carry higher risk than single-record APIs.

### 5.4. Masking, test data, and logs

Distinguish **masking on display** from **removing data where unneeded**. If an API masks emails yet logs keep full request bodies, API masking has not solved the risk.

Key checks:

- Logs contain no passwords, tokens, secrets, or sensitive data unneeded for diagnostics.
- Traces and error reports do not automatically copy payloads containing personal info.
- Dev/test environments prefer synthetic data; any production-derived exception has approved permissions, purpose, transformations, expiry, and deletion workflow.
- Aggregated or pseudonymized outputs are checked for re-identification risk before lowering classification.
- Dashboard viewers hold appropriate permissions; file downloads do not bypass masking.

### 5.5. Retention, deletion, and copies

A policy stating "delete after 30 days" is incomplete without knowing 30 days from which event, which job executes it, and which copies hold the data.

Verify at minimum:

1. **Retention source and trigger:** record creation, ticket close, contract end, session expiry, or specific event.
2. **Deletion method:** hard delete, purge, lifecycle rule, verified anonymization, or other grounded mechanism.
3. **Completeness:** databases, caches, search indexes, data warehouses, object storage, queues/DLQs, exports, logs, backups, and test data.
4. **Restore resilience:** post-restore, previously deleted data must not re-enter active use outside policy.
5. **Exceptions:** retention duties and legal holds have scope, approver, expiry, and review mechanisms.
6. **Completion evidence:** task status, timestamp, processed locations, retry failures, and accountable owner.

Backups may use different rotation cycles and deletion mechanisms than primary systems. Security owners must require explicit documentation of **retention windows, protections, and post-restore handling**, rather than accepting unsubstantiated claims of "completely deleted".

### 5.6. Monitoring and response

Inspect operational **detection capabilities**:

- Are alerts triggered on bulk export denials, wrong-purpose accesses, missing labels, or abnormal collection spikes?
- Do deletion tasks track backlogs, failures, and completion times?
- Can policy changes be correlated with application versions and enforcement timestamps?
- Do audits capture actor, asset, action, and decision without logging sensitive payloads?
- When an incident occurs, who halts processing flows and triggers incident response?

## 6. An actionable review workflow

A clear workflow tells developers what to prepare and gives approvers grounded criteria to decide.

```mermaid
flowchart TD
    A["Create review request with ID and scope"] --> B["Verify complete dossier, owners, and assets"]
    B --> C{"Required evidence complete?"}
    C -- "No" --> D["REQUEST_CHANGES: supply missing evidence"]
    D --> B
    C -- "Yes" --> E["Assess threats, sensitive data, and flows"]
    E --> F["Inspect controls and test outcomes"]
    F --> G["Log findings, severity, remediation owner"]
    G --> H{"All security conditions met?"}
    H -- "Met" --> I["APPROVED with scope/version"]
    H -- "Needs fixes" --> J["REMEDIATION_REQUIRED"]
    J --> F
    H -- "Exception/risk exceeds authority" --> K["ESCALATE / BLOCK"]
    I --> L["Deploy, monitor, and re-review on change"]
```

### Step 1. Define scope and decision point

Reviews must record **change ID**, system, version, environment, and concrete changes. For example: "Add monthly order-report export endpoint for Partner X", not generically "app security review".

Place checkpoints **before data is collected, sent to recipients, or launched in a feature**. For live legacy flows, require risk-prioritized remediation reviews alongside immediate containment if severe gaps are found.

### Step 2. Verify data scope and conditions

Reconcile sources, assets, classification, purposes, permissions, storage locations, downstreams, and retention. If purposes are undefined or bases lack confirmation from relevant roles, record an **unmet dependency** and withhold out-of-scope approval.

### Step 3. Evaluate risk scenarios

Instead of a vague comment "risk of data leak", describe the **attack or failure path and consequence**:

> "Staff with report-read permissions can use the export button to retrieve unmasked emails; downloaded files lack retention controls, leaving personal info outside source systems."

A strong finding links **asset, access path, affected data, exploit condition, severity, and required fix**.

### Step 4. Require technical verification

Verify positive and negative cases: authorized users read exact fields while unauthorized users are denied; valid flows keep needed metadata; error paths emit no payloads to logs; deletion tasks are tested on synthetic data and tracked across all relevant locations.

### Step 5. Record findings and remediation

For each finding, record organizational severity, evidence, remediation owner, due date, fix plan, and acceptance criteria. Risks unresolvable within review scope must escalate to competent authority. **Never use "approved" status to hide unresolved findings.**

### Step 6. Scoped decision and post-approval tracking

An approved review should bind to a **specific design and policy version**. If sensitive fields are later added, recipients expanded, or retention changed, old approvals may no longer cover the change. Organizations must define re-review triggers and procedures to revoke/close stale approvals.

## 7. Review statuses and exception management

Use an operational state set such as:

| Status | Meaning |
|---|---|
| `DRAFT` | Newly created request, incomplete dossier |
| `IN_REVIEW` | Risk and evidence checks underway |
| `REQUEST_CHANGES` | Missing evidence or fixes required before decision |
| `APPROVED` | Security conditions in evaluated scope meet requirements |
| `APPROVED_WITH_CONDITIONS` | Deployable only once specified conditions are fulfilled and verified per process |
| `ESCALATED` | Requires decision or risk acceptance from higher authority |
| `REJECTED` | Proposal not approved in current scope |
| `EXPIRED` | Review expired or changes exceeded approved scope |

When using `APPROVED_WITH_CONDITIONS`, distinguish conditions **required before release** from **post-release monitoring** conditions. Never allow automatic launch while mandatory safety conditions remain open.

### 7.1. Risk acceptance differs from technical approval

**Risk acceptance** is a competent authority's decision to accept residual risk within a **specific scope, timeframe, and conditions**, with monitoring duties. The security owner can propose risk-reduction options or report risk levels, yet is not implicitly empowered to accept every risk.

For example, a legacy system cannot yet delete one snapshot group immediately. An interim plan may combine encryption, restricted access, rotation expiry, restore procedures, and a remediation deadline. Accepting interim measures requires proper ownership and authority; exceptions must never waive mandatory obligations or mask uncontrollable data scopes.

Each exception should record: asset, rationale, risk, compensating controls, acceptor, expiry date, monitoring terms, remediation plan, and re-evaluation triggers.

## 8. Sample security owner review record

The YAML below illustrates a review for a report export flow. Values are **hypothetical for study** and cannot serve as real approval evidence.

```yaml
review_id: SEC-REVIEW-REPORT-2026-009
change_id: CHANGE-ORDER-EXPORT-042
system: order-platform
environment: production
scope:
  description: Export monthly revenue report for finance
  source_assets:
    - commerce/orders
  output_asset: analytics/monthly-order-summary
  classification: CONFIDENTIAL
  requested_purpose: monthly_financial_reporting
  recipients:
    - internal-finance
  included_fields:
    - report_month
    - revenue_total
    - order_count
  excluded_fields:
    - customer_email
    - phone_number
    - full_shipping_address

responsibility:
  data_owner: commerce-data-owner
  security_reviewer: security-product-owner
  engineering_owner: reporting-team
  legal_condition_review_ref: CONDITION-REVIEW-042

checks:
  inventory_and_lineage: passed
  classification_review: passed
  purpose_and_field_scope: passed
  authorization_negative_tests: passed
  export_control: passed
  logging_redaction: passed
  retention_and_deletion: pending_evidence
  backup_restore_process: passed

findings:
  - id: SEC-FINDING-117
    severity: medium
    title: Missing purge evidence at output storage
    remediation_owner: reporting-team
    status: open
    acceptance_criteria: Prove output deletion per retention policy

decision:
  status: REQUEST_CHANGES
  reviewer: security-product-owner
  decided_on: "2026-11-30"
  conditions_before_release:
    - Complete retention_and_deletion evidence
  expires_on_change: true

evidence_refs:
  - TEST-EXPORT-PURPOSE-041
  - TEST-LOG-REDACTION-018
  - DATA-MAP-ORDER-2026-V4
```

This record deliberately sets `retention_and_deletion: pending_evidence` and `status: REQUEST_CHANGES`: passing many checks is **insufficient** to approve while key evidence remains missing. Once fixed, the reviewer verifies the result, updates status, and preserves change history; never delete findings from audit records.

Linking evidence by ID keeps review records concise and avoids duplicating sensitive data. Evidence URLs require proper access controls.

## 9. Example control at a data sharing gateway

Systems can integrate security review outcomes into sharing or deployment authorization flows. Pseudocode sample:

```text
authorizeDataExport(request, actor, destination):
    asset = inventory.getVerified(request.assetId)
    purpose = purposeRegistry.getApproved(request.purposeId)

    if asset is missing or purpose is missing:
        deny("Unknown asset or purpose")

    if not authorization.allows(actor, asset, purpose, destination):
        deny("Unauthorized actor, purpose or recipient")

    if not processingConditions.satisfied(asset, purpose, request):
        deny("Processing conditions not satisfied")

    review = securityReviews.findApplicableApprovedReview(
        changeId = request.changeId,
        assetId = asset.id,
        purposeId = purpose.id,
        fields = request.fields,
        recipient = destination,
        policyVersion = currentPolicyVersion()
    )

    if review is missing or review.hasUnmetReleaseConditions:
        deny("Security review does not cover this export")

    fields = minimizeFields(request.fields, purpose, asset)
    output = readAllowedRecordsAndFields(asset, actor, fields)
    protectedOutput = applyRequiredMasking(output, asset, purpose)

    if not receiverCanEnforcePolicies(destination, review):
        deny("Required controls missing at destination")

    registerOutputAssetAndRetention(protectedOutput, review, destination)
    deliverUnderApprovedControls(protectedOutput, destination)
    auditMetadataOnly(actor.id, asset.id, review.id, "export_allowed")
```

This pseudocode illustrates **referencing an active review** as a gate in a risky export flow. In real systems, every read need not query the review system; approved policies can be published to enforcement points, version-checked, and revoked when needed.

Key reminders:

- A client-supplied `review_id` or `purpose_id` never grants access on its own. Backend must verify scope, identity, and policy state.
- A review for an aggregated report **never authorizes** exporting raw email lists.
- Approval does not replace runtime controls. Read permissions, masking, record boundaries, recipients, and retention must still be enforced.
- Systems must handle expired/revoked reviews, missing evidence, or changed policies: block out-of-scope actions and route back to review.
- Audits log decision metadata and identifiers, never sensitive payloads.

## 10. Real-world scenario: exporting support data to test environments

**Context:** A customer support service stores tickets, emails, attachments, and free-text notes. Developers want to copy production data into staging to reproduce a rare bug. They propose "hiding emails in the UI" and allowing only a few engineers access.

The security owner must evaluate:

1. **Purpose:** does reproducing this bug genuinely require real production data? Can synthetic data be crafted or minimal info extracted?
2. **Scope:** which fields are required? Are free-text notes or attachments carrying sensitive data truly needed?
3. **Source and data flow:** export path from production to staging, temp file locations, logs, CI artifacts, snapshots, backups?
4. **Classification and masking:** does UI hiding ensure raw values don't sit in staging DB, traces, logs, dump files, and admin accounts?
5. **Permissions and environment:** engineer rights, service accounts, outbound connections, vendor permissions, and retention policies?
6. **Retention:** when are staging and temp exports deleted, who verifies, and do staging backups hold copies?
7. **Processing conditions:** does using real data for testing comply with conditions evaluated by competent roles?

**Reasonable review outcome while evidence is insufficient:** `REQUEST_CHANGES`. Require engineering to try synthetic data first; if production data remains strictly necessary, submit a plan for a minimized, source-masked subset with restricted permissions, no payload logging, short retention, deletion workflow, and verification evidence. Consider approval only once necessary conditions are verified.

This example demonstrates why "we masked the data" cannot replace reviewing **where copies are created, who holds access, and how long data persists**.

### 10.1. Sample acceptance criteria

| Condition | Expected verification |
|---|---|
| No excess data collected | Export drops fields unnecessary for reproducing the bug |
| Remaining sensitive data protected | Check actual stored data and access rights, not just UI |
| Test environment isolated | Permissions, network, and service accounts match approved config |
| No leaks in logs/traces | Deliberate error tests emit no sensitive data into observability |
| Retention and deletion exist | TTL/deletion jobs, temp file removal, backup monitoring, and completion logs |
| Owner and decision exist | Review ID, evidence, conditions, owner, and review date |

## 11. Testing and measuring security owner review effectiveness

Counting "how many requests were approved" does not reflect control quality. Measure instead:

| Metric | Meaning |
|---|---|
| Share of sensitive changes reviewed pre-release | Security checkpoint coverage |
| Share of reviews with full inventory, purpose, lineage, and classification | Intake quality |
| Share of findings with owner, deadline, and acceptance criteria | Accountable remediation capability |
| Overdue or reopened findings | Accumulated risk and fix quality |
| Expired exceptions still active | Risk of indefinite risk acceptance |
| Share of controls independently tested | Evidence reliability |
| Share of schema/recipient changes triggering re-review | Alignment with live systems |
| Time from finding to fix/verification | Operational efficiency |
| Share of expired data purged across relevant stores | Retention effectiveness, not just paper policy |
| Data leak incidents via exports/logs/tests | Real-world feedback on control quality |

Critical test cases:

- **Missing owner:** create a review request without a data owner or security reviewer; ensure it never auto-transitions to `APPROVED`.
- **Missing evidence:** omit deletion or redaction test outcomes from the review package and verify findings stay open.
- **Out-of-scope export:** use an aggregate-report review to export raw emails; system denies.
- **Wrong purpose:** change `purpose_id` from account notifications to marketing without review; no new access granted.
- **Added recipient:** add a new vendor post-approval; old review does not automatically cover that flow.
- **Schema change:** add a sensitive column; force re-evaluation of classification and safeguards.
- **Expired exception:** pass temporary risk acceptance expiry; system alerts or blocks per workflow.
- **Logs/tests:** trigger errors with synthetic payloads holding sensitive fields; logs/traces retain no unneeded values.
- **Deletion/restore:** run deletion jobs and restore backups containing deleted records; test rule re-application and prevent policy-violating resurrection.
- **Revoked review:** cancel an approval; new sharing tasks under that policy cease executing.

## 12. Common mistakes

1. **Approving from feature descriptions without checking data flows.** Misses logs, exports, backups, tests, and recipients.
2. **Confusing security review with confirming all legal conditions.** Each decision requires its properly competent role.
3. **Inspecting documents only without testing behavior.** Metadata says "masked" while APIs/logs still return real emails.
4. **One approval lasts forever.** Schemas, purposes, recipients, infrastructure, and retention evolve.
5. **Ignoring inferred data and free-text fields.** They can generate or inadvertently carry higher-sensitivity info than expected.
6. **Marking approved while mandatory findings stay open.** Defeats the purpose of release checkpoints.
7. **Time-unlimited risk acceptance.** Lacks owners, expiry dates, and remediation plans.
8. **Substituting a signature for runtime controls.** Approval governance has value only when wired to policies and enforcement.
9. **Requiring fixes only in the primary system.** Copies, logs, DLQs, data warehouses, exports, tests, and backups keep storing data.
10. **Putting real payloads into evidence.** Review records become unnecessary concentrations of secrets and personal data.
11. **Ambiguity over who accepts risk.** Technical reviewers do not automatically hold authority to accept breaches of organizational risk thresholds.
12. **Lacking post-incident re-review workflows.** Previously approved controls may have failed and need adjustment.

## 13. Applied exercise

**Scenario:** A membership platform collects names, emails, phone numbers, transaction history, and support notes. Developers want to build a member behavior analytics dashboard, sync data to a BI provider, enable full request logging for debugging, and copy the production database to test to try the pipeline. The data owner says this use will "help improve service", yet lacks minimum field lists or copy deletion schedules.

Play the role of security owner and:

1. Identify **assets, collection sources, purposes, recipients, sensitive fields, and copies** needed in the review package.
2. Pinpoint at least six concrete risks from the BI flow, request logs, and test data; pair each risk with a testable control or evidence item.
3. State which questions belong to the **data owner**, **privacy/legal**, **security owner**, and **engineering**, distinguishing who proposes handling from who accepts risk.
4. Design a minimal dashboard achieving statistical goals without exporting raw emails, phone numbers, or notes; evaluate small-cell risks.
5. Build a table with `finding_id`, `severity`, `remediation_owner`, `acceptance_criteria`, and `status` for at least three findings.
6. Propose an initial review decision and conditions to meet **before release**. If an exception is requested, state who holds acceptance authority, scope, and expiry date.
7. Choose four negative tests: wrong-purpose account, out-of-scope field export, error request with sensitive data, and post-expiry test-copy access.
8. Identify future changes that must trigger re-review, including adding sensitive columns, changing vendors, and extending retention.

**Solution guide:** Given the current context, the appropriate status is `REQUEST_CHANGES` because purpose, minimal data, sharing permissions, and retention remain insufficiently defined or verified. Purpose compatibility for BI and processing conditions must be assessed by competent roles; engineering must restrict exported fields, reduce granularity or aggregate before sharing, turn off sensitive payload logging, prefer synthetic test data, and design evidenced purges. The security owner records findings, requires tests, approves within delegated scope once conditions pass, and escalates residual risks exceeding authority.

**Remember:** *Security owner review* turns classification, minimization, and data-handling accountability requirements into **an evidenced security decision with an accountable owner**. Reviews must check confirmed purposes, data assets, sharing flows, masking, authorization, retention, deletion, logs, backups, and test data. Decisions must carry scope, conditions, versions, and re-review mechanisms; when evidence is missing or risk exceeds authority, require remediation or escalate before deployment.
