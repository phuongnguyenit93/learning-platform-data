# Financial Data

## Lesson objectives

In the **Data Classification** chapter, financial data must be evaluated for both information disclosure potential and the potential to cause discrepancies in assets, payment obligations, or business decisions. A tampered balance can cause severe consequences even if no one steals data by reading it. A duplicated payment instruction can lose money even when the transport channel is encrypted.

This lesson focuses on security requirements design: identifying financial data, assessing risks, defining architectural boundaries, and writing concrete, measurable, verifiable requirements across the development lifecycle. After this lesson, learners can:

- Distinguish categories of financial data and related assets.
- Classify by confidentiality, integrity, availability, and business impact.
- Specify controls for authentication, authorization, transaction processing, data protection, logging, and recovery.
- Link requirements to risks, owners, enforcement components, and test criteria.

## 1. Identifying financial data properly

### 1.1. Concept and scope

**Financial data** is information that reflects or supports establishing value, assets, obligations, cash flows, and payment activities of individuals or organizations. This data can take the form of business records, documents, exchanged messages, report sets, or analytical information.

Common examples:

- Account balances, limits, accounts receivable, accounts payable.
- Transfer instructions, payment transactions, refunds, and processing results.
- Invoices, unit prices, discounts, contracts, and payment details.
- Payroll, bonuses, deductions, and salary receiving accounts.
- Revenue, expenses, budgets, forecasts, and financial plans.
- Journal entries, transaction ledgers, reconciliation records, and approval evidence.
- Beneficiary information, bank accounts, and transaction reference IDs.

Not all data in a financial system shares the same properties. Public currency codes differ from customer balances; approved public reports differ from unpublished forecasts.

A dataset can also simultaneously be financial data, personal data, and sensitive business data. When labels overlap, satisfy the requirements applicable to every dimension rather than picking one label and ignoring the rest.

### 1.2. Distinguishing business data from privilege-granting secrets

Account numbers and transaction IDs are typically identifying or reference information. They should not be used as proof that a caller has permission to access data or request money transfers.

Passwords, access tokens, API keys, signing keys, and payment-connection authentication secrets are a related asset group with a different function: they can grant permission to read data or execute financial actions. Classify and protect them separately, and state clearly which data they permit acting upon.

For example, masking an account number in the UI does not compensate for an administrative token capable of exporting the entire transaction history.

## 2. Data categories and typical impacts

| Data category | Examples | Prominent risks |
| --- | --- | --- |
| Financial values and state | Balances, limits, paid amounts | Unauthorized modification alters assets or spending rights |
| Payment instructions | Amount, currency, payee, destination account | Changing payee, inflating amount, duplicate or mistimed submission |
| Transaction history | Timestamp, memo, counterparty, result | Exposure of personal or business activity; altering trails to conceal fraud |
| Accounting and reconciliation records | Journal entries, discrepancies, vouchers | Wrong reports, missed transactions, unexplained variances |
| Personnel finance | Salary, bonuses, deductions | Exposure of personal income; tampering with salary bank account |
| Unpublished corporate finance | Forecasts, budgets, M&A plans | Exposure of strategy or competitively valuable information |
| Published reporting data | Reports approved by owner for release | Must protect official version from replacement or spoofing |
| Financial service access data | Tokens, connection keys, auth secrets | Unauthorized reads or transactions within granted scope |

Payment information may carry specialized requirements depending on payment method, contracts, and applicable regions. Design teams must verify actual obligations with the responsible units. Do not assume a single legal requirement, retention period, or specific standard applies to all financial datasets.

## 3. Classifying by confidentiality, integrity, and availability

### 3.1. Confidentiality

Ask: if unauthorized parties learn this data, what can they infer or exploit?

- Transaction history can reveal income, habits, suppliers, and business relationships.
- Payroll can expose sensitive details about individual employees.
- Unpublished revenue forecasts can affect strategy and negotiations.
- A sufficiently large transaction set can aid targeted fraud even if individual records seem low-sensitivity.

Replacing names with customer IDs does not guarantee data is anonymous. Timestamps, amounts, transfer memos, or rare attribute combinations can still enable identity linking.

### 3.2. Integrity

Ask: if data is modified, inserted, deleted, swapped, or processed repeatedly, which assets and decisions are affected?

For financial data, integrity also encompasses:

- Correct amount and currency.
- Correct payer, payee, and destination account.
- Correct state and state transition sequence.
- Correct linkage among request, approval, execution, and reconciliation.
- No unintended duplicate recording or execution of a business action.
- Traceability of valid adjustments.

A structurally valid record can still be invalid in business terms. For example, a positive amount and an existing destination account do not prove the user is permitted to pay that item.

### 3.3. Availability

Ask: when data or data-processing services are unavailable, what is delayed and for how long is acceptable?

- Inability to read balances can block users from making decisions or transactions.
- Inability to process payments can impact customers and cash flow.
- Inability to access reconciliation data can prolong variance detection.
- Inability to access historical reports may be less urgent than a payment outage, depending on operations.

Availability does not mean continuing payments when it is unknown whether a prior transaction succeeded. Under uncertain state, holding the transaction pending reconciliation may be preferable to automatically resending it.

### 3.4. Example classification matrix

| Dataset | Confidentiality | Integrity | Availability | Primary rationale |
| --- | --- | --- | --- | --- |
| Pending payment instructions | High | Very high per illustrative internal scale | High | Wrong payee or duplicate execution can cause monetary loss |
| Detailed payroll | High | High | Per pay cycle | Income exposure or payee tampering affects employees |
| Transaction ledger establishing obligations | High per reader scope | Very high per illustrative internal scale | High | Discrepancies cascade into balances and reconciliation |
| Unpublished financial forecast | High | High | Per decision deadline | Exposure or inaccuracy disrupts business plans |
| Approved public report | Published values need not be secret | High | Per delivery commitment | Must ensure readers receive the exact official version |

These labels are study examples. Organizations need a consistent impact scale and criteria based on damage magnitude, affected parties, correctability, and recovery time. Never infer classification solely from table names or file extensions.

## 4. Classification by context and aggregation level

### 4.1. Classifying to the enforceable level

A table may contain both low-sensitivity reference IDs and sensitive payment details. Classification may be needed at several levels:

- **Dataset:** entire transaction ledger, payroll, or report set.
- **Record:** transaction of one customer or entity.
- **Data field:** destination account, amount, memo, approver.
- **Output:** screen, API, export file, and aggregate report.
- **Action:** view, edit, approve, execute, download, or share.

Granular classification is useful when it leads to clear enforcement rules. Without safe field-separation mechanisms, protect the entire object at a level matching its sensitive fields.

### 4.2. Aggregation and inference

A single amount may identify no one, yet a time series of transactions can identify a person or reflect business secrets.

Aggregate reports are also not automatically safe. A group with only one employee can expose income even without displaying names. Two reports with nearly identical filters can allow deducing an individual value by subtraction.

Report protection requirements must specify:

- Who may view which data groups.
- Permitted filters and analytical dimensions.
- Conditions for suppressing overly small groups or restricting queries.
- How to assess linkability and inference across multiple outputs.

Do not rely solely on deleting names and assume data is safe to share broadly.

## 5. Profiling data for security requirements

A financial data record must be sufficient to scope controls without placing real data into design documentation.

| Field | Questions to answer |
| --- | --- |
| Name and purpose | What business workflow does the dataset support? |
| Owner | Who decides purpose, access rights, and impact level? |
| Subjects and scope | Which customers, employees, legal entities, or units does data belong to? |
| Sensitive fields | Are there amounts, destination accounts, payment details, or personal data? |
| Source and authoritative source | Where does data originate, and which record establishes official state? |
| Labels and rationale | What are confidentiality, integrity, and availability impacts? |
| Flows and copies | Which APIs, queues, data stores, reports, and backups does it traverse? |
| Permissions and actions | Who may view, edit, approve, execute, and export? |
| Retention and end-of-life | Why is it kept, and when is it reviewed, deleted, or archived? |
| Recovery and reconciliation | How is consistent state recovered, and who handles discrepancies? |
| Risks and evidence | Which requirements mitigate which risks, and where is verification? |

Abbreviated example record:

```yaml
dataAssetId: payment-instructions-production
purpose: approved-supplier-payment
businessOwner: treasury-owner
technicalOwner: payment-platform-team
scope:
  organization: example-company
  environment: production
sensitiveFields:
  - beneficiaryAccount
  - amount
  - currency
  - paymentReference
authoritativeRecord: payment-ledger
impact:
  confidentiality: high
  integrity: critical
  availability: high
permittedActions:
  preparer: [create-draft, submit]
  approver: [review, approve]
  executorService: [execute-approved-instruction]
retentionPolicyReference: FIN-DATA-RETENTION
riskReferences:
  - R-FIN-01
  - R-FIN-02
  - R-FIN-03
```

This is a descriptive template, not a product configuration. Retention policy references must resolve to concrete rules before implementation, rather than remaining a label with no accountable owner.

## 6. Tracking data across the entire lifecycle

A control works only where it is enforced. Database encryption does not stop an application-authorized user from downloading a CSV file containing all transactions.

```text
User or source system
             |
             v
Ingestion API -> Auth, authorization, business validation
             |
             v
Transaction record -> Approval -> Payment execution
             |                         |
             |                         v
             +-----------------> Result reconciliation
             |
             +-> Queues, events, dead-letter queues
             +-> Reports, analytics stores, exports
             +-> Logs, traces, support tools
             +-> Backups and recovery environments
```

At every point, ask:

1. Which data fields are truly needed?
2. Which identities can read or modify?
3. Are any new copies created?
4. Is protection commensurate with source data?
5. How long are copies kept and how are they deleted?
6. Is evidence sufficient if data leaks or a transaction goes wrong?

Commonly missed locations include export files on user devices, error message payloads, URL parameters, data in support systems, error-handling queues, and analytics replicas.

Development or test environments do not automatically reduce the sensitivity of copied production data. Prefer synthetic data or datasets processed and evaluated appropriately for test purposes.

## 7. Authentication, authorization, and separation of duties

### 7.1. Object- and action-level authorization

A generic role like "finance staff" is usually insufficient. Permissions may depend on:

- Legal entity, unit, customer, or account portfolio.
- Specific action: view, create, edit, approve, execute, reconcile, export.
- Amount, currency, transaction type, and state.
- Relationship between preparer and approver.
- Authentication strength and session conditions.
- Effective time or delegation period.

Checks must execute on the trusted enforcement side. Hiding an "approve" button in the UI does not replace API authorization checks.

In multi-tenant systems, knowing a transaction ID must not grant read access to that transaction. Queries and operations must be bound to the authenticated subject's scope.

### 7.2. Separating preparer and approver

Separation of duties reduces the risk of one person creating and authorizing a payout by themselves. Specifications must state:

- Which transaction types or thresholds require an independent approver.
- Which roles cannot simultaneously execute a chain of actions.
- How delegation, substitutions, and emergency accounts are handled.
- How to prevent one individual from using multiple accounts to satisfy the rule alone.
- Evidence showing the exact content that was approved.

Do not simply compare two usernames and assume two independent people. The relationship between identities and accountable individuals must be managed.

### 7.3. Approvals must bind to exact content

Suppose an approver authorizes 12 million VND for payee A. If the preparer can change it to 120 million VND or payee B while keeping the "approved" status, the workflow loses its security meaning.

Requirements should stipulate:

- Approval binds to a specific version of the payment instruction.
- The version covers critical fields such as amount, currency, payee, and destination account.
- Modifying critical fields invalidates the prior approval and requires re-approval.
- The execution component uses only the approved version.
- State checks and transitions must protect against concurrent modification races.

Version identifiers and suitable concurrency controls can be used. Storing a hash of the data alone does not establish valid approval if someone with data-edit rights can also alter both the hash and the approval trail.

## 8. Protecting transaction processing integrity

### 8.1. Representing monetary amounts accurately

Requirements must specify:

- Amounts always bind to a currency.
- Use representations with precision and range matching business needs.
- Define rounding rules at every step requiring rounding.
- Define storage units, display units, and conversion rules.
- Reject values outside permitted domains.

Binary floating-point numbers are typically unsuitable for accurately representing decimal money values requiring reconciliation. Integers in minor units or exact decimal types may be used, depending on the model. Do not assume all currencies have two decimal places.

Time must also be specified: event timestamp, timezone, business date, and reconciliation period are not always synonymous. A transaction crossing daily cutoff must be assigned to the proper period per published rules.

### 8.2. Preventing duplicate processing

Clients may retry requests on disconnect. Queues may redeliver messages. A timed-out call does not prove a transaction was not executed.

Idempotency requirements must specify:

- How a business intent is identified.
- Scope of the idempotency key, e.g., by organization and action type.
- Retention window for anti-replay records.
- Handling when the same key arrives with different content.
- Consistency when multiple duplicate requests arrive concurrently.

For example: retrying the same valid payment intent must return the same processing reference or current state rather than creating an additional payment. If the same idempotency key arrives with a changed payee or amount, the system must reject it per defined rules.

Do not promise "exactly once" across an entire distributed system solely because an idempotency field exists. Commitments must tie to specific steps, state stores, retry mechanisms, and payment-partner interfaces.

### 8.3. State and reconciliation

An illustrative flow:

```text
Draft -> Submitted -> Approved -> Executing
                                     |
                                     +-> Succeeded
                                     +-> Confirmed failed
                                     +-> Undetermined outcome -> Reconcile
```

Never allow arbitrary transitions from any state to any other state. If the outcome from a partner is unknown, marking it failed and creating a new transaction can cause double payment.

Reconciliation must detect variances between internal intent, execution records, and external results. Resolving variances needs an accountable owner, reason, and audit trail. Never edit balances directly to "match reports" without an approved adjustment workflow.

Finalized financial records typically require traceable adjustment entries rather than untracked direct edits. Exact adjustment mechanics depend on the business model; not every system is a general ledger.

## 9. Protecting confidentiality and minimizing copies

### 9.1. Encryption and key-usage permission management

Identify which data is protected in transit, at rest, and in copies. Encryption must be paired with key management and authorization; anyone permitted to decrypt can still read data.

Requirements must clarify:

- Which components may decrypt and for what purpose.
- How environments, customers, or data domains are isolated when needed.
- Where plaintext appears, including memory, temporary files, and diagnostic tools.
- How keys are recovered alongside data throughout retention.
- How anomalous access is detected or investigated.

Do not invent custom encryption algorithms. Design requirements should specify approved mechanisms and how integration is verified.

### 9.2. UI masking, identifier replacement, and aggregated data

| Measure | Purpose | Limitations to remember |
| --- | --- | --- |
| UI masking | Display only part of an account or sensitive field | Does not protect the full value if the API still returns it |
| Field-level authorization | Supply only fields needed for the action | Must apply across API and export paths |
| Tokenization | Replace raw values with controlled references | Mapping store or reverse-lookup service remains a sensitive asset |
| Encryption | Protect content against parties lacking decryption capability | Does not replace user controls and application permissions |
| Aggregation | Reduce granularity for reporting purposes | Can still leak via small groups or multiple queries |
| Synthetic data for testing | Reduce use of real data | Must ensure real data is not accidentally regenerated or included |

Hashing account numbers or a predictable value set does not make it anonymous. If attackers can test candidate values or link with other sources, identifiability may remain.

### 9.3. Controlling data exports

Permission to view a transaction does not implicitly include permission to download all transactions. For export files, specify:

- Record and field scope per role.
- Approval conditions for bulk exports when appropriate.
- Identity and access lifetime for the file.
- Revocation or expiration mechanisms for download paths.
- Logs of who exported, what scope, and how many records.
- Rules for retaining and deleting managed copies.

Time-limited download links are insufficient if anyone obtaining the link can download. Explicitly define sharing capability and corresponding authentication conditions.

## 10. Logging and audit evidence

### 10.1. Separating transaction content from technical logs

A transaction audit event may need:

- Actor subject, role, and granted scope.
- Transaction ID, version, and request correlation ID.
- Action, before-and-after states, result.
- Timestamp and source system.
- Approver, adjustment reason, and business reference.

It is unnecessary to log full bank accounts, transfer memos, or tokens in every log line to achieve traceability. Reference IDs can be used so authorized personnel look up original data through a separately controlled path.

Transaction ledgers serving as the business source of truth and technical logs serve different purposes. An "HTTP 200" log line does not prove a payment succeeded; a business record likewise does not supply complete evidence of who changed an access policy.

### 10.2. Protecting audit trails

Requirements must state who can read, who can write, and who can administer the evidence store. Transaction-processing applications should not unilaterally delete trails to conceal their own actions.

Specify:

- Mandatory events and completeness reconciliation methods.
- Protection against unauthorized modification or deletion.
- Time synchronization and cross-component event correlation.
- Alerts when logging is interrupted or anomalous exports occur.
- Retention period per purpose and actual obligations.
- Behavior when mandatory evidence cannot be written for each action.

Do not apply a blanket "always proceed" or "always halt" rule to every logging failure. For critical financial operations, decide explicitly whether to block, queue, or use an approved fallback evidence store; criteria must be tested according to impact level.

## 11. Translating risks into verifiable requirements

### 11.1. Specification formula

A good requirement can follow this structure:

> Subject + applicable condition + mandatory behavior + limit or rule + acceptance evidence.

Insufficiently clear statement:

> Financial data must be strictly protected.

Clearer statement:

> The transaction read API must determine organizational scope from the authenticated identity, verify permission on the transaction, and return only fields permitted for that role. Altering transaction IDs or organization parameters must not expand access scope.

From this requirement, construct test cases for valid users, unauthorized users, cross-organization transactions, and restricted fields.

### 11.2. Illustrative requirement set

Context: a supplier payment system with preparers, independent approvers, an execution service, and partner connections. The time thresholds below are **study assumptions**, needing owner approval and adjustment to actual design.

| ID | Risk | Requirement | Acceptance criteria |
| --- | --- | --- | --- |
| FIN-REQ-01 | R-FIN-01: out-of-scope transaction read | Every API reading, searching, and exporting transactions must verify organization from trusted identity and asset-level permissions | Swapping IDs, organization params, or filters returns no data from other organizations; valid cases still succeed |
| FIN-REQ-02 | R-FIN-02: self-creating and self-approving payouts | Controlled transactions must be approved by someone independent of the preparer; approval rights bind to scope and limits | Preparer cannot self-approve; insufficient limits and invalid identities are rejected |
| FIN-REQ-03 | R-FIN-03: editing content after approval | Approvals must bind to versions; changing amount, currency, or destination account invalidates approval | Altering critical fields then invoking execution is blocked until re-approved; test concurrent requests too |
| FIN-REQ-04 | R-FIN-04: duplicate processing | A payment intent with an idempotency ID must create only one internal execution record within design scope and lifetime; different content with the same ID is rejected | Sequential retries, concurrent calls, and retries after timeout create no extra execution intent; external behavior tested separately |
| FIN-REQ-05 | R-FIN-05: wrong monetary values | Amount and currency must be validated for domain, precision, limits, and rounding rules before transitioning to executable state | Boundary cases, currencies with differing precisions, oversized values, and bad formats follow rules |
| FIN-REQ-06 | R-FIN-06: leakage via side paths | Logs, traces, and API errors must not contain tokens, full accounts, or payment details outside the approved field list | Seed marker data across success and error cases; inspect in-scope outputs for absence of prohibited values |
| FIN-REQ-07 | R-FIN-07: unauthorized bulk export | Exports contain only records and fields within approved permissions; download path binds to requester and expires after 15 minutes | Other users, out-of-scope requests, and expired links cannot download; logs record scope and record count |
| FIN-REQ-08 | R-FIN-08: missing or tampered trails | Create, edit, approve, execute, adjust, and permission-change actions must emit audit events; runtime identity lacks rights to edit or delete stored events | Reconcile test cases against events; verify runtime privileges cannot alter or delete evidence |
| FIN-REQ-09 | R-FIN-09: missed undetermined state | Transactions with unknown partner outcome must enter a dedicated state, never auto-submit a new payout, and enter reconciliation within 5 minutes | Simulate partner success with lost response; no new payout created and reconciliation item appears on time |
| FIN-REQ-10 | R-FIN-10: recovery causes wrong or duplicate transactions | Post-recovery, the system must reconcile sent states and partner results before allowing resends of undetermined transactions | Drill with in-flight transactions proves they do not revert to re-sendable state prior to discrepancy resolution |
| FIN-REQ-11 | R-FIN-10: excessive outage | In the designed region-loss scenario, restore access to priority dataset within RTO 60 minutes, RPO 5 minutes; process discrepancies per procedure before reopening payout functions | Measure times, data milestones, and reconciliation results; do not assume restoring a replica suffices to open payments |
| FIN-REQ-12 | R-FIN-11: residual permissions | Upon receiving a confirmed permission revocation event, approval and export rights of the revoked subject must expire within 10 minutes across in-scope paths | Test active sessions, tokens, and unfinished export jobs per policy; no out-of-scope actions continue past deadline |

For FIN-REQ-04 to be complete upon implementation, specify anti-replay retention window and handling for retries past expiration. For FIN-REQ-11, a 5-minute RPO is not a license to ignore 5 minutes of financial transactions; transactions that may have completed externally must be reconciled and resolved before proceeding.

Each requirement needs an owner and enforcement components. For instance, FIN-REQ-01 involves the API gateway and business service; FIN-REQ-03 involves the state store and execution service; FIN-REQ-10 involves operations, data, and partner integration.

## 12. Retention, deletion, and recovery

### 12.1. Purpose-driven retention policy

Do not pick one retention period for all data merely because it is financial. Distinguish:

- Vouchers and records needed to establish, reconcile, or investigate transactions.
- Temporary exports, caches, and intermediate data.
- Technical logs and audit events.
- Data used for analytics.
- Backups and recovery copies.

Each group needs a purpose, duration or ending condition, accountable owner, and exception handling. Data retention obligations or hold requests for an incident must be established through an authorized workflow.

Temporary export files need not be kept long merely because their source is financial data. Conversely, never delete records requiring retention just to simplify deletion requirements in another system.

### 12.2. Deletion must consider copies

Deleting primary records does not automatically delete data in analytics warehouses, exports, support systems, and backups. Specifications must clarify:

- Which copies can be deleted immediately.
- Which copies expire on a controlled cycle.
- How access is restricted while retained.
- How deleted data is handled when restoring older backups.
- Evidence of completion within managed scope.

If using cryptographic erasure, fully evaluate key relationships, key copies, and remaining plaintext copies. Never treat deleting a key reference as proof that all data is unrecoverable.

### 12.3. Business-consistent recovery

**RTO** is the recovery time objective; **RPO** is the acceptable data loss objective, typically expressed as a time interval. These objectives must tie to scenarios, scope, and measurement milestones.

For payments, restoring the database is insufficient. Also recover or reconcile:

- Approved intents and versions authorized for execution.
- Transactions sent without responses yet.
- Outcomes at the payment partner.
- Events remaining in queues and anti-replay records.
- Audit evidence, decryption keys, and permissions needed for recovery.

Reopening service with stale state can cause externally completed transactions to be resent. Recovery procedures must include criteria for reopening asset-altering functions, not merely verifying the application starts up.

## 13. Practice scenario: changing bank account after approval

A system lets staff prepare a supplier payout. The manager approves the amount and payee. Afterward, the preparer edits the destination account on the supplier profile. The execution service reads the latest account and transfers funds without requiring re-approval.

### 13.1. Risk analysis

- Critical data items are destination account, instruction version, and approval evidence.
- The violated boundary lies between approved content and actually executed content.
- Strong authentication and transport encryption do not prevent this flaw because the user may still act within valid permissions.
- A log stating only "paid" is insufficient to explain which account was approved.

### 13.2. Requirements to add

1. The payout's destination account must be captured inside the instruction version submitted for approval.
2. Changing the supplier profile must not automatically alter content of an already-approved payout.
3. If business requires updating the payout's destination account, the prior approval must expire.
4. The execution service must verify version and state at execution authorization time.
5. Audit trails must link preparer, approver, version, and actual destination account via protected references.
6. Changes to beneficiary details must carry separate controls commensurate with risk.

### 13.3. Test criteria

- Approve payout then change supplier account: payout does not silently transfer to the new account.
- Edit the payout version directly after approval: must require re-approval or be rejected.
- Send concurrent edit and execute requests: unapproved content is never executed.
- Inspect evidence: able to trace approved content and executed content without exposing full accounts to everyone reading logs.

## 14. Common classification and specification errors

| Error | Consequence | Improvement |
| --- | --- | --- |
| Treating financial data purely as a confidentiality issue | Misses fraud, balance tampering, and duplicate payments | Independently evaluate confidentiality, integrity, and availability |
| Labeling by table name | Misses sensitive fields in shared tables | Track actual data, outputs, and actions |
| Using transaction ID as access permission | Anyone knowing or guessing the ID reads others' data | Verify subject and permissions on each object |
| Controlling only UI buttons | APIs can be called directly to bypass workflows | Enforce authorization and state on the trusted side |
| Encrypting yet granting overly broad read rights | Valid users or services still pull excessive data | Restrict permissions by scope and purpose |
| Treating every timeout as a failure | Resends completed transactions | Have an undetermined state and reconciliation mechanism |
| Approving then allowing arbitrary edits | Payout differs from approved intent | Bind approval to version and critical fields |
| Logging full requests | Creates another uncontrolled financial data store | Filter fields and test error paths too |
| Copying production for testing | Expands data exposure surface | Use synthetic data or suitably processed datasets |
| Restoring data and immediately reopening payments | Can duplicate or drop transactions | Reconcile internal and external state before reopening |

## 15. Self-check exercises

### Exercise 1: classifying a dataset

A report contains employee ID, department, net salary, bank account, and total cost per department. Determine:

- Which fields require confidentiality and from whom.
- Which fields have high integrity sensitivity.
- Which outputs may be provided to department managers.
- Risks when a department has only one employee.
- Which copies must be brought into control scope.

**Hint:** departmental aggregation does not automatically eliminate individual salary inference. Salary receiving accounts and amounts need control for both viewing and modifying. Export files and report-generation logs must also be examined.

### Exercise 2: rewriting a vague requirement

Rewrite the statement:

> Only authorized people may use payment data.

A verifiable answer must specify who, which organizational scope, which action, which fields, which states, and denial evidence.

**Hint:** separate permissions for viewing, exporting, editing payees, approving, and executing. Someone permitted to view data does not automatically hold all remaining permissions.

### Exercise 3: handling undetermined results

An application sends a transfer instruction and then times out. The partner may have processed it, yet the application does not know. Should it automatically create a new transaction?

**Hint:** rely on transaction references, anti-replay mechanisms, and partner lookup interfaces. Maintain undetermined state, query, or reconcile per procedure; never infer from a timeout that money was not transferred.

## 16. Post-classification requirement profile template

```text
Data asset:
  Supplier payment instructions in production.

Objectives:
  Execute only exact content approved by an authorized person.
  Avoid exposing payment details outside necessary scope.
  Enable recovery and reconciliation when processing state is undetermined.

Classification:
  Confidentiality: high per organizational scope.
  Integrity: critical because it can alter assets.
  Availability: per payment deadlines and recovery scenarios.

Risks:
  R-FIN-01: reading data out of scope.
  R-FIN-03: changing content after approval.
  R-FIN-04: duplicate execution.
  R-FIN-10: inconsistent state recovery.

Enforcement components:
  API and authorization service.
  Instruction version store and approval evidence.
  Execution service, queues, and partner integration.
  Audit system and reconciliation workflow.

Linked requirements:
  FIN-REQ-01, FIN-REQ-03, FIN-REQ-04, FIN-REQ-08, FIN-REQ-10.

Evidence:
  Cross-organization access tests.
  Post-approval edit and concurrency tests.
  Retry and lost-response tests.
  Recovery drill with external reconciliation.

Owners:
  Payment business owner and relevant platform teams.

Acceptance conditions:
  Meet criteria for each requirement.
  Limits and residual risks are recorded with accountable owners.
```

A useful classification result must lead to actionable decisions: who may do what with which data, which invariants must hold, how the system must behave on failure, and what evidence proves those requirements are met.
