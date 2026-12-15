# Money and Transaction Assets

## 1. Why Must Money and Transactions Be Identified as Dedicated Assets?

In a tuition payment application, a single number in a database can determine whether a learner has paid, whether a course is unlocked, and how much money can be refunded. A small change in amount, currency, recipient, or status can cause major business consequences even while the system runs normally from a technical standpoint.

**Money and transaction assets** include value that can be misappropriated or misused, records describing rights and obligations tied to that value, functions capable of moving value, and evidence used for confirmation, reconciliation, investigation, and recovery.

Properly identifying this asset group turns goals like "no lost funds," "no improper refunds," or "no double charges" into concrete requirements. You must know which object is the authoritative basis for recording, who may create or alter transactions, where external results are received, and what evidence confirms a transaction was processed.

This lesson uses a course-selling platform as an example: learners place orders, pay via an external provider, the system unlocks learning access after confirmation, and authorized staff process refunds. The rules and figures below are illustrative assumptions for security design, not the default workflow of every payment provider.

## 2. Assets Are Not Just Balances or a Transactions Table

### 2.1. Four Groups to Examine Together

| Group | Examples | Why It Has Value |
| --- | --- | --- |
| Value and entitlement to value | Available balance, collected tuition, refundable amount, credits for purchasing courses | Can be used, misappropriated, or misallocated. |
| Business records | Orders, payment intents, transaction ledger, refund records, processing states | Determine how the system interprets obligations and financial outcomes. |
| Value-movement capabilities | Payment APIs, refund approvals, recipient changes, payout account configuration | Anyone controlling the function can cause impact without directly editing balances. |
| Evidence and control tools | Provider results, reconciliation reports, audits, integration keys, recovery copies | Needed to verify sources, detect discrepancies, and restore trustworthy states. |

A system that does not hold money directly still processes critical assets. For instance, a "paid" status can unlock course access, while a refund command can cause a provider to transfer money outward. Having funds reside at another institution does not remove responsibility for protecting the application's decisions and messages.

### 2.2. Identifying Different Representations of the Same Value

A transaction can appear in many forms: user request, application order, outbound provider request, result notification, ledger entry, reconciliation report, and backup data.

These representations do not necessarily share the same update timing or authority level. A browser response does not prove the provider collected money. Local status may also temporarily fail to reflect external outcomes if notifications arrive late or are lost.

Therefore, asset inventorying must state **which data is authoritative for which decision**, rather than applying a single "single source of truth" label to the whole system without distinguishing scope.

## 3. Illustrative Asset Inventory

| ID | Asset | What Needs Identification | Consequence When Compromised |
| --- | --- | --- | --- |
| A-MONEY-01 | Order receivable amount | Items, confirmed price, valid adjustments, amount, currency, buyer | Underpaid yet recorded as paid; wrong amount or wrong order charged. |
| A-MONEY-02 | Collection transaction and proof of collection | Internal transaction ID, provider ID, outcome, amount, currency, receiving account | Forged collection record, duplicate recording, or crediting the wrong order. |
| A-MONEY-03 | Refundable amount and refund orders | Eligible collected amount, confirmed refunds, pending holds, recipient, approver | Over-refunding, duplicate refunds, or transferring to the wrong person. |
| A-MONEY-04 | Movement ledger | Entries or events designed as basis, links, and adjustments | Lost history, wrong balances, inability to explain discrepancies. |
| A-MONEY-05 | Cash-flow permissions and configuration | Create, approve, execute permissions; receiving accounts; business-unit mappings | Privilege takeover to redirect funds or self-approve actions. |
| A-MONEY-06 | Integration credentials | Service identities, keys, tokens, and source-verification settings | Request forgery, reading data, or issuing commands with platform privileges. |
| A-MONEY-07 | Reconciliation evidence and audits | Source-verified results, reports, actor trails, correlation IDs | Failure to detect discrepancies, inability to trace changes, or wrong conclusions. |
| A-MONEY-08 | Recovery data | Transaction copies, ledger, processing states, deduplication info, and dependencies | Replaying transactions, losing committed states, or restoring broken relationships. |

Internal credits, redeemable vouchers, or purchased access rights may also require inventorying. Their value, convertibility, and abuse consequences must be defined per business logic rather than assuming they behave identically to funds collected via an external provider.

Payment data can contain personal data and technical secrets. Real payment details, real account numbers, or integration keys need not be placed in classification documents to prove assets were identified. Describe data types, relationships, and scopes using illustrative data.

## 4. Key Attributes During Classification

### 4.1. Integrity of Values and Relationships

For money and transactions, not only arithmetic values must be accurate. Relationships among amount, currency, order, subject, and recipient must also be protected.

A message with the right amount attached to another order still causes damage. Likewise, an unchanged total amount does not prove there were no transfers to the wrong recipient or mis-timed entries.

Questions to ask:

- Who decides the amount due and valid adjustments?
- Who is allowed to change recipients or receiving account configurations?
- Which state permits unlocking course access or creating a refund order?
- Which relationships must hold across updates, reconciliation, and recovery?
- Is there any administrative path that edits data directly bypassing business rules?

### 4.2. Confidentiality and Authenticity

Transaction data can reveal buyers, courses, amounts, history, and contact info. Integration tokens or keys can grant the ability to issue commands, so secret disclosure goes beyond mere data reading.

**Authenticity** requires evidence of identity or origin. An API receiving results must know which source produced the result under the accepted integration mechanism. A `status: success` value sent from a browser or a request self-declaring a provider name is not sufficient proof to record payment collected.

A legitimate source is still not enough. Match results against the proper integration account, order, transaction, amount, and currency per protocol-supported steps and business needs.

### 4.3. Availability, Traceability, and Recovery

If the provider processed a request yet the application lost the response, the request may be in an unknown-outcome state. The system must have a way to retrieve the outcome and handle discrepancies instead of assuming the transaction failed and creating a new transaction.

Traceability must link requester, approver, executing component, transaction ID, and outcome. Evidence must suffice to explain the processing flow without creating extra places holding keys, tokens, or unnecessary sensitive content.

Recovery is not just bringing database tables back online. Check consistency between local data, the provider, and deduplication state before resuming new financial actions.

## 5. Fields Needing Protection in a Transaction

An illustrative structure for a server-created payment request:

```json
{
  "paymentId": "payment-demo-001",
  "orderId": "order-demo-007",
  "customerId": "customer-demo-03",
  "businessUnitId": "unit-demo-a",
  "amountMinor": 150000,
  "currency": "VND",
  "payeeConfigId": "payee-demo-a",
  "status": "PENDING"
}
```

Security significance of the fields:

| Field | Point to Clarify |
| --- | --- |
| `paymentId`, `orderId` | Identifiers must link accurately; must not substitute for proof of permission. |
| `customerId`, `businessUnitId` | Identify principal and data scope; do not trust solely because they appear in input. |
| `amountMinor`, `currency` | Must be calculated and verified per confirmed rules; never separate amount from currency. |
| `payeeConfigId` | References an authorized recipient configuration; callers must not choose outside their permissions. |
| `status` | Transitions only under appropriate business conditions and evidence. |

For money, use an exact numeric representation per the chosen model, such as integers in the smallest currency unit defined for that currency or a decimal type with appropriate precision. Do not use binary floating-point numbers and expect all arithmetic and rounding to preserve exact business values.

Storage units and rounding rules must be defined per currency and protocol; do not assume all currencies have two decimal places. Also check bounds, overflow, negative signs, and consistency across calculation steps. The JSON example illustrates only fields to analyze, not a complete monetary model or payment protocol.

## 6. Defining Lifecycle and Authoritative Result Sources

### 6.1. Distinguishing Request, Attempt, and Business Outcome

A payment request may be resent due to double clicks, network errors, or background retries. Multiple submissions are not necessarily multiple business transactions; conversely, two independent transactions can have the same amount.

Distinguish:

- **Business transaction:** the specific collection or refund action the system intends to execute.
- **Processing attempt:** an individual call or message exchange while executing that action.
- **External outcome:** what the provider actually performed, per verified evidence.
- **Local effect:** ledger entry, status update, unlocking learning access, or deducting refundable balance.

If these concepts are conflated, each retry might be treated as a new transaction, or duplicate callbacks might create extra ledger entries.

### 6.2. Unknown Outcome Is a Real-World State

Consider the conceptual flow:

```mermaid
flowchart TD
    ORDER[Order with confirmed price and scope] --> REQUEST[Create internal payment transaction]
    REQUEST --> SEND[Send request per integration protocol]
    SEND --> RESULT{Outcome sufficiently substantiated?}
    RESULT -->|Unclear or timed out| UNKNOWN[Unknown outcome]
    UNKNOWN --> CHECK[Query, receive webhook, or reconcile]
    CHECK --> RESULT
    RESULT -->|Collected per accepted status| CONFIRM[Record outcome and apply local effect once]
    RESULT -->|Concluded incomplete per protocol| NOEFFECT[Record appropriate status, do not mark collected]
    CONFIRM --> AUDIT[Linked evidence and reconciliation]
```

The diagram does not represent a specific provider. In real designs, distinguish states such as accepted, authorized, captured, or corresponding stages provided by the vendor. Do not interpret every protocol-level "success" response as funds having been collected under business conditions.

A timeout only indicates the application did not receive a result within that window. It does not prove the external party did not execute. Before creating a new monetary action, the system needs query, retry, and transaction-resolution rules suited to the integration's capabilities.

### 6.3. Stating the Authoritative Basis per Attribute

| Attribute or Decision | Basis in Example | What Must Not Be Assumed |
| --- | --- | --- |
| Amount due | Server-confirmed order and pricing rules | That price sent from the browser is acceptable. |
| Caller and action permissions | Server-side authentication context and permission links | That user ID inside the request body proves identity. |
| External execution result | Protocol-received or queried outcome, source-verified and matched | That user returning to a success page proves payment was collected. |
| Local effect | Processing records and ledger designed as authoritative basis | That updating a single status flag explains all movements. |
| Discrepancy between sides | Reconciling data with clear transaction links | That two equal totals prove every individual transaction is right. |

Even an authoritative data source can deliver late, malformed, or integration-faulted data. Therefore, acceptance must verify source, relationships, values, and states—not merely the sender's name.

## 7. Invariants to Include in Asset Analysis

**Business invariants** are conditions that must always hold across defined states and operations. They help translate protected values into testable requirements.

### 7.1. Amount or Recipient Cannot Be Changed by Out-of-Scope Data

In the example, the amount due comes from the confirmed order. Users may choose permitted payment methods, but cannot alter the amount due, currency, or receiving account outside business rules.

Receiving account configuration is a privileged asset. If an attacker can alter this configuration, transactions may remain valid in format and produce real provider outcomes while funds go to the wrong place. Therefore, modification permissions, approvals, effective timestamps, and configuration audits must be identified separately.

### 7.2. One Outcome Does Not Create Multiple Effects

**Idempotency** in request handling is used to ensure the same logical operation creates no extra effects merely by being resent, within defined scope and rules.

It can be specified as:

> Within the same subject scope and operation type, an idempotency key with the same business payload must reference the same operation record. Reusing that key with a different amount, currency, or target must be rejected rather than interpreted as a new request.

An idempotency key does not prove the caller has permission. Check permissions on the operation and resource even when an existing record is found. Key scoping must also be clear so colliding key values do not leak another user's transaction info.

For provider notifications, link event ID and transaction ID to local effects. Duplicate checks and effect recording must coordinate so concurrent processing does not create multiple entries.

If the provider offers an idempotency mechanism, the application should use it per the integration contract and understand its limits. Local deduplication does not guarantee an outbound command was never executed. Exactly-once guarantees across an entire distributed system cannot be inferred solely from one key or one local database transaction.

### 7.3. Total Refunds Do Not Exceed Eligible Portion

Suppose business rules determine a collected amount eligible for refund. For the same original transaction and currency, an illustrative condition is:

```text
confirmed refunds + held for unknown-outcome refunds + new refund
    <= refundable eligible amount per business rules
```

The refundable eligible portion must be defined, including relevant adjustments if business rules require; do not assume every amount shown on an order is refundable.

If two requests check the remaining amount concurrently and both create orders, each request alone may appear valid while their sum exceeds the limit. Checking and reserving the refund portion must preserve the condition under concurrency.

A refund with an unknown outcome must not automatically release its reservation merely because the application timed out. The outcome may already have happened externally. Define query, reconciliation, and release rules based on acceptable evidence.

### 7.4. Recorded History Is Not Silently Modified

If the ledger or confirmed events are chosen as the authoritative basis, specify who may create, view, and correct errors. A design may require adjustments via linked entries rather than editing or deleting confirmed history.

This does not mean every table in the system must be append-only. Projections, caches, or processing states may be updated by design. Clearly state which records are authoritative, which are derived data, and how to rebuild and reconcile when discrepancies arise.

## 8. Classifying by Impact, Scope, and Recoverability

### 8.1. Do Not Assess Using Only One Transaction's Amount

A small transaction repeated automatically thousands of times can cause major damage. A recipient configuration holds no monetary amount itself yet can affect every subsequent transaction. An integration key can grant authority across multiple business units.

When classifying, evaluate:

| Dimension | Question |
| --- | --- |
| Direct impact | How much value can be collected, refunded, used, or misallocated within the evaluated scope? |
| Blast radius | One transaction, one user, one unit, or the entire platform? |
| Repeatability and automation | Can consecutive or concurrent effects be triggered? |
| Detection latency | Are discrepancies noticed before causing further impact? |
| Recoverability | What can be reversed, compensated, queried, or restored; what requires external handling? |
| Dependencies | Which keys, permissions, configs, or reports can affect multiple assets? |

Asset classification describes importance and protection needs. Risk assessment additionally requires threat scenarios, weaknesses, and likelihood. Do not use a "very critical" label as a substitute for concrete risk analysis.

### 8.2. Inventory Record for Refund Orders

```text
Asset: Refund orders and reserved funds

Purpose:
Execute permitted refunds for a specified original transaction.

Business owner:
Unit assigned to decide refund rules and handle discrepancies.

Critical data:
Original transaction, amount, currency, policy-defined recipient,
requester, approver if required, idempotency key,
local status, and external transaction identifier.

Sources and locations:
Refund API, original transaction data, execution queue,
provider, ledger, audit logs, and reconciliation reports.

Permitted actions:
Create within limits, approve per rules, and track outcomes.

Prohibited actions:
Over-refund; arbitrarily change recipient; duplicate processing;
self-approve in transaction types requiring separation of duties;
release holds while external outcome remains unclear.

Recovery:
Preserve or restore transaction links, holds,
and outcome evidence before allowing further execution.
```

The business decision-maker is not necessarily the database operator. Technical permission to edit data also does not grant authority to approve refunds. This distinction must appear in authorization and governance workflows.

## 9. From Assets and Risks to Security Requirements

A useful phrasing template is:

> For **[asset and operation]**, the system must ensure **[conditions on permissions, values, relationships, or states]** before **[business effect]**. If evidence is insufficient, the system must **[specific behavior]** and record **[required evidence]**.

The table below illustrates linking asset classification to design and testing. This is part of the example's requirements catalog, not a complete payment specification.

| ID | Asset and Illustrative Requirement | Enforcement Point | Verification Evidence |
|---|---|---|---|
| SR-PRICE-01 | For A-MONEY-01, the payment-creation API must use amount, currency, and recipient configuration from the server-confirmed order and rules; altered values in requests must not replace that basis. | Order processing and transaction creation. | Alter price, currency, or recipient ID in request; verify no command is created with out-of-scope values. |
| SR-REFUND-AUTHZ-01 | For A-MONEY-03 and A-MONEY-05, every refund request must check permission on the original transaction within the proper business unit; without permission, neither order nor hold is created. | Refund API and admin paths. | User with permissions in unit A attempts refund on unit B transaction; inspect data and outbound commands. |
| SR-APPROVAL-01 | For refund types requiring separation of duties in the example policy, the order creator must not self-approve; orders lacking required approvals must not execute. | Approval and execution workflows. | One principal tries creating then approving; tries executing before valid approval. |
| SR-PAYMENT-RESULT-01 | For A-MONEY-02, record payment collected only when outcome is source-verified and bound to the right integration, transaction, order, amount, currency, and accepted business status. | Result-receiving endpoint, lookup, and status handling. | Spoof notification; reuse valid outcome with wrong order, amount, or currency; must not mark collected. |
| SR-IDEMPOTENCY-01 | For A-MONEY-02 and A-MONEY-03, the same idempotency key within defined scope with the same payload references one logical operation; reusing the key with different payload must be rejected. | Ingestion, operation storage, and outbound request coordination. | Resend, send concurrently, and alter amount under same key; verify no extra logical operation created. |
| SR-REFUND-LIMIT-01 | For A-MONEY-03, accepting new refunds and holds must ensure confirmed refunds, active holds, and new refund do not exceed eligible amount, even under concurrency. | Refund rules, state management, and consistency-guaranteed updates. | Two individually valid requests whose sum exceeds limit; confirm only permitted portion is held and executed. |
| SR-AUDIT-01 | For A-MONEY-05 and A-MONEY-07, creation, approval, execution, and adjustment must emit trails linking subject, action, transaction, amount, currency, timestamp, and outcome under defined read permissions; do not log raw keys or tokens. | Business components and audit store. | Trace processing chain; check permissions and log outputs across success, error, and rejection paths. |
| SR-RECONCILE-01 | For A-MONEY-02 and A-MONEY-07, reconciliation must compare transactions by identifier, value, currency, and mapped status; missing, extra, or differing items must be logged as discrepancies with assigned handlers. | Report ingestion or lookup, matching, and discrepancy management. | Create test data with missing, duplicate, wrong-amount, and wrong-status items even if totals match. |
| SR-RESTORE-01 | For A-MONEY-08, before resuming outbound monetary commands after recovery, reconcile unknown-outcome operations and restore needed deduplication and hold bases per defined workflow. | Data recovery and reopening execution capability. | Drill losing state after external party already processed; verify no duplicate-effect commands are auto-spawned. |

### 9.1. Authentication and Authorization Must Connect to Cash Flow

Authentication answers which principal is acting. Authorization answers whether that principal may create, approve, execute, or view a specific transaction. Both must apply on all impact-capable paths, including APIs, background jobs, and operational UIs.

If an order was approved for a specific amount and recipient, changing critical fields after approval must not automatically preserve approval validity. Design must bind approvals to approved content or require re-approval per policy.

Executing technical accounts need task-scoped permissions. Sending commands on behalf of a user does not mean discarding the initiator or granting access across all business units. Audits must distinguish requester, approver, and executing component when those principals differ.

### 9.2. Logging Must Protect Both Evidence and Data

Logs should not contain raw integration credentials or entire message exchanges solely for troubleshooting convenience. Retain transaction ID, attempt ID, action type, and necessary error codes, linking to an evidence record with appropriate access permissions.

Conversely, stripping all identifiers can destroy reconciliation capability. Define the sufficient field set for the purpose, who may read, who administers, retention duration, and how missing or altered records are detected.

Distinguish self-asserted values from verified values. An unverified incoming notification must not be written into audit as if the provider confirmed collection. Raw input may be stored in a separate evidence zone if needed, with clear verification-status labels and access limits.

## 10. Verifying High-Loss Scenarios

### 10.1. Testing Success, Rejection, and Unknown-Outcome Paths

| Scenario | Outcome to Observe |
| --- | --- |
| Valid payment, substantiated outcome | Recorded against right order, amount, and currency; local effect per design occurs once. |
| User submits amount smaller than confirmed price | Does not create or accept payment using rule-violating self-modified amount. |
| Return page indicates success without accepted evidence | Does not treat browser flag as proof of collection. |
| Real notification delivered multiple times | Does not create extra entries or value entitlements outside rules. |
| Provider processed yet response lost | Maintains unknown state and looks up outcome by ID; does not default to creating a new monetary action. |
| Two refund orders competing for remaining balance | Total refund and hold condition remains preserved. |
| Amount or recipient changed after approval | Does not execute based on approval for old out-of-policy content. |
| Reconciliation has two offsetting discrepancies in totals | Still detects discrepancy on each individual transaction. |
| Restoring from backup older than external outcomes | Does not replay commands merely because local records are absent; reconciles before reopening execution. |

These scenarios require test data and suitable integration environments. Describing them in requirements does not mean sending real monetary commands for testing.

### 10.2. Example of Two Concurrent Refund Requests

Suppose the original transaction has 1,000,000 currency units eligible for refund, 600,000 already refunded, and zero currently held. Two requests concurrently ask to refund 300,000. Each request viewed alone is less than the remaining 400,000, yet both cannot be accepted under the stated invariant.

```gherkin
Feature: Maintain refund limit under concurrent processing

  Scenario: Two orders compete for the same remaining funds
    Given an original transaction with 1000000 currency units eligible for refund
    And confirmed refunds of 600000 with zero currently held
    When two 300000 refund requests are processed concurrently
    Then total confirmed refunds and holds do not exceed 1000000
    And the system does not execute both 300000 orders as both permitted
    And each request has a clear outcome and linked evidence
```

This is a behavioral description, not yet an executable test suite. When implementing, control execution timing, observe holds, external actions, and post-reconciliation states. Checking only two HTTP responses without inspecting actual effects is insufficient.

### 10.3. Retry Checks Differ from Permission Checks

An "already processed previously" response can still disclose transaction info if the caller is not checked. Likewise, a well-formed idempotency key must not be used to bypass price, currency, or permission checks on the transaction.

Evidence must cover key scope, payload bound to the key, retention of deduplication state, and behavior on retry after error. Once an operation has been sent externally, concluding whether it can be retried must depend on protocol and state, not merely network connection status.

## 11. Recovery and Reconciliation Are Part of Asset Protection

Backups support data recovery, yet external transactions may continue existing even if the application reverts to an older state. A backup that "restored successfully" technically does not prove amounts, holds, and pending transactions are accurate.

When designing recovery, identify:

- Which records and relationships must be restored together.
- How deduplication evidence is protected, restored, or re-established.
- Operations already sent without certain outcomes.
- How to reconcile with the provider and selected authoritative ledger.
- Conditions permitting resuming outbound commands or reopening business access.
- Who has authority to conclude and resolve remaining discrepancies.

**RPO — Recovery Point Objective** is the target limiting time-based data loss. **RTO — Recovery Time Objective** is the target recovery time under an agreed measurement window. For transactions already confirmed to users, also clarify recoverability commitments per record type and external basis, rather than one generic number for the entire database.

Do not promise zero record loss solely because multiple replicas exist. Know where records were persisted at confirmation time, what replication lag exists, and what happens during recovery. Targets must match architecture and corresponding drill evidence.

Reconciliation is not merely an end-of-period task. It is also a mechanism for detecting missing notifications, late outcomes, duplicate processing, and incident-induced discrepancies. Frequency, handling SLAs, and priorities must reflect impact and operational capacity.

## 12. Common Misconceptions

| Misconception | Missed Risk | Clarification |
| --- | --- | --- |
| "Money sits at the provider so the app has no monetary assets." | App commands, states, and configs can still cause improper value movement. | Inventory permissions, decisions, and impact-causing messages too. |
| "Only balances need protection." | Recipients, currencies, order links, or history can be altered. | Protect value along with identifiers, relationships, and states. |
| "A signed webhook is enough." | Valid source yet wrong order, wrong integration account, or wrong amount may still be accepted. | Verify source along with context and business values. |
| "Timeout means not charged or not refunded." | External party may have already executed. | Keep unknown state and query, reconcile by identifier. |
| "An idempotency key guarantees exactly-once everywhere." | Scopes, lifetimes, and external states can differ. | Specify logical operation, attempt, local effect, and integration separately. |
| "Each individual order is within limit so the total is safe." | Two concurrent orders can consume the same funds. | Preserve total limit and holds during updates. |
| "Matching report totals means no discrepancies." | Discrepancies on individual transactions can cancel out. | Match identifiers, values, currencies, and statuses per transaction. |
| "Once the database is restored, resend all missing commands." | Can create duplicate effects on already completed external transactions. | Reconcile and re-establish basis before resuming execution. |

## 13. Expected Outcomes of Classification

A classification can serve as input to security requirements when the team knows:

1. Which values can be used or moved, and through which functions.
2. Which records are authoritative for prices, states, permissions, and external outcomes.
3. Which fields, relationships, and invariants must remain accurate.
4. Who can create, approve, execute, view, adjust, and recover.
5. Which APIs, queues, logs, providers, and copies contain data and secrets.
6. Consequences, scope, repeatability, detection latency, and remediation limits.
7. Which requirements address risks and what evidence verifies those requirements.

Money and transaction assets should be viewed as a chain: **value → decision authority → records → external effect → evidence → reconciliation and recovery**. This perspective turns protection goals into verifiable requirements for authentication, authorization, data integrity, logging, and recovery across the development lifecycle.
