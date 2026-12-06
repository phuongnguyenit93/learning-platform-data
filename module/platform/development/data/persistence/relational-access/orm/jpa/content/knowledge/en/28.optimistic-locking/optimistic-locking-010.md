# Passing Versions Across Application Boundaries to Detect Stale Data

A JPA application typically has multiple users, HTTP requests, and transactions operating concurrently on the same record. User A opens an order-editing screen and leaves it open for a few minutes; meanwhile User B updates the same order. When A clicks **Save** with data read earlier, the system needs to know this is an operation based on a **stale version** (*stale data*) so it does not silently overwrite B's change.

JPA provides **optimistic locking** through `@Version`. However, HTTP requests, web interfaces, and mobile apps do not live inside the same persistence context: seconds or hours can pass between reading data and submitting an edit. Therefore, the version must travel **across application boundaries** as part of the read/write contract.

There are two common designs:

- Return a `version` field in the **response DTO** and accept `expectedVersion` in the update request.
- Return an HTTP **`ETag`** and require the client to send **`If-Match`** on `PUT`/`PATCH`/`DELETE`.

In either approach, the backend **must not trust a client-supplied version blindly**. The backend must read the current entity, apply the appropriate version check, and let JPA perform optimistic locking on flush/commit. Version never replaces authorization, transactions, or validation.

Brief example:

```json
// GET /api/orders/100
{
  "id": 100,
  "status": "NEW",
  "note": "Deliver in the morning",
  "version": 7
}
```

After the user edits the note:

```json
// PATCH /api/orders/100
{
  "note": "Deliver after 15:00",
  "expectedVersion": 7
}
```

If the database is already at version 8, the API must report **conflict** instead of overwriting based on version 7.

> **Core idea:** `@Version` protects **transactions at the persistence layer**; `expectedVersion` or `If-Match` protects **the intent to edit data observed at an earlier point in time**. Combined properly, the application can clearly report "the data has changed, please reload or resolve the conflict" instead of causing a lost update.

This lesson belongs to the **Optimistic Locking** chapter of the **Data Persistence Relational Access ORM JPA** module. Examples use Jakarta Persistence, Spring transactions/REST where needed, and Java 17+ for `record`; the general principles apply equally to non-Spring applications.

---

## 1. The Multi-Request Data Editing Problem

Suppose `PurchaseOrder#100` has:

```text
id      = 100
status  = NEW
note    = "Deliver in the morning"
version = 7
```

Two users:

1. A opens the detail screen and receives version 7.
2. B also opens the screen and receives version 7.
3. B edits the note and saves successfully; version increases to 8.
4. A saves the stale form, still carrying version 7.
5. The backend must reject or ask A to resolve the conflict.

Timeline:

```mermaid
sequenceDiagram
    participant A as User A
    participant B as User B
    participant API as HTTP API
    participant DB as Database
    A->>API: GET /orders/100
    API->>DB: SELECT Order#100
    DB-->>API: note=old, version=7
    API-->>A: DTO version=7
    B->>API: GET /orders/100
    API-->>B: DTO version=7
    B->>API: PATCH expectedVersion=7
    API->>DB: UPDATE ... WHERE version=7
    DB-->>API: Updated; version=8
    API-->>B: 200 / version=8
    A->>API: PATCH expectedVersion=7
    API->>DB: Read current version=8
    API-->>A: 409 Conflict / stale data
```

If the server accepts only the new data without receiving a version, A can overwrite B's note without ever having seen the intervening change.

## 2. Two Kinds of "Stale Data" to Distinguish

**Stale edit / stale form**

The client opened a form at version 7; by the time it saves, the database has moved to version 8. Even if the transaction handling A's request begins **after B committed**, A is still submitting a decision based on stale data.

**Concurrent transaction conflict**

Two transactions concurrently read version 7 and both modify the entity. One transaction writes first and increments the version; the other detects the conflict during flush/commit.

Having `@Version` on the entity alone **is not always enough** to detect stale forms:

```text
10:00  A GET version 7
10:01  B UPDATE → version 8
10:05  A PATCH new note
10:05  Server find() → entity version 8
10:05  Server updates entity version 8 and commits
```

If A does not pass version 7, the server sees only the latest entity (version 8) and may update successfully. That is valid at the 10:05 transaction level, yet **fails to protect editing intent based on the 10:00 snapshot**.

Therefore, the application must **pass the version observed by the client**, not rely solely on an entity annotation.

## 3. How Does Optimistic Locking Work at the JPA Layer?

Entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @Column(name = "note")
    private String note;

    protected PurchaseOrder() {}

    public Long getVersion() { return version; }

    public void changeNote(String newNote) {
        this.note = newNote;
    }
}
```

A SQL UPDATE that the JPA provider **might** generate:

```sql
UPDATE purchase_orders
SET note = ?,
    version = 8
WHERE id = 100
  AND version = 7;
```

If the database no longer has a row matching `id=100 AND version=7`, the provider detects that the managed record is stale and may throw `OptimisticLockException`. In Spring, the error may be translated into an exception in the `OptimisticLockingFailureException` hierarchy.

**This is illustrative SQL**, not a fixed statement across every JPA provider. What matters is the mechanism of checking the revision and incrementing version when updating a managed entity.

### Three Components That Must Be Right

- Entity has `@Version` validly mapped.
- Transactions modify data through provider-managed lifecycle operations.
- Other write paths do not break the versioning policy (bulk JPQL/Criteria, native SQL, triggers, stored procedures).

If a writer outside JPA modifies the database without consistently updating the version, conflict detection can lose effectiveness.

## 4. Which Version Type Should Be Used?

For passing versions across APIs, `Long` is usually straightforward:

```java
@Version
private Long version;
```

Advantages:

- Exact comparison, free of timezone issues.
- Easy to represent as JSON numbers or opaque ETags.
- Included in standard version types since older JPA generations.
- Easy to write `WHERE version = :expectedVersion` conditions when compare-and-set is needed.

Allowed version types vary across specification versions:

| Specification | Portable Version Types |
|---|---|
| JPA 2.2, Jakarta Persistence 3.0–3.1 | `short/Short`, `int/Integer`, `long/Long`, `java.sql.Timestamp` |
| Jakarta Persistence 3.2 | The types above, plus `java.time.Instant`, `java.time.LocalDateTime` |

Timestamp versions can be used if supported by the runtime/spec and database, provided precision and timezone are preserved when serialized through JSON or ETags. Never use a timestamp truncated to seconds as `expectedVersion` if the database compares down to microseconds.

**A version is a concurrency token, not necessarily a display timestamp.** Keep `updatedAt` separately for UX.

## 5. Running Example Model

Let us define a purchase order entity:

```java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "note", length = 500)
    private String note;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public String getNote() { return note; }
    public Instant getUpdatedAt() { return updatedAt; }
    public Long getVersion() { return version; }

    public void changeNote(String newNote, Instant now) {
        this.note = newNote;
        this.updatedAt = now;
    }

    public void markPaid(Instant now) {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                "Only NEW orders can be paid"
            );
        }
        this.status = OrderStatus.PAID;
        this.updatedAt = now;
    }
}
```

Enum:

```java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

Illustrative DDL:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(60) NOT NULL,
    status VARCHAR(20) NOT NULL,
    note VARCHAR(500),
    updated_at TIMESTAMP NOT NULL,
    version BIGINT NOT NULL
);
```

DDL and Java ID generation strategies should be adapted to the target database/dialect. Throughout this lesson, `version` is assumed to be managed by the **JPA provider**, not incremented directly by business methods.

### Why Is `tenantId` Included?

Updating strictly by ID while omitting tenant/authorization checks can modify another user's data. Version checks **revision only**, not **access permissions**. Every real command requires proper read/write scoping.

## 6. What Is an "Application Boundary"?

A layered system:

```text
Browser / Mobile client
      |
      | HTTP + JSON + ETag
      v
REST Controller / API Gateway
      |
      | DTO / Command carrying expectedVersion
      v
Application Service
      |
      | Transaction + domain operation
      v
Repository / EntityManager
      |
      | Managed entity @Version
      v
Database
```

The version traverses:

1. Database → JPA managed entity.
2. Entity → read DTO.
3. Read DTO → HTTP response.
4. Client stores the version token of the snapshot it saw.
5. Client → write DTO / HTTP `If-Match`.
6. Controller → service command.
7. Service compares `expectedVersion` against current version.
8. JPA performs final optimistic lock verification on flush/commit.

**Never expose managed entities directly over HTTP** letting the client dictate every field to merge. DTOs allow independent control over inputs, outputs, versions, and permissions.

## 7. Designing a Read DTO Carrying Version

Response DTO example:

```java
import java.time.Instant;

public record OrderEditView(
    Long id,
    OrderStatus status,
    String note,
    Instant updatedAt,
    Long version
) {}
```

When reading the entity:

```java
private static OrderEditView toEditView(PurchaseOrder order) {
    return new OrderEditView(
        order.getId(),
        order.getStatus(),
        order.getNote(),
        order.getUpdatedAt(),
        order.getVersion()
    );
}
```

JSON might look like:

```json
{
  "id": 100,
  "status": "NEW",
  "note": "Deliver in the morning",
  "updatedAt": "2026-04-10T09:00:00Z",
  "version": 7
}
```

**Version is returned because the client will perform a subsequent write.** If an endpoint is read-only with no editing workflow, exposing version is not strictly required.

Do not confuse:

- `id` = order identifier.
- `updatedAt` = timestamp for UI/audit.
- `version` = revision for optimistic concurrency checking.

## 8. Update Request DTO: Use the Name `expectedVersion`

A command:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record ChangeOrderNoteRequest(
    @NotBlank String note,
    @NotNull Long expectedVersion
) {}
```

Naming it `expectedVersion` makes clear:

- The client is **not asking the server to set version to 7**.
- The client says "I read version 7; update only if this still holds."
- The new version is generated by the provider after a successful UPDATE.

Do not design APIs like:

```json
{
  "id": 100,
  "note": "Deliver after 15:00",
  "version": 999
}
```

and blindly copy `version=999` onto the managed entity. Version must be provider-managed.

### Why Not `newVersion`?

The name `newVersion` suggests the client decides the future revision. Names like `expectedVersion`, `baseVersion`, or `ifVersion` are usually clearer.

## 9. The Read–Edit–Save Workflow

A proper workflow:

```mermaid
flowchart TD
    A[GET resource] --> B[Server returns DTO + current version]
    B --> C[Client saves draft + expectedVersion]
    C --> D[PATCH/PUT carrying expectedVersion]
    D --> E[Authorization + input validation]
    E --> F[Load current managed entity]
    F --> G{currentVersion == expectedVersion?}
    G -->|No| H[409 Conflict / stale edit]
    G -->|Yes| I[Apply business operation to entity]
    I --> J[JPA flush and check @Version]
    J --> K{Optimistic conflict?}
    K -->|Yes| L[Rollback + report conflict]
    K -->|No| M[Commit + return new version]
```

Often overlooked point: **checking `currentVersion` in the service and checking `@Version` at the database layer are two distinct layers**; neither should be omitted if the API aims to guard against both stale edits and concurrent updates.

## 10. Example Service Updating with Version from DTO

Using `EntityManager` inside a Spring service. Each command receives a trusted tenant from the authentication layer rather than accepting an arbitrary tenant from the request body.

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityNotFoundException;
import jakarta.persistence.PersistenceContext;
import java.time.Clock;
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    @PersistenceContext
    private EntityManager em;

    private final Clock clock;

    public OrderApplicationService(Clock clock) {
        this.clock = clock;
    }

    @Transactional(readOnly = true)
    public OrderEditView getForEdit(long id, String tenantId) {
        PurchaseOrder order = findVisibleOrder(id, tenantId);
        return toView(order);
    }

    @Transactional
    public OrderEditView changeNote(
            long id,
            String tenantId,
            ChangeOrderNoteRequest request) {

        PurchaseOrder order = findVisibleOrder(id, tenantId);

        if (!Objects.equals(
                order.getVersion(),
                request.expectedVersion())) {
            throw new StaleOrderException(
                "Order has changed since it was loaded"
            );
        }

        order.changeNote(request.note(), clock.instant());

        // Optional as needed: force optimistic check
        // before building the response DTO inside the method.
        em.flush();

        return toView(order);
    }

    private PurchaseOrder findVisibleOrder(
            long id, String tenantId) {

        return em.createQuery(
            """
            select o
            from PurchaseOrder o
            where o.id = :id
              and o.tenantId = :tenantId
            """,
            PurchaseOrder.class
        )
        .setParameter("id", id)
        .setParameter("tenantId", tenantId)
        .getResultStream()
        .findFirst()
        .orElseThrow(EntityNotFoundException::new);
    }

    private OrderEditView toView(PurchaseOrder o) {
        return new OrderEditView(
            o.getId(),
            o.getStatus(),
            o.getNote(),
            o.getUpdatedAt(),
            o.getVersion()
        );
    }
}
```

Business exception:

```java
public class StaleOrderException extends RuntimeException {

    public StaleOrderException(String message) {
        super(message);
    }
}
```

### Understanding This Code Properly

- `findVisibleOrder(...)` enforces **ID and tenant** directly in the query.
- `Objects.equals` safely compares nullable wrappers; the request itself must be validated so `expectedVersion` is non-null.
- `changeNote(...)` modifies business fields without **modifying version**.
- `em.flush()` makes the provider emit SQL and run the optimistic check; **it does not commit the transaction**.
- The transaction can still fail at commit for other reasons.
- The Spring transaction interceptor commits only after the transactional method finishes through the proxy.
- Exceptions propagate outside the transaction boundary so rollback executes properly.

If authorization rules go beyond tenant scoping, enforce user permissions in the service/domain accordingly. Do not treat a tenant query filter as full authorization in every application.

## 11. Why Not Merely Compare `expectedVersion` and Call `save()`?

An anti-pattern:

```java
PurchaseOrder current = repository.findById(id)
    .orElseThrow();

if (Objects.equals(
        current.getVersion(), expectedVersion)) {
    // "Version matched, so surely nobody else changed it."
}

current.changeNote(newNote, Instant.now());
repository.save(current);
```

A read-time comparison reflects only a single **point in time**. Another transaction can commit **after the comparison and before flush**.

When the entity has `@Version` and writes go through the managed lifecycle, the provider performs the final check at the database. Therefore do not hand-write a SQL UPDATE filtering only by ID while trusting an earlier Java `if`.

### Race Timeline

```text
T1: SELECT version=7
T1: if (expectedVersion==7) → true

T2: UPDATE ... WHERE version=7 → version=8, commit

T1: attempts UPDATE ... WHERE version=7
    → 0 rows / OptimisticLockException
```

Here, T1's Java check **passed**, yet JPA optimistic locking still detects that T2 updated first.

This is the key reason to keep both **compare-before-edit** and **`@Version`-at-flush**.

## 12. Why `em.flush()` Is Not `commit()`

`flush()` synchronizes persistence context changes to the database within an active transaction. It helps surface many errors earlier, including optimistic version conflicts, yet:

- It does not commit the transaction.
- It does not guarantee durability.
- It does not make changes visible to other transactions on its own.
- It may flush **multiple managed entities**, not only the Order being edited.
- Additional errors can still occur at commit.
- Transaction or commit exceptions must be handled at the appropriate boundary.

For services returning a DTO with the new version, `em.flush()` helps populate the entity's updated revision before mapping the result. With **database-generated version** strategies, verify how the provider refreshes generated values.

Never return HTTP success merely because `flush` ran, before the transaction actually commits.

## 13. What Should the Post-Update Response Contain?

A successful response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": 100,
  "status": "NEW",
  "note": "Deliver after 15:00",
  "updatedAt": "2026-04-10T09:10:00Z",
  "version": 8
}
```

The client must replace its stored version with the new version.

If the operation returns no body, it can return `204 No Content`; however, if the client continues editing, the server should provide a way to obtain the new version, such as an `ETag` response header or re-GETting the resource.

**Do not keep `expectedVersion=7`** for the next update after saving successfully and receiving version 8. If the client keeps sending version 7, it creates a conflict against its own edit.

## 14. Handling Stale Versions with HTTP 409 Conflict

For APIs carrying `expectedVersion` in JSON, a typical response is:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "STALE_ORDER",
  "message": "Order has been modified. Please reload the data.",
  "resourceId": 100
}
```

`409 Conflict` generally fits when a business operation conflicts with the resource's current state without using an HTTP conditional header.

Never return `500 Internal Server Error` for an anticipated concurrency conflict; it is a normal client-handled outcome.

### Do Not Disclose Version or Current Data Beyond Access Rights

If a user lacks access to `Order#100`, the error response must not reveal:

- Whether that order exists in another tenant.
- Its current version.
- New note contents.
- Who modified it last.

Evaluate authorization and visibility before deciding to return detailed stale information.

## 15. How Should the UI Handle 409?

A practical UX:

1. Keep the user's in-progress draft; **do not wipe the form**.
2. Display a message: "Data changed since you opened this screen."
3. Let the user fetch the latest version from the server.
4. Show changed fields side by side if supported.
5. Let them keep the current version, apply some of their changes, or re-edit.
6. Submit a new request carrying the version of the record **the user actually viewed and confirmed**.

Never automate:

```text
Receive 409 → GET new version → swap expectedVersion →
re-PATCH old draft → without asking the user
```

because doing so can erase someone else's changes, defeating stale-edit prevention.

**A blind retry with the new version is not conflict resolution.**

## 16. Three Conflict-Handling Strategies

| Strategy | Description | When Appropriate |
|---|---|---|
| **Reject and refresh** | Report stale, ask to reload | Simple forms, critical data |
| **Manual merge** | Compare current and draft, let user decide | Document editing, multi-field forms |
| **Controlled automatic merge** | Merge only independent changes under strict domain rules | Collaborative features or commutative commands |

If two users edit independent fields, automatic merging can sometimes make sense; yet you must verify the merge policy preserves invariants.

For example:

- A modifies `shippingAddress`.
- B modifies `internalNote`.
- Server can merge if the fresh version is read, both fields are independent, and user/API contracts allow it.

However:

- A modifies total amount.
- B modifies payment status.

You cannot assume these two changes are independent.

## 17. What Extra Data Should the Server Return on Conflict?

Some APIs return:

```json
{
  "code": "STALE_ORDER",
  "message": "Data has been updated",
  "clientVersion": 7,
  "currentVersion": 8
}
```

`currentVersion` can be included if the client **is authorized to view** the resource. Even then, version numbers alone are not enough for manual merging; the client can issue a fresh GET.

Avoid embedding the entire current entity in error responses because:

- It can leak sensitive data.
- Error schemas become complex.
- The new version might already change again afterward.
- It can complicate caching/ETag contracts.

An API may simply return a stable error code and link/resource ID to GET again under current permissions.

---

## 18. HTTP ETag: A Standard Way to Pass Versions at the REST Boundary

HTTP defines **entity tags** for conditional requests. A server can return:

```http
GET /api/orders/100

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-100-v7"

{
  "id": 100,
  "status": "NEW",
  "note": "Deliver in the morning"
}
```

When the client updates:

```http
PATCH /api/orders/100
If-Match: "order-100-v7"
Content-Type: application/json

{
  "note": "Deliver after 15:00"
}
```

The server executes the request only when the `If-Match` precondition matches the resource's **current representation validator**.

If the resource changed:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json

{
  "code": "PRECONDITION_FAILED",
  "message": "Resource has changed since last read"
}
```

**`ETag` is not a JPA annotation.** It is an HTTP representation validator. An API can construct ETags from `@Version` when the versioning policy covers all changes to that representation.

## 19. `If-Match` and `If-None-Match` Are Not the Same

Two commonly confused HTTP headers:

| Header | Typical Meaning | Use Case |
|---|---|---|
| `If-Match` | Execute only if current validator matches | Prevent overwriting stale data on `PUT`/`PATCH`/`DELETE` |
| `If-None-Match` | Execute only if current validator **does not match** | Cache revalidation on `GET`, conditional create |

For updates based on a read version, the primary header is:

```http
If-Match: "order-100-v7"
```

A `GET` with `If-None-Match` may receive `304 Not Modified` if the representation has not changed; that is **cache validation**, not proof that "the client holds a write lock."

Never use a `304` GET result as a substitute for `If-Match` on a subsequent write request.

## 20. Common HTTP Status Codes

| Scenario | Common Status |
|---|---:|
| Successful GET | `200 OK` |
| Successful PATCH/PUT with body | `200 OK` |
| Successful UPDATE without body | `204 No Content` |
| JSON `expectedVersion` is stale, no HTTP precondition used | `409 Conflict` |
| `If-Match` fails HTTP precondition | `412 Precondition Failed` |
| API requires conditional request but client omitted precondition | `428 Precondition Required` |
| Syntactically invalid body/header | `400 Bad Request` |
| Resource missing / not visible per policy | `404 Not Found` or matching access-control mechanism |
| Unauthorized / forbidden | `403 Forbidden` when policy allows disclosure |
| Input violates business rules | `400`/`422`/`409` per contract |

Do not map every optimistic lock failure to `500`. Equally, do not assume every `PersistenceException` is stale data: constraint violations, connection errors, and transaction failures require different handling.

## 21. Where Do 409 and 412 Differ?

**409 Conflict** typically describes an application-level conflict with resource state, especially when clients pass `expectedVersion` in the JSON body.

**412 Precondition Failed** has formal HTTP semantics: the request supplied a precondition such as `If-Match`, and that condition failed.

Example:

```http
PATCH /api/orders/100
If-Match: "order-100-v7"
```

Current ETag = `"order-100-v8"` ⇒ `412`.

If the API **does not** use HTTP preconditions and accepts only JSON `expectedVersion` on conflict ⇒ `409` is the common choice.

There is no universal rule saying "every optimistic locking exception must always return 409" regardless of whether `If-Match` was used. Choose according to your REST contract and precondition semantics.

## 22. 428 Precondition Required When Version Must Be Mandatory

If an API enforces "all updates must be conditional writes":

```http
PATCH /api/orders/100
Content-Type: application/json

{"note":"Deliver after 15:00"}
```

without `If-Match`, the server can return:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/json

{
  "code": "PRECONDITION_REQUIRED",
  "message": "Fetch the resource and send a valid If-Match"
}
```

An API relying solely on JSON `expectedVersion` can return `400` when the required field is omitted. `428` specifically matches HTTP conditional request design.

Never silently default `expectedVersion` to the current database version when a precondition is missing. Doing so converts stale edits into blind overwrites.

## 23. Strong ETag and Weak ETag

HTTP ETags come in two forms:

**Strong:**

```http
ETag: "order-100-v7"
```

**Weak:**

```http
ETag: W/"order-100-v7"
```

For **`If-Match`**, HTTP mandates **strong comparison**. A weak ETag fails strong comparison even if its opaque tag text matches.

Therefore, when using ETag for conditional updates:

- Use a **strong ETag** matching representation semantics.
- Do not send `W/"..."` in `If-Match` expecting it to match strong tags.
- Do not strip the `W/` prefix arbitrarily inside parsers.
- Do not replace HTTP ETags with invalid syntax like unquoted `"version=7"`.

If supporting both `GET` caching and conditional writes with the same ETag, design a validator valid for both use cases.

## 24. Can `@Version` Be Used to Build a Strong ETag?

**Conditionally, yes.**

An entity version can serve as an ETag if every change affecting the resource's **representation** updates the ETag appropriately, and representation rules never allow two materially distinct responses to share the same strong validator.

For example, order JSON contains:

```json
{
  "id": 100,
  "status": "NEW",
  "note": "Deliver in the morning",
  "version": 7
}
```

If `status`, `note`, and every field in the representation change only through mechanisms guaranteed to increment root `Order.version`, a tag like `"order-100-v7"` is a viable option.

**However, if the response also contains:**

```json
{
  "id": 100,
  "version": 7,
  "customerName": "An",
  "latestShipment": "In transit"
}
```

and Customer/Shipment updates **without incrementing `Order.version`**, the JSON representation can change while the ETag stays `"order-100-v7"`. The tag then ceases to accurately reflect representation changes under strong-validator semantics.

Solutions:

- Keep resource representations scoped strictly to state covered by the root version.
- Compute the ETag from a hash of the canonicalized actual representation.
- Combine relevant component versions so every representation change is reflected.
- Use a separate validator for read representations alongside `expectedVersion` for aggregate writes.
- Do not label a tag "strong" merely by omitting `W/`; semantics determine validity.

**A JPA entity version is not automatically a valid strong ETag for every JSON view.**

## 25. An ETag Is Not an Authorization Token

A client may observe:

```http
ETag: "order-100-v7"
```

Yet that does not prove the client:

- Is authorized to update `Order#100`.
- Belongs to the owning tenant.
- Is allowed to transition status from `NEW` to `PAID`.
- Has access to other sensitive data.
- Is allowed to use another user's cursor/version.

**Version and ETag identify state only**; they grant no permissions.

On every write request, the server must still authenticate the user/tenant and verify domain authorization. Never accept `tenantId` from the request body and trust it as the caller's tenant.

## 26. ETag Structure and Information Disclosure

A simple ETag:

```http
ETag: "order-100-v7"
```

exposes the ID and version number. Many APIs accept this, yet if policy requires unguessable tokens, an opaque signed/hashed token can be designed.

Avoid misconceptions like:

- "Base64 is security."
- "If an ETag isn't guessable, we can skip authorization."
- "A validly signed ETag means the client still has permissions."

Even an opaque ETag **never replaces** authorization. If signing tokens, define key lifecycle, expiration/versioning if applicable, and replay/concurrency handling.

## 27. HTTP `If-Match` Can Be a List of Tags

HTTP permits `If-Match` with multiple entity tags or a wildcard:

```http
If-Match: "order-100-v7", "order-100-v8"
```

Or:

```http
If-Match: *
```

Semantics:

- List: the precondition passes if **at least one strong ETag** matches the current validator.
- `*`: requires the target resource to have any current representation (existence check), **not** a specific exact version.

If your API mandates an *exact revision token* to guard against stale edits, define in your contract whether tag lists/`*` are accepted, and avoid parsers that silently "grab the first version number."

A learning example may restrict an endpoint to **a single strong tag**, provided it documents that restriction as a **subset API contract** and handles other HTTP preconditions per policy rather than presenting a toy parser as a general HTTP parser.

## 28. What Happens If the Resource No Longer Exists?

When a client sends:

```http
PATCH /api/orders/100
If-Match: "order-100-v7"
```

but the resource was deleted, there is no current representation for the tag to match. Under HTTP conditional semantics, `If-Match` fails; the response may be `412` depending on precondition handling. The API must also specify behavior for resources invisible due to authorization.

**Never accidentally disclose the existence of another tenant's resource** through divergent error responses. Access control policy and HTTP semantics must be designed together.

---

## 29. REST Controller for JSON `expectedVersion`

A simple Spring controller:

```java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderApplicationService orders;
    private final TenantContext tenantContext;

    public OrderController(
            OrderApplicationService orders,
            TenantContext tenantContext) {
        this.orders = orders;
        this.tenantContext = tenantContext;
    }

    @GetMapping("/{id}")
    public OrderEditView get(@PathVariable long id) {
        return orders.getForEdit(
            id, tenantContext.currentTenantId()
        );
    }

    @PatchMapping("/{id}/note")
    public OrderEditView changeNote(
            @PathVariable long id,
            @Valid @RequestBody ChangeOrderNoteRequest request) {

        return orders.changeNote(
            id,
            tenantContext.currentTenantId(),
            request
        );
    }
}
```

`TenantContext` is an **assumed** application adapter obtaining the tenant from the authenticated identity/security context. It is not a built-in standard JPA/Spring interface.

The controller never reads `tenantId` from the request body as a source of truth.

### Where Should the Transaction Live?

- Controller handles HTTP, mapping, and security context.
- Application service owns transactions, domain mutations, and preconditions.
- Repository/`EntityManager` handles persistence.
- Error handler translates conflicts into HTTP responses **after transaction rollback**.

Do not scatter persistence/commit logic directly inside controllers just to reduce class count.

## 30. Handling Exceptions Outside the Transaction

When a request is stale before entity mutation, we throw:

```java
throw new StaleOrderException(
    "Order has changed since it was loaded"
);
```

And when a race causes conflict at flush/commit, the provider may throw:

```java
jakarta.persistence.OptimisticLockException
```

or Spring translates it to:

```java
org.springframework.dao.OptimisticLockingFailureException
```

A `@RestControllerAdvice`:

```java
import jakarta.persistence.OptimisticLockException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public class ConflictHandler {

    public record ErrorBody(
        String code,
        String message
    ) {}

    @ExceptionHandler(StaleOrderException.class)
    public ResponseEntity<ErrorBody> stale(
            StaleOrderException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ErrorBody(
                "STALE_ORDER",
                "Data has changed. Please reload."
            ));
    }

    @ExceptionHandler({
        OptimisticLockException.class,
        OptimisticLockingFailureException.class
    })
    public ResponseEntity<ErrorBody> optimisticFailure(
            RuntimeException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ErrorBody(
                "OPTIMISTIC_LOCK_CONFLICT",
                "Concurrent update detected. Please reload and try again."
            ));
    }
}
```

Exact exception handling depends on Spring/provider versions and exception wrapping. In real applications, verify translation chains, transactional proxies, and handler mappings.

**Why does the error handler sit outside the transactional method?**

Once `OptimisticLockException` occurs, the transaction may already be rollback-only/aborted. Catching it inside the service and trying to continue editing/committing in that transaction is dangerous. Letting the transaction boundary complete rollback before converting errors into responses is much cleaner.

## 31. When to Return 412 Instead of 409 in the Controller?

If an endpoint uses HTTP `If-Match`, define a dedicated domain exception:

```java
public class PreconditionFailedException
        extends RuntimeException {
    public PreconditionFailedException() {
        super("If-Match did not match current representation");
    }
}
```

Error handler:

```java
@ExceptionHandler(PreconditionFailedException.class)
@ResponseStatus(HttpStatus.PRECONDITION_FAILED)
public ErrorBody preconditionFailed() {
    return new ErrorBody(
        "PRECONDITION_FAILED",
        "Resource has changed. Please reload."
    );
}
```

The snippet above sits inside a controller advice assuming `ErrorBody` and corresponding imports exist.

If a request carried `If-Match` and the database detected an optimistic conflict **after** the server passed the precondition check, map the error according to HTTP conditional semantics and your architecture. Most APIs use `412` for stale `If-Match` operations, while `409` remains suitable for precondition-independent domain conflicts.

**Never force a single HTTP status for every conflict regardless of the API contract.**

## 32. Example: Generating ETag on GET

A Spring REST controller can build a tag from the view when all representation changes increment the version:

```java
@GetMapping("/{id}/edit-view")
public ResponseEntity<OrderEditView> getEditView(
        @PathVariable long id) {

    OrderEditView view = orders.getForEdit(
        id, tenantContext.currentTenantId()
    );

    String etag = "\"order-" + view.id()
        + "-v" + view.version() + "\"";

    return ResponseEntity.ok()
        .eTag(etag)
        .body(view);
}
```

Spring `ResponseEntity` supports setting ETag; the example uses a quoted string following HTTP syntax.

**This tag format suits a representation depending solely on Order's version.** If the view also includes Customer, Shipping, or external aggregate fields, revisit strong ETag rules from section 24.

### GET 200 Returning Both Version and ETag

You can return **both**:

- `version` in the DTO for JSON `expectedVersion` commands.
- `ETag` for HTTP `If-Match`.

However, if an API supports both write mechanisms, define which one is authoritative and what happens if they disagree. Do not accept `expectedVersion=7` in the body alongside `If-Match` v8 and silently pick one.

## 33. Controller Handling `If-Match`: Separate Parsing from Business Service

Endpoint contract example:

```http
PATCH /api/orders/100/note
If-Match: "order-100-v7"
Content-Type: application/json

{"note":"Deliver after 15:00"}
```

Inside the controller:

```java
@PatchMapping("/{id}/note")
public ResponseEntity<OrderEditView> updateWithIfMatch(
        @PathVariable long id,
        @RequestHeader("If-Match") String ifMatch,
        @RequestBody ChangeNoteOnlyBody body) {

    long expectedVersion =
        etagService.requireSingleStrongOrderTag(
            id, ifMatch
        );

    ChangeOrderNoteRequest cmd =
        new ChangeOrderNoteRequest(
            body.note(), expectedVersion
        );

    OrderEditView updated = orders.changeNote(
        id, tenantContext.currentTenantId(), cmd
    );

    return ResponseEntity.ok()
        .eTag(etagService.formatOrderTag(
            updated.id(), updated.version()
        ))
        .body(updated);
}
```

Here:

- `ChangeNoteOnlyBody` is a DTO holding field `note`.
- `etagService` is an **assumed application component** implemented to parse/validate/format per contract.
- `requireSingleStrongOrderTag` accepts only a single strong tag under the endpoint's contract, not a full general-purpose HTTP `If-Match` parser.
- If the client sends a non-matching `If-Match`, the service raises precondition failure or stale conflict per policy.
- Validate `body.note()` and update permissions.

This illustrates **separation of responsibilities**, not a standalone copy-paste snippet without its supporting classes.

### Why Not Parse Using `split("-")`?

An ETag may contain various HTTP-permitted characters, format revisions, or multiple tags. A naive hyphen-splitting parser breaks easily. Use a clearly versioned format and a dedicated parser checking syntax, resource prefix, numeric parsing, overflow, and weak tags.

Never take an ETag from `Order#100` and accept it for `Order#200` just because both happen to have `version=7`. Tokens must be bound to the exact resource/representation.

## 34. `If-Match` Alongside Body Version: Avoid Ambiguous Contracts

Suppose a client sends:

```http
If-Match: "order-100-v8"
Content-Type: application/json

{
  "note": "Deliver after 15:00",
  "expectedVersion": 7
}
```

Three design options exist:

1. **Accept `If-Match` only**: omit `expectedVersion` from the body.
2. **Accept `expectedVersion` only**: do not use `If-Match` as write precondition.
3. **Allow both but require exact agreement**: otherwise reject the request.

Any choice can be justified, provided it is clearly documented. Never silently favor `If-Match` on endpoint A and body version on endpoint B.

The fewer version sources needing synchronization, the fewer bugs arise.

## 35. Client State: Store Version Together with the Snapshot

In the frontend:

```text
orderDraft = {
  id: 100,
  note: "Deliver in the morning",
  baseVersion: 7
}
```

When the user edits the `note` field:

```text
orderDraft = {
  id: 100,
  note: "Deliver after 15:00",
  baseVersion: 7
}
```

**Never increment `baseVersion` while the user types.** The version must reflect the server snapshot the form is based upon.

After a successful PATCH:

```text
serverResponse.version = 8

orderDraft.baseVersion = 8
orderDraft.note = serverResponse.note
```

On 409/412:

- Keep the draft.
- Do not swap the version to v8 and immediately resend.
- GET the new record and present conflict resolution UX.
- Issue a new command with v8 only after the user or merge policy approves changes against the fresh data.

## 36. Multiple Tabs and Offline Clients

Versions matter especially when:

- A user opens two browser tabs on the same record.
- A mobile app operates over flaky networks.
- A user leaves a form open for a long time before returning.
- A background job updates the record.
- Microservices write to a shared database.
- User A edits from a laptop while B edits from a phone.

For example, tab 1 saves v8 while tab 2 still holds v7. When tab 2 submits PATCH, the server rejects it—without needing to share a Java transaction or persistence context across tabs.

**Never omit `expectedVersion` assuming "the form stays open only a few seconds."** Two requests can be milliseconds apart and still collide.

## 37. Why Not Hold a Database Transaction Open for the Entire Editing Session?

A flawed design:

```text
GET edit form
  BEGIN transaction
  hold EntityManager and DB locks open for 10 minutes
PATCH form
  COMMIT
```

Holding long transactions across multiple HTTP requests causes:

- Long-lived connections and lock retention.
- Increased contention.
- Frequent timeouts.
- Poor scalability across users.
- Complex distributed/session recovery failures.

The proper design is typically:

```text
GET request:
  short transaction → return DTO + version → close

User editing time:
  no long DB transaction held

PATCH request:
  new transaction → check expectedVersion
  → update managed entity → commit or roll back
```

This is optimistic concurrency fitted to a **long-running business conversation** spanning multiple requests, without holding long-running physical transactions.

## 38. `@Version` and `@UpdateTimestamp` Serve Different Purposes

An entity:

```java
@Version
private Long version;

private Instant updatedAt;
```

assigns two distinct roles:

- `version` handles optimistic locking.
- `updatedAt` handles auditing and display.

A provider such as Hibernate offers `@UpdateTimestamp` for audit columns, yet it **does not replace `@Version`** unless mapped with appropriate version semantics.

Never compare a client `updatedAt` formatted to minutes:

```text
"2026-04-10 09:10"
```

as a version when the DB stores microseconds and multiple updates can occur within the same minute.

**An exact version number preserves fidelity across APIs better than formatted display timestamps.**

## 39. Stale Data Inside the Persistence Context, Not Just from Clients

Besides stale edits across HTTP boundaries, stale data can occur inside a JPA persistence context.

Suppose:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 100L);

// Within the same transaction, bulk JPQL or native SQL
// updates row 100 in the database.
```

After the bulk update, `order.getVersion()` may still hold the old version in Java because bulk DML does not automatically update all managed entity instances.

If the server reads `currentVersion` from that stale object to validate a request, it can draw the wrong conclusion.

Workflow solutions:

- Avoid mixing bulk DML and managed entity state for the same row.
- Flush pending changes before bulk statements.
- Refresh/reload/clear while accounting for pending changes.
- Ensure all write paths follow the same version policy.
- Query/load cleanly when the transaction needs current data.

Never assume a second `find()` inside the same `EntityManager` always hits the database; the first-level cache may return the same instance.

## 40. Every Transaction Can Still Hit an Optimistic Conflict

Even when a request sends the valid `expectedVersion` and the service loads the latest managed entity, another transaction can still write before the service commits.

With two concurrent requests:

```text
Request A: expectedVersion=7
Request B: expectedVersion=7

A reads current v7
B reads current v7

A changes note
B changes note

A UPDATE ... WHERE version=7 → v8
B UPDATE ... WHERE version=7 → 0 rows → conflict
```

If there were only a Java `if (version == expectedVersion)` followed by a SQL UPDATE filtered solely by ID, both requests could pass the check and the second would overwrite the first.

**Keep version verification inside the database WHERE clause** via managed JPA `@Version` or explicit compare-and-set SQL.

---

## 41. Direct Updates via JPQL Bulk UPDATE: A Special Case

Some services want to avoid loading an entity for a very simple update. You can use compare-and-set with a numeric version:

```java
@Modifying
@Query("""
    update PurchaseOrder o
       set o.note = :note,
           o.updatedAt = :now,
           o.version = o.version + 1
     where o.id = :id
       and o.tenantId = :tenant
       and o.version = :expectedVersion
    """)
int changeNoteIfVersion(
    @Param("id") Long id,
    @Param("tenant") String tenant,
    @Param("expectedVersion") Long expectedVersion,
    @Param("note") String note,
    @Param("now") Instant now
);
```

SQL idea:

```sql
UPDATE purchase_orders
   SET note = ?,
       updated_at = ?,
       version = version + 1
 WHERE id = ?
   AND tenant_id = ?
   AND version = ?;
```

Outcome:

- `affectedRows == 1`: one row matching the precondition was updated.
- `affectedRows == 0`: row missing, wrong tenant, or wrong version.
- `affectedRows > 1`: abnormal if ID is primary key; investigate.

**Important:** This is **JPQL bulk DML**, not automatic optimistic locking of managed entities. Code must manually enforce version predicates, version increment, auditing, validation, and cache synchronization. This applies only to numeric versions; do not apply `version + 1` to temporal versions.

## 42. Bulk UPDATE Does Not Fire Entity Lifecycle Callbacks

When using:

```java
em.createQuery("update PurchaseOrder o set ...")
    .executeUpdate();
```

or `CriteriaUpdate`:

- JPA does not load or mutate individual managed entities.
- `@PreUpdate`/`@PostUpdate` lifecycle callbacks do not run per row.
- `@Version` is not automatically incremented or checked via dirty checking.
- Already loaded managed entities can become stale.
- Spring Data `@Modifying` supports flush/clear flags, yet does not turn bulk updates into managed entity lifecycles.

If domain method `markPaid()` verifies the order is `NEW`, a JPQL bulk update modifying status without that predicate can permit illegal states.

**CAS bulk updates** work well for simple commands, provided every domain precondition sits in `WHERE` and auditing/concurrency policies match.

## 43. Do Not Automatically Treat `affectedRows=0` as Version Mismatch

In the statement:

```sql
UPDATE purchase_orders
SET note = ?, version = version + 1
WHERE id = ?
  AND tenant_id = ?
  AND version = ?;
```

`0 rows` may mean:

- ID does not exist.
- ID exists under another tenant.
- Resource was soft-deleted and filtered out.
- Version mismatched.
- Another status predicate failed.

**Do not use `count=0` to disclose resources of another tenant.**

The application can either return a generic message like "could not update under precondition" or run a security-scoped follow-up query to distinguish not-found from stale when permitted.

## 44. Writing CAS with `CriteriaUpdate`

Example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<PurchaseOrder> update =
    cb.createCriteriaUpdate(PurchaseOrder.class);

Root<PurchaseOrder> o =
    update.from(PurchaseOrder.class);

Path<Long> version =
    o.<Long>get("version");

update.set(o.get("note"), newNote);
update.set(o.get("updatedAt"), now);
update.set(version, cb.sum(version, 1L));

update.where(
    cb.equal(o.get("id"), orderId),
    cb.equal(o.get("tenantId"), tenantId),
    cb.equal(version, expectedVersion)
);

int count = em.createQuery(update).executeUpdate();
```

This applies only when `version` is a compatible numeric type. Execute inside a write transaction and inspect `count`.

Compared to managed entities:

| Criterion | Managed `@Version` | Bulk Compare-and-Set |
|---|---|---|
| Load entity before updating | Usually yes | Not strictly required |
| Domain methods / callbacks | Supported | Bypassed |
| Version check | Provider-managed | Manually written in query |
| Version increment | Provider-managed | Manually written in query |
| Persistence context | Lifecycle-synchronized for managed entities | Can become stale |
| Complex business rules | Easy to express in domain model | Must all live inside query |
| Best suited for | CRUD / domain aggregates | Simple conditional set-based commands |

Do not pick bulk CAS solely to write fewer lines of Java if correctness relies on entity domain logic.

## 45. Updates Involving Multiple Fields and Invariants

A request arrives:

```json
{
  "status": "PAID",
  "note": "Payment received",
  "expectedVersion": 7
}
```

Domain rules may require:

- Only `NEW` → `PAID`.
- Never mark `PAID` before payment verification.
- User must hold permission.
- Record an audit log or emit a domain event.
- Update other entities in the same transaction.

In such cases, loading the managed entity, checking `expectedVersion`, invoking domain methods, and letting JPA `@Version` guard the write is usually safer than scattered bulk UPDATEs.

**Version is necessary to prevent overwrites, not a replacement for business invariants.**

## 46. Passing Version When Deleting an Entity

If a client viewed an order at version 7 and clicked Delete, the resource may already have moved to version 8. Deleting without a precondition risks deleting data the user never saw.

With HTTP:

```http
DELETE /api/orders/100
If-Match: "order-100-v7"
```

Or internal JSON command:

```java
public record DeleteOrderCommand(
    Long expectedVersion
) {}
```

Service using managed lifecycle:

```java
@Transactional
public void deleteOrder(
        long id,
        String tenantId,
        long expectedVersion) {

    PurchaseOrder order = findVisibleOrder(id, tenantId);

    if (!Objects.equals(
            order.getVersion(),
            expectedVersion)) {
        throw new StaleOrderException("Order changed");
    }

    validateDeletionAllowed(order);

    em.remove(order);

    // @Version, lifecycle callbacks, and FK constraints
    // still execute at flush/commit.
}
```

`findVisibleOrder` and `validateDeletionAllowed` are service helpers requiring concrete implementation.

If using JPQL bulk DELETE:

```jpql
DELETE FROM PurchaseOrder o
WHERE o.id = :id
  AND o.tenantId = :tenant
  AND o.version = :expectedVersion
```

remember that bulk DELETE bypasses JPA cascade/remove callbacks and does not automatically remove child entities like `em.remove()`. Foreign key constraints may reject it.

## 47. Soft Delete with `expectedVersion`

Instead of physical deletion, many systems use:

```java
private Instant deletedAt;
```

When a user sends a delete command:

1. Load managed entity by ID and tenant.
2. Check `expectedVersion`.
3. Call domain method such as `order.softDelete(now)`.
4. Flush so JPA updates the version.
5. Return `204` or new DTO/version per contract.

If using CAS:

```sql
UPDATE purchase_orders
SET deleted_at = :now,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant
  AND version = :expectedVersion
  AND deleted_at IS NULL;
```

Check row counts and avoid assuming `0 rows` always means "stale": the resource may already have been soft-deleted.

Soft delete also requires consistent read query filters and authorization checks.

## 48. Does Updating a Child Record Increment the Root Version?

Suppose:

```text
Order#100 version=7
  ├── Line#1 quantity=2
  └── Line#2 quantity=1
```

A request modifies `OrderLine#1`:

```java
line.changeQuantity(3);
```

If `OrderLine` is a separate entity, that **does not by default** increment `PurchaseOrder.version`. Root Order may remain at version 7.

If GET detail derives its ETag solely from `Order.version` while including Lines, the representation can change without the ETag changing.

Domain-dependent solutions:

- If Order and Lines form one aggregate needing a unified revision, mutate through the root and ensure root version increments on child changes—for example using `OPTIMISTIC_FORCE_INCREMENT` when genuinely needed.
- Version each Line individually if Line edits are independent.
- Build the ETag from all versions represented in the view.
- Or hash the representation for HTTP cache validation.
- Never attach a single root-version strong ETag to views containing child data if child records change independently.

**Choose version boundaries around business aggregate boundaries**, not merely entity class boundaries.

## 49. `OPTIMISTIC_FORCE_INCREMENT` Can Help When Modifying Aggregates

JPA supports:

```java
em.lock(
    order,
    LockModeType.OPTIMISTIC_FORCE_INCREMENT
);
```

Where appropriate, this lock mode requests incrementing the managed entity's version under optimistic locking semantics, even when the business operation primarily updates related entities.

However:

- An active supporting transaction is required.
- Exact timing and effects depend on provider and mapping.
- Not every child change automatically invokes force increment.
- If updating root version on child edits is required, design it **explicitly**.
- Never call force increment casually on GET requests, since it triggers a version write.

When using aggregate ETags, fold root version increments into domain operations owned by the service/aggregate and verify with integration tests.

## 50. Multiple Resources: One Version Does Not Protect Everything

An operation:

```text
"Pay for order"
  1. Change PurchaseOrder.status
  2. Deduct Inventory.stock
  3. Record Payment
```

Receiving `PurchaseOrder`'s `expectedVersion` proves only that the client read the current Order revision. It does not prove stock suffices or Payment does not yet exist.

Other invariants require:

- Conditional stock UPDATE with `stock >= quantity`.
- Unique constraint / idempotency key for Payment.
- Proper transaction boundaries and DB constraints.
- Suitable versioning/locking on Inventory if using managed entities.
- Distributed side-effect handling / saga if spanning beyond one DB transaction.

**Optimistic version on one entity is not a global transaction token.**

---

## 51. DTO Mapping: Never Let Clients Write into `@Version`

Incorrect:

```java
public void copyRequestToEntity(
        UpdateOrderRequest request,
        PurchaseOrder order) {

    order.setStatus(request.status());
    order.setNote(request.note());
    order.setVersion(request.version()); // Do not do this.
}
```

Copying the request body's version onto a managed entity can break provider-managed version state and concurrency semantics.

Correct:

```java
if (!Objects.equals(
        order.getVersion(),
        request.expectedVersion())) {
    throw new StaleOrderException("Stale write");
}

order.changeNote(request.note(), clock.instant());
```

**Version is for comparison only**, never mapped as an updatable business field to persist.

With MapStruct, ModelMapper, or automated mappers, exclude `id`, `tenantId`, `version`, and non-editable fields.

## 52. Why Avoid Merging an Entity Constructed from JSON?

Anti-pattern:

```java
@PatchMapping("/{id}")
public PurchaseOrder update(
        @RequestBody PurchaseOrder body) {

    return em.merge(body);
}
```

Problems:

- The client sends an untrusted entity representation.
- Uneditable fields may get overwritten.
- Tenant, associations, and nullable fields can be altered unintentionally.
- Detached/missing version semantics are hard to control.
- `merge` semantics on absent fields differ from HTTP `PATCH`.
- The managed entity may already sit in the persistence context with different state.
- Mass assignment / security vulnerabilities can arise.

Even though JPA `merge()` performs version checks on versioned detached entities, **merging an HTTP-deserialized object is not good API design**.

Instead:

1. Whitelist fields via DTO/command.
2. Load the managed entity by ID and permissions.
3. Compare `expectedVersion`.
4. Apply domain operations to allowed fields.
5. Let the provider handle `@Version` at flush/commit.

## 53. "Read-for-Edit" DTOs Differ from "Write" DTOs

Read DTO:

```java
public record OrderEditView(
    Long id,
    OrderStatus status,
    String note,
    Instant updatedAt,
    Long version
) {}
```

Write DTO:

```java
public record ChangeOrderNoteRequest(
    String note,
    Long expectedVersion
) {}
```

Do not force write DTOs to mirror every field in read DTOs. For instance, PATCHing a note needs only `note` and `expectedVersion`.

Benefits:

- Avoids accidentally nulling `status` when omitted by the client.
- Prevents exposing `updatedAt` to client edits.
- Prevents clients from altering ID/tenant/version.
- Adding read-only fields to responses never silently makes them writable.

DTO separation is part of protecting against stale updates and enforcing domain invariants.

## 54. `PATCH` and `PUT`: Impact on Conflicts

**`PATCH`** typically expresses partial modification:

```json
{
  "note": "Deliver after 15:00",
  "expectedVersion": 7
}
```

**`PUT`** typically expresses replacing the representation per endpoint contract. When `PUT` carries a stale snapshot, the risk of clobbering multiple fields is even clearer.

Whether using `PATCH` or `PUT`:

- If the resource can be concurrently modified, require a concurrency precondition.
- Never increment versions on the client.
- Never skip checks because "only one field changed."
- If a `PATCH` expresses commutative increment operations, retry policies may differ, yet idempotency and invariants remain essential.

Never decide conflict handling purely from the HTTP verb; base it on command semantics.

## 55. Increment Operations and Idempotency Differ from Stale Forms

Suppose an API accepts:

```json
{
  "incrementBy": 10
}
```

This is a **command to add** points, not to set points to a client-computed total.

If the rule is "add 10 once," an idempotency key prevents duplicate retries and an appropriate atomic update strategy applies.

Version checks help detect concurrent writes, yet **do not prevent duplicate commands** when a client misses a response and retries.

Similarly:

- `SET stock = 5` from an observed version → needs stale protection.
- `DECREMENT stock by 1 if stock > 0` → needs atomic conditional update and idempotency depending on use case.

Never substitute version for an **idempotency key** or unique business operation ID.

## 56. Timestamp Versions Over JSON: Risk of Losing Precision

If an app uses:

```java
@Version
private Instant revisionInstant;
```

and JSON returns:

```json
{
  "revisionInstant": "2026-04-10T09:00:00Z"
}
```

while the DB stores:

```text
2026-04-10 09:00:00.123456
```

the client can lose fractional microseconds. When echoed back, exact timestamp comparison fails even when no new update occurred.

Practices:

- Preserve full precision and standardized serialization if using temporal versions.
- Never reuse UI-formatted `updatedAt` as version.
- Optionally emit an opaque server-generated ETag derived from the canonical version value.
- Verify JPA provider and database round-trip temporal values consistently.
- Prefer `Long` versions for APIs consumed across diverse languages/platforms.

Two timestamps in different zones representing the same `Instant` must canonicalize cleanly if used as concurrency tokens.

## 57. JSON Numbers and `Long` Versions in JavaScript

A cross-platform note:

Java `long` can exceed the exact integer range of JavaScript `Number`. JavaScript represents every integer accurately only up to `Number.MAX_SAFE_INTEGER`.

For example, a very large `Long` version:

```text
9007199254740993
```

can be rounded when parsed into a JavaScript `Number`.

Ordinary per-row version counters rarely reach that magnitude. Yet if an API requires exact protocol fidelity across the full `Long` range:

- Encode `version` as a **string** in DTOs.
- Or use opaque HTTP ETags.
- Or define explicit bounds/contracts on numeric values.

Never rely blindly on numeric JSON parsing if rounding could invalidate token equality.

## 58. What About Application-Generated UUID Revisions?

Generating a new token per update can be stored in a separate column:

```java
private UUID businessRevisionToken;

@Version
private Long version;
```

However:

- `businessRevisionToken` **is not a portable `@Version` type**.
- Using it to guard stale writes requires explicit atomic CAS / DB constraints.
- Maintaining both token and `Long` requires synchronizing their updates.
- Do not maintain two independent sources of concurrency truth without clear reason.

The simplest approach is exposing `@Version Long` in the resource contract or an ETag derived consistently from that version.

## 59. Conditional Requests Protect Only When All Writers Comply

An API enforcing `If-Match` correctly can still suffer lost updates if another writer runs:

```sql
UPDATE purchase_orders
SET note = 'Changed by batch'
WHERE id = 100;
```

without incrementing the version.

Scenario:

1. Client GETs version 7.
2. Batch updates note while leaving version at 7.
3. Client PATCHes with `If-Match` v7.
4. Server sees version still at 7 and permits the write.

Thus the concurrency token fails to reflect database changes.

Audit all write paths:

- Hibernate dirty checking.
- Spring Data `@Modifying` queries.
- `CriteriaUpdate`.
- Native SQL.
- Stored procedures.
- Database triggers.
- Data migrations / batch imports.
- Other services using JDBC.

**Every writer mutating a version-protected resource must obey one consistent versioning policy.**

## 60. Caching and ETags Do Not Replace Optimistic Locking

A reverse proxy may cache a GET response carrying an ETag. Browsers send `If-None-Match` to revalidate cache entries.

Yet on `PATCH`/`PUT`:

- Current version must still be checked against the authoritative store.
- Caches may not have been invalidated yet.
- If a client uses a stale ETag from cache, the server must reject it with `412`.
- A `304` GET response indicates cache validity at that instant, never a write lock for future requests.

Never let HTTP caches decide optimistic concurrency independently of database state.

## 61. Races Between GET and PATCH Are Normal

You cannot guarantee:

```text
GET version=7 → PATCH version=7
```

will always succeed, because another writer may intervene between the two requests.

That is **not a failure of optimistic locking**. It is precisely the condition optimistic locking exists to detect.

A sound API should:

- Return an understandable conflict response.
- Never disguise conflicts as opaque server errors.
- Never silently overwrite.
- Offer a clear recovery path to clients.
- Measure conflict rates to spot UX/workflow issues.

If conflict frequency is excessive, redesign aggregate boundaries, workflows, or locking strategies instead of merely increasing retries.

---

## 62. Testing Stale Forms: Transaction B Commits Before Request A

This is a critical test because it demonstrates why `@Version` **alone** is insufficient at the HTTP boundary.

Setup:

```text
Order#100 version=7
```

Test steps:

1. GET `Order#100` → returns DTO with version 7.
2. Open another transaction, update the note via JPA, commit → version 8.
3. Send PATCH using the stale DTO carrying `expectedVersion=7`.
4. Assert response is `409` (or `412` if using `If-Match`).
5. Re-GET → B's note is intact, version is 8.
6. Confirm stale request A produced no UPDATE.

If the service simply loads version 8 and updates the note **without comparing `expectedVersion`**, this test fails even when the entity is annotated with `@Version`.

## 63. Testing Real Concurrency: Two Transactions Reading the Same Version

Another test:

```text
T1 reads v7
T2 reads v7
T1 updates note and commits → v8
T2 updates note and flushes/commits → conflict
```

Two independent `EntityManager`/persistence contexts are needed.

Logic outline:

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    // Using resource-local transactions for illustration.
    em1.getTransaction().begin();
    em2.getTransaction().begin();

    PurchaseOrder first =
        em1.find(PurchaseOrder.class, 100L);

    PurchaseOrder second =
        em2.find(PurchaseOrder.class, 100L);

    first.changeNote("From A", Instant.now());
    em1.getTransaction().commit();

    second.changeNote("From B", Instant.now());

    // Expect optimistic conflict at flush/commit,
    // given both transactions read the same version.
    em2.getTransaction().commit();

} finally {
    if (em1.getTransaction().isActive()) {
        em1.getTransaction().rollback();
    }
    if (em2.getTransaction().isActive()) {
        em2.getTransaction().rollback();
    }
    em1.close();
    em2.close();
}
```

This is **deliberately simplified illustrative Java pseudocode**, not a complete JUnit test. Real tests need fixture creation, concurrency orchestration, assertions, and awareness of DB lock behavior that might block concurrent updates depending on isolation settings.

Also test conflicts surfacing at commit, since providers may defer SQL until flush/commit.

## 64. Testing Only Version Comparisons in Java Is Insufficient

A unit test:

```java
assertEquals(7L, order.getVersion());
```

does not verify database optimistic locking.

Integration tests are needed to check:

- Version actually increments after an update.
- SQL UPDATE includes the old version predicate or equivalent semantics.
- A second stale transaction is rejected.
- Rollback prevents unintended persisted writes.
- Other write paths also advance version.
- Precision does not drop conflicts when using temporal versions.
- HTTP precondition status mapping is accurate when using ETags.

Unit tests for a `compareVersion` helper are useful, yet **never replace integration tests against a real database**.

## 65. Testing HTTP `ETag`/`If-Match`

Example checklist:

**A. GET**

- Returns `ETag` matching format and representation.
- Changing the resource changes the ETag.
- When multiple representations exist (language, media type, embeds), validators match each variant.

**B. PATCH with Matching `If-Match`**

- Request carries current tag.
- Update succeeds.
- Returns updated ETag per contract.

**C. PATCH with Stale `If-Match`**

- Request carries old tag.
- Returns `412`.
- Data is not overwritten.

**D. Missing Header**

- Returns `428` when the API mandates conditional requests.

**E. Weak Tag**

- `W/"..."` does not match under `If-Match` strong comparison.

**F. Multiple Tags and Wildcard**

- Handled per HTTP semantics or documented subset contract, not silently mangled by parsers.

**G. Wrong Resource**

- `Order#100`'s ETag cannot update `Order#200` just because both share the same version.

**H. Tenant Isolation**

- Another tenant's ETag cannot read or update unauthorized resources.

## 66. Testing Conflicts on Independent Fields

Suppose an entity has two fields:

```text
note
shippingAddress
```

T1 updates `note`, while T2 updates `shippingAddress` from the same base version.

With **row-level `@Version`**, one writer typically succeeds while the other conflicts because both modify the same entity revision.

This can feel like a **false conflict from the user's view**, since the fields are independent. Yet it is the trade-off of entity-wide protection.

Ways to handle it:

- Accept the conflict and offer manual merge.
- Implement explicit rule-based field-level merging.
- Split independent fields into separate entities/aggregates when domain modeling justifies it.
- Apply separate optimistic locking per subresource.
- Never drop `@Version` solely to reduce conflicts if doing so reintroduces lost updates.

Version granularity must align with the concurrency granularity your business requires.

## 67. Audit Logging When Stale Updates Are Detected

An audit event can record:

```json
{
  "event": "ORDER_STALE_EDIT_REJECTED",
  "resourceId": 100,
  "expectedVersion": 7,
  "currentVersion": 8,
  "requestId": "req-..."
}
```

However:

- Never log entire payloads containing sensitive data.
- Never treat version numbers as security secrets.
- Never log ETags containing secret signed tokens if designed that way.
- Never log tenant/user identifiers contrary to privacy policy.
- Avoid storing full request bodies containing personal data.
- Never confuse `"stale edit rejected"` events with committed business transactions.

Observability exposes conflict-heavy endpoints and screens where users keep forms open too long.

## 68. Never Send Success Notifications Before Commit

A common trap in services integrated with message brokers:

```java
@Transactional
public void updateOrder(...) {
    order.changeNote(...);
    eventPublisher.publish("ORDER_UPDATED");
    // Later the transaction hits OptimisticLockException at commit.
}
```

If an event publishes externally before commit, downstream consumers receive `"ORDER_UPDATED"` even though the database rolled back.

Solutions:

- Transactional outbox inside the same DB transaction.
- After-commit callbacks where appropriate, understanding delivery guarantees.
- Proper messaging/saga architecture.
- Never broadcast uncommitted state transitions.

Optimistic locking protects database updates; it cannot roll back an email, HTTP call, or broker message already dispatched externally.

## 69. Retries: When Can They Be Automatic?

An automatic retry may fit an operation like:

```text
"Mark as viewed" with an idempotent policy
```

where the service can reload current state and reapply the command without overriding another user's intent.

However, automatic retry is **not appropriate by default** for form edits:

```text
"Set note to user-entered text
based on v7"
```

because automatically swapping `expectedVersion` to v8 and retrying would overwrite B.

Rules:

1. Distinguish transient infrastructure errors from **stale business conflicts**.
2. Retry business conflicts only when domain rules confirm safe merging/reapplication.
3. Start a new transaction.
4. Limit retries and apply backoff.
5. Preserve idempotency for side effects.
6. Never reuse a managed entity from a rolled-back transaction to retry.

**Never "solve" stale edits with an infinite retry while loop.**

## 70. A Manual Merge UX Example

Suppose:

```text
Base v7:
  note = "Deliver in the morning"
  address = "A"

User A draft:
  note = "Deliver after 15:00"
  address = "A"

Current server v8:
  note = "Deliver in the morning"
  address = "B"
```

The UI can show:

```text
The current version has changed.

                 Your Draft          Latest Data
Note             Deliver after 15:00 Deliver in the morning
Address          A                   B

[Keep Current] [Apply My Note] [Cancel]
```

If the user chooses to apply their note atop v8, the server submits a new command with `expectedVersion=8`—which could still hit another conflict if the version advances again.

**Manual merge is a fresh decision grounded in fresh state**, distinct from automatically retrying stale payloads.

## 71. When Two Users Edit the Same Text Field

Base v7:

```text
note = "Deliver in the morning"
```

A's draft:

```text
note = "Deliver after 15:00"
```

B's current v8:

```text
note = "Deliver at back door"
```

Here both edited the same field. The system cannot guess which value is right.

An `expectedVersion`-based API should reject A's write; the UI can present a diff so the user decides. For real-time collaborative document editing, OT/CRDT or specialized collaboration models apply, reaching beyond basic optimistic locking.

**Versions detect conflicts; they do not resolve domain meaning on their own.**

---

## 72. Microservices Architecture and Application Boundaries

Example:

```text
Order Service → REST client → Inventory Service
```

`Order.version` does not verify `Inventory.version`. When multiple services own resources needing protection, each service enforces preconditions for the resources it owns.

When emitting events:

```json
{
  "orderId": 100,
  "orderVersion": 8,
  "eventType": "ORDER_PAID"
}
```

Versions inside events help consumers identify ordering/revision of an Order, yet do not automatically guarantee ordered delivery, exactly-once processing, or distributed transactions.

You may need:

- Event IDs and idempotent consumers.
- Per-aggregate sequencing/ordering.
- Transactional outbox.
- Conflict resolution for eventual consistency.
- Never letting one service arbitrarily overwrite another service's DB version.

## 73. Version in Event Payloads Differs from HTTP `expectedVersion`

Distinguish:

- `expectedVersion` on requests: **precondition** for a new write.
- `newVersion` on responses/events: revision **after** a successful operation.
- `eventSequence`: event sequence number, which may or may not equal entity version.
- `ETag`: HTTP representation validator.
- `updatedAt`: timestamp for auditing/UX.

An event consumer should never take `orderVersion=8` from an event and directly set `@Version` on its own service's managed Order entity.

## 74. Impact of Database Isolation

Optimistic locking avoids holding row locks across the entire time a user edits a form.

Still, transaction isolation affects:

- Which rows are visible at read time.
- Whether concurrent commits are visible inside a transaction.
- Whether lock waits, deadlocks, or serialization failures arise.
- How `UPDATE` statements execute under MVCC.

Do not assume every isolation level exhibits identical timing when two transactions concurrently UPDATE the same row.

What matters is **version verification at the authoritative DB** and how the service handles failures. If domain rules require a strict multi-entity snapshot, `@Version` on one root alone does not automatically guarantee multi-row invariants.

## 75. Updates Changing No Actual Data

If a user sends a note identical to the current value, the provider may not treat the entity as dirty, leaving version **unchanged**.

Example:

```java
order.changeNote(order.getNote(), now);
```

In our model, `changeNote` also updates `updatedAt`, so an UPDATE still runs. Updating only one field to the exact same value with no other dirty fields might skip the UPDATE altogether.

Define the contract clearly:

- Must a no-op idempotent PATCH increment revision?
- Should every request emit an audit event even on no-ops?
- Should `If-Match` still pass if an operation has no side effects?
- Should `200`/`204` return the unchanged version?

**`@Version` increments under persistence update semantics**, not necessarily as an HTTP request counter.

## 76. Database-Generated Versions and ETags

Some systems rely on database triggers or database-generated versioning.

Conceptual example:

```sql
-- Database-side version update strategy,
-- not necessarily identical to JPA's built-in generation.
```

When versions are DB-generated:

- The provider must retrieve the newly generated value.
- Read DTOs / ETags must use the **synchronized version value**.
- Never construct an ETag from an unrefreshed stale Java field.
- Annotations for database generation are often provider-specific.
- Run integration tests confirming the new version is populated before building responses.

With standard managed numeric `@Version`, the provider typically manages increments and state. Do not introduce DB triggers to maintain versions without understanding provider interaction.

## 77. Common API Mistakes

| Symptom | Cause | Remedy |
|---|---|---|
| A overwrites B despite `@Version` | A omitted read version; server loaded fresh state and updated | Pass `expectedVersion` or `If-Match` across boundary |
| Server checked version first, yet lost update still happened | SQL UPDATE filtered only by ID without DB version check | Keep JPA `@Version` or atomic CAS |
| Client increments version by +1 before sending | Client misunderstood revision ownership | Send the previously observed `expectedVersion` |
| PUT body binds straight to entity | Mass assignment and merging stale data | Use whitelisted command DTOs |
| Version on PATCH is always null | Read DTO omitted it or client dropped it | Align read/write contracts |
| Success response returns old version | DTO mapped before flush/generated value sync | Flush/refresh per provider; proper TX boundary |
| UI wipes user's draft on 409 | Poor conflict UX | Preserve draft and offer refresh/merge |
| UI auto-GETs and retries with v8 | Overrides user optimistic precondition | Ask user or enforce explicit merge policy |
| `OptimisticLockException` turns into 500 | Missing exception mapping | Map domain conflict cleanly; roll back |
| Catch exception and keep committing | Transaction rollback-only/aborted | Roll back; use new TX if appropriate |
| ETag v7 used even after Customer data changed | Root version did not cover entire view | Design validators spanning full representation |
| Weak ETag passed in `If-Match` | Confusing weak vs strong comparison | Use strong ETags appropriately |
| Missing `If-Match` defaulted to current version | Blind overwrite | Return `428`/`400` per API contract |
| `If-Match` mismatch always returns 409 | Ignoring HTTP precondition semantics | Typically use `412` for failed `If-Match` |
| Multi-tag header misparsed | Naive string-splitting parser | Use compliant parser or strict subset contract |
| Cross-tenant update succeeds when version matches | Version is not authorization | Enforce tenant/role checks in query/service |
| Client treats version as security token | Misunderstood role | Implement independent authentication/authorization |
| Bulk `@Modifying` skips version increment | Bypasses JPA lifecycle | Use explicit CAS or managed entities |
| Native procedure updates row without bumping version | Writer violates version policy | Align all write paths |
| Timestamp version rounded in JSON | Precision/timezone mismatch | Preserve full precision or use `Long` |
| `Long` rounded in JavaScript JSON | Value exceeds safe integer | Serialize as string / opaque ETag if needed |
| Version unchanged while child data changed | Root unversioned for child edits | Design aggregate version / composite ETag |
| Resource A's ETag accepted for resource B | Validator omitted resource identity | Bind token to resource identity |
| `affected=0` exposes cross-tenant resource | Overly specific error message | Use security-aware error handling |
| No-op PATCH leaves version unchanged | Entity not dirty | Define explicit no-op contract |
| Cached GET serves stale ETag | Cache invalidation / trust boundary | Enforce authoritative DB check on write |
| Infinite retries after conflict | No merge policy or backoff | Retry only when domain permits |
| HTTP returns success yet transaction later rolls back | External side effect ran before commit | Defer publishing; use transactional outbox |

## 78. Exercise 1: `@Version` Without Passing `expectedVersion`

API:

```java
@Transactional
public void update(Long id, String note) {
    PurchaseOrder order = em.find(PurchaseOrder.class, id);
    order.changeNote(note, Instant.now());
}
```

**Question:** Why can A overwrite B even though `@Version` exists?

**Answer:** If B commits before A's request begins, A loads the latest version and JPA has no idea A's edit was based on stale v7. Accept `expectedVersion` and compare it against the loaded version before mutating.

## 79. Exercise 2: Race After Comparison

Service checks:

```java
if (order.getVersion().equals(expectedVersion)) {
    order.changeNote(note, now);
}
```

Between `if` and commit, B updates.

**Answer:** A Java `if` alone cannot prevent the race. JPA `@Version` must validate the revision at database flush/commit; without managed lifecycle, use CAS SQL with `WHERE version`.

## 80. Exercise 3: Choosing the HTTP Status

Client PATCH includes:

```http
If-Match: "order-100-v7"
```

Current ETag = v8.

**Answer:** `412 Precondition Failed` matches HTTP conditional requests.

If instead the API uses JSON `expectedVersion` without `If-Match`, `409 Conflict` is standard.

## 81. Exercise 4: Why Is 428 Needed?

API mandates `If-Match` on every PATCH, yet a request arrives without the header.

**Answer:** `428 Precondition Required` clearly signals the server demands an update precondition. Never assume the current version for a blind overwrite.

## 82. Exercise 5: Client Pre-Incrementing Version

Client received version 7 and submits:

```json
{"note":"Changed","expectedVersion":8}
```

even though the server confirmed no update yet.

**Answer:** Wrong. `expectedVersion` must be the **observed version** (7). Only the server/provider decides the next version upon successful persistence.

## 83. Exercise 6: ETag Including Child Data

`Order.version=7`, yet `Customer.name` changes and Order detail JSON changes along with it.

**Answer:** An ETag derived solely from `Order.version` is no longer a reliable strong validator for a representation containing `Customer.name` if Customer updates leave Order's version unchanged. Design a validator covering the whole representation or split views.

## 84. Exercise 7: Catching Optimistic Exceptions

```java
@Transactional
public boolean save(...) {
    try {
        em.flush();
        return true;
    } catch (OptimisticLockException ex) {
        return false;
    }
}
```

**Issue:** the transaction may already be rollback-only/aborted. Returning `false` inside a transactional method and letting the proxy commit can cause secondary failures. Let the exception propagate out of the transaction boundary or handle rollback explicitly, mapping the response outside the transaction.

## 85. Exercise 8: Difference Between `DELETE` and Bulk `DELETE`

A delete endpoint requires `@PreRemove` callbacks and child cascading.

**Answer:** Load the managed entity, verify `expectedVersion`, and call `em.remove(entity)`. Do not replace with a JPQL bulk `DELETE` by ID/version, as bulk deletes bypass per-entity JPA cascades and callbacks.

## 86. Exercise 9: Multiple Tabs

Tab 1 saves version 8, while tab 2 still sends 7.

**Answer:** Reject the stale edit; preserve tab 2's draft; GET the new version and prompt for merge/confirmation if needed.

## 87. Exercise 10: Version on Root vs Child

A line item changes without advancing `Order.version`.

**Answer:** Do not assume root version automatically tracks all child edits. Define aggregate concurrency clearly: mutate through the root with an increment policy, version children, or construct composite validators as needed.

## 88. Checklist for Implementing Anti-Stale-Edit APIs

**At the entity:**

- Exactly one `@Version` validly mapped.
- Business code never sets or manually increments version.
- Every critical write path obeys the version policy.
- `updatedAt` is never confused with version.

**At the DTO:**

- Read responses include version/ETag whenever clients may update.
- Write requests require `expectedVersion` or `If-Match`.
- DTOs disallow binding ID/tenant/version as arbitrary editable fields.
- Timestamp precision / `Long` accuracy preserved for tokens.

**At the service:**

- Verify tenant and authorization.
- Load the appropriate managed entity.
- Compare `expectedVersion`.
- Invoke domain operations.
- Retain `@Version` verification at flush/commit.
- Never catch optimistic failures to continue a broken transaction.
- Never auto-retry stale forms without a clear merge policy.

**At HTTP:**

- `409` for business stale conflicts under JSON version contracts.
- `412` for failed `If-Match` preconditions.
- `428` when required conditional request headers are missing.
- Strong ETags accurately cover the representation, not just in name.
- Clients never treat ETags as access credentials.

**At the UI:**

- Store base version alongside drafts.
- Update stored version after successful saves.
- Preserve drafts on conflict and support reload/merge.
- Never blindly retry with the fresh version.

**In tests:**

- Stale form submitted after another commit.
- Race between two transactions reading the same version.
- Flush/commit conflicts roll back cleanly.
- Body/`If-Match` mismatches.
- Cross-tenant authorization checks.
- Child/bulk/native write-path version consistency.
- Accurate response/ETag versions after commit.
- Temporal precision / JSON serialization when not using `Long`.

## 89. Decision Flowchart for Passing Versions Across Boundaries

```mermaid
flowchart TD
    A[Client reads resource] --> B[Return DTO version or ETag]
    B --> C[Client prepares draft]
    C --> D{Which API mechanism?}
    D -->|expectedVersion in body| E[PATCH with expectedVersion]
    D -->|HTTP conditional| F[PATCH with If-Match]
    E --> G[Auth and load entity]
    F --> G
    G --> H{Version/precondition matches?}
    H -->|No| I[409 or 412 per contract]
    H -->|Yes| J[Apply domain changes]
    J --> K[Flush / @Version DB check]
    K --> L{Conflict or transaction error?}
    L -->|Yes| M[Rollback + map error]
    L -->|No| N[Commit]
    N --> O[Return new DTO/ETag]
    I --> P[Keep draft + refresh + merge]
    M --> P
```

## 90. Summary

Passing versions across application boundaries solves a problem that `@Version` inside a single transaction alone cannot cover completely: **a user submitting edits from a stale snapshot after data changed between HTTP requests**.

DTO pattern:

```json
// GET Response
{"id":100,"note":"Deliver in the morning","version":7}

// PATCH Request
{"note":"Deliver after 15:00","expectedVersion":7}
```

HTTP pattern:

```http
GET /api/orders/100
ETag: "order-100-v7"

PATCH /api/orders/100
If-Match: "order-100-v7"
```

Service pattern:

```java
PurchaseOrder order = findAuthorizedOrder(id, tenantId);

if (!Objects.equals(
        order.getVersion(),
        expectedVersion)) {
    throw new StaleOrderException("Stale edit");
}

order.changeNote(newNote, clock.instant());

em.flush(); // JPA @Version checks conflicts at the DB.
```

Key principles:

1. **`@Version` guards the persistence lifecycle; `expectedVersion`/`If-Match` guards editing intent based on what was read.**
2. **Version is a precondition, not a client-writable field** on entities.
3. **Java comparisons alone do not eliminate races**; optimistic version checks must occur on DB write.
4. **409 and 412 differ in semantics**: stale JSON commands typically use 409, failed HTTP `If-Match` typically uses 412, and missing required preconditions can use 428.
5. **Strong ETags must cover the full representation**; do not blindly derive ETags solely from `Order.version` when views embed independently changing entities.
6. **Versions do not grant permissions**; every request must enforce tenant, role, and business authorization.
7. **Bulk, native SQL, and stored-procedure writes require explicit version policies**, as they do not inherit entity lifecycle callbacks or automatic optimistic locking.
8. **UIs must preserve drafts and resolve conflicts intentionally**, never incrementing `expectedVersion` or retrying blindly.
9. **Temporal/JSON serialization must preserve exact token fidelity** when not using `Long`.
10. **Test both stale forms and genuine concurrent transactions**, along with HTTP precondition semantics and consistency across all write paths.

Designing the version-passing flow carefully allows applications to **detect stale data predictably**, surface conflicts transparently, and avoid overwriting changes users never saw—all while keeping database transactions short and avoiding locks held across form-editing sessions.
