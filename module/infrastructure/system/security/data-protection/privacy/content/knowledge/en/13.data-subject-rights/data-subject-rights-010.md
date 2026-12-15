# Limitations and Exceptions to Consider

> **Chapter:** Data Subject Rights  
> **Scope:** Identifying, evaluating, and handling limitations or exceptions when an individual exercises rights over their data. Content integrates purpose limitation, minimization, transparency, Privacy by Design, processing bases, sharing governance, retention, erasure, and privacy impact assessments.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **conditions for applying a right**, **statutorily established limits/exceptions**, **rights and interests requiring balancing**, and **technical difficulties that are not legal exceptions**.
2. Evaluate requests for access, rectification, erasure, restriction, objection, consent withdrawal, data portability, and automated-decision rights without assuming any right is absolute.
3. Build assessment records per data field, purpose, system, and exception; prioritize **partial fulfillment** instead of blanket refusal when only one portion is limited.
4. Design workflows for intake, subject verification, representative verification, legal-basis review, inter-team coordination, response, and appropriate evidence logging.
5. Know how to handle others' data inside records, retention obligations, legal holds, protected secrets, research data, backups, and data at recipients.
6. Build illustrative Java/SQL controls and tests for a Data Subject Rights request management system (DSAR/DSR).

## 1. Subject Rights Matter, Yet Not Every Request Has the Same Outcome

A customer sends a request: "I want all my data deleted immediately." The platform holds multiple types of data:

- Email used for optional newsletters.
- Completed order records.
- Accounting documents required to be kept under a specific verified obligation.
- Security logs containing technical identifiers.
- Data in analytics warehouses, queues, archives, backups, and at vendors.

If the system wipes everything without checking valid obligations, the organization may destroy mandatory accounting records. If it refuses everything because "we must keep invoices", it may keep newsletter data lacking any remaining purpose. **Both approaches can be wrong.**

The accountable way to evaluate is decomposing requests by **right exercised, processing activity, dataset, legal basis, and specific exception**; then fulfilling eligible portions, explaining retained or unfulfillable portions, and providing next-step channels per applicable regulations.

> **Central principle:** An exception is not a "Reject button". An exception is a condition that must be **verified, narrowly applied, documented with reasons, and periodically reviewed**. Portions outside exceptions must still be fulfilled under corresponding rights when conditions are met.

### 1.1. Legal Scope

Legal frameworks like the EU's GDPR define specific rights, conditions, and exceptions. Vietnamese laws, sector regulations, laws effective at handling time, and party roles may have different structures. This lesson **does not copy GDPR by default into every system in Vietnam**, does not claim an exception is always valid in every industry, and does not replace Privacy/Legal review.

In legal examples, separate three tasks:

1. **Determine applicable law:** country, time, subjects, organizational role, data types, and processing activities.
2. **Inspect specific clauses:** when the right arises, what conditions govern exceptions, explanation duties, and complaint avenues.
3. **Translate conclusions into technical controls:** fields affected, stores to fix/delete/keep, approvers, evidence, and review dates.

Do not use bare labels like `LEGAL_EXCEPTION`, `SECURITY`, or `PUBLIC_INTEREST` without concrete references and justification.

## 2. Classifying Types of Limits Accurately

Many debates stem from calling every obstacle an "exception". Distinguish:

| Category | Question | Example | How to handle |
| --- | --- | --- | --- |
| **Right scope conditions** | Does this right apply to the specific processing and data? | Some portability regimes apply only to defined bases and automated means | Check right scope before deciding |
| **Statutory exceptions / limits** | Does law permit or require limiting this right in this situation? | Keeping a document type under verified obligation | Record exact basis, field scope, and duration |
| **Rights of others** | Would fulfilling expose data or harm legitimate rights of another person? | Support email contains customer B's private info | Redact B's portion, evaluate providing A's portion |
| **Competing interests or obligations** | Can another valid processing activity continue? | Transaction data needed for separate obligation despite newsletter opt-out | Separate purposes, avoid over-retaining other data |
| **Verification issues** | Is requester verified as true subject or valid representative? | Stranger asks to export address-bearing dossier | Verify proportionately, withhold until sufficient |
| **Operational / technical hurdles** | Lag, sync errors, or distributed data? | Backups cannot selectively delete single rows immediately | Plan remediation, apply restore controls; never cite as exception |
| **Potentially abusive requests** | Does applicable law set rules for manifestly unfounded/excessive requests? | Repetitive requests intended to obstruct, post-assessment | Decide per applicable criteria and duties, never raw count alone |

**Resource constraints do not create legal exceptions.** "Legacy system makes finding data hard", "vendor lacks a delete API", or "takes too long" are operational risks to fix, never legal grounds for refusal.

### 2.1. Distinguishing Rights from Processing Bases

Consent, contract, public task, legal obligation, or corresponding statutory bases under applicable law are **processing conditions**, not subject rights. Subject rights may operate differently depending on the basis.

For example, withdrawing consent directly affects consent-based activities. It does not necessarily delete all data used for transactions resting on an independent basis. Conversely, an organization cannot cite invoice retention duties to keep sending newsletters after a user withdrew newsletter consent.

## 3. Decision Framework per Request

A DSAR/DSR (Data Subject Access Request / Data Subject Request, commonly denoting rights requests) should be evaluated at units smaller than "one customer profile".

**Suggested evaluation unit:**

```text
(request_id, right_type, processing_activity,
 data_category_or_record, system_or_recipient)
```

One erasure request may produce multiple outcomes: `DELETE`, `RESTRICT`, `RETAIN_WITH_JUSTIFICATION`, `REDACT`, `PROVIDE_COPY`, `NOT_APPLICABLE`, or `NEEDS_LEGAL_REVIEW`.

### 3.1. Six Mandatory Questions Before Invoking an Exception

1. **Which right** is exercised, and under which law do its conditions apply?
2. **Which data** falls in scope: sources, fields, inferences, copies, recipients?
3. **Which activity and basis** govern each data category?
4. **Which specific exception** in statutory clauses genuinely applies?
5. **Is there a narrower fulfillment path?** Partial provision, redacting third parties, keeping invoices while deleting marketing data, restricting access?
6. **How is the decision verified and explained?** Owner, Legal/Privacy, review milestones, and response to subject?

Only after answering all six should the team finalize a decision limiting an individual's rights.

### 3.2. Overall Flowchart

```mermaid
flowchart TD
    A[Receive subject rights request] --> B[Classify right, law, and deadline]
    B --> C{Sufficient verification of requester?}
    C -->|Not yet| C1[Request minimal verification, protect data]
    C1 --> C
    C -->|Yes| D[Discover data, purposes, and recipients]
    D --> E[Decompose by right, dataset, and activity]
    E --> F{Specific limit or exception exists?}
    F -->|No| G[Execute right within applicable scope]
    F -->|Possibly| H[Privacy/Legal verify basis, necessity, and scope]
    H --> I{Validly applies to which portion?}
    I -->|None| G
    I -->|Partial| J[Retain/redact/restrict exact exception part]
    I -->|Entirely grounded| K[Decide limitation, log rationale]
    J --> L[Execute remaining portions]
    K --> M[Approve and respond per regulations]
    L --> M
    G --> M
    M --> N[Reconcile systems, partners, evidence]
    N --> O[Close request and schedule exception review]
```

The flowchart illustrates methodology, not whether a specific clause is valid. **Statutory request deadlines continue running** throughout verification/review; never pause clocks or extend deadlines arbitrarily outside conditions permitted by law.

## 4. Right of Access: Limits When Others' Data Is Present

An access request may span requester personal data in databases, emails, support tickets, logs, call recordings, inferred scores, or attachments. However, records may contain **others' information** or protected secrets.

**Example:** Customer A requests a copy of a dispute ticket. The ticket contains:

- A's name, email, and complaint text.
- Customer B's contact address accidentally pasted due to staff error.
- Internal notes on complaint handling.
- Fraud investigation details, informant data, and technical data.

Exporting the raw ticket automatically could leak B's data or protected info. Yet refusing entirely because the ticket "has internal notes" may be overly broad. Identify **what relates to A, whether any exceptions apply, and whether protected parts can be redacted**.

### 4.1. Handling Options

| Content | Considerations | Potentially suitable decision if law permits |
| --- | --- | --- |
| Data about A | Within access right scope if eligible | Provide copy or appropriate description |
| B's email / phone number | Others' data unnecessary to answer A | Redact/strip before export |
| Internal notes containing data about A | Not exempt merely because "internal" | Review piece by piece and specific exceptions |
| Professional secrets or legally protected info | May carry valid restrictions | Grounded classification, partial redaction, or limits per law |
| Access codes, tokens, secrets | Exporting harms org/others' security | Do not send secrets; find ways to provide personal info without leaking secrets |
| Inferred data about A | May still be personal data | Do not omit from inventory just because algorithmically computed |

Under GDPR, Article 15(4) limits obtaining copies so as not to adversely affect the rights and freedoms of others; balancing and outcomes must be assessed in specific context. This **is not a license to refuse every access request** whenever systems hold any internal data.

### 4.2. Redaction Workflow

1. Identify portions belonging to A and other concerned subjects/parties.
2. Check whether confidentiality clauses or others' rights require protection.
3. Try **field-level extraction**, page splitting, or masking info regions instead of rejecting the whole document.
4. Verify redaction truly removed underlying text, metadata, text layers, and attachments; **drawing a black rectangle on a PDF does not necessarily delete underlying text**.
5. Inspect the export as an actual recipient, ensuring no leakage via filenames, URLs, logs, or attachment lists.
6. Log reasons and scope of redacted portions, providing appropriate explanations where permitted.

A redacted copy must remain **useful and understandable** within applicable scope; never redact until real content is rendered meaningless without basis.

## 5. Right to Rectification: Distinguishing Wrong Info from Disputed Data

Users ask to change birth dates, addresses, evaluation results, or notes about them. Common cases:

- **Factually wrong info:** may need fixing after verification.
- **Incomplete info:** may need supplementing or recording a subject's statement where right applies.
- **Historical data accurate when recorded:** changing to a new value is not always right.
- **Data supplied by another party:** check provenance, edit rights, and inter-party responsibilities.
- **Professional opinions or disputed evaluations:** distinguish subjective assessments, factual errors, appeal workflows, and supplementary statement requests under applicable law.

For instance, a shipping address on a completed order is **the address used at delivery time**. If the buyer moves houses, historical documents need not be rewritten with the new address; update current profile addresses while preserving accurate historical records under applicable duties.

Do not cite "stored in archive" to refuse every correction; if originals cannot be modified due to integrity requirements, consider recording **amendments or linked supplements** visible to authorized users.

### 5.1. Controlling Edit Propagation

For data sent to recipients, corrections must be assessed regarding **who needs notification or updates** per law, contract, and necessity. A live shipping address must update the active carrier for that order, yet need not be broadcast to every past partner.

Distinguish:

- Fixing **source data**.
- Updating **active copies**.
- Annotating **immutable historical records** kept for integrity/retention conditions.
- Delivering **outcome responses and unfixable portions** with proper reasons.

## 6. Right to Erasure: Exceptions Do Not Permit Keeping Everything

Erasure often creates balancing scenarios because data serves multiple purposes.

### 6.1. Issues to Assess

- Data no longer needed for original purposes.
- User withdrew consent and no valid independent basis remains for that portion.
- Statutory obligation to retain documents or records applies.
- Data relates to establishing, exercising, or defending legal claims where law permits.
- Data serves public tasks, public health, research, archiving, or statistics where applicable law sets specific limiting conditions.
- Data was shared to vendors or replicated into secondary systems.
- Recovery backups exist with separate deletion schedules.
- Is data truly anonymized or merely pseudonymized via still-linkable IDs?

For example, GDPR Article 17(3) lists scenarios where erasure does not apply when processing is necessary under specific conditions, including legal obligations/public tasks, freedom of expression and information, public health, archiving/research/statistics with safeguards, and legal claims. **Never copy exception names as an automatic checklist** while ignoring statutory conditions and necessity tests.

### 6.2. Purpose-Based Analysis Examples

| Data | Purpose / basis to check | On erasure request | Mistake to avoid |
| --- | --- | --- | --- |
| Email on newsletter list | Marketing under applicable conditions | Halt processing and delete/minimize when eligible, check needed suppression | Keeping for marketing because email also appears on orders |
| Completed order record | Transaction and related grounds | Check expired purposes, separate duties/exceptions | Deleting mandatory documents without review |
| Accounting records | Verified retention obligation | Preserve only needed fields and durations | Keeping all CRM data because invoices must stay |
| Security logs | Incident prevention/investigation within permitted scope | Review necessity, retention limits, identifiability | Treating every log as retained indefinitely |
| Closed support tickets | Support, dispute resolution, duties if any | Check what must stay vs. deletable/anonymizable parts | Keeping ID card scans in tickets forever |
| Records under legal hold | Preserving evidence within valid case scope | Isolate, restrict access, review when hold ends | Putting holds on all customers without basis |
| Truly non-identifiable aggregates | Statistics | Verify whether still personal data before handling | Calling UUIDs or hashed emails anonymous |

**Practical rule:** Retention must attach to **purpose + data type + system + obligation**, never slapping one `"legal"` label across the entire account.

### 6.3. A Legal Hold Is Not an Eternal Freeze Order

A valid legal hold, when applied, must:

- Specify the matter/basis and authorized decision maker.
- Scope records, timeframe, field types, and copies needing preservation.
- Restrict access, avoiding reuse outside preservation purposes.
- Have review dates/rules and a hold-release mechanism.
- Upon release, re-evaluate independent retention duties and execute disposition.

Never delete held data prematurely; nor keep unrelated marketing data, GPS, or tokens merely because the subject has one disputed file.

## 7. Backups, Archives, and Distributed Data

Erasure requests can be hard to execute immediately on immutable backups, offline copies, archives, or at recipients. **Technical difficulty does not create a legal exception.** Assess obligations, risks, and designs protecting rights within practical bounds.

### 7.1. Lifecycle Control Strategies

| Location | What to check | Technical / procedural control |
| --- | --- | --- |
| Primary DB | Records and related relations | Controlled deletion/minimization, minimal logs |
| Caches & search indices | Data may continue appearing | Invalidation, update, or scoped deletion |
| Queues / retries / DLQs | Stale payloads may reprocess | Filter or block usage, purge appropriately, TTL |
| Analytics warehouse | Direct/indirect identifiers and inferences | Trace lineage, delete/anonymize when conditions met |
| Recipients / processors | Role, purpose, and contract/law duties | Send suitable requests, track ACKs and actual confirmations |
| Archives | Records with separate duties and durations | Retention schedules, access limits, disposition |
| Backups | Cannot edit single rows in some designs | Backup lifecycles, block normal access, reapply delete lists post-restore |
| Client / exports | Delivered copies, downloads | Limit distribution upfront; bound controllable scope, never promise unverifiable acts |

**Restore example:** Nov 01 backup holds A's account. A submits valid erasure Nov 10. If the Nov 01 backup is restored Nov 20, the system must **reapply recorded erasure decisions** before reopening affected flows, under controlled design.

Never claim "all deleted" after clearing only the primary DB while vendors hold copies. Yet also do not reply "cannot delete because of backups" without addressing retention strategies, backup isolation, and post-restore behavior.

### 7.2. Differences Between Deletion, Anonymization, and Pseudonymization

- **Deletion:** removing data within defined scope.
- **True anonymization:** no longer reasonably identifiable given context and relevant techniques; assess dataset-joining risks.
- **Pseudonymization:** replacing direct identifiers with codes or tokens yet still linkable back to individuals; typically **remains personal data**.
- **Restriction of processing:** retaining data while limiting certain actions within applicable rights/conditions; not synonymous with deletion.

Never call `SHA256(email)` anonymous data merely because the string lacks an `@` sign: hashed emails can be matched or linked back.

## 8. Right to Restriction and Right to Object

These two rights must be distinguished from erasure.

### 8.1. Restriction of Processing

In frameworks recognizing restriction of processing, subjects may request temporarily limiting certain activities under prescribed conditions, e.g., when accuracy is contested. Organizations must know precisely:

- Which activities must be paused or limited?
- Must data be retained for verification rather than deleted immediately?
- Who holds authority to change restriction states, on what basis, and when?
- Do recipient systems and background tasks honor restrictions?
- Must the subject be notified prior to lifting restriction under applicable rules?

**A `RESTRICTED` DB flag is insufficient** if newsletter workers, analytics, and export APIs keep reading data as before.

### 8.2. Objection to Processing

Objection rights and legal consequences may vary by **processing basis and purpose**.

For example, under GDPR structure, objecting to processing for **direct marketing** carries distinct consequences compared to balancing objections against public-task or legitimate-interest activities. Never apply a formula "we have stronger reasons so continue all marketing" when applicable rules prohibit that processing.

A decision table:

| Purpose | When subject objects | What to avoid |
| --- | --- | --- |
| Direct marketing in frameworks with corresponding objection right | Halt activity per statutory requirements | Continuing sends because "campaign already scheduled" |
| Activity resting on a basis with conditional objection right | Check statutory conditions, reasons, and balancing | Ignoring requests because org perceives self-interest |
| Processing mandated by independent duty | Identify actual duty, right, and exceptions | Using that duty as excuse to continue secondary purposes |
| Analytics using only non-identifiable aggregates | Verify whether data stays within right scope | Claiming anonymity while still linkable |

Initial legal bases must be determined **correctly from the outset**; never swap basis labels after a subject objects or withdraws consent just to keep processing.

## 9. Withdrawal of Consent: Effect Differs from Deleting All Data

Where processing relies on consent, withdrawal must take effect per applicable rules for **future activities** within withdrawn scope. Under GDPR, withdrawal does not affect lawfulness of prior consent-based processing. Other legal systems require checking corresponding statutes.

Example:

```text
10:00  User consents to newsletters
10:10  A valid newsletter email is sent
11:00  User withdraws consent
11:01  Pending newsletter jobs must check latest state
11:05  Transaction ticket data is assessed on independent basis
```

Do not assume withdrawing newsletter consent requires recalling the 10:10 email. Yet stop sending new emails relying on withdrawn consent. Distinguish sending actions, requests to purge marketing lists, and transaction records retained under separate duties.

### 9.1. Mistakes to Avoid

- Deleting entire consent histories, losing proof of withdrawal and causing re-sends.
- Treating `consent=false` as reason to halt all transactions resting on valid independent bases.
- Using `consent=true` for all purposes without storing notice versions/evidence.
- Ignoring opt-outs from other devices or unsubscribe links.
- Reading stale caches to keep processing after source state recorded withdrawal.

## 10. Right to Data Portability: Not Exporting Every Internal Record

**Data portability** in some legal frameworks carries conditions on **processing bases, automated means, and data categories**. It is not necessarily a right to receive all internal documents, comments, predictive data, or algorithmic formulas in enterprise formats.

For example, under GDPR Article 20, portability applies conditionally to subject-provided data processed by automated means based on specific grounds. **Do not infer all personal data is portable under this right.** The right of access has a different scope and may still require independent handling.

| Data | Check question |
| --- | --- |
| User-entered info | Within portability scope and processing conditions? |
| Observed service usage data | Does applicable law/guidance include this category? |
| Internal inferred scores | Under portability or another right, or an exception? |
| Others' data in shared sets | Can it be separated/masked to protect third parties? |
| Transaction history | Which portions must be provided under corresponding rights? |
| Business metadata / secrets | Duty to provide or need to protect separate rights/secrets? |

A safe implementation uses **export schemas approved per right**, never dumping whole databases or JPA entities. Choose machine-readable formats, needed fields, and secure transport per applicable duties, verifying destinations and preventing third-party leaks.

## 11. Rights Concerning Automated Decision-Making and Profiling

Some systems automatically score applications, detect fraud, suggest prices, or classify risks. Rights and exceptions around **automated decisions** depend on legal conditions, individual impact severity, and activity type.

**Do not confuse** an AI model assisting humans with every decision being solely automated with identical legal effect. Clarify:

- Does the system **suggest** or **make the decision itself**?
- Does a human conduct meaningful review with authority to change outcomes?
- Does the decision significantly affect individual rights/opportunities?
- Are inputs accurate, necessary, and free of discriminatory bias risks?
- Is the subject entitled to explanation or review under applicable law?
- What specific conditions/exceptions and safeguards apply?

Using rules or models does not allow refusing all requests with "algorithmic secrecy". Providing **meaningful information about processing** within right scope may be required while protecting secrets and others' rights where law permits.

For high-risk processing, PIA/DPIA and legal/technical reviews may be necessary. A vague explanation "AI optimizes our service" fails transparency evaluations.

## 12. Research, Archiving, Statistics, and Public Interest: Not Automatic Exemptions

Organizations retaining data for scientific research, public-interest archiving, statistics, public health, or public tasks may apply **specific statutory conditions and exceptions**.

When weighing them, ask:

1. Is the purpose genuinely statutory research/archiving/statistics, or merely a dashboard's nickname?
2. Which exact clause permits limiting **which right** in this situation?
3. Would fulfilling the right genuinely impair or render impossible achieving the goal under statutory criteria?
4. Which safeguards and data minimization measures are required?
5. Can partial fulfillment or information provision occur instead of exporting/deleting the whole set?
6. Who approves and when is re-evaluation required?

**Example:** Regional attendance counts can run on aggregated stats instead of holding full names and phone numbers forever. Calling a warehouse "research" does not create a license to store full identifiers and reject every erasure request.

GDPR includes conditions for archiving/research/statistics purposes and safeguards (e.g., Article 89), yet **do not apply article names mechanically to every dataset and right**. Restrictions must rest on specific provisions and applicable scope.

## 13. Requests from Representatives, Children, and Vulnerable Individuals

Rights requests may come directly from subjects or through valid representatives under applicable law. Situations needing care:

- Parents requesting children's data.
- Guardians or attorneys-in-fact requesting dossiers.
- Lawyers submitting requests for clients.
- Shared family accounts used by multiple people.
- Employees wanting colleague files as "managers".
- Requesters involved in representation disputes.

Never assume people sharing an address, phone number, or device may view one another's dossiers. **Representation authority must be verified per regulations and specific purpose**.

### 13.1. Proportionate Verification Without Over-Collecting

A DSAR can hold highly sensitive data. Never send copies to someone merely knowing the subject's email. Yet also avoid forcing everyone to submit front-and-back ID scans and selfies when an authenticated login session suffices for the request type.

Design:

- Verification level matched to **request risk and data disclosed**, not a rigid single template.
- Secure channels and anti-account-takeover controls.
- Verifying representatives and scope of authority where applicable.
- Retention limits and deletion paths for verification documents.
- Handling unverified requests while continuing to track deadlines and applicable duties.
- Support paths for people lacking digital devices or needing accessibility aid.

**Never invoke data protection to erect unreasonable barriers** preventing subjects from exercising rights.

## 14. Repetitive, Overly Broad, or Potentially Abusive Requests

An organization may receive multiple requests from one person—e.g., asking for another copy within days, exporting years of records, or unclear scopes.

Do not react by auto-flagging `ABUSIVE`. Depending on applicable law, rules may govern **manifestly unfounded or excessive** requests, scope clarification, reasonable fees, or refusal under specific conditions. Criteria, burden of proof, and decisions belong to the corresponding legal framework.

### 14.1. Assessment Workflow

1. Inspect request history, exercised right, and affected data.
2. Check whether the subject received complete answers previously, or new data/unfixed errors exist.
3. If broad/unclear, **communicate to clarify** via valid means rather than dropping from the system.
4. Consider lookup aids, grouped exports, phased delivery, or self-service tools.
5. If considering fees/refusals, require **legal criteria and approvals**; never rely on gut feeling or a single metric.
6. Log proper evidence and explain ongoing request/complaint mechanisms per obligations.

**Multiple requests do not equal abuse.** Users may resubmit because the organization answered poorly, data changed, or bugs went unfixed. Never penalize users for flaws in your own workflow.

## 15. Deadlines, Extensions, and Responses

Frameworks vary on **response deadlines, extension conditions, refusal notice duties, and complaint rights**. Never hardcode "all requests complete in 30 days" without checking applicable law.

### 15.1. Each Request Needs Its Own Timeline

| Milestone | Operational question |
| --- | --- |
| `received_at` | When and through which channel was the request received? |
| `applicable_rule` | Which regulation governs the deadline for this request type? |
| `due_at` | By which rule is the response deadline calculated? |
| `identity_status` | Is verification sufficient; how does it affect deadlines under law? |
| `scope_clarification` | Is clarification needed? What valid timeline effects apply? |
| `review_deadline` | When must Legal/Privacy return exception conclusions? |
| `recipient_follow_up` | What must recipients confirm, within what bounds? |
| `responded_at` | Was the requester answered through the right channel? |
| `closure_evidence` | Which actions completed and passed verification? |
| `exception_review_at` | Until when do duties/holds/exceptions remain effective? |

Under GDPR, response timelines follow Article 12(3) with specific extension rules. **That is solely an example of building law-aware deadline calculators**, not a default rule for every system in Vietnam.

### 15.2. Do Not Equate Job Status with Fulfilled Rights

`QUEUED_FOR_DELETION` is not `DELETED`; `NOTICE_PREPARED` is not `RESPONDED`; and `SENT_TO_VENDOR` is not `VENDOR_CONFIRMED`.

Responses must be truthful about:

- Completed portions.
- Limited portions and appropriate explanatory grounds.
- Portions awaiting verification/reconciliation where law permits.
- Next-step timelines and contact channels.
- Complaint or review mechanisms where regulations require.

If law mandates refusal notices with specific content and timing, comply accurately; never mark requests `CLOSED` internally without sending a response.

## 16. RACI and Exception Decision Checkpoints

| Role | Responsibilities |
| --- | --- |
| **DSAR / Privacy Operations** | Intake, triage, deadline tracking, coordination, and response |
| **Legal / Privacy / DPO or equivalent** | Verify law, right conditions, exceptions, and justification content |
| **Data / Processing Owner** | State purposes, retention/usage needs, and data maps |
| **Technical Custodian** | Locate records, execute retrieval/edit/deletion/restriction in systems |
| **Security** | Verification, access control, secure delivery, redaction, and auditing |
| **Records / Retention Owner** | Verify retention schedules, documents, archives, and legal holds |
| **Vendor Management** | Coordinate requests with recipients/vendors and inspect confirmations |
| **Designated Approver** | Final organizational-hierarchy decision for exceptions or refusals |
| **Audit / QA** | Inspect decision records and real behavior; never replaces approval authority |

Simple requests may execute automatically under approved rules. Yet **denying or limiting rights on complex exceptions** must never rest on an ad-hoc `if` statement lacking references and proper approval tiers.

## 17. Per-Data-Item Decision Records

A decision record must let auditors see **what was processed, what was kept/redacted, why, and when to review next**.

### 17.1. Governance YAML Example

```yaml
request_id: dsr-example-017
right_type: ERASURE
subject_reference: pseudonymous-subject-ref
received_at: "2026-11-30T02:00:00Z"
applicable_law_reference: pending-legal-confirmation
request_status: UNDER_REVIEW
items:
  - data_category: newsletter_contact
    purpose_id: optional_newsletter
    decision: DELETE_IF_ELIGIBLE
    reason_reference: purpose-and-basis-review
    owner: marketing-data-owner
  - data_category: statutory_record
    purpose_id: approved-records-retention
    decision: RETAIN_PENDING_VALIDATION
    potential_exception_reference: legal-retention-review-required
    owner: records-owner
    next_review_at: null
  - data_category: support_ticket
    purpose_id: support-dispute-handling
    decision: PARTIAL_REDACTION_REVIEW
    potential_exception_reference: third-party-and-claims-review
    owner: support-data-owner
response_status: NOT_SENT
approval_status: DRAFT
```

Values `pending`, `DRAFT`, `REVIEW` are **illustrative unverified states**. Never treat this file as grounds to keep real records without confirming clauses, data types, durations, and approvals.

### 17.2. Minimization Principles for Audits

Do not store raw ID scans, medical files, or private emails in every event "for evidence". Use controlled references, data category descriptions, policy versions, decisions, and execution results. DSAR files themselves can contain highly sensitive personal data and require **their own access controls, retention limits, and deletion workflows**.

## 18. Java/Spring Boot: Never Let Code Invent Exceptions

For practice, suppose a Java 17, Spring Boot app maintains metadata tables on processing activities and rights requests. Examples below are **architectural slices**, neither standalone production code nor legal advice tools.

### 18.1. Rights and Decisions Model

```java
public enum SubjectRight {
    ACCESS,
    RECTIFICATION,
    ERASURE,
    RESTRICTION,
    OBJECTION,
    PORTABILITY,
    WITHDRAW_CONSENT,
    AUTOMATED_DECISION_REVIEW
}

public enum ItemDecision {
    FULFILL,
    PARTIAL_FULFILL,
    RETAIN_WITH_REVIEWED_EXCEPTION,
    NOT_APPLICABLE,
    NEEDS_LEGAL_REVIEW
}
```

Enums solely classify operations. Never treat `RETAIN_WITH_REVIEWED_EXCEPTION` as a valid ground without specific rules and approvals.

### 18.2. Accountability Record for a Dataset

```java
import java.time.Instant;
import java.util.UUID;

public record RightItemAssessment(
    UUID requestId,
    SubjectRight right,
    String processingActivityId,
    String dataCategory,
    ItemDecision decision,
    String exceptionLegalReference,
    String rationale,
    String approvedBy,
    Instant approvedAt,
    Instant reviewAt
) {}
```

`exceptionLegalReference` must point to a source/decision reviewed by an authorized person. Mere strings `"security"` or `"legal"` are insufficient. Fields `approvedBy` and `approvedAt` are metadata and do not verify whether the approver actually held authority.

### 18.3. Guard Checking Before Refusing or Retaining

```java
public final class RightsDecisionGuard {

    public void requireReviewedException(RightItemAssessment assessment) {
        boolean isRestrictedDecision =
            assessment.decision() == ItemDecision.PARTIAL_FULFILL
            || assessment.decision()
                == ItemDecision.RETAIN_WITH_REVIEWED_EXCEPTION;

        if (isRestrictedDecision) {
            if (assessment.exceptionLegalReference() == null
                    || assessment.exceptionLegalReference().isBlank()
                    || assessment.rationale() == null
                    || assessment.rationale().isBlank()
                    || assessment.approvedBy() == null
                    || assessment.approvedBy().isBlank()
                    || assessment.approvedAt() == null) {
                throw new IllegalStateException(
                    "Reviewed exception required before limiting a right");
            }
        }
    }
}
```

This is a **structural metadata completeness check**, not verification that the ground is legally valid. A reference can be outdated, inapplicable, or abused; rules must bind to **assessment versions and authorized approvers**, backed by review workflows and tests.

### 18.4. Response to Requester Without Exposing Internal Details

```java
import java.util.List;
import java.util.UUID;

public record RightItemResult(
    String dataCategory,
    String outcome,
    String explanation,
    String nextStep
) {}

public record SubjectRightsResponse(
    UUID requestId,
    String overallStatus,
    List<RightItemResult> items
) {}
```

A response may look like:

```json
{
  "requestId": "33333333-3333-4333-8333-333333333333",
  "overallStatus": "PARTIALLY_FULFILLED",
  "items": [
    {
      "dataCategory": "newsletter_contact",
      "outcome": "DELETED",
      "explanation": "Newsletter information has been processed as requested.",
      "nextStep": "No further action needed."
    },
    {
      "dataCategory": "statutory_record",
      "outcome": "RETAINED_WITH_REVIEWED_REASON",
      "explanation": "Certain records must continue to be stored within the scope of a verified obligation.",
      "nextStep": "Contact our privacy point of contact for explanation and review under applicable rights."
    }
  ]
}
```

This phrasing is hypothetical, used only once **outcomes and reasons are verified**. Where law limits explaining certain details, provide appropriate information without exposing others' secrets or restricted data.

### 18.5. Controller Resolving Subject from Trusted Source

```java
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/me/rights")
public class SubjectRightsController {

    private final SubjectRightsService service;

    public SubjectRightsController(SubjectRightsService service) {
        this.service = service;
    }

    @GetMapping("/{requestId}")
    public SubjectRightsResponse getStatus(
        @PathVariable UUID requestId,
        @AuthenticationPrincipal AppPrincipal principal
    ) {
        // Service must verify request belongs to subject or
        // valid representative, not merely knowing requestId.
        return service.findAuthorizedStatus(
            requestId, principal.subjectId());
    }
}
```

`SubjectRightsService` and `AppPrincipal` are illustrative types. **Never allow accessing another's DSAR status/request** by guessing request IDs. Endpoints sending data via email, download links, or webhooks must also enforce authorization checks.

## 19. Illustrative SQL: Separate Decisions per Data Item

A relational schema can store requests, items to handle, per-item conclusions, and exception review schedules.

```sql
CREATE TABLE subject_right_request (
    request_id UUID PRIMARY KEY,
    subject_reference TEXT NOT NULL,
    right_type TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ,
    status TEXT NOT NULL,
    applicable_rule_reference TEXT NOT NULL
);

CREATE TABLE subject_right_item (
    item_id UUID PRIMARY KEY,
    request_id UUID NOT NULL
        REFERENCES subject_right_request(request_id),
    processing_activity_id TEXT NOT NULL,
    data_category TEXT NOT NULL,
    source_system TEXT NOT NULL,
    decision TEXT NOT NULL,
    exception_reference TEXT,
    rationale TEXT,
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    next_review_at TIMESTAMPTZ
);

CREATE TABLE subject_right_action (
    action_id UUID PRIMARY KEY,
    item_id UUID NOT NULL REFERENCES subject_right_item(item_id),
    action_type TEXT NOT NULL,
    target_system TEXT NOT NULL,
    execution_status TEXT NOT NULL,
    completed_at TIMESTAMPTZ,
    result_reference TEXT
);
```

This schema is an **educational model**; add state constraints, decision/exception checks, identity, tenants, edit history, permissions, appropriate encryption, retention, auditing, and version-conflict handling.

### 19.1. Query Finding Exceptions Missing Approval

```sql
SELECT request_id, data_category, source_system, decision
FROM subject_right_item
WHERE decision IN ('RETAIN_WITH_REVIEWED_EXCEPTION',
                   'PARTIAL_FULFILL')
  AND (exception_reference IS NULL
       OR approved_by IS NULL
       OR approved_at IS NULL);
```

This query flags only **incomplete metadata**; it does not conclude remaining cases are lawful. Approval evidence must bind to current rule versions, processing scope, and authorized reviewers.

### 19.2. Query Finding Unconfirmed Actions

```sql
SELECT r.request_id, i.data_category,
       a.target_system, a.execution_status
FROM subject_right_request AS r
JOIN subject_right_item AS i ON i.request_id = r.request_id
JOIN subject_right_action AS a ON a.item_id = i.item_id
WHERE r.status IN ('IN_PROGRESS', 'PARTIAL')
  AND a.execution_status <> 'CONFIRMED_COMPLETE';
```

`CONFIRMED_COMPLETE` must carry clear operational meaning; never set it upon queuing a message or before recipients confirm their tasks.

## 20. Responding When Only Partial Fulfillment Is Possible

**The communication goal** is explaining **what was done, what cannot yet be done, permissible reasons, follow-on rights, and inquiry channels**. Never return a generic "Invalid request" when multiple distinct datasets exist.

Sample template content:

> We have processed your request regarding newsletter data within the scope noted in our confirmation. Certain transaction records may need to continue being stored under a specific reviewed obligation; this data is not used for newsletters. You may contact our privacy channel for applicable scope, retention periods or criteria, and ways to request review per regulations.

Official responses should replace phrases like "may" with **verified conclusions**, providing full statutory details without exposing third-party secrets. When citing specific clauses, deadlines, supervisory authorities, or refusal grounds, use references confirmed by Legal/Privacy.

### 20.1. When the Requester Is Not Yet Verified

Never send detailed data exports immediately to an unverified requester. Notify:

> To protect your information, we must verify authority to submit this request before providing a data copy. Please complete the specified verification method via our secure channel. We collect only information needed for this verification and handle it under applicable regulations.

Never use verification requests to **collect unnecessary sensitive document photos**, nor create endless loops blocking request fulfillment.

## 21. Four Scenarios Where Exceptions Are Commonly Over-Applied

### Scenario A — "We must keep invoices so we cannot delete the account"

**Problem:** An obligation to retain one record set expands into retaining all fields and continuing all purposes.

**Analysis:** Verify exact documents and durations, restrict access; delete/minimize marketing and unneeded data; separate active accounts from document archives; review when obligations end.

### Scenario B — "The document contains others' emails so no access is granted"

**Problem:** A sliver of third-party data causes blanket refusal.

**Analysis:** Check whether others' emails and identifiers can be redacted, provide in-scope portions, and explain redacted parts where appropriate.

### Scenario C — "Immutable backups mean no erasure handling"

**Problem:** Architectural constraints used as legal exceptions.

**Analysis:** Identify specific duties, backup lifecycles, protect copies from ordinary access, plan end-of-lifecycle deletion, and **reapply erasure decisions post-restore**; evaluate technical gaps to fix.

### Scenario D — "Third request this month must be abusive"

**Problem:** Gut judgment by raw count.

**Analysis:** Examine resend reasons, data changes, quality of prior replies, statutory criteria, and clarification/phasing options; never refuse without evidence.

## 22. Special Cases: Others' Rights and Protecting Secrets

Exception assessments involve not just **requester and organization** but also others' rights:

- **Third-party personal data:** mixed in emails, chats, shared docs, lists, recordings.
- **Professional secrecy, legally privileged info:** may restrict disclosing specific portions.
- **Trade secrets and intellectual property:** may require balancing under applicable rights rather than discarding all subject data.
- **Investigation / incident data:** may carry statutory conditions limiting disclosure in certain cases.
- **System security:** never export passwords, keys, tokens, or takeover-enabling details.

**The right approach is usually segmenting information**: export what the subject has a right to know and redact portions holding grounded protection needs. Others' privacy should not be invoked abstractly before trying data separation.

### 22.1. Multi-Person Data in One Record

A group photo, multi-person chat, or shared call can hold many subjects' data. Do not assume the requester "owns" the entire record; nor deny the portions they hold rights over.

Techniques include clipping segments, blurring faces/contacts, extracting scoped transcripts, aggregating, or providing descriptions under applicable law. Verify redaction actually holds and prevents re-identification via metadata.

## 23. Testing Exception Workflows and Remaining Execution

A DSAR mechanism is incomplete if it merely offers `Approve` and `Reject` buttons.

### 23.1. Test Matrix

| Scenario | Desired outcome |
| --- | --- |
| Unverified person requests dossier copy | No data leaked; proportionate verification offered |
| Subject requests deleting newsletter data and mandatory records | Stops/deletes newsletter when eligible; records assessed separately |
| Dossier holds third-party data | Redaction workflow or valid limit explanation; no blanket refusal |
| Request to fix shipping address on active order | Updates record and recipient within right scope |
| Historical invoice must preserve old value | Distinguishes historical record and proper adjustment approach |
| Legal hold covers only one evidence set | Does not lock all subject data |
| Hold ends | Re-evaluates remaining duties and runs disposition when eligible |
| Repeat request due to incomplete prior answer | Not auto-classified as abusive |
| Handling newsletter consent withdrawal | Pending jobs and senders stop using stale state |
| Partner hasn't confirmed deletion | Does not report that portion complete if duty requires confirmation |
| Old backup restored | Does not resurrect validly deleted data in live systems |
| Representative lacks authority | No data disclosed; verification handled per law |
| Document holds health data & automated decisions | Reviews special conditions and PIA/DPIA need where appropriate |
| New code adds sensitive field | Field does not auto-leak into DSAR responses or vendor payloads |
| Request partially limited | Response separates fulfilled, retained/redacted, reasons, and contact channel |
| Response deadline approaches | Alerts, escalation, and statutory procedure; never silently closed |

### 23.2. Unit Tests for the Illustrative Guard

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class RightsDecisionGuardTest {

    private final RightsDecisionGuard guard =
        new RightsDecisionGuard();

    @Test
    void cannotLimitRightWithoutReviewedReason() {
        var assessment = new RightItemAssessment(
            UUID.randomUUID(),
            SubjectRight.ERASURE,
            "order-record-retention",
            "invoice",
            ItemDecision.RETAIN_WITH_REVIEWED_EXCEPTION,
            null,
            "Potential retention obligation",
            null,
            null,
            null
        );

        assertThrows(IllegalStateException.class,
            () -> guard.requireReviewedException(assessment));
    }

    @Test
    void completeMetadataPassesStructuralGuard() {
        var assessment = new RightItemAssessment(
            UUID.randomUUID(),
            SubjectRight.ERASURE,
            "order-record-retention",
            "invoice",
            ItemDecision.RETAIN_WITH_REVIEWED_EXCEPTION,
            "verified-policy-reference",
            "Records obligation reviewed for this category",
            "authorized-reviewer",
            Instant.parse("2026-11-30T02:00:00Z"),
            Instant.parse("2027-01-01T00:00:00Z")
        );

        assertDoesNotThrow(
            () -> guard.requireReviewedException(assessment));
    }
}
```

**Point to remember:** The second test confirms only **structural metadata completeness**, not that `verified-policy-reference` is genuinely valid. In production, add integration tests with **policy registries, approver authorization, effective versions, and execution workflows**.

### 23.3. Testing Response Channels

- Responses reach only the verified subject or valid representative.
- Emails do not attach unencrypted sensitive dossiers improperly.
- Download links are scoped, expiring, unguessable, and re-check permissions on every access.
- Logs/traces never store copies of full exported dossiers.
- Redacted documents contain no text layers/metadata exposing hidden portions.
- Response language clearly conveys **fulfilled scope and grounded limitations**.
- Complaint/contact mechanisms display accurately per applicable law.

## 24. Operational Metrics and Exception Reviews

| Metric | Purpose | Note |
| --- | --- | --- |
| % requests with identified law & deadline | Avoid wrong blanket SLAs | Having timestamps does not ensure correct deadline math |
| % exceptions with clause/reason/approver | Decision quality control | Reference strings do not prove lawfulness |
| % partial responses with clear explanation | Spot over-broad refusal trends | Must inspect actual text |
| Requests stuck in verification too long | Detect friction harming rights | Never turn verification into stalling |
| Holds / exceptions past review date | Prevent indefinite data hoarding | Reviews must drive real decisions |
| % actions confirmed across systems/partners | Spot data lineage gaps | Delivery ACK does not equal deletion completion |
| Records resurrected post-restore | Test deletion durability | Requires recovery drills |
| % exports QA-checked for redaction | Protect others | Do not rely solely on preview thumbnails |
| Requests refused for technical reasons | Locate technical debt to fix | Technical hurdles are not legal exceptions |

**Never use "low refusal rate" or "fast turnaround" as the sole metric.** A fast system leaking others' data or deleting mandatory records still fails. Quality combines **accurate decisions, transparency, timeliness, and real execution**.

## 25. PIA/DPIA and System Improvements to Reduce Unnecessary Exceptions

A **Privacy Impact Assessment (PIA)** or **Data Protection Impact Assessment (DPIA)**, when triggered by law or risk, can examine:

1. Which subject rights are most vulnerable to current data architecture?
2. Which copies cannot be located/deleted/corrected due to missing data lineage?
3. Is data stored in the same table despite totally different purposes and retention limits?
4. Can staff accidentally export others' data when handling access requests?
5. Do AI systems generate inferred data or automated decisions expanding rights request scope?
6. Are legal holds or retention exceptions managed by field sets, subjects, matters, and review dates?
7. Do recipient, cloud, subprocessor, or backup flows risk obstructing rights execution?
8. Can users understand grant/refusal reasons and reach complaint mechanisms?
9. Are there ways to minimize data upfront to reduce rights-vs.-obligations conflicts?
10. Which owners manage each risk, test, and periodic review?

**Privacy by Design is not just building an intake portal after data has sprawled.** Designs should separate purposes, enforce distinct retention limits, restrict transmitted fields, tag copies, scope permissions by subject, and execute rights actions without manually resolving hundreds of exceptions.

## 26. Case Study Exercises

### Exercise 1 — Account Deletion with Remaining Document Retention Duty

**Context:** A customer canceled their account, withdrew marketing consent, and requested deleting all information. The business holds invoices required under a verified obligation, plus an email in a marketing campaign.

**Tasks:** Build a per-data decision table specifying deleted parts, bounded retained parts, owners, verification evidence, and response content.

**Hint:** Never use invoices as a pretext to keep marketing emails. Separate CRM, invoices, logs, archives, queues, and vendors; apply exact duty durations/fields, clear newsletters, and reconcile.

### Exercise 2 — Others' Data Inside a Support Record

**Context:** Customer A requests a copy of all exchanges. The ticket holds Customer B's phone number, employee names, and an assessment paragraph about A.

**Tasks:** Identify areas needing third-party rights review, redaction approaches, and why blanket refusal is wrong.

**Hint:** Isolate A's data portions, review valid rights/secrets, redact B's info where needed, assess whether commentary on A falls within rights, and test exported files.

### Exercise 3 — Request to Edit Historical Data

**Context:** A user wants to replace the address on all old invoices with their current address. Invoices recorded the accurate address at issuance and carry document-integrity rules.

**Tasks:** Distinguish updating current data, correcting inaccurate info, and preserving originals; propose a response.

**Hint:** Review document obligations, never overwrite accurate history into falsehood; update current address and consider addenda/rectifications where true errors exist under law.

### Exercise 4 — Immutable Backups

**Context:** Primary database deleted records upon request. 30-day immutable backups still hold the data; a backup restore is used in a staging/test environment.

**Tasks:** Analyze risks, obligations, and technical controls.

**Hint:** Never treat backups as automatic exceptions; enforce access controls, backup lifecycles, post-restore policies, and deletion-decision lists; never use real out-of-scope data in test environments.

### Exercise 5 — Objecting to Marketing Activities

**Context:** A user objects to email ads yet the system keeps scheduled jobs running and replies "ongoing business interests".

**Tasks:** Analyze boundaries between direct marketing and other purposes, sender duties, and verification steps.

**Hint:** Check rights under applicable law, stop objected activities, reconcile queues/vendors, and avoid using generic "already scheduled" excuses to continue.

### Exercise 6 — Vendor Has Not Confirmed Deletion

**Context:** DSAR deleted from primary DB and sent delete requests to a partner. The partner hasn't ACKed yet the system reports `COMPLETED`.

**Tasks:** Design task states and truthful responses; list needed data lineage checks.

**Hint:** Separate `SENT`, `ACCEPTED`, `CONFIRMED_COMPLETE`, `FAILED`, with retries/escalation; never promise completion when evidence is lacking.

### Exercise 7 — Request from a Representative

**Context:** Someone knowing a learner's email and birth date requests exporting dossiers, claiming to be a parent.

**Tasks:** Detail suitable representative verification steps, bounds on data collected for verification, and risks of wrongful disclosure.

**Hint:** Knowing basic info does not confer authority; verify per law and risk, avoid excessive document demands, and protect children's data.

### Exercise 8 — Research Using Personal Data

**Context:** An analytics team wants to keep full identified profiles indefinitely for "research" and deny all deletion requests.

**Tasks:** List conditions requiring verification before invoking exceptions and less intrusive alternatives.

**Hint:** Verify whether research genuinely meets statutory scope, which rights carry limiting conditions, necessity, and safeguards; prefer aggregated or truly anonymized data if goals allow.

## 27. Pre-Closure Checklist for Requests with Limits or Exceptions

- [ ] Identified exact **right**, subject, organizational role, applicable law, and deadline.
- [ ] Verified subject/representative proportionately; avoided collecting excess ID info.
- [ ] Decomposed request across **activities, datasets, systems, copies, and recipients**.
- [ ] Identified independent purposes/bases per data category; avoided one blanket label.
- [ ] Every exception carries a **verified clause/condition**, approver, and specific rationale.
- [ ] Assessed necessity and narrow scope; avoided turning one invoice exception into keeping the entire account.
- [ ] Evaluated **partial fulfillment, redaction, processing restriction, or rectification**.
- [ ] Protected others' rights and data when providing copies.
- [ ] Refused to treat technical hurdles, backups, or staffing shortages as legal exceptions.
- [ ] When considering excessive/unfounded claims, checked legal criteria and evidence; avoided gut refusals.
- [ ] Defined retention/deletion plans and legal-hold release reviews if applicable.
- [ ] Reviewed queues, logs, archives, analytics, backups, recipients, and subprocessors within right scope.
- [ ] Verified real technical actions rather than equating queued with completed.
- [ ] Prevented deleted data from resurrecting post-restore/replication.
- [ ] Responded to the right person, right channel, on time, explaining fulfilled parts/limits per applicable duties.
- [ ] Guided users on follow-on request or complaint/review channels where required by rules.
- [ ] Minimized, protected, and retention-bounded decision/audit dossiers.
- [ ] Involved Legal/Privacy and PIA/DPIA for complex or high-risk cases where needed.
- [ ] Set review triggers when retention periods, matters, purposes, or rules change.

## 28. Summary

1. **Subject rights are not always absolute**, yet limits or exceptions apply only when **specific rules and conditions** permit.
2. **Never refuse an entire request because one portion falls under an exception.** Decompose by right, purpose, field, and system; fulfill remaining portions.
3. **Others' rights, statutory records, research, public tasks, and sensitive data** require grounded balancing and narrow scoping, never a default refusal list.
4. **Backups, missing tools, and distributed data are operational design problems**, not automatic legal exceptions; solve with data lineage, retention, and restore controls.
5. **Execution and transparency go together:** answer on time, state outcomes and permissible reasons, verify recipients, and store minimal evidence.
6. **Privacy by Design prevents future conflicts:** separate data by purpose, minimize collection/exposure, manage retention, and pre-build subject rights workflows.

> **Question to ask before every right-limiting decision:** "Which rule permits limiting *this right* on *this dataset* for *this purpose and circumstance*; can we fulfill **remaining parts** while still protecting obligations and others' rights; who approved, when must it be reviewed, and how will the requester be informed?"
