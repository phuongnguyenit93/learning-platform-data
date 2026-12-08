# Unknown Field Handling in Business Input

A request can be syntactically valid JSON while containing fields that the business operation is not permitted to accept. A user adds `status=APPROVED`, someone else's `ownerId`, or `unitPrice=1` to the request body; if the mapping layer copies them into the entity, the application may bypass approval, alter ownership, or corrupt pricing.

Out-of-contract fields can also be unintentional mistakes: a client misspells `quantity` as `quanity`, or a client version sends a structure the server does not yet understand. If the server silently ignores it and executes the rest, the outcome may differ from the user's intent.

This lesson belongs to the **Business Input Rules** chapter in business logic security. Its focus is defining which fields each command accepts, handling extra fields explicitly, and preserving consistent semantics across the parser, DTO, validation, transaction, and idempotency.

## 1. What Is an Unknown Field?

A field is unknown relative to **the contract of the operation being processed**, not merely because it does not exist in the database.

For example, a draft order content editing endpoint allows:

```http
PATCH /purchase-requests/PR-410/draft-content
Content-Type: application/json

{
  "expectedVersion": 17,
  "purpose": "Equipment for deployment team",
  "lines": [
    { "productId": "PRD-10", "quantity": 2 }
  ]
}
```

In this contract:

- `purpose`, `lines`, and `expectedVersion` are accepted fields.
- `status` may exist on the entity, yet it does not belong to the content-editing command.
- `tenantId` is determined from authoritative context, never taken arbitrarily from the body.
- `unitPrice` may be server-computed data derived from catalog and policy in the example.
- `quanity` is a name absent from the contract.

Do not use the entity's column list as the list of fields a caller is allowed to modify.

### 1.1. Cases to Distinguish

| Case | Example | Meaning |
|---|---|---|
| Unknown field | `quanity` instead of `quantity` | Not in the operation's contract |
| Model field not accepted here | `approvedBy` in a draft-edit command | Belongs to server-side data or another command |
| Accepted field caller lacks permission to change | A negotiated price in a role-restricted flow | Requires field-level or action-level authorization |
| Missing field | Omitting `lines` even though contract requires it | Violates requiredness |
| Null value | `lines: null` present | Not equivalent to absent or an empty list |
| Duplicate field | Two members with the same name in one object | Can cause differing interpretations across layers |
| Supported alias | Two contract names mapping to one attribute | Requires explicit normalization and conflict policy |
| Declared extension area | `displayMetadata` under a separate schema | Not permission to inject arbitrary business attributes |

Error handling may use different codes. What matters is that every case has defined semantics and never silently turns into trusted data.

## 2. Why Can Extra Fields Break Business Logic?

### 2.1. Mass Assignment into Entities

A dangerous flow:

```text
receive JSON
    → map directly into entity
    → save entity
```

If the entity has setters for owner, status, or limits, a request can affect far more than the endpoint's intended scope.

Example:

```json
{
  "purpose": "Office equipment",
  "status": "APPROVED",
  "ownerSubjectId": "person-B",
  "approvedBy": "director-01"
}
```

Checking only that the caller may edit a draft is insufficient if the mapper lets them change attributes governing permissions and lifecycle.

Use dedicated DTOs or commands, then explicitly update only the attributes the command is allowed to change. Adding a new field to an entity must never automatically expose new API capabilities.

### 2.2. Prices and Server-Sourced Facts

In the example, order lines accept only product and quantity. If the client adds a price or discount rate that the server is not permitted to accept, it must be handled per contract.

Even when a price field is validly declared in another workflow, it still requires appropriate permissions, limits, and calculation rules. "Known field name" does not mean "client-supplied value is trustworthy."

### 2.3. Ignoring Extra Fields While Still Executing

The client sends:

```json
{
  "expectedVersion": 17,
  "purpose": "Replace equipment",
  "lines": [
    { "productId": "PRD-10", "quantity": 2, "unitPrice": 1 }
  ]
}
```

If the server drops `unitPrice` and uses the catalog price, the business may still preserve the right price. However, the client might think a price of 1 was accepted if the response is unclear.

If the remainder also contains sensitive changes, implicit handling makes contract errors or abuse attempts harder to detect. A strict policy for state-changing commands usually rejects the entire non-conforming input before making business changes.

### 2.4. Read-Only Also Needs Explicit Semantics

A field designated read-only must have explicit input behavior: rejected, ignored per contract, or absent from the inbound DTO.

Do not assume that labeling a field "read-only" in documentation or a display layer automatically prevents mappers from writing it. Verify the actual runtime behavior of the processing pipeline.

## 3. Choosing a Policy: Reject, Ignore, or Extension Area

| Policy | When it may fit | What must be protected |
|---|---|---|
| Reject out-of-contract fields | Business commands needing clear intent with low ambiguity tolerance | Reject before mutations; safe and actionable errors |
| Ignore out-of-contract fields | An interface intentionally designed for forward extensibility | Ignored fields must not affect permissions or side effects via another path |
| Capture into extension area | Need for declared custom metadata | Separate schema, limits, and consumption; never mixed into authoritative attributes |

There is no single default right for every protocol. Choose according to operation type and versioning contract.

In this lesson, the draft order content editing endpoint adopts the policy of **rejecting out-of-contract fields in every declared object**.

### 3.1. Intentional Ignoring Is Not Ignorance

If choosing tolerance, define the scope clearly and ensure:

- An ignored field is never read by another layer to alter permissions, tenant, or state.
- No mapper retains it on the entity or in a map that gets merged later.
- Responses and idempotency share consistent semantics with the command actually executed.
- Size, depth, and field count limits cover even unused portions.
- Versions and producers are tested against that contract.

A read or search request can also lose its intended meaning if a misspelled filter name is ignored. "Does not write data" does not mean every unknown field is harmless, especially for reports or data exports.

### 3.2. Extension Areas Must Be Isolated from Control Data

If metadata is permitted, specify its exact location and data types. For instance, metadata for display labels must never become a source for determining tenant, owner, pricing, or approval rights.

A key with a special prefix is not automatically safe. Restrict allowed names, value types, counts, and consumption per contract.

Never merge an extension area into the root via a map-copy operation. A `status` key inside metadata must never accidentally overwrite the entity's `status`.

## 4. Validate the Full Structure Before Binding

### 4.1. Validate at Every Nested Level

Checking only root keys is insufficient:

```json
{
  "expectedVersion": 17,
  "purpose": "Purchase equipment",
  "lines": [
    {
      "productId": "PRD-10",
      "quantity": 2,
      "approval": { "status": "APPROVED" }
    }
  ]
}
```

`lines` is a known field, yet its element contains out-of-contract data. Every object and array element must be validated against its respective schema.

Check types too: `lines` must be a list per contract, and each element must be a line-item object. Do not coerce objects, strings, or `null` into compatible types without an explicit rule.

### 4.2. Duplicate Names and Name Decoding

An object can contain two members with the same name:

```json
{
  "quantity": 1,
  "quantity": 100
}
```

If layers pick different values, the validator may see `1` while the execution layer sees `100`. Under a strict contract, detect duplicates before information is lost inside a map holding only one entry.

Names must be compared after the corresponding syntactic decoding step. An escaped name must never create a bypass that becomes an authoritative attribute unrecognized by the validation layer.

Do not arbitrarily trim, change letter case, or normalize names to the closest match. Declare aliases and matching rules explicitly to avoid turning a typo into a different business mutation.

### 4.3. Bound Before Uncontrolled Allocation

Limit request size, depth, element count, field count, and key length as required by the endpoint.

If counting occurs only after loading a massive structure into memory, the limit may arrive too late. The reader layer and upstream layers must coordinate to enforce appropriate limits.

Rejecting out-of-contract fields preserves semantics, but it does not by itself replace resource limits.

## 5. Java Example: Validating Keys Before Binding to a Command

The snippet uses abstract parser and path types to express the contract. It is not a specific JSON library's API; an implementation must guarantee the described properties.

Assume `RawJsonObject` preserves the list of members with decoded names rather than collapsing into a map that discards duplicates.

```java
void requireExactFields(
        RawJsonObject object,
        Set<String> allowed,
        Set<String> required,
        InputPath path) {

    Set<String> seen = new HashSet<>();

    for (RawJsonMember member : object.members()) {
        String name = member.decodedName();

        if (!seen.add(name)) {
            throw new InvalidInput(
                    "DUPLICATE_FIELD", path.field(name));
        }

        if (!allowed.contains(name)) {
            throw new InvalidInput(
                    "UNKNOWN_FIELD", path.field(name));
        }
    }

    for (String requiredName : required) {
        if (!seen.contains(requiredName)) {
            throw new InvalidInput(
                    "MISSING_FIELD", path.field(requiredName));
        }
    }
}
```

The `required` set must be a subset of `allowed` in the contract definition. Schema configuration bugs must be identified as system errors rather than blamed on the sender.

This function checks only field names and presence. It does not yet confirm values are non-null, properly typed, within range, or authorized for reference usage.

### 5.1. Validating the Root and Each Order Line

```java
UpdateDraftCommand decodeUpdateDraft(
        String requestIdFromPath,
        byte[] rawBody) {

    RawJsonObject root = bodyReader.readRootObjectKeepingMembers(
            rawBody, requestLimits);

    Set<String> rootFields = Set.of(
            "expectedVersion", "purpose", "lines");

    requireExactFields(
            root, rootFields, rootFields, InputPath.root());

    RawJsonArray lines = root.require("lines").asArrayStrict();
    arrayRules.requireAllowedSize(lines.size());

    Set<String> lineFields = Set.of("productId", "quantity");

    for (int index = 0; index < lines.size(); index++) {
        RawJsonObject line = lines.get(index).asObjectStrict();

        requireExactFields(
                line, lineFields, lineFields,
                InputPath.root().field("lines").index(index));
    }

    UpdateDraftInput input = decoder.decodeExactTypes(root);
    inputRules.requireValid(input);

    return new UpdateDraftCommand(
            requestIdFromPath,
            input.expectedVersion(),
            input.purpose(),
            input.lines());
}
```

Contracts to uphold:

- The reader enforces syntax, resource limits, and accurate key decoding before returning the structure.
- The intermediate structure preserves all members needed to detect duplicate keys.
- `asArrayStrict`, `asObjectStrict`, and the decoder never coerce out-of-contract types into valid inputs.
- `inputRules` checks nulls, required strings, valid quantities, numeric bounds, and local input constraints.
- `InputPath` is safely formatted and bounded when emitted in errors; never concatenate raw unknown names directly into logs or messages.
- `requestId` comes from the path per contract. The body must never silently switch which object the handler updates.
- Entities are never constructed by copying all properties from the JSON structure.

The example contract does not support aliases or extension areas. If needed, extend the schema and conflict detection intentionally rather than enabling a blanket error-ignoring toggle.

### 5.2. Why Validating After Map Creation Can Be Too Late

If the parser keeps only one value upon encountering duplicate names, a map-checking function no longer has the data to detect that the original request was ambiguous.

Configure or select a reading path capable of detecting duplicate names before information is lost, or preserve a structure like the pseudocode. Never assume a library behaves this way merely because it returns an object tree; verify the actual configuration path.

Similarly, if an earlier layer strips out-of-contract fields before the validator runs, the validator can no longer report the rejected names because the evidence is gone. The order of parsing, validating, and binding is part of the design.

## 6. Input Contracts Do Not Replace Permissions and Business Invariants

Once the structure is valid, the handler still needs to:

1. Authenticate and determine the authoritative tenant.
2. Load the right object within scope.
3. Check permission to edit the draft on that specific object.
4. Check version, state, and related conditions.
5. Verify products, quantities, and references belong to permitted scope.
6. Compute prices, totals, and derived data from authoritative sources.
7. Explicitly update only the fields the command is permitted to change.
8. Save data alongside audit, idempotency result, and outbox if applicable within an appropriate transaction boundary.

A well-typed `productId` does not prove the caller may use a product from another tenant. A positive integer `quantity` can still exceed purchase limits or overflow calculations if related constraints are unprotected.

### 6.1. Distinguish the Source of Each Field

| Fact | Source in example |
|---|---|
| `purpose`, `productId`, `quantity` | Permitted inputs, still requiring validation and reference checks |
| `requestId` | Path processed per contract |
| Tenant and true identity | Authoritative authentication and authorization context |
| Current owner, state, current version | Loaded server data |
| Unit prices and discount policy | Pricing source with business rules |
| Post-action state | Determined by handler or domain per command |
| `approvedBy` and `approvedAt` | Created solely by an authoritative decision flow |

Do not treat all data after deserialization as having the same level of trust.

### 6.2. Do Not Make Partial Changes Before Detecting Unknown Fields

If the first line is valid while the last line contains an out-of-contract `status`, a strict command must be rejected without preserving edits from the first line.

Complete necessary structural checks before business side effects. If large imports require streaming, use staging or transactions per contract so late checks do not become half-finished updates.

An error response is insufficient if the database, file store, or external systems were already mutated beforehand. Effects that cannot roll back locally must be orchestrated at the right stage.

### 6.3. Do Not Bind the Whole Entity and Then Restore a Few Fields

An error-prone approach is binding the entire entity and then resetting `owner` or `status`, thinking other fields are harmless.

That approach can miss newly added attributes, child relationships, or fields like limits, revisions, or beneficiaries. Dedicated DTOs and intent-based updates make the accepted scope explicit.

Even with a DTO, do not copy all fields blindly into the domain if the DTO contains fields meant only for validation or display. Each field needs a concrete role.

## 7. Aliases, Name Sensitivity, and Update Styles

### 7.1. Exact Names vs. Declared Aliases

If the contract is case-sensitive, `quantity`, `Quantity`, and `QUANTITY` are not automatically the same field.

If supporting aliases for version migration, map them to a canonical attribute and detect when both names appear simultaneously. A strict policy can reject even when both values match so no ambiguous selection rule is introduced.

Escaped names must be decoded before checking duplicates. Scanning a raw JSON string for keywords does not replace a parser that understands structure and decoding.

Never use fuzzy name matching to convert unknown fields into known fields in sensitive commands.

### 7.2. Missing, Null, Empty, and Default Values

For partial update commands, specify:

| Input | Contract question to answer |
|---|---|
| Field omitted | Keep old value or missing required fact? |
| Field with `null` | Clear value, invalid value, or another defined meaning? |
| Empty string | Valid value, clear content, or blocked? |
| Empty list | Clear all lines or violate minimum requirement? |
| Default value | User-chosen or server-applied? |

Do not equate all these cases with a single `value != null` check. An operation could accidentally wipe data or keep stale data against intent.

Exact rules also depend on the update format chosen by the API. Check against the exact contract instead of applying one generic mapper to every endpoint.

### 7.3. Path-Based Patch Commands

If an endpoint accepts a list of patch operations, both operation fields and target paths need validation.

A path to `owner`, `tenant`, or `status` must not be allowed merely because the payload uses valid keys like `op`, `path`, and `value`.

Parse paths strictly per the format's syntax, canonicalize per contract, and validate allowed operations, fields, and value types. For operations with a source and target (`move`/`copy`), both sides must meet corresponding permissions and structure.

Do not use a naive prefix check that turns any path under an object into permission to edit every internal property.

### 7.4. Query, Form, and Other Entry Channels

The same business command may arrive via JSON, query parameters, forms, imports, or messages. Every channel must map to a command with the same bounds.

Duplicate query names, duplicate form fields, or out-of-contract import columns need explicit policies. Do not guard JSON while letting another entry channel bind straight to entities.

A consumer must never assume every key in a message is an authoritative system fact merely because the message arrived over an internal network.

## 8. Version Compatibility Must Be Designed

A newer client might send an additional field unknown to an older server. Rejecting surfaces compatibility issues early; ignoring may leave the client thinking an intent succeeded even though the server did not understand it.

Determine:

- How the contract version is selected.
- Which fields are added and where.
- How older servers handle unsupported versions or capabilities.
- Whether clients may send a new field before the server supports it.
- Whether a declared extension area exists or a new command version is required.

Never infer that adding a field is always backward-compatible just because it is optional in a newer schema. An older server running a strict policy will still reject that name per its own contract.

### 8.1. Business Requests and Responses Can Have Different Policies

A client reading responses may be designed to ignore new properties. That does not mean a server should accept new fields in state-changing commands.

The two sides have different responsibilities: responses describe outcomes; commands can trigger side effects, alter prices, or pass through approvals. Choose policies per direction and interface type.

Likewise, an extension-tolerant telemetry stream is no reason to disable unknown-field checks on an approval endpoint.

### 8.2. Messages and Callbacks from External Systems

Producers may emit additional attributes by agreement. Consumers need appropriate schemas and versions, rather than assuming all extra data is business values to copy onto objects.

Separate the envelope, understood payload, and extension area. Fields determining tenant, object, transaction, or outcome still require source verification and business relationship checks.

An authenticated source does not mean every attribute from that source has authority to dictate the application's owner, roles, or internal state.

If choosing to tolerate extensions, those extensions must never become control branches in another layer unknown to the schema.

### 8.3. Do Not Fix Compatibility via Unintended Global Configuration

A change ignoring unknown fields application-wide can silently affect many other endpoints, consumers, and DTOs.

Scope settings to specific contracts and verify the effective configuration on actual execution paths. Never assume an annotation, filter, or local setting behaves identically across all binding mechanisms.

When upgrading framework versions or swapping mappers, verify that parsing and unknown-field behavior still hold. DTO names and documentation alone do not guarantee runtime behavior.

## 9. Normalization, Fingerprints, and Idempotency

Processing order matters under a strict contract:

```text
check syntax and bounds
    → detect out-of-contract fields, duplicate names, and alias conflicts
    → check types, presence, and values against schema
    → construct command with unambiguous semantics
    → compute fingerprint and handle idempotency
    → verify permissions, current data, and execute business logic
```

This is the ordering for input interpretation. Caller authentication, request limits, and read-permission protection for stored results must still be arranged properly at the API boundary.

### 9.1. Do Not Strip Unknown Fields Before Deciding Acceptance

Suppose the first call is:

```json
{
  "expectedVersion": 17,
  "purpose": "Equipment",
  "lines": [
    { "productId": "PRD-10", "quantity": 2 }
  ]
}
```

The next call reuses the same idempotency key but adds:

```json
{
  "expectedVersion": 17,
  "purpose": "Equipment",
  "lines": [
    { "productId": "PRD-10", "quantity": 2 }
  ],
  "status": "APPROVED"
}
```

Under a strict policy, the second call must be rejected per the input contract. Never drop `status`, recompute the fingerprint over the remainder, and return success as though the new request were valid.

This does not mean re-executing the first command or deleting the old outcome. The earlier successful command stands; the new invalid input is blocked.

### 9.2. Fingerprints Must Reflect the Actual Command

Fingerprints must cover components that affect semantics, such as:

- Action type and target object from the path.
- Authoritative tenant or scope per key-scoping design.
- Expected version and preconditions.
- Accepted content and effective options.
- Delegation relationships or distribution targets if part of command meaning.

Do not hash only a few fields while omitting a parameter that alters behavior.

Normalizing key order or representations can be appropriate when semantics truly do not change. Yet absent vs. null, ordered lists vs. unordered sets, or numbers across accepted types may carry different meanings. Never normalize them into one form arbitrarily.

Alias conflicts and duplicate names must be resolved before computing a canonical representation; otherwise normalization can mask ambiguity.

### 9.3. Ignored Fields in Tolerant Contracts

If an interface is designed to ignore out-of-contract fields, define whether the fingerprint hashes raw data or the effective command.

The two approaches yield different results when a client adds an ignored field. The contract must be consistent and guarantee ignored parts genuinely have zero impact via logs, metadata, mappers, or other layers.

Never apply a single blanket fingerprint rule to legitimize ignoring fields on endpoints committed to strictness.

### 9.4. Payload Signatures and Application Normalization

If a producer supplies a signature or content verification mechanism, verification must follow the signing contract: raw bytes or the canonical representation specified by the protocol.

Never strip unknown fields and then verify a modified payload as if it were the original sent message. Conversely, a valid signature does not replace validation and business authorization to use those facts.

Retain and access raw data only as needed with protective policies; never dump full raw requests into logs merely for signature diagnostics.

## 10. Error Responses and Safe Audit Trails

A response might be:

```json
{
  "code": "INVALID_COMMAND_BODY",
  "errors": [
    {
      "code": "UNKNOWN_FIELD",
      "path": "$.lines[0].unitPrice"
    }
  ],
  "correlationId": "CORR-410"
}
```

The HTTP status code depends on the API contract. What matters is that the error conveys the input was not accepted and never misleads the client into thinking the rest executed.

### 10.1. Error Paths Should Be Useful and Bounded

Point out the field path rather than echoing values. User-controlled field names can be long, contain control characters, or carry misleading content; formatters must escape and bound them properly.

Do not list every internal entity property to suggest permitted fields. Feedback should rely strictly on the endpoint's public contract.

The number of returned errors must also be capped. A payload crafted to trigger thousands of errors must not cause responses or logs to grow unbounded.

### 10.2. Do Not Log Raw Unrecognized Data Verbatim

Unknown fields can contain tokens, personal data, or huge payloads. Sweeping every out-of-schema value into logs can create a new data leak.

Log the error code, endpoint, contract version, safely formatted path, authoritative producer if known, and `correlationId`. Detailed investigative logging requires its own policy.

Repeatedly injecting `owner`, `status`, or privilege attributes can signal abuse. A misspelled field or old client can also be an integration bug. Consider behavioral sequences and context rather than treating every `UNKNOWN_FIELD` error as an attack.

### 10.3. Do Not Turn Structural Errors into Partial Execution

A catch block must never behave like this:

```text
validator reports unknown field
    → log warning
    → continue handler with remaining data
```

Under a strict contract, that changes semantics. The command must terminate prior to business side effects or roll back within the defined boundary.

Rejection traces may persist, but there must be no fake audit claiming the order was updated successfully.

## 11. Maintaining the Contract as the Model Evolves

Every input field should be classified by purpose:

| Category | Examples | How to handle |
|---|---|---|
| User-entered content | `purpose`, `quantity` | Validate structure, values, permissions, and context |
| Precondition | `expectedVersion` | Compare against current source; never treat as truth source |
| Server-generated data | decision state, approval timestamp | Never accept as client write authority |
| Derived data | policy-computed totals | Compute or verify from authoritative sources |
| Reference | `productId`, `attachmentId` | Check existence, tenant, and usage permission |
| Extension area | declared metadata | Isolate and constrain under separate schema |

When adding a field to a DTO, check which category it belongs to and which endpoints may accept it. Never add a property solely to serve a response and inadvertently open an inbound field with the same name.

Schemas, decoders, and mappers must align. A schema rejecting a field while another binding path still populates the entity leaves an overlooked bypass.

### 11.1. Error-Prone Implementation Patterns

| Practice | Risk |
|---|---|
| Binding entities directly | Exposes attributes outside the command |
| Checking only root keys | Misses unknown fields inside child objects or arrays |
| Blocklisting a few sensitive fields | Newly added fields can be accepted unintentionally |
| Building a map before checking duplicate names | Duplicate information may already be lost |
| Using fuzzy name correction | Maps to an intent never explicitly sent |
| Filtering or stripping data before strict validation | Hides extra fields and conflicts |
| Capturing into `extras` and merging into domain | Reopens mass assignment through a back door |
| Validating only values on a DTO | Extra fields may be silently dropped before validator sees them |
| Catching errors and continuing execution | Invalid commands still produce side effects |
| Disabling checks globally to support one client | Changes behavior of many contracts beyond intended scope |

Contract tests should run through the real request-ingestion path rather than merely invoking a validator on a pre-built DTO. You need to observe the active parser, aliases, binding configuration, and error behavior.

## 12. Testing Out-of-Contract Fields and Ambiguity

### 12.1. Minimum Test Matrix

| Scenario | Result to verify under strict contract |
|---|---|
| Root contains misspelled field | Rejected; never silently defaulted |
| Root contains `status` or `owner` outside command | Not written to entity |
| Line item contains out-of-schema `unitPrice` | Rejected even if root is valid |
| Unknown field sits in the last array element | Updates from earlier elements are not retained |
| Unknown field has `null` or matches current value | Still handled per field contract; never bypassed as seemingly harmless |
| Duplicate key at root | Detected before information is lost |
| Duplicate key in child object | Not checked solely at root |
| Two escape forms decoding to the same name | Never create two different interpretations |
| Two aliases pointing to the same attribute | Applies clear conflict rule; never layer-dependent |
| Different letter casing outside supported aliases | Never guesses field names |
| Required field omitted vs. `null` | Two cases distinguished properly |
| `quantity` wrong type, out of range, or invalid | Not coerced to proceed outside contract |
| Structurally valid `productId` outside tenant | Permission and reference checks still block |
| Adding a new field to entity without changing command | Field is not automatically accepted by the API |
| Patch with valid `op` targeting `owner` | Cannot bypass field-level permissions |
| Field declared in extension metadata | Effective only in defined area; never overrides domain |
| Same key as old command plus extra `status` | Rejects new input; neither creates new effects nor erases prior result |
| New client sends unsupported version | Responds per compatibility contract; never pretends to understand intent |
| Query or form has unknown or duplicate names | Same command has no unintentionally broader bind path |
| Payload exceeds depth or size | Bounded before uncontrolled resource consumption |

Add producer- and consumer-specific cases if the same business workflow spans multiple channels.

### 12.2. Send Raw Data When Testing Duplicate Names

Do not merely build a map and serialize it to test duplicate fields, because a map may not retain two members with the same name.

Example raw payload for testing:

```json
{
  "expectedVersion": 17,
  "purpose": "First value",
  "\u0070urpose": "Second value",
  "lines": [
    { "productId": "PRD-10", "quantity": 2 }
  ]
}
```

Both `purpose` keys must be evaluated according to syntactic decoding results before detecting duplicates. Tests must exercise the real parser and binder.

Also test setups where one layer accepts a map, another accepts a DTO, and a consumer accepts a message to spot configuration drift. Never assume all paths are strict just because one helper throws the right error.

### 12.3. Verify Zero Business Mutations

After rejecting for unknown fields or ambiguous structure:

```text
content, prices, and totals are unchanged by the failed command
owner, tenant, and state are unchanged
version and revision are not partially incremented
no order lines are partially persisted
no new approval decision or execution exists
no outbox entry emitted claiming command acceptance
no external system calls from the blocked branch
no idempotency record written as a new success
no fake business-success audit recorded
```

Security counters, rejection logs, or telemetry may change per policy. Distinguish them clearly from accepted business data.

For an already-existing successful command, a newly rejected payload must never erase or alter the old outcome.

### 12.4. Testing Error Messages

Send field names with control characters, long names, and many simultaneous errors to verify:

- Error paths are safely formatted.
- Sensitive values are not echoed.
- Internal attributes outside the public contract are not exposed.
- Error payload size and error count are bounded.
- Logs cannot be forged into split fake records.
- `correlationId` and error codes suffice for investigation per access rights.

Never put real secrets in test fixtures merely to test log redaction.

### 12.5. Contract Regression Testing

When adding fields or changing mappers, confirm:

1. New fields are accepted only in authorized commands.
2. Server-managed fields remain blocked.
3. Child objects and array elements retain proper schemas.
4. Old aliases do not conflict with new names.
5. Missing, null, empty, and default rules do not shift unintentionally.
6. Fingerprints preserve exact command semantics after changes.
7. Endpoints, imports, and consumers gain no broader entity update paths.
8. Compatibility policies hold when multiple versions operate concurrently.

These cases verify data meaning and boundaries rather than just asserting that a configuration option named "strict" is turned on.

## 13. Applied Exercise

Design the input for editing a draft purchase order, accepting only purpose, order lines, and expected version.

1. List accepted fields at the root, order lines, and any nested objects.
2. Classify owner, tenant, status, unit price, total amount, and approval info by authoritative source.
3. Choose policies for unknown fields, read-only fields, duplicate names, aliases, and null.
4. Sketch the order of reading payload, structural checks, binding, fingerprinting, authorization, and persistence.
5. Design errors that are clear without leaking payloads or internal attributes.
6. Describe how to evolve the schema when new clients need an additional field.
7. Show how a metadata area can exist without becoming a mass-assignment path.
8. Write test cases for an unknown field on the last line, duplicate keys after decoding, and replay with an added `status`.
9. Identify which data and side effects must be absent after each rejection.

A secure input contract must specify precisely what intent the caller may express, through which fields, and under what interpretation. Facts determining permissions, state, and business values must continue to rely on authoritative sources and appropriate controls even after the payload passes structural checks.
