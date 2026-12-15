# Validation at Trusted Boundaries

## 1. Identifying where data begins to be used by the application

Validation at trusted boundaries enforces the data contract at components the system controls before data from another domain is used to make decisions or produce business effects.

What matters is not slapping a "trusted" label on a network, a service, or a DTO. Specify which component is responsible for checking, which data passes through it, what the check guarantees, and which paths might bypass it.

For instance, a UI restricting quantity to `1..1,000` does not prove the API enforces that limit. Another client can send requests directly. The API must independently verify types, value domains, and business conditions it is responsible for protecting.

Similarly, an authenticated request proves only the properties guaranteed by the authentication mechanism. It does not prove quantities are valid, resources belong to the right tenant, or the caller is authorized for the operation.

In security requirements design, boundaries must be described by concrete guarantees. Instead of "backend validates input," specify: the HTTP adapter checks limits and schema; the translation layer builds commands within the value domain; the application service checks authorization; the persistence layer protects invariants that can change under contention.

## 2. A trust boundary is not a binary trust/distrust switch

### 2.1. Trust what, and based on what evidence?

Data can be trustworthy in origin yet invalid in content. A validly signed message may come from a buggy producer. A database row may have been imported under an older software version. An administrator authorized to edit config can still enter the wrong type or scope.

| Data source | What may already be guaranteed | What still needs verification |
| --- | --- | --- |
| Browser or mobile client | May have UX validation | Type, schema, value domain, and permissions on server |
| Authenticated request | Identity or credentials verified per protocol | Resource permissions, business data, and current state |
| Internal service | Transport channel or service identity may be verified | Contract, version, scope, and delegated authority |
| Message broker | Producer or source topic may be known | Schema, event semantics, operation validity, and deduplication |
| Database | Value was stored at some point in time | Provenance, current invariants, and suitability for new context |
| File import | Uploader may be known | Encoding, structure, resource limits, and per-row rules |

Never write "already on the internal network, so no validation needed." Network location is only one piece of context. Trust decisions must bind to identity, permitted scope, and contracts enforceable by the receiving component.

### 2.2. Boundaries follow responsibility, not just hosts

A trust boundary can sit between client and API, between two services, between consumer and domain service, or between stored data and an export component. It does not necessarily correspond to separate physical machines.

Even inside the same process, turning an unchecked string into a query column name, file path, or executable command is a context change needing its own contract. Data valid for display does not automatically become a valid instruction for an interpreter.

Conversely, there is no need to repeat identical decoding or syntax checks in every internal method. Once a layer constructs immutable objects with explicit guarantees and call paths are controlled, downstream layers can rely on those exact guarantees. Dynamic and context-dependent conditions must still be checked at their responsible components.

## 3. Tracing data from source to effect

An effective way to locate boundaries is starting from the effect to protect and tracing backward to data sources. For an inventory reservation, decision-affecting data may include warehouse, SKU, quantity, tenant, caller, and idempotency key.

```mermaid
flowchart TD
    A[HTTP request from client] --> B[HTTP adapter: limits, parse, schema]
    C[Message from producer] --> D[Consumer adapter: envelope, schema, version]
    B --> E[Command value contract]
    D --> E
    F[Verified identity context] --> G[Application service: permissions and scope]
    E --> G
    G --> H[Data operation protecting current invariants]
    H --> I[Result or business event]
```

The diagram shows two entry paths sharing a value contract while each adapter retains responsibilities for its protocol. Consumers cannot cite HTTP validation as evidence for messages if messages never pass through the HTTP adapter.

At each arrow, ask:

- Is data passed as bytes, parsed structure, or business object?
- Which sources can control each field?
- Which checks ran and which guarantees remain valid?
- Does the receiver decode or transform the data further?
- Do any effects occur before required conditions are confirmed?

This tracing uncovers bypass paths—such as admin APIs, batch jobs, consumers, or import scripts invoking the same data-creation operation without passing through the same contract.

## 4. Writing a contract for a boundary

A boundary contract should describe at least five parts: inputs, interpretation, acceptance conditions, output guarantees, and failure behavior.

```text
Boundary: HTTP adapter creating inventory reservation requests.
Untrusted sources: body, path, and client-sent headers.
Trusted context: identity and tenant from server-side authentication.
Interpretation: parse per published media type; no out-of-protocol decoding.
Limits: explicit caps on body, structural depth, field length, and item count.
Schema: accept published fields only; reject server-managed attributes.
Value conditions: warehouse code, SKU, quantity, and request key meet dedicated contracts.
Output: immutable command with validated types and value domains.
Not yet guaranteed: warehouse permissions, sufficient stock, or request uniqueness.
On failure: return stable error code; no reservation record or creation event emitted.
```

The "not yet guaranteed" section stops downstream layers from inferring beyond validation results. A properly typed command may still target a nonexistent warehouse or one outside the caller's permitted scope.

Limits require units and enforcement points. For example, byte limits on bodies must apply while reading, not just by measuring a String after allocating the entire payload. If decompression is supported, post-decompression limits must also be defined.

## 5. Dividing responsibility across layers

### 5.1. Client and gateway

Client validation offers early feedback and reduces user mistakes. It is helpful yet can never be the sole mandatory control for a server security rule.

The gateway can enforce size limits, rate limits, content types, or partial schemas. The backend must still enforce contracts it owns, especially if any entry path bypasses the gateway or the gateway lacks sufficient business context.

When multiple layers check a factor like body limits, layered defense can be configured intentionally. What must be avoided is two layers interpreting protocols differently or using incompatible definitions of valid values.

### 5.2. Protocol adapters

Adapters own the shape of incoming data: bytes, encoding, parsers, schemas, source data types, and protocol rules. They are also where information that parsing can discard must be caught—such as duplicate JSON keys if the contract rejects duplicates.

If a framework silently coerces numbers to Strings or picks one value among duplicate parameters, the domain layer can no longer tell the original request broke the contract. Requirements must therefore attach where needed information still exists.

Adapters must not bind requests directly onto entities carrying fields like tenant, owner, approval status, or admin privileges. Translate a bounded input schema into a purpose-built command.

### 5.3. Value contracts and domain

Stable rules such as "quantity is an integer from 1 to 1,000" or "SKU matches published structure" can be encapsulated in factories or value objects shared across entry paths.

Annotations on a DTO take effect only if the call mechanism actually triggers validation. Direct internal calls may bypass that mechanism. Requirements must not cite annotation presence as sole evidence.

The domain layer protects business invariants at the right spots. Do not collapse all of them into one giant validator; explicitly state which invariants hold at value creation, use-case execution, and data persistence.

### 5.4. Application service and authorization

The application service binds commands to caller context and actual resources. It must determine operation permissions and resource scope from authoritative sources.

For example, a syntactically valid `warehouseCode` does not prove the caller may reserve stock at that warehouse. If tenant came from the body, a request could attempt to select another scope. Authoritative tenant must come from verified auth context or designed delegation mechanisms.

An object named `TrustedContext` or `VerifiedCaller` does not prove identity was verified. Architecture must control where that object is constructed and passed; never deserialize it from a request and treat the class name as a guarantee.

### 5.5. Data layer and point of effect

Certain conditions can change between check time and use time. For inventory, reading "stock sufficient" and decrementing in a separate operation may fail to preserve invariants under concurrent requests.

Requirements must protect conditions at the update operation via transactions, conditional updates, constraints, or architecture-appropriate consistency mechanisms. Never assume a single check at the HTTP boundary resolves all race conditions.

Likewise, uniqueness of codes or idempotency keys must be protected where contending requests are coordinated. A "does not exist yet" check prior to insert does not create uniqueness on its own.

## 6. Requirement example: reserving warehouse stock

Suppose the system lets users reserve stock via request:

```json
{
  "warehouseCode": "WH_HCM",
  "sku": "BOOK_JAVA_01",
  "quantity": 3,
  "requestId": "REQ_2026_A001"
}
```

The limits below are illustrative product decisions, not universal rules for every warehouse.

| Data or condition | Contract | Responsible component |
| --- | --- | --- |
| Body | JSON object matching schema; reject unknown fields or duplicate keys | HTTP adapter |
| `warehouseCode`, `sku` | ASCII string, length 3..32; starts with uppercase letter or digit, remainder adds `_` and `-` | Adapter and value factory |
| `quantity` | JSON integer, no type coercion, value `1..1,000` | Adapter and value factory |
| `requestId` | ASCII string, length 8..64; letters, digits, `_`, `-` only | Value factory |
| Tenant, caller | From verified identity context | Auth mechanism and application service |
| Warehouse permissions | Caller may reserve stock in warehouse within authoritative tenant | Authorization in use case |
| Inventory | Never create holds yielding negative available quantity | Concurrency-controlled data operation |
| Deduplication | Same scope and request ID do not create multiple holds | Application service and state store |

No client-controlled `tenantId`, `approved`, `availableStock`, or `ownerId` fields are permitted in this schema. If a client sends them, the adapter handles them per published unknown-field policy, which in this example is rejection.

### 6.1. Traceable requirements

```text
SEC-BND-01: Every entry path creating reservations must enforce the corresponding value contract.
SEC-BND-02: HTTP adapter rejects invalid source types, duplicate keys, and out-of-schema fields.
SEC-BND-03: Authoritative tenant must never be taken from the reservation request body.
SEC-BND-04: Passing value validation never permits skipping warehouse authorization.
SEC-BND-05: Available quantity must never become negative under valid concurrent requests.
SEC-BND-06: Requests rejected before business logic create no reservations or reservation-created events.
SEC-BND-07: Request IDs are scoped by defined subject, tenant, and operation.
SEC-BND-08: Same idempotency key with differing payload is handled per conflict contract.
SEC-BND-09: Consumers and batches must not rely on the HTTP adapter having run.
```

Each requirement must trace to risk, implementing component, and evidence type. For instance, SEC-BND-05 needs concurrency tests or equivalent proof for the update mechanism; testing a factory with negative quantities is insufficient to prove the inventory invariant.

## 7. Java illustration: constructing commands with narrow, clear guarantees

The example below focuses on creating immutable objects from adapter-parsed data. The private constructor funnels normal call paths through the factory, yet this is not an isolation boundary against arbitrary code running inside the same process.

```java
import java.util.regex.Pattern;

public final class ReservationInput {
    private static final Pattern ITEM_CODE =
            Pattern.compile("[A-Z0-9][A-Z0-9_-]{2,31}");

    private static final Pattern REQUEST_ID =
            Pattern.compile("[A-Za-z0-9_-]{8,64}");

    private final String warehouseCode;
    private final String sku;
    private final int quantity;
    private final String requestId;

    private ReservationInput(
            String warehouseCode,
            String sku,
            int quantity,
            String requestId) {
        this.warehouseCode = warehouseCode;
        this.sku = sku;
        this.quantity = quantity;
        this.requestId = requestId;
    }

    public static ReservationInput from(RawRequest raw) {
        if (raw == null) {
            throw new InvalidInput("INVALID_BODY");
        }

        String warehouse = requireItemCode(
                raw.warehouseCode(), "INVALID_WAREHOUSE_CODE");
        String sku = requireItemCode(raw.sku(), "INVALID_SKU");

        Integer quantity = raw.quantity();
        if (quantity == null || quantity < 1 || quantity > 1_000) {
            throw new InvalidInput("INVALID_QUANTITY");
        }

        String requestId = raw.requestId();
        if (requestId == null
                || requestId.length() < 8
                || requestId.length() > 64
                || !REQUEST_ID.matcher(requestId).matches()) {
            throw new InvalidInput("INVALID_REQUEST_ID");
        }

        return new ReservationInput(warehouse, sku, quantity, requestId);
    }

    private static String requireItemCode(String value, String errorCode) {
        if (value == null
                || value.length() < 3
                || value.length() > 32
                || !ITEM_CODE.matcher(value).matches()) {
            throw new InvalidInput(errorCode);
        }
        return value;
    }

    public String warehouseCode() {
        return warehouseCode;
    }

    public String sku() {
        return sku;
    }

    public int quantity() {
        return quantity;
    }

    public String requestId() {
        return requestId;
    }

    public record RawRequest(
            String warehouseCode,
            String sku,
            Integer quantity,
            String requestId) {
    }

    public static final class InvalidInput extends RuntimeException {
        public InvalidInput(String code) {
            super(code);
        }
    }
}
```

This factory guarantees the four values match their published domains. It does not know whether the warehouse exists, whether the SKU belongs to that warehouse, whether the caller has permission, or whether stock is sufficient.

`RawRequest.quantity` is `Integer`, yet that alone does not prove the source JSON was an integer. The adapter must configure the parser and binding to reject out-of-contract types or coercions before constructing `RawRequest`.

The resulting object has no setters and holds only Strings and primitives. If a command contains collections or mutable objects, copy them or define ownership policies so inputs cannot be mutated post-validation.

### 7.1. Application flow after the factory

Business processing can be described in pseudocode:

```text
1. Obtain caller and tenant from verified context per system mechanism.
2. Construct ReservationInput from parsed and schema-valid request.
3. Look up warehouse within authoritative scope and check reservation permissions.
4. Derive idempotency key by tenant, subject, and operation type.
5. Execute data operation preserving inventory and idempotency invariants.
6. Persist outcome, emit events per chosen consistency mechanism.
7. Return appropriate result; never interpret infrastructure failures as validation success.
```

Physical execution order may vary. Preliminary authorization checks should run early if they avoid unnecessary work; resource limits must precede expensive steps. What is mandatory is never producing effects without satisfying the corresponding conditions.

When permissions or policies can change mid-processing, the system must specify when permissions take effect and use a risk-appropriate consistency mechanism. Never assume a check performed hours earlier remains valid for a currently executing job.

## 8. Consumers, batches, and alternative entry paths

### 8.1. Messages do not automatically become valid commands

Producers may have validated before sending, yet consumers must still validate the contract they accept and conditions under their ownership. Reasons include producer version skew, serialization bugs, replayed legacy messages, or producers authorized to publish yet not authorized for every operation.

If a message represents a past event, consumers must interpret event semantics properly rather than arbitrarily treating it as an authorized command to trigger new mutations. If a message is a command, verify corresponding identity, permissions, or delegation mechanisms.

Consumer validation can share value factories with APIs if they genuinely share the same contract. Envelopes, schema versions, source verification, and retry policies remain distinct consumer responsibilities.

### 8.2. Classifying errors to prevent infinite retries

Messages failing schema or carrying out-of-range quantities generally do not turn valid on retry. Transient infrastructure failures may fit bounded retries. Classification must follow contract, avoiding endless processing loops on bad messages.

Requirements should specify retry counts, quarantine or dead-letter handling, permitted logged metadata, and controlled replay mechanisms. Never log raw sensitive payloads merely because a consumer flagged a validation error.

Deduplication also needs design: messages may be redelivered per system semantics. A well-formed request ID does not prove an effect happened only once. Protect identification and result persistence within an appropriate consistency boundary.

### 8.3. Batches and imports

System-run batch jobs can still read files, partner feeds, or staging tables that fail the current contract. Place boundaries where data turns into business operations, not solely at the file-upload UI.

Partial-write versus all-or-nothing rules must be clear. If a row fails, does the system halt the batch, skip the row, or generate an exception report? Outcomes must show which items took effect while preserving invariants and authorization per operation.

Never reuse an overly broad system account in place of resolving per-record scope. Who supplied the data and which resources it may affect still require evidence.

## 9. Changing state and the check-to-use gap

Some checks protect stable value properties, such as SKU structure. Others hold only at check time, such as stock, membership permissions, quotas, or resource state.

Specifications should separate both groups so a "validated" object never carries an expired promise:

| Condition type | Example | Where protection belongs |
| --- | --- | --- |
| Value invariant | Quantity in `1..1,000` | Shared factory or value class |
| Resource relationship | SKU belongs to warehouse in permitted scope | Use case and scoped queries |
| Contention-mutable condition | Sufficient stock or under quota | Update operation with consistency control |
| Mutable permissions | Member just had permissions revoked | Check and execution timing per policy |
| Uniqueness | Same request ID creates no duplicate effect | State store and concurrency constraints |

For deferred jobs, decide which conditions lock at intake and which must be re-checked at execution. There is no universal answer for all use cases; requirements must state the choice and its consequences.

A successful authorization check cannot substitute for a proper conditional data update, and a successful data constraint does not prove the caller had permission. Guarantees must combine by responsibility.

## 10. Maintaining consistent interpretation across components

Boundaries are meaningful only if the checking component and using component understand the same value. Identify where decoding, normalization, and type conversion occur, and test cases where source information can be lost.

For instance, gateway and backend may pick different values when parameters repeat. A field checked before normalization can differ after normalization. A filter run on raw strings does not prove the parser's resulting structure is valid.

Requirements should pin the internal representation used for validation and downstream execution. Never validate one copy and execute using unchecked raw data. For signed protocols, verification and transformation ordering must obey the signature contract; never auto-normalize data in ways altering signed content.

When data enters a new technical context, maintain point-of-use controls: bind parameters for query values, map dynamic column names through allowed sets, context-encode outputs, and bound resources on file access or network calls. Passing API validation does not replace those controls.

## 11. Testing evidence per boundary

This section describes requirement verification criteria, not an internal QA run or project test execution.

### 11.1. Value and protocol tests

Include valid, missing-field, null, wrong-type, out-of-bounds, out-of-domain-character, extra-field, and duplicate-key cases per adapter policy. Each case must specify rejection point and expected error code.

For the stock reservation example, quantities `0`, `1`, `1,000`, and `1,001` verify value bounds. Strings `"3"` and decimals must be tested at the adapter to prove no-coercion policies rather than only calling the factory with an `Integer`.

### 11.2. Permission and scope tests

| Scenario | Required evidence |
| --- | --- |
| Valid user, permitted warehouse | Proceeds to business checks |
| Syntactically valid warehouse code in another tenant | No hold created outside authoritative scope |
| Client appends `tenantId` or `approved` | Never used as decision source; rejected per illustrative schema |
| Internal service sends request exceeding delegated authority | Blocked at corresponding permission control |
| Caller loses permission before deferred job executes | Outcome obeys published check-timing policy |

Public error details must obey information-disclosure policies. For instance, the system may need to prevent callers from distinguishing nonexistent resources from existing out-of-scope resources, while internal logs retain controlled reason codes.

### 11.3. Bypass-path and contention tests

Send data through APIs, consumers, and batches to confirm each path enforces the required contract. Never conclude all paths are safe from a single HTTP controller integration test.

Include multiple concurrent valid requests reserving stock to prove available quantity never turns negative, replayed identical request IDs, and identical keys with altered payloads. These tests verify properties that value factories cannot protect alone.

### 11.4. Failure side-effect tests

Verify failed requests create no out-of-contract business records or events. If rejection events are recorded, specify their contents, bounds, and access permissions.

For infrastructure failures while checking permissions or loading mandatory policies, test the agreed failure mode. Never interpret "unable to verify" as "passed." Using stale snapshots, rejecting, or running degraded features must follow explicit conditions.

## 12. Operations and change management

Each boundary needs a contract owner and compatible change process. Raising limits, adding fields, or widening domains can affect parsers, consumers, storage, and downstream sinks.

Validation configuration must be verified before activation. If a mandatory policy fails to load, the system needs designed fallback behavior rather than silently skipping checks. Logs should carry rule codes, entry path, and correlation IDs when appropriate, omitting raw sensitive data or unbounded payloads.

Counting rejections by error type helps separate out-of-contract clients, version skew, and abuse. However, zero rejected requests is never proof that all permissions and business invariants are right.

During architecture reviews, hunt for new call paths that can cause mutations without crossing the intended boundary. Adding a consumer or admin API changes the entry-path inventory, requiring updates to both validation ownership and test evidence.

A trusted boundary is where the system enforces its published guarantees. Good design specifies what inputs cross it, what outputs may be trusted, what conditions remain to be checked, and what mechanisms protect final effects when state or permissions change.
