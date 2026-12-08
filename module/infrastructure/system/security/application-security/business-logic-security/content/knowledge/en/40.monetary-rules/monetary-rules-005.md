# Protecting ledger entry integrity

## 1. The security problem to solve

In the **Monetary Rules** chapter, ledger entry integrity is the guarantee that every monetary change is recorded completely, against the right objects, for the right amount, for the right event, and exactly once in terms of business effect. After posting, the history must preserve sufficient evidence to explain why the balance changed.

An API can authenticate the caller, validate JSON, and use parameterized SQL statements yet still allow fraud if it accepts destination accounts from the client, posts entries before approval, or posts the same transaction again upon duplicate requests. This is the class of **business logic security** vulnerabilities: the program runs each command properly, yet violates business rules.

For example, a 100,000 VND collection is recorded under this illustrative model:

| Account | Debit | Credit |
| --- | ---: | ---: |
| Cash at bank | 100,000 | 0 |
| Revenue | 0 | 90,000 |
| Tax payable | 0 | 10,000 |
| **Total** | **100,000** | **100,000** |

If only the cash-at-bank line is saved successfully, the ledger is out of balance. If all three lines are saved twice, the ledger still balances, yet both revenue and cash are wrong. If the lines are posted to someone else's account, the ledger can still balance completely.

Therefore, **Debit/Credit balance is a necessary condition, not sufficient to prove a ledger entry is valid**. You must also control the event source, object-level authorization, state, database transactions, and idempotency.

The accounts and recognition timing in this lesson are technical examples. Production systems require an approved accounting policy for each business operation; never infer that policy merely from funds passing through an API.

## 2. Distinguishing events, entries, and balances

In this lesson, terms are used as follows:

| Concept | Meaning | Example |
| --- | --- | --- |
| Economic event | A monetarily meaningful event confirmed by the system | A successful payment capture |
| Journal | An accounting document comprising related lines | The document recording that capture |
| Entry or journal line | One Debit or Credit line of a journal | Crediting revenue 90,000 VND |
| Ledger account | A ledger account receiving posted lines | Cash at bank, revenue, liabilities |
| Ledger book | A ledger scope sharing the same policy and accounting boundary | VND book of a legal entity |
| Balance projection | Aggregated balance for fast reads | Wallet balance derived from entries |

An HTTP request is not automatically an economic event. Two webhooks with different delivery IDs can still describe the same capture. Conversely, one order can have multiple valid captures or multiple valid refunds.

Therefore, never use `request_id`, webhook delivery ID, or `order_id` alone as the identity for every journal. Identify the exact business unit being posted, such as `(provider, merchant_account, capture_id)`, and normalize it into a server-managed `source_id`.

**The ledger and aggregated balances serve different roles.** In this lesson's design, posted entries are the source used to reconstruct balances. A balance cache is insufficient evidence for funds; an HTTP audit log does not replace a structured journal either.

## 3. Invariants that must be protected

An invariant, or business invariant, is a condition that must hold across all committed states. While constructing a journal inside a transaction, lines may temporarily be incomplete; that partial state must never become a committed result or be published externally.

### 3.1. Structural and monetary invariants

For a journal `J` in one book and one currency:

```text
count(lines(J)) >= 2
amount_minor(line) > 0
side(line) ∈ {D, C}
currency(line) = currency(J) = currency(book)
book(line.account) = book(J)
SUM(amount_minor WHERE side = D)
    = SUM(amount_minor WHERE side = C)
```

Amounts are stored positive; Debit/Credit expresses accounting direction. Do not combine negative amounts with flipping sides unless policy explicitly defines it, as mixing representations can invert limit or refund checks.

Each book in the example has a single currency. A currency-conversion transaction requires linked journals per FX policy, with exchange rates and clearing accounts recorded explicitly. Never add 100 USD and 100 VND and conclude the net difference is zero.

### 3.2. Business meaning invariants

- Every journal must reference a valid, verified event.
- Amounts, currencies, and accounts must be derived by the server from authoritative data and the corresponding policy version.
- An event is posted at most once for the same operation type within the same book.
- State, ownership, and approval conditions must hold at posting time.
- Total accepted refunds must not exceed the remaining refundable amount per policy.
- Limits or balance constraints must hold even under multiple concurrent requests.

### 3.3. Historical invariants

- Posted journals and entries must not be modified or deleted by ordinary business flows.
- Errors are corrected via a new linked journal with a reason and actor.
- Source evidence, approvals, and rule versions must suffice to explain the outcome later.
- Retrying the same operation must resolve to the existing outcome without creating extra monetary effects.

Total Debit equaling total Credit does not prove accounts are right, prices are right, taxes are right, or the caller is authorized. Each invariant must be enforced within its proper scope.

## 4. Threat model: what does an attacker want to corrupt?

| Abuse vector | Why ordinary checks may miss it? | Required control |
| --- | --- | --- |
| Send `amount=1` for a 100,000 VND order | Value is still a valid positive number | Recalculate from finalized data; match payment evidence |
| Replace `creditAccountId` with own account | Account ID exists | Server selects account from policy; verify book and principal |
| Post when record is not yet approved | Caller is allowed to call the API | State machine and approval constraints at posting time |
| Replay successful callbacks multiple times | Each callback carries a valid signature | Deduplicate by economic event |
| Change idempotency key and resend same capture | Request keys differ | Business uniqueness independent of request key |
| Call refunds concurrently | Each individual request fits remaining limit | Lock or conditional update on authoritative total |
| Edit posted lines to hide fraud | Application role has `UPDATE` privilege | Restrict DB privileges, historical immutability, correct via new journal |
| Transfer funds across two tenants | Lines still balance | Object-level authorization and book/account scope constraints |

Webhook signatures only help authenticate origin and message integrity under the provider's scheme. They do not prove the message has not been processed, the merchant matches, the amount matches the order, or the posting timing is valid.

## 5. Designing a data model with clear boundaries

One way to reduce the bug surface is storing only **posted journals** in the official ledger tables. Draft requests or pending-approval requests live in separate business tables. When eligible, the system inserts the journal and all lines within one transaction.

```text
Business request
    DRAFT → PENDING_APPROVAL → APPROVED → POSTED
      └──────────────→ CANCELLED

Official ledger
    Receives a journal only when the posting operation commits successfully
    Never transitions a posted journal back to DRAFT
```

The diagram is an illustrative policy: a system may allow cancellation from other states if conditions are defined clearly. The core rule is that there is no shortcut from unqualified data into the ledger.

The PostgreSQL snippet below illustrates keys and structural constraints. It is **not a complete ledger implementation**: it omits posting functions, multi-line balance enforcement, idempotency tables, permission checks, and outbox tables.

```sql
CREATE TABLE ledger_book (
    book_id          uuid PRIMARY KEY,
    tenant_id        uuid NOT NULL,
    legal_entity_id  uuid NOT NULL,
    currency         varchar(3) NOT NULL,
    amount_scale     smallint NOT NULL CHECK (amount_scale >= 0),
    UNIQUE (book_id, currency)
);

CREATE TABLE ledger_account (
    account_id   uuid PRIMARY KEY,
    book_id      uuid NOT NULL,
    currency     varchar(3) NOT NULL,
    account_code text NOT NULL,
    UNIQUE (account_id, book_id, currency),
    UNIQUE (book_id, account_code),
    FOREIGN KEY (book_id, currency)
        REFERENCES ledger_book (book_id, currency)
);

CREATE TABLE ledger_journal (
    journal_id       uuid PRIMARY KEY,
    book_id          uuid NOT NULL,
    currency         varchar(3) NOT NULL,
    operation_type   text NOT NULL,
    source_type      text NOT NULL,
    source_id        text NOT NULL,
    source_fingerprint text NOT NULL,
    policy_version   text NOT NULL,
    created_by       uuid NOT NULL,
    posted_at        timestamptz NOT NULL DEFAULT now(),
    reversal_of      uuid,
    UNIQUE (journal_id, book_id, currency),
    UNIQUE (book_id, operation_type, source_type, source_id),
    FOREIGN KEY (book_id, currency)
        REFERENCES ledger_book (book_id, currency),
    FOREIGN KEY (reversal_of, book_id, currency)
        REFERENCES ledger_journal (journal_id, book_id, currency)
);

CREATE TABLE ledger_line (
    journal_id   uuid NOT NULL,
    line_no      integer NOT NULL CHECK (line_no > 0),
    book_id      uuid NOT NULL,
    currency     varchar(3) NOT NULL,
    account_id   uuid NOT NULL,
    side         char(1) NOT NULL CHECK (side IN ('D', 'C')),
    amount_minor numeric(30, 0) NOT NULL,
    PRIMARY KEY (journal_id, line_no),
    CHECK (
        amount_minor > 0
        AND amount_minor <= 999999999999999999999999999999
    ),
    FOREIGN KEY (journal_id, book_id, currency)
        REFERENCES ledger_journal (journal_id, book_id, currency),
    FOREIGN KEY (account_id, book_id, currency)
        REFERENCES ledger_account (account_id, book_id, currency)
);
```

Composite foreign keys prevent a line from attaching to a journal in one book while referencing an account in another book. `tenant_id` and `legal_entity_id` are determined via the book; APIs must still look up the book within the authenticated principal's scope rather than accepting an arbitrary UUID.

`source_fingerprint` represents canonicalized source event attributes, such as capture identity, merchant, amount, and currency. It detects conflicting payloads sharing the same source identity; the fingerprint itself does not authenticate the source or replace original evidence.

Columns defining book/account scope and currency must be governed like financially impactful configuration. Never allow arbitrarily editing `amount_scale` on a book that already has data: the same integer would be reinterpreted as a different monetary amount.

### Why is there no `CHECK` that total Debit equals total Credit?

In PostgreSQL, `CHECK` constraints are not a mechanism for guaranteeing conditions across multiple rows in a table. Therefore, do not wrap a `SUM` query in a function and assume `CHECK` will protect the whole journal. See [PostgreSQL documentation on CHECK constraints](https://www.postgresql.org/docs/18/ddl-constraints.html#DDL-CONSTRAINTS-CHECK-CONSTRAINTS).

Protection can be structured as follows:

1. The application role may only invoke controlled posting functions; it has no direct write privileges on ledger tables.
2. That function inserts all journal/line records, validates line counts and totals, and records business state changes in the same transaction.
3. Use a deferred constraint trigger if a balance enforcement barrier at transaction end is desired. The trigger must cover new journals and any line changes affecting totals, including journals with zero lines.
4. Import, backfill, and admin tasks must pass through equivalent rules; never create a write path that bypasses invariants.

If using `SECURITY DEFINER` functions, restrict `EXECUTE` privileges, pin a safe `search_path`, and enforce object scope inside the trust boundary. A privileged function letting callers pass arbitrary books, accounts, and amounts remains a vulnerability.

## 6. Representing money accurately before checking balance

Never use `float` or `double` for money requiring exact precision. In the model above, `amount_minor` is an integer in the smallest unit used by the book:

```text
Book VND, amount_scale = 0:
    100,000 VND → amount_minor = 100000

Book USD, amount_scale = 2:
    12.34 USD → amount_minor = 1234
```

Storage units and rounding rules must be configured per currency, product, and payment connector. Never assume every currency has two decimal places.

In Java, decimal values can be converted explicitly to integers:

```java
// Conversion example; currencyScale comes from authoritative configuration.
BigInteger toMinorUnits(String decimalAmount, int currencyScale) {
    BigDecimal exact = new BigDecimal(decimalAmount)
        .setScale(currencyScale, RoundingMode.UNNECESSARY);
    return exact.movePointRight(currencyScale).toBigIntegerExact();
}
```

`UNNECESSARY` rejects inputs requiring rounding at this conversion step. If the business operation involves tax or exchange-rate rounding, execute it earlier under an explicit policy and persist the result along with the rule version. Never silently truncate fractions to force a journal to balance.

The validation layer must check input length limits, positivity, and DB representation bounds before writing. For fixed-scale columns, do not rely on DB implicit type coercion to catch fractional inputs; data may already have been rounded during coercion. `BigInteger` prevents overflow during Java addition, yet each value must still be checked against storage limits and business bounds.

Rounding differences may only be posted to designated accounts within defined tolerances. Never automatically insert a "plug/balancing" line for arbitrary discrepancies: doing so can turn price-tampering or currency-mismatch bugs into seemingly valid journals.

## 7. Atomic posting workflow

A business-oriented API should accept a narrow command, for example:

```http
POST /orders/{orderId}/post-capture
Idempotency-Key: client-generated-key
Content-Type: application/json

{
  "captureId": "provider-capture-id",
  "expectedOrderVersion": 7
}
```

In this example, the client does not send ledger lines, offsetting accounts, approval flags, or revenue totals. The server fetches authoritative data to construct the journal. Accounting adjustment APIs, if present, need dedicated approvals and permissions.

A processing flow can be organized as:

```text
Authenticate caller; determine tenant and operation scope
Canonicalize command; compute idempotency fingerprint

BEGIN
  1. Claim idempotency key via unique constraint
     - Completed, same fingerprint, caller still authorized:
       return stored result
     - Same key, different fingerprint: reject
     - New request: proceed

  2. Lock authoritative business records
     - Order / refund request / limit account
     - Acquire multi-object locks in a consistent order

  3. Check whether event already has a journal
     - Present with matching valid event: link to existing result
     - Present with conflicting source data: reject and alert

  4. For unposted events, verify against currently locked data
     - Object-level and book permissions
     - State, approval, version, and posting period
     - Verified capture evidence, matching merchant
     - Amount and currency matching finalized business data

  5. Server constructs journal per versioned policy
     - Verify accounts, line count, value bounds, balance
     - Insert journal and all lines

  6. Update source state, authoritative limits/balances
     Write outbox and idempotency result
     Verify end-of-transaction invariants
COMMIT

Return result containing journal_id
```

Existing results must be recognized before applying preconditions meant only for a fresh posting. If the first attempt already transitioned the order to `POSTED`, a valid retry should retrieve the existing journal rather than failing as an invalid-state write. Replays must still check read permission on the result; knowing an idempotency key is not access authority.

The point determining success is **commit**, not inserting the first line. If inserting the second line or saving the idempotency result fails, everything must roll back. If connection drops after commit but before returning the HTTP response, the client reuses the same key to retrieve the result.

Never call external payment services while holding DB locks in this flow. Verifying or executing external payments requires a separate protocol; the ledger records only evidence already verified and persisted. No local SQL transaction can roll back a payment that already succeeded at a provider.

If the ledger is a separate service with its own DB, updating an order in another DB is not part of the same transaction. That requires messaging/outbox/inbox protocols, intermediate states, and reconciliation; the journal inside the ledger itself must still be written atomically at the ledger.

## 8. Idempotency has two independent layers

### 8.1. Request deduplication

An idempotency table typically needs:

| Field | Purpose |
| --- | --- |
| Client/tenant scope and operation type | Prevents keys of other principals from colliding or leaking across boundaries |
| Idempotency key | Identifies one command execution attempt |
| Request fingerprint | Detects key reuse with a different command |
| Journal ID and result | Returns the same committed effect |
| Timestamps and retention policy | Manages operations and retry capability |

The fingerprint must be computed from normalized, business-meaningful fields such as target object, event, expected version, and operation type. Never hash raw JSON indiscriminately so key ordering dictates whether commands match.

Two concurrent requests with the same key must be arbitrated by a unique constraint or equivalent atomic operation. Checking with `SELECT` and then `INSERT` creates a race window. In a single-DB model, claiming the key, writing the journal, and saving the result can share the same transaction; if the transaction fails, the claim rolls back too.

If persisting `IN_PROGRESS` in a separate transaction, you must design leases, takeover rights, and crash recovery. Never infer that an `IN_PROGRESS` row means funds were already posted.

### 8.2. Economic event deduplication

The unique key on journals in the example protects:

```text
(book_id, operation_type, source_type, source_id)
```

Thus, the same capture submitted with two different idempotency keys still does not create two journals. For operations permitting multiple partial refunds, each refund carries its own identity while total refunded amount on the original capture is enforced.

Never use a caller-modifiable ID as the economic event identity. The ID must derive from a trusted source and the appropriate provider/merchant scope. Making `capture_id` alone unique can also fail if IDs are not globally unique across merchants.

When encountering an already-posted event, match immutable facts against the stored record. Never create another journal under a newer price table or account configuration merely because current policy differs from when it first ran.

On unique constraint violations, code must handle transaction state properly. For example, use `INSERT ... ON CONFLICT` with an explicit read flow, or roll back and query/retry in a fresh transaction; never catch SQL errors and continue arbitrarily inside an aborted transaction.

Idempotency does not make the network deliver exactly once. It ensures multiple deliveries or retries of the same operation produce **one business effect** within the protected boundary. Even when idempotency records expire, event-level deduplication constraints in the ledger must remain active.

## 9. Concurrency: journals can balance while balances still go wrong

Suppose a wallet has 100,000 VND available balance. Two 80,000 VND withdrawal requests both read the stale balance:

```text
Request A: reads 100,000 → sufficient funds
Request B: reads 100,000 → sufficient funds
Request A: posts 80,000 withdrawal journal → succeeds
Request B: posts 80,000 withdrawal journal → succeeds

Total withdrawn = 160,000; both journals still balance Debit/Credit.
```

Wrapping each request in a transaction is not enough. The "sufficient funds" condition must be protected against contention on the shared resource.

Common approaches include locking the authoritative aggregate row with `SELECT ... FOR UPDATE`, updating balance atomically via conditional update, or using serializable isolation with full-transaction retry. Pick one clear design and enforce it across all spending paths.

Example conditional update with matching units for balance and amount:

```sql
UPDATE wallet_spending_state
SET available_minor = available_minor - :amount_minor,
    version = version + 1
WHERE wallet_id = :wallet_id
  AND tenant_id = :tenant_id
  AND currency = :currency
  AND available_minor >= :amount_minor;
```

This statement is valid only after the server verifies `amount_minor > 0`, object permissions, and wallet policy. Verify exactly one row was updated, then write the journal in the **same transaction**. If journal insertion fails, the balance deduction must roll back too.

If funds can be reserved, you can define:

```text
available = posted_wallet_balance - active_holds
```

This formula assumes holds have not already been subtracted from `posted_wallet_balance`. When converting a hold into a posted spend, consume the hold and update the posted portion atomically to avoid double-deducting. Slow read caches or lagging replicas must never decide how much may be spent.

Likewise, two refund commands must lock the same capture or the same refund-limit record. Locking only two newly inserted journals does not stop them from jointly exceeding the original capture amount.

Debit/Credit does not mean increase/decrease uniformly across all account types. Never apply a blanket "all ledger balances are non-negative" rule across assets, liabilities, and revenue. Non-negativity constraints belong to specific business concepts like a wallet's available balance.

When locking multiple resources, use a consistent order, such as sorting by ID before locking. PostgreSQL recommends acquiring locks in a consistent order to reduce deadlocks; deadlocks still require bounded retry handling. See [PostgreSQL documentation on explicit locking](https://www.postgresql.org/docs/18/explicit-locking.html).

## 10. Object-level authorization and approvals

Permission `LEDGER_POST` is only a starting point. Posting decisions must bind to specific objects:

```text
Is the actor allowed to execute this operation?
Which tenant/legal entity do source objects belong to?
Are the book and accounts within permitted scope?
Do amount and currency match the approval?
Were approved contents altered after approval?
Does current time still permit posting into the requested period?
```

An approval bound only to `order_id` without content versioning can be abused: a user requests approval for 100,000 VND and edits it to 1,000,000 VND before posting. Lock or verify the version/fingerprint of approved data, and invalidate approval whenever critical fields change.

For high-risk manual adjustments, policy may require distinct maker and checker, role-based limits, and a reason with evidence. These rules must be checked on the server path; hiding an "Approve" button in the UI does not protect the API.

Background jobs and webhooks also need scoped service identities. Never treat them as exempt from book, account, or state checks simply because no human user clicked a button.

## 11. Correcting errors with new journals

For a posted journal, never edit a 90,000 line to 80,000 and save over it. Doing so breaks balance explainability and can make previously exported reports mismatch current history.

One way to correct an error is fully reversing the original journal and posting a replacement journal:

| Journal | Cash at bank | Revenue | Tax payable |
| --- | --- | --- | --- |
| J1: initial entry | Debit 100,000 | Credit 90,000 | Credit 10,000 |
| J2: reverse J1 | Credit 100,000 | Debit 90,000 | Debit 10,000 |
| J3: replacement entry | Per re-approved figures | Per re-approved figures | Per re-approved figures |

J2 must link to J1 via `reversal_of`, keep the same book and currency, and reverse lines strictly per policy. A foreign key alone is insufficient to prove a reversal is valid.

If policy permits full reversal only once, add a unique index on `reversal_of` where non-`NULL`, and insert the reversal journal only after checking the original journal. If partial adjustments are allowed, track adjusted portions and lock the original data when checking totals; do not use a "single-use" constraint for that model.

**Reversing an accounting entry does not equal an actual refund.** A refund is a separate business operation with its own permissions, states, and payment-system evidence. Never let users call `"reverse ledger"` to receive money from a provider without passing refund limits.

If an older period is closed, adjusting journals must follow current-period policy and period-reopening permissions. Store event time, posting time, and effective date separately as needed; never let callers arbitrarily alter `posted_at` to conceal backdating.

## 12. Historical immutability, auditing, and limits of hashes

An append-only design needs protection across multiple boundaries:

- The runtime role lacks `UPDATE`, `DELETE`, `TRUNCATE`, or DDL privileges on ledger tables.
- Posting functions only insert new journals; never append lines to existing journals.
- Deployment, maintenance, and data-recovery roles are separated and properly audited.
- Original evidence, backups, and recovery procedures are verified to preserve business links.

If you forbid `UPDATE` and `DELETE` yet still allow inserting lines into an already-committed journal, history can still be altered. If the application account owns the table or can disable triggers, a trigger blocking edits does not establish the needed privilege boundary.

Traceability data should include journal ID, economic source, tenant/book, actor or service principal, approver, data version, policy version, timestamps, and correction links. Audit logs should not contain access tokens, secret keys, or unnecessary sensitive payment data.

Content hashes can help detect tampering relative to a trusted anchor. However, if an attacker can modify both data and hashes stored in the same DB, they can recompute the hashes. Hash chains also require canonical serialization rules and a trusted anchor outside that modification scope if the goal is detecting privileged tampering.

Therefore, hashes do not replace authorization, transactions, idempotency, or reconciliation. Nor do they prove a collection is business-valid.

## 13. Outbox, aggregated balances, and reconciliation

### 13.1. Publishing events after posting

If code writes a journal and then publishes directly to a message broker, two failure windows exist:

```text
Publish before commit → consumer sees event while DB rolls back.
Commit before publish → process crashes; journal exists without message.
```

A transactional outbox stores the journal and messages to emit in the same transaction. A worker reads the outbox and publishes after commit, potentially redelivering on retries. Consumers need inbox/deduplication by event ID or effect key; an outbox does not make delivery once-only.

If a consumer updates a balance projection in a separate DB, recording "message processed" and updating the projection must be atomic in that DB. If the projection is read-only, accept and display appropriate staleness. If it authorizes spending, it needs a consistency protocol strong enough for the balance invariant.

### 13.2. Structural reconciliation

The following query detects journals missing lines or out of Debit/Credit balance in a single-currency-per-book model:

```sql
SELECT
    j.journal_id,
    COUNT(l.line_no) AS line_count,
    COALESCE(SUM(
        CASE WHEN l.side = 'D'
             THEN l.amount_minor
             ELSE -l.amount_minor
        END
    ), 0) AS net_minor
FROM ledger_journal j
LEFT JOIN ledger_line l ON l.journal_id = j.journal_id
GROUP BY j.journal_id
HAVING COUNT(l.line_no) < 2
    OR COALESCE(SUM(
        CASE WHEN l.side = 'D'
             THEN l.amount_minor
             ELSE -l.amount_minor
        END
    ), 0) <> 0;
```

This is a detective check on stored data, not a replacement for barriers preventing invalid commits. A system that only detects unbalanced journals at end of day could still let users spend incorrect balances all day.

### 13.3. Business meaning reconciliation

Beyond balance checks, look for:

- Successful payment events lacking a corresponding journal.
- Journals lacking valid source evidence or linked to the wrong merchant.
- Mismatches in amount/currency between business source, ledger, and provider.
- Total refunds exceeding capture, or aggregated balance diverging from ledger reconstruction.
- Adjustment journals missing links, reasons, or approvals.
- Stuck outbox items, missed consumers, or projections applied twice.

Reconcile at a consistent cut-off or watermark; comparing two datasets from different timestamps creates false alerts due to lag. Fees, in-flight transactions, and settlement timing need dedicated reconciliation rules.

When discrepancies appear, preserve evidence and isolate the faulty flow according to impact. Never delete journals or create unapproved balancing entries simply to make the reconciliation report zero out.

## 14. Testing logic attack scenarios

Tests should assert committed database state and monetary effects, not just HTTP status codes. Invariants involving DB, authorization, and contention must be verified in an environment with matching transaction/constraint mechanics.

| Scenario | Mandatory outcome |
| --- | --- |
| Tamper amount or inject account fields into request | Does not alter server-determined amount/accounts; out-of-contract fields handled explicitly |
| Use another tenant's order | Rejected; no journal created and no idempotency result leaked |
| Use account from another book with same currency | Rejected by policy and/or foreign key; no partial data |
| Try posting unapproved record or record edited after approval | Rejected based on locked state/version |
| Two concurrent requests, same key and same command | Same business outcome; at most one journal |
| Same key, different command | Rejected; stored result unchanged |
| Two different keys, same valid capture | One journal for that capture |
| Different webhook IDs, same economic event | No duplicate posting |
| Same source identity, differing amount/currency | Not treated as normal retry; rejected and conflict logged |
| Process fails after one entry line | Entire journal and balance changes roll back |
| Commit succeeds then HTTP response lost | Retry returns old journal; no second posting |
| Two concurrent 80,000 withdrawals from 100,000 | Both cannot succeed if policy forbids overdraft |
| Two partial refunds exceeding remaining total | Committed refunds cannot exceed limit |
| Insert negative, zero, wrong-scale fraction, or overflow | Rejected before monetary effects |
| Edit/delete/append line on old journal using runtime role | Blocked by privilege model and designed invariants |
| Reverse same journal twice when only one reversal allowed | Only one reversal accepted |
| Outbox redelivers same message | Projection or consumer does not apply duplicate effect |
| Post into a closed period | Rejected or routed through authorized procedure |

For concurrency tests, use synchronization points so two threads reach the critical section together, then check DB state after both finish. Sending two sequential requests does not prove race condition protection.

You can add property-based tests for posting plans: every valid plan must balance in the right book/currency; a full reversal must cancel the original journal's effect; replays must not increase journal count for the same event. These help uncover rule bugs, though they do not replace real authorization and transaction tests.

## 15. Design smells to review

| Smell | Issue to resolve |
| --- | --- |
| API accepts raw lists of accounts and amounts from any user | Trust boundary too wide; needs business commands and specialized permissions |
| Only checking total debit equals total credit | Does not protect source, object, state, or deduplication |
| Each entry `save()`d in its own transaction | Can commit a partial journal |
| Querying for journal before inserting without business unique key | Two requests can both pass the check |
| Unique idempotency key without unique event constraint | Changing keys still produces duplicate effects |
| Checking sufficient balance from cache | Stale data can allow overspending |
| Using request time as posting timestamp | Callers can manipulate accounting periods or timestamps |
| Editing historical amounts to "match reconciliation" | Loses history and hides root causes of discrepancies |
| Automatically adding plug lines for any mismatch | Masks currency, rounding, or fraud bugs |
| Assuming signed webhooks need no further verification | Lacks replay protection and business matching |

A posting flow is satisfactory when it can explain: **which event created the monetary movement, who was authorized to execute it, which policy generated the lines, why the operation had only one effect, and how all related changes committed or rolled back together**. That evidence must exist in both the design and the posted data.
