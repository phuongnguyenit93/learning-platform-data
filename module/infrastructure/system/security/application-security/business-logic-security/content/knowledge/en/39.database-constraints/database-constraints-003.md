# Foreign key ownership: constraining relationships to the right tenant and owner

## 1. Why can a foreign key still allow mismatched data?

An ordering system lets users pick a shipping address via `shipping_address_id`. The backend checks that the address exists, then saves the order. The database also has a foreign key from orders to addresses.

An attacker replaces their own address ID with someone else's address ID. If the foreign key only references `addresses(id)`, the database still accepts it: that address genuinely exists. However, the order now uses data that does not belong to the customer placing the order.

This is a business logic flaw: **object existence does not prove a valid ownership relationship**. Unpredictable IDs, UUIDs, or input type checks cannot solve this requirement.

In this lesson, *foreign key ownership* refers to using foreign keys—often composite foreign keys—to force related records to share the right tenant scope or owning entity. It is an integrity defense layer for the business logic security module, complementing object-level authorization checks in the backend.

After this lesson, you should be able to:

- Translate "child record must belong to the right owner" into an invariant verifiable in the database.
- Design composite foreign keys to prevent cross-tenant and cross-customer references.
- Distinguish ownership relationships in data from the permissions of the caller sending a request.
- Identify the impact of transactions, ownership changes, `NULL` values, and deletions on the invariant.
- Construct test scenarios for ID tampering, ownership transfer, and concurrent updates.

## 2. Separate three security questions

Consider an order having `tenant_id`, `customer_id`, and `shipping_address_id`. Three independent questions must be answered:

| Question | Example condition | Primary enforcement layer |
|---|---|---|
| Does the object exist? | The referenced address exists | Foreign key |
| Are the objects validly related? | The address belongs to the right customer in the same tenant as the order | Composite foreign key and related constraints |
| Is the caller allowed to perform the action? | The current user may create an order for this customer | Authentication, object-level authorization, backend business rules |

A foreign key typically does not know the HTTP caller's identity. A SQL statement executed under a service account can create a valid data relationship that still violates the end user's permissions.

Therefore, never reason:

> "Foreign keys already protect ownership, so authorization checks aren't needed."

The correct understanding is:

> The backend verifies the caller is authorized to perform the action; the database ensures persisted records do not violate modeled ownership relationships.

Even when row-level security is used, permission policies, connection accounts, bypass privileges, and constraints must still be designed and tested separately. A composite foreign key does not by itself create an access control policy.

## 3. Write business invariants before writing DDL

Suppose the system has the following model:

- A tenant is an organization's data space.
- A member is identified by the pair `(tenant_id, user_id)`.
- Each customer belongs to a tenant and has an `owner_user_id` who is a member of that tenant.
- Each address belongs to exactly one customer within one tenant.
- Each order belongs to a customer and must use an address belonging to that same customer.

This is a simplified model for illustration. An enterprise system may use groups, roles, or permission tables instead of a single `owner_user_id`; authorization checks must change accordingly.

For order `o`, customer `c`, and address `a`, the invariants to preserve are:

```text
I1. There exists c such that:
    c.tenant_id = o.tenant_id
    c.id        = o.customer_id

I2. There exists a such that:
    a.tenant_id   = o.tenant_id
    a.customer_id = o.customer_id
    a.id          = o.shipping_address_id
```

In this example, order creation policy also requires:

```text
P1. actor has permission to operate in the selected tenant.
P2. c.owner_user_id = actor.user_id.
```

`I1` and `I2` are relationships between data. `P1` and `P2` are authorization conditions on the action. Foreign keys can protect the first two invariants, but do not prove the latter two conditions.

### Why are two independent foreign keys not enough?

The following design only guarantees the customer and address exist:

```sql
-- Illustrative design still missing ownership constraints.
FOREIGN KEY (customer_id) REFERENCES customers(id),
FOREIGN KEY (shipping_address_id) REFERENCES customer_addresses(id)
```

Even when adding the same-tenant condition, checking `(tenant_id, customer_id)` and `(tenant_id, shipping_address_id)` independently only proves both objects share the same tenant. The address could still belong to a different customer within the same organization.

To protect `I2`, **tenant, customer, and address must all be bound within the same referential relationship**.

## 4. Designing composite foreign keys

The DDL below uses PostgreSQL syntax. `uuid` IDs are generated by the application or an ID service; the example does not require a UUID generation extension. When using another DBMS, verify syntax and constraint support for that engine.

```sql
CREATE TABLE tenants (
    id uuid PRIMARY KEY,
    name text NOT NULL
);

CREATE TABLE tenant_users (
    tenant_id uuid NOT NULL,
    user_id uuid NOT NULL,

    PRIMARY KEY (tenant_id, user_id),

    CONSTRAINT fk_tenant_users_tenant
        FOREIGN KEY (tenant_id)
        REFERENCES tenants (id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);

CREATE TABLE customers (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    owner_user_id uuid NOT NULL,
    name text NOT NULL,

    PRIMARY KEY (tenant_id, id),

    CONSTRAINT fk_customers_owner
        FOREIGN KEY (tenant_id, owner_user_id)
        REFERENCES tenant_users (tenant_id, user_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);

CREATE TABLE customer_addresses (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    customer_id uuid NOT NULL,
    address_text text NOT NULL,

    PRIMARY KEY (tenant_id, id),

    CONSTRAINT uq_addresses_customer_identity
        UNIQUE (tenant_id, customer_id, id),

    CONSTRAINT fk_addresses_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);

CREATE TABLE orders (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    customer_id uuid NOT NULL,
    shipping_address_id uuid NOT NULL,

    PRIMARY KEY (tenant_id, id),

    CONSTRAINT fk_orders_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,

    CONSTRAINT fk_orders_shipping_address
        FOREIGN KEY (tenant_id, customer_id, shipping_address_id)
        REFERENCES customer_addresses (tenant_id, customer_id, id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);

CREATE INDEX ix_customers_owner
    ON customers (tenant_id, owner_user_id);

CREATE INDEX ix_orders_shipping_address
    ON orders (tenant_id, customer_id, shipping_address_id);
```

### 4.1. What is each component protecting?

`PRIMARY KEY (tenant_id, id)` identifies the record within a tenant. Queries must use both components; `id` alone is not designed to be globally unique in this example.

`fk_customers_owner` ensures the customer's owner is a member who has a record in the same tenant. This constraint does not check whether the member is still active or allowed to create orders; that policy must be checked separately.

`fk_addresses_customer` ensures the address belongs to a valid customer in the corresponding tenant.

`fk_orders_customer` directly expresses the order's customer invariant. In the current schema, while address is required and the constraint chain is complete, this relationship could also be inferred through the address. Keeping the separate foreign key ensures the rule remains protected if address later becomes optional.

`fk_orders_shipping_address` forces all three values on the order to match the **same address row**. This is the constraint that blocks attaching another customer's address.

`UNIQUE (tenant_id, customer_id, id)` provides a valid reference target for the three-column foreign key. Even though primary key `(tenant_id, id)` already makes each address row unique, this PostgreSQL design explicitly declares the referenced column set with a `UNIQUE` constraint. Do not assume every DBMS automatically infers every superset of a smaller key.

All required ownership columns have `NOT NULL`. Without this, `NULL` semantics in composite foreign keys could prevent the referential check from running as intended.

### 4.2. If the system uses globally unique IDs

It is not mandatory to change every primary key to a composite key. You can keep `PRIMARY KEY (id)` while declaring additional unique keys such as `UNIQUE (tenant_id, id)` or `UNIQUE (tenant_id, customer_id, id)` as reference targets.

What matters is that the foreign key carries sufficient ownership context. Globally unique UUIDs identify records; UUIDs do not by themselves prove a record belongs to the right tenant or customer.

### 4.3. Indexes and column order

PostgreSQL creates indexes for `PRIMARY KEY` and `UNIQUE`, but does not automatically create indexes on every referencing side of a foreign key. Indexes on child tables avoid full-table scans when searching related records during parent updates or deletes.

In this example:

- `ix_orders_shipping_address` has prefix `(tenant_id, customer_id)`, so it also supports looking up orders by customer.
- The index for `uq_addresses_customer_identity` has prefix `(tenant_id, customer_id)`, supporting looking up addresses by customer.
- `ix_customers_owner` supports looking up customers belonging to a member.

Choose indexes based on actual queries and workload. Missing child-side indexes do not invalidate foreign keys, but they can prolong writes, deletes, and lock holds, affecting system availability.

## 5. Observe what is blocked and what still needs the backend

Suppose the following data exists; symbols in the table are short labels for UUIDs:

| Tenant | Customer | Owner | Address |
|---|---|---|---|
| T1 | C1 | U1 | A1 |
| T1 | C2 | U2 | A2 |
| T2 | C3 | U3 | A3 |

When creating an order, combinations yield:

| Order data | Result at constraint layer | Explanation |
|---|---|---|
| T1, C1, A1 | Valid | Address belongs to the right customer in T1 |
| T1, C1, A2 | Rejected | A2 belongs to C2, not C1 |
| T1, C1, A3 | Rejected | No address A3 belongs to C1 in T1 |
| T1, C3, A3 | Rejected | No customer C3 in T1 per sample data |
| T1, C2, A2, but caller is U1 | May pass constraints | Backend must reject because U1 does not own C2 per example policy |

The last row is easy to overlook: an attacker can swap multiple IDs simultaneously to construct a completely valid reference tuple that belongs to someone else.

Foreign keys also do not protect read queries. Fetching an address solely by `id`, or returning all orders in a tenant without filtering object-level permissions, can still leak data even when every stored row is valid.

## 6. Combining constraints with authorization-checked flows

### 6.1. Distinguish request data from verified context

An order creation payload may contain `customer_id` and `shipping_address_id` to select objects. These values are always untrusted inputs requiring authorization checks.

`actor.user_id` must come from authentication. The target tenant must be verified by the backend as accessible to the user. If the client passes a tenant in a URL or header, that value is only a tenant selection until verified.

Do not auto-bind an entire JSON payload onto an entity and let clients write `tenant_id`, `owner_user_id`, `customer_id`, and other control fields without explicit per-field rules. Foreign keys can block mismatched ID tuples; they will still accept a matching tuple that violates the caller's permissions.

### 6.2. Creating an order in a transaction

The flow below uses named parameters for illustration. With JDBC, use `PreparedStatement` and bind parameters; never concatenate SQL strings from client data.

```sql
BEGIN;

SELECT id
FROM customers
WHERE tenant_id = :verified_tenant_id
  AND id = :requested_customer_id
  AND owner_user_id = :authenticated_user_id
FOR UPDATE;

-- The backend must check whether an authorized customer row was returned.
-- If no row: ROLLBACK and stop; do not run the INSERT below.

INSERT INTO orders (
    tenant_id,
    id,
    customer_id,
    shipping_address_id
) VALUES (
    :verified_tenant_id,
    :server_generated_order_id,
    :requested_customer_id,
    :requested_address_id
);

COMMIT;
```

Stopping after `SELECT` is the application's responsibility; a sequential SQL script will not halt merely because `SELECT` returns zero rows.

This flow serves three distinct responsibilities:

1. Filter customer by tenant and user to verify permission to create the order.
2. Lock the customer row in the transaction so changes to `owner_user_id` on that row must wait.
3. Use the foreign key to guarantee the address belongs to the customer when inserting the order.

`FOR UPDATE` only addresses concurrency involving the locked row. If authorization also depends on membership status, permission tables, or groups, define how changes to those records synchronize. Locking the customer row does not automatically lock every other authorization source.

The example also does not handle duplicate submissions. Generating a new UUID on each retry can create multiple valid orders. If the business requires one action to create only one order, idempotency mechanisms and an appropriate unique constraint are needed beyond these foreign keys.

### 6.3. Updating an order's address also requires authorization checks

An update endpoint must not simply run `UPDATE orders SET ... WHERE id = ...`. It must verify the caller is allowed to edit that specific order, and apply status conditions if the order has passed the editable stage.

Example statement with ownership conditions under the current owner model:

```sql
UPDATE orders AS o
SET shipping_address_id = :requested_address_id
FROM customers AS c
WHERE o.tenant_id = :verified_tenant_id
  AND o.id = :requested_order_id
  AND c.tenant_id = o.tenant_id
  AND c.id = o.customer_id
  AND c.owner_user_id = :authenticated_user_id;
```

The backend must inspect the updated row count. Zero matching rows must not return a success message. `fk_orders_shipping_address` continues to verify that the new address belongs to the order's customer.

This statement illustrates embedding authorization conditions in the write operation; it does not model a state machine because the sample schema has no status column. In a real system, conditions like "only edit while order is in draft" must also be checked consistently in the transaction or conditional write.

If policy requires strict synchronization with ownership transfers, use an agreed locking protocol or concurrency control mechanism, as in the order creation flow above. Merely adding an owner condition to one statement does not resolve all races with concurrent permission changes in other transactions.

## 7. Transactions and concurrent ownership changes

### 7.1. Check-then-write bugs

Consider an implementation that only checks address ownership via a query, without a composite foreign key:

```text
Transaction A: reads A1 and sees A1 belongs to C1.
Transaction B: reassigns A1 to C2 and commits.
Transaction A: creates an order for C1 with A1 and commits.
```

The result can be an order for C1 referencing an address that now belongs to C2. The check query was accurate at read time but insufficient to protect write time.

Once the composite foreign key is active, the database checks the referential relationship and coordinates with concurrent operations. With a schema using `RESTRICT`, both changes cannot commit successfully if the resulting state violates the constraint. Depending on ordering and held locks, one operation may wait or fail.

Do not describe the behavior as "the bad request always fails immediately": check timing, locks, and commit order affect observed outcomes. The invariant to achieve is that an invalid relationship state cannot be persisted.

### 7.2. FKs do not freeze all authorization facts

Changing `customers.owner_user_id` does not alter the columns `(tenant_id, id)` referenced by `orders`. Hence, the foreign key from orders to customers does not prevent changing the owner while another request is checking permissions.

Decide explicitly:

- At what point in the action is authorization evaluated?
- After an ownership transfer, may the previous owner still complete an already-started request?
- Do historical orders follow the current customer owner, or must creator, approver, and owner at creation time be recorded?

If authorization follows the current owner, permission-checking transactions and ownership-transfer transactions must coordinate on the appropriate rows. If historical evidence is needed, store fields like `created_by` or audit records under a dedicated policy; do not infer the order creator from the customer's current owner.

### 7.3. Why not default to cascade?

`ON UPDATE CASCADE` can automatically change child data along with referenced keys. For ownership relationships, this could turn an owner or tenant change into a cascade of unintended business data mutations.

`ON DELETE CASCADE` can delete orders when deleting a customer or address if chained that way. Order, payment, and approval data usually require dedicated retention workflows.

The sample schema uses `RESTRICT` to require handling references before modifying keys or deleting parent rows. That is a choice for this example, not a universal rule that every relationship must use `RESTRICT`. A purely technical child table with no independent historical meaning may suit cascading after business review.

## 8. Edge cases requiring explicit design

### 8.1. Optional addresses and `NULL`

In PostgreSQL, composite foreign keys default to `MATCH SIMPLE`: if at least one referencing column is `NULL`, the row is not required to match a parent row for that foreign key.

In the initial schema, all columns are `NOT NULL`, leaving no such gap. If the business allows draft orders without a chosen address, only `shipping_address_id` may allow `NULL`, while `tenant_id` and `customer_id` remain required.

In that case:

- The separate customer foreign key still ensures the order belongs to a valid customer.
- Whenever address is non-`NULL`, the three-column foreign key still ensures the address belongs to that customer.
- The rule "confirmed orders must have an address" requires an additional constraint tied to status or fulfillment type.

Do not mechanically apply `MATCH FULL` to `(tenant_id, customer_id, shipping_address_id)` in this design. `MATCH FULL` requires all columns to be `NULL` or all non-`NULL`; an order with a tenant and customer but no address yet would be rejected.

### 8.2. Soft deletes, account locks, and expired permissions

An address with `deleted_at` set still exists physically, so a foreign key can still reference it. Similarly, the presence of a `tenant_users` row does not prove the member is still active.

The backend must verify "eligible for use at creation or modification time". If requiring references only to active resources is a mandatory invariant, additional modeling or transaction coordination is needed; a plain existence foreign key does not express arbitrary `deleted_at` filter predicates.

Also distinguish: allowing historical orders to keep referencing a retired address may be correct behavior, whereas creating a new order with that address is wrong.

### 8.3. Historical data and shipping addresses

Foreign keys protect relationships, not address content stability. Editing `address_text` can cause older orders to display the new information when joined.

If the address at order placement must be preserved, store a snapshot or reference an immutable address version. That decision is independent of whether the address belongs to the right customer.

### 8.4. Changing tenant or owning entity

Simultaneously updating `tenant_id`, `customer_id`, and `shipping_address_id` can yield a valid reference tuple at a new destination. The foreign key will accept it if all referential conditions are met.

Therefore, foreign keys do not stop someone with broad SQL write privileges from moving data to another tenant. Scope-identifying columns should generally be treated as immutable in normal APIs; migrations across tenants must go through dedicated flows with authorization and auditing.

Likewise, a foreign key does not forbid turning a draft order into an approved order if the status value remains valid. State transition invariants and approval permissions must be protected separately.

### 8.5. Polymorphic ownership and data outside the database

A design with `owner_type` plus `owner_id`, where the ID can point to multiple different tables, is not fully protected by a standard foreign key. Consider a shared owning-entity table or separate relationship tables per type.

If the owned object lives in another service or database, a local foreign key cannot verify its current state. Define consistency boundaries, replicated data, and workflows for handling external ownership or permission changes. Do not describe a pre-write API check as equivalent to a local constraint.

## 9. Error handling and introducing constraints into live systems

### 9.1. Return sufficient errors without leaking data

When an ID tuple fails ownership matching, PostgreSQL may return a foreign key violation with SQLSTATE `23503`. The application must classify the error at the data-access layer, roll back the failed transaction, and translate it into an appropriate business response.

Do not return raw SQL messages, table names, constraint names, or details revealing whether another tenant's address exists. A response such as:

```json
{
  "code": "INVALID_ORDER_REFERENCE",
  "message": "The selected customer or address cannot be used."
}
```

HTTP status codes and sharing responses between non-existent and unauthorized objects must follow the system's conventions. Pre-write authorization checks remain essential; never use constraint errors as the mechanism for authenticating or authorizing callers.

In PostgreSQL, after a statement error inside a transaction, roll back the transaction or roll back to an appropriate savepoint before proceeding. Do not swallow the exception and continue saving remaining changes as if the order had been created.

Internal logs should include error code, operation, correlation ID, and necessary identifiers per data policy. Limit logging personal data such as address text; monitor both accidental bugs and suspicious ID-probing sequences.

### 9.2. Inspect legacy data before enforcement

Adding a constraint does not automatically fix already-invalid rows. Orders with mismatched addresses can be found with the following read query:

```sql
SELECT
    o.tenant_id,
    o.id AS order_id,
    o.customer_id,
    o.shipping_address_id
FROM orders AS o
LEFT JOIN customer_addresses AS a
    ON a.tenant_id = o.tenant_id
   AND a.customer_id = o.customer_id
   AND a.id = o.shipping_address_id
WHERE o.shipping_address_id IS NOT NULL
  AND a.id IS NULL;
```

Also inspect other relationships and required columns. The query above checks only the address relationship; it does not replace finding invalid tenants, customers, or owners.

For corrupt data, determine the authoritative source, remediation steps, and historical impact. Do not blindly assign mismatched rows to the first customer found just to make the migration pass.

PostgreSQL supports adding a foreign key with `NOT VALID`, then running `VALIDATE CONSTRAINT`. This separates checking historical data from adding the constraint: relevant new writes are still constrained, while legacy data is not fully verified until validation succeeds.

Do not treat `NOT VALID` as a completed protection state. Preparing unique keys on parent tables, creating indexes, DDL locks, and validation duration still require a proper rollout plan. The sample schema in this article represents a newly created schema with normally validated constraints.

## 10. Testing against logic-abuse scenarios

Test both the API and the database. API tests prove actor authorization checks; direct writes using an application database account with DML privileges prove invalid relationships cannot be saved via alternate write paths.

### 10.1. Minimum test matrix

| Scenario | Expectation |
|---|---|
| U1 creates order for C1 with A1 in T1 | Succeeds if other business conditions hold |
| U1 swaps A1 for C2's A2 in T1 | API rejects; direct write is also blocked by constraint |
| U1 uses T2's address A3 | Cross-tenant relationship cannot be created |
| U1 swaps both C1/A1 for C2/A2 | API rejects due to lack of authorization, even though references are valid |
| Client spoofs `owner_user_id` or unverified tenant | Never used as the basis for granting permissions |
| Identical ID values exist in two tenants | Queries and writes remain isolated by tenant |
| Updating an order's address to another customer's address | Constraint continues blocking on the update path |
| Changing an order's customer while keeping old address | Blocked if it no longer matches the reference tuple |
| Assigning `NULL` to a required column in the sample schema | Blocked by `NOT NULL` |
| Deleting an address referenced by an order | Blocked by `RESTRICT` in the sample schema |
| Creating an order with a soft-deleted address | API rejects per policy; do not expect FK to block automatically |
| Resending the same order creation action | Behavior follows dedicated idempotency design |

### 10.2. Concurrency testing

Use two database connections and explicit synchronization points rather than sleeping and hoping to reproduce a race.

**Scenario A: creating an order and transferring an address to another customer.** Have two transactions operate on the same address, testing both commit orders. With the constraint active, no final committed result may contain an order referencing an address belonging to the wrong customer. Either transaction waiting or failing per execution schedule is acceptable.

**Scenario B: creating an order and transferring customer ownership.** Verify the chosen authorization timing policy. If the order creation flow locks the customer row to verify owner, changing the owner on that row must coordinate with the lock; once ownership transfer completes, new requests from the old owner must be rejected.

**Scenario C: transaction hitting a foreign key error.** Verify no partial order, line items, or "success" audit records remain after rollback. If events are emitted, verify transaction coordination such as an outbox so no success event is published before commit.

### 10.3. Observation criteria

Do not check only HTTP status codes. After each scenario, inspect data state:

- No order appears bound to the wrong tenant, customer, or address.
- Rejected requests produce no business side effects.
- Errors do not reveal the existence of resources outside the caller's permissions.
- Batch, import, background jobs, and admin endpoints remain constrained under standard DML privileges.

Privileged accounts can alter schema or disable checks depending on DBMS capabilities. Therefore, restricting application database privileges and managing migrations remain part of the defense model.

## 11. Applying to other business domains

| Business area | Relationship to preserve | Foreign key direction |
|---|---|---|
| Order lines and orders | Order line belongs to the right tenant and order | `(tenant_id, order_id)` to orders |
| Refund requests | References the right transaction of the order being processed | Column tuple identifying tenant, order, and transaction |
| Document attachments | File belongs to the right dossier or voucher | Scope and owner identifier column tuple |
| Approval steps | References the right workflow | `(tenant_id, workflow_id)` to workflows |

Each row only protects the stated data relationship. Refunds also require total amount caps; approvals also require the right person, step ordering, and valid state; order lines also require pricing rules. Do not infer those invariants merely because foreign keys pass.

When designing a sensitive relationship, ask: "Do these IDs merely coexist, or must they belong to the same business entity?" If they belong to the same entity, express that context in the referencing key. Then check separately who may perform the action, when it may occur, and which conditions the transaction must hold until commit.
