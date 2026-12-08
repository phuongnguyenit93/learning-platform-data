# Command object allowlist

## 1. A command object must limit the intent a client can express

A **command object allowlist** is the practice of designing an input object that contains only the fields a caller is allowed to propose changing for a specific use case. Subject identifiers, authoritative state, and derived data are obtained from server sources, never automatically accepted from the payload.

For example, a command to edit draft order content may allow changing the title, note, and proposed products/quantities. It should not contain `approvedBy`, `tenantId`, `ownerId`, `approvalRequired`, or a total amount that the client can write directly into the entity.

This lesson belongs to the **Mass Assignment** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The goal is to prevent callers from exploiting overly broad binding or mapping to alter prices, change permissions, take over ownership, or bypass approval steps.

Mass assignment does not require a malformed payload. A field such as `approvalState = APPROVED` may be a valid enum value yet still not be permitted in a draft-editing command.

OWASP recommends using dedicated DTOs for accepted fields and allowlisting when binding into objects with additional attributes. DTOs/allowlists restrict writable data, yet do not replace object- and operation-level authorization. [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html).

## 2. How does mass assignment cross the trust boundary?

### 2.1. Example of direct entity binding

```java
// Unsafe example for analysis.
public PurchaseOrder update(UUID orderId, PurchaseOrder submitted) {
    submitted.setId(orderId);
    return repository.save(submitted);
}
```

Suppose `submitted` is constructed directly from the request. The entity may contain both user-editable fields and server-only managed fields. Forcing the ID from the path does not automatically protect the remaining fields.

A payload might attempt:

```json
{
  "title": "Equipment purchase request",
  "approvalState": "APPROVED",
  "approvalRequired": false,
  "ownerPrincipalId": "attacker-controlled-principal",
  "createdByPrincipalId": "another-principal",
  "totalMinorUnits": 1,
  "lines": [
    {
      "productId": "selected-product",
      "quantity": 10,
      "unitPriceMinorUnits": 1,
      "approvedQuantity": 1000
    }
  ]
}
```

The ID values here only illustrate intent; a real system must still parse exact types. Even when all values are validly typed, the sensitive attributes still fall outside the authority of the draft-editing action.

### 2.2. Binding into an immutable object also requires inspecting the ingestion surface

Having no setters or using a Java record does not automatically eliminate mass assignment. If the constructor accepts `isAdmin`, `ownerId`, or `approvalState` from external data, an attacker can still attempt to supply values for them.

What must be controlled is the set of accepted inputs and the source of each value, not merely the mutable/immutable form of the class.

### 2.3. Mapping after a DTO can reopen the vulnerability

A system with DTOs can still be unsafe if it subsequently:

- Retains all unknown fields in a `Map<String, Object>` and merges them into the entity.
- Uses one large shared DTO for requesters, reviewers, and administrators.
- Automatically copies every property with a matching name from request to domain.
- Uses entities in nested objects or lets the ORM attach/merge a client-supplied graph.
- Accepts a property path string and invokes arbitrary setters/reflection.

A mapper is not inherently a vulnerability in every case. The risk is automatic mapping expanding the write surface whenever fields are added to DTOs/entities while the use case has not been re-evaluated.

## 3. Classifying fields by source and semantics

Example use case of replacing the entire content of a draft order:

| Field or data group | Can the caller propose it? | Handling |
| --- | --- | --- |
| `title`, `requesterNote` | Yes | Validate length/value and apply to the exact action |
| `lines[].productId` | Yes, as a selected reference | Verify product/tenant/usage permission; do not bind product entity |
| `lines[].quantity` | Yes | Validate quantity, aggregate limits, and business caps |
| `expectedVersion` | Yes, as a precondition | Compare against server version; do not assign as current version |
| Order ID from URL | Yes, as a selector | Look up in verified scope and check permission on the object |
| Acting tenant and principal | Not taken from body as authority | From verified authentication and tenant context |
| Business owner, creator, requester | Not modified via this command | Separate action if business rules permit |
| State/approval/approver | No | Determined by corresponding domain operation |
| Authoritative unit price, currency, total | Not written from body | Looked up/calculated from server data and policy |
| Audit timestamp, grant reason, internal traces | Not forged via payload | Server records genuine evidence per operation |

A field allowed as input does not mean its value is permitted for use. A valid product ID may still belong to another tenant; a validly typed quantity may still exceed product limits.

In particular, `expectedVersion` is caller-submitted data meant solely to detect stale writes. Copying it into `entity.version` and saving defeats concurrency control.

## 4. One command for one clear business intent

### 4.1. Separate content editing from state transitions and permission changes

| Use case | Business input potentially needed | Server-decided values |
| --- | --- | --- |
| Replace draft content | Title, note, products/quantities, expected version | Tenant, owner, price, total, new version |
| Submit | Object ID and version/context to confirm | Target state and approval round |
| Approve | Version/content viewed, reason code, or required evidence | Reviewer actor, accepted decision, aggregate state |
| Propose owner transfer | Target ID and expected epoch/version | Source owner, real actor, deadline, and transfer policy |
| Grant role | Target subject, proposed role/scope, contract duration | Real grantor and permitted grant limits |

Do not lump everything into an `UpdatePurchaseOrderRequest` containing every field and rely on the frontend only sending a subset. The backend must know which action is requested and its corresponding permissions.

### 4.2. Per-use-case allowlist vs. per-role allowlist

Some fields may be valid for a special use case, such as proposing a price override. That is not a reason to include `unitPrice` in every caller's draft-editing command.

You can create a dedicated command/endpoint with its own capability, rationale, and policy. If a product requires dynamic field-level authorization within the same use case, it must verify the proposed field set before mutating, rather than silently ignoring unauthorized fields and reporting success as if the entire intent was applied.

In this lesson's illustrative contract, a payload containing a field outside the allowlist causes the entire command to be rejected. No valid partial update is committed before a forbidden field is detected at the end of the payload.

### 4.3. Do not rely on a denylist as the sole mechanism

```java
// Easy to miss gaps when new sensitive fields are added to the entity.
copyAllPropertiesExcept(request, entity, "isAdmin", "ownerId");
```

When `approvalRequired`, `creditLimit`, or a new nested object is added, an old denylist may not know to block it. An allowlist works in the opposite direction: without an explicit reason, a new field does not automatically become a permitted input for the use case.

## 5. DTOs and internal commands in Java

### 5.1. Request model contains only accepted fields

Example using Jakarta Validation:

```java
public record ReplaceDraftContentRequest(
    @NotNull @Min(0) Long expectedVersion,
    @NotBlank @Size(max = 120) String title,
    @NotNull @Size(max = 2000) String requesterNote,
    @NotNull @Size(min = 1, max = 50)
    List<@NotNull @Valid RequestedLineRequest> lines
) {}

public record RequestedLineRequest(
    @NotNull UUID productId,
    @NotNull @Min(1) @Max(1000) Integer quantity
) {}
```

The annotations belong to Jakarta Validation; `UUID` and `List` belong to the standard Java library. These are illustrative types that can be placed in appropriate files during real implementation.

The example policy is **full replacement of editable content**: the request must provide title, note, lines, and expectedVersion. `requesterNote = ""` may be used to clear the note content; `null` is not automatically treated as having the same meaning. Partial updates require a different contract.

The nested DTO contains only product ID and quantity. It is not a `Product` or `PurchaseOrderLine` entity carrying price, tenant, associations, and internal fields.

### 5.2. Construct the command via explicit mapping

```java
public record RequestedLine(UUID productId, int quantity) {}

public record ReplaceDraftContentCommand(
    UUID orderId,
    long expectedVersion,
    String title,
    String requesterNote,
    List<RequestedLine> lines
) {
    public ReplaceDraftContentCommand {
        lines = List.copyOf(lines);
    }
}
```

HTTP adapter example:

```java
@PutMapping("/purchase-orders/{orderId}/draft-content")
public DraftReceipt replaceDraftContent(
        @PathVariable UUID orderId,
        @Valid @RequestBody ReplaceDraftContentRequest request) {

    TrustedActor actor = authenticatedActors.current();
    VerifiedTenantContext tenant = tenantContexts.currentVerified();

    List<RequestedLine> lines = request.lines().stream()
        .map(line -> new RequestedLine(line.productId(), line.quantity()))
        .toList();

    ReplaceDraftContentCommand command = new ReplaceDraftContentCommand(
        orderId,
        request.expectedVersion(),
        request.title(),
        request.requesterNote(),
        lines);

    return application.replaceDraftContent(
        tenant, actor, command, requestMetadata.idempotencyKey());
}
```

Here, actor and verified tenant context are separate arguments obtained from trusted mechanisms; they are not deserialized from the request body. Order ID remains a caller-chosen selector and will be verified on the object in the application service.

A record does not make every object contained inside immutable. Defensive copying prevents the command from using a list modified after validation. Non-HTTP entry paths must also perform appropriate validation/domain checks, rather than assuming controller `@Valid` ran for all callers.

### 5.3. Do not fall back to the raw payload after mapping

Once the command is constructed, pricing, domain, and persistence steps use the command and server facts. Do not additionally pass `rawBody`, an extra-fields map, or a client entity alongside so a downstream helper can look up "missing" properties.

If an internal command contains server-added fields, do not reuse that exact class as the public request model. A type having a convenient constructor does not mean every constructor argument is for the client to decide.

## 6. Processing at the application service and domain

### 6.1. Validate before mutating the entity

An illustrative processing flow:

```java
public DraftReceipt replaceDraftContent(
        VerifiedTenantContext tenant,
        TrustedActor actor,
        ReplaceDraftContentCommand cmd,
        String idempotencyKey) {

    commandRules.requireValid(cmd);

    return transactions.execute(tx -> {
        PurchaseOrder draft = orders.lockByTenant(tenant, cmd.orderId());
        access.requireCanReadReceipt(actor, tenant, draft);

        IdempotencyClaim claim = idempotency.claim(
            tenant.id(), actor.principalId(), "REPLACE_DRAFT_CONTENT",
            idempotencyKey, fingerprints.replaceDraftContent(cmd));

        if (claim.isCompleted()) {
            return claim.originalReceipt();
        }

        access.requireCanEditDraft(actor, tenant, draft);
        draft.requireDraftAndVersion(cmd.expectedVersion());

        ProductSelection products = catalog.requirePurchasableProducts(
            tenant, actor, cmd.lines());
        quantityRules.requireAllowed(cmd.lines(), products);

        ReplacementLines replacement = pricing.buildFromServerData(
            tenant, draft, cmd.lines(), products);

        draft.replaceDraftContent(
            cmd.title(), cmd.requesterNote(), replacement);
        draft.invalidateCurrentQuote();

        orders.saveDraftContentOrThrow(tenant, draft, cmd.expectedVersion());

        DraftReceipt receipt = audit.appendDraftContentChanged(
            tenant, actor, draft);
        outbox.appendDraftContentChanged(receipt);
        idempotency.complete(claim, receipt);
        return receipt;
    });
}
```

This is a skeleton using Spring's `TransactionTemplate`; the dependencies are illustrative contracts, not a complete program ready to copy and run directly.

The key point is that the domain does not receive an entity already mutated by the client and then check if it is valid. References, quantities, and pricing data are verified/constructed before applying deliberate changes.

### 6.2. Write only the changes belonging to the operation

For the order header, the SQL statement might look like:

```sql
UPDATE purchase_order
SET title = :validated_title,
    requester_note = :validated_note,
    total_minor_units = :server_calculated_total,
    quote_id = NULL,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :order_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

Tenant, owner, creator, and approval state are not in the set of fields written from the client by this action. The total amount is updated from the server result, not from a similarly named property in the request.

Replacing order lines must follow the chosen semantics: new/updated lines must have server-managed tenant, parent, ID, and price. In the full-replacement model here, the payload must not attach an existing line entity belonging to another object into the order.

Verify the updated row count and keep header/line updates, audit, outbox, and idempotency in the same transaction. Every related writer must follow the corresponding state/version and locking protocol.

### 6.3. Validation and allowlisting protect different things

`@Min(1)` blocks a negative quantity, yet does not decide whether the caller is permitted to edit quantity on this order. `@NotNull` on an owner ID does not make that field an allowed input.

Conversely, a DTO lacking an owner field still does not stop a caller from modifying someone else's object via the path ID. You need all of: allowed field set, object authorization, value validation, and operation invariants.

## 7. The allowlist must cover the entire object graph

### 7.1. Nested entities are a path that reopens the write surface

Example of a DTO that looks concise yet remains dangerous:

```java
public record EditDraftRequest(
    String title,
    List<PurchaseOrderLine> lines
) {}
```

If `PurchaseOrderLine` has `unitPrice`, `approvedQuantity`, `tenantId`, or a `product.owner` relationship, callers can attempt to assign those fields. The root DTO lacking `isAdmin` does not prove the nested graph is safe.

Every node receiving data needs a schema/DTO suited to the command. Allowing `lines` does not mean allowing every descendant of `lines`.

### 7.2. IDs inside nested objects are only references requiring verification

If a use case lets the client send a line ID to edit an existing line, you must verify that the line belongs to the exact parent and tenant, and define which fields are modifiable on that line.

If only selecting a product is needed, accept `productId` and have the server load the valid product. Do not allow a client-submitted `product` object to be merged by the ORM as a new product or catalog update.

### 7.3. Be careful with open maps and metadata

An `extensions` or `metadata` field may be valid for storing user data. However, it needs a clear namespace, type/size bounds, and usage rules.

Do not flatten metadata into the entity, mix it into policy variables, or interpret keys like `approvalRequired`, `role`, or authoritative property paths. Custom data remains data; it never automatically becomes an administrative command.

## 8. Distinguishing JSON body from form/model binding in Spring

### 8.1. `@RequestBody` goes through a message converter

Spring reads and deserializes `@RequestBody` via `HttpMessageConverter`; `@Valid` can apply Bean Validation to the created object. Therefore, the JSON surface must be controlled at the request type, converter/parser, and appropriate mapping. [Spring Framework: RequestBody](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestbody.html).

Do not treat `@Valid` as a field allowlist. It validates constraints on the already-deserialized object; it does not declare which fields represent valid business intent.

For the strict contract in the example, configure and test the converter to reject unknown properties at both root and nested objects, while handling duplicate keys and coercion per contract. Do not assume every default configuration across frameworks/applications behaves identically.

If an API chooses to ignore unknown fields for compatibility, ignoring them is not itself mass assignment provided those fields are genuinely never bound, mapped, or used downstream. However, it does not provide the explicit rejection behavior of the example and must be verified all the way to the write path.

### 8.2. Property binding of `@ModelAttribute` uses a different mechanism

With a dedicated form DTO editing only title/note/version, property binding can be restricted:

```java
@InitBinder("editDraftForm")
void configureEditDraftForm(WebDataBinder binder) {
    binder.setAllowedFields("title", "requesterNote", "expectedVersion");
}
```

This snippet applies to `WebDataBinder` and property binding of the corresponding model/form. It does not automatically become a JSON deserialization allowlist for every `@RequestBody`.

Spring recommends models dedicated to web binding or appropriate constructor binding; if using property binding, bindable properties should be restricted via `allowedFields`. Both the nested graph and accepted constructor parameters must be examined. [Spring Framework: Model Design and InitBinder](https://docs.spring.io/spring-framework/reference/6.2/web/webmvc/mvc-controller/ann-initbinder.html#webmvc-ann-initbinder-model-design).

If rejecting suppressed fields is required, the application must inspect/handle the binding result appropriately; a field not being assigned does not automatically mean the request returned an error.

### 8.3. Constructor binding is only safe with a constructor taking the right inputs

An immutable form accepting only valid editable fields can reduce the property-binding surface. Yet a constructor already accepting `approved`, `ownerId`, or `roles` from the request remains an overly broad contract for a draft-editing action.

Do not rely on "no setters" or a single serialization annotation as proof in place of verifying the source of each field and every actual binding path.

## 9. Partial updates and JSON Patch need separate allowlists

### 9.1. Missing, null, and empty values are not the same

| Input in partial update | Semantics to define |
| --- | --- |
| Field omitted | Leave unchanged or no change requested |
| Field equal to `null` | Clear value if the field allows it, or reject |
| Empty string | A real value, potentially valid for note yet invalid for title |
| Empty array | Request to replace the element set with empty, subject to invariants |

A DTO using only nullable fields cannot distinguish missing from null if the adapter does not preserve presence information. You can use a three-state change representation such as keep/set-value/clear, or a well-designed patch format.

Do not merge all fields from a detached entity with default values, because an omitted field can wipe important flags or data.

### 9.2. JSON Patch is not permission to edit every path

JSON Patch describes a sequence of operations targeting a JSON document, with paths and a `from` source on certain operations. That standard defines how to modify a document, not which business properties an actor is allowed to edit. [RFC 6902: JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html).

If supporting patch for draft content, restrict allowed operations and paths per the API profile. For instance, patch only a representation consisting of allowed title, note, and line structure, then convert the result into a validated command.

Do not allow patching the entire entity representation directly and checking only a few fields at the end. Points to examine:

- Paths are parsed/canonicalized per JSON Pointer rules; do not simply use `startsWith("/lines")` to allow all nested fields.
- `replace /lines` can carry a subtree containing price or tenant; the subtree must still follow the allowlist schema.
- If supporting `copy` or `move`, consider source read permission, destination change permission, and affected invariants.
- `test` on a secret field can become a value-probing oracle; do not assume every non-write operation is permitted.
- Patch steps are ordered and can shift array positions; policy must evaluate the actual target or constrain the representation narrowly enough.

The entire command must be validated and applied atomically per contract. Do not mutate a managed entity operation-by-operation only to discover a forbidden path at the end.

## 10. Preserving the allowlist across mappers, persistence, and background processing

### 10.1. Explicit mapping creates a reviewable change boundary

Instead of automatically copying every property, invoke purposeful domain methods or configure mappings only for selected fields.

If `approvalRequired` is later added to a DTO/entity, adding that field should not automatically route it from payload to database. Contract/mapping changes must be reviewed as input-authority changes, not merely adding a convenient property.

### 10.2. Domain methods must preserve invariants

A public `setState()` setter in a generic utility can reopen a workflow bypass path. Domain operations such as `submit`, `approve`, and `replaceDraftContent` must verify their own preconditions and never accept an arbitrary client-chosen target state.

Similarly, creator/requester, ownership, or role must not change via a description-editing command. Changing such relationships requires a dedicated action with separate permissions, data binding, and audit.

### 10.3. Messages and imports are not trusted by default

A worker receiving JSON and calling `convertValue` into an entity can repeat the exact same mass assignment flaw as a controller. Verify the producer/scope, use an appropriate command schema, and enforce invariants at the application/domain boundary.

Adapters may differ in how they parse, yet must never differ on which fields are authoritative. Do not add an admin/import "update all fields" endpoint and use it for regular requests to bypass the primary DTO's restrictions.

### 10.4. The database does not know which fields the caller is allowed to send

Enums, foreign keys, and `CHECK` constraints can verify valid types/relationships, yet `APPROVED` is still a valid enum value and another owner ID can still be an existing foreign key.

Constraints support storage invariants, not command contracts and authorization. Least-privilege database rights, state/version checks, and purposeful writes must still be combined.

## 11. Audit, idempotency, and safe changeability

### 11.1. Recording forbidden fields without copying sensitive payloads

You can log the action, verified actor/tenant, rejected field/path to the necessary extent, reason code, request ID, and schema/policy version. Bound path count, length, and log content so deeply nested or oversized payloads do not cause secondary costs.

There is no need to log full tokens, private data, or the entire entity just to prove extra fields were present. A client without permission on an object should also not receive errors containing internal values of that object.

### 11.2. Replay must bind to the exact accepted command

The idempotency fingerprint uses clearly defined semantic inputs along with order ID/version and tenant/principal/action namespace. Do not fingerprint a raw map and then execute with a DTO that strips fields under different rules without a consistent contract.

In the example's strict API, payloads outside the allowlist are rejected before business steps execute; no sensitive changes are applied simply because a key was previously valid.

A retry of a completed command returns the historical receipt per read-permission policy without re-running the mapper on the current entity. If a key is reused with different content, reject as a conflict.

### 11.3. Adding a field is a security contract change

When adding a field to a command, explicitly specify its source, who may supply it, allowed values, impact on state/price/permissions, and downstream mappings.

A field appearing in a response does not mean it belongs in a request. Do not share read models and write commands just to reduce class count when they carry different data authority.

New role-dependent or nested fields must be verified across existing adapters. Do not update only the documentation schema while forgetting converters, mappers, or legacy import paths.

## 12. Testing the allowlist with validly typed but unauthorized payloads

### 12.1. Baseline and forbidden field set

Start with a valid draft-edit request, then incrementally add sensitive fields or alter nested structures. Observe both the response and committed data.

| Scenario | Guarantee required |
| --- | --- |
| Valid title/note/lines on permitted draft | Only allowed content and server-derived data change |
| Add `approvalState`, `approvedBy`, `approvalRequired` | Does not bypass workflow; strict API rejects whole command |
| Add tenant/owner/creator/requester in body | Does not change authoritative relationships via this action |
| Add unit price/total at root or line level | Does not write client price into authoritative data |
| Forbidden field has the exact same value as current | Still handled per field contract, does not open a future write path |
| Nested product/entity has internal fields | Does not merge object graph outside allowlist |
| Line ID from another parent or tenant | Does not attach/hijack child object |
| Valid product ID outside scope | Blocked by authorization/reference policy |
| Extra field in array item or deep inside object | Checks not limited to root |
| Metadata map contains sensitive field names | Not flattened or interpreted as policy/domain properties |
| Immutable DTO/constructor with sensitive inputs | Lack of setters is not treated as sufficient protection |
| JSON with unknown/duplicate fields or unexpected coercion | Behavior matches chosen converter/parser contract |
| Form has property path outside `allowedFields` | Property not bound; if strict required, returns proper error |
| Only configure `@InitBinder` then send JSON `@RequestBody` | Tests confirm JSON has its own protection mechanism |
| Partial update missing/null/empty | Does not accidentally clear or reset unintended data |
| JSON Patch with sensitive path/from or broad subtree | Does not bypass allowlist via paths, copy/move/test, or full-object replace |
| High-role caller without permission on the order | Field allowlist is not confused with object permission |
| Order no longer draft or stale version | Content not modified based on stale checks |
| Mapper/persistence/audit/outbox failure | No partially committed update |
| Retry with same key, different content | Does not reuse result as if same command |
| Add new field to entity or read DTO | Does not automatically open new writable field on existing command |
| Send same intent via message/import/mobile adapter | Same input boundary and invariants preserved |

### 12.2. Observe mutations, not just error codes

For rejected payloads, verify owner, tenant, creator, requester, approval state, price, total, child relationships, and decision data remain unaltered illegally. There must be no approval outbox or external side effects just because a binder/mapper ran before returning an error.

For valid requests, confirm server-managed fields retain their true sources: actor from authentication, tenant from context, price from catalog/policy, and version incremented per successful write.

For concurrency, use real transactions to trigger cases where state/owner/version changes before the write. A command matching the allowlist still requires current permissions and preconditions.

The DTOs, Java skeletons, and SQL statements in this lesson are design illustrations; they have not been executed as a complete application.

## 13. Application exercise

An API currently uses a shared `UpdateOrderDto` for draft editing, approval, owner transfer, and import. The DTO has title, lines, owner, tenant, state, reviewer, total, and a metadata map. The controller uses a property-copy function and then calls repository save.

Redesign it:

1. Which commands should be separated by business intent, and which client-submitted fields are allowed for each command?
2. Specify server sources for actor, tenant, ownership, price, state, and audit metadata.
3. Design nested DTOs so the client selects product/quantity without editing the catalog or attaching someone else's child object.
4. Define the contract for JSON unknown/duplicate fields, form binding, and partial updates if needed.
5. Write explicit mapping and domain operations instead of copying all properties.
6. Where do authorization, state/version, idempotency, and transactions live so all adapters obey the same invariants?
7. Add tests proving a new field on the entity/read model does not automatically become a new write permission.

A command allowlist delivers value when it establishes a clear input boundary from adapter to domain and persistence. Only data fitting the use case is allowed across that boundary; authoritative values are determined by the server, and every change must still satisfy object permissions and business rules at write time.
