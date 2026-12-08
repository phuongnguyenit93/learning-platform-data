# Unique business constraint

## 1. Uniqueness must be tied to business meaning

In the **Database Constraints** chapter of the business logic security module, a unique business constraint is a database constraint that prevents two records from representing the same thing that the business allows to exist only once within a defined scope.

Examples:

- A customer may receive only one benefit from a campaign within the same tenant.
- A refund request produces only one corresponding refund result.
- A user may hold only one slot-occupying membership in a program.
- A request version may have only one terminal decision under the chosen approval model.
- A partner may use a transaction reference code only once within that partner's namespace.

The key lies in **business identity**, not merely in the technical primary key. Two rows with different UUIDs can still represent granting the same benefit twice to the same customer.

```text
id=A, tenant=T, campaign=C, customer=U
id=B, tenant=T, campaign=C, customer=U
```

`PRIMARY KEY (id)` does not detect that the two rows above are semantically duplicated. If the rule is one benefit claim per customer per campaign, the constraint must be placed on:

```text
(tenant_id, campaign_id, customer_id)
```

This lesson explains how to choose that column set, bring the constraint into a transaction, and handle conflicts without bypassing authorization, overwriting old data, or creating duplicate external side effects.

## 2. Write the invariant and choose the business key

Before writing `UNIQUE`, state the rule as a testable sentence:

> Within a tenant, each customer has at most one benefit claim record for a campaign across the entire lifecycle of the record, even if the record has been cancelled under this example's policy.

From that, determine:

```text
Scope: tenant
Benefit type: campaign
Recipient: stable customer
Allowed record count: at most one
Lifecycle: do not re-grant merely by cancelling or hiding the old record
```

This is an illustrative policy. If the business allows re-granting after cancellation, the business key or lifecycle model must express that intentionally.

| Component | Question to answer |
| --- | --- |
| Tenant | Is uniqueness system-wide or per organization? |
| Business subject | Should it use customer, merchant, account, or the acting actor? |
| Resource or program | Does the rule apply per campaign, order, refund request, or benefit type? |
| Business window | Once per lifetime, once per period, or once per approved version? |
| State | All records or only records currently occupying a slot/right? |
| Representation | Which values are considered equal, including letter case or missing values? |

Some common mistakes:

- Adding `created_at` to the unique tuple, causing each creation to have a different timestamp and making every duplicate valid.
- Adding actor ID even though the actor only operates on behalf of the customer; changing staff members creates a new namespace.
- Adding API key ID, allowing credential rotation to reuse the same business reference code.
- Adding `rule_version` when the rule is truly once for the entire campaign; updating configuration unintentionally opens additional claims.
- Using a client-supplied date when policy defines the period according to the server's authoritative calendar.

Do not add columns just to make duplicate errors go away. Every column in the business key must have a clear business reason.

## 3. Why checking before INSERT is not enough

A common implementation that suffers from a race condition:

```text
If no record exists for (tenant, campaign, customer):
    create record
    grant benefit
```

Two requests can pass the check together:

| Step | Request A | Request B |
| --- | --- | --- |
| 1 | SELECT finds no record | |
| 2 | | SELECT finds no record |
| 3 | INSERT with ID A | |
| 4 | | INSERT with ID B |
| 5 | Grant benefit | Grant benefit |

Even when each request has its own transaction, the "does not exist yet" condition can still be true during both reads. An attacker can intentionally send many parallel requests to increase the chance of bypassing the check.

Checking in the application is still useful for returning early feedback, but it is not the sole barrier. A unique constraint creates an arbitration point at the database for requests sharing the same business key.

An in-memory lock within a single process is also insufficient when multiple instances, background jobs, or administrative tools write concurrently. The constraint must exist at the authoritative data store, covering the uniqueness scope the system actually guarantees.

## 4. Schema example: one benefit per customer and campaign

The SQL examples below use PostgreSQL. Conditional index syntax, conflict handling, and transaction behavior must be verified when porting to another database engine.

```sql
CREATE TABLE coupon_redemption (
    id                    uuid        PRIMARY KEY,
    tenant_id             uuid        NOT NULL,
    campaign_id           uuid        NOT NULL,
    customer_id           uuid        NOT NULL,
    order_id              uuid        NOT NULL,
    command_fingerprint   bytea       NOT NULL,
    discount_minor        bigint      NOT NULL,
    created_at            timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_redemption_once_per_customer
        UNIQUE (tenant_id, campaign_id, customer_id)
        NOT DEFERRABLE,
    CONSTRAINT ck_redemption_positive_discount
        CHECK (discount_minor > 0),
    CONSTRAINT ck_redemption_fingerprint_length
        CHECK (octet_length(command_fingerprint) = 32)
);
```

In this example:

- `id` is the technical identifier of the record.
- `(tenant_id, campaign_id, customer_id)` is the business key.
- `order_id` is data associated with the redemption, not a dimension allowing the benefit to be reused on another order.
- `command_fingerprint` binds the command content to distinguish a retry of the same intent from a different intent targeting the same business key; the example assumes a 32-byte SHA-256 digest.
- `discount_minor` is the value computed and accepted by the server under pricing rules, not a value arbitrarily decided by the client.

Relationships to campaign, customer, and order also require tenant-appropriate foreign keys; a later section illustrates this separately. This is not yet a complete e-commerce schema.

### 4.1. Choose the exact right number of columns

If changed to:

```text
UNIQUE (tenant_id, campaign_id, customer_id, order_id)
```

then a customer can use the benefit on multiple different orders. That is a different rule, not a "more complete" version of the original constraint.

If `tenant_id` is omitted, uniqueness may be enforced system-wide even though tenants have independent namespaces. That can cause false rejections or become a cross-tenant data probing channel.

If only `UNIQUE (id)` is used, the database cannot recognize business duplicates that have different UUIDs.

### 4.2. Do not use a hash as a dimension to evade uniqueness

The following constraint turns different payloads into different records:

```text
UNIQUE (tenant_id, campaign_id, customer_id, command_fingerprint)
```

A caller can change the order or command parameters to generate a new fingerprint and receive additional benefits. The fingerprint is comparison data, not a dimension that weakens the "once per customer" invariant.

When the business key fits into standard data types, prefer storing and constraining the meaningful components directly. Storing only a hash of the business key introduces encoding and hash-collision concerns that the application must explicitly handle.

## 5. Put the constraint in the same transaction as the side effect

A safe flow for side effects entirely within the database:

```text
1. Authenticate and determine the tenant and customer permitted for the operation.
2. Parse and validate the command, and verify authorization on the campaign and order.
3. Begin transaction.
4. Read or lock authoritative data needed to compute the benefit.
5. Attempt to create coupon_redemption with the protected business key.
6. If created, apply the discount and persist the result in the same transaction.
7. If not created, do not apply any additional discount; classify the existing record.
8. Commit before confirming that the state change is durable.
```

Example of claiming record creation:

```sql
INSERT INTO coupon_redemption (
    id, tenant_id, campaign_id, customer_id,
    order_id, command_fingerprint, discount_minor
) VALUES (
    :id, :tenantId, :campaignId, :customerId,
    :orderId, :commandFingerprint, :discountMinor
)
ON CONFLICT ON CONSTRAINT uq_redemption_once_per_customer
DO NOTHING
RETURNING id;
```

A returned row means the current transaction inserted the record. That does not yet mean the transaction has committed or the discount effect is complete.

No returned row means no additional benefit may be granted. The existing record must be read by the exact business key, authorization checked, and the result classified according to the contract.

In PostgreSQL, the operation may have to wait for a competing transaction on the same key to finish. If that other transaction rolls back, the waiting transaction may succeed in inserting. There is no need to guarantee that the request arriving first on the network always wins.

Under Read Committed, after the conflicting INSERT completes, use a subsequent SELECT to read the committed record when needed. Other isolation levels, timeouts, and cleanup mechanisms may require different handling; do not assume every way of combining INSERT and SELECT within a single snapshot will see the competing record.

### 5.1. Why must it be in the same transaction?

If the redemption is committed first and the discount is applied afterward, the process may crash in between, leaving a record that has claimed the right without any result. If the discount is applied first and the redemption is created in another transaction, two requests can both produce side effects before one encounters the duplicate error.

For internal data, placing the entitlement record, order update, and related results in the same transaction ensures they commit or roll back together.

If the business flow genuinely requires a long-lived reservation state, model it with an explicit state machine and recovery mechanism. Do not treat every incomplete record as safe to delete and re-run.

### 5.2. Unique does not replace concurrency control on the order

Two different campaigns can have two different business keys while modifying the same order. Uniqueness per campaign and customer does not prevent the total discount from exceeding the allowed limit.

The order needs conditional updates, locks, or appropriate transaction mechanisms to maintain invariants on total amount, status, and promotion stacking. These layers solve a different problem from benefit uniqueness.

## 6. Handle conflicts without hiding errors or overwriting data

### 6.1. A conflict is not always a valid retry

Suppose a record already exists for customer U and campaign C:

| New request | Interpretation |
| --- | --- |
| Same original command, same order, caller still authorized | May return the recorded result if the API has a replay contract |
| Switched to a different order while keeping customer and campaign | Another usage is blocked by the business constraint |
| Same customer ID but caller is not authorized to represent them | Authorization error; must not read or receive the old result |
| Different valid tenant | Independent business key under the example model |

Do not return a generic success for every conflict. The client may mistakenly believe the benefit was applied to the new order while the old record belongs to a different order.

An illustrative error for a caller authorized to access the scope:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "CAMPAIGN_BENEFIT_ALREADY_CLAIMED",
  "message": "This benefit has already been used within the allowed scope.",
  "requestId": "req-901"
}
```

This is an example contract choice. Do not include the order ID, another customer's data, or internal SQL messages in the error if the caller is not authorized to view them.

### 6.2. Do not overwrite the original record to eliminate conflicts

Dangerous pattern:

```sql
-- Wrong for a contract where the original record represents an immutable single use.
INSERT INTO coupon_redemption (...)
VALUES (...)
ON CONFLICT ON CONSTRAINT uq_redemption_once_per_customer
DO UPDATE SET order_id = EXCLUDED.order_id;
```

This operation can transfer an already-used benefit to another order and erase the original audit trail. If transferring a benefit is allowed, it must be a dedicated business command with authorization, a state machine, and handling of related side effects.

Similarly, do not delete the old record and re-insert merely because the client received a duplicate error.

### 6.3. Classify errors by specific codes and constraints

In PostgreSQL, SQLSTATE `23505` indicates a unique violation. However, a table can have multiple unique constraints, including the technical primary key.

The application should classify using SQLSTATE together with constraint metadata and operation context, rather than checking whether an error string contains the word "duplicate". A duplicate technical UUID error does not mean by default that "the customer has already used the benefit".

Foreign key, NOT NULL, or CHECK errors should not all be collapsed into the same business duplicate error. Do not return raw table names, sensitive values, or driver details to the client.

If a regular INSERT is used and hits a constraint error in PostgreSQL, the transaction can enter an aborted state until rolled back or rolled back to an appropriate savepoint. Do not catch the exception and continue running SELECT on an aborted transaction as if nothing happened.

Targeted `ON CONFLICT` on the expected constraint handles the normal contention path without masking all other errors. Using `DO NOTHING` without specifying a target can accidentally swallow a different conflict that the application needs to know about.

## 7. Tenants, foreign keys, and object-level authorization

### 7.1. Correctly scoped uniqueness does not prove data belongs to the right tenant

The constraint:

```text
UNIQUE (tenant_id, campaign_id, customer_id)
```

does not by itself prove that the campaign, customer, and order all belong to that tenant. If referenced IDs are not tenant-constrained, a row could combine objects from different tenants.

Example adding foreign keys, assuming parent tables have corresponding unique keys:

```sql
ALTER TABLE coupon_redemption
ADD CONSTRAINT fk_redemption_campaign
FOREIGN KEY (tenant_id, campaign_id)
REFERENCES coupon_campaign (tenant_id, id);

ALTER TABLE coupon_redemption
ADD CONSTRAINT fk_redemption_customer
FOREIGN KEY (tenant_id, customer_id)
REFERENCES customer_account (tenant_id, id);
```

Parent tables must have a matching primary key or unique constraint on the referenced column set. Just because `id` alone is a primary key does not mean every DBMS automatically accepts a foreign key referencing `(tenant_id, id)` without a corresponding key definition.

### 7.2. Right tenant still does not guarantee right customer for the order

Two customers in the same tenant can have two different orders. A foreign key solely on `(tenant_id, order_id)` does not enforce that the redemption's `customer_id` matches the order's customer.

If the model requires this and the order's customer column has appropriate stable semantics, the relationship can be expressed using a composite key:

```sql
ALTER TABLE purchase_order
ADD CONSTRAINT uq_order_tenant_id_customer
UNIQUE (tenant_id, id, customer_id);

ALTER TABLE coupon_redemption
ADD CONSTRAINT fk_redemption_order_customer
FOREIGN KEY (tenant_id, order_id, customer_id)
REFERENCES purchase_order (tenant_id, id, customer_id);
```

Behavior on ownership change or order transfer must be explicitly decided: do not let a relationship update inadvertently reassign benefit claim history. If the relationship is not expressed as shown, the application must still verify it and keep it consistent with an appropriate transaction mechanism.

### 7.3. Foreign keys do not replace authorization

A caller who knows a valid customer ID could try to create a redemption for someone else to consume their claim. Every foreign key and unique constraint can be satisfied while the action remains unauthorized.

The server must verify that the caller is authorized to act on behalf of the customer and to use the corresponding order and campaign. Tenant and business subject must not be taken verbatim from the request body and treated as authorized.

## 8. NULLs, normalization, and comparison rules

### 8.1. Columns in a business key usually require NOT NULL

In PostgreSQL, UNIQUE allows multiple NULL values by default. A composite unique tuple containing a NULL component may not provide the guarantee the application assumes it has.

Weak schema example:

```sql
CREATE TABLE external_reference (
    id                uuid PRIMARY KEY,
    tenant_id         uuid,
    partner_id        uuid,
    partner_reference varchar(100),
    UNIQUE (tenant_id, partner_id, partner_reference)
);
```

If `partner_reference` is required for an accepted transaction, leaving it nullable can open the door to creating multiple indistinguishable records.

Define the semantics:

- If a component is required to establish identity, use NOT NULL and validate values.
- If the reference is genuinely optional, specify explicitly when uniqueness applies.
- If missing values must also conflict with one another, use a database mechanism that supports those semantics or change the data model; do not assume defaults are identical across all DBMSs.

Do not blindly replace NULL with an empty string or a dummy ID without analyzing collisions with valid values. NOT NULL also does not eliminate empty strings or whitespace-only strings.

### 8.2. Semantically identical business values must be represented consistently

For example, a campaign code allows only ASCII uppercase letters, digits, `_`, and `-`. A canonical form can be stored with an explicit condition:

```sql
CREATE TABLE campaign_code_registry (
    tenant_id      uuid NOT NULL,
    campaign_code  varchar(50) COLLATE "C" NOT NULL,
    CONSTRAINT ck_campaign_code_format
        CHECK (campaign_code ~ '^[A-Z0-9_-]+$'),
    CONSTRAINT uq_campaign_code_per_tenant
        UNIQUE (tenant_id, campaign_code)
);
```

This example rejects non-conforming forms at the database. If the application allows clients to enter lowercase and normalizes before saving, the conversion rules must be deterministic and consistent across all write paths.

For Unicode data, partner-supplied codes, or case-sensitive identifiers, do not mechanically apply lowercasing and trimming. Collation, Unicode normalization, and whitespace rules can alter equality semantics.

A unique constraint only checks according to the configured representation and comparison rules. It does not automatically know whether two accounts belong to the same real-world person or whether two strings carry the same business meaning.

## 9. State-based uniqueness and data lifecycle

### 9.1. When only one slot-occupying record is permitted

A membership can have many historical records, yet only one record occupying a slot. Suppose the slot-occupying states are:

```text
PENDING, ACTIVE, CANCEL_PENDING, UNKNOWN
```

`UNKNOWN` still occupies the slot because the system does not yet know whether the prior side effect completed. `CANCEL_PENDING` has not yet released the slot until cancellation is confirmed per business rules.

PostgreSQL example:

```sql
CREATE UNIQUE INDEX uq_membership_occupied_slot
ON membership (tenant_id, program_id, customer_id)
WHERE state IN ('PENDING', 'ACTIVE', 'CANCEL_PENDING', 'UNKNOWN');
```

This is a partial unique index, not a table-wide UNIQUE constraint syntax. When handling INSERT or UPDATE, the application must use conflict detection compatible with the index type and database syntax.

If only `ACTIVE` is included in the predicate, two `PENDING` records can be created concurrently and both start granting external entitlements. A subsequent UPDATE hitting a unique error may be too late to prevent duplicate side effects.

All state updates must follow the state machine, authorization, and actual outcome. A caller must not be allowed to transition an old record out of the predicate to open a new slot.

### 9.2. Do not mechanically add an active flag to unique

```text
UNIQUE (tenant_id, program_id, customer_id, active)
```

This structure typically allows only one `active=true` row and one `active=false` row for the same key tuple, rather than one active row and many historical rows. It can also behave unexpectedly if the flag is left NULL.

A partial unique index or separating the current-state table from the history table usually expresses this more clearly, depending on the model.

### 9.3. Time and soft delete require dedicated policies

A partial index should not be designed as if a predicate using `now()` will automatically re-evaluate every row as time passes. In PostgreSQL, expressions used in an index predicate must also satisfy immutability requirements. Use properly maintained state or another suitable temporal model.

If the rule is "no two overlapping validity intervals", uniqueness on the start or end timestamp is usually insufficient. Exclusion constraints, locks, or transaction isolation aligned with the predicate and target database may be required.

With soft delete, a unique index applying only when `deleted_at IS NULL` allows the business key to be recreated after soft deletion. Whether that is right or wrong depends on the re-grant policy, not merely convenience for an admin UI.

### 9.4. Deleting records can delete the anti-duplication barrier

If a coupon may be used only once per campaign, deleting redemptions for data cleanup can allow the same business key to be claimed again. Appropriate retention or a minimal marker is needed to preserve the invariant after display data is purged.

Do not treat deleting audit records, archiving, or moving tables as purely operational tasks if doing so removes the constraint scope. Determine which source remains authoritative for recognizing already-used benefits.

## 10. Distinguish business uniqueness from idempotency

The two layers often work together but do not replace each other:

| Layer | What does it protect? | What if the caller changes the request key? |
| --- | --- | --- |
| Idempotency | Identifies retries of the same intent by scope and key | A new key can look like a new intent to this layer |
| Unique business constraint | Prevents two records with the same business identity from existing within the defined scope | Still blocks even if the caller uses a new key |

Example:

```text
K1 + claim campaign C benefit for customer U -> succeeds
K1 + same command -> replayed per idempotency contract
K2 + claim benefit C for U again -> blocked by business unique
K1 + changed to a different command -> idempotency mismatch if in the same scope
```

The business key should not be taken directly from a random value that an attacker can change if the rule actually binds to the customer and campaign.

Similarly, `UNIQUE (tenant_id, refund_request_id)` only guarantees one record per refund request. If a caller can create multiple valid distinct refund requests, the system must still uphold invariants on total refunded and reserved amounts.

A partner-issued reference code can be a valid business key if the contract genuinely requires the partner not to reuse codes in that namespace. The constraint must bind the stable partner identity, not just a current credential.

## 11. Invariants that UNIQUE cannot protect on its own

| Rule | Why is UNIQUE not enough? | Additional mechanisms that may be needed |
| --- | --- | --- |
| Total discount does not exceed order total | Multiple valid redemptions can have different keys | Conditional updates, locks, or suitable transactions |
| Total refund does not exceed captured amount | Distinct refund requests are each unique | Ledger, reservations, and aggregate invariants |
| Creator does not self-approve | Record can still be unique with the wrong actor | Authorization and segregation-of-duties checks |
| Status does not regress | The same record can be updated improperly | State machine, version, and transition conditions |
| Data belongs to the right tenant | Unique tuple does not verify object relationships | Composite foreign keys and object-level authorization |
| Two reservation intervals do not overlap | Two intervals with different start points can still overlap | Interval-overlap prevention or proper coordination |
| An external side effect occurs only once | The database cannot roll back an external service | Outbox, receiver-side idempotency, and reconciliation |

Check constraints and foreign keys should be added wherever rules can be expressed. Transactions and isolation must encompass the decision-making read-write steps. Do not pick one constraint and assume every logic-abuse path is solved.

## 12. Multiple services, shards, and external side effects

### 12.1. Local uniqueness is not necessarily system-wide uniqueness

If two shards both have `UNIQUE (tenant_id, campaign_id, customer_id)` but the same business key can be written to both shards, each shard can accept one row.

Routing must direct the same business identity to the same authoritative place, or a distributed uniqueness mechanism meeting requirements must be used. Do not add shard ID or region ID to the business key merely so replicas stop conflicting if the business still requires once system-wide.

Asynchronous synchronization followed by picking a winning record does not undo two benefits that were already granted. Later record convergence is different from preventing duplicate side effects upfront.

### 12.2. Uniqueness must cover all permitted write paths

A database constraint can block APIs, batches, and background jobs if they all write to the same protected table. However, it can still be bypassed in business terms when:

- Another service stores an equivalent record in a separate table without a shared barrier.
- A job produces side effects before writing to the table with the unique constraint.
- An admin tool deletes the identifying record and re-grants it.
- A privileged account alters or drops the constraint outside change-control processes.
- The system archives data elsewhere while continuing to accept new writes without checking historical traces.

The application account's privileges should not include altering schema if the application does not need that duty. However, technical privilege restrictions also do not replace business workflows for privileged data corrections.

### 12.3. Record intent and outbox before external side effects

A dangerous pattern is calling the benefit issuer or payment provider first, then inserting the record with the unique constraint. Two requests can both trigger the side effect; only afterward does one discover it is a duplicate.

One design approach:

```text
Internal transaction:
    claim business identity via constraint
    validate and record business state
    write command to outbox with a stable intent
    commit

Worker:
    deliver command (may be retried)
    use idempotency or business identifier at the side-effect target
    record outcome and reconcile when indeterminate
```

An outbox does not guarantee exactly-once delivery. Uniqueness on the internal record is also insufficient if each worker retry creates a new side effect downstream. Preserve the intent identifier and understand the receiver's deduplication namespace.

## 13. Adding constraints to existing data

For a legacy table without constraints, do not simply add UNIQUE and wait for the database to decide which record is right.

A query to inspect duplicates by business key:

```sql
SELECT tenant_id, campaign_id, customer_id, COUNT(*) AS duplicate_count
FROM coupon_redemption
GROUP BY tenant_id, campaign_id, customer_id
HAVING COUNT(*) > 1;
```

Also inspect NULLs, malformed values, normalization rules, and tenant relationships. Do not look only for identical strings if the business defines equality under a different canonical form.

The change process should establish:

1. The final agreed-upon invariant and business key.
2. Which write paths can continue creating duplicate data while legacy data is being remediated.
3. What business effects each duplicate group has caused: benefits granted, money transferred, invoices issued.
4. How to reconcile, merge, or compensate according to business rules while preserving an appropriate audit trail.
5. How to introduce the constraint or unique index without leaving a window for new duplicate writes and in line with the database's migration capabilities.
6. How to verify the constraint is active and the application handles conflicts properly.

Do not arbitrarily delete a duplicate row just because it has a later creation timestamp. Deleting a record does not revoke external side effects and can break foreign keys or audit history.

Online/concurrent index creation or promoting an index to a constraint has DBMS-specific conditions. Prepare a plan tailored to the actual database, lock behavior, and failure state during migration. The steps in this article are design guidance, not commands to run migrations on a live production system.

## 14. Business uniqueness test matrix

Primary policy assumption: each customer has at most one redemption per campaign within a tenant, with no re-grant on soft delete.

| Test case | Expected result |
| --- | --- |
| Two sequential requests with the same business key | No second record or side effect is created |
| Multiple concurrent requests over separate connections | At most one transaction creates the corresponding record |
| Same business key but different record UUIDs | Still blocked by business unique |
| Same business key but different idempotency keys | Once-only invariant still holds |
| Same customer and campaign, different order | Benefit is not granted on the new order against policy |
| Same technical UUID but different business keys | Classified accurately as primary key error, not misrepresented as benefit already used |
| Same command resent after lost response | Replay or conflict per contract; no extra discount created |
| Different valid customer in the same campaign | Can claim independently if rules permit |
| Same identifier values in another valid tenant | No conflict outside the chosen scope |
| Caller uses someone else's customer or order | Authorization denied; victim's claim slot is not consumed |
| Combining campaign, customer, order from different tenants | Blocked by authorization checks and appropriate relational constraints |
| Business key component missing or NULL | Does not slip past invariant due to unintended nullability |
| Non-canonical code, different case, or extra whitespace | Behavior matches representation contract; no unintended dual identities |
| Winning transaction claims record then rolls back during apply step | No half-committed internal side effects or claim left behind |
| Remaining waiting request when prior transaction rolls back | May proceed per database semantics while producing only a valid outcome |
| Conflict occurs and application attempts to read old record | Uses a valid transaction or proper rollback/savepoint path |
| Two valid campaigns both applied to one order | Total discount and state machine remain valid even though individual uniqueness holds |
| Creating two PENDING memberships concurrently | Partial unique on slot-occupying states blocks properly |
| Record in UNKNOWN or CANCEL_PENDING | No new slot opened before a certain outcome per policy |
| Multiple historical records no longer occupying slots | Allowed if the state model specifies so |
| Soft-delete redemption then try to use again | Not accidentally re-granted under once-per-campaign policy |
| Same business key sent to two shards or regions | Shared authoritative point prevents two side effects if system-wide guarantee is promised |
| Worker redelivers the same downstream command | No extra external side effect created |
| Purge or archive old records then try to claim again | Invariant preserved per designed retention and marker |

To test contention, use independent connections and a synchronization barrier so transactions reach the INSERT step together. Sending multiple requests sequentially does not prove the system withstands race conditions.

Observe committed record counts, discount applications, downstream commands, and final resource state. A unique violation appearing in logs does not prove a duplicate side effect did not happen beforehand.

## 15. Operational observability and takeaways

Signals worth monitoring:

- Conflict counts by business constraint and operation type.
- Ratio of retries of the same command versus conflicts from different commands on the same business key.
- Spikes in conflicts after client changes, imports, or new deployments.
- Wait times when multiple transactions contend for the same identity.
- Unexpected constraint errors, mismanaged aborted transactions, and external side-effect reconciliations.
- Schema, data lifecycle, or routing changes that could break uniqueness scope.

Do not use individual customer, order, or business keys as unbounded metric labels. Logs should use minimal internal references with appropriate access controls; avoid writing payloads or database messages containing sensitive data to unauthorized channels.

Before finalizing a unique business constraint, verify you can answer:

```text
What is allowed to exist only once?
Which tenant, subject, resource, and lifecycle scopes apply?
Which columns truly form the business identity?
Do NULLs and comparison rules leave any gaps?
Do all write paths pass through the same barrier?
Is a conflict a retry of an old command or a rejected new intent?
Are the record and internal side effects in the same transaction?
How are external side effects, deletions, and sharding protected?
```

Core principle: **a unique technical identifier does not mean a business behavior occurs only once**. Constrain the true business identity in the database, keep transactions consistent, and enforce authorization alongside remaining invariants so duplicate operations are blocked at the authoritative source—even when callers rotate request keys or intentionally induce contention.
