# Writable field inventory

## 1. Mass assignment starts from an unclear write boundary

An order update request might only display the shipping address, quantity, and note in the UI. However, if the backend binds the entire JSON into the entity or copies every property with a matching name, the caller can additionally send `tenantId`, `ownerId`, `state`, `unitPriceMinor`, or approval information.

Those fields do not become modifiable simply because the user has permission to update the order. **Permission to perform an action on an object is different from permission to write every attribute of the object.**

Mass assignment is the situation where input can affect attributes outside the allowed scope through overly broad assignment or mapping mechanisms. It can occur at the controller, mapper, ORM, import, consumer, or a downstream data-processing layer.

A **writable field inventory** is a catalog that clearly defines what each input field is used for, whether it is writable, who may use it, in which action and state, along with the data or side effects it can alter.

The goal is not merely to list a few sensitive fields to block. It is necessary to define the allowed field set in a closed-by-default manner: a new field does not automatically gain write permission simply because an attribute was just added to the entity or mapper.

## 2. The inventory must be tied to the action, not just the entity

An order object has many different operations:

```text
CREATE_DRAFT
REPLACE_DRAFT_INPUTS
ADD_CUSTOMER_NOTE
SUBMIT_ORDER
APPROVE_ORDER
REQUEST_CANCELLATION
PROPOSE_PRICE_OVERRIDE
```

Each action has its own write contract. You should not use a single `OrderUpdate` DTO for all roles and all steps just because they all operate on the `purchase_order` table.

For example:

| Data | Edit draft inputs | Submit for approval | Approve | Record payment |
| --- | --- | --- | --- | --- |
| Product quantity | Conditional | Do not modify implicitly | Do not modify implicitly | No |
| Customer note | Per action contract | May be read-only snapshot | Do not alter approved content implicitly | No |
| Finalized price | Server-calculated from pricing source | Locked per policy | Bound to approved content | Reads exact payment obligation |
| State | Not chosen by client | Server performs transition | Server performs transition | Driven by appropriate confirmation flow |
| Approver | No | No | Server derives from real identity | No |
| Tenant and owner | Not modified via this action | No | No | No |

A field may be modifiable by a specialized workflow yet still not writable through a standard update endpoint. For instance, an authorized price adjustment is a separate action, not a reason to open `unitPriceMinor` to every order edit request.

## 3. Classify fields before deciding on mapping

| Field category | Meaning | Example |
| --- | --- | --- |
| Client-settable per contract | Proposed value may be taken and stored after validation | Customer note within allowed limits |
| Client-proposed, server-decided | Input participates in evaluation or calculation, not an authoritative result by itself | Coupon code, quantity, proposed address selection |
| Server-managed | Authoritative source resides on the server or a trusted system | Tenant, state, recalculated price, approver |
| Immutable for the action | This action must not change it even if the client knows the value | Order ID, current owner |
| Selector | Used to select the target object to operate on, not a value to reassign the key | Order ID in URL, ID of a line being edited |
| Control condition | Used to verify preconditions or identify intent | Expected version, idempotency key |

`expectedVersion=18` does not mean the client is allowed to set column `version=18`. It asks the server to accept the action only if the current version matches; upon a successful write, the server increments the version itself.

Similarly, `shippingAddressId` does not mean the backend may attach any existing address. The address must match the tenant, customer relationship, and usage conditions per policy.

### 3.1. Do not confuse response fields with writable fields

A response might include `state`, `quotedTotalMinor`, `approvedBy`, or `createdAt` for display. Presence in the response does not grant permission to send those fields back for updates.

The API should clearly declare its read model and write contract. Fetching the full response and PUTting it back is not implicitly a supported operation.

## 4. What should each inventory entry contain?

An entry can describe:

```text
WritableFieldEntry = {
    input_channel,
    action,
    field_path,
    field_classification,
    source_of_truth,
    allowed_operations,
    subject_and_object_conditions,
    lifecycle_conditions,
    validation_rules,
    affected_data_and_side_effects,
    audit_requirements,
    verification_cases,
    policy_owner
}
```

| Component | Question to answer |
| --- | --- |
| Input channel | Does the field arrive from the body, URL, query, form, import file, or message? |
| Field path | Is it a top-level field, nested field, array element, or map key? |
| Source of truth | Does the client propose it, or does the server derive it from which source? |
| Write operation | Can it be created, replaced, deleted, appended, or used only as a condition? |
| Subject conditions | Which permissions, within which tenant and object relationship? |
| Lifecycle conditions | Draft only, before shipment, or after a separate approval? |
| Side effects | Does it change pricing, resources, access rights, or invalidate an approval? |
| Verification evidence | Which tests prove that only the allowed changes occur? |

The inventory is not merely a documentation table. It must be reflected in the DTO, parser, mapper, domain methods, write statements, and tests verifying actual behavior.

## 5. Example inventory for order draft inputs

Suppose the `REPLACE_DRAFT_INPUTS` action only allows editing the address selection, product lines, promo code, and note of an order that is still in `DRAFT`.

| Path | Classification | Write rule and source |
| --- | --- | --- |
| `expectedVersion` | Control condition | Required; compared against current version, never assigned to entity |
| `shippingAddressId` | Proposed reference | Looked up within the allowed tenant and customer scope |
| `lines[*].skuId` | Proposed reference | Selects a usable SKU; does not modify the SKU catalog |
| `lines[*].quantity` | Client-proposed | Positive bounded integer; triggers server price recalculation |
| `couponCode` | Client-proposed | May be empty per contract; server validates eligibility |
| `customerNote` | Client-settable | Valid content and size; never interpreted as a command |
| `lines[*].unitPriceMinor` | Server-managed | Not accepted from this action; taken from pricing source |
| `lines[*].discountMinor` | Server-managed | Server calculates per policy, never taken from JSON |
| `quotedTotalMinor` | Server-managed | Calculated from validated lines and policies |
| `quoteRevision` | Server-managed | Records the revision actually used for pricing |
| `tenantId`, `ownerId` | Not writable via action | Taken and preserved from context or current data |
| `state`, `approvalId`, `approvedBy` | Server-managed | Only changed via the appropriate business action |
| `paidAmountMinor`, `paymentStatus` | Server-managed | Outside the draft-editing contract |

Permission to edit inputs does not mean all other data must remain strictly unchanged: changing quantity can alter the server-recalculated total price. The inventory must also document allowed dependent changes to distinguish correct behavior from mass assignment.

### 5.1. A line selector is not permission to accept an arbitrary line

If an endpoint allows editing an existing line by line ID, it must verify that the line belongs to the right order and tenant. Never merge a client-submitted line entity carrying an ID from another order.

For example, replacing the entire SKU and quantity selection may not need to accept line IDs. If the product requires preserving line identifiers, design an explicit selector and edit operation instead of exposing the entire line object to a mapper.

## 6. Collecting the inventory from every write path

In a real project, you need to trace both the input ingestion path and where the data is used:

1. What data do endpoints, controllers, consumers, imports, and administrative jobs accept?
2. Which fields and nested structures do the DTO or schema allow?
3. Does the parser have aliases, naming strategies, dynamic keys, or mechanisms for accepting extended fields?
4. Which mappers transfer input into entities, domain commands, or other messages?
5. Which columns and relationships can the repository or ORM write?
6. Which fields also influence authorization decisions, pricing, or external calls?
7. Are there other update paths using the same entity with fewer checks?

Do not look only for public setters. Writes can come from constructors, builders, reflection, generated mappers, raw maps, merge operations, or data relationship cascade configurations.

### 6.1. The inventory must include inputs not stored directly

Fields like the following can still carry security impact:

```text
force
skipApproval
includeAllTenants
onBehalfOf
sendNotificationTo
callbackUrl
```

They can alter check flows, read scopes, or external side effects without appearing as an entity column. If you only inventory data columns, these paths will be missed.

### 6.2. Authenticated sources still require a write contract

A signed message or a webhook from a valid integration does not mean it is allowed to modify every field of an object. Each event type must still be mapped to the exact action, tenant, target object, and authoritative dataset.

## 7. Payload shape is not the only boundary

### 7.1. Nested objects

Allowing the `contact` field should not be interpreted as allowing all current and future attributes of the contact entity.

You must specify the allowed leaf fields, such as:

```text
contact.displayName
contact.phoneNumber
```

If `contact` also internally contains `ownerId`, `verificationStatus`, or a user relationship, they must not automatically become writable just because the parent object was accepted.

### 7.2. Arrays

Allowing `lines[*].quantity` differs from allowing `lines[*]` as an unconstrained object. Each line needs limits on schema, element count, and relationship to the parent object.

A batch containing multiple orders must also check every single order. Permission on the first order does not cover the remaining elements.

### 7.3. Open maps

A `metadata` map might be permitted to store display data, yet must not become a bypass path:

```json
{
  "metadata": {
    "approved": true,
    "effectiveTenant": "another-tenant"
  }
}
```

Those keys do not inherently hold authority to control business logic. If a downstream layer merges metadata into the entity or uses it to select a tenant, the initial write permission has expanded through an intermediate step.

You must restrict keys, types, sizes, depth, and the places where metadata is allowed to have an effect. Naming it "metadata" does not make the data harmless.

### 7.4. Aliases and ambiguous fields

Parsers may support multiple names for the same property. The inventory must know the names actually accepted, not just the Java field names or those in documentation.

Duplicate JSON keys or representations interpreted differently across layers also require a clear handling policy. If you choose to reject ambiguous input, you must verify actual parser behavior; do not wait until the mapper and assume a single unambiguous initial value was known.

## 8. Create, PUT, and PATCH have different write semantics

### 8.1. Creation

Clients may propose initial data, but the server must set the tenant, creating actor, initial state, and system values according to policy.

If creating on behalf of someone else is supported, that is a capability requiring separate permission. Do not open `ownerId` to all callers just to satisfy a special administrative case.

### 8.2. Input replacement

PUT may replace the representation exposed by the endpoint, not implicitly the entire stored entity. A `/draft-inputs` endpoint can replace the draft input set while preserving ownership sources, audit data, and server-managed state.

Do not treat fields missing from a replacement payload as a reason to reset protected columns to default values.

### 8.3. Patching and presence state

With PATCH, you must distinguish:

```text
Field absent    : do not modify, if the contract specifies so.
Field is null   : request deletion, if deletion is permitted.
Field has value : propose setting a new value.
```

A mapper that turns every absent field into null or false can wipe data unintentionally, even when the user never sent any protected field.

After applying a patch to a candidate, all required conditions must be verified before saving. Do not validate the old entity first and then apply a patch that breaks its invariants.

### 8.4. Generic patch operations

If the API accepts operations such as `add`, `replace`, `remove`, `move`, `copy`, or `test`, the inventory must specify which operations are allowed on which paths.

For `copy` or `move`, you must consider both source read permission and destination write permission, along with effects that alter relationships. A `test` operation on a protected field can also create a value-guessing oracle if arbitrary probing is permitted.

Do not treat a syntactically valid patch-application library as having granted proper path-level authorization. For sensitive business operations, specific commands are usually easier to control than an arbitrary mechanism for editing the entire object representation.

## 9. The allowlist must be enforced along the write path

Control layers can complement one another:

| Layer | Role |
| --- | --- |
| Per-action schema or DTO | Restricts the supported input shape |
| Parser | Enforces unknown-field, alias, type, and size policies |
| Explicit mapper | Transfers only selected data into the candidate |
| Authorization | Verifies subject, tenant, object, and permission to use each capability |
| Domain method | Preserves state and invariants during mutation |
| Conditional repository | Writes only the exact target object and version per contract |
| Data constraints | Blocks certain invalid states or relationships |

A schema marked with read-only field labels or disallowing additional properties is effective only if the request-handling path actually enforces those exact rules. Child objects must be constrained accordingly and do not automatically inherit all restrictions of the parent object.

A read-only annotation in one deserialization mechanism also does not protect another mapper, a form binder, or a consumer that does not use that mechanism.

### 9.1. Why are denylists prone to gaps?

A mapper might block `isAdmin`, only for `platformRole`, `approvalBypass`, or a new relationship to be added to the entity later. If every other field is copied by default, a model change inadvertently becomes a write-permission change.

A per-action allowlist works in reverse: a new field is not opened simply because it exists. Each addition requires defining semantics, source, and impact first.

### 9.2. Unknown fields: reject or ignore?

The examples in this lesson choose to reject out-of-contract fields to prevent the client from thinking a request was applied and to help surface invalid input.

An API may choose to ignore them for compatibility, yet must prove those fields are not used in any write step or side effect. Ignoring them in the initial parser and then using the raw body in another layer breaks this guarantee.

## 10. Java example: input DTO, not the order entity

A narrow input contract:

```java
public record DraftLineInput(
        UUID skuId,
        Integer quantity) {
}

public record ReplaceDraftInput(
        Long expectedVersion,
        UUID shippingAddressId,
        List<DraftLineInput> lines,
        String couponCode,
        String customerNote) {
}
```

There are no price, state, tenant, owner, or approval fields. Nullable types allow the validator to distinguish missing fields from default numeric values when the contract requires it.

The DTO still requires validating non-empty lists, element counts, per-line values, and string limits. It does not automatically verify whether the SKU, address, or coupon is permitted for use.

The policy for rejecting unknown fields must be configured and tested on the actual endpoint parser, including nested line objects. Defining a record does not by itself prove every binding configuration rejects them properly.

### 10.1. Payloads with protected fields must be handled per contract

```json
{
  "expectedVersion": 18,
  "shippingAddressId": "f3c7f40a-4e54-4e7d-9e47-91760271d627",
  "lines": [
    {
      "skuId": "11c1234b-6e31-4de8-bc69-94a1d54a2f5f",
      "quantity": 2,
      "unitPriceMinor": 1
    }
  ],
  "customerNote": "Deliver during business hours",
  "state": "APPROVED"
}
```

Under the choice to reject out-of-contract fields, this request must not be applied: `lines[*].unitPriceMinor` and `state` are not writable inputs for this action.

Do not merely drop `state` and let the forged price slip through a child mapper. Inventory and validation must reach every path capable of affecting data.

## 11. Service example: explicit mapping and server-side pricing

### 11.1. Assumptions

The example uses Spring transactions and local data or source snapshots protected under an appropriate protocol:

- The caller already has a verified tenant context.
- Every draft modification locks the same order and uses the corresponding version.
- Address, pricing, and coupon data are read according to the system's consistency rules.
- No inventory reservation, payment capture, or external service calls are made within the illustrative transaction.
- The domain does not reuse a previous approval for modified draft content; subsequent decisions must bind to the exact content version.

### 11.2. Illustrative service

Repositories and data types must be implemented. Constructor injection is omitted; this is not a standalone runnable application.

```java
@Service
public class OrderDraftInputService {
    private final OrderRepository orders;
    private final ShippingAddressRepository addresses;
    private final DraftPricingSource pricingSource;
    private final ServerPricingService pricing;
    private final DraftInputPolicy policy;
    private final DraftReplacementFactory replacements;
    private final IdempotencyRepository idempotency;
    private final WorkflowAuditRepository audits;
    private final OutboxRepository outbox;
    private final DatabaseTimeSource databaseTime;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public DraftUpdateReceipt replaceDraftInputs(
            VerifiedActor actor,
            ReplaceDraftInputsCommand command) {

        actor.requireAuthenticated();
        command.validateSyntaxAndBounds();
        ReplaceDraftInput input = command.input();

        PurchaseOrder order = orders.lockForUpdate(
                actor.tenantId(), command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        // Object-level permission; state for a new edit is checked separately.
        policy.requireDraftInputAuthority(actor, order);

        CommandScope keyScope = new CommandScope(
                actor.tenantId(), order.id(),
                actor.canonicalSubjectId(),
                "REPLACE_DRAFT_INPUTS", command.idempotencyKey());
        String fingerprint = fingerprints.forDraftInputs(command);

        var previous = idempotency.find(keyScope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        order.requireDraftAtVersion(input.expectedVersion());

        ShippingAddress address = addresses.findUsableForOrder(
                actor.tenantId(), order, input.shippingAddressId())
            .orElseThrow(ShippingAddressNotUsableException::new);
        policy.requireCanUseAddress(actor, order, address);

        DraftPricingSnapshot pricingInputs = pricingSource.loadForDraft(
                actor.tenantId(), order,
                input.lines(), input.couponCode());

        Instant checkedAt = databaseTime.currentInstant();
        ServerQuote quote = pricing.quote(
                order, input.lines(), input.couponCode(),
                pricingInputs, checkedAt);

        DraftReplacement replacement = replacements.fromAllowedInputs(
                order, input, address, quote);
        policy.requireValidReplacement(actor, order, replacement);

        int changed = orders.replaceDraftInputs(
                actor.tenantId(), order.id(), order.version(),
                replacement, checkedAt);
        if (changed != 1) {
            throw new ConcurrentOrderChangeException();
        }

        audits.appendDraftInputsReplaced(
                actor, order, replacement, checkedAt);
        outbox.appendOrderDraftChanged(
                UUID.randomUUID(), actor.tenantId(),
                order.id(), order.version() + 1);

        DraftUpdateReceipt receipt = new DraftUpdateReceipt(
                order.id(), order.version() + 1,
                quote.totalMinor(), quote.revision());
        idempotency.insert(keyScope, fingerprint, receipt);
        return receipt;
    }
}
```

The `final` dependencies must be initialized via constructor. With typical proxy-based Spring transactions, calls must go through a managed bean, and repositories must use the proper transaction manager.

`fromAllowedInputs()` must construct the candidate from individually selected fields. It must not hide a full-entity or raw-map copy inside. `ServerQuote` must be constructed from trusted pricing data, not deserialized from the body and treated as a server result.

The repository's `replaceDraftInputs()` must preserve the scope of the order, child lines, and transaction. If replacing the line set, replace only the lines of the exact order and tenant; never use an arbitrary client-supplied ID to update another entity.

### 11.3. Parent SQL update with an explicit column list

```sql
UPDATE purchase_order
SET shipping_address_id = :authorizedAddressId,
    coupon_code = :normalizedCouponCode,
    customer_note = :normalizedNote,
    quoted_total_minor = :serverTotalMinor,
    quote_revision = :serverQuoteRevision,
    updated_at = :checkedAt,
    version = version + 1
WHERE tenant_id = :verifiedTenantId
  AND id = :orderId
  AND state = 'DRAFT'
  AND version = :expectedVersion;
```

This is an illustrative parent update; line data and other constraints must be handled within the same transaction. The `:` tokens are bound parameters of the data access layer.

The price and revision values come from the server quote, not from a field with the same name in JSON. Success requires the updated parent row count to equal 1.

An explicit column list helps limit write impact, yet still does not replace authorization, address validation, pricing, or domain preconditions.

## 12. Sensitive fields require dedicated actions

A solid inventory often exposes groups of fields that should not be combined in a broad update endpoint.

| Need | Action that can be separated | Conditions to protect |
| --- | --- | --- |
| Change owner | Transfer ownership | Source and target permissions, tenant, old grants, audit |
| Change state | Submit, approve, cancel | Valid transitions, evidence, and version |
| Special price change | Propose or approve override | Authority, limits, reason, and approval if needed |
| Assign role | Manage assignments | Permission ceiling, scope, and separation of duties |
| Record payment | Process command or verified confirmation | Confirmation source, idempotency, and financial effects |
| Change tenant | Dedicated transfer workflow | All data relationships and administrative domains |

Separating actions is not merely changing the URL. The DTO, permissions, domain logic, and write path of that action must genuinely differ from the standard update contract.

Do not let an admin role automatically make every field writable. Tenant administration also has boundaries, and a strong operational permission still does not inherently allow disabling financial invariants or spoofing an approving actor.

## 13. Pitfalls to avoid in mappers and ORMs

### 13.1. Same-name copying does not understand authority

A property-copying utility may know data types, yet does not know that `state` can only change after approval verification, or that `ownerId` does not belong to the caller's authority.

If using a code-generated mapper, configuration must explicitly express the allowed mapping list and include appropriate checks when models change. Never assume every new property with a matching name is a safe write.

### 13.2. Detached entities or cascading relationships

Accepting an entity graph from the client and merging it into the persistence context can affect both relationships and child entities depending on configuration. Having the root entity match the order does not prove every node in the graph belongs to that order.

You should select data by command and load authoritative relationships on the server, rather than trusting an object graph with client-constructed IDs.

### 13.3. Default values overwriting protected data

An input missing `approved` can become `false` if sharing a model and using a mapper that does not distinguish presence. An input missing a relationship field can cause unintended link deletion.

The issue is not only attackers adding fields. It is also how binders and mappers handle absent or null fields to alter unauthorized data.

### 13.4. Do not reset owner to the current editor

When an administrator edits a note, automatically assigning `owner=currentActor` is also a semantically incorrect modification even though the owner did not come from the client. The true source of a field may be existing stored data, not always the current actor.

## 14. Write permission depends on state and current data

A field on the allowlist can still be non-writable under specific circumstances:

- The address cannot be changed after the shipping milestone per policy.
- Quantity cannot be changed once content has been approved, except through a dedicated amendment flow.
- A staff-only note must not be writable by a customer even though both reside on the order.
- A reference code used as a deduplication key may not be arbitrarily modifiable like a display label.

Therefore, you need to combine:

```text
field belongs to action contract
AND actor has permission on the object
AND specific write operation is allowed
AND current state permits it
AND post-change candidate preserves invariants
```

### 14.1. Check-then-write must protect the same version

If you read `DRAFT`, wait, and then write the entire entity after the order is already `APPROVED`, input data can overwrite the approved snapshot or current state.

Locks, expected version, and conditional updates must prevent accepting a write under a state different from the verified conditions. All related edit paths must follow the appropriate protocol.

### 14.2. Do not use input fields as their own allow condition

Do not check `input.state == DRAFT` to decide edit permission and then write the input into the entity. Authoritative state must be read from the current object.

Similarly, a `skipRepricing` or `approvedDiscount` flag must not disable a mandatory calculation step just because it is present in the request.

## 15. Error responses, audit, and schema changes

### 15.1. Reporting out-of-contract fields

You can use a stable code such as `FIELD_NOT_ALLOWED` with an appropriately scoped public path. Do not return the full list of internal entity properties or a stack trace to explain which fields do not exist.

A field outside the contract differs from a field with an invalid value or a field merely non-modifiable in the current state. The error contract should help the client distinguish them while upholding a non-disclosure policy beyond the caller's permissions.

Do not echo a payload containing forged prices or forged state back as a read model that the UI treats as server-accepted data. The response must reflect the canonical result or the actual error.

### 15.2. Audit records accepted changes

Audit can record the action, actor, tenant, object ID, before and after versions, modified field groups, pricing source, and policy revision.

If a request is rejected before acceptance, do not emit events indicating the order changed. If a mandatory audit or outbox write fails inside the transaction, do not commit the remaining business data alone.

Do not log full bodies or secrets merely to detect unexpected fields. You can log controlled paths and reason codes aligned with investigation privileges.

### 15.3. Adding a field is a change requiring write-permission review

When an entity, DTO, schema, or message gains a new field, determine:

- Is it a field the client is allowed to propose?
- If so, which actions and conditions permit it?
- Does it affect permissions, pricing, state, or deduplication sources?
- Does it open a path through a nested object or shared mapper?
- Which inventory entries, mappings, documentation, and tests must be updated?

A simple entity change should not automatically open a new API capability. This is the primary benefit of a closed input contract and explicit mapping.

## 16. Testing mass assignment based on the inventory

### 16.1. Testing forbidden fields and nested layers

| Scenario | Result to prove |
| --- | --- |
| Add `state=APPROVED` to draft edit action | Does not transition state or create approval |
| Add a different tenant or owner | Does not change ownership domain or access other data |
| Add forged unit price or total | Does not affect the price accepted by the server |
| Add permission, role, or bypass flag in a child object | Does not grant out-of-contract capabilities |
| Add field inside individual `lines` elements | Validation reaches every object, not just top-level |
| Use aliases or different naming styles | Does not bypass the actual binding contract |
| Use metadata and let a consumer process it further | Metadata is not elevated into an authoritative property |
| Use a line selector belonging to another order | Does not update or misattach a child entity |

Under the example's reject-unknown-field policy, a request containing a forbidden field is rejected in full with no new business changes. Do not assert only the HTTP status code; inspect the database, events, and background jobs to ensure no side effects occurred before returning the error.

### 16.2. Testing allowed fields and derived effects

Changing a valid quantity must update the exact line and let the server recalculate pricing per policy. A valid note affects only the data allowed by the inventory, without changing owner or state.

Do not write a generic test requiring every field absent from the payload to remain unchanged, because derived data such as totals may legitimately change. Compare against the exact declared impact set.

Test addresses, SKUs, and coupons from the wrong tenant, wrong relationship, or that are unusable. Being on the allowlist does not replace authorization on the referenced object.

### 16.3. Testing PATCH and presence

1. Absent fields do not cause unintended data resets.
2. Null only clears fields and in states where permitted.
3. The post-patch candidate still satisfies all invariants.
4. Move or copy operations do not read from sources or write to destinations outside the contract.
5. Test operations cannot be used on protected paths outside disclosed permissions.
6. Duplicate keys or ambiguous structures are handled per the chosen parser policy.

### 16.4. Testing concurrency, retries, and transactions

Use independent transactions with barriers or latches to orchestrate races:

```text
A. Draft edit request waits while the order is submitted or approved.
   Result: draft inputs are not written onto a changed state in violation of policy.

B. Two edit requests target the same version.
   Result: handled per version protocol, never silently overwriting newer data.

C. Request uses a stale quote or pricing source.
   Result: verified or recalculated per pricing source contract,
   never using a client price field to resolve conflict.
```

A failure in mandatory audit or outbox must roll back the associated writes. A response lost after commit must be recovered via idempotency without creating a second edit. Reusing the same key with a changed payload must conflict by fingerprint.

Do not use `sleep` as evidence of concurrency testing. Mocking repositories does not prove real database locks and commit boundaries.

### 16.5. Testing all entry points and model changes

Execute relevant cases across web APIs, mobile, forms, imports, batches, and consumers capable of producing the same effect.

When adding a new entity field, confirm it does not automatically become writable input on older endpoints. For a new DTO or schema, verify the field is confirmed in the inventory and the mapping performs only permitted changes.

## 17. Design mistakes to avoid

| Practice | Why it creates a logic vulnerability | Alternative approach |
| --- | --- | --- |
| Bind request directly into entity | Exposes unintended fields and relationships | Per-action DTO and explicit mapping |
| Update permission grants editing every field | Ignores action- and attribute-level permissions | Inventory by actor, action, object, and state |
| Block only a few sensitive fields | New fields easily become writable by default | Closed allowlist |
| Allowing parent object allows all child fields | Misses nested mass assignment | Constrain each path and element |
| Valid ID permits attaching relationship | Can pick resources outside tenant or parent object | Verify authorization and reference relationship |
| Read-only annotation or docs are enough | Other binders or write paths may exist | Enforce and test across all channels |
| Drop unknown fields upfront but use raw body later | Permissions return through an intermediate layer | One consistent input source contract |
| PATCH missing field becomes null or false | Unintentionally overwrites data | Explicit presence representation and delete operations |
| Metadata merged into entity | Turns extension data into authoritative permissions | Separate namespaces and restrict all usage sites |
| Client price or state used to pick conditions | Caller decides their own edit permissions | Server sources and authoritative state machine |
| Admin bypasses all field restrictions | Crosses tenant boundaries and business workflows | Scoped administrative actions with explicit ceilings |
| Error response assumed to have no effect | Data may already be written or events emitted | Verify post-error state and protect transactions |

## 18. Inventory exercise

Build a field inventory for the actions: create draft, replace draft inputs, submit for approval, and propose price override in a multi-tenant order system.

For each field or path, determine:

1. Is it client-settable, client-proposed, a selector, a control condition, or server-managed data?
2. In which actions and states can it be created, replaced, or deleted?
3. Which source determines tenant, owner, price, state, and approval evidence?
4. How must referenced objects and child elements be checked for relationships?
5. Which data or side effects can it influence beyond the directly stored column?
6. How do the mapper and repository ensure only the declared change set is written?
7. Can a new entity or metadata field appear on an older write path?
8. Which tests prove that payloads with forged price, state, or owner produce no unauthorized effect, including via imports and queues?

An effective inventory connects the input contract with authority, data sources, and actual write effects, so that adding a field or opening a new action never silently expands business operation privileges.
