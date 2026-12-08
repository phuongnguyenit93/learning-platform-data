# Nested property binding: controlling data assignment into nested attributes

## 1. Lesson objectives

In the **Mass Assignment** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **nested property binding** is the process of mapping input into attributes nested deep inside an object structure.

For example, data may be supplied into deliveryAddress.city, lines[0].quantity, or budgetAccount.owner.id, depending on the protocol and binder supported by the application.

Nested binding helps build convenient APIs. Risk arises when callers can control branches or attributes that the current action does not allow modifying, especially when input is bound directly into entities and related objects.

After this lesson, you will be able to:

- Identify the boundary between permitted nested input data and the authoritative object graph.
- Understand why a root-level-only allowlist is insufficient.
- Separate value objects, entity references, and child collections when designing commands.
- Prevent price tampering, forged approvals, relationship hijacking, or modifying shared objects via nested payloads.
- Handle PATCH, null, lists, and property paths with clear semantics.
- Test nested binding paths together with transactions, scopes, and business states.

## 2. Binding can go deeper than fields visible on a form

A JSON structure might be:

~~~json
{
  "deliveryAddress": {
    "recipientName": "Recipient",
    "street": "Illustrative Street",
    "city": "Illustrative City"
  }
}
~~~

If the command allows only these three values, the structure above can be valid. However, the entity used in the system might also contain:

~~~text
deliveryAddress.verificationStatus
deliveryAddress.verifiedBy
deliveryAddress.sourceAddressBookEntry.id
deliveryAddress.internalRiskFlags
~~~

If the binder or mapper automatically traverses the entire object graph, callers can attempt to submit those additional branches even when the UI does not display them.

### 2.1. Nested JSON and property paths are two input forms

Some mechanisms accept JSON objects. Some mechanisms can accept path-style field names, for example:

~~~text
deliveryAddress.city
lines[0].quantity
budgetAccount.owner.personId
~~~

The exact meaning depends on the protocol, parser, and configuration. Not every JSON key containing a dot is automatically interpreted as a path.

What must be verified is which attributes the input forms actually supported by the endpoint can reach. Blocking one syntax has no effect if the endpoint still accepts an alternate representation.

### 2.2. Trust boundary

~~~text
Caller-proposed input
    → decode per contract
    → command with allowed attribute set
    → verify permissions, scope, state, and data
    → domain applies specific changes
    → persist authoritative data
~~~

Do not shorten this into:

~~~text
Input
    → bind/merge directly into managed entity
    → save entire graph
~~~

Setters, relationships, and persistence fields do not equate to a public API for callers to modify.

## 3. A mass assignment example through a child branch

Suppose an endpoint allows editing the description, delivery address, and line quantities in a purchase request. The server has already verified that the actor is allowed to edit request X.

Conceptual handler:

~~~java
PurchaseRequest update(Actor actor, RequestId id, Map<String, Object> input) {
    var request = requests.findById(id)
            .orElseThrow(NotFound::new);

    authorization.requireCanEdit(actor, request);
    graphMapper.merge(input, request);

    return requests.save(request);
}
~~~

If `graphMapper` can traverse deeply and assign any matching property, the caller tries:

~~~json
{
  "deliveryAddress": {
    "city": "Illustrative City",
    "verificationStatus": "VERIFIED",
    "verifiedBy": "trusted-service"
  },
  "lines": [
    {
      "id": "line-12",
      "quantity": 1,
      "pricingSnapshot": {
        "unitPriceMinor": 1,
        "discountPercent": 100
      }
    }
  ],
  "budgetAccount": {
    "id": "another-budget",
    "tenantId": "another-tenant",
    "limitMinor": 999999999
  }
}
~~~

Control layers bypassed may include:

- Address verification status that should only be set by an authoritative service.
- Prices and discounts that must follow server-side snapshots/policies.
- Permission to use or edit the related budget account.
- Tenant boundary of the referenced object.
- The action of changing links, which differs from editing regular content.

Not every application will bind these branches. The vulnerability depends on the actual mapping path. The lesson is to restrict deliberately, rather than relying on callers not knowing the entity structure.

### 3.1. Allowing deliveryAddress is not enough

A check inspecting only top-level field names can let everything underneath deliveryAddress pass through.

The allowlist must answer:

~~~text
deliveryAddress:
  recipientName: accepted
  street: accepted
  city: accepted
  verificationStatus: not accepted
  verifiedBy: not accepted
  sourceAddressBookEntry: not accepted through this command
~~~

The same rule applies to individual elements of lines, not just the collection name.

### 3.2. Permission to edit parent is not permission to edit related objects

An actor permitted to edit a purchase request is not implicitly permitted to edit the budget account, customer profile, user, or price list referenced by the request.

If persistence can propagate changes to related entities, a nested payload can affect multiple objects even when the handler only explicitly calls save on the root object.

You must control both the assigned values and the boundary of which entities are allowed to change.

## 4. Classify each branch before designing binding

| Branch type | Example | Appropriate ingestion approach |
|---|---|---|
| Value object owned by root | Delivery address snapshot | Accept only permitted values; construct value object via intentional code |
| Reference to another entity | budgetAccountId | Accept ID if action allows; load and verify entity on server |
| Child collection within aggregate | Order lines | Intent-driven commands; verify each ID belongs to exact parent and tenant |
| Computed data | pricingSnapshot, totalMinor | Calculate or read from authoritative source; never bind from standard edit input |
| Workflow evidence | approval, approvedBy, paidAt | Created/changed only by the corresponding command |
| Permission relationships | owner, members, roles | Dedicated permission-management actions with appropriate checks |
| Open metadata | Custom labels/attributes | Constrain semantics and types; never feed back into binder to alter domain |

A nested structure can contain multiple branch types. A single generic merge rule cannot be applied to all of them.

### 4.1. Value object does not mean every field is editable

An address snapshot may contain both user-entered data and server-side verification results. The command accepts only the portion decided by the user.

If changing the address invalidates verification, the domain must reset the status accordingly. Never retain an old VERIFIED status for new address content.

### 4.2. ID reference differs from object patch

If the endpoint only allows selecting an existing budget account, the input should express that selection per contract, not as an entire budgetAccount entity whose fields can be merged.

Accepting budgetAccountId is still not safe enough: you must check selection permission, tenant, business relationship, and account state.

Selecting an account and modifying the account's limit are two different actions.

## 5. Designing a closed input contract at every level

### 5.1. Safe root DTO with open child DTO still carries risk

An UpdateRequestInput containing only address where address has a full entity type continues to expose the binding surface underneath.

Similarly:

~~~text
Root DTO with allowlist
    → nested Map<String, Object>
    → generic mapper entering domain
~~~

can still create mass assignment.

You must control every node reachable by input: field names, value types, depth, and permitted child types.

### 5.2. Intent-driven command example

~~~java
record DeliveryAddressInput(
        String recipientName,
        String street,
        String city) {
}

record LineQuantityInput(
        LineId lineId,
        int quantity) {
}

record ChangeLineQuantitiesCommand(
        RequestId requestId,
        long expectedContentRevision,
        List<LineQuantityInput> changes) {
}
~~~

The types above merely illustrate the contract. They contain no owner, tenant, verification, pricing snapshot, approval, or budget entity.

You can use separate commands—ReplaceDeliveryAddress, ChangeLineQuantities, AddLine, or RemoveLine—instead of one input tree allowing edits to every branch.

A narrow DTO does not replace permissions, value validation, and state checks. It reduces the range of changes a command can express.

### 5.3. Both root and nested unknown fields need a policy

If choosing to reject out-of-contract fields:

~~~text
Unknown field at root level:
    reject.

Unknown field inside deliveryAddress:
    reject.

Unknown field inside any changes element:
    reject.

Unsupported branch:
    reject before causing side effects.
~~~

Do not check only top-level fields while ignoring the schema of collection elements.

If choosing to ignore unknown fields for compatibility, ensure those fields are never read from the raw payload by another converter, mapper, event builder, or worker to produce side effects. A pipeline that simultaneously "ignores" and keeps raw input for later merging is inconsistent.

### 5.4. Read model is not automatically a write model

An API may need to return:

~~~text
line.id
line.quantity
line.pricingSnapshot.unitPriceMinor
line.pricingSnapshot.currency
line.approvalStatus
~~~

for UI display. This does not mean the endpoint accepts that entire structure back on update.

Separate inputs by action and outputs by read permission. Do not take a full response and deserialize/merge it directly back into the entity merely for form convenience.

### 5.5. Sensitive blocklists cannot cover the entire graph

Blocking owner, role, and status at the root level can miss:

~~~text
account.owner
members[0].role
workflow.approval.status
lines[0].pricingSnapshot.approvedUnitPrice
~~~

New names or new branches in an entity can also appear automatically on the binding surface if the mechanism allows all properties.

A closed-contract allowlist ensures a new domain field does not automatically become a permitted input.

## 6. Property paths, converters, and dynamic types

### 6.1. Overly broad prefix allow rules can expose sensitive descendants

Patterns equivalent to "everything under address" or "every property in lines" must be examined carefully.

If the domain later adds address.verificationStatus, an old wildcard can inadvertently allow callers to modify it.

Define allowed paths/semantics down to the appropriate level, combining node types and commands. Do not rely solely on string checks starting with a prefix.

### 6.2. Validate representation after protocol-accurate decoding

If an endpoint supports property paths, control the set of segments as parsed by the parser per contract.

Do not combine multiple escaping/normalization rules across layers and assume they yield the same path. Reject ambiguous syntax or unsupported forms instead of rewriting them into another path.

JSON, form, or path-based patch formats may have different representations. Support only specified and tested forms; never infer an allowlist across all formats from one raw string.

### 6.3. ID converters must not bypass scope

A converter can turn an ID string into an entity. If it performs a global lookup before the application checks permissions, nested binding can attach cross-tenant entities into the graph.

An easier-to-control option is decoding the ID into a value type, after which the application layer loads the entity within the appropriate tenant/scope and verifies the relationship.

If the system has converters returning entities directly, prove they enforce the right context, authority, and error behavior. Never assume "the converter found the entity" means the caller is allowed to use/edit that entity.

### 6.4. Subtype selection is also a privilege requiring restriction

With polymorphic binding, callers must not specify an arbitrary internal class to gain extra fields.

You can map discriminators into a permitted set of business subtypes. Each subtype still needs its corresponding schema and permissions.

The concern here is preventing type switching from exposing attributes such as internalLimit, permissions, or verified. A class name or type hint is not proof of authority.

### 6.5. Open metadata must remain strictly data

A custom map may be valid for labels or product extension data. Define its namespace, types, sizes, and usage rules.

Do not feed that map back into a binder/mapper to interpret keys as domain property paths. A field accepted as metadata must not become a command to alter owner or state in a subsequent step.

## 7. Child collections are a critical boundary

### 7.1. Element IDs must belong to the exact parent

An actor permitted to edit request X is not automatically permitted to edit line L of request Y.

For each lineId, the server must establish:

~~~text
line belongs to the request being processed
line belongs to the exact tenant
action on the line is permitted
line is still in an appropriate state
related version or relationships are not altered against intent
~~~

Do not fetch a global line from input and call setParent(X) before checking. That action can turn a quantity update into moving a line item between requests.

### 7.2. Indices are not durable identities

lines[0] is a position in a representation, not necessarily the business line the caller viewed if the list ordering just changed.

You can use stable IDs and expected revisions for line-level commands. If the API truly uses indices, clear snapshot/version rules are required.

Do not allow sparse or overly large indices to make the binder allocate giant structures. Bounds must be checked early enough, before unnecessary allocations.

### 7.3. Duplicate IDs require an explicit contract

Two elements with the same lineId can be interpreted differently:

~~~text
validator checks first element
mapper takes last element
summing logic adds both
repository saves only one line
~~~

In the illustrative quantity-change command, reject duplicate lineIds. Never silently pick first-wins/last-wins in one layer while another layer uses a different meaning.

### 7.4. Update, replace, add, and remove differ

If changes is the list of lines needing quantity edits:

- Unmentioned lines remain unchanged.
- Omitting a lineId does not mean deleting the line.
- New lines are not accepted via this command.
- Invalid quantity must not be interpreted as an implicit delete command.

If the API chooses full collection replacement, specify what happens to omitted lines and verify deletion permissions and business impact.

A mapper replacing an entire collection or persistence deleting omitted elements can produce effects broader than what the caller is allowed to perform. That must be a domain decision, not an out-of-contract side effect.

### 7.5. Checking individual elements is insufficient for the whole set

After each line is valid, you may also need to check line count, total quantity, total amount, currency, or product constraints.

Prices and discounts come from the request's authoritative pricing source/snapshot, not from caller-submitted nested pricing data. Do not assume the latest price always applies if the business contract locked another snapshot.

## 8. PATCH and merge must have unambiguous semantics

### 8.1. A partial object does not inherently state merge or replace

Caller sends:

~~~json
{
  "deliveryAddress": {
    "city": "New City"
  }
}
~~~

Two interpretations can diverge:

~~~text
Merge:
  only changes city, keeping recipientName and street.

Replace:
  replaces entire address with new object;
  recipientName and street were not provided.
~~~

If the validator assumes replace while the mapper performs merge, or vice versa, final data can differ from validated data.

Publish explicit semantics per action. A ReplaceDeliveryAddress command can require all fields for the new value object. An address-patch command must explicitly represent operations per field.

### 8.2. Distinguish omitted, clear, and set

A model can use:

~~~text
Unspecified: no change.
Clear: delete if permitted.
Set(value): set valid new value.
~~~

Do not let nullable DTOs lose the distinction between missing and null when the endpoint needs to distinguish them.

address=null must not automatically delete the address while the business state still requires an address. An empty child field also must not automatically become a relationship-deletion command.

### 8.3. Server-derived data must be recalculated

If address content changes, verified=true of the old address does not automatically apply to the new content.

If quantity changes, total must be recalculated from authoritative pricing. Do not retain the old total or accept total from the same payload as a reference figure.

If changes affect approved content, a revision/re-approval policy is required. Nested merge must never silently keep an old approval for new data.

### 8.4. Separate snapshot editing from selecting shared records

If deliveryAddress is a value copy owned by the request, editing the snapshot does not necessarily edit the source address book entry.

If selecting an addressBookEntryId, the server can verify permission and then create a snapshot per policy. Never merge client-submitted fields into the shared address book record itself just because the request references it.

Both types of operations require appropriate commands and permissions. Do not let a nested data structure decide which object gets modified.

## 9. Java illustration of updating child lines

The example below illustrates a command that only changes quantities of existing lines. It does not add, delete, change products, or accept prices from the client.

The code uses hypothetical types and repositories, not a standalone runnable program.

Assumptions:

- Actor and tenant context are already verified.
- Every path editing the aggregate and related lines obeys the same locking/version protocol.
- Candidate is isolated data, holding no mutable references to persistence-managed entities.
- Pricing facts follow the request's authoritative pricing/snapshot contract.
- Persistence operations share the same transaction.

~~~java
DraftChanged changeLineQuantities(
        Actor actor, ChangeLineQuantitiesCommand command) {
    return transactions.required(() -> {
        var request = requests.lockForUpdate(
                actor.tenantId(), command.requestId());

        authorization.requirePermit(
                actor, EDIT_DRAFT_LINES, request);
        requireState(request, DRAFT);
        requireContentRevision(
                request, command.expectedContentRevision());

        collectionRules.requireBoundedUniqueChanges(
                command.changes());

        var before = request.auditSnapshot();
        var candidate = PurchaseDraftCandidate.fromSnapshot(
                request.readSnapshot());
        var pricingFacts = prices.requireApplicableFacts(request);

        for (var change : command.changes()) {
            var line = request.requireOwnedLine(change.lineId());

            authorization.requireCanChangeQuantity(
                    actor, request, line);
            quantities.requireAllowed(
                    line, change.quantity(), pricingFacts);

            candidate = candidate.withQuantity(
                    line.id(), change.quantity());
        }

        var pricedCandidate = pricing.recalculate(
                candidate, pricingFacts);
        draftRules.requireValid(pricedCandidate);

        request.applyValidatedLineQuantitiesAndTotals(
                pricedCandidate);
        request.advanceContentRevision();
        requests.save(request);
        audit.insertLinesChanged(actor, before, request);
        outbox.insertDraftLinesChanged(request);

        return new DraftChanged(
                request.id(), request.contentRevision());
    });
}
~~~

### 9.1. Boundaries to verify

`requireOwnedLine` must rely on the line's actual relationship inside the protected aggregate. It must not load a line elsewhere and reassign its parent.

`collectionRules` checks element count, duplicate IDs, and structure per contract. `quantities` checks values and business limits. `draftRules` validates the complete final state.

`applyValidatedLineQuantitiesAndTotals` applies only the permitted changes. It must not be another graph merge accepting the raw payload again.

Client-smuggled price, discount, or approval values never enter the command. The decoder must enforce the unknown-field policy on every element of changes as well.

### 9.2. Domain methods must not become a second binder

A method named `applyValidated` that actually copies every field from an open map preserves the exact same vulnerability.

The candidate should contain values with clear provenance: verified line IDs, accepted quantities, and server-side pricing results. It does not hold a budget entity or an arbitrary caller-constructed child object.

If a field needs a different authority source, use a separate command instead of expanding the mapper indefinitely.

### 9.3. AddLine or RemoveLine paths need separate rules

`AddLine` must verify the product/variant and pricing source, never letting the client create a child entity with arbitrary fields.

`RemoveLine` must check deletion permission, state, required lines, and impact on totals/approval. Never use `quantity=0` as an implicit delete command unless the contract explicitly specifies it.

Server-generated IDs for additions and proper idempotency prevent creating duplicate lines on retry.

## 10. Avoid mutating before validation finishes

### 10.1. Managed entities may be dirty-tracked

In persistence mechanisms with change tracking, calling `save` is not the only boundary that can write data.

If a binder already modified an entity/association and then a validator detects an error, an improper flush or exception-handling path can cause unintended writes.

Do not bind into a real entity hoping "we haven't called save yet so it's fine." Building an isolated candidate, validating, and then applying deliberate changes is easier to control.

A shallow copy can still point to shared mutable child objects. Understand clearly whether the candidate is truly isolated.

### 10.2. Transactions must span mandatory business changes

If a change consists of:

~~~text
change quantity
calculate/save new total
increment revision
write audit
write mandatory outbox
~~~

then those steps must commit or roll back under the same contract.

Validation exceptions must not be caught and followed by committing a partially mutated graph. Never trigger external notifications/jobs outside the transaction before the entire input is accepted.

Database rollback does not undo an external service call that already produced an effect; never place such calls inside a mapper/setter as a hard-to-control side effect.

### 10.3. Concurrency must still be protected

A field-valid request may be built from a stale snapshot. Another request may have just submitted, transferred permissions, or changed the collection.

Locks/versions/conditional updates must protect the necessary facts. If submit wins, the DRAFT edit path must not overwrite submitted content. If edit wins, submit must see the new revision or receive a conflict.

Local transactions do not automatically lock permission or catalog data in other services. Appropriate freshness policies and verification are needed for decisions.

### 10.4. Retries must not produce unintended extra effects

A set-quantity command may look idempotent, yet a retry can still increment revisions, write audit/events, or overwrite newer changes without controls.

If idempotency is supported, the fingerprint must capture exact command semantics and tenant/actor/action/target bindings as designed. Reusing the same key with a changed lineId, quantity, or patch semantics must be detected.

Receipts do not replace read-permission checks on results. A completed retry must never re-merge raw input into the new state.

## 11. Bound the graph before it becomes a resource issue

Bounds can include:

- Request and string sizes.
- Structural depth.
- Element count per collection and total elements across the payload.
- Maximum index if the protocol supports indexed paths.
- Supported field/path set.
- Number of lookups and changes a single command can trigger.

Bounds should be enforced early enough; checking only after a binder has expanded a huge collection is too late for resource protection.

Structural bounds do not replace authorization. A tiny payload changing only `approval.status` can still cause severe damage.

When exceeding bounds or missing mandatory facts, never drop part of the checks and keep merging remaining branches as if the request were valid.

## 12. Testing actual binding paths

### 12.1. Baseline data

Prepare:

~~~text
Tenant A:
  request X, actor E permitted to edit draft.
  request Y, E lacks edit permission.
  line X1 belongs to X.
  line Y1 belongs to Y.
  a budget account referenced by X.

Tenant B:
  request Z and its own lines.
~~~

Also prepare verification, pricing, approval, and budget relationship values so unintended mutations can be detected.

Tests must go through the actual decoder/binder/handler of the target endpoint. Unit testing only a pre-constructed DTO can miss fields that the real binder still accepts.

### 12.2. Scenario matrix

| Scenario | What must be verified |
|---|---|
| Nested address with only allowed fields | Valid update per command semantics |
| Add address.verificationStatus/verifiedBy | Does not forge verification results |
| Add line.pricingSnapshot.unitPriceMinor | Does not alter price via quantity-edit permission |
| Add approval.status/approvedBy | Does not advance workflow or forge approval evidence |
| Valid top-level yet invalid deep field | Unknown-field policy enforced on child nodes |
| Send full budgetAccount object | Does not merge limit/tenant/owner of shared entity |
| Select out-of-scope accountId | Does not create/reassign unauthorized relationship |
| Send line Y1 inside command for X | Does not modify, reparent, or leak data of Y1 |
| Send line from tenant B | Does not cross tenant boundary |
| Send line ID not belonging to X | Does not auto-create/attach line via update command |
| Duplicate lineId in collection | Validator/mapper/summing logic do not apply conflicting meanings |
| Omit a line from changes | Does not implicitly delete if command is selective update |
| quantity=0 or null out-of-contract | Does not become an implicit remove command |
| Replace address missing required field | Does not persist incomplete value object |
| Partial patch on single field | Merge/replace matches contract without differing layer assumptions |
| Clear business-required node | Blocked per final state |
| Indexed path exceeds bound | Does not expand collection beyond limits |
| Unsupported type hint/subtype | Does not expose internal fields |
| Metadata contains key resembling property path | Treated as data per contract, does not mutate domain |
| Duplicate fields or ambiguous path representation | Consistent decoding, no two differing effective values |
| Concurrent line edit and submit | Does not overwrite submitted revision |
| Error after partial update in transaction | No partially committed graph or related data |
| Replay same key, changed child branch/line/value | Does not reuse receipt for different command |
| New sensitive field added to entity | Does not automatically appear in allowed input |

If an endpoint does not support a property-path style, the expectation is that it is not interpreted as an alternate way to mutate the domain. Do not turn every syntax into a supported syntax just to test it.

### 12.3. Inspect both root object and related entities

After a blocked request, re-read in a fresh transaction:

~~~text
Request X content unchanged out-of-contract.
line X1/Y1 keep exact parent and tenant.
No unintended new lines.
Price/discount/total unchanged from unauthorized input.
Budget account keeps original limit, owner, and tenant.
Verification/approval not forged.
Revision not incremented as a successful edit.
No outbox/job for the blocked action.
~~~

Checking only request X can miss that graph merge modified a shared budget account or a line belonging to Y.

Security/attempt logs for the attempt may be recorded separately. That is not an audit proving a successful update.

### 12.4. A discriminating price test case

Prepare X:

~~~text
X1: quantity=1, unitPriceMinor=10000.
X2: quantity=2, unitPriceMinor=5000.
Total = 20000.
content revision = 7.
~~~

Send a command intending to change X1 to quantity=3 while attaching a `pricingSnapshot` containing `unitPriceMinor=1`.

Under a strict field contract, the request is rejected in full; re-reading shows quantity, price, total, and revision remain unchanged.

Next, send a valid command containing only lineId and quantity. Expected result:

~~~text
X1 quantity = 3.
X1 price still from authoritative source: 10000.
New total = 40000.
Revision incremented per contract.
No unintended budget or approval changes.
~~~

This case verifies both that unauthorized pricing is blocked and that valid quantity editing still works.

### 12.5. Testing rollback through the real persistence path

Inject a controlled failure when writing mandatory audit/outbox after the domain has applied changes to the entity.

After the transaction finishes, root, lines, totals, revision, and event state must all reflect rollback.

Testing on the real storage mechanism is necessary. Mocking `save` does not prove a managed association was not flushed or a collection did not lose elements unintentionally.

### 12.6. Concurrency testing must hit protected data

Use two independent transactions/connections for:

~~~text
A: change line quantities of X at revision 7.
B: submit X at the observed state/revision.
~~~

Coordinate them so they genuinely contend at the lock/version point.

After both finish, there must be a valid business ordering or a detected conflict. Never allow price/total/content changed after submit while the workflow decision remains bound to the old revision.

If lines also have a dedicated edit endpoint, test that path to confirm it follows the aggregate protocol as well, not just the root update endpoint.

## 13. Errors and audit should not leak the internal object graph

Error messages can point to the field path in the contract, for example:

~~~json
{
  "errors": [
    {
      "field": "changes[0].pricingSnapshot",
      "code": "FIELD_NOT_ALLOWED"
    }
  ]
}
~~~

There is no need to return a list of every internal property an entity might have, persistence class types, or details of lines/accounts outside permissions.

Audit can record actor, tenant, storable root/child IDs, revision, action, modified field categories, and commit outcome. Sensitive address data or financial details should only be stored when truly needed and properly controlled.

Do not dump raw payloads, tokens, or entire entities for diagnostics. Caller-supplied field paths must also be encoded/structured safely to prevent log injection.

Distinguish:

~~~text
Decode/schema rejected.
Insufficient permission on root/child/reference.
Business rule failed.
Version/state conflict.
Transaction rolled back.
Update committed.
~~~

A "bound successfully" trace does not prove the command was valid or authorized to execute.

## 14. Practical scenario: parent edit permission leaking into another graph

E has permission to edit request X. Request X references a shared budget account. E does not have administrative permission over that account.

The endpoint accepts nested budgetAccount and lines because it shares an entity model for GET and UPDATE.

E tries two approaches:

~~~text
Approach 1:
  keep root X valid;
  send a larger budgetAccount.limitMinor via child object.

Approach 2:
  keep root X valid;
  send a lineId belonging to Y;
  set quantity and pricingSnapshot inside the same element.
~~~

If the handler only authorizes X and merges the graph, root verification can succeed completely while still creating unauthorized changes on the account or Y.

An appropriate design requires:

1. The update contract accepts only permitted changes.
2. Nested DTOs contain no server-managed permission, limit, or price fields.
3. References are selected via commands with clear semantics and loaded in scope.
4. Child IDs must belong to the current root and tenant.
5. Prices/totals are computed from authoritative sources.
6. All changes share the mandatory transaction and revision.
7. Output does not include data from unauthorized entities in the response.

If changing a budget limit is genuinely needed, it must go through a budget management action with corresponding permissions and workflows. Never grant that capability indirectly through permission to edit a request linked to the account.

## 15. Nested binding review framework

~~~text
Action and root object:
Input/property-path formats actually supported:
Per-action DTO/schema:

For each branch:
  value object / reference / child collection / server-controlled
  accepted fields at every depth
  permitted node types and subtypes
  missing / null / set / merge / replace semantics
  permissions, tenant, and relationships to verify

For collections:
  stable ID vs. index
  bounds, duplicate IDs, add/remove/omission
  per-element and whole-set constraints

How isolated candidate is constructed:
Authoritative source for price/state/verification:
Path applying changes into domain:
Transaction, version, and handling of dirty-tracked persistence:
Retry/idempotency, audit, and external side effects:
Tests hitting deep branches and related entities:
~~~

## 16. Self-check questions

1. Why does allowing the root field `deliveryAddress` not imply allowing every property inside it?
2. Which child DTOs or converters in your codebase still carry full domain entity types?
3. What permissions does an actor editing the root have on references and children sent in the payload?
4. Are collection IDs checked against the real parent before or after the mapper assigns relationships?
5. Is omitting an element from input treated as keep, delete, or replace under the current contract?
6. Is any verification, pricing, or approval data accepted back from a read model?
7. Is the candidate truly isolated, or does it still hold references to managed children/shared entities?
8. When validation fails, which objects must be re-read to detect unintended writes?
9. Does adding a new entity field automatically widen the input surface without changing the API contract?

The principle to uphold is that **the data structure submitted by the caller does not dictate the scope of the object graph the caller is permitted to modify**. Every branch and every change must be deliberately allowed, verified in the right context, and applied through the domain instead of merging an entire graph.
