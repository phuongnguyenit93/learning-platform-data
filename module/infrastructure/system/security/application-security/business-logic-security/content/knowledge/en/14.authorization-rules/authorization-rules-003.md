# Field authorization: controlling read and update permissions per data field

In the **Authorization Rules** chapter, field authorization is deciding which fields of a specific object a subject is allowed to read or modify in the current context and business state. Access to an order does not imply permission to view internal cost, edit unit price, or mark the order as paid.

In the business logic security module, field-level authorization prevents price tampering, owner reassignment, forged approval evidence, and internal data leaks. This mechanism must combine with object-level authorization, state machines, business invariants, and transactions; a list of editable fields in the UI is insufficient to protect server-side data.

This lesson uses an order example. Rules in the example are chosen to illustrate design principles, not as default rules for every sales system.

After this lesson, you will be able to:

- Distinguish object-level permissions, field-level permissions, and input value validation.
- Design read and write contracts containing only data the caller is permitted to use.
- Prevent mass assignment and unauthorized updates via nested properties or patches.
- Protect sensitive fields across read APIs, search, data export, and caches.
- Test permissions across a matrix of subjects, objects, fields, and operations.

## 1. Permission to edit an order does not mean permission to edit every property

Suppose a customer is allowed to update the note on a draft order. They send additional fields:

```http
PATCH /orders/o-123
Content-Type: application/json

{
  "customerNote": "Deliver during business hours",
  "unitPrice": 1,
  "total": 1,
  "paymentStatus": "PAID",
  "customerId": "customer-other",
  "tenantId": "tenant-other"
}
```

If the server takes the entire body and binds it onto the entity, checking “this order belongs to the current customer” might still pass before ownership fields are overwritten. The object is then persisted with a price, state, or organization scope chosen by the client.

This is a form of mass assignment: data the caller is not permitted to control enters the storage model via overly broad mapping. However, field authorization is broader than defending against mass assignment; it also covers read permissions, state-dependent permissions, and permission to use attributes in queries.

Another case occurs on the read side:

```json
{
  "id": "o-123",
  "total": 1200000,
  "internalCost": 600000,
  "fraudScore": 82,
  "internalInvestigationNote": "Information for handling team only"
}
```

A customer may be allowed to view the order yet forbidden to see these internal fields. Hiding them with CSS does not change the fact that the API already sent the data to the client.

## 2. Three distinct questions that must be checked

| Check layer | Question | Example |
| --- | --- | --- |
| Object-level permission | Is the subject allowed to act on this object? | Customer may only edit their own order within the right tenant |
| Field-level permission | Within that action, which fields may be read or changed? | May change note, but not `paymentStatus` |
| Validation and invariants | Are the value and post-change combination valid? | Note does not exceed length limit; total matches line items |

A unit price of `1` may be valid in data type and technical range, yet the customer still lacks permission to set unit prices. Conversely, someone permitted to edit a note may send an overly long string and fail validation.

Policy can be expressed as two independent decisions:

```text
canRead(actor, object, field, context)

canWrite(actor, object, field, operation, proposedValue, context)
```

Write decisions may depend on the operation type: setting a value, clearing a value, adding an item, or replacing a relationship. Being allowed to read a field does not implicitly grant edit permission; being allowed to submit a new secret also does not necessarily allow reading back the stored secret.

Data used for authorization decisions must come from the authenticated context and authoritative object. Never base permission checks on `tenantId`, `ownerId`, or state that the request itself is trying to change.

## 3. Example field policy for an order

Suppose the system has these rules:

- Customers read appropriate information on their own orders.
- Customers edit only notes and shipping addresses while the order is `DRAFT`.
- Changing quantity is a separate line-item action forcing recalculation of prices and related conditions.
- Authoritative unit prices, totals, and actual discounts are calculated by the server from data and applicable rules.
- Operations staff read or write internal data within their assigned scope.
- Payment status changes only through the authenticated payment processing flow.

| Field | Read permission in example | Write permission in example |
| --- | --- | --- |
| `id`, `state`, `version` | Subject permitted to read order | Not freely updatable; input version is a comparison precondition |
| `customerNote` | Owning customer and authorized support staff | Owning customer when `DRAFT`; staff via dedicated business command if granted |
| `shippingAddress` | Owning customer and team needing delivery data | Owning customer when `DRAFT`, after address validation |
| `items[].quantity` | Subject permitted to read corresponding line items | Via quantity-change command, with line validation and business recalculation |
| `items[].unitPrice`, `total`, `discountAmount` | Customer allowed to see applied pricing on own order | Server-calculated; not accepted directly via customer patch |
| Proposed `couponCode` | Per apply-code operation contract | Client may propose a code; server decides validity and discount amount |
| `paymentStatus` | Customer allowed to view appropriate payment status | Authoritative payment flow only |
| `internalCost` | Finance team with order scope | Controlled cost-data process, not via general order patch |
| `fraudScore`, investigation notes | Risk handling team with appropriate scope | Authorized assessment or investigation flow |
| `tenantId`, `customerId` | Returned only when needed by contract and permitted | Server-determined or conditional admin action |

These rules are context-dependent. A static “editable fields” list is insufficient if a field is only editable while the object is a draft, belongs to the right customer, and matches the expected version.

Do not treat a staff role as permission to edit every field. Delivery support staff are not automatically permitted to alter prices or mark orders as paid.

## 4. Designing inputs around an allowed field set

A foundational safeguard is separating the persistence model from the input command model:

```text
Entity Order
  holds state, owner, pricing, payment, and internal data

CustomerDraftPatch
  holds only note, address, and version precondition
```

Never bind the client body directly onto the entity and attempt to restore forbidden fields afterward. In between, assigned values may be read by validation, listeners, or business logic.

Do not copy the entire body and delete a few dangerous fields. When `approvedBy`, `riskOverride`, or a new relationship is added to the entity, blocklists are easily missed. The allowed field set must be explicitly defined per command.

A note-update request might require only:

```http
PATCH /orders/o-123/customer-details
Content-Type: application/json

{
  "expectedVersion": 7,
  "customerNote": "Call before delivery"
}
```

The contract must decide how unknown or read-only fields are handled. For command APIs needing clear feedback, rejecting the entire payload containing unsupported fields before updating is preferable. Do not partially apply fields silently, leaving the client believing every field was accepted.

The input field set still does not replace object and state permissions. The same valid DTO does not allow customer A to edit customer B's order or an order that has transitioned into a disallowed stage.

## 5. Distinguishing omitted fields from fields set to null

In a partial update, three intents differ:

```text
customerNote omitted      → leave unchanged
customerNote = ""         → set empty string if contract permits
customerNote = null       → clear value if contract permits
```

If a DTO uses only a nullable field, the server cannot tell whether the user omitted it or intentionally wants to clear it. This is especially dangerous for security-relevant attributes like recipient, permission scope, or identity data.

An internal type can represent presence explicitly:

```java
record PatchField<T>(boolean present, T value) {
    static <T> PatchField<T> absent() {
        return new PatchField<>(false, null);
    }

    static <T> PatchField<T> supplied(T value) {
        return new PatchField<>(true, value);
    }
}

record AddressInput(
        String recipientName,
        String street,
        String city,
        String countryCode) {
}

record CustomerDraftPatch(
        long expectedVersion,
        PatchField<String> customerNote,
        PatchField<AddressInput> shippingAddress) {
}
```

The example uses Java 16+ records. The input parser must construct `absent` or `supplied` accurately from actual input; the snippet does not configure a JSON library on its own.

If the address is mandatory, a command sending `shippingAddress = null` must be rejected even though the customer is allowed to edit the address. Write permission on a field does not mean every deletion or every value is valid.

`expectedVersion` is the version the user observed, not a new version value the client is permitted to write into the database.

## 6. Java illustration: checking permissions on the requested field set

The following code applies only to the endpoint updating a customer's draft note and address. Actor data is built from the authenticated context; order data is loaded from the server.

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

enum OrderState {
    DRAFT, SUBMITTED, FULFILLING, COMPLETED, CANCELLED
}

enum OrderField {
    CUSTOMER_NOTE,
    SHIPPING_ADDRESS,
    ITEM_QUANTITY,
    UNIT_PRICE,
    TOTAL,
    PAYMENT_STATUS,
    TENANT_ID,
    CUSTOMER_ID,
    INTERNAL_COST,
    FRAUD_SCORE
}

enum Capability {
    EDIT_OWN_DRAFT_CUSTOMER_DETAILS
}

record CustomerActor(
        UUID tenantId,
        UUID customerId,
        Set<Capability> capabilities) {
}

record OrderAccessView(
        UUID tenantId,
        UUID customerId,
        OrderState state) {
}

final class CustomerFieldPolicy {
    private static final Set<OrderField> WRITABLE = Set.of(
            OrderField.CUSTOMER_NOTE,
            OrderField.SHIPPING_ADDRESS);

    private CustomerFieldPolicy() {
    }

    static void requireWritable(
            CustomerActor actor,
            OrderAccessView order,
            Set<OrderField> requestedFields) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(order);
        Set<OrderField> requested = Set.copyOf(requestedFields);

        require(Objects.requireNonNull(actor.tenantId())
                .equals(order.tenantId()));
        require(Objects.requireNonNull(actor.customerId())
                .equals(order.customerId()));
        require(actor.capabilities().contains(
                Capability.EDIT_OWN_DRAFT_CUSTOMER_DETAILS));
        require(order.state() == OrderState.DRAFT);
        require(WRITABLE.containsAll(requested));
    }

    private static void require(boolean allowed) {
        if (!allowed) {
            throw new SecurityException("Field update is not allowed");
        }
    }
}
```

`requestedFields` must be derived from actual presence of input fields after schema validation. Do not let the client send a list saying “I am only editing the note” while the mapper still applies other body properties.

The function does not validate address contents, note length, version, or transactions. Those responsibilities remain required in the execution flow. For internal staff, use separate appropriate policies and commands; do not skip checks with an `if admin then allow all` branch.

The allowed set omits `ITEM_QUANTITY` because the example uses a separate quantity-change command. That does not mean the field is permanently immutable; it specifies clearly which endpoint is responsible for checking and recalculating consequences.

## 7. Nested data and relationships also require authorization

Allowing `shippingAddress` edits does not mean allowing every nested property underneath:

```json
{
  "shippingAddress": {
    "street": "New Street",
    "verifiedBy": "staff-9",
    "riskExempt": true,
    "customerId": "customer-other"
  }
}
```

The input address model must contain only user-proposed values. Server-managed verification flags and owner relationships must not appear in normal edit commands.

If the client selects a `savedAddressId`, the server must verify that address is within the scope permitted for the order. Permission to edit a reference field does not grant permission to attach any object whose ID is known.

Similarly, for an order line:

```http
POST /orders/o-123/items/item-7/change-quantity
```

The server must verify that `item-7` actually belongs to `o-123`, in the right tenant, is editable in the current state, and does not exceed quantity rules. Do not validate the order and the line item separately while ignoring the relationship between them.

Replacing an entire array can implicitly delete or alter items and fields not directly visible in the payload. The contract must verify full consequences or use commands keyed by stable IDs rather than letting an arbitrary entity structure be replaced.

## 8. Generic patches must validate every operation

If an API supports patch operations like `add`, `replace`, `remove`, `copy`, `move`, or `test`, permissions are not just a list of target paths.

| Operation | What must be checked |
| --- | --- |
| `add`, `replace` | Write permission at target, data type, value, and structural impact |
| `remove` | Delete permission and invariants after the field or element disappears |
| `copy` | Read permission on source and write permission on target; prevent copying secret fields into public ones |
| `move` | Read and removal permission at source, write permission at target, plus relationship constraints |
| `test` | Read or verification permission on the corresponding information; true/false results can leak data |

Dangerous example:

```json
[
  {
    "op": "copy",
    "from": "/internalInvestigationNote",
    "path": "/customerNote"
  }
]
```

Checking only that the customer may write `/customerNote` misses the read from an internal source. Likewise, `test` on a sensitive field can turn into a value-guessing oracle even if the response never returns that field directly.

Paths must be parsed according to exact syntax and normalized to a canonical representation. Do not check using `startsWith("/shippingAddress")` because another field name or a path decoded differently across layers may carry different meanings. Path escape sequences and array indexing syntax must be handled consistently.

Never use array index position as proof of owning an element. For concurrently mutable arrays, use versions and ID relationships to ensure the operation applies to the exact line item that was checked.

Patches may be applied to an in-memory candidate copy to verify the final effect, yet each individual operation must still be validated. Comparing only before-and-after states misses `test` operations leaking data or operation sequences that access forbidden sources and then revert results.

## 9. Enforcing read permissions with explicit response models

Never return the storage entity directly hoping the client reads only UI-needed fields. A customer response model might contain only:

```java
record CustomerOrderResponse(
        UUID id,
        String state,
        long totalMinor,
        String currency,
        String customerNote,
        long version) {
}
```

The mapper pulls only permitted readable data to build this DTO. Neither `internalCost`, `fraudScore`, nor investigation notes exist in the customer response type. Internal business endpoints use projections tailored to staff permissions and object scope.

Separate input and output models. A field returned to the customer like `total` can still be strictly non-writable by the customer. Reusing one bidirectional DTO easily turns read access into accidental edit permission.

If `fields=id,total,internalCost` is supported, the requested set is only a client proposal. The server must intersect it with the readable set, then reject or return the valid subset per an explicit contract. Never include an attribute merely because the client knows the field name.

For flexible query APIs, check nested fields, expanded relationships, and every loaded object. Permission to read an order node does not grant permission to read every customer, transaction, or note node linked from it.

Omitting a field altogether, returning `null`, or returning a masked value must be defined by API semantics. Do not let the client interpret `null` as real data when the caller actually lacks read permission.

## 10. Filtering, sorting, and aggregation can also leak fields

Hiding `internalCost` from JSON is insufficient if customers can freely send:

```http
GET /orders?internalCostLessThan=700000
GET /orders?sort=internalCost
```

Whether an order appears in results, its ordering, or total record counts can reveal information about cost. An API can accidentally expose an attribute-guessing channel without ever returning that attribute.

Dedicated policies are needed for these usages:

- Fields allowed in filters or search predicates.
- Fields allowed for sorting.
- Fields allowed for grouping, summing, grouped counting, or reporting.
- Data allowed to influence autocomplete suggestions and validation feedback returned to clients.

Internal queries may use hidden fields when the subject holds appropriate permissions. The issue is preventing unauthorized callers from steering a query into a data-inference oracle.

Metadata also requires scrutiny. `totalCount`, detailed error messages, `ETag` values, or modification timestamps can disclose that hidden data exists or changed. Systems should evaluate those signals against response contracts and sensitivity rather than assuming all metadata is harmless.

## 11. Writing data in the same boundary as permission checks

A safe update flow can proceed as:

```text
authenticate subject and validate command structure
normalize field names and determine the actual requested field set
reject unsupported properties or ambiguous payloads

BEGIN TRANSACTION
  load order within verified tenant scope
  protect version via lock or conditional update
  check object-level permission from stored data
  check state and permissions on every field and operation
  validate values and referenced relationships
  build candidate state only from permitted changes
  recalculate server-managed values if the action requires
  verify business invariants
  persist only permitted attributes and increment version
  write audit, outbox, or idempotency result as needed
COMMIT

build response per read permissions, do not serialize entire entity
```

SQL example for a note-only update command:

```sql
UPDATE orders
SET customer_note = :validated_note,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND customer_id = :authenticated_customer_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

The statement leaves no room for the client to write `total`, `tenant_id`, or `payment_status`. Affected row count must be checked: zero updated rows is not success and must not explicitly reveal whether the object does not exist, permissions differ, or state changed.

This SQL does not replace the entire policy. It illustrates binding the update to the examined object and version. Other permission conditions must be checked according to authoritative sources and the system's consistency requirements.

When the note is not supplied, do not run a statement setting the note to null. The command executor must preserve the distinction between requesting no change and requesting deletion.

## 12. Business invariants extending beyond a single permitted field

Suppose the customer is allowed to change `items[].quantity`. After changing from one unit to ten units, the system must recalculate total amount, discount eligibility, related fees, and business resource constraints.

Do not simultaneously accept `quantity = 10` and `total = 1000` and treat them as a valid pair simply because both are numbers. One input field can be an intent while the other is a server-computed outcome.

Similarly:

- Changing an address can affect delivery zones, shipping fees, or pricing rules.
- Changing the recipient account on a payout request can invalidate a prior approval.
- Changing an object's organizational unit can change who is permitted to approve it.
- Changing a user's permissions can produce a forbidden combination even if each individual permission is known.

If a change affects approved or finalized content, it must be blocked in the current state or routed through a revision workflow with re-evaluation. Allowing field edits while keeping all old approvals can become a business bypass.

Therefore, field authorization defines what a subject may propose to change. The business service must still determine consequences, dependent data, and conditions to commit the entire change.

## 13. Read and write paths outside the primary endpoint

Policies must follow data across every path able to access it:

| Access path | What to protect |
| --- | --- |
| List APIs and detail APIs | Same object limits and appropriate fields |
| CSV exports or reports | Never export hidden columns simply because the user can view the screen |
| Async export tasks | Define permissions at creation, execution, and download per policy; protect result files |
| Emails, notifications, webhooks | Send only data the recipient or receiving system is allowed to know |
| Bulk APIs | Check each object and field; specify atomicity or per-item outcomes clearly |
| Admin tools and imports | Never let a generic mapper bypass field permissions and invariants |
| Audits and logs | Never dump full secret values merely to explain changes |
| Workers or consumers | Never treat a service account as permission to edit every attribute |

If a bulk operation spans orders in different states, permission to edit the first order does not grant permission for the entire batch. Return individual outcomes or roll back the batch per contract, never silently updating forbidden items.

A service account should be allowed to perform specific command types within an appropriate scope. Allowing the payment flow to update `paymentStatus` does not mean it may change the order owner or edit investigation notes.

## 14. Caching, data masking, and error responses

### Caching scoped correctly to permissions

If an internal response containing internal cost is cached solely by `orderId`, a subsequent customer request might mistakenly receive the same content. Caches must differentiate tenant, object, and relevant permission context, or cache internal data and apply a safe projection on each response.

When permissions or policies change, appropriate expiration or invalidation rules are required. Naming a cache key “private” does not guarantee authorization isolation.

### Server-side data masking

If a user may see only part of a phone number or address, the server should generate the exact permitted representation. Sending the full value and masking it in the UI still exposes data over the network, developer tools, and alternative clients.

Masking values does not prevent all inference. Filters, search, and endpoint variants capable of returning full copies must also be evaluated.

### Errors must not become a secret-reading API

Validation or conflict messages can accidentally include the full entity, old values, or internal investigation reasons. Errors returned to clients must follow the same minimum-data principle.

Stable error codes can let clients handle unsupported fields or disallowed operations. There is no need to list sensitive internal fields the caller is not allowed to know merely to explain why a payload was rejected.

## 15. Testing with a subject, object, and field matrix

First, build a matrix covering:

```text
subject: owning customer, other customer, in-scope staff, out-of-scope staff
object: same tenant, different tenant, valid or invalid parent–child relationship
state: DRAFT, SUBMITTED, in progress, completed
operation: read, set value, clear, add item, filter, export data
field: public, user-editable, server-managed, sensitive internal
```

Key write test cases:

| Test case | Expected result |
| --- | --- |
| Customer edits note on own draft order | Only note and version change per command |
| Same customer edits note on finalized order | Blocked by state rule |
| Customer edits another customer's or tenant's order | Data remains unchanged |
| Supplies price, total, owner, or payment status | No forbidden field is applied |
| Edits address with nested verification flags | No forged verification evidence is written |
| Uses address or line item from another object | Blocked by relationship and object permissions |
| Omits field, sends null, and sends empty string | Distinct semantics match the contract |
| Payload has duplicate keys, aliases, or ambiguous path syntax | Rejected or parsed uniformly per contract; validator and writer never interpret differently |
| Patch removes a required field | Does not leave state violating invariants |
| Patch copies from secret field into readable field | Does not expose source data |
| Patch tests an unreadable field | Provides no unauthorized value-guessing oracle |

Key read test cases:

- Customer responses contain no internal cost, fraud score, or investigation notes.
- List, detail, relationship expansion, and export APIs respect the same policy.
- Clients requesting sensitive columns via field-selection parameters do not receive those columns.
- Filters, sorts, aggregates, and error messages do not become channels to read forbidden properties.
- Cached responses for staff are never served to customers or other tenants.
- Logs, export files, and webhooks do not contain full entities beyond recipient permissions.

Directly inspect the JSON structure and persisted database state after requests. Checking only that the UI hides a column or that an API returns an error code misses many cases.

## 16. Testing contention and tracking permission changes

Important integration cases:

| Scenario | Expected result |
| --- | --- |
| Order transitions out of `DRAFT` while customer edits | Stale update does not pass state or version guards |
| Two concurrent edits based on the same version | No silent overwrite violating update contract |
| Ownership or scope changes during operation | Authorization decision is not misapplied to the new state |
| Staff permission revoked before sensitive operation | Behavior matches the system's defined effective boundary |
| Quantity-change command fails after preparing recalculation | Quantity and total never diverge after commit |
| Retry of a side-effecting command | No duplicate effect; if idempotent, fingerprint binds exact object and command |
| Export task runs or is downloaded after permissions change | Applies defined policy; file URL does not become indefinite read access |

For permissions depending on mutable data, explicitly choose reads, versions, locks, or appropriate decision sources. A `canEdit()` helper run before the transaction does not protect against changes between check and write.

Audits should record subject, object, command type, names of modified fields, before–after versions, and outcome. For sensitive data, record old–new values only when genuinely needed and in storage with proper access controls; never dump entire payloads by default.

Repeated attempts to alter server-managed fields, probe internal properties, or use cross-tenant references are useful signals for investigation. They do not replace denial decisions at request-handling time.

## 17. Applying field authorization to an API

1. Inventory object fields and classify them by business meaning, authoritative source, and sensitivity.
2. Specify separate read and write permissions for each subject, object relationship, and relevant state.
3. Create input DTOs or commands with allowed field sets; separate them from entities and responses.
4. Define semantics for omitted, null, delete, arrays, and nested attributes.
5. Validate schemas, paths, and individual operations before applying changes to persistable data.
6. Check permissions against authoritative data, then run validation, value recalculation, and invariant checks inside a consistency boundary.
7. Build appropriate response projections; extend controls to queries, exports, caches, and notification channels.
8. Test forbidden fields, wrong objects, wrong states, ambiguous payloads, and concurrent updates.

Field authorization protects the meaning of each attribute: who may know it, who may propose changes, and which system holds authority to set its value. When these decisions are enforced consistently alongside object permissions and invariants, a structurally valid request can never turn into permission to alter arbitrary object data.
