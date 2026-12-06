# Stable Identifiers and Resource Lifecycle

In a REST API, a resource must retain its identity even as its name, attributes, and state change. A product may be renamed, temporarily suspended from sale, archived, and later deleted; such changes do not necessarily create a new product. API design must clarify what identifies a resource, which URI accesses it, and which state transitions are accepted.

This lesson belongs to the **Resource Modeling** chapter of the **INTEGRATION_API_REST** module. It connects resource and URI design with HTTP methods, status codes, data contracts, caching, idempotency, authorization, and testing; implementation examples use Java and apply to Spring or equivalent technologies.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish resource identity, storage keys, business keys, and URIs.
- Choose public identifiers that remain immutable across editable attributes.
- Model lifecycles using states, transitions, and business invariants.
- Design consistent read, update, archive, delete, and restore behaviors.
- Use HTTP preconditions and transactions to handle concurrent updates.
- Document and test identity commitments in API contracts.

## 2. Identity, Identifier, URI, and Representation

Suppose a system manages a product named "Wooden Desk". The seller renames it to "Oak Wooden Desk", replaces photos, and adjusts the price. From a business standpoint, this is still the same product if the system is merely editing an existing item's information.

Four concepts must be separated clearly:

| Concept | Meaning | Example |
|---|---|---|
| Resource identity | Continuity of the same object in the system | Product created from a specific listing request |
| Identifier value | Value used to distinguish objects within a scope | `8c13d94e-1a6f-4e0c-8bd0-a963b19d2f74` |
| Resource URI | Address published by the API to interact with the resource | `/products/8c13d94e-1a6f-4e0c-8bd0-a963b19d2f74` |
| Resource representation | Data sent by the API at a given point in time | JSON containing `id`, `name`, `state`, and `updatedAt` |

One URI can return different representations over time. Today the product is in `DRAFT` state; tomorrow the same URI may return `ACTIVE`. Changing attributes does not change identity.

Conversely, two products with the same name and price can still be two distinct resources. Do not use similarity of JSON contents to conclude two resources share the same identity.

### 2.1. Scope of an Identifier

Uniqueness guarantees always require a specific scope:

- `productId` globally unique in the system: `/products/{productId}`.
- Item code unique only within a store: the `(storeId, sku)` pair distinguishes items.
- Line number unique only within an order: `/orders/{orderId}/lines/{lineId}`.

Do not infer access capability solely because an identifier is unique. In a multi-tenant API, the system must still authenticate callers and check permissions for the tenant, resource, operation, and current state.

### 2.2. Identity Is Not Version History

A product can go through many revisions while keeping a single `id`. A `version` field or ETag helps distinguish versions of representations; they do not replace `id`.

If the business requires accessing history, `/products/{id}/revisions/{revisionId}` can be modeled additionally. In that case, a revision is a separate resource while `/products/{id}` continues to represent the current product. Only add history resources when there is a clear need; a database history table does not automatically force the API to expose history endpoints.

## 3. Choosing Stable Public Identifiers

A good identifier should satisfy commitments suited to the domain:

1. **Unique within the published scope:** never assign one value to two objects in the same scope.
2. **Immutable throughout that identity:** renaming or changing state does not change `id`.
3. **Never reused for another object:** old links never accidentally point to a new object.
4. **Independent of current storage layout:** moving tables, changing shards, or migrating data does not force clients to change addresses.
5. **Treated as an opaque value on the client side:** clients store and pass the value as-is, without parsing structure to infer out-of-contract semantics.

"Immutable" is a system commitment, not an inherent property of a data type. Using UUIDs while generating a new UUID on every edit still breaks identity. Using auto-incrementing integers can still produce stable identifiers if the system upholds the commitment.

### 3.1. Database Keys and API Identifiers

Example record:

```text
internal id:     9182
public_id:       8c13d94e-1a6f-4e0c-8bd0-a963b19d2f74
sku:             DESK-OAK-01
slug:            ban-lam-viec-go-soi
```

| Value | Typical role | Can it change? |
|---|---|---|
| internal `id` | References, joins, and storage optimization | Depends on design and migration procedures |
| `public_id` | Identifier promised to clients by the API | Immutable within the same identity |
| `sku` | Operational business code | Per business rules; some systems allow edits |
| `slug` | Human-readable string for navigation | Often changes on rename or collision handling |

Separating internal keys and `public_id` is a design choice, not a requirement for every API. If an internal key already meets public commitments, it can be shared. Once any key is published, changing it later becomes a client compatibility issue.

The database needs appropriate uniqueness constraints for identifiers. Generating UUIDs makes collisions very unlikely, but does not replace data constraints. Unpredictable identifiers also do not replace access permission checks.

### 3.2. Natural Keys Must Be Evaluated Against the Domain

Do not assume every business key is bad. A standardized, immutable code with a clear uniqueness scope can be a suitable identifier. Before picking email, phone number, employee code, or SKU as a URI key, verify:

- Are users allowed to edit that value?
- Can the value be reassigned to another object?
- Does the value contain private or sensitive information when appearing in URLs, logs, and browser history?
- Can organizational changes, normalization, or mergers alter the meaning of the value?

If the answers make stability commitments hard to maintain, use a separate public identifier. Email is usually better suited as a lookup attribute than as a long-term account identity.

## 4. Keeping URIs Stable When Data Changes

For the same product, the API may return:

```http
GET /products/8c13d94e-1a6f-4e0c-8bd0-a963b19d2f74
```

```json
{
  "id": "8c13d94e-1a6f-4e0c-8bd0-a963b19d2f74",
  "name": "Bàn làm việc gỗ sồi",
  "state": "ACTIVE",
  "slug": "ban-lam-viec-go-soi"
}
```

Changing `name` or `slug` does not change the product's identifying URI.

### 4.1. Slugs, Aliases, and Canonical URIs

You can provide readable paths such as `/catalog/ban-lam-viec-go-soi` while maintaining `/products/{id}` as the canonical URI. When a slug changes, the system can keep old aliases and redirect to the new address per published policy.

Distinguish clearly:

- API identity can remain stable even with multiple navigation paths leading to the same resource.
- Maintaining aliases is an additional commitment requiring collision and lifetime management.
- Do not reassign old aliases to other products while external links still rely on the old meaning.

Redirects must suit HTTP methods and clients' redirect-following behavior. Do not assume all write clients follow redirects the same way browsers follow page reads.

### 4.2. Nested URIs and Mutable Relationships

The URI `/stores/{storeId}/products/{productId}` expresses a product in the context of a store. If a product can move between stores while remaining the same object, using this path as the canonical URI makes the URI change whenever the relationship changes.

A suitable alternative is:

```text
GET /products/{productId}                    # Canonical URI
GET /stores/{storeId}/products               # Store-scoped collection
```

The product's representation includes the current `storeId`; changing stores is a relationship change. Conversely, if an object only makes sense inside a parent and cannot change parents, a nested URI can accurately reflect identity.

This decision must stem from domain rules. Do not build URI structures merely because database tables have foreign keys.

### 4.3. When Is a New Resource Needed?

| Event | Commonly appropriate view of identity |
|---|---|
| Change product name, price, or image | Keep resource and identifier |
| Temporarily suspend and reopen sales | Keep resource, transition state |
| Clone a product to list independently | Create resource with new identifier |
| Create a replacement item while keeping old item history | Create new resource, link via replacement relationship |
| Migrate data to another storage system | Keep public identifier if still the same object |

If the domain defines a different case, the API must express it clearly. Never use an implementation's "delete row then insert again" as a reason to automatically change public identity.

## 5. Modeling Lifecycles with States

A lifecycle is the set of valid states and the transition rules between them. The example below uses a product with five states:

| State | Meaning in the example |
|---|---|
| `DRAFT` | Assigned an identifier, details still being completed |
| `ACTIVE` | Permitted to appear in the active sales catalog |
| `SUSPENDED` | Temporarily paused from sale; can still be edited and reopened |
| `ARCHIVED` | Retired from operations, kept for reference, content no longer editable |
| `DELETED` | Soft-deleted from normal APIs; info retained for restoration or cleanup |

This is an illustrative domain model. There is no REST rule forcing every product or resource to use these exact states.

```mermaid
stateDiagram-v2
    [*] --> DRAFT: create
    DRAFT --> ACTIVE: publish
    DRAFT --> ARCHIVED: archive
    ACTIVE --> SUSPENDED: suspend
    SUSPENDED --> ACTIVE: reopen
    ACTIVE --> ARCHIVED: archive
    SUSPENDED --> ARCHIVED: archive
    ARCHIVED --> DELETED: soft delete
    DELETED --> ARCHIVED: restore
```

Physical deletion is a subsequent data cleanup step, not necessarily a `state` value readable through the API.

### 5.1. Every State Transition Must Have Conditions

| Operation | Source state | Additional conditions | Target state |
|---|---|---|---|
| Create product | Does not exist | Valid creation data, authorized caller | `DRAFT` |
| Publish or reopen | `DRAFT`, `SUSPENDED` | Required sales info complete | `ACTIVE` |
| Suspend | `ACTIVE` | Caller has operational permission | `SUSPENDED` |
| Archive | `DRAFT`, `ACTIVE`, `SUSPENDED` | Meets retirement conditions | `ARCHIVED` |
| Soft delete | `ARCHIVED` | Meets deletion conditions and data policy | `DELETED` |
| Restore | `DELETED` | Not physically purged, within allowed window | `ARCHIVED` |

Restoring to `ARCHIVED` avoids automatically putting a deleted product back into the active sales catalog. If republishing after archiving is needed, the domain can add a dedicated transition with re-validation; the current example model does not provide that transition yet.

### 5.2. Invariants Must Be Enforced Where Data Is Written

Example invariants:

- `id` never changes across any state transition.
- Name cannot be blank.
- Only `ACTIVE` products enter the active sales collection.
- Names cannot be edited once a product is `ARCHIVED` or `DELETED`.
- In this model, `deletedAt` has a value if and only if the product is `DELETED`.
- A successful transition must persist state and timestamps consistently.

Hiding UI buttons is not enough to protect invariants. Other clients can call the API directly, and two requests can execute concurrently. The service/domain and storage layer must coordinate to guarantee necessary conditions.

## 6. Mapping Lifecycles to HTTP

HTTP methods express the type of interaction with a resource. Business state is expressed in data and domain rules; do not use HTTP codes like `200` or `404` as lifecycle values inside the product table.

### 6.1. Creating Resources and Publishing Identity

```http
POST /products
Content-Type: application/json

{"name":"Bàn làm việc gỗ sồi"}
```

```http
HTTP/1.1 201 Created
Location: /products/8c13d94e-1a6f-4e0c-8bd0-a963b19d2f74
Content-Type: application/json

{
  "id": "8c13d94e-1a6f-4e0c-8bd0-a963b19d2f74",
  "name": "Bàn làm việc gỗ sồi",
  "state": "DRAFT",
  "version": 0
}
```

In this contract, the server assigns `id`; create requests do not let clients set `id`, `version`, or server-managed timestamps. The response and `Location` must refer to the same resource.

If a client times out after the server succeeds in creation, resending `POST` may create a second object. An application-level idempotency-key mechanism can be designed: the same key, same caller/scope, and same content receive the previously recorded creation result within a published retention window. Reusing the key with different content must follow explicit rules. This retry key is not `productId`, and merely adding a header without storage, concurrency control, and expiration rules will not guarantee that behavior.

### 6.2. Updating Attributes and Transitioning States

Two common approaches are controlled updates or creating a resource recording the transition request:

| Approach | Example | How it applies |
|---|---|---|
| Partial update | `PATCH /products/{id}` with `{"state":"SUSPENDED"}` | Contract allows updating `state`, while still validating transitions |
| Create transition record | `POST /products/{id}/transitions` with `{"targetState":"SUSPENDED"}` | Suits cases needing reason, requester, result, or history as a separate resource |

Publish the PATCH document type and supported `Content-Type`. An arbitrary JSON body does not automatically carry standard update semantics. If using JSON Merge Patch, the state example can use `Content-Type: application/merge-patch+json`; rules for `null` and editable attributes must be clearly documented.

Do not take an input object and bind every field directly onto an entity. Fields like `id`, `createdAt`, `deletedAt`, and `version` must be protected per the contract. Allowing `state` to be sent also does not mean allowing arbitrary jumps between states.

If creating a new transition resource completes immediately, `201 Created` with the transition URI can be returned. If processing is not yet complete, `202 Accepted` can be returned with a way to track progress. Simply returning an acceptance code does not prove the target state has taken effect.

### 6.3. Outcomes That Must Be Distinguished

| Scenario | Response code usable in the example contract |
|---|---|
| Read accessible resource | `200 OK` |
| Create resource successfully | `201 Created` |
| Update or delete completed with no body returned | `204 No Content` |
| Processing request accepted but not yet complete | `202 Accepted` |
| Malformed request or input validation violation | `400 Bad Request` per this API's convention |
| Transition invalid for current state | `409 Conflict` |
| `If-Match` does not match current representation | `412 Precondition Failed` |
| Resource not found in access scope | `404 Not Found` |
| Resource confirmed removed and API chooses to disclose it | `410 Gone` per public policy |

A `SUSPENDED` product still exists; an admin API might return `200` with that state. A storefront catalog endpoint might omit it from listings. Distinguish "does not appear in this collection" from "does not exist anywhere in the system."

Business errors should provide a machine-readable code, such as `PRODUCT_STATE_CONFLICT`, along with a description and current state when the caller has permission to view it. Do not force clients to parse human-facing messages to identify error types.

## 7. Archiving, Soft Delete, Physical Delete, and Restoration

These operations have different consequences for links, data, and readability:

| Operation | Server-side data | API behavior to define |
|---|---|---|
| Archive | Business data retained | Can it be read directly? Does it appear in default lists? |
| Soft delete | Partial or full data retained, deletion marker set | What does normal GET return? Who views deleted items? Who restores? |
| Physical delete | Data purged per policy | Is a minimal ID trace retained? Can it still be restored? |

`DELETE` does not force the server to immediately remove a database row. It requests deleting the resource according to the HTTP and API contract; how data is purged internally is an implementation decision. In this example, `DELETE /products/{id}` is only valid when the resource is already `ARCHIVED`, completing by transitioning to `DELETED`.

### 7.1. DELETE Idempotency Does Not Require Identical Responses

Example policy:

```text
First DELETE /products/{id}:  204, product transitions to DELETED.
Repeat DELETE /products/{id}: 204, no additional business changes.
GET /products/{id} afterward: 404 in standard APIs.
```

Another API might return `404` on repeated DELETEs. Idempotency refers to the intended effect on the resource when repeating a request, not requiring every call to return the exact same status code or body.

A repeated DELETE must not extend retention periods, overwrite `deletedAt`, or charge another deletion fee just because the client retried. Technical logging for each request may still occur.

If the delete request includes `If-Match`, a retry after the version changed may receive `412` depending on the contract's precondition evaluation order. The repeated `204` example above assumes the request does not carry a mismatched version precondition.

### 7.2. Tombstones and Never Reusing Identifiers

A tombstone is a minimal record indicating an identifier once existed and was deleted. It helps prevent ID re-issuance, synchronize deletions, or return `410` when policy permits.

It is unnecessary to retain full product data just to preserve identifier meaning. Still, tombstone data needs appropriate scope, retention, and access control. Never use deletion history as an excuse to retain unneeded attributes indefinitely.

Even without tombstones in the operational database, identifier issuance mechanisms must avoid reassigning deleted resource IDs to other objects. For aliases or business codes that can be reallocated, separate them clearly from long-term identifiers and define how clients query history.

### 7.3. Restoration Preserves Old Identity

Restoration within the allowed window must bring back the exact object with its old `id` and valid relationships. Do not run a new creation request and call it restoration if existing links must continue pointing accurately.

Handle conditions that may have changed while deleted: business code taken, store no longer exists, related records deleted, or insufficient data left to restore. When conditions are not met, the API must reject or require conflict resolution per contract; never perform partial restoration.

After physical deletion, recoverability depends on storage policies and actually remaining data. Never promise API-level restoration merely because the system keeps operational backups.

## 8. Preventing Overwrites When Lifecycle Changes Concurrently

Suppose two people read an `ACTIVE` product at version 7. Person A archives the product, while Person B submits a rename from an older screen. If the server overwrites the entire entity from request B, the product could be edited after archiving, or even reverted to `ACTIVE` unintentionally.

Two layers must work together:

1. **HTTP preconditions:** the client sends the validator it read, such as an ETag in `If-Match`.
2. **Storage concurrency control:** conditional updates, optimistic locking, or appropriate locking so check-and-write is atomic.

Example:

```http
GET /products/8c13d94e-1a6f-4e0c-8bd0-a963b19d2f74
```

```http
HTTP/1.1 200 OK
ETag: "product-view-7"
Content-Type: application/json

{"id":"8c13d94e-1a6f-4e0c-8bd0-a963b19d2f74","name":"Bàn gỗ","state":"ACTIVE","version":7}
```

After A's update, the representation moves to version 8. B sends:

```http
PATCH /products/8c13d94e-1a6f-4e0c-8bd0-a963b19d2f74
Content-Type: application/merge-patch+json
If-Match: "product-view-7"

{"name":"Bàn gỗ sồi"}
```

```http
HTTP/1.1 412 Precondition Failed
```

The client should re-read and decide using fresh data. Do not automatically strip `If-Match` and resend, as doing so bypasses the very guard protecting users.

### 8.1. Check-Then-Write Must Be Atomic

A conditional update pattern can take the form:

```sql
UPDATE product
SET name = :new_name,
    version = version + 1,
    updated_at = :now
WHERE public_id = :product_id
  AND version = :expected_version
  AND state IN ('DRAFT', 'ACTIVE', 'SUSPENDED');
```

If zero rows are updated, the service must distinguish the cause per permissions and contract: resource missing, version changed, or state disallowed. Do not default all cases to `404`. The SQL sample only illustrates an atomic condition; a complete design also handles transactions, validation, and related records.

With JPA, optimistic locking via `@Version` can be used and failures mapped appropriately to HTTP preconditions. Do not merely read `version`, compare in memory, and then perform an unconditional write. For operations affecting multiple records, verify invariants across the entire transaction.

### 8.2. ETag Does Not Automatically Equal One Row's Version Number

An ETag represents the selected representation. A strong ETag can be derived from `version` if every change affecting that representation updates the validator and representation variants are distinguished properly. If the JSON also includes data from price lists, categories, or other calculations, using only the `product` row's version may be insufficient.

`If-Match` requires strong comparison; do not use weak ETags prefixed with `W/` for this update guard. Clients must treat ETags as opaque strings and send back the exact value provided by the server.

## 9. Java Example: Preserving Identity and Guarding State Transitions

The class below focuses on identity and lifecycle. Methods accept timestamps externally so the application service can use a unified clock source.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Product {
    public enum State {
        DRAFT, ACTIVE, SUSPENDED, ARCHIVED, DELETED
    }

    private final UUID id;
    private final Instant createdAt;
    private String name;
    private State state;
    private Instant updatedAt;
    private Instant deletedAt;
    private long version;

    public Product(String name, Instant now) {
        this.id = UUID.randomUUID();
        this.name = validName(name);
        this.createdAt = Objects.requireNonNull(now);
        this.updatedAt = now;
        this.state = State.DRAFT;
    }

    public UUID id() { return id; }
    public String name() { return name; }
    public State state() { return state; }
    public long version() { return version; }
    public Instant createdAt() { return createdAt; }
    public Instant updatedAt() { return updatedAt; }
    public Instant deletedAt() { return deletedAt; }

    public void rename(String requestedName, Instant now) {
        require(state == State.DRAFT || state == State.ACTIVE
                || state == State.SUSPENDED);
        String nextName = validName(requestedName);
        if (name.equals(nextName)) return;
        Objects.requireNonNull(now);
        name = nextName;
        touch(now);
    }

    public void activate(Instant now) {
        if (state == State.ACTIVE) return;
        require(state == State.DRAFT || state == State.SUSPENDED);
        changeState(State.ACTIVE, now);
    }

    public void suspend(Instant now) {
        if (state == State.SUSPENDED) return;
        require(state == State.ACTIVE);
        changeState(State.SUSPENDED, now);
    }

    public void archive(Instant now) {
        if (state == State.ARCHIVED) return;
        require(state == State.DRAFT || state == State.ACTIVE
                || state == State.SUSPENDED);
        changeState(State.ARCHIVED, now);
    }

    public void softDelete(Instant now) {
        if (state == State.DELETED) return;
        require(state == State.ARCHIVED);
        Objects.requireNonNull(now);
        deletedAt = now;
        changeState(State.DELETED, now);
    }

    public void restore(Instant now) {
        require(state == State.DELETED);
        Objects.requireNonNull(now);
        deletedAt = null;
        changeState(State.ARCHIVED, now);
    }

    private void changeState(State next, Instant now) {
        Objects.requireNonNull(now);
        state = next;
        touch(now);
    }

    private void touch(Instant now) {
        version++;
        updatedAt = now;
    }

    private static void require(boolean allowed) {
        if (!allowed) {
            throw new IllegalStateException("PRODUCT_STATE_CONFLICT");
        }
    }

    private static String validName(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("PRODUCT_NAME_REQUIRED");
        }
        return value.strip();
    }
}
```

Decisions reflected in the example:

- `id` is issued when creating a new object, is `final`, and has no setter. Reconstructing the object from the database must reload the persisted ID rather than calling a creation constructor that generates a new one.
- There is no arbitrary `setState` method. Each operation guards its permitted source states.
- Repeating an operation toward an already-reached state can be a no-op. For example, soft-deleting again leaves `deletedAt` unchanged and does not increment `version`.
- `restore` in the example only transitions from `DELETED` to `ARCHIVED`. If the restore endpoint requires safe retries across another deletion cycle, add request-identification rules or a deletion generation counter; inspecting only current state may not suffice.
- The `version` number here illustrates in-memory object changes. This class alone does not guarantee concurrency safety or durable persistence.

In a Spring application, the application service typically loads the object, checks permissions, validates data and additional policies, calls domain methods, and saves within a transaction. The simple example treats only a non-blank name as the data condition for activation; a real catalog may also require price, images, or approval.

If a real entity uses `@Version`, let the ORM manage the entity's version instead of duplicating the manual increment shown in this illustrative class. Domain errors must be intentionally mapped to HTTP—such as state conflicts to `409`—rather than mapping every `IllegalStateException` in the application to the same business error.

## 10. Caching, Listings, and Links When Lifecycle Changes

Keeping URIs stable lets clients keep referencing the right object, but does not automatically resolve stale cached data.

For example, when a product transitions from `ACTIVE` to `SUSPENDED`:

- The product detail cache may still hold the old representation.
- The `/products?state=ACTIVE` list cache may still include the product.
- Search or store-catalog caches may also need updates.

The API needs appropriate freshness, revalidation, or invalidation policies for each representation type. A write request to a detail URI does not guarantee all caches holding related collections automatically update properly. If conditional reads are supported, clients can send `If-None-Match` to validate cached representations; matching cases can receive `304 Not Modified`.

After deletion or restoration, consider caching of not-found responses as well. A cached `404` can prevent clients from seeing a newly restored resource until it expires or is revalidated per cache policy.

For private APIs, caching rules must also account for user or tenant scope. Never share representations or validators in a way that serves one user's data to another.

Listings also need a clear contract: which states are returned by default, whether a state filter exists, and who can list archived or deleted items. State changes between paginated requests can alter the result set; stable IDs only identify objects and do not guarantee a consistent snapshot of the entire list.

## 11. Documenting Commitments in the API Contract

OpenAPI or equivalent documentation must capture the decisions clients rely upon:

| Item | Example commitment |
|---|---|
| Identity | `id` is server-assigned, immutable, and never reused for another object |
| URI | `Location` on creation points to the product's canonical URI |
| Read-only fields | `id`, `version`, `createdAt`, `updatedAt`, `deletedAt` are server-managed |
| States | Enum, meanings, transitions, and permitted conditions |
| Writability | Which attributes are editable in each state |
| Concurrency | When `If-Match` is required, validator format, and failed-precondition behavior |
| Deletion | DELETE preconditions, repeat-call responses, and post-delete GET behavior |
| Restoration | Permissions, time window, target state, and possible conflicts |
| Listings | Default included states and supported filters |
| Retries | Idempotency mechanism if any, scope, retention, and mismatched-body handling |

Marking `readOnly` in a schema is contract documentation; the server still needs DTOs, validation, or input handling to enforce it. Declaring an enum only lists valid values and is insufficient to describe state machine edges.

Adding a new enum value can also affect clients generated against a closed enum. Compatibility, how clients handle unknown values, and release plans must be considered instead of assuming all additive changes are automatically safe.

## 12. Behaviors to Verify During Implementation

API tests should verify externally observable commitments rather than just checking whether database tables changed.

| Scenario | Observable outcome |
|---|---|
| Create then rename | `id` and canonical URI remain unchanged |
| Change slug or move store | Policy-compliant URI still locates the right product |
| Clone product | Copy gets a new identifier; original still reads accurately |
| Send input attempting to change `id` | Server enforces input policy and preserves identity |
| Request invalid state transition | Returns published error; no partial data written |
| Two requests use the same old version | Only the request meeting preconditions commits; conflicting request does not overwrite |
| Call DELETE repeatedly | Triggers no extra deletion side effects or retention timestamp changes |
| Restore within window | Exact old ID, target state, and relationships preserved |
| Identifier of deleted product | Never reissued to another product |
| User from another tenant accesses same ID | Permissions enforced across read, write, delete, and restore |
| State transition or restoration with caching | Freshness and revalidation behavior matches the contract |

Identity is what clients must trust long-term; lifecycle explains what changes are permitted on the object carrying that identity. When both are clearly specified and consistently enforced, clients can store links, retry, resolve conflicts, and track resources across states without guessing what each response means.
