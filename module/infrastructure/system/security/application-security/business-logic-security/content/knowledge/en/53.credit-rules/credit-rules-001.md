# Credit limit ownership — Ownership and usage rights for credit limits

## 1. Objectives and scope

In the **Credit Rules** chapter of the business logic security module, credit limit ownership defines the rules that determine **which principal owns a credit limit and who is permitted to act on it**. Checking the available amount is only one part of the problem. A transaction is still wrong if the amount is valid, yet the system reserves funds against another customer's credit limit, refunds to a different account, or lets an employee increase a limit themselves and use it.

This lesson uses a deferred-payment purchasing system as an example. A provider grants a credit limit to an individual or corporate customer; each order can reserve part of that limit, then record an outstanding balance or release the reservation. This is an illustrative technical model, not legal regulation or a complete model for all credit products.

After this lesson, you will be able to:

- Distinguish the credit limit owner, the actor performing the operation, the tenant, and the credit limit management service.
- Write invariants binding orders, credit accounts, and reservations to the same authorized principal.
- Design object-level authorization checks, state transitions, transactions, and idempotency.
- Detect ID substitution, approval bypass, overspending due to race conditions, and duplicate credit limit restorations.
- Define observable tests against committed data.

## 2. "Ownership" has multiple layers of meaning

### 2.1. Distinguishing principals

| Component | Meaning in the example | Must not be inferred automatically |
| --- | --- | --- |
| `tenant_id` | Organization or tenant scope in the system | Same tenant does not mean access to every credit limit |
| `customer_id` | Customer granted the credit limit, which may be a business | Not necessarily equal to the logged-in user ID |
| `actor_id` | Human user or workload sending the command | Having a login account does not mean having spending permission |
| `credit_account_id` | Account tracking a limit by product and currency | Knowing an ID does not prove ownership |
| `reservation_id` | Reservation held for a specific order | Not an amount that can be transferred to an arbitrary account |
| Credit service | Service authorized to write limit state | Having technical permission to write data is not unconditional business authority |

For example, Company A is `customer_id=C-A`. Employee Lan has `actor_id=U-LAN` and is authorized to make purchases on behalf of Company A. The credit limit still belongs to Company A when Lan leaves the company; revoking Lan's permissions does not transfer the outstanding balance or limit to another principal.

In another system, the entity granted the credit limit might be a credit contract or a corporate group. In that case, model that principal explicitly. Do not use email addresses, display names, branches, or "same conglomerate" relationships to infer shared usage rights automatically.

### 2.2. Separating read, usage, and administrative permissions

Someone may be allowed to view a credit limit without being allowed to create a reservation. Someone allowed to make purchases is not necessarily allowed to raise the limit. Using the corporate example:

| Operation | Typical permission conditions |
| --- | --- |
| View available balance | Has read permission on the corresponding customer's credit account |
| Reserve for an order | Has permission to purchase on behalf of the owner; order is eligible and belongs to the same principal |
| Record outstanding balance | Order fulfillment flow has permission to capture an approved reservation |
| Release reservation | Valid cancellation/expiration flow tied to the original reservation |
| Record debt repayment | Collections service has verified and reconciled payment evidence |
| Change credit limit | Credit administration role, following a separate approval workflow |
| Change account owner | Not exposed via a standard profile-edit API; requires a dedicated transfer workflow |

OWASP emphasizes that object IDs, even unpredictable UUIDs, do not replace access control checks. Every read or modification of a credit account must verify the relationship between the caller and that object. [Source: OWASP IDOR Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html).

## 3. Write invariants before designing endpoints

### 3.1. Ownership invariants

For a reservation request, the system must guarantee:

```text
trusted_context.tenant_id = order.tenant_id = credit_account.tenant_id

authorized_customer_id = order.customer_id = credit_account.customer_id

reservation.credit_account_id = credit_account.id
reservation.order_id = order.id

order.currency = credit_account.currency = reservation.currency
```

`authorized_customer_id` is the principal whom the backend has verified the actor is authorized to represent for **the operation being performed**. It is not a `customerId` field taken directly from the request. Claims in a token must also match permission revocation and policy freshness requirements.

Once a reservation is created, its relationship to the original account and order must remain unchanged. Capture, release, expire, or repayment commands must resolve back to the original objects rather than letting the client choose which account is affected.

If a product supports shared credit limits, replace the simple owner equality with an explicitly modeled delegation relationship, such as `customer -> approved_credit_pool`. Do not skip checks simply because multiple customers belong to the same tenant.

### 3.2. Amount invariants

For a model that does not allow exceeding the credit limit:

```text
L = granted credit limit
U = recorded unpaid balance (used)
R = total reserved amount
A = available amount = L - U - R

L >= 0; U >= 0; R >= 0
U + R <= L

reserve(x) is only permitted when x > 0 and x <= A
```

For example, in the same VND currency: `L=100,000,000`, `U=60,000,000`, `R=15,000,000`, so `A=25,000,000`. An order of 20,000,000 can be reserved if permission and state conditions are also valid. An order belonging to customer B cannot use this account even if the amount is less than 25,000,000.

Money requires an exact representation. The SQL example below uses `BIGINT` integers in the smallest agreed unit for each currency. For VND in this example, one stored unit equals one dong. Do not use `double` or let the client choose conversion factors. If decimal inputs are accepted, validate scale, range, and convert accurately before updating.

Reducing a limit below current usage is a separate policy decision. There are two different design choices:

- This lesson's strict model: reject updating `L` if it would cause `U + R > L`.
- Products that allow an account to be over-limit after adjustment: record an over-limit state, block new credit issuance, and redefine the invariants accordingly.

Do not allow the second option while keeping the first option's database constraints unchanged.

### 3.3. Lifecycle and effect invariants

This lesson's minimal model only supports **full** reserve, capture, and release:

| Command | Required state | Balance change | Result |
| --- | --- | --- | --- |
| Reserve `x` | Order is eligible; account allows new issuance | `R := R + x` | Creates `HELD` reservation |
| Capture | Reservation is `HELD`, not expired; fulfillment conditions remain valid | `R := R - x`, `U := U + x` | `CAPTURED` |
| Release | Reservation is `HELD`; valid cancellation basis exists | `R := R - x` | `RELEASED` |
| Expire | Reservation is `HELD`; due according to backend clock | `R := R - x` | `EXPIRED` |
| Repay | Debt exists and payment event is valid | `U := U - p`, with `0 < p <= allocated debt` | Records separate repayment entry |

Capture does not increase total utilization `U + R`; it converts a reservation into used balance. Paying off a captured item is a repayment or a substantiated entry reversal, not re-running release on the old reservation.

```mermaid
stateDiagram-v2
    [*] --> HELD: Reserve approved
    HELD --> CAPTURED: Valid capture
    HELD --> RELEASED: Valid cancellation
    HELD --> EXPIRED: Expired
    CAPTURED --> [*]
    RELEASED --> [*]
    EXPIRED --> [*]
```

The three terminal states must not transition back to `HELD` by editing the status field. Another financing attempt requires a new workflow and a new business identifier managed by the backend. If partial capture, partial refund, or multiple repayment installments are needed, you must track remaining amounts and a ledger recording each effect; do not apply this simple table verbatim.

## 4. A principal-substitution attack flow

Suppose an API has this design:

```http
POST /api/credit/reserve
Content-Type: application/json

{
  "customerId": "C-B",
  "creditAccountId": "LIMIT-B",
  "orderId": "ORDER-A",
  "amount": 20000000
}
```

An actor belonging to customer A can replace `customerId` and `creditAccountId` with B's data. The endpoint might still use a valid JWT, parameterized queries, and transactions, yet be abused if it only checks that the account exists and has sufficient funds.

The core mistake is letting the client dictate business relationships:

```java
// Unsafe example: does not bind actor, owner, and order.
CreditAccount account = repository.findById(request.creditAccountId());
if (account.availableMinor() >= request.amountMinor()) {
    repository.addReserved(account.id(), request.amountMinor());
}
```

Changing IDs to UUIDs does not fix this. A valid ID can leak through logs, shared links, or other endpoints. Checking a generic `BUYER` role also fails to answer which customer this BUYER is authorized to purchase on behalf of.

A narrower input design:

```http
POST /api/orders/ORDER-A/credit-reservations
Idempotency-Key: reserve-order-a-attempt-1
Content-Type: application/json

{
  "creditAccountId": "LIMIT-A",
  "expectedOrderVersion": 7
}
```

IDs in the HTTP example are human-readable symbols; the SQL implementation below uses UUIDs. `creditAccountId` is still only a client-suggested choice. The backend verifies the account, order, owner, and currency; the amount comes from the backend-validated order version. `expectedOrderVersion` guards against using stale quotes, not proof of authorization.

Do not bind requests directly to the credit account entity. The DTO should allow only the exact required fields; the API contract should reject unsupported fields such as `customerId`, `reserved`, `approvedLimit`, or `status`.

## 5. Trusted data sources and authorization enforcement points

### 5.1. Obtaining identity and scope from the backend

The processing flow needs to establish:

1. The actor is authenticated from a session, verified token, or workload identity.
2. The active tenant is one the actor is allowed to access. A tenant selection header is merely an input that must be verified.
3. The delegation grant for the customer is active and permits the exact action, such as `CREDIT_RESERVE`.
4. Both the credit account and the order belong to the authorized principal.
5. Amount, currency, and price version come from server-side business state.

A scoped query pattern, after verifying authority to represent the customer:

```sql
SELECT tenant_id, id, customer_id, currency,
       limit_minor, used_minor, reserved_minor, state
FROM credit_account
WHERE tenant_id = :trusted_tenant_id
  AND id = :requested_credit_account_id
  AND customer_id = :authorized_customer_id
FOR UPDATE;
```

All values are bound via prepared statements. `requested_credit_account_id` may come from the client; the other two values must come from the verified context. Never look up by ID and use the balance before verifying ownership.

A system may return the same public response for "does not exist" and "access denied" to avoid leaking account existence. Internal logs still distinguish the cause according to data observability policy.

### 5.2. Permission revocation also has race conditions

If the authorization check runs outside the transaction, the actor's permission could be revoked between the check and the reservation. Clearly define the linearization point for permissions: do commands approved prior to revocation remain valid or not?

In a shared-database design, you can lock the active delegation record before locking the credit account; the revocation flow must contend on that same record. Keep a consistent lock order across related flows. Locking only the credit account does not automatically lock the delegation table.

If permissions come from another service, a local transaction does not provide cross-service atomicity. An explicitly designed mechanism is needed, such as a policy version accepted at the enforcement point, a scoped and time-bounded authorization grant, or an appropriate coordination protocol. Avoid describing "re-checking permissions" as if it automatically eliminates all race windows.

## 6. Illustrative storage model

The following DDL uses PostgreSQL and focuses on the three tables in this lesson. Customer, order, and permission tables already exist in the assumed system. When implementing, add foreign keys to those tables using tenant-scoped keys; this abbreviated snippet does not by itself enforce the ownership relationship between orders and accounts.

```sql
CREATE TABLE credit_account (
    tenant_id       UUID NOT NULL,
    id              UUID NOT NULL,
    customer_id     UUID NOT NULL,
    currency        CHAR(3) NOT NULL,
    state           TEXT NOT NULL
                    CHECK (state IN ('ACTIVE', 'SUSPENDED', 'CLOSED')),
    limit_minor     BIGINT NOT NULL CHECK (limit_minor >= 0),
    used_minor      BIGINT NOT NULL DEFAULT 0 CHECK (used_minor >= 0),
    reserved_minor  BIGINT NOT NULL DEFAULT 0 CHECK (reserved_minor >= 0),
    PRIMARY KEY (tenant_id, id),
    CHECK (used_minor <= limit_minor),
    CHECK (reserved_minor <= limit_minor - used_minor)
);

CREATE TABLE credit_reservation (
    tenant_id          UUID NOT NULL,
    id                 UUID NOT NULL,
    credit_account_id  UUID NOT NULL,
    order_id           UUID NOT NULL,
    amount_minor       BIGINT NOT NULL CHECK (amount_minor > 0),
    currency           CHAR(3) NOT NULL,
    state              TEXT NOT NULL
                       CHECK (state IN ('HELD', 'CAPTURED',
                                        'RELEASED', 'EXPIRED')),
    expires_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, order_id),
    FOREIGN KEY (tenant_id, credit_account_id)
        REFERENCES credit_account (tenant_id, id)
);

CREATE TABLE credit_command (
    tenant_id          UUID NOT NULL,
    actor_id           UUID NOT NULL,
    operation          TEXT NOT NULL,
    idempotency_key    TEXT NOT NULL,
    credit_account_id  UUID NOT NULL,
    request_hash       TEXT NOT NULL,
    state              TEXT NOT NULL
                       CHECK (state IN ('WORKING', 'SUCCEEDED', 'DECLINED')),
    result             JSONB,
    PRIMARY KEY (tenant_id, actor_id, operation, idempotency_key),
    FOREIGN KEY (tenant_id, credit_account_id)
        REFERENCES credit_account (tenant_id, id),
    CHECK (
        (state = 'WORKING' AND result IS NULL)
        OR (state IN ('SUCCEEDED', 'DECLINED') AND result IS NOT NULL)
    )
);
```

Notable design decisions:

- Composite foreign keys including `tenant_id` prevent a reservation in tenant A from pointing to an account that only exists in tenant B.
- Foreign keys do not replace access control. Nor do they prove that the order and account share the same customer or currency; the service must verify these relationships inside the transaction.
- `UNIQUE (tenant_id, order_id)` models the rule that an order can have only one reservation within the lifecycle under consideration, even if the client changes the idempotency key or switches accounts. To support multiple attempts, model financing attempts and limit the number of active attempts.
- The `WORKING` state exists only inside the in-flight transaction. The service must transition it to a final result before commit. The constraint above does not by itself forbid committing a `WORKING` row.
- An account's `customer_id` and a reservation's original links must not be modified via generic CRUD endpoints. Restrict write paths and apply appropriate database permissions.

PostgreSQL supports `NOT NULL`, `CHECK`, `UNIQUE`, and foreign keys to enforce various data constraints. `CHECK` is not a tool for validating sums across other rows; reservation totals and aggregate balances require a consistent update protocol. [Source: PostgreSQL 18 — Constraints](https://www.postgresql.org/docs/18/ddl-constraints.html).

## 7. Safe reservation under concurrent requests

### 7.1. Why a simple transaction is not enough

Suppose 10 million VND remains available. Two requests both want to reserve 7 million:

| Time | Request 1 | Request 2 |
| --- | --- | --- |
| T1 | Reads available: 10 million | |
| T2 | | Reads available: 10 million |
| T3 | Concludes sufficient funds | Concludes sufficient funds |
| T4 | Writes reservation of 7 million | Writes reservation of 7 million |

If updated by addition without a guard condition, total reserved can reach 14 million. If both overwrite a precomputed value from stale data, the account might show only 7 million while two reservations totaling 14 million exist. These are two different failure modes.

With the strict `CHECK` constraints above, some invalid updates will be rejected by the database. However, the service must still handle contention and return appropriate business results rather than relying on constraint errors as normal control flow.

### 7.2. Locking the account and conditional updates

The illustrative flow locks the account using the query in section 5, verifies and locks the order, and then executes:

```sql
UPDATE credit_account
SET reserved_minor = reserved_minor + :amount_minor
WHERE tenant_id = :trusted_tenant_id
  AND id = :authorized_credit_account_id
  AND customer_id = :authorized_customer_id
  AND currency = :server_order_currency
  AND state = 'ACTIVE'
  AND :amount_minor > 0
  AND :amount_minor <= limit_minor - used_minor - reserved_minor
RETURNING reserved_minor, used_minor, limit_minor;
```

`amount_minor` has already been range-checked and obtained from the server-side order. Using subtraction in the comparison avoids adding the input amount to the total during the check and overflowing. The update must affect exactly one row for reservation creation to succeed.

`SELECT ... FOR UPDATE` holds a row lock until the transaction ends. When all flows follow the same protocol, they cannot simultaneously make decisions on the same account's balance as if each owned the entire remainder. [Source: PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

In PostgreSQL under `READ COMMITTED`, an `UPDATE` blocked by a concurrent update re-evaluates its condition against the updated version of the row. This mechanism suits conditional addition on **the same account row**; do not generalize it into an automatic guarantee for arbitrary multi-row aggregations. [Source: PostgreSQL 18 — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

Optimistic locking or another isolation level may be used, provided conflicts and retries are handled properly. A `@Transactional` annotation does not automatically verify ownership, choose the right rows to lock, or create idempotency rules.

### 7.3. Steps that must commit together

Within the same local transaction:

1. Verify and protect the stability of required permissions according to the revocation policy.
2. Lock the account and order in a consistent order, then verify shared ownership.
3. Claim or read the idempotency command record.
4. If it is a new command, check business conditions and increase `reserved_minor` via a conditional update.
5. Create `credit_reservation` and link the order to that reservation.
6. Save the command result, business audit, and outbox if event emission is needed.
7. Commit before returning success to the client.

If creating the reservation fails, the increase to `reserved_minor` must also roll back. If the client disconnects after commit, a retry must read back the saved result rather than increasing the reservation again.

Do not hold database locks while waiting on network calls to another service. If orders and credit limits reside in two databases, use a reservation protocol with stable identifiers and explicit confirm/cancel steps; do not assume a single service's transaction spans both.

## 8. Idempotency must be bound to business semantics

### 8.1. Which key identifies "the same request"?

An example scope choice:

```text
idempotency_scope = (tenant_id, actor_id, operation, idempotency_key)

canonical_request = (
    trusted_tenant_id,
    actor_id,
    authorized_customer_id,
    operation,
    order_id,
    requested_credit_account_id,
    expected_order_version
)

request_hash = SHA-256(canonical_encode(canonical_request))
```

The encoding must be deterministic, not ambiguous string concatenation or hashing JSON with arbitrary field ordering. Parameters selecting target resources must be included in the fingerprint; using the same key while changing the order or account must be rejected.

In the illustrative API, the amount is not a client input. The reserve command is bound to a specific order version; additionally store a snapshot of the amount and currency used by the backend. When replaying a command, compare the fingerprint of **the original request**, do not recompute it from the current balance or an order version that changed after success.

### 8.2. Duplicate command handling rules

| Scenario | Handling |
| --- | --- |
| Key not yet in scope | Create command and process once |
| Key exists, same fingerprint | Return stored result if the current caller still has permission to read it |
| Key exists, different fingerprint | Reject as conflict; do not run the new request |
| Two concurrent requests with same key | Use a unique constraint so only one transaction claims the command |
| Same order with a new key | The order-level uniqueness rule still prevents a second reservation |
| Another person guesses the key | Cannot access results outside actor/tenant scope and object permissions |

A command can be claimed using:

```sql
INSERT INTO credit_command (
    tenant_id, actor_id, operation, idempotency_key,
    credit_account_id, request_hash, state, result
) VALUES (
    :tenant_id, :actor_id, 'RESERVE', :key,
    :credit_account_id, :request_hash, 'WORKING', NULL
)
ON CONFLICT (tenant_id, actor_id, operation, idempotency_key)
DO NOTHING
RETURNING idempotency_key;
```

If no new row is returned, read the command within the exact scope using a subsequent statement, verify the fingerprint and permissions, and return the result. Under `READ COMMITTED` transactions and a model that commits only final outcomes, the duplicate command waits for the transaction holding the key to finish; if the earlier transaction rolls back, the new attempt can claim the command. `ON CONFLICT` relies on a unique constraint rather than an application-level "check existence then insert". [Source: PostgreSQL 18 — INSERT](https://www.postgresql.org/docs/18/sql-insert.html), [Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

If insufficient credit is a normal business outcome and you want retries with the same key to always return the old outcome, store `DECLINED` and commit. Throwing an exception that rolls back the entire transaction erases the declined outcome too; the system would then lack a guarantee to replay that outcome. Technical errors such as losing the database connection can roll back so retries are safe.

An idempotency key is neither an authorization token nor a per-order uniqueness rule. Scoping by actor in the example gives two actors two independent keys; uniqueness by order is still required to prevent two people from reserving against the same order.

Define key retention duration and behavior for expired retries. Cleaning up command records must not delete the business trail that prevents the same order from being financed twice.

## 9. Java service sketch

This is Java-style pseudocode, not a copy-pasteable runnable class. The illustrative repositories express locking and verification contracts; a real implementation must provide the corresponding SQL.

```java
record ReserveRequest(UUID creditAccountId, long expectedOrderVersion) {}

record TrustedContext(UUID tenantId, UUID actorId) {}

// The entire method body runs inside a single local transaction.
// ctx is constructed by the authentication layer, not deserialized from the request body.
ReserveResult reserve(TrustedContext ctx, UUID orderId,
                      String idempotencyKey, ReserveRequest request) {
    validateKeyLengthAndFormat(idempotencyKey);

    // In the corporate model, lock the grant that the revocation flow also locks.
    CustomerGrant grant = grants.lockActiveGrantForOrder(
        ctx.tenantId(), ctx.actorId(), orderId, "CREDIT_RESERVE");

    // Both lookups filter by tenant and the authorized principal.
    CreditAccount account = accounts.lockOwnedAccount(
        ctx.tenantId(), request.creditAccountId(), grant.customerId());
    Order order = orders.lockOwnedOrder(
        ctx.tenantId(), orderId, grant.customerId());

    String hash = canonicalRequestHash(
        ctx, grant.customerId(), "RESERVE", orderId,
        request.creditAccountId(), request.expectedOrderVersion());

    CommandClaim claim = commands.claimOrLoad(
        ctx, "RESERVE", idempotencyKey, account.id(), hash);
    if (!claim.isNew()) {
        requireSameRequestHash(claim.command(), hash);
        requireCanReadCommandResult(ctx, grant, claim.command());
        return claim.command().storedResult();
    }

    // The replay above does not require the order to revert to its pre-reserve state.
    // The following checks apply only to a newly executed command.
    requireExpectedVersion(order, request.expectedOrderVersion());
    requireOrderReadyForCredit(order);
    requireOrderAndAccountSameCurrency(order, account);
    requireNoPriorReservation(order);

    long amountMinor = order.payableMinor();
    requirePositiveSupportedAmount(amountMinor);

    if (!accounts.tryReserveOwnedAccount(
            ctx.tenantId(), account.id(), grant.customerId(),
            order.currency(), amountMinor)) {
        ReserveResult declined = ReserveResult.declined("CREDIT_UNAVAILABLE");
        commands.completeDeclined(claim, declined);
        audit.recordDecline(ctx, account, order, declined);
        return declined; // Business outcome is committed.
    }

    Reservation reservation = reservations.insertHeld(
        ctx.tenantId(), account.id(), order.id(), amountMinor,
        order.currency(), serverChosenExpiry());
    orders.linkReservation(order, reservation);

    ReserveResult result = ReserveResult.accepted(reservation.id());
    commands.completeSucceeded(claim, result);
    audit.recordReserve(ctx, grant, account, order, reservation);
    outbox.appendCreditReserved(ctx.tenantId(), reservation);
    return result; // Transaction layer commits before HTTP returns success.
}
```

`lockActiveGrantForOrder` must resolve the representation relationship from server-side data; it must not fabricate a grant by trusting a `customerId` from the request. All related processing flows must share the same lock-ordering convention, for example grant → account → order → reservation → command. For capture/release, you may read immutable links to identify the account first, but you must still lock and re-verify the original objects before writing.

Claiming the duplicate command record happens after permission checks but before conditions that hold only on first execution. Checking "order has no reservation yet" before replay could falsely reject retries after a successful commit.

If `require...` throws an error or an insert violates a unique constraint, the entire transaction must roll back, including the balance increase and the `WORKING` command. The outer layer only maps errors or retries after the failed transaction has ended; do not keep issuing writes inside a transaction already marked aborted by PostgreSQL.

## 10. Capture, release, and repayment must bind to the original objects

### 10.1. Do not let the client choose which account receives restored limit

An endpoint prone to abuse:

```http
POST /api/credit/release

{
  "reservationId": "HOLD-A",
  "creditAccountId": "LIMIT-B",
  "amount": 20000000
}
```

A safer design accepts only the reservation identifier and the command basis, for example:

```http
POST /api/credit-reservations/HOLD-A/release
Idempotency-Key: cancel-order-a

{
  "cancellationId": "CANCEL-A"
}
```

The backend verifies that `CANCEL-A` is a valid cancellation event for the exact order, taking the account and amount from the original reservation. A self-declared `reason` or limit ownership alone is not sufficient to allow releasing a reservation for an order currently in delivery.

### 10.2. State transitions must be conditional

After locking the account and reservation, the release statement can claim the state transition via:

```sql
UPDATE credit_reservation
SET state = 'RELEASED'
WHERE tenant_id = :trusted_tenant_id
  AND id = :authorized_reservation_id
  AND credit_account_id = :locked_original_account_id
  AND state = 'HELD'
RETURNING amount_minor, credit_account_id;
```

Only when exactly one row is updated may `reserved_minor` be reduced on the original account, conditional on sufficient reserved balance and requiring exactly one updated row as well. Both changes are in the same transaction. If the account update fails, roll back the reservation state transition as well; never commit a terminal state with an unchanged balance.

Capture and expire follow the same principle. Capture must check `expires_at` using server time at the agreed decision point, even if the expire job has not run yet. If capture and expire contend, the locking protocol and state condition must ensure only one effect is committed.

In this example, `SUSPENDED` blocks new reserves; it does not automatically block releasing a reservation or repaying debt. Policy for capturing an existing reservation should be explicitly stated, especially for fraud suspensions. Do not check only the account state while ignoring reservation permissions and state.

### 10.3. Payment events must not create extra availability on their own

For payment callbacks or debt collection jobs:

- Authenticate the event source; a valid signature alone does not prove the event pertains to the right debt.
- Map from a backend-created payment/settlement to the original debt and account.
- Verify settled payment status, currency, amount, and repayment allocation.
- Prevent the same event from being applied multiple times using a durable identifier scoped appropriately by origin and tenant.
- Record the accounting entry and balance update in a single transaction; do not decrease `U` merely because the client sends "paid".

If the received amount exceeds the unpaid debt, the surplus requires its own accounting rules. Never make `used_minor` negative to turn excess funds into a new credit limit.

## 11. Protecting limit changes and ownership transfers

Permission to raise a credit limit creates the ability to incur new obligations, so it must be separated from purchasing permissions. A workflow might be:

```text
DRAFT -> SUBMITTED -> APPROVED -> APPLIED
                  \-> REJECTED
```

A change request must bind to the account, owner, currency, old limit or expected version, new limit, and justification. The approval must bind to that exact data. If the target account or new limit changes after approval, the old decision must not be used to apply the modified content.

For instance, a corporate policy requires the requester and approver to be different people. This constraint must be enforced on the backend using actor identities; do not trust `requestedBy` or `approvedBy` fields from the client. The apply command accepts only approved and unapplied requests, while contending on the account with any in-flight reserves.

OWASP recommends enforcing transaction authorization server-side, protecting approved transaction data, and controlling step ordering. These principles support the limit-change workflow above. [Source: OWASP Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

Changing the owner of an account with an existing unpaid balance should not be `PATCH customerId`. You must determine who owns existing obligations, who approves, which reservations remain valid, and how audit records before/after relationships. A more controllable approach is to create a new account and execute an approved transfer flow while preserving the old account's history.

## 12. Logic-attack test scenarios

Prepare at least two tenants; within one tenant, have customers A and B. Each customer has its own orders and credit limits. Include a read-only actor, an actor authorized to buy for A, an actor authorized to buy for both A and B under explicit delegation, and an actor with credit administration permissions.

| Scenario | Observable result required |
| --- | --- |
| Actor A substitutes account with B's within the same tenant | Rejected; account, order, and reservation all remain unchanged |
| Actor A sends an account ID from another tenant | Access denied; does not leak balances or command outcomes of that tenant |
| Order A paired with account B when actor can use both | Rejected due to invalid order–owner relationship, unless product has an explicitly declared pool |
| Read-only actor calls reserve | No successful command or balance effect created |
| Injects `customerId`, `limitMinor`, `approvedBy`, `state` into DTO | Cannot alter protected data; illustrative endpoint rejects out-of-contract fields |
| Passes negative, huge, or wrong-scale amount through money input path | Rejected before update; does not increase availability or overflow |
| Order modified after quote | Old version cannot create a reservation at the new price or a client-modified price |
| Two reserves of 7 million when only 10 million remains | Exactly one reserve succeeds; total utilization does not exceed 10 million |
| Same key and same request sent concurrently | One reserve effect; same business outcome after commit |
| Same key but changes account, order, or expected version | Conflict; does not affect new resources |
| Same order with two different keys | At most one reservation under this lesson's model |
| Server commits then loses response | Retry with same key receives old result; balance does not change a second time |
| Failure after increasing balance, before inserting reservation | Transaction rolls back; no "orphan" reservation remains |
| Capture and release on the same reservation | Only one terminal state and one balance effect committed |
| Capture after expiration but before expire job runs | Cannot capture solely because state is still `HELD` |
| Repayment callback replayed multiple times | Total repaid increases only once for the same event |
| Grant revocation concurrent with reserve | Outcome respects the published decision point; not accepted on stale permission outside policy |
| Actor self-approves limit increase request | Rejected when segregation-of-duties policy requires two people |
| Target account changed after limit increase approval | Approval is not applied to the modified data |

Concurrency tests should use two real transactions or two real clients with a barrier so they contend at the exact point; sequential runs do not prove safety against race conditions. After all transactions finish, reconcile both responses and persisted data:

```text
account.reserved_minor = SUM(amount_minor of reservations currently HELD)

account.used_minor = unpaid balance per valid capture,
                    repayment, and adjustment entries of the account

every reservation links to the matching tenant, account, and order

no WORKING credit_command is committed in this synchronous model
```

Reconcile on a consistent snapshot or once the system is quiescent. Comparing queries taken at different instants during concurrent writes can trigger false alerts.

## 13. Auditing, monitoring, and reconciliation

A business event should log enough to answer: **who acted, on whose behalf, on which credit limit, through which original transaction, and why was it permitted?**

Useful fields include tenant, actor, owning customer, account, order, reservation, command, amount and currency, before/after state, permission type or policy version, approver if any, server timestamp, and correlation ID.

Do not log authentication tokens, sensitive payment details, or full payloads unnecessarily. Restrict log read permissions because limit identifiers and balances are also sensitive data.

Audits of committed changes should share the transaction or be placed into an outbox for reliable delivery. Diagnostic logs written before commit must not be treated as proof of business success. Outbox delivery can repeat, so consumers still need deduplication.

Signals worth monitoring:

- Repeated selections of accounts outside the actor's scope or mismatched order/account principals.
- Repeated fingerprint conflicts under the same idempotency key.
- Attempts to capture/release in a terminal state or after expiration.
- Discrepancies between summed reservations, the debt ledger, and aggregate balances.
- Committed `WORKING` commands, negative balances, or reservations lacking a valid business origin.

Reconciliation jobs help detect errors, but they do not replace preventing invalid writes at processing time. When a discrepancy is detected, isolate the risky flow, investigate the source, and remediate via audited accounting entries; never raise availability based on an unverified recomputed sum.

## 14. Design checklist

- [ ] The principal granted the credit limit is explicitly modeled, separate from actor and tenant.
- [ ] Each operation has object-level authorization; delegation grants are verified as active.
- [ ] Order, account, and reservation are bound to the matching principal, tenant, currency, and business version.
- [ ] The backend determines amounts and states; requests cannot alter ownership or limits via mass assignment.
- [ ] Availability checks and updates follow a concurrency-safe protocol.
- [ ] Reservation state transitions and balance effects commit or roll back together.
- [ ] Idempotency checks fingerprint and access scope; additionally enforced by business-transaction uniqueness.
- [ ] Retries of previously successful commands are not re-executed or rejected merely because state progressed.
- [ ] Release, capture, and repayment always bind to the original account and transaction.
- [ ] Limit changes require proper permissions and approval; apply does not use data altered after approval.
- [ ] Tests cover ID substitution, contention, replay, mid-transaction failures, and permission revocation.
- [ ] Auditing and reconciliation can explain every change to a credit limit.

A credit limit with sufficient funds may only be used when **the principal, permissions, original transaction, and state are all valid**. Those conditions must continue to hold at the point the system records the effect, even under retries, duplicate callbacks, or concurrent requests.
