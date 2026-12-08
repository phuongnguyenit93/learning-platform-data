# Untrusted client timestamps — Do not grant authority using client-declared time

## 1. A well-formed timestamp is not proof of time

A request may contain `createdAt`, `submittedAt`, `expiresAt`, or `clientTime` in a completely valid format. That does not prove the action actually occurred at that moment, nor does it prove an entitlement or permission is still valid.

A caller can alter the device clock, modify the payload, replay an old request, or send HTTP requests directly. If the server uses that timestamp to decide whether approval is still within the deadline, whether promotional pricing still applies, or whether usage counts toward a quota period, the client is choosing its own authorization conditions.

The critical invariant is:

```text
Client-declared time must not unilaterally decide business authority;
decisions must rely on an authoritative instant or deadline.
```

This lesson uses quote acceptance as an example. It also applies to approvals, payment deadlines, reservations, coupon codes, quotas, asynchronous commands, and declared data sent from offline devices.

## 2. Distinguish types of time before checking

| Time type | Meaning | Can it be used directly as authority? |
| --- | --- | --- |
| Client-declared time | What the sender says about their clock or event | No, unless an appropriate additional trust protocol exists |
| Server-received time | Instant recorded by a trusted server component | Only when the business contract specifically chooses that receipt instant |
| Gate time | Instant the server checks and accepts permission to perform an action | Yes, per defined policy |
| Server-issued deadline | Limit established by the server or authoritative source | Must verify origin, scope, and current state |
| Externally reported time | What a provider reports about an event under their responsibility | Must authenticate origin, event semantics, and command relationship |
| User-chosen business date | Record data, such as service usage date | It is a declaration requiring validation, does not replace the authorization clock |

Field names do not determine trust level. A field named `serverReceivedAt` inside a user-submitted body is still user data if the server does not set or verify it itself.

### 2.1. Timezone normalization does not make data more trustworthy

Converting `2026-12-01T17:00:00+07:00` into a UTC instant enables accurate comparison, but does not prove the user truly sent the request at that time.

Syntax, precision, and provenance are separate concerns. A parseable timestamp can still be a fabricated claim.

## 3. Ways client time is abused in business logic

| Abuse method | Vulnerable design | Consequence |
| --- | --- | --- |
| Backdating `submittedAt` before deadline | Comparing client submission time with deadline | Using expired approvals or quotes |
| Pushing `expiresAt` further out | Accepting expiration from request | Self-extending permissions or reservations |
| Changing request date | Selecting quota bucket by client date | Evading limits or misattributing periods |
| Replaying request with old timestamp | Treating valid timestamp as proof of fresh or unique request | Creating duplicate side effects |
| Claiming completion before cutoff | Trusting `completedAt` to skip a verification step | Bypassing workflow or writing wrong state |
| Altering device clock | Relying on frontend checks or countdowns | Bypassing limits that exist only in the UI |
| Sending future timestamps | Computing freshness via time difference without blocking negatives | Data appears perpetually fresh |

An unsafe example:

```java
// Unsafe: the decision instant is chosen by the client.
if (request.clientSubmittedAt().isBefore(quote.expiresAt())) {
    acceptQuote(quote);
}
```

Renaming the field to `requestTime`, adding “verified” to the name, or moving it to a header does not solve the authoritative-source problem.

## 4. Choose the exact instant a deadline protects

An action passes through multiple timestamps:

```text
t_client  : device claims the user clicked confirm
t_ingress : trusted ingress component receives full request per contract
t_gate    : server checks and accepts business authority
t_commit  : command-accepting transaction commits
t_send    : worker sends request to external provider
t_accept  : external provider accepts
t_finish  : side effect completes
```

One must not check one instant and claim all remaining instants are protected.

### 4.1. Policy at the gate

This lesson's example chooses:

> The quote must still be valid at the time the database checks acceptance, after acquiring the quote lock. Only a committed transaction creates an accepted order.

Under this contract, a user who clicks before the deadline but whose request reaches the gate after the deadline may still be rejected. The UI needs to communicate that condition accurately.

The gate instant is not identical to the commit instant. If the gate passes just before the deadline and commit finishes just after the deadline, the transaction can still be valid under the chosen gate policy.

### 4.2. Policy based on receipt time

A system can commit that any complete request received before the deadline will be processed afterward. In that case, a receipt issued by a trusted server component is required, binding the exact content, object, principal, and receipt instant.

Do not use `clientSubmittedAt` as the receipt. Also define “received” as receiving the full required command, not merely opening a connection or receiving headers while letting the body arrive past the deadline.

Queues, retries, and anti-replay must be designed so one request's receipt cannot be reused for different content.

### 4.3. Policy at the external provider

If an external party only accepts before a deadline, a mechanism is needed where the external party also enforces per contract. Checking a local clock and then sending HTTP still incurs transit and processing time.

One cannot promise a request will never be received late by an external party solely via an `if (now < expiresAt)` check inside the application.

## 5. Authoritative deadlines must bind to the right permissions

A quote is not just a timestamp. It needs to bind to the issued content and scope:

```text
PriceQuote = {
    tenant_id,
    quote_id,
    customer_or_owner_reference,
    content_digest,
    amount_minor,
    currency,
    not_before,
    expires_at,
    state,
    version
}
```

The client is allowed to send the quote ID and expected version per contract. The server reads price, currency, ownership, and deadline from managed sources; it does not take those values back as truth just because they once appeared in a response.

Acceptance conditions can be:

```text
correct_tenant_and_authorized_principal
AND quote.state == OPEN
AND quote.version == expectedVersion
AND quote.not_before <= t_gate
AND t_gate < quote.expires_at
AND content_and_business_conditions_still_apply
```

### 5.1. Use half-open intervals

With the interval `[not_before, expires_at)`, exactly at `expires_at` it is expired. Rules must be consistent across services, databases, and components actually granting authority.

Do not let the frontend use one comparison operator, the API use another, and workers silently add extra time.

### 5.2. Do not extend on reads or retries

If reading a quote resets `expires_at = now + TTL` each time, users can keep a price alive indefinitely by reloading.

Extending or issuing a new quote is a decision with its own policy. It may require repricing, rechecking promotions, quotas, or other conditions. Do not silently alter the old deadline just to let a request pass.

## 6. Server time sources also need clear semantics

### 6.1. One trusted source for the decision point

For shared data within a single database, database time can be chosen for the gate. Across multiple services, the source, synchronization method, and acceptable skew bounds must be defined.

“Server time” is not an arbitrary value from whichever node is most convenient. If nodes drift significantly, the same entitlement could be accepted in one place and rejected in another.

### 6.2. UTC clocks and interval timers

In Java, `Instant` is suitable for representing an absolute point in time, whereas an in-process monotonic time source can be useful for measuring durations or local timeouts.

Do not persist a value from `System.nanoTime()` and treat it as a UTC timestamp or compare it directly across machines or restarts. It does not replace durable deadlines on business records.

### 6.3. Server clocks do not guarantee monotonicity on their own

System clocks can be adjusted. Calling a wall-clock function does not mean that time is a monotonic counter or perfectly accurate.

If business requires ensuring an entitlement already confirmed expired cannot revive, durable expired state or authoritative observed markers paired with proper time design may be needed. Do not reset `EXPIRED` back to `OPEN` just because a later clock reading is smaller.

A maximum observed timestamp does not prove the system knows all elapsed time while it was not observing. The limits of the mechanism must be accurately described, especially in distributed models or during clock incidents.

## 7. Transactions and lock wait time

A subtle bug is capturing time before waiting on a lock:

```text
09:59:58  Transaction starts, app captures now.
09:59:59  Waits on quote lock.
10:00:00  Quote expires.
10:00:02  Acquires lock and reuses now from 09:59:58 to accept order.
```

Under a post-lock gate policy, that acceptance is wrong. The timestamp used for checking must align with the point where the server actually accepts authority.

### 7.1. Semantics of PostgreSQL time functions

In PostgreSQL, `now()` and `CURRENT_TIMESTAMP` reflect the start of the current transaction. A long transaction does not automatically get a fresh value when re-evaluating those expressions.

`statement_timestamp()` reflects when the statement began, whereas `clock_timestamp()` reflects real wall-clock time when evaluated. A statement starting before a lock wait can also carry an unsuitable timestamp if the contract requires checking after that wait.

This lesson's example locks the quote row first, and then the claim statement captures a fresh instant via `clock_timestamp()`. That instant is the defined gate, not commit time or external acceptance time.

### 7.2. Locking data does not stop the clock

Holding a row lock does not freeze time validity. A quote or approval can still cross its deadline while a transaction is running.

Keep transactions short, avoid external network calls, and do not capture timestamps in controllers assuming they remain fresh at write time.

## 8. Java example: accepting a quote without trusting client time

### 8.1. Input contract

A request might be:

```http
POST /price-quotes/quote-123/acceptances
Authorization: Bearer <access-token>
Idempotency-Key: 025dcf43-bbc1-4da5-9288-06e49840ff7d
Content-Type: application/json

{
  "expectedVersion": 18,
  "clientObservedAt": "2026-12-01T16:59:59+07:00"
}
```

The example allows `clientObservedAt` as optional telemetry. It does not decide price validity, does not overwrite `acceptedAt`, and is never passed down into the deadline check statement as an authoritative time source.

An API can also disallow client timestamps on this action. In that case, out-of-contract fields must follow the endpoint's input policy. Either way, deadline checks from a server source remain required.

### 8.2. Illustrative service

This is an illustrative design using Spring transactions. Repositories, policies, and data types must be implemented; constructor injection is omitted.

```java
@Service
public class QuoteAcceptanceService {
    private final PriceQuoteRepository quotes;
    private final OrderRepository orders;
    private final QuoteAcceptancePolicy policy;
    private final IdempotencyRepository idempotency;
    private final WorkflowAuditRepository audits;
    private final OutboxRepository outbox;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public QuoteAcceptanceReceipt accept(
            VerifiedActor actor,
            AcceptQuoteCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndBounds();

        PriceQuote quote = quotes.lockForUpdate(
                actor.tenantId(), command.quoteId())
            .orElseThrow(QuoteNotFoundException::new);

        // Object permission; state guard for a fresh claim
        // and time validity are checked separately.
        policy.requireAcceptanceAuthority(actor, quote);

        CommandScope scope = new CommandScope(
                actor.tenantId(), quote.id(),
                actor.canonicalSubjectId(),
                "ACCEPT_QUOTE", command.idempotencyKey());
        String fingerprint = fingerprints.forQuoteAcceptance(command);

        var previous = idempotency.find(scope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        quote.requireOpenAtVersion(command.expectedVersion());
        policy.requireOtherAcceptanceConditions(actor, quote);

        // Repository retrieves DB time at the gate itself.
        // Never pass clientObservedAt as now or deadline.
        QuoteClaim claim = quotes.claimIfValidNow(
                actor.tenantId(), quote.id(), quote.version())
            .orElseThrow(QuoteNotAcceptableNowException::new);

        UUID orderId = UUID.randomUUID();
        orders.insertFromServerQuote(
                orderId, quote, claim, actor.canonicalSubjectId());

        audits.appendQuoteAccepted(actor, orderId, quote, claim);
        outbox.appendOrderCreated(
                UUID.randomUUID(), actor.tenantId(), orderId);

        QuoteAcceptanceReceipt receipt = new QuoteAcceptanceReceipt(
                orderId, quote.id(), claim.checkedAt(),
                claim.amountMinor(), claim.currency());
        idempotency.insert(scope, fingerprint, receipt);
        return receipt;
    }
}
```

`final` dependencies must be initialized via constructor. With typical proxy-based Spring transactions, calls must pass through a managed bean and repositories must share the same transaction manager.

The example only illustrates quote time validity and order creation from an accepted quote. Inventory, quotas, promotion holds, approvals, or additional invariants must be added to the protocol when business requires; this is not a complete checkout.

Price, currency, and order content must come from the authoritative quote snapshot. Do not take client-sent timestamps or prices to compensate for an invalid quote.

### 8.3. Claim statement with its own check instant

After the service locks the quote, the repository can use SQL such as:

```sql
WITH gate_time AS MATERIALIZED (
    SELECT clock_timestamp() AS checked_at
)
UPDATE price_quote q
SET state = 'CONSUMED',
    consumed_at = g.checked_at,
    version = q.version + 1
FROM gate_time g
WHERE q.tenant_id = :tenantId
  AND q.id = :quoteId
  AND q.state = 'OPEN'
  AND q.version = :expectedVersion
  AND q.not_before <= g.checked_at
  AND g.checked_at < q.expires_at
RETURNING q.id,
          q.version,
          q.amount_minor,
          q.currency,
          q.content_digest,
          g.checked_at,
          q.expires_at;
```

The `:` markers are data-access bind parameters. Success must return exactly one row. Zero rows means authority was not claimed under those conditions; a connection or SQL error must not be blindly turned into a definitive “quote expired” conclusion.

`MATERIALIZED` here ensures the same `checked_at` is used across the check. It does not make the statement and commit instantaneous, nor does it provide a timing guarantee at external providers.

Appropriate business constraints must be added, such as one quote producing only one accepted order in this model. Audit, order, quote state, and idempotency must commit or roll back together.

## 9. Replay and idempotency must not be decided by timestamps

An old timestamp does not prove a request was already processed. A new timestamp also does not prove it is a different intent.

Do not use `(objectId, clientTime)` alone for deduplication. A caller can change the time on the same intent or send two requests with identical timestamps.

Distinct protective layers:

| Layer | What does it protect? |
| --- | --- |
| Expiration | Can a new action be accepted at the gate? |
| Idempotency | Does retrying the same command recreate side effects? |
| Version and state | Is it operating on a still-valid snapshot? |
| Business constraints | Can a quote or obligation be accepted multiple times? |

### 9.1. Retrying after the quote expired

If the command committed validly beforehand, the same key and same intent can return the old receipt after appropriate permission checks. This is reading the result of the prior claim, not using an expired quote to create a new order.

A new key must go through current guards. A `CONSUMED` or expired quote must not be re-accepted just because the client sends a `clientObservedAt` prior to the deadline.

### 9.2. Telemetry and fingerprinting

If `clientObservedAt` is strictly telemetry that does not affect intent, the contract can exclude it from the business fingerprint. Changing telemetry then must not alter command outcome.

If a timestamp truly is business data of the intent, it must participate in content binding per policy and still be evaluated at its proper trust level. Do not label it telemetry in code yet use it to select deadlines or calculate prices downstream.

### 9.3. IDs containing timestamps are not proof of time

A request ID or identifier containing a client-generated timestamp component is still client data. Do not infer pre-deadline authority from lexicographical order or the time portion embedded in that ID.

## 10. Timestamps in headers, tokens, and signatures

### 10.1. Headers are not inherently trustworthy

Headers such as `Date`, `X-Client-Time`, or `X-Received-At` sent by the caller must not be used as the server clock.

If a trusted gateway attaches a receipt timestamp, that metadata transport path must be protected, spoofed headers from clients handled, and the timestamp bound to the actual request. Do not let a special header name create a trusted source by convention alone.

### 10.2. Signatures prove who spoke, not automatically that what was said is true

A client signing a payload containing `occurredAt` shows the signing origin per the verified mechanism. If the client could still pick an arbitrary time, the signature does not turn the timestamp into an authoritative clock for server deadlines.

Conversely, a server-issued quote token can protect deadlines and content decided by the server. It still requires verifying issuer, scope, relevant user or tenant, revocation status, and replay per the chosen model.

### 10.3. Token timestamps do not substitute for all business timestamps

A newly issued or refreshed token does not prove the user just completed step-up authentication, just approved, or just submitted a command before a deadline.

Understand the exact semantics of each claim from a trusted issuer. Do not take one signed timestamp and apply it to a different event that the issuer did not attest to.

## 11. Callbacks and events from external systems

A provider may report:

```json
{
  "executionId": "exec-123",
  "providerReportedAt": "2026-12-01T10:00:03Z",
  "status": "SUCCEEDED"
}
```

The system must authenticate the source and bind to the exact execution command, tenant, amount, or content per protocol. The timestamp in the callback does not replace those checks.

It is good practice to distinguish:

```text
provider_reported_at : time the provider reported for the event
server_received_at   : time our system received the event
processed_at         : time processed per chosen model
```

Do not overwrite server audit timestamps with the time in the payload and lose evidence of latency or receipt order.

### 11.1. Arriving late does not mean no side effect

A success callback arriving after a deadline does not prove the command was invalid, because authority may have been established at the gate earlier per contract. Nor should it revive a canceled workflow or open a path to disburse again.

If the deadline truly applies at the provider, reconcile using evidence and capabilities supported by the external protocol. When outcomes are unclear, use reconciliation workflows rather than editing timestamps to match desired states.

### 11.2. Event ordering must not rely solely on client clocks

Two events may have skewed clocks or arrive out of order. The state machine needs command identifiers, versions, sequences, or suitable ordering mechanisms, rather than simply picking the payload with the largest timestamp as the latest state.

## 12. Offline data and declared business dates

An app may legitimately receive data late, such as expenses incurred while the device had no network. Separate two questions:

- When does the user claim the event occurred?
- Does the system still permit accepting or executing that business action right now?

`claimedOccurredAt` can be data to persist and check evidence against. It does not move `serverReceivedAt` into the past or allow an expired approval to be reused.

### 12.1. Late-acceptance policies must be explicit

A late-acceptance window, additional checks, or exception approval may be needed. Those must be determined and audited by the server, not controlled by a `wasOffline=true` flag the client uses to bypass deadlines.

If proving an event was genuinely recorded before a cutoff on the device is required, a protocol and trust model sufficient for that requirement are needed. A file signed with a client key that lets the client pick any time does not by itself satisfy time-attestation requirements.

### 12.2. Service dates can be valid inputs

Allowing users to select a service date or requested delivery date is not a vulnerability. The server needs to validate date ranges, edit permissions, evidence, and relevant business conditions.

The vulnerability arises when using that declared date to self-grant authority that depends on an authoritative clock, such as attributing a new request into an old quota period without an enabling policy.

## 13. Time-based quotas, promotions, and reservations

### 13.1. Time buckets must be policy-defined

If limits are calculated daily or periodically, explicit timezones and bucket rules are needed. Do not pick buckets using `clientDate` and let callers shift expenses to another day at will.

When a request waits across a period boundary, it must be clear at which instant the quota is claimed. Gate, bucket, and claimed usage must remain consistent via transactions or suitable synchronization mechanisms.

### 13.2. Promotion and quote deadlines

If a promotion must still be valid at order acceptance, the quote or gate must reflect that condition. A previously issued locked price does not automatically prove a promo code remains usable under every policy.

Do not use a client-sent `couponAppliedAt` to treat a discount as used before expiration.

### 13.3. Reservation expiration does not undo all side effects

If resources were already handed off to a valid execution command, a reservation deadline passing must be handled according to the hold-and-execution contract. Do not simultaneously let the worker proceed while returning resources to the pool as if no command had been accepted.

Every release or compensation action must reference the exact original reservation or side effect and prevent duplicate execution. Changing timestamps does not resolve this invariant.

## 14. Clock skew tolerance and user experience

### 14.1. Tolerance must be a server policy

If grace periods or tolerances exist, define who qualifies, for which actions, and how much. Do not accept arbitrary `clockSkewSeconds` or `gracePeriod` from the client.

Do not automatically add a token verification mechanism's clock skew tolerance onto business deadlines. Those are two potentially different contracts.

Multiple layers each adding “a little bit” can extend entitlements beyond intent. Know the exact final deadline that the authoritative execution path actually enforces.

### 14.2. Countdowns are only guidance

The UI can display the server deadline and estimate remaining time to help the user decide. The server still enforces at the gate.

When a quote expires, prompt to fetch a new quote and re-confirm. Do not silently swap price or deadline and execute as if the user agreed to the new content.

### 14.3. Errors must report the true status

Expiration is a failure that may require a new decision. Failure to reach the time source or indeterminate processing status is a different error.

Do not turn a database error into “quote expired”, nor treat a provider timeout as unaccepted validation. Recovery paths must preserve intent and idempotency.

## 15. Auditing and managing client timestamps

Audits should store separately:

- The server instant used to evaluate authority.
- The checked deadline, version, and source snapshot.
- Relevant actor, tenant, object, and command.
- Client- or provider-declared time when legitimately needed, with clear origin labels.
- Server receipt and processing times if latency analysis is required.

Do not let client timestamps overwrite `approvedAt`, `consumedAt`, `createdAt`, or authoritative audit markers via a generic update mapper.

Telemetry also needs format, size, and range limits. Do not let diagnostic-only data cause overflows, parse errors, or influence command processing logic.

| Signal | What to investigate |
| --- | --- |
| Many requests declare pre-deadline time yet arrive after deadline | Client holding stale data, latency, or deliberate clock backdating |
| Client timestamp far in the future | Device error, wrong unit, or attempt to keep data perpetually fresh |
| Entitlement still usable after server deadline | Path trusting client time, stale cache, or wrong gate instant |
| Expiration errors spike during lock contention | UI, latency, and gate contract need review |
| Deadlines extend on every read | Possible unintended auto-renewal |
| Callback and audit timestamps overwrite each other | Loss of provenance and difficult reconciliation |

Do not log tokens in links or entire raw payloads just to compare timestamps. Use controlled diagnostic fields and appropriate audit access controls.

## 16. Testing boundaries and logic abuse scenarios

### 16.1. Clients must not control deadline outcomes

| Scenario | Outcome to prove |
| --- | --- |
| Server past deadline, client declares pre-deadline | No new authority granted per gate contract |
| Server within deadline, client declares future time in telemetry | Telemetry does not shift authorization instant; input still undergoes separate validation |
| Client sends new `expiresAt` or equivalent alias | Does not overwrite authoritative deadline |
| Client changes device clock | Does not alter server-based decision |
| Client sets `X-Received-At` itself | Not treated as trusted receipt instant |
| Client signs an optional timestamp | Not elevated to authoritative time outside contract |
| Optional timestamp omitted | Does not disable server deadline checks |
| Malformed or out-of-range timestamp | Controlled failure, does not default to a favorable time |

If the endpoint rejects those time fields, test out-of-contract field rejection. Then still run separate tests with well-formed payloads to prove genuinely expired quotes are blocked; an unknown-field error does not prove time checking works.

### 16.2. Testing time boundaries

For pure Java logic, use `Clock` or a controllable time abstraction to test:

```text
t < not_before       → not yet usable
t == not_before      → usable
not_before < t < end → usable
t == end             → expired
t > end              → expired
```

Other conditions must still hold. Use the actual precision of the data type; do not assume a nanosecond difference in Java is preserved verbatim by the database.

Mocking `Clock` in Java does not change `clock_timestamp()` in PostgreSQL. Tests must know which time source the production path truly uses.

### 16.3. Testing lock waits crossing expiration

Use independent transactions and controlled synchronization points:

```text
T1 holds lock on quote.
T2 starts quote-acceptance request before deadline and blocks on lock.
Once authoritative time source passes deadline, T1 releases lock.
T2 acquires lock and executes gate.

Expectation: T2 does not reuse pre-wait time to accept the quote.
```

With direct DB clocks, observe DB timestamps or use explicitly designed test time mechanisms, along with bounded timeouts. Do not rely on arbitrary sleeps as proof that a deadline was definitely crossed.

Integration tests must also catch mistakenly replacing the gate with transaction start time. Tests using pre-expired quotes verify basic rejection paths but do not replace this lock-wait test.

### 16.4. Retries, replays, and atomicity

1. Command committed before deadline, response lost, retried with same key after deadline: return old result per read permissions, do not create a new order.
2. New key using a consumed or expired quote: not accepted again.
3. Changing client timestamp on the same intent: does not reopen authority or bypass fingerprint per contract.
4. Failure writing order, audit, or mandatory outbox: quote state and related data roll back together.
5. Two concurrent requests on the same quote: do not create two orders violating the example's uniqueness rule.
6. New quote issued: re-validate content and conditions, do not merely extend the old quote's timestamp.

Inspect quote, order, idempotency, audit, and outbox records, not just HTTP status. Repository mocks cannot prove locking or commit boundaries.

### 16.5. Offline, callbacks, and quota periods

Verify late-arriving data does not gain authority from `occurredAt`, callbacks do not alter server audits, and client dates cannot pick quota buckets outside policy.

If the system has a pre-deadline intake or grace mechanism, separately test source evidence, content binding, time limits, and anti-replay. Do not treat that exception as a bypass branch for any request tagged offline.

## 17. Design pitfalls to avoid

| Practice | Why it is wrong | Alternative |
| --- | --- | --- |
| Comparing `clientSubmittedAt` to deadline | Caller can backdate time | Gate instant or server receipt per contract |
| Accepting `expiresAt` and storing directly | Client extends own rights | Deadline from authoritative source |
| Capturing `now` before lock wait | Uses stale instant after expiration | Capture appropriate time at the gate |
| Using transaction start time for current gate | Long transactions can cross deadlines | Choose proper time-source semantics |
| Normalizing UTC then trusting data | Solves representation, not provenance | Verify provenance and scope |
| Client signature turns timestamp into truth | Signer can still pick arbitrary time | Suitable time protocol and trust model |
| Refresh token equals fresh approval or re-auth | Confuses event semantics | Use exact evidence for exact action |
| Using timestamp as deduplication key | Times can be altered or collide | Separate idempotency and obligation constraints |
| Extending quote on every read | Rights never truly expire | Issue or extend via controlled actions |
| Quota by client-declared date | Requests can shift across periods | Server-determined buckets and gates |
| Reopening unclear command on expiration | May create duplicate financial effects | Track command and reconcile |
| Callback overwrites all audit timestamps | Loses origin and latency evidence | Store declared and server times separately |

## 18. Design exercise

Design a feature to accept a time-limited quote, create an order once, and process via worker. The app can send device-clock telemetry and some requests arrive after the user loses connectivity.

Describe:

1. Does the deadline protect `t_ingress`, `t_gate`, `t_send`, or another instant, and why?
2. Which sources are authoritative for the deadline and the check instant?
3. How are tenant, principal, content, price, and version bound to the quote?
4. Why must `clientObservedAt` not be used to accept an expired quote?
5. When a transaction waits on a lock past the deadline, where does the gate get its time?
6. How does a retry after commit differ from a new request after expiration?
7. If offline data or pre-deadline full receipt is to be accepted, what server evidence and limits are required?
8. Which tests prove that API, worker, quota, and callbacks do not use client time as out-of-contract authority?

A satisfactory design keeps each timestamp's source explicit, picks the right authorization point, and never lets a time claim substitute for the evidence the business truly requires.
