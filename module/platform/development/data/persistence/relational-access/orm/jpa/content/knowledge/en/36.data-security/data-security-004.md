# Distinguishing Application Boundary Protection from Actual Data Constraints in JPA

In an application using **Jakarta Persistence (JPA)**, data security is not just putting `@Valid` on a request DTO, adding `@NotNull` to an entity, or checking that the user is logged in before calling `EntityManager.persist()`.

A request may be **validly authenticated** yet still reference someone else's order. An entity may **pass Bean Validation** yet violate a foreign key. A transaction may **validate data correctly at read time**, yet be wrong at write time because another transaction concurrently updated the same resource. Conversely, the database may **allow an INSERT** because every constraint holds, while the actor had no permission whatsoever to create that record.

Therefore, we must clearly distinguish:

- **Application boundary protection**: identity authentication, authorization, input limits, resolving the tenant from a trusted source, controlling editable fields, preventing injection, managing responses, and handling errors. It answers: **Who is allowed to request what, on which object, through which flow?**
- **Domain rules and object-graph checks**: keeping object state valid during business operations, such as disallowing submitting an empty order or attaching another tenant's product. It answers: **Which states and state transitions are accepted by business logic?**
- **Actual database-enforced constraints**: rules enforced by the DBMS at SQL/commit time, such as `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, and `CHECK`; when properly designed, this can include **Row-Level Security (RLS)**, database grants, and transaction isolation/locking. It answers: **Can invalid data states or unauthorized access be blocked right at storage?**

> **Principle:** Do not place all trust in a single layer. The **application boundary** protects actions and identity, the **domain** protects business meaning, and the **database** protects invariants enforceable at the storage level. Layers overlap, yet never replace one another.

This lesson belongs to the **Data Security** chapter in the **Data Persistence Relational Access ORM JPA** module. We will build a multi-tenant system example, distinguish authentication and authorization from data validation, use JPA safely, prevent ID/field manipulation, protect cross-tenant relationships, prevent race conditions, write database constraints and Row-Level Security, apply least privilege, handle bulk DML, test multiple write paths, and design a defense-in-depth strategy.

---

## 1. Three questions before every data operation

Suppose the API receives:

```http
POST /api/orders/9001/submit
Authorization: Bearer <access-token>
Content-Type: application/json

{}
```

We must answer three **distinct** questions.

| Question | Example | Primary responsible layer |
| --- | --- | --- |
| **Who is acting?** | Which user and tenant does the token belong to? | Authentication at application boundary |
| **Are they authorized?** | May this user submit Order#9001? | Authorization at service/resource boundary |
| **Is the resulting data valid?** | Does the Order have lines, valid FK, no duplicate reference? | Domain + JPA mapping + DB constraints |

A valid token **does not prove** the user has permission over every Order ID.

A `SELECT` returning Order#9001 **does not prove** the user has permission to submit it.

A successful database `UPDATE` **does not prove** the operation was permitted by organizational policy.

### 1.1. Correctness and security intersect, but are not identical

A record:

```text
Order#9001
  tenantId = "tenant-B"
  customerId = 700
  status = SUBMITTED
```

may be completely valid regarding FKs and `CHECK`s. Yet if a caller from `tenant-A` accesses it, that is still an **object-level authorization** bug.

Conversely, a `tenant-B` caller may be authorized to create an Order yet request a duplicate `reference`; that is a **data integrity** error, not necessarily an authorization violation.

### 1.2. Confidentiality, integrity, and availability

- **Confidentiality**: inability to read another tenant's orders, PII, or data.
- **Integrity**: inability to create contradictory data, invalid references, or unauthorized edits.
- **Availability**: preventing pool/DB exhaustion from unbounded queries, long locks, or oversized inputs.

Database constraints are especially strong for **integrity**; authorization and query scoping are critical for **confidentiality**; pagination, payload limits, timeouts, and quotas protect **availability**.

### 1.3. A permission is not a simple database constraint

The rule “only a manager may approve orders over 10 million VND” depends on:

- The actor's identity and role.
- Organizational hierarchy and delegation.
- Current state of the Order.
- Organizational limits and workflows.
- Approval timing/process.

`NOT NULL`, `FOREIGN KEY`, or a simple `CHECK` on Order cannot know that entire context automatically. The application boundary and domain service must still enforce the policy.

## 2. Multi-layered defense diagram

```text
        Untrusted HTTP / message / import
                      |
                      v
          Authenticate caller identity
                      |
                      v
          Authorize action and tenant
                      |
                      v
           Parse + validate request DTO
                      |
                      v
        Application / domain service
            |             |
            |             +-- domain invariants
            |             +-- ownership rules
            |             +-- allowed transitions
            |
            v
         JPA EntityManager
            |
            +-- parameterized JPQL / Criteria
            +-- controlled entity mutations
            +-- optimistic/pessimistic locking
            +-- flush + transaction
            |
            v
              Database
            |
            +-- FK / UNIQUE / CHECK / NOT NULL
            +-- transaction isolation / locks
            +-- grants / RLS when configured
            |
            v
         Durable consistent state
```

**Each layer sees a different slice of truth.** A DTO validator knows the input, but usually not the DB state. The database knows rows and constraints, but may not know which approval workflow the caller is executing. The application service coordinates those pieces of information.

## 3. A responsibility comparison table

| Constraint or threat | Application boundary | Domain/JPA | Database |
| --- | --- | --- | --- |
| Invalid token | **Blocks** | Not primary duty | Unaware of JWT |
| User lacks permission on Order ID | **Checks** | Query scoping, domain rules | RLS/grants can supplement |
| JSON missing `customerId` | DTO validation | Constructor/domain checks | FK/NOT NULL final guard |
| `quantity < 1` | DTO validation | Domain/Bean Validation | **`CHECK(quantity >= 1)`** |
| Customer ID does not exist | Can report 404 | Resolve/reference check | **FOREIGN KEY** |
| Tenant-A Order points to tenant-B Customer | Tenant checks | Association invariant | Composite FK if designed |
| Duplicate order code in tenant | Can report early | Domain/repository check | **`UNIQUE(tenant_id, reference)`** |
| Concurrent requests use same order code | Insufficient if check-before-insert | Transaction policy | **UNIQUE** makes final decision |
| Client sends `status=APPROVED` | DTO allowlist | Transition method | CHECK only limits enum values |
| SQL/JPQL injection | Parameter binding, allowlist | Repository query design | DB permissions limit blast radius |
| Query reads too many records | Page-size limit | Projection/pagination | Statement timeout/quota/indexes |
| Bulk update skips entity callbacks | Restrict call paths | Service/transaction design | Constraints/RLS still apply |
| Modifying sensitive values in logs | Logging/redaction policy | DTO/report design | Encryption/auditing as required |

Looking at the table, **a mechanism can appear across multiple layers with different roles**. Checking for a duplicate order code in the service yields a friendly message; the unique constraint is the final enforcer of uniqueness under concurrency.

## 4. Running example model: multi-tenant store

Suppose a SaaS application has two organizational customers:

```text
tenant-A:
  User alice
  Customer#101
  Order#9001

tenant-B:
  User bob
  Customer#202
  Order#9002
```

Main entities:

```text
Tenant
  id
   |
   +-- Customer
   |     id, tenantId, name
   |
   +-- PurchaseOrder
         id, tenantId, reference,
         customerId, status, version
```

Rules:

1. A `tenant-A` caller must not read/modify an Order belonging to `tenant-B`.
2. Each Order belongs to exactly one tenant.
3. An Order's Customer must belong to the same tenant.
4. Each tenant must not have two Orders with duplicate `reference`.
5. Only an actor with `ORDER_SUBMIT` permission on the Order may submit it.
6. An Order transitions `DRAFT -> SUBMITTED` only when business conditions hold.
7. Authorization must never be bypassed by sending another entity's ID.
8. Storage constraints must hold under concurrent requests and writers that do not go through the same HTTP controller.

### 4.1. Why pick a multi-tenant model?

Tenant isolation clarifies the difference between:

- **Valid input:** `orderId=9002` is a positive integer.
- **Existing object:** Order#9002 exists in the DB.
- **Accessible object:** alice in `tenant-A` **must not** see `tenant-B`'s Order#9002.

These three conditions are not synonymous.

## 5. Authentication: identity must come from a trusted source

A dangerous mistake is reading the tenant ID directly from the request body:

```json
{
  "tenantId": "tenant-B",
  "customerId": 202,
  "reference": "PO-001"
}
```

and writing:

```java
String tenantId = request.tenantId();
order.setTenantId(tenantId);
```

If the caller is logged into `tenant-A` but edits the JSON to `tenant-B`, the application could write data into the wrong tenant.

### 5.1. Right approach in principle

```text
Verified identity / security principal
                  |
                  v
        trusted tenant context
                  |
                  v
        application service
                  |
                  v
         scoped JPA query
```

Depending on architecture, the application can use an authentication framework, signed/verified session or JWT, verified tenant membership, or a trusted service identity.

**Never trust a client-sent `tenantId` string just because it looks properly formatted.**

### 5.2. Tenant claims also have conditions

If a token carries a tenant claim while memberships/permissions can be revoked, the system needs policies for token lifetime, refresh, revocation, or server-side verification.

A validly signed claim does not guarantee permissions haven't changed since token issuance.

### 5.3. Service-to-service authentication

Message consumers, batch jobs, and internal APIs are also entrypoints. Never assume “not over HTTP” means full privileges.

Every entrypoint needs trusted identity, permissions/scope, and appropriate source data checks.

## 6. Authorization: verifying the action on the exact object

A URL filter can confirm a user has role `USER` or `ORDER_EDITOR`. Yet operation permission often depends on the **specific object**.

### 6.1. IDOR/BOLA

An endpoint:

```http
GET /api/orders/9001
```

can be changed to:

```http
GET /api/orders/9002
```

If the controller only checks that the user is logged in and then calls:

```java
return em.find(PurchaseOrder.class, orderId);
```

the application may return another tenant's Order. This is **Broken Object Level Authorization (BOLA)**, often referred to as IDOR in direct object reference contexts.

### 6.2. Tenant-predicated query

A clearer query:

```java
public PurchaseOrder findVisibleOrder(
        long orderId,
        String trustedTenantId) {

    return em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        WHERE o.id = :orderId
          AND o.tenantId = :tenantId
        """,
        PurchaseOrder.class
    )
    .setParameter("orderId", orderId)
    .setParameter("tenantId", trustedTenantId)
    .getResultStream()
    .findFirst()
    .orElse(null);
}
```

`trustedTenantId` comes from the authenticated context, not an arbitrary request body.

### 6.3. Query scoping does not replace full business permissions

A `tenant-A` user might be allowed to view a `tenant-A` Order without having permission to **submit** or **delete** it.

Add policy checks:

```java
authorization.requireCanSubmit(actor, order);
```

The policy can examine role, status, owner, limits, and delegation.

### 6.4. 404 vs. 403 behavior

An application may return 404 for resources that do not exist **or whose existence must not be disclosed**, avoiding leaking information via responses. In other cases, 403 clearly expresses denied permission.

The HTTP status choice must align with security policy/API contract; JPA does not decide this automatically.

### 6.5. Do not check permissions only on the collection endpoint

`GET /orders` having a tenant filter does not mean `GET /orders/{id}`, `PATCH`, CSV export, or attachment downloads are safe.

**Every object access point requires proper authorization**, including child endpoints.

## 7. DTOs and field allowlists: preventing mass assignment

An entity can have many fields that clients must never edit directly:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    private String tenantId;

    private String reference;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    private BigDecimal approvedTotal;

    private Long approvedByUserId;

    @Version
    private Long version;
}
```

If a body is deserialized directly into an entity and passed to `merge()`:

```json
{
  "id": 9001,
  "tenantId": "tenant-B",
  "status": "APPROVED",
  "approvedTotal": 1,
  "approvedByUserId": 1,
  "version": 0
}
```

clients can attempt to manipulate internal fields, bypass workflows, or alter unauthorized graphs.

### 7.1. DTO accepts only allowed fields

```java
package com.example.orders.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record ChangeOrderReferenceRequest(
    @NotBlank
    @Size(max = 60)
    String reference
) {}
```

The service performs only **one permitted action**:

```java
order.changeReference(request.reference());
```

without copying all properties via reflection or merging a graph from the client.

### 7.2. DTOs do not replace authorization

A request containing only `reference` can still target someone else's `orderId`. The DTO enforces a **field-level allowlist**, while the service must verify the actor has permission on that order.

### 7.3. Split commands by purpose

Instead of one broad DTO for every operation:

```text
UpdateOrderRequest:
  status, tenantId, price, reference,
  customerId, approvedBy, items, ...
```

use:

```text
ChangeOrderReferenceRequest
AddOrderLineRequest
SubmitOrderRequest
CancelOrderRequest
ApproveOrderRequest
```

Each command has its own policy and invariants, easier to verify than a generic “update entity”.

### 7.4. Do not trust child IDs in payloads

If a request passes `lineId=500` to remove an order line, the service must verify the line truly **belongs to the accessed Order and permitted tenant**, rather than calling `em.find(OrderLine.class, 500L)` and deleting it.

## 8. Input validation is necessary, not a complete security boundary

Example:

```java
public record CreateOrderRequest(
    @NotNull Long customerId,
    @NotBlank @Size(max = 60) String reference
) {}
```

DTO validation catches:

- Missing Customer ID.
- Blank order code.
- Overly long string.
- Malformed format/types during deserialization.

Yet a request:

```json
{
  "customerId": 202,
  "reference": "PO-001"
}
```

can still pass validation if Customer#202 exists yet **belongs to another tenant**.

### 8.1. Distinguishing validation types

| Kind | Example | Tool |
| --- | --- | --- |
| Syntax/shape | Non-blank string, non-null ID | Jakarta Bean Validation on DTO |
| Domain | Order must be DRAFT to submit | Domain methods/service |
| Reference existence | Does Customer exist? | Repository inside transaction |
| Tenant relation | Same tenant as Order? | Service + composite FK |
| Authorization | Actor allowed on Order? | Security policy/service/RLS |
| Data integrity | No duplicate reference | DB unique constraint |
| Concurrency | Concurrent version updates | Transaction + optimistic locking |

### 8.2. `@Valid` does not query the database automatically

```java
public void create(@Valid CreateOrderRequest request)
```

does not guarantee the Customer ID exists or the user is allowed to access that Customer.

### 8.3. `@NotNull` does not protect ownership

On an entity:

```java
@NotNull
@ManyToOne(optional = false)
@JoinColumn(nullable = false)
private Customer customer;
```

these declarations do not automatically prove Customer belongs to the same tenant.

### 8.4. Validation messages can disclose data

Never return raw SQL errors, full entity state, access tokens, or sensitive table/column names to the API. Error handling must be consistent and avoid revealing resource existence when policy requires hiding it.

## 9. Domain invariants: protecting call paths beyond the controller

Suppose the workflow is:

```text
DRAFT -> SUBMITTED -> APPROVED
     \-> CANCELLED
```

An empty order cannot be SUBMITTED; an APPROVED order cannot have its price modified; cancellation may depend on payment status.

### 9.1. Use domain methods instead of public setters

```java
public void submit() {
    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException(
            "Only DRAFT orders can be submitted"
        );
    }

    if (lines.isEmpty()) {
        throw new IllegalStateException(
            "Order must contain at least one line"
        );
    }

    status = OrderStatus.SUBMITTED;
}
```

Domain methods protect invariants whether invoked from a controller, batch import, or message consumer.

### 9.2. Authorization remains outside the domain when identity context is needed

`submit()` can decide whether a state transition is valid. However, **which actor is allowed to call `submit()`** is normally handled by application/service authorization.

A domain entity should not arbitrarily read HTTP SecurityContext or query user sessions.

### 9.3. Domain methods do not protect SQL written outside JPA

A JDBC script could run:

```sql
UPDATE purchase_orders
SET status = 'SUBMITTED'
WHERE id = 9001;
```

and bypass `order.submit()`. That is why key invariants also need DB constraints, access privileges, transaction policies, or a centralized write process.

### 9.4. Do not confuse domain invariants with DB CHECKs

A `CHECK` can forbid statuses outside `DRAFT/SUBMITTED/APPROVED`, yet cannot automatically validate every **transition from old value to new value** if history or actor context is required.

## 10. JPA metadata and Bean Validation do not automatically create complete DB constraints

Example:

```java
@NotBlank
@Column(
    name = "reference",
    nullable = false,
    length = 60
)
private String reference;
```

Three levels of meaning:

- `@NotBlank`: Bean Validation on the string, run explicitly or via lifecycle integration if configured.
- `nullable=false`: JPA column metadata, usable for DDL generation or expressing mapping intent.
- `length=60`: column length metadata for schema generation; not a method that “blocks strings over 60 chars” across all Java code paths.

**Production databases have only the constraints actually created and enforced by the DBMS.** If production uses migrations, entity annotations do not automatically run `ALTER TABLE`.

### 10.1. Comparison table

| JPA/Validation metadata | Meaning | Corresponding final DB guard |
| --- | --- | --- |
| `@NotNull` | Field/reference non-null when validated | `NOT NULL` |
| `@NotBlank` | String must have non-whitespace char | Separate check/validation needed if DB must enforce |
| `@Column(nullable=false)` | Mapping/schema hint | Actual `NOT NULL` must exist |
| `@Column(unique=true)` | Schema metadata | Actual `UNIQUE` constraint/index must exist |
| `@JoinColumn(nullable=false)` | FK column metadata | `NOT NULL` and proper FK constraint |
| `@Version` | Optimistic locking for managed updates | Version column + provider SQL behavior |
| `@Valid` | Cascade Bean Validation | Not equivalent to `ON DELETE CASCADE`/FK |
| `CascadeType.PERSIST` | Cascade JPA lifecycle | Not equivalent to data validation |

### 10.2. Why inspect the real schema?

An unapplied migration can leave an entity declaring `unique=true` while the DB has no unique constraint. Under concurrent writers, duplicates still occur.

Never conclude “the constraint exists” solely by reading Java source.

## 11. Designing a tenant-protecting database schema

PostgreSQL-flavored DDL is used for illustration. Syntax must be adjusted for your project's DBMS/migrations.

```sql
CREATE TABLE tenants (
    id VARCHAR(80) PRIMARY KEY
);

CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    name VARCHAR(160) NOT NULL,

    CONSTRAINT fk_customer_tenant
        FOREIGN KEY (tenant_id)
        REFERENCES tenants(id),

    CONSTRAINT uq_customer_tenant_id
        UNIQUE (tenant_id, id)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    customer_id BIGINT NOT NULL,
    reference VARCHAR(60) NOT NULL,
    status VARCHAR(24) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    version BIGINT NOT NULL,

    CONSTRAINT fk_order_tenant
        FOREIGN KEY (tenant_id)
        REFERENCES tenants(id),

    CONSTRAINT fk_order_customer_same_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers(tenant_id, id),

    CONSTRAINT uq_order_reference_per_tenant
        UNIQUE (tenant_id, reference),

    CONSTRAINT ck_order_total_nonnegative
        CHECK (total_amount >= 0),

    CONSTRAINT ck_order_status
        CHECK (
            status IN (
                'DRAFT',
                'SUBMITTED',
                'APPROVED',
                'CANCELLED'
            )
        )
);

CREATE INDEX idx_orders_tenant_status_id
    ON purchase_orders(tenant_id, status, id);
```

### 11.1. Why `UNIQUE(tenant_id, reference)`?

`reference="PO-001"` can be valid in both `tenant-A` and `tenant-B`, yet must not duplicate **within the same tenant**.

If uniqueness were only on `reference`, two tenants would interfere with each other unnecessarily.

If uniqueness were only checked in Java code, concurrent inserts could slip through.

### 11.2. Why a composite foreign key?

With only:

```sql
FOREIGN KEY (customer_id)
REFERENCES customers(id)
```

the DB guarantees Customer exists, yet **does not guarantee same-tenant alignment**.

The constraint:

```sql
FOREIGN KEY (tenant_id, customer_id)
REFERENCES customers(tenant_id, id)
```

requires a valid tenant–customer pair; a `tenant-A` Order cannot point to a `tenant-B` Customer simply by specifying B's customer ID.

### 11.3. Why does Customer need `UNIQUE(tenant_id, id)`?

A composite FK referencing a column pair requires a candidate/unique key on the target table. Even though `id` is already unique, the composite target normally needs an explicit unique constraint so the DBMS accepts the composite FK.

### 11.4. Composite FK does not protect all permissions

It blocks cross-tenant relationships in the database, yet does not prove the actor has permission to **read/edit that Customer**. Two users in the same tenant may have different roles.

### 11.5. Schema must be managed via migrations

The DDL above is an illustration. Production projects should use versioned migrations controlling indexes, table lock duration, backfills, and backward compatibility.

## 12. Responsibility of foreign keys

An FK:

```sql
FOREIGN KEY (customer_id)
REFERENCES customers(id)
```

protects **referential integrity** at the time the database checks constraints.

If a request only checks:

```java
Customer customer =
    em.find(Customer.class, customerId);

if (customer != null) {
    // Proceed...
}
```

the possibility that Customer is deleted by another transaction after SELECT must still be considered.

### 12.1. Service checks provide early feedback

The service can return an “Invalid Customer” error before persisting.

### 12.2. FK provides the final protection

If another writer deletes Customer before Order commits, the DB FK rejects the INSERT/UPDATE according to transaction/locking semantics.

### 12.3. FK does not check domain eligibility

A Customer marked inactive is still an existing row. The FK still passes. If new Orders must not reference an inactive Customer, the service/domain must enforce it; if DB enforcement is required, a dedicated mechanism beyond a basic FK is needed.

### 12.4. Do not infer from an FK that an operation is authorized

An attacker can pick a valid Customer ID within the same tenant; the FK knows nothing about the attacker's permissions on that Customer.

## 13. UNIQUE and race conditions: check-before-insert is not enough

Suppose two concurrent requests create the same order code:

```text
T1: SELECT exists reference='PO-001' -> false
T2: SELECT exists reference='PO-001' -> false

T1: INSERT (tenant-A, PO-001)
T2: INSERT (tenant-A, PO-001)

T1: COMMIT
T2: COMMIT
```

With only a Java check, the DB could accept two records.

With:

```sql
UNIQUE (tenant_id, reference)
```

only one transaction can produce a matching committed state; the other will be blocked or fail per constraint/transaction behavior.

### 13.1. Pre-checks still have value

The application can run:

```java
boolean exists = em.createQuery(
    """
    SELECT COUNT(o)
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
      AND o.reference = :reference
    """,
    Long.class
)
.setParameter("tenantId", tenantId)
.setParameter("reference", reference)
.getSingleResult() > 0;
```

to report a user-friendly error. Yet **never rely on that result as the sole guarantee**.

### 13.2. Handling race errors from DB constraints

If an insert fails due to a unique constraint, the transaction must roll back per framework/transaction policy; it can be mapped to `409 Conflict` per API contract.

Do not catch a persistence exception and continue performing further writes in the same transaction without knowing whether the transaction is already rollback-only.

### 13.3. Retries require a policy

A duplicate reference chosen by the user likely requires the user to change the code, not infinite automatic retries. An optimistic locking conflict may require reloading/re-evaluating. Different error types need different policies.

## 14. CHECK and NOT NULL: protecting local invariants

For monetary data:

```sql
CONSTRAINT ck_order_total_nonnegative
CHECK (total_amount >= 0)
```

the DB guarantees no negative value commits to that column, even if executed via native SQL/JDBC or bypassing Bean Validation.

### 14.1. Domain checks should still exist

```java
public void changeTotal(BigDecimal total) {
    if (total == null || total.signum() < 0) {
        throw new IllegalArgumentException(
            "total must be non-negative"
        );
    }
    this.totalAmount = total;
}
```

Domain methods fail fast with clear messages before SQL runs.

### 14.2. Beware SQL NULL semantics

A `CHECK(total_amount >= 0)` does not replace `NOT NULL`. Under SQL three-valued logic, when a CHECK expression evaluates to UNKNOWN because of null, it may not be rejected.

Thus **both `NOT NULL` and `CHECK`** are needed if the rule is “non-null and non-negative”.

### 14.3. CHECK cannot express all cross-table invariants

For example, “A SUBMITTED Order must have at least one OrderLine” depends on row existence in another table. A standard `CHECK` on Order usually cannot express cross-table rules directly.

Domain logic/transaction design is needed; in some systems, triggers, stored procedures, deferred constraints, or an alternative data model may be used.

### 14.4. Database constraints also vary by DBMS

Syntax and semantics of CHECKs, deferrable constraints, and conditional uniqueness vary. Do not assume every DBMS enforces identical mechanics just because the JPA entity uses the same annotations.

## 15. An application service checking identity, scope, and domain

Spring service example using JPA. This is illustrative code, assuming `PurchaseOrder`, `OrderStatus`, `AuthorizationPolicy`, `ActorContext`, and corresponding entity methods exist.

```java
package com.example.orders.application;

import com.example.orders.domain.PurchaseOrder;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SubmitOrderService {

    @PersistenceContext
    private EntityManager em;

    private final AuthorizationPolicy authorization;

    public SubmitOrderService(
            AuthorizationPolicy authorization) {
        this.authorization = authorization;
    }

    @Transactional
    public void submit(
            long orderId,
            ActorContext actor) {

        // actor must be created by a trusted auth layer.
        String tenantId = actor.trustedTenantId();

        PurchaseOrder order = em.createQuery(
            """
            SELECT o
            FROM PurchaseOrder o
            WHERE o.id = :orderId
              AND o.tenantId = :tenantId
            """,
            PurchaseOrder.class
        )
        .setParameter("orderId", orderId)
        .setParameter("tenantId", tenantId)
        .getResultStream()
        .findFirst()
        .orElseThrow(() ->
            new ResourceNotVisibleException()
        );

        // Specific permission, not just login status.
        authorization.requireCanSubmit(actor, order);

        // Domain invariant: DRAFT, enough lines...
        order.submit();

        // SQL/DB constraints can still fail at flush.
        em.flush();
    }
}
```

### 15.1. Layers in the example

1. `ActorContext` comes from a trusted security context, not built from the request body.
2. Query includes a `tenantId` predicate so other tenants' Orders are not read.
3. `requireCanSubmit` checks specific permission on the Order.
4. `order.submit()` validates the business transition.
5. JPA dirty checking and `@Version` if configured.
6. Database validates constraints on flush/commit.

### 15.2. What the example does not solve automatically

- Permissions could change concurrently.
- Another membership update could race with submit.
- Constraints needing to read Lines might trigger LAZY queries.
- Remote authorization policies may have separate consistency semantics.
- Transaction commit can still fail after `em.flush()`.

For sensitive operations, choose transaction isolation/locking and authorization consistency policies based on business needs.

### 15.3. Why not do everything in the controller?

The controller is not the sole entrypoint. Placing business checks in the service lets batch jobs/message consumers reuse the protected operation.

### 15.4. Authorization must be applied consistently

Do not let a `submitFromAdmin()` method skip all checks just because it has “admin” in its name. Elevated privileges need explicit policies and appropriate auditing.

## 16. JPQL parameter binding and injection prevention

A data-boundary risk is placing untrusted input directly into a query.

### 16.1. Do not concatenate request values

Wrong:

```java
String jpql =
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.reference = '" + reference + "'";

return em.createQuery(
    jpql, PurchaseOrder.class
).getResultList();
```

If `reference` contains quotes or special syntax, the query's meaning can be altered.

### 16.2. Use parameters

Right:

```java
return em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.reference = :reference
      AND o.tenantId = :tenantId
    """,
    PurchaseOrder.class
)
.setParameter("reference", reference)
.setParameter("tenantId", trustedTenantId)
.getResultList();
```

`setParameter()` separates **data values** from query structure per the JPA contract.

### 16.3. Parameter binding does not apply to column names

A client sending:

```text
sortBy=createdAt
```

cannot use a bind parameter to replace an identifier or keyword:

```sql
ORDER BY :columnName
```

and expect the DB to treat `:columnName` as a column name.

Use an **allowlist**:

```java
String sortProperty = switch (requestedSort) {
    case "createdAt" -> "o.createdAt";
    case "reference" -> "o.reference";
    default -> throw new IllegalArgumentException(
        "Unsupported sort field"
    );
};
```

Only then does the application build `ORDER BY` from code-controlled values, never raw input. The Criteria API can build sort expressions even more cleanly.

### 16.4. Native SQL must also be parameterized

```java
em.createNativeQuery(
    """
    SELECT *
    FROM purchase_orders
    WHERE tenant_id = :tenantId
      AND reference = :reference
    """,
    PurchaseOrder.class
)
.setParameter("tenantId", trustedTenantId)
.setParameter("reference", reference);
```

This is a common named-parameter usage through a JPA provider; with native queries, verify parameter syntax support for your JPA/provider version. For maximum portability in native SQL, consider positional parameters or JDBC prepared statements per the appropriate contract.

### 16.5. Never put raw SQL errors in responses

When a query syntax error or constraint exception occurs, clients should receive only intentional error messages; internal logs must avoid secrets and PII.

## 17. Query filtering is not the same as database RLS

A common way to isolate tenants is adding:

```jpql
WHERE o.tenantId = :trustedTenantId
```

to every relevant query.

This is **application-enforced row scoping**, not database Row-Level Security.

### 17.1. Risk of forgetting the predicate

A new developer writing:

```java
em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

can accidentally return Orders across all tenants if the DB account has read access to everything and no other isolation exists.

### 17.2. Encapsulate repository APIs

One approach is keeping unscoped `findAll()` off business repository APIs, exposing instead:

```java
findByIdVisibleToActor(...)
listForTenant(...)
findOrderLineWithinOrder(...)
```

This reduces the risk of forgetting predicates, though it does not replace a DB constraint if other writers or native SQL bypass the repository.

### 17.3. Provider-specific JPA filters

Hibernate offers filter/multitenancy extensions to inject predicates via configuration. They are useful, yet not a standard JPA authorization mechanism.

Never treat provider filters as an absolute guarantee if:

- Filters are not enabled on every session.
- Bulk/native SQL bypasses or behaves differently.
- An entrypoint forgets to set the tenant.
- Cache keys/invalidation are misconfigured.

### 17.4. When stronger isolation is required

Database roles, separate schemas, separate databases, or Row-Level Security can add a protection layer that does not depend on every repository query being written accurately.

## 18. Row-Level Security (RLS): a database-level barrier

**Row-Level Security** is a feature of certain DBMSs, such as PostgreSQL, not a standard Jakarta Persistence multi-tenant security API.

In PostgreSQL, table policies can be configured:

```sql
ALTER TABLE purchase_orders
ENABLE ROW LEVEL SECURITY;

ALTER TABLE purchase_orders
FORCE ROW LEVEL SECURITY;

CREATE POLICY order_tenant_policy
ON purchase_orders
FOR ALL
USING (
    tenant_id =
    current_setting('app.tenant_id', true)
)
WITH CHECK (
    tenant_id =
    current_setting('app.tenant_id', true)
);
```

This illustrates a simple tenant policy, not a complete production RLS design for every product.

### 18.1. USING and WITH CHECK

- **`USING`** controls which existing rows match the policy when reading or targeting existing rows, depending on statement type.
- **`WITH CHECK`** controls the values of newly inserted or updated rows that must satisfy the policy.

A read-only policy can protect SELECT without covering INSERT/UPDATE; design policies for all permitted operations.

### 18.2. Setting tenant at transaction scope

In PostgreSQL, a transaction-local setting can be configured appropriately:

```sql
SELECT set_config('app.tenant_id', 'tenant-A', true);
```

The third argument `true` scopes the setting to the current transaction.

In JDBC/JPA, the tenant value must be passed safely against injection and consistently on the **exact connection executing the SQL**, e.g., using a prepared parameter for `set_config` inside the transaction.

### 18.3. Why transaction-local matters with connection pools

If a session-level setting is not reset, a physical connection can return to the pool still holding `tenant-A`. A `tenant-B` request acquires that connection and risks running under the wrong context.

A sound policy ensures:

- Tenant is set before any relevant SQL runs.
- Settings are transaction-local or reliably reset.
- The entire transaction uses the intended connection/context by design.
- No queries run outside a transaction with an undefined context.
- The RLS policy **fails closed** when the setting is missing.
- Pool/driver/provider integration is genuinely tested.

### 18.4. RLS does not independently know who the caller is

If the application connects with a DB role allowed to set `app.tenant_id` to any value, RLS only checks the **setting value**—it does not independently verify the user's JWT.

If an attacker gains arbitrary SQL execution in the app, or the app sets the tenant from an unverified body, they can manipulate the context. Thus trusted identity and boundary input handling remain essential.

### 18.5. BYPASSRLS and table owners

In PostgreSQL, roles with `BYPASSRLS` and some superuser/owner behaviors can bypass policies; `FORCE ROW LEVEL SECURITY` changes table-owner behavior without eliminating all special privileges.

The app runtime role must not be granted privileges to bypass RLS when policies rely on RLS.

### 18.6. RLS does not replace constraints

RLS does not replace `UNIQUE`, `FOREIGN KEY`, `CHECK`, or `NOT NULL`. It enforces row access policies; schema constraints enforce integrity.

### 18.7. Do not rely solely on RLS to protect transactions

A service must still enforce business rules: do not submit empty orders, exceed limits, or approve with the wrong role. A simple RLS tenant policy only enforces tenant scoping.

## 19. Grant database privileges by least privilege

If the production application only needs business data, its DB account normally does not need:

```text
DROP TABLE
ALTER TABLE
CREATE ROLE
CREATE EXTENSION
SUPERUSER
BYPASSRLS
```

### 19.1. Separate application and migration roles

```text
CI/CD migration identity
  -> Controlled CREATE / ALTER / DROP

Application runtime identity
  -> SELECT / INSERT / UPDATE / DELETE
     on required tables/procedures

Reporting identity
  -> Restricted SELECT as needed
```

### 19.2. Why is this helpful?

If the application suffers an injection or configuration bug, a minimally privileged DB role limits the blast radius.

Do not equate least privilege with “zero risk”; an application role able to UPDATE all rows can still cause damage without proper authorization/RLS constraints.

### 19.3. Privileges can be finer-grained per operation

Depending on the DBMS, privileges can be granted per table/column, using views or stored procedures to constrain actions. This database-specific protection layer must coordinate with JPA mappings and use cases.

### 19.4. Keep migration admin credentials out of runtime config

Separate secrets, rotation, storage, and access control. Never print passwords, tokens, or connection strings containing credentials in SQL logs or debug artifacts.

## 20. Transactions and TOCTOU: pre-checks fail when data changes

**Time-of-check to time-of-use (TOCTOU)** occurs when the application checks state and later acts on that result as if data could not change.

Example:

```text
T1: read Order#9001 status=DRAFT
T2: update Order#9001 status=CANCELLED, commit
T1: submit Order#9001 based on stale state
```

### 20.1. `@Version` and optimistic locking

```java
@Version
@Column(nullable = false)
private Long version;
```

For managed entity updates, the JPA provider uses the version to detect updates against stale state under optimistic locking semantics.

Conceptual SQL:

```sql
UPDATE purchase_orders
SET status = 'SUBMITTED',
    version = 6
WHERE id = 9001
  AND version = 5;
```

If no row matches because the version changed, the provider detects the optimistic conflict per lifecycle/transaction rules.

### 20.2. `@Version` does not protect all authorization conditions

Suppose the actor's role is revoked in `memberships`, while Order's version did not change. `@Version` on Order **does not automatically detect** the role change.

If business policy requires permissions to remain valid until commit time, design an appropriate transaction/locking/authorization-consistency strategy.

### 20.3. Conditional update

A simple operation can place the condition directly in SQL:

```sql
UPDATE purchase_orders
SET status = 'SUBMITTED'
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND status = 'DRAFT';
```

Then check affected row count. This is a **state transition guard inside the database statement**.

Note: if executed via JPQL bulk DML, entity callbacks, managed state, and version semantics differ from managed entity updates; never treat the two as completely equivalent.

### 20.4. When locking is needed

Rules like inventory or spending limits need:

- Atomic conditional updates.
- Optimistic locking.
- Pessimistic locks.
- Appropriate transaction isolation.
- Unique/FK constraints.
- Or a resource allocation protocol.

Never rely solely on a `SELECT COUNT(...)` assuming the state remains unchanged until commit.

## 21. Row ownership and child associations

An API:

```http
DELETE /api/orders/9001/lines/500
```

involves at least three objects to verify:

1. Which tenant does the actor belong to?
2. Is Order#9001 within the actor's scope?
3. Does Line#500 truly belong to Order#9001?

### 21.1. Wrong: deleting a line by arbitrary ID

```java
OrderLine line = em.find(OrderLine.class, lineId);
em.remove(line);
```

If only `orderId` from the URL is checked without verifying child membership, a client can target a line belonging to another Order.

### 21.2. Query with both parent and tenant predicates

```java
OrderLine line = em.createQuery(
    """
    SELECT l
    FROM OrderLine l
    JOIN l.order o
    WHERE l.id = :lineId
      AND o.id = :orderId
      AND o.tenantId = :tenantId
    """,
    OrderLine.class
)
.setParameter("lineId", lineId)
.setParameter("orderId", orderId)
.setParameter("tenantId", trustedTenantId)
.getResultStream()
.findFirst()
.orElseThrow(() ->
    new ResourceNotVisibleException()
);
```

Afterwards, still check permission to delete the line and the Order's business state.

### 21.3. DB FKs verify relationship existence, not permissions

An FK ensures `order_lines.order_id` references an existing Order. It does not know whether the caller has permission to delete Line#500.

### 21.4. Multi-tenant relationships need matching composite FKs

If `OrderLine` carries its own `tenant_id`, a composite FK to `(tenant_id, order_id)` can block a `tenant-A` child from pointing to a `tenant-B` parent. If the schema does not duplicate tenant onto the child, isolation must be protected by the reference structure/other layers.

## 22. JPA cascade and `orphanRemoval` are not security policies

A parent mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE
    },
    orphanRemoval = true
)
private List<OrderLine> lines;
```

can propagate lifecycle operations and delete orphan lines per mapping semantics.

### 22.1. What cascades do not do

- They do not check whether the actor may delete the child.
- They do not check tenant from the security principal.
- They do not check whether a child may move to another parent.
- They do not ensure the URL `orderId` owns the child.
- They do not prevent mass assignment through a detached graph.

### 22.2. Do not expose mutable collections directly to clients

If a request is bound into an entity and merged, omitting a collection can be interpreted as a graph modification, triggering unintended `orphanRemoval` side effects.

### 22.3. Modify graphs only via commands

Example:

```java
order.removeLine(line);
```

after the service checks authorization and domain invariants. The helper updates both sides of the relation; database FK/orphan removal handles storage lifecycle accordingly.

### 22.4. Do not cascade REMOVE to shared entities

Avoid placing `CascadeType.ALL` on a shared `@ManyToOne Product` just for “convenience saving”, as cascading REMOVE can affect data outside the aggregate.

## 23. Bulk DML, native SQL, and bypassing entity guardrails

JPQL bulk update:

```java
int updated = em.createQuery(
    """
    UPDATE PurchaseOrder o
    SET o.status = :status
    WHERE o.tenantId = :tenantId
      AND o.status = :oldStatus
    """
)
.setParameter("status", OrderStatus.CANCELLED)
.setParameter("tenantId", trustedTenantId)
.setParameter("oldStatus", OrderStatus.DRAFT)
.executeUpdate();
```

### 23.1. What does bulk DML bypass?

Bulk JPQL DML does not go through per-managed-entity updates via standard dirty checking; it does not automatically invoke entity callbacks on every row or synchronize managed entities in memory.

Therefore, if security/domain policy sits solely in:

```java
@PreUpdate
void validateAccess() { ... }
```

bulk DML can bypass it. Authorization should **never** reside exclusively in JPA lifecycle callbacks.

### 23.2. Authorization must happen before the bulk operation

For batch actions, the service must verify the actor is permitted to execute the bulk action, determine the allowed row set, and apply appropriate predicates.

`WHERE tenant_id = :tenantId` is the baseline scoping layer; if permissions are per-order/owner, include them in the policy/query or check per an appropriate workflow.

### 23.3. DB constraints still apply

Unique/FK/CHECK/NOT NULL are still enforced by the database on DML per DB semantics, even when JPA callbacks do not run.

RLS can also apply if DB roles/contexts/policies are properly configured.

### 23.4. Native SQL demands even stricter discipline

An `UPDATE purchase_orders SET status=...` missing `WHERE` can affect every tenant. Parameter binding does not insert a tenant predicate by itself.

Restrict DB privileges, control query templates, review, test, and apply transactional safeguards.

### 23.5. Persistence context can become stale

After bulk DML:

```java
em.flush();
int rows = query.executeUpdate();
em.clear();
```

this pattern is suitable only when `clear()` is intentional (all currently managed entities become detached). Complex transactions may require more careful flush/reload design.

## 24. Soft delete: security differs from display

A system has a field:

```java
@Column(nullable = false)
private boolean deleted;
```

and replaces hard DELETE with:

```sql
UPDATE purchase_orders
SET deleted = true
WHERE id = :id;
```

### 24.1. `deleted=true` is not physical deletion

The row remains in the database and can still be seen by:

- Unfiltered native SQL queries.
- Admin tools.
- Audit/report jobs.
- Database backups.
- Other joins/queries.

If legal compliance requires real data deletion or limiting PII retention, soft delete alone does not satisfy it.

### 24.2. Filtering deleted rows must be consistent

Repositories can use `WHERE o.deleted = false`. Hibernate provides soft-delete/filter extensions; those are provider-specific mechanisms and must be checked against native SQL and bulk queries.

### 24.3. Unique constraints with soft delete

If `reference` should be reusable after an Order is soft-deleted, clear uniqueness rules are needed.

A filtered/partial unique index like:

```sql
CREATE UNIQUE INDEX uq_active_order_reference
ON purchase_orders(tenant_id, reference)
WHERE deleted = false;
```

is a **PostgreSQL-specific** example, not a portable JPA `@UniqueConstraint` annotation that handles every case. Other DBMSs have different mechanisms.

### 24.4. Security policy and retention policy differ

Not returning a soft-deleted row via the API does not ensure the data is purged, encrypted, or compliant with retention policies.

## 25. Auditing and accountability

Data security also requires knowing:

- Who made a change?
- What action?
- On which resource?
- Before/after state at an auditable level?
- Did the transaction commit or roll back?
- Can logs be forged or tampered with?

### 25.1. Entity listeners can assist with audit fields

```java
@PrePersist
void onCreate() {
    createdAt = Instant.now();
}
```

but callbacks lack sufficient context to verify full authorization. Nor do they automatically produce an immutable audit trail confirmed after commit.

### 25.2. Bulk DML and external writers

A bulk UPDATE or SQL job may not trigger entity listeners, so relying solely on callbacks for critical auditing leaves coverage gaps.

### 25.3. Auditing is not ordinary logging

An HTTP log may record “requested submit” while the transaction rolls back. If business rules require durable change evidence, use a transactional audit table, CDC, or transactional outbox per appropriate design.

### 25.4. Do not record excess secrets/PII

Audits should store the minimum required data, with separate access controls and retention policies. Avoid logging raw tokens, passwords, personal identifiers, or full payloads without control.

## 26. Encryption and protecting sensitive data

Constraints protect data validity, yet **do not automatically keep values confidential**.

A column:

```sql
email VARCHAR(255) NOT NULL UNIQUE
```

still holds PII readable by anyone with DB access.

### 26.1. Sensitive data protection layers

- Encryption in transit (TLS).
- Encryption at rest in storage/database.
- Application-level encryption for particularly sensitive fields when required.
- Password hashing with a suitable algorithm (never store plaintext passwords).
- Access controls on tables/columns/schemas.
- Masking/redaction in APIs/logs.
- Key management and rotation.

### 26.2. `AttributeConverter` does not automatically make data secure

A JPA `AttributeConverter` can encrypt/transform values before storing, yet real security depends on algorithm, nonce/IV, key management, rotation, threat model, and access control.

Never call Base64 encoding or a simple keyless reversible transform “encryption”.

### 26.3. Search and uniqueness on encrypted data

If emails are encrypted with random nonces, the same email produces different ciphertexts; DB `UNIQUE` on ciphertext **no longer enforces plaintext uniqueness**.

A purpose-built blind index/hash with proper threat modeling and key management may be needed, rather than putting `@Column(unique=true)` on ciphertext and assuming it suffices.

### 26.4. Authorization remains essential

Even with database encryption at rest, the decrypted application layer can still accidentally return another tenant's data. Encryption does not replace authorization.

## 27. Transaction strategies for sensitive operations

An action like approving a payment/refund may involve several steps:

```text
Authenticate actor
    |
Authorize approval limit
    |
Load Order and current state
    |
Check amount / business policy
    |
Apply state transition
    |
Persist audit record
    |
Commit atomically
```

### 27.1. Place the operation in a transactional service

Do not scatter checks across multiple controllers where each enforces half the policy.

### 27.2. Ensure checks and writes align in the same transaction

Reading data in one transaction and writing in another can leave checks stale. However, simply adding `@Transactional` does not guarantee all multi-row invariants under concurrency.

### 27.3. When authorization relies on DB data

If permission depends on an `approval_limits` or `memberships` row that can change concurrently, determine:

- Are permissions evaluated at request time or valid through commit?
- Which snapshot/isolation level is used?
- Should the membership row be locked/versioned?
- Should it be re-checked before writing?
- Is instant revocation required?

There is no one-size-fits-all answer; business requirements and threat model dictate the choice.

### 27.4. Roll back transactions on error

An FK/UNIQUE/optimistic lock exception can mark the transaction rollback-only. Never continue write operations after an error when the transaction is no longer safe.

### 27.5. External side effects

Do not call a payment gateway or send non-rollbackable emails as part of a “DB transaction” assuming both commit/roll back together. Use idempotency, outbox, and appropriate workflows when needed.

## 28. Both read and write queries need security scope

Reads can leak data; writes can corrupt data. Both must check object scope.

### 28.1. Reading one Order

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.id = :id
  AND o.tenantId = :tenantId
```

### 28.2. Listing Orders

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
ORDER BY o.id
```

With pagination:

```java
query.setMaxResults(50);
```

### 28.3. Counting Orders

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
```

If the count query omits the tenant predicate, the response can disclose record counts of other tenants even if the row list is filtered.

### 28.4. Aggregate reports

```jpql
SELECT SUM(o.totalAmount)
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
```

An aggregate can disclose sensitive information without returning individual rows. Do not protect only `findById()`.

### 28.5. Bulk writes

```jpql
UPDATE PurchaseOrder o
SET o.status = :status
WHERE o.tenantId = :tenantId
  AND o.id IN :orderIds
```

Verify the actor has permission over the **entire ID set**, handle cases where some IDs are missing/out-of-scope, and check the affected row count against the business contract.

### 28.6. Exports and search

CSV exports, BI/report APIs, admin search, and autocomplete must also enforce filters/scope, data limits, and permissions. These are easily forgotten leak paths because they sit outside primary REST CRUD.

## 29. Database owner constraints differ from application ownership

The word “owner” can mean different things:

- **FK ownership:** which entity holds the join column in the mapping.
- **Aggregate ownership:** which domain root is responsible for lifecycle.
- **Resource ownership:** which user/team has permission to manage data.
- **DB role/table ownership:** which database principal owns the schema object.

They are **not synonymous**.

### 29.1. JPA owning side

`OrderLine.order` owns the FK in a bidirectional `@OneToMany(mappedBy="order")` relation. This says nothing about which user may edit `OrderLine`.

### 29.2. Aggregate root

`PurchaseOrder` provides `addLine/removeLine` to maintain invariants. This does not prove every caller invoking those methods is authorized.

### 29.3. Database table owner

A DB role owning a table may hold special privileges. It does not represent the business “order owner”.

### 29.4. Never use the word “owner” without specifying which kind

During security/mapping reviews, always clarify which kind of ownership is meant to avoid designing at the wrong layer.

## 30. Setting boundaries for background jobs and imports

A batch import can bypass controller validation while still using JPA:

```java
for (ImportRow row : rows) {
    PurchaseOrder order = mapRow(row);
    em.persist(order);
}
```

### 30.1. Problem

If the batch trusts any `tenantId` inside the CSV file, an uploaded file can cause cross-tenant writes.

### 30.2. Proper policy

- Identify the job/requester identity.
- Tenant must come from a trusted job scope or be verified.
- Validate fields on each row.
- Resolve reference entities within the exact tenant.
- Use domain methods for transitions.
- Keep DB constraints/FK/UNIQUE.
- Manage transactions in chunks.
- Record audit/correlation IDs.
- Never skip authorization just because it is “internal”.

### 30.3. Event consumers too

An event may come from a trusted service, yet its payload still requires schema validation, identity/resource scoping, and idempotency. Trust boundaries do not vanish when moving from HTTP to a message queue.

### 30.4. DBA/scripts are another write path

If multiple writers write directly to the DB, critical invariants must be DB-enforced or governed by a data-access architecture ensuring all writers comply with policy.

## 31. Multi-tenant policies by storage architecture

Several strategies:

| Architecture | Idea | Protection focus |
| --- | --- | --- |
| Shared database, shared schema | `tenant_id` column | Query scoping, tenant-scoped FK/UNIQUE, DB-dependent RLS |
| Shared database, schema per tenant | Dedicated schema per tenant | Connection/schema switching, DB privileges, per-schema migrations |
| Database per tenant | Dedicated DB per tenant | Datasource routing, credentials, migrations, backups, isolation |
| Hybrid | Large/sensitive data isolated | Clear routing and transaction rules |

### 31.1. Shared schema

Operationally simple, yet a single query missing a tenant condition can affect multiple customers. Composite FKs/RLS and isolation testing are especially important.

### 31.2. Schema per tenant

Does not mean setting `search_path` from client input. Verify tenant identity and manage connection pool/schema context reliably.

### 31.3. Database per tenant

Can offer stronger isolation, yet still requires application authorization and secret/config/routing management. A bug selecting the wrong datasource remains dangerous.

### 31.4. Provider multi-tenancy features

Hibernate/EclipseLink provide dedicated multi-tenancy mechanisms. Using them requires understanding the current tenant resolver, connection provider, caching, and transaction interactions. Never assume a provider feature is a complete authorization solution.

## 32. Standardizing errors without leaking data

An API may encounter:

| Case | Common response choice | Note |
| --- | --- | --- |
| Unauthenticated | 401 | Reveal no data |
| Authenticated but forbidden | 403 or 404 per policy | Avoid existence leak |
| Invalid DTO | 400/422 | Return only allowed field errors |
| Entity missing/invisible | 404 | Do not distinguish other tenants if hiding existence |
| UNIQUE conflict | 409 | Never return raw SQL constraint |
| Optimistic conflict | 409 | Can prompt reload/retry |
| DB temporarily unavailable | Appropriate 5xx | Bounded retry policy |
| Authorization backend failure | Fail closed per policy | Never default to allow |

These are **HTTP API design examples**, not automatic JPA rules.

### 32.1. Classifying exceptions

- `jakarta.validation.ConstraintViolationException`: Bean Validation.
- JPA optimistic exceptions: version/lifecycle conflicts.
- DB constraint exceptions via provider/JDBC: FK/UNIQUE/CHECK/NOT NULL.
- Security exceptions: authentication/authorization.

Never dump everything into `catch (Exception)` and always return 200 or always return “not found”.

### 32.2. Do not leak stack traces

Raw DB errors can contain table/column names, SQL literals, or sensitive data. Clients only need a meaningful error and correlation ID.

### 32.3. Appropriate logging

Internal logs can record operation ID, policy-permitted tenant ID, error category, and trace ID; avoid logging tokens/passwords, PII, or full SQL bind values by default.

## 33. Testing application boundary protection

The first test group proves callers cannot bypass access points.

### 33.1. Authentication tests

- Missing token.
- Expired/invalid token.
- Wrong-audience token.
- Service identity lacking scope.
- Undefined tenant context.

Expect rejection per contract.

### 33.2. Object-level authorization tests

Given `tenant-A` and `tenant-B` with separate Orders:

```text
Actor alice / tenant-A
  GET Order tenant-A -> allowed if role fits
  GET Order tenant-B -> denied/not visible
  PATCH Order tenant-B -> denied
  DELETE Line belonging to tenant-B -> denied
```

### 33.3. Field-level authorization tests

Send internal fields in JSON:

```json
{
  "reference": "PO-NEW",
  "tenantId": "tenant-B",
  "status": "APPROVED",
  "approvedByUserId": 1
}
```

Per contract, the application should reject unknown fields or ignore them safely; either way, **they must never modify forbidden fields**.

### 33.4. Nested ID tests

A request on Order A with a line ID belonging to Order B must be rejected; do not test only the URL Order ID.

### 33.5. Aggregate endpoint tests

Search, COUNT, SUM, exports, and pagination must all enforce the same authorization/tenant scope.

### 33.6. SQL injection tests

Inputs with quotes, Unicode, and unusual patterns must be processed as **values**, without altering query structure. Dynamic sort/table names accept only allowlisted identifiers.

## 34. Testing real database constraints

The second test group must run against a **database with real constraints**, not just mocked repositories.

### 34.1. Foreign key test

Attempt to save an Order with a nonexistent `customer_id`. The database must reject via FK.

### 34.2. Cross-tenant composite FK test

Customer#202 belongs to `tenant-B`; attempt INSERT:

```sql
INSERT INTO purchase_orders (
    tenant_id,
    customer_id,
    reference,
    status,
    total_amount,
    version
)
VALUES (
    'tenant-A',
    202,
    'PO-X',
    'DRAFT',
    0,
    0
);
```

Expect the composite FK to block the invalid state, assuming proper fixtures/DDL.

### 34.3. Unique test

Create two Orders in `tenant-A` with the same reference. The DB must reject the duplicate state. Verify `tenant-B` can use the same reference if rules allow.

### 34.4. CHECK test

Test negative `total_amount` and out-of-set status. The DB rejects them even when SQL is issued via JDBC outside JPA.

### 34.5. Null test

Test nulls on mandatory columns. The DB must have actual `NOT NULL` constraints.

### 34.6. Testing with migrations

If production uses Flyway/Liquibase, integration tests should run the same migrations and keep `jakarta.persistence.schema-generation.database.action=none` when verifying the production schema contract.

### 34.7. Do not test only on H2 and conclude PostgreSQL is safe

DDL/constraints/locking/RLS and enum types can differ. For features like PostgreSQL RLS or partial indexes, test against the appropriate DBMS.

## 35. Concurrency tests: proving Java checks are insufficient

### 35.1. Two transactions creating duplicate references

```text
Start:
  No Order(tenant-A, PO-77)

Transaction T1:
  check absent
  insert

Transaction T2:
  check absent
  insert

Concurrent commits:
  only one should succeed with UNIQUE in place
```

Tests must coordinate timing with an appropriate latch/barrier, open independent transactions, and verify **committed DB state**, not just in-memory outcomes.

### 35.2. Two transactions editing the same Order

With `@Version` on Order:

- T1 reads version 3.
- T2 reads version 3.
- T1 updates and commits the new version.
- T2 updates based on the old state.

Expect optimistic conflict per provider semantics.

### 35.3. Permissions changing while a transaction is open

Test a membership being revoked while a user is submitting. Expected outcome depends on security policy: permission snapshot at request time or still valid at commit.

What matters is **defining the contract** and choosing matching locking/isolation/authorization mechanisms, rather than claiming `@Transactional` solves it automatically.

### 35.4. RLS and connection pool tests

If using PostgreSQL RLS:

- `tenant-A` transaction sees only A's rows.
- `tenant-B` transaction sees only B's rows.
- Missing tenant setting fails closed.
- Reusing a physical connection does not retain old tenant context.
- Queries outside expected transactions see no tenant rows.
- App role lacks `BYPASSRLS`/unnecessary special privileges.
- INSERT/UPDATE cannot move a row's `tenantId` contrary to policy.

## 36. Testing write paths that bypass JPA callbacks

Scenarios to test:

1. Persist/merge a managed entity via JPA.
2. JPQL bulk update.
3. Native SQL update.
4. JDBC batch import.
5. External writer/ETL.
6. Migration script altering records.
7. Admin tool.
8. Message consumer with untrusted payload.

### 36.1. Goal of testing

Not every path needs to use the exact same domain methods; however, **invariants declared as data that must never be violated** must have corresponding enforcement and verification.

### 36.2. Avoid pushing all rules into triggers unnecessarily

Database triggers can protect specialized invariants, yet increase debugging, versioning, and portability complexity. Use triggers when architecturally justified; never replace all application authorization with triggers lacking trusted user context.

### 36.3. Data imports must preserve tenant isolation

An import job permitted to write cross-tenant needs explicit scope, audit, and validation policies rather than accidentally being exempt from all checks.

## 37. Minimal threat modeling for JPA applications

A simple review can start with:

| Asset | Threat | Protection layer |
| --- | --- | --- |
| Other tenant's Orders | BOLA/IDOR | AuthZ + tenant-scoped query + RLS |
| Order–Customer relationship | Cross-tenant FK | Domain check + composite FK |
| Reference uniqueness | Concurrent duplicate | UNIQUE constraint |
| Total amount | Client edits price | DTO allowlist + server pricing + CHECK |
| Status workflow | Bypass submit/approve | Domain method + AuthZ + transaction |
| DB queries | Injection | Bind params + allowlist + least privilege |
| Sensitive info | Leaks from API/logs | Field authorization + redaction + encryption |
| Cache state | Stale/cross-tenant data | Cache keys/invalidation/tenant-safe cache config |
| Data export | Bulk exfiltration | Scoped query + quotas + audit |
| Migrations | Accidental DROP/ALTER | CI/CD controls + separate DB role + backup |
| Background import | Bypasses HTTP checks | Trusted identity + service policy + DB constraints |

### 37.1. One feature can have multiple assets and entrypoints

Do not test only REST endpoints. GraphQL, admin UI, scheduled jobs, listeners, event consumers, and direct SQL integrations all belong in the threat model if they read or write data.

### 37.2. Negative paths must be tested

An application may pass “alice views alice's Order” while failing “alice modifies bob's Order”. Security tests must check **what is forbidden**.

### 37.3. Observability and alerting

- Rate of unauthorized access attempts.
- Cross-tenant query anomalies.
- Unusual DB constraint violations.
- Query timeouts/large exports.
- Membership/role changes.
- RLS policy errors.
- High-privilege actions.
- Data export volumes.

Telemetry must avoid becoming a PII leak source.

## 38. Table for choosing the right protection layer

| Rule | Where to check early? | Where to enforce finally? |
| --- | --- | --- |
| Caller authenticated | Security filter/gateway | Never rely solely on DB row constraints |
| Actor may read Order | Resource authorization/query scoping | DB RLS if present |
| Actor may approve Order | Application policy/domain workflow | Possibly DB role/stored proc per threat model |
| Tenant in request is trusted | Security context resolution | RLS/composite FK where suitable |
| Reference non-blank | DTO + domain/Bean Validation | NOT NULL; additional CHECK if needed |
| Reference unique per tenant | Domain check for early error | `UNIQUE(tenant_id, reference)` |
| Same-tenant Customer | Service/domain | Composite FK |
| Quantity > 0 | DTO + entity constructor | `CHECK(quantity > 0)` |
| Do not exceed stock | Transactional service command | Atomic update/locking/protocol |
| Version not stale | Service/current state | `@Version` + provider/DB update condition |
| Deleted data hidden | Repository/API policy | RLS/view/retention policy per requirement |
| Nobody alters table schema | Deployment controls | DB GRANT/REVOKE |
| API hides PII | Response projection/redaction | Column/row privileges, encryption as needed |

The question is not “pick only one of the two”, but **whether multiple complementary mechanisms can and should protect it**.

## 39. Common design mistakes

### Mistake 1 — Treating authentication as authorization

A valid token does not grant permission for every Order ID.

### Mistake 2 — Using `tenantId` from request body as source of truth

Clients can change the target tenant themselves.

### Mistake 3 — Adding `@Valid` alone and trusting the data is safe

Bean Validation does not authenticate callers, resolve tenant permissions, or stop races.

### Mistake 4 — Assuming `@Column(unique=true)` means the DB constraint is deployed

Migrations might not have created the actual unique index/constraint.

### Mistake 5 — Only SELECTing to check reference existence before INSERT

Two transactions can still both observe it absent.

### Mistake 6 — Using only `FK(customer_id)` in shared-schema multi-tenancy

Does not prevent a `tenant-A` Order from referencing a `tenant-B` Customer.

### Mistake 7 — Treating FK as a user permission check

FKs care only about storage relationships, not whether the actor is authorized.

### Mistake 8 — Deserializing JSON directly into an entity and merging

Prone to mass assignment and unintended collection/tenant/status mutations.

### Mistake 9 — Checking permissions in the controller while batch jobs skip checks

Business operations get bypassed through another entrypoint.

### Mistake 10 — Authorizing the parent without checking child membership

Clients can send a line ID belonging to another Order.

### Mistake 11 — One endpoint filters by tenant while COUNT/export omits it

Can leak record counts, totals, or raw data.

### Mistake 12 — Concatenating JPQL strings from untrusted input

Injection risk; use `setParameter` for values.

### Mistake 13 — Trying to bind column names for dynamic sorting

Identifiers need allowlists/Criteria, not query parameter values.

### Mistake 14 — Putting authorization solely inside `@PreUpdate`

Bulk DML and external writers can bypass entity callbacks.

### Mistake 15 — Assuming `@Version` guards membership/role changes

Order's version does not monitor separate permission tables.

### Mistake 16 — Adding `@Transactional` and thinking all races disappear

Isolation and locking semantics must fit the specific invariant.

### Mistake 17 — RLS using session variables unreset on pooled connections

Tenant context can leak across requests.

### Mistake 18 — Enabling RLS while app role has `BYPASSRLS`

Row access policies can be bypassed.

### Mistake 19 — Setting tenant context from unverified input and trusting RLS

RLS cannot verify the authenticity of the setting's source.

### Mistake 20 — Treating soft delete as permanent data deletion

Rows remain in the database/backups and can be accessed by other SQL.

### Mistake 21 — Treating Base64 as encryption

Encoding provides no confidentiality.

### Mistake 22 — Encrypting a column and trusting UNIQUE on ciphertext to check plaintext

With randomized encryption, identical plaintext yields different ciphertexts.

### Mistake 23 — Logging SQL bind values containing tokens/PII

Observability becomes a leak vector.

### Mistake 24 — Returning raw SQL constraint exceptions to clients

Can expose DB structure or sensitive data.

### Mistake 25 — Runtime app using DBA privileges

An application bug can impact the entire schema.

### Mistake 26 — Not testing actual migration constraints

Java annotations look right while the real DB lacks the constraint.

### Mistake 27 — Using the same EntityManager to verify a DB round-trip

L1 cache can mask read/write bugs; verify in a fresh transaction/EM.

### Mistake 28 — Testing only the happy path

Misses tenant escapes, BOLA, duplicate races, and bulk bypasses.

### Mistake 29 — Assuming native SQL is automatically tenant-filtered

Unless a separate policy/layer applies, queries need explicit predicates or proper RLS.

### Mistake 30 — Optimizing performance by dropping permission checks

A faster query that leaks data is a severe security regression.

## 40. Practice exercises

### Exercise 1 — Authentication or authorization?

Alice has a valid token and calls GET on Bob's Order.

**Answer:** Authentication passes, yet object-level authorization must deny if Alice lacks permission.

### Exercise 2 — Bean Validation

Request has `customerId=202`, a positive Long, yet Customer belongs to `tenant-B`.

**Answer:** DTO validation may pass; the service must verify tenant/ownership, and a composite FK can protect storage relationships.

### Exercise 3 — DDL and `@Column`

Entity has `@Column(unique=true)`, but the database has not created a unique constraint.

**Answer:** Uniqueness is not guaranteed in the DB; migration and integration testing are required.

### Exercise 4 — Duplicate race

Two concurrent requests create the same `(tenantId, reference)`.

**Answer:** `UNIQUE(tenant_id, reference)` must enforce finality; Java checks are insufficient.

### Exercise 5 — NULL with CHECK

Database has `CHECK(total_amount >= 0)`, yet the column allows null.

**Answer:** `NOT NULL` is needed to forbid nulls; CHECK can let UNKNOWN pass.

### Exercise 6 — Cross-tenant structure

Order has `tenantId=A` and B's `customerId`.

**Answer:** Domain checks and a composite FK protect it; an FK on `customer_id` alone is insufficient.

### Exercise 7 — BOLA

Client alters `orderId` in the URL and the API returns another tenant's Order.

**Answer:** Object-level authorization bug; add tenant/resource scoping and proper permission checks.

### Exercise 8 — Child ID

URL is `/orders/100/lines/501`, yet Line#501 belongs to Order#200.

**Answer:** Verify parent-child membership in the query/service; never delete by line ID alone.

### Exercise 9 — Mass assignment

Payload sends `tenantId`, `status`, and `approvedByUserId` while updating reference.

**Answer:** DTO accepts only `reference`; never bind/merge arbitrary entity fields.

### Exercise 10 — JPQL injection

Repository concatenates `reference` directly into a JPQL query.

**Answer:** Use `:reference` + `setParameter` to bind the value.

### Exercise 11 — Sort injection

Request sends an arbitrary string as the ORDER BY column name.

**Answer:** Allowlist sort properties or use Criteria API; never concatenate raw identifiers.

### Exercise 12 — `@Version`

Actor's membership is revoked, yet Order's version did not change.

**Answer:** `@Version` on Order does not detect permission changes automatically; a separate policy/concurrency mechanism is needed.

### Exercise 13 — Bulk update

A JPQL bulk UPDATE edits all Orders without firing per-entity `@PreUpdate`.

**Answer:** Expected under bulk DML semantics; check authorization/domain policy beforehand and retain DB constraints.

### Exercise 14 — RLS

PostgreSQL has a policy on `app.tenant_id`, yet the app sets it directly from the JSON body.

**Answer:** Unsafe. Context must come from trusted identity; RLS cannot authenticate claims itself.

### Exercise 15 — Connection pooling

A connection retains a `tenant-A` session variable when returned to the pool.

**Answer:** Cross-tenant leak risk; use transaction-local scope or reliable reset and test reuse.

### Exercise 16 — RLS vs. FK

Orders has RLS, yet an Order still references another tenant's Customer.

**Answer:** RLS does not automatically enforce relational invariants; composite FKs and domain checks are needed.

### Exercise 17 — Auditing

Controller logs “approve started” while the transaction rolls back.

**Answer:** Request logs are not durable proof of approval; appropriate audit transaction/commit semantics are required.

### Exercise 18 — Soft delete

User requests deletion of personal data; the system only sets `deleted=true`.

**Answer:** Does not prove physical deletion/retention compliance; a concrete policy is required.

### Exercise 19 — Encryption

Email is encrypted randomly and `UNIQUE` is placed on the ciphertext.

**Answer:** Does not enforce plaintext uniqueness; a dedicated controlled indexing scheme is needed if business rules require it.

### Exercise 20 — Least privilege

Runtime application needs to write Orders, yet holds `DROP TABLE` privileges.

**Answer:** Narrow the DB role and separate the migration identity from the runtime identity.

## 41. Self-check questions

**1. What is application boundary protection responsible for?**

Authentication, authorization, input handling, query scoping, field allowlisting, and response safety.

**2. What are database constraints responsible for?**

Enforcing data constraints expressible at the storage and transaction level.

**3. Does authentication automatically grant permission on an entity ID?**

No.

**4. Does DTO `@Valid` check which tenant a Customer belongs to?**

Not automatically; corresponding logic/data checks are needed.

**5. Does an FK check user roles automatically?**

No.

**6. Does `@Column(nullable=false)` automatically alter the production schema?**

No, corresponding DDL/migrations are needed.

**7. Why is DB `UNIQUE` important under concurrency?**

Because check-before-insert can race.

**8. What does a composite FK help with in shared-schema multi-tenancy?**

Preventing references to a parent in another tenant when keys are designed properly.

**9. Why not trust `tenantId` in JSON?**

Clients can alter the target tenant themselves.

**10. What is BOLA/IDOR?**

Accessing an object by ID without checking permissions on that specific object.

**11. What is mass assignment?**

Letting external input affect internal/disallowed fields or relationships through overly broad binding/copying/merging.

**12. Why are command DTOs beneficial?**

They permit only defined fields and actions.

**13. What does parameter binding protect?**

It prevents untrusted values from altering query structure syntax/meaning.

**14. Can an ORDER BY column name be bound as a value?**

No; use an allowlist/Criteria.

**15. What does domain method `submit()` do?**

Protects business transitions and aggregate invariants.

**16. Does a domain method know whether the caller is authorized?**

Not automatically, unless supplied with context and appropriate policy.

**17. What does `@Version` protect?**

Stale managed entity updates under optimistic locking semantics.

**18. Does `@Version` on Order check the membership table?**

No.

**19. Does a bulk JPQL UPDATE invoke `@PreUpdate` on every entity?**

Not under standard entity-level lifecycle rules.

**20. Do DB constraints still apply to native SQL?**

Yes, if created and applicable to the corresponding DML.

**21. Is RLS part of standard Jakarta Persistence?**

No; it is a DBMS-specific feature.

**22. How do `USING` and `WITH CHECK` differ in PostgreSQL RLS?**

One restricts rows accessed/targeted, while the other checks new/updated rows against the policy.

**23. Why must setting tenant on pooled connections be handled carefully?**

Context can leak to another tenant's request if not scoped/reset properly.

**24. Does RLS verify the caller's JWT automatically?**

No.

**25. With RLS, is application authorization no longer needed?**

No. RLS is a supplementary layer; business permissions and trusted context remain necessary.

**26. What does least privilege mean?**

Granting only the DB privileges needed for each principal/use case.

**27. Should the runtime app hold DBA privileges?**

Normally no.

**28. Does soft delete remove rows from backups?**

No.

**29. Does encryption replace authorization?**

No.

**30. Is Base64 encryption?**

No.

**31. Which APIs need protection besides GET by ID?**

List, search, COUNT, aggregate, export, child endpoints, bulk mutations, and jobs.

**32. Why test against a real database?**

To verify constraints, transactions, and DB-specific features are truly enforced.

**33. What must RLS tests check regarding connection pools?**

That tenant context does not leak when physical connections are reused.

**34. Is a fast SQL query missing a tenant predicate a good optimization?**

No; it compromises confidentiality.

**35. What is the core rule to remember?**

Protect identity and permissions at the boundary, keep invariants in the domain, enforce data constraints in the database, and test every read/write path.

## 42. Integrated scenario: creating and submitting an Order safely

Business requirement:

> Alice in `tenant-A` creates an Order referencing Customer#101, then submits it. Order codes must be unique per tenant, Customer must belong to the same tenant, the Order must have at least one line, and only Alice or an authorized user may submit it.

### 42.1. Order creation flow

```text
POST /api/orders
      |
      v
Verify authentication token
      |
      v
Derive trusted tenant and actor
      |
      v
Validate CreateOrderRequest fields
      |
      v
BEGIN TRANSACTION
      |
      v
Find Customer with tenant scope
      |
      v
Verify Customer eligibility
      |
      v
Construct PurchaseOrder via factory
      |
      v
Add lines via domain methods
      |
      v
Check domain invariants
      |
      v
EntityManager.persist()
      |
      v
FLUSH / COMMIT
      |
      +-- FK / composite FK
      +-- UNIQUE tenant+reference
      +-- CHECK / NOT NULL
      +-- RLS if active
      |
      v
Return resource identity
```

### 42.2. Submit flow

```text
POST /api/orders/{id}/submit
      |
      v
Authenticate actor
      |
      v
BEGIN TRANSACTION
      |
      v
Load Order with tenant scope
      |
      v
Authorize ORDER_SUBMIT on this Order
      |
      v
Check current state/version
      |
      v
order.submit()
      |
      v
Dirty checking / optimistic update
      |
      v
DB constraints + transaction commit
      |
      v
Return success
```

### 42.3. Postconditions

After a successful commit:

- The Order belongs to `tenant-A`.
- The Customer reference matches the tenant in the DB.
- The reference is unique within `tenant-A`.
- Business state is an allowed state.
- The actor was approved by the authorization policy.
- No partial insert exists if the transaction rolls back.
- If two requests race, DB constraints/versioning protect the corresponding invariants.
- Query/read responses disclose no data from other tenants.

### 42.4. Mandatory negative tests

- Alice sends a Customer ID belonging to `tenant-B`.
- Alice sends `tenantId=B` in JSON.
- Alice uses an Order ID from `tenant-B`.
- Alice sends `status=APPROVED` in the create payload.
- Two concurrent requests create the same reference.
- A reader uses a JPQL query missing the tenant predicate.
- A native SQL path bypasses entity listeners.
- RLS transaction lacks the setting.
- Connection pool reuse between `tenant-A` and `tenant-B`.
- An Order has a child line pointing to another parent.
- A transaction edits a stale version.
- An export query forgets the tenant filter.

### 42.5. No single annotation solves everything

`@NotNull`, `@Valid`, `@Version`, and `@JoinColumn` are very helpful in JPA systems. Yet overall safety comes from:

```text
Trusted Identity
    + Authorization
    + Controlled Commands
    + Domain Invariants
    + Scoped Queries
    + Transactions/Locking
    + Database Constraints
    + Optional DB Access Policies
    + Tests and Observability
```

## 43. Conclusion

**Application boundary protection** and **actual data constraints** are two distinct layers of the same security and data-integrity strategy.

Most important principles:

1. **Authentication is not authorization.** Always verify permission on the specific resource, not only generic tokens/roles.
2. **Tenant must come from a trusted source**, never blindly from the request body.
3. **Use DTOs/commands limiting editable fields**, avoiding deserializing and merging untrusted full entity graphs.
4. **Keep business invariants in domain/application services** so controllers and background jobs share the same rules.
5. **Distinguish Bean Validation from database constraints.** `@NotNull`, `@Valid`, and `@Column` are not proof that the production DB has the proper FK/UNIQUE/CHECK.
6. **Create real FKs, UNIQUEs, CHECKs, and NOT NULLs in migrations.** Unique constraints are especially essential when concurrent transactions write.
7. **Design tenant-scoped composite FKs/uniques** when preventing cross-tenant references or code collisions.
8. **Parameterize query values and allowlist identifiers**, protecting both JPQL and native SQL.
9. **Do not put authorization only in JPA callbacks**, since bulk DML, native SQL, and external writers take other paths.
10. **Match `@Version`/atomic updates/locking to the exact invariant**, never assuming a single pre-check `SELECT` holds forever.
11. **RLS, database grants, and least privilege are supplementary defenses**, not replacements for trusted identity or business authorization.
12. **Be careful with RLS tenant context and connection pooling**; stale context can cause cross-tenant leaks.
13. **Do not treat soft delete, encryption, or audit logs as self-sufficient solutions** for retention, confidentiality, or authorization.
14. **Test both valid paths and forbidden paths**, including concurrency, bulk SQL, database constraints, tenant isolation, and multiple entrypoints.
15. **Preserve correctness when optimizing performance**: dropping permission checks or tenant predicates to save queries is not an improvement.

The ultimate goal is building a system where **users can only execute permitted actions, object graphs always obey business rules, and the database cannot store states violating invariants that have been translated into actual constraints**.
