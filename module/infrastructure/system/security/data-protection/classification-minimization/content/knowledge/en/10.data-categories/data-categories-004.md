# Financial data — Identifying, Classifying, and Minimizing Financial Data

**Financial data** is information reflecting **money, payment instruments, accounts, transactions, balances, financial obligations, revenue, expenses, or accounting operations** of individuals and organizations. Part of this data can directly identify individuals, part contains trade secrets, and part has been lawfully published; therefore, **Financial data is a content category, not automatically a single security classification level**.

This lesson belongs to the **Data Categories** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. Its objective is to help learners identify financial data in **data inventories and data maps**, determine sensitivity levels and purposes, design minimal collection/sharing, apply masking and protections across APIs, databases, logs, backups, reports, and test environments, and establish lifecycle-aligned retention and deletion.

> **Principle:** Process only **the financial data genuinely needed for a defined purpose**, at minimal granularity and with commensurate controls. Never equate encrypting data or housing it in a finance system with permission to collect, retain, or share it indefinitely.

## 1. Scope of Financial Data in a System

Financial data is not limited to payment card numbers. E-commerce, banking, accounting, HR, payment, insurance, and analytics systems regularly handle many forms of money-related information.

| Data Subcategory | Example Fields / Datasets | Risks to Note |
| --- | --- | --- |
| **Payment instruments** | Payment reference codes, provider tokens, permitted partial card display info | Payment instrument exposure, fraud, expanding scope under industry standards. |
| **Payment account details** | Bank account numbers, beneficiary names, receiving bank details | Misdirected payouts, fraud, personal data exposure. |
| **Transactions** | Transaction ID, amount, currency, status, timestamp, refunds | Transaction tampering, profiling individual financial behavior. |
| **Balances and limits** | Wallet balances, outstanding debt, credit limits, assets, liabilities | Financial loss, inferring financial standing. |
| **Accounting and records** | Ledgers, invoices, receipts/vouchers, journal entries, tax info | Tampering with records, exposing business operations, missing reconciliation evidence. |
| **Compensation and benefits** | Salaries, bonuses, deductions, payroll bank accounts | Disclosing HR data and contextually sensitive personal data. |
| **Financial risk assessments** | Fraud scores, verification outcomes, payment histories, credit determinations | Discrimination or erroneous decisions; inference and identity linkage. |
| **Reports and aggregate metrics** | Daily total revenue, expenses by group, transaction counts | Trade secret leakage or re-identification if groups are too small. |
| **Published financial information** | Lawfully published financial statements, public price/fee schedules | Typically low confidentiality on the published copy, yet still requires integrity and version control. |

A single field can carry **multiple content labels**. For instance, `employee_salary` is financial data, HR data, and personal data simultaneously; `supplier_bank_account` is organizational or personal financial data depending on the account holder.

**Legal and industry standard scope** must be assessed by activity type: payment card data may fall within PCI DSS control scope when applicable conditions are met; transaction, accounting, banking, tax, or personal data records may be governed by other regulations. No single retention period or sensitivity level applies universally to all financial data.

## 2. Distinguishing Financial Data, Personal Data, and Security Classification

Three separate questions:

1. **Data category:** What is this data about? — e.g., *financial*, *identity*, *health*, or *transactional*.
2. **Classification level:** If this data is exposed, altered, or unavailable, what are the consequences? — e.g., per organizational policy: Public, Internal, Confidential, Restricted.
3. **Purpose and basis:** Why is it processed, who needs it, and what legal conditions apply?

| Asset | Content Category | Illustrative Classification | Rationale |
| --- | --- | --- | --- |
| Approved price list on website | Financial/commercial | Public for **the published version** | Customers need to see active pricing. |
| Unpublished revenue report | Financial/business | Confidential | Disclosure could affect planning and competition. |
| Employee payroll bank account | Financial + personal + HR | Restricted or policy equivalent | Exposure could enable fraud and impact privacy. |
| System-wide daily total transactions | Financial/aggregate | Internal or Public after review | Requires evaluating release rights, group size, and inference risk. |
| Provider-issued payment token | Financial/payment reference | Based on usability and linkability | Tokens are not automatically safe; they may authorize financial actions. |
| Payment gateway access key | Secret/credential in payment flow | Restricted | An authentication secret, not merely a regular financial field. |

**Do not infer classification solely from field names.** `amount` in a public price catalog may be Public, whereas `amount` on a transaction linked to `customer_id`, timestamp, and merchant can reveal personal financial history.

### Three-Dimensional Impact Assessment

- **Confidentiality:** If unauthorized parties read it, can they infer salaries, spending history, balances, account details, or trade secrets?
- **Integrity:** If amounts, recipient accounts, refund statuses, or journal entries are altered, can financial loss or corrupted books and records result?
- **Availability:** If transaction and reconciliation data cannot be read, do payments, refunds, payroll, or mandatory reporting halt?

Financial data frequently demands especially strong **accuracy, reconcilability, and tamper resistance**. However, assigning a High/Restricted level must rely on organizational criteria and the risk of the **specific dataset**.

## 3. Identifying Direct and Indirect Financial Data

Not all financial information appears explicitly as a "monetary amount."

| Form | Examples | Inventory Questions |
| --- | --- | --- |
| **Direct** | Account number, payment amount, balance, journal entry code | Can the field initiate transfers or reveal assets/transactions? |
| **Linkage identifiers** | `payment_id`, `customer_id`, `merchant_id`, `payout_reference` | Can it link to accounts and transactions in other systems? |
| **Inferred data** | Risk scores, spending-tier segments, income estimates | Can it disclose financial status or drive decisions affecting individuals? |
| **Derived/aggregated** | Revenue by region, customer segment, payroll period | Is the group too small or combinable with other sources to infer an individual/business? |
| **Technical artifacts** | Payment callback logs, PSP error payloads, reconciliation files | Do they inadvertently retain PANs, accounts, identifiers, or sensitive tokens? |

When a token or ID is linked to a payment account, evaluate it by **usability, access permissions, and reverse-lookup capability**, rather than treating it as non-sensitive simply because it does not resemble a card or account number.

## 4. What Makes Financial Data Sensitive?

Use the following factors when deciding classification levels and controls:

- **Ability to move money or access assets:** Can the information initiate payouts, authorize payments, change beneficiaries, or access accounts?
- **Identifiability and tracking potential:** Can transactions, timestamps, and amounts be linked to a person?
- **Magnitude and impact of alteration:** Could modifying an amount or bank detail cause major loss?
- **Rarity/inference potential:** Could a single line of an aggregate report expose the standing of one customer, branch, or supplier?
- **Publication status:** Has a report been officially published, or is it still a draft?
- **Recoverability:** Are there independent reconciliation sources, reliable audit trails, or recovery backups?
- **Legal/contractual/industry requirements:** Are there rules governing protection, storage, or processing of this specific data type?

An organization may apply a Confidentiality–Integrity–Availability impact matrix alongside Financial category tags. These two metadata layers should complement each other in the data inventory.

## 5. Minimal Data Inventory for Financial Data

Every significant financial dataset or field should have an **owner, purpose, locations, classification, recipients, and lifecycle**.

| Inventory Attribute | Question to Answer | Example |
| --- | --- | --- |
| `asset_id` | Which data asset? | `payments_transactions` |
| `data_category` | Which category? | `financial.transaction` |
| `fields` | Which fields are actually processed? | Order ID, PSP reference, amount, currency, status |
| `source` | Where does the data originate? | Order Service, verified PSP webhook |
| `business_purpose` | What is the specific purpose? | Confirm payment capture and process refunds |
| `classification` | Approved protection level? | Confidential per example policy |
| `personal_data_linkage` | Is it linked to individuals? | `order_id` can look up customer profiles at the source |
| `data_owner` | Who is accountable for usage and retention? | Finance Operations |
| `technical_owner` | Who secures/implements it? | Payments Platform |
| `authorized_recipients` | Which systems/partners need it? | PSP, ledger, authorized reconciliation team |
| `copies_and_flows` | Present in DB, events, logs, warehouse, backups, exports? | Payment DB -> ledger -> report |
| `retention` | Kept until when, for which purpose/obligation? | Per policy and transaction/recordkeeping obligations |
| `deletion_or_restriction` | How is it deleted, reduced, or restricted? | Workflow per document type and copy |
| `evidence` | Proof supporting the decision? | Schema, reviews, PSP contract, policy records |

**Never place real card numbers, account numbers, or sensitive values in inventory files.** Inventories record field types, sources, and governed references; evidence records containing real data must have separate permissions and lifespans.

### Inventory Metadata Example

```yaml
asset_id: checkout_payment_transactions
category_tags:
  - financial
  - transaction
classification: CONFIDENTIAL
business_owner: finance_operations
technical_owner: payments_platform
purpose:
  - "Confirm funds for placed orders"
  - "Reconciliation, refunds, and dispute handling when needed"
fields:
  - order_id
  - provider_payment_ref
  - amount_minor
  - currency
  - payment_status
  - recorded_at
excluded_from_storage:
  - raw_card_pan
  - card_security_code
  - provider_secret_key
data_flows:
  - payment_provider_webhook
  - accounting_ledger
retention_rule: "Per applicable policy and obligations for each transaction type"
deletion_rule: "Distinguish active operational data, required evidence, and copies"
review_triggers:
  - new_payment_provider
  - schema_change
  - new_analytics_purpose
  - retention_policy_change
```

This is a **design record template**, not a legally binding configuration or automated technical enforcement mechanism. Classification and retention values must be approved by owners for the actual system.

## 6. Data Minimization: Collect Only What the Financial Flow Needs

A payment system typically serves multiple **independent purposes**: initiating payment requests, confirming outcomes, booking ledger entries, issuing refunds, handling disputes, detecting fraud, supporting customers, and reporting. Each purpose should have its own **minimal field set**.

| Purpose | Fields Potentially Needed | Fields Not Needed by Default |
| --- | --- | --- |
| Initiate order payment request | Order ID, server-calculated amount, currency, customer/merchant ref if needed | Full customer profile, raw card data if a PSP can collect it directly |
| Confirm payment status | PSP transaction ID, verified status, amount, currency | Full card details or raw transaction profile |
| Post to accounting ledger | Journal entry ID, appropriate accounting accounts, amount, currency, source ref | Customer email and address unless required for bookkeeping |
| Process refund | Original transaction ID, valid refund amount, status, refund ref | Raw card number if the PSP supports reference-based refunds |
| Reconcile with PSP/bank | Reference, amount, fees, settlement period, outcome | Full payment payload if ID-based reconciliation works |
| Revenue reporting | Reporting period, total amount, currency, transaction count | Individual customer identifying details when only totals are needed |
| Customer support | Order ID, relevant status, minimal verification info | Full card numbers, other customers' data, unrelated system logs |

**Minimization does not mean stripping data required for accounting accuracy.** Fields like `currency`, exact amount representation, transaction keys, statuses, and deduplication keys can be critical. Dropping them just to save bytes can cause severe financial discrepancies.

### Just-in-Time Collection

Beneficiary bank details may only be needed when executing a **payout**. Do not ask every user for payout bank details at sign-up if there is no clear payout need. When a new requirement arises, re-evaluate purpose, applicable legal basis/conditions, required fields, recipients, and retention.

## 7. Architecture Example: Payment via a Provider (PSP)

A **Payment Service Provider (PSP)** can provide a hosted checkout page or card-entry UI component so the merchant application does not directly receive full card numbers and card security codes.

```mermaid
flowchart LR
    U["Buyer"] --> O["Checkout / Order Service"]
    O --> A["Payment API: minimal payment request"]
    A --> P["PSP: controlled checkout page/SDK"]
    U --> P
    P --> W["Verified status webhook"]
    W --> A
    A --> DB[("Payment DB: ref, amount, status")]
    A --> L["Ledger / reconciliation"]
    A --> E["Event: minimal status"]
    A --> G[("Logs: request ID, error code, latency")]
    L --> R[("Aggregate reports")]
    DB --> B[("Policy-based backup")]
```

This flow **reduces the likelihood of raw card data entering application servers**, yet **does not automatically eliminate all PCI DSS obligations**. Control scope still depends on integration style, script/page integrity risks, connected systems, contracts, and applicable standard requirements.

### Responsibilities at Each Boundary

1. **Frontend/checkout:** never log card numbers, CVV/CVC, or sensitive data; integrate PSP components per approved documentation.
2. **Order Service:** recompute **amount and currency on the server**; never trust amounts sent by the browser.
3. **PSP:** process payment instrument details actually delegated to the PSP; assess the vendor and scope of responsibility.
4. **Webhook receiver:** verify authenticity and freshness/anti-replay per the provider's official mechanism; do not simply trust client-submitted JSON.
5. **Payment DB:** store status, references, and necessary transaction fields; do not copy raw PSP payloads by default.
6. **Ledger/Accounting:** record reconcilable entries with access controls and tamper prevention.
7. **Logs/Monitoring:** retain only approved diagnostics; never log secrets or full request bodies.
8. **Backup/Recovery:** protect and test restoration of required records; do not treat backups as an unlimited exemption from retention.

## 8. Minimal API Contracts and Accuracy Controls

An API that initiates payment may need only an **order ID** and an idempotency key, instead of receiving amounts, buyer info, or card details from the client:

```http
POST /payments/intents
Content-Type: application/json
Idempotency-Key: checkout-order-982-attempt-01

{
  "order_id": "ord_982"
}
```

The server looks up the order state, **computes the total itself**, and creates the PSP request per valid configuration. The response might be:

```json
{
  "payment_intent_ref": "pi_7ce0",
  "status": "PENDING_CUSTOMER_ACTION",
  "next_action": "REDIRECT_TO_PROVIDER"
}
```

If the app returns a redirect URL, the URL must originate from a trusted flow with redirect validation and expiration; avoid exposing single-use tokens in logs, analytics, or unnecessary channels.

### An Illustrative JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["order_id"],
  "properties": {
    "order_id": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    }
  }
}
```

When the server strictly **enforces the schema**, requests containing `card_pan`, `card_cvv`, `customer_bank_account`, or unexpected fields are rejected—and must not be written into error logs. Authentication and authorization verifying the caller is permitted to pay for that specific order are still required; a schema alone does not solve authorization.

### Storing Money in Exact Units

In financial systems, define a consistent model for **currency precision and rounding**. Many APIs choose integer `amount_minor` in the currency's smallest unit, or a `DECIMAL` type with appropriate precision/scale, rather than uncontrolled `float` arithmetic.

Example internal record:

```json
{
  "order_id": "ord_982",
  "provider_payment_ref": "pay_x22",
  "amount_minor": 250000,
  "currency": "VND",
  "payment_status": "CAPTURED",
  "recorded_at": "2026-11-30T07:00:00Z"
}
```

The `amount_minor` convention must be defined per **specific currency**, especially since not all currencies share the same number of decimal places. Do not infer units solely from a field name. Large amounts may also require sufficiently wide numeric types and overflow protection.

### Webhooks and Idempotency

Payment status webhooks are **untrusted input until verified**. In your design:

- Verify signatures/authentication per PSP guidance; manage and rotate keys.
- Reconcile order ID, merchant, reference, amount, and currency against the server-created request.
- Handle duplicate, late, or out-of-order events using unique keys and valid state transitions.
- Never flip status to `PAID` simply because a client claims "paid"; verify outcomes from the trusted source.
- Protect webhook error logs, DLQs, and retries from out-of-purpose sensitive data.

**Example:** receiving a `CAPTURED` webhook twice must never cause double fulfillment or double-counting revenue. Data minimization **must go hand in hand with transaction integrity protection**.

## 9. Card Data and PCI DSS Boundaries

If a system processes card data within applicable scope, define **components in the cardholder data environment, PSP integration approach, and PCI DSS responsibilities**. Basic concepts:

| Concept | Example | Design Principle |
| --- | --- | --- |
| **PAN** (Primary Account Number) | Payment card account number | Avoid collecting/retaining unless needed; apply strict controls if entering the system. |
| **Cardholder data** | PAN along with specified related attributes within standard scope | Classify, protect at rest and in transit, restrict access per applicable standard. |
| **Sensitive authentication data** | Card verification code (CVV/CVC), corresponding track/chip data, PIN/PIN block | Per PCI DSS requirements, do not store post-authorization, even encrypted; check specific defined exceptions/scopes. |
| **PSP token/payment reference** | Reference issued by a PSP | Assess what the token can trigger, linkability, and PSP API permissions; do not assume it is Public data. |
| **Masked PAN/display** | Partial card number display per policy | Show only what is needed to recognize a transaction; UI masking does not mean the original was removed from servers. |

Prefer **hosted checkout, tokenization, or approved PSP models** where business needs fit. Do not build a full card-number storage vault merely for custom UI control. Even when using a PSP, protect the checkout page, script integrity, endpoints, admin accounts, and retained transaction records.

Never place real PAN/CVV values into documentation, source code, fixtures, logs, or bug reports. For testing, use **PSP-provided** test accounts and instruments in sandbox environments; never use real payment cards.

**Standard note:** PCI DSS requirements depend on standard version, processing model, and specific scope assessments. This educational material does not replace official guidance from the PCI Security Standards Council or qualified assessors.

## 10. Protecting Financial Data at Rest and in Access

### Duty-Based Access Control

| Role/Task | Information Needed | Should Not See by Default |
| --- | --- | --- |
| Customer viewing their own order | Status, amount, displayable payment method type, appropriate ref | Other users' data, full PAN, PSP secrets |
| Support agent | Transaction status and appropriate lookup ref | Raw card details, full credit/salary records |
| Reconciliation accountant | Transaction ID, amount, fees, period, journal entries | Passwords, secret tokens, unrelated profile details |
| Refund operator | Original transaction, eligible status, limits, allowed operations | Rights to alter the whole ledger or arbitrarily change payout accounts |
| Operations engineer | Metadata, metrics, request ID, and error codes | Downloading entire production transaction datasets by default |
| Analyst | Aggregated data or approved field subsets | Querying individual bank accounts/beneficiaries directly by default |

Apply **least privilege** across fields, assets, purposes, and actions. Separate duties between creating and approving payouts, require strong authentication for sensitive actions, audit beneficiary changes, and govern time-bound emergency access.

### Protection at Rest and in Transit

- Encrypt transit channels appropriately; keep secrets out of query strings, URLs, error messages, and referrers.
- Encrypt data at rest per policy and platform capabilities; key management must enforce access control, monitoring, and recoverability.
- Use tokenization when recipients only need a reference; protect the token vault or PSP call permissions.
- Separate direct identifiers from analytical datasets where possible; still evaluate re-linkage via `customer_id` or `account_ref`.
- Monitor anomalous access and changes to beneficiary accounts, payouts, and refunds.

**Encryption and tokenization do not establish a lawful purpose**, do not automatically make data anonymous, and do not replace retention/deletion. If data is unnecessary, the best choice is usually **not to create or copy it**.

## 11. Masking and Redaction: Showing Just Enough

**Masking** limits visible details in UIs or reports; **redaction** strips sensitive data from payloads such as logs, traces, and exports. Both must sit at the proper **technical boundary**.

| Touchpoint | Recommended Handling | Warning |
| --- | --- | --- |
| Payment history UI | Display only method type, reference, and permitted identifying segment | Do not transmit full card numbers and hide them with CSS. |
| Support screen | Use transaction ID, outcome, and minimal verification details | Do not allow agents to fetch entire profiles just because they hold a support account. |
| API responses | Business-scoped DTO projections; field allowlists | Never return internal database entities intact. |
| Application logs | `request_id`, operation name, error code, status, and latency | Never log PAN, CVV, tokens, payout accounts, or full webhook payloads. |
| Traces/APM | Non-sensitive technical tags, controlled correlation IDs | Headers and exception messages can leak sensitive data. |
| Data exports | Approved fields only, with expiration and download controls | CSV/Excel exports easily sprawl to emails or personal laptops. |
| Screenshots/bug reports | Synthetic data or thoroughly redacted screenshots prior to sharing | Metadata, version history, and comments may retain originals. |

Example of an **inappropriate** log:

```text
PAYMENT_DEBUG request_body={...card_number, cvv, billing_address...}
```

Example of a safer structured operational log:

```json
{
  "event": "payment_provider_callback_processed",
  "request_id": "req_38f9",
  "provider_event_ref": "evt_7a10",
  "outcome": "accepted",
  "latency_ms": 64
}
```

Even `provider_event_ref` is linkable data, so log access, purpose, granularity, and retention must still be constrained. Do not log full payloads long-term as a substitute for designing structured audits.

## 12. Financial Data in Queues, Analytics, File Exports, and Partners

A single transaction can spawn multiple **data copies**:

```mermaid
flowchart TB
    P["PSP / transaction source"] --> S["Payments Service"]
    S --> DB[("Payments DB")]
    S --> Q["Status Event/Queue"]
    Q --> F[("Finance Ledger")]
    F --> D[("Reconciliation & Reporting")]
    S --> L[("Logs / traces")]
    DB --> B[("Backups")]
    D --> X["Controlled Exports"]
    D --> A[("Aggregate Analytics")]
```

For each arrow, answer **which fields, for what purpose, which recipient, where, and for how long**.

### Events/Queues

A consumer counting transaction volume does not need the entire `billing_profile`. An event might contain:

```json
{
  "event_id": "evt_41d",
  "payment_ref": "pay_x22",
  "order_ref": "ord_982",
  "event_type": "payment_captured",
  "amount_minor": 250000,
  "currency": "VND",
  "occurred_at": "2026-11-30T07:00:00Z"
}
```

Not every consumer automatically needs both `amount_minor` and `order_ref`; emit distinct purpose-aligned events if warranted. Control **broker retention, retries, dead-letter queues, archives, and replays**, as messages can persist far longer than anticipated.

### Partners and Data Transfers

When sending data to banks, PSPs, accounting platforms, or reconciliation partners, record:

- Data types and field subsets genuinely needed per contract/function.
- Roles, responsibilities, processing locations, subprocessors, and security terms.
- Transport security, authentication, signatures, and operational permissions.
- Retention and procedures for correction/deletion/restriction at the recipient.
- Handling for incidents, disputes, and valid data access requests.

Just because a partner system **can accept many fields** does not mean the sender is authorized or needs to transmit them all.

### Analytics and Reporting

A daily revenue report can be generated from transaction data via aggregation:

```sql
SELECT
    CAST(captured_at AS DATE) AS report_date,
    currency,
    COUNT(*) AS captured_payment_count,
    SUM(amount_minor) AS captured_amount_minor
FROM payments
WHERE status = 'CAPTURED'
GROUP BY CAST(captured_at AS DATE), currency;
```

This is merely an illustration. Production systems must properly handle refunds, chargebacks, adjustments, revenue recognition, and timezones; never equate gross captured amounts with recognized accounting revenue. Accuracy and completeness must reconcile against the ledger.

Aggregated tables reduce identifying fields, yet **small groups**, narrow filters, or joining across multiple reports can still expose personal financial details or trade secrets. Public or external release of reports requires separate evaluation.

## 13. Retention and Deletion of Financial Data

Financial data often serves multiple **purposes with different timeframes**:

| Dataset | Purpose | Lifecycle Decisions Required |
| --- | --- | --- |
| Incomplete payment intents | Coordinating pending checkouts | Expiration of temporary state and retry handling |
| Confirmed transactions | Reconciliation, refunds, support/dispute handling | Basis and retention matching workflow/obligations |
| Accounting records, invoices | Bookkeeping and meeting legal/contractual obligations | Identify applicable regulations, record types, start triggers, and required duration |
| Payment technical logs | Diagnostics, monitoring, and incident investigation | Exclude sensitive payloads; separate operational lifespan |
| Anti-fraud data | Detecting and mitigating specific risks | Specify purpose, signal set, permissions, and separate lifespan |
| PSP tokens/identifiers | References for payments/refunds when needed | Expire/revoke per lifecycle and partner policy |
| Copies in BI or exports | Defined reporting | Prefer aggregation, reduced columns, and expiration rules |
| Backups/snapshots | System recovery | Retention limits, access protection, handling deleted data post-restore |

**There is no single TTL** for all financial data. A valid deletion request may need to distinguish data whose purpose has ended from records still subject to retention obligations; retained records must be **restricted in purpose and access**, never freely reused for marketing or unrelated analytics.

### Data Deletion vs. Accounting Integrity

Do not directly delete or alter ledger entries to "clean up data" if doing so corrupts financial books or violates retention obligations. Systems should balance:

- **Deleting/reducing unnecessary auxiliary data:** metadata, authentication data, redundant copies, and identifiers unneeded for ledger entries.
- **Retaining necessary justified evidence:** amounts, periods, references, and records required under actual obligations.
- **Restricting use and access:** preventing data retained under obligation from being used for invalid new purposes.
- **Adjusting via proper ledger entries:** when errors or refunds occur, record adjusting entries per accounting procedures rather than silently rewriting history without a trail.

For immutable backups or third-party copies, clearly document **processing capabilities, lifespans, exceptions, and post-restore re-application of deletions**. Never claim "immediate deletion of every copy" if the architecture cannot support it.

## 14. Backups, Restores, and Availability of Financial Data

Financial data requires **accurate and complete recovery**, not simply restarting servers.

**Scenario:** a payment service loses connectivity after the PSP has captured funds but before the app writes `CAPTURED`. Upon recovery, it must not automatically initiate a duplicate charge or mark the payment failed merely because the DB lacks the callback.

Recovery procedures should include:

1. Identifying the **source of truth** for PSP outcomes and order/ledger states.
2. Using transaction references, trusted query APIs, and verified webhooks to reconcile.
3. Designing idempotency, valid state machines, and handling for duplicate or out-of-order events.
4. Restoring appropriate data/keys/schemas and verifying recovery checkpoints.
5. Reapplying post-snapshot modifications, restrictions, or deletions as needed.
6. Reconciling transaction totals, amounts, currencies, refunds, and ambiguous items.
7. Re-opening payment/payout flows only after verifying safety, permissions, and duplicate-transaction protection.

**Replicas do not replace backups**: logic errors like recording wrong amounts or accidental deletes propagate to replicas. Having backups does not prove restores work; test with realistic datasets, measuring recovery time and accuracy.

Every recovery copy must also be inventoried, labeled, and governed for keys, permissions, and retention. You do not need to replicate raw card data or personal profiles across every region for availability if a leaner architecture meets targets.

## 15. Test Environments, Staging, and Synthetic Data

A common error is **dumping production to staging** to reproduce a refund bug, forgetting that staging typically has weaker controls.

Safer practices:

- Use **PSP sandboxes** with provider-supplied test tokens and instruments.
- Generate synthetic data for accounts, amounts, currencies, statuses, entries, and reference relationships.
- Test edge cases: duplicate transactions, partial refunds, late webhooks, disconnects, multi-currency, adjustments, and authorization failures.
- Isolate test keys/credentials from production; never commit keys or webhook secrets to repositories.
- Avoid using real bank accounts, card data, payroll records, documents, or statements in fixtures.
- If an exceptional case truly requires production data under an approved process, minimize fields and record counts, apply appropriate transformations, restrict access and duration, and record the copy in the inventory.

**Never assume hashed/masked data is anonymous by default.** Amounts, rare timestamps, transaction IDs, or attribute combinations can still identify individuals when combined with external sources.

## 16. Threat Scenarios and Controls

| Scenario | Consequence | Appropriate Controls |
| --- | --- | --- |
| Unauthorized payout account change | Misdirected funds or theft | Task authorization, change verification, dual approval, audit and alerts |
| Replaying payment webhooks | Double fulfillment or double booking | Auth and replay checks, idempotency, state constraints, reconciliation |
| API returning full payment entity | Exposing references, transaction history, or sensitive details | DTO/field allowlists, customer- and purpose-scoped authorization |
| Logging full PSP requests/responses | Leaking card data, tokens, personal info | Pre-write redaction, no default body/secret logging, log tests |
| Staff exporting all transactions | Data sprawl to personal devices, email, unmanaged storage | Column limits, export permissions, access trails, download expiration and file controls |
| Direct ledger edits without audit | Loss of integrity and reconcilability | Adjustment workflows, access control, change history, independent source reconciliation |
| Restoring stale snapshots | Lost/duplicated payments or resurrecting deleted data | PSP reconciliation, replay handling, reapplying changes/deletions, pre-launch checks |
| Exposed PSP integration keys | Unauthorized transactions or access to payment info | Secrets manager, least privilege, rotation/revocation, usage monitoring |

Control choices should be driven by **actual impact**, not just the count of financial fields present. A seemingly harmless reference code capable of triggering refunds if abused may warrant strict protection.

## 17. Implementation Workflow for Classifying and Minimizing Financial Data

A workflow ready for architecture reviews:

```mermaid
flowchart TD
    A["Identify financial data and owner"] --> B["Assign category and assess CIA"]
    B --> C["Separate purposes: payment, accounting, reconciliation, support, analytics"]
    C --> D["List minimal fields per purpose"]
    D --> E{"Can collecting/copying raw data be avoided?"}
    E -- "Yes" --> F["Use PSP, tokens, references, projections, or aggregates"]
    E -- "No" --> G["Limit fields and design controls"]
    F --> H["Data map: recipients, events, DB, logs, backups, partners"]
    G --> H
    H --> I["Access, masking, integrity, retention, deletion, and tests"]
    I --> J["Approve per risk and applicable rules"]
    J --> K["Deploy, inspect payloads, and reconcile in production"]
```

### Technical Acceptance Criteria

- **Necessity:** purpose, rationale for each field, and legal/contractual conditions are documented.
- **Payment boundaries:** servers never receive raw card data when using hosted PSPs; sensitive authentication data is never stored.
- **API contracts:** accept/return only approved fields, enforce authorization and validation; servers calculate transaction amounts.
- **Integrity:** idempotency, amount/currency/status reconciliation, and refund/payout controls are in place.
- **Security:** duty-based authorization, secret protection, masking, and pre-log redaction.
- **Copies:** data map covers events, analytics, exports, retry/DLQ, backups, partners, and tests.
- **Lifecycle:** retention/deletion/restriction rules are defined per data type and obligation, rather than one system-wide TTL.
- **Recovery:** tested restore/reconciliation and handling for post-snapshot deletions or updates.

## 18. Practice Exercise: Classifying Payment and Reconciliation Flows

**Context:** an e-commerce app proposes the following design:

- Checkout form sends **full card number, CVV, and browser-supplied amount** to the backend.
- Backend saves all requests in a `payment_requests` table "to debug customer complaints."
- `payment_completed` event broadcasts the full customer profile, shipping address, and raw PSP response.
- Data warehouse copies that table for daily revenue reports.
- Support agents have permission to download a list of all transactions and payout bank accounts.
- Staging refreshes a copy of the production database weekly.
- Proposed retention policy: "keep all financial data forever just in case."

**Tasks:**

1. Identify financial data categories and items that are also personal data or secrets.
2. Classify risks across confidentiality, integrity, and availability; give example consequences.
3. Propose a PSP/DTO design removing card data from the backend where appropriate.
4. Define a minimal event for the reconciliation consumer and an aggregate dataset for BI.
5. Design support permissions, masking, logging, secret protection, and refund/payout controls.
6. Propose an inventory for copies and purpose-specific retention policies.
7. Outline testing approaches that avoid production financial data by default.

### Suggested Solution

- Raw card details and CVV do not need to traverse the backend when using a hosted PSP; never write them to logs, transaction tables, or fixtures. Check PCI DSS and actual integration scope.
- Server calculates amounts from verified orders; verify outcomes via trusted PSP/webhook with idempotency and amount/currency reconciliation.
- Payment DB stores minimal `order_id`, `payment_ref`, `amount_minor`, `currency`, `status`, timestamps, and metadata genuinely needed for reconciliation.
- Ledger events carry only references, amounts, statuses, and required processing keys; BI datasets can be aggregated by day/currency without sending customer profiles.
- Support roles only access statuses/references for authorized orders; payout account details are excluded from default exports.
- Data inventory must cover payment DB, ledger, queues/DLQs, logs, reports, file exports, PSP, backups, and tests—each with owner, label, purpose, retention, and deletion handling.
- Staging uses synthetic datasets and PSP sandboxes; build tests for duplicate webhooks, partial refunds, currency mismatches, snapshot restores, and expired records.
- Reject "forever" retention; distinguish records retained under valid obligations from logs, temporary intents, test data, and redundant copies.

**Self-check:** if your solution merely suggests "encrypt card numbers and keep storing them" without examining **eliminating collection**, it has not met minimization goals. Conversely, if dropping journal entries/reference keys prevents reconciliation, the design fails integrity and availability.

## 19. End-of-Lesson Checklist

- [ ] Identified financial data by **content, linkability, and purpose**, not field names alone.
- [ ] Distinguished **data category**, personal data, and policy-based **classification level**.
- [ ] Documented data inventory with source, owner, fields, purpose, recipients, labels, copies, and retention.
- [ ] Selected minimal data for payments, reconciliation, refunds, ledgers, support, and analytics.
- [ ] Assessed PSP/PCI DSS boundaries, avoiding collecting or retaining raw card data unnecessarily.
- [ ] Enforced server-side amount/currency calculation, webhook verification, and idempotency.
- [ ] Excluded out-of-purpose fields from API responses, logs, traces, DLQs, exports, and reports.
- [ ] Appropriately separated permissions to view, modify, refund, transfer funds, and export data.
- [ ] Ensured encryption/tokenization/masking do not substitute for collection limits and authorization.
- [ ] Separated retention and deletion rules by purpose, retention obligations, and copy locations.
- [ ] Tested backups and restores for transaction states, reconciliation, and handling deleted records.
- [ ] Excluded real financial data copies from staging/test environments by default.
- [ ] Defined review triggers for adding vendors, changing schemas, adding purposes, changing retention, or detecting data exposure.

**Conclusion:** Financial data spans many types of information about money, transactions, accounts, and ledgers; its sensitivity depends on **context, linkability, and impact**. Effective protection begins with accurate inventory and classification, eliminating unnecessary raw collection, designing verifiable payment/reconciliation flows, constraining permissions and copies, and fully managing retention and deletion across the entire lifecycle.
