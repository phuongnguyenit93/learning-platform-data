# Validating Allowed Types, Fields, and Operators from Input

A Java API provides a booking search feature backed by MongoDB. Users are allowed to request bookings with status CONFIRMED:

~~~~json
{"status":"CONFIRMED"}
~~~~

However, a client could also send:

~~~~json
{"status":{"$ne":"CANCELLED"}}
~~~~

If the backend passes the JSON body straight into a MongoDB filter, `status` may be interpreted as a **query operator** instead of a status value. The system could return far more records than intended, even though the database is simply executing the exact query handed to it.

The same issue occurs when clients can choose sort field names, projections, update operators, or aggregation stages. A request can be valid JSON—even assembled using an official driver builder—yet read sensitive data, edit unauthorized fields, or trigger overly expensive queries.

This lesson belongs to **Database NoSQL → Data Security** and explains how to **validate allowed types, fields, and operators from input** in Java applications using NoSQL. Key topics include strict JSON parsing, typed DTOs, field/operator allowlists, domain-specific query ASTs, tenant authorization, query-cost limits, read/write input validation, and examples for MongoDB, DynamoDB, Cassandra, Redis, and OpenSearch. The end includes test matrices, a runbook, and exercises.

> **Principle:** Client input must be treated strictly as **input values**, never arbitrarily promoted into **query language structure**. The server must decide which fields, operators, paths, projections, sorts, and mutations are permitted. Parameter binding protects literal values; it **does not automatically verify whether field names and operators match the caller's permissions**.

> **Scope:** Examples use Java 21, Jackson, and NoSQL drivers. Numbers such as max limit 100 or max range 90 days illustrate sample policies only. Verify exact driver/framework versions and security contracts before deployment.

## 1. NoSQL Injection Is Not Identical to SQL Injection

Common risks:

| Risk Type | What Input Controls | Impact |
| --- | --- | --- |
| Query selector injection | Object/query operator instead of literal | Returns broader results |
| Operator injection | NE, OR, range, regex, expression | Alters query semantics |
| Field/path injection | Field names and nested paths | Accesses sensitive data |
| Mass assignment | Update fields outside the DTO | Modifies tenant, role, status |
| Aggregation injection | Group, lookup, script, output stages | Data exposure, high CPU/I/O |
| Search DSL abuse | Wildcards, `query_string`, regex, scripts | Expensive queries, policy bypass |
| Sort/projection abuse | Sort fields or returned fields | Infers or leaks internal fields |
| Query complexity abuse | Huge IN/OR lists, deep nesting | Exhaustion / DoS |
| Tenant bypass | Client-selected scope | Reads or edits another tenant |
| Dynamic command abuse | Redis commands, table/collection, CQL identifiers | Escapes API boundaries |

Three dimensions must be handled separately:

1. **Syntax/grammar:** Which inputs constitute valid expressions for the API?
2. **Authorization:** Who is permitted to run that expression on which resources?
3. **Cost:** Is the expression bounded in scan load, depth, and duration?

An injection-safe query can still lack authorization or be far too expensive.

### 1.1. Correct Database Execution Does Not Prove API Safety

If an API lets users submit raw filter documents, the database executes those filters accurately per spec. The flaw is that the API **delegates more query-decision authority than the product contract allows**.

### 1.2. Never Treat Internal Apps as Infallible Sources

HTTP, queues, webhooks, batch imports, GraphQL variables, and payloads from other services can all carry malformed or manipulated input. Every boundary must validate its own contract.

## 2. Defensive Layers

~~~~mermaid
flowchart TD
    C["Untrusted input"] --> L["Body size, content type, depth"]
    L --> P["Strict JSON parser"]
    P --> T["Typed DTO / schema"]
    T --> V["Field, operator, value validation"]
    V --> A["Trusted principal + tenant authorization"]
    A --> Q["Allowlisted query compiler"]
    Q --> B["Query budget, timeout, rate limits"]
    B --> D[("NoSQL")]
    D --> R["Approved response projection"]
~~~~

- **Transport/parser:** valid encoding, within byte size and depth caps, no duplicate fields violating policy.
- **DTO/domain:** right types, enums, numbers, timestamps, and cross-field relationships.
- **Policy:** allowed fields, operators, and paths.
- **Authorization:** whether the user holds rights on the resource and fields.
- **Compiler:** emits database syntax exclusively from approved branches.
- **Resource protection:** limits on scans, batches, timeouts, pagination, and concurrency.
- **Storage:** schema constraints, ACLs, least privilege.
- **Response:** leaks no out-of-scope data.

No single step replaces all the others.

## 3. Defining a Small Business-Focused Query Language

A booking search API might publish:

~~~~json
{
  "status":"CONFIRMED",
  "createdFrom":"2026-11-01T00:00:00Z",
  "createdBefore":"2026-12-01T00:00:00Z",
  "sortBy":"CREATED_AT",
  "sortDirection":"DESC",
  "limit":50
}
~~~~

Contract:
- `status` is an enum (optional per endpoint).
- `createdFrom`/`createdBefore` are `Instant`s.
- `sortBy` has two defined options.
- `sortDirection` is `ASC` or `DESC`.
- `limit` is an integer from 1 to 100.
- No raw filters.
- No `tenantId` from the client.
- No client-supplied database field names or operator names.

### 3.1. Policy Table

| Field | Type | Operators | Bounds | Permission |
| --- | --- | --- | --- | --- |
| status | Enum | EQ or bounded IN | PENDING/CONFIRMED/CANCELLED | User allowed to view bookings |
| createdAt | Instant | GTE, LT | Max 90-day range | User allowed to view bookings |
| bookingId | String ID | EQ | Canonical ID | Resource authorization |
| amountMinor | Long | GTE/LTE | Bounded numeric | FINANCE |
| sortBy | Enum | Static sort mapping | CREATED_AT, BOOKING_ID | User allowed to view |
| limit | Integer | Page size | 1–100 | User allowed to view |
| tenantId | Not accepted from body | Server-added EQ | Authenticated context | Server only |
| internalRiskScore | Not exposed | None | — | Internal |
| passwordHash | Not exposed | None | — | Internal |
| role | Excluded from search DTO | None | — | Internal |

### 3.2. Field Existence Does Not Mean Field Permission

A field may be eligible to:
- Display.
- Filter.
- Sort.
- Group/aggregate.
- Update.
- Export.

These are **distinct permissions**. A user permitted to view `amountMinor` is not automatically permitted to sort or range-filter on another financial field.

### 3.3. Prefer Allowlists Over Blocklists

Blocklists blocking a few characters or operators easily miss:
- Operator variants.
- Nested paths.
- Valid yet sensitive fields.
- Alternate encodings.
- New query features in newer engine versions.

Allowlists compile only **reviewed structures**, rejecting unknown inputs by default.

## 4. Anti-Pattern: Passing a Map Directly as a MongoDB Filter

~~~~java
@PostMapping("/bookings/search")
public List<Document> search(@RequestBody Map<String, Object> body) {
    return collection.find(new Document(body))
            .into(new ArrayList<>());
}
~~~~

This design lacks boundaries:
- Clients choose fields.
- Clients can supply operator-like objects.
- Queries lack inherent tenant scope.
- No typed domain validation exists.
- Clients can construct hugely expensive queries.
- No field-level authorization exists.

### 4.1. Another Bug: Overwriting Tenant

~~~~java
Document filter = new Document("tenantId", authenticatedTenant);
filter.putAll(untrustedBody);
~~~~

If `body` includes `tenantId`, it overwrites the condition derived from the principal.

### 4.2. Adding `AND tenant` Alone Is Insufficient

~~~~java
Bson filter = Filters.and(
        Filters.eq("tenantId", authenticatedTenant),
        arbitraryClientFilter
);
~~~~

While this guards against simple tenant overwrites, `arbitraryClientFilter` can still touch forbidden fields, regexes/scripts, huge query costs, or out-of-API semantics. **Tenant scope does not replace field/operator allowlists.**

### 4.3. String Escaping Does Not Replace Type Checking

If `status` must be an enum string, a JSON object cannot be treated as a status literal merely by escaping characters. Reject wrong types before query compilation.

## 5. Real JSON Type Checking

If `status` has type **enum string**, then:

~~~~json
{"status":"CONFIRMED"}
~~~~

is valid, whereas:

~~~~json
{"status":{"$ne":"CANCELLED"}}
~~~~

~~~~json
{"status":["CONFIRMED","PENDING"]}
~~~~

~~~~json
{"status":true}
~~~~

~~~~json
{"status":1}
~~~~

~~~~json
{"status":null}
~~~~

must be handled under an explicit type and nullability contract rather than interpreted like other queries.

### 5.1. JSON Types Differ From BSON Types

JSON has string, number, boolean, object, array, and null. BSON and Java distinguish further:
- Int32 / Int64 / Decimal128 / Double.
- Date / Instant.
- ObjectId / UUID.
- Binary.
- BigDecimal / long / enum.

Never pass a raw `Map<String,Object>` across layers and hope every layer preserves matching semantics.

### 5.2. Numeric Strings Differ From Numbers

~~~~json
{"limit":50}
~~~~

and:

~~~~json
{"limit":"50"}
~~~~

have different types. Under a strict contract, disable unwanted scalar coercion.

### 5.3. Null, Missing, and Defaults

- Missing `limit` may default to 50.
- Explicit `null` `limit` may be rejected.
- `limit=0` rejected.
- `limit=50` valid.

Java primitive `int` defaults to `0` when omitted; boxed `Integer` distinguishes null/missing in some flows, though dedicated validators are needed if you must distinguish **explicitly sent `null`** from an **omitted field**.

### 5.4. Unknown Enums

If `status="SUPERUSER"` is invalid, never map it to null and drop the filter. Dropping the `status` predicate causes the query to return overly broad results.

## 6. Parsers Must Enforce Limits

Check:
- Supported Content-Type.
- Max body bytes at ingress/server.
- Max JSON nesting depth.
- Max string and number lengths.
- Max array and object members per schema.
- Duplicate key policy.
- Unknown property policy.
- Scalar coercion rules.
- UTF-8 / Unicode handling.
- Rate limits.

### 6.1. Duplicate JSON Keys

~~~~json
{
  "status":"CONFIRMED",
  "status":{"$ne":"CANCELLED"}
}
~~~~

Different parsers or gateways may keep the first key, keep the last key, or reject. That causes **validation/parser differentials**. The clean defense is rejecting duplicate keys at trusted boundaries.

### 6.2. Unknown Properties

~~~~json
{"status":"CONFIRMED","role":"ADMIN"}
~~~~

If `role` is not part of the DTO, reject rather than silently ignoring on sensitive APIs. Unknown fields can signal client version skew, overposting, or probing.

### 6.3. Deep Objects and Huge Arrays

Body byte limits do not replace max depth, max nodes, and array cardinality caps. Syntactically valid JSON can still exhaust parser or query-compiler CPU and memory.

## 7. Java 21 DTOs: Fixed Types

~~~~java
import java.time.Instant;

public enum BookingStatus {
    PENDING, CONFIRMED, CANCELLED
}

public enum SortField {
    CREATED_AT, BOOKING_ID
}

public enum SortDirection {
    ASC, DESC
}

public record BookingSearchRequest(
        BookingStatus status,
        Instant createdFrom,
        Instant createdBefore,
        SortField sortBy,
        SortDirection sortDirection,
        Integer limit
) {}
~~~~

The DTO excludes:
- User-supplied `tenantId`.
- Raw MongoDB filters.
- Arbitrary fields/operators.
- Pipelines.
- Index or table names.
- `role` or `internalRiskScore`.

Yet a typed DTO still needs value and authorization validation.

### 7.1. Domain Validator

~~~~java
import java.time.Duration;
import java.time.Instant;

public final class BookingSearchValidator {
    public record Validated(
            BookingStatus status,
            Instant from,
            Instant before,
            SortField sort,
            SortDirection direction,
            int limit
    ) {}

    public static Validated check(BookingSearchRequest input) {
        if (input == null) {
            throw new IllegalArgumentException("body required");
        }

        int limit = input.limit() == null ? 50 : input.limit();
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit out of range");
        }

        Instant from = input.createdFrom();
        Instant before = input.createdBefore();

        if (from != null && before != null) {
            if (!from.isBefore(before)) {
                throw new IllegalArgumentException("range order");
            }
            if (Duration.between(from, before)
                    .compareTo(Duration.ofDays(90)) > 0) {
                throw new IllegalArgumentException("range too wide");
            }
        }

        return new Validated(
                input.status(),
                from,
                before,
                input.sortBy() == null
                        ? SortField.CREATED_AT : input.sortBy(),
                input.sortDirection() == null
                        ? SortDirection.DESC : input.sortDirection(),
                limit
        );
    }
}
~~~~

If the endpoint requires `status`, reject `null`. Max values shown here are sample policy constants.

### 7.2. Bean Validation

In Spring, you can also add:
- `@NotNull`.
- `@Min` / `@Max`.
- `@Size`.
- `@Valid`.
- Custom validators for `from < before`.

Annotations do not replace strict parsers, authz, query allowlists, or cost controls.

## 8. Jackson Strict Parsing

Example configuration with Jackson 2.15+:

~~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.MapperFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

public final class StrictJson {
    public static ObjectMapper create() {
        JsonFactory factory = JsonFactory.builder()
                .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                .streamReadConstraints(
                        StreamReadConstraints.builder()
                                .maxNestingDepth(16)
                                .maxStringLength(4096)
                                .maxNumberLength(64)
                                .build())
                .build();

        return JsonMapper.builder(factory)
                .addModule(new JavaTimeModule())
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .disable(MapperFeature.ALLOW_COERCION_OF_SCALARS)
                .build();
    }
}
~~~~

### 8.1. Practical Notes for Real Use

- Verify exact Jackson version and available methods.
- Ensure your web framework actually uses this mapper/decoder.
- Custom deserializers may perform different coercions.
- Validate null/missing semantics separately.
- Enforce max body bytes at ingress/HTTP server.
- Never enable polymorphic default typing carelessly on untrusted input.
- If legacy clients exist, migrate via API versioning or scoped endpoints.

### 8.2. Unknown Enums Must Never Become Null

If a feature converts unknown enum values to null/default and the service omits null filters, users receive broader result sets. Never let parse errors turn into broad queries.

## 9. Compiling DTOs Into Fixed Queries

~~~~java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Sorts.*;

import java.util.ArrayList;
import java.util.Date;
import java.util.List;

import com.mongodb.client.FindIterable;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.conversions.Bson;

public final class BookingMongoQuery {
    public static FindIterable<Document> search(
            MongoCollection<Document> collection,
            String authenticatedTenant,
            BookingSearchValidator.Validated input
    ) {
        if (authenticatedTenant == null ||
                authenticatedTenant.isBlank()) {
            throw new SecurityException("missing tenant");
        }

        List<Bson> filters = new ArrayList<>();
        filters.add(eq("tenantId", authenticatedTenant));

        if (input.status() != null) {
            filters.add(eq("status", input.status().name()));
        }
        if (input.from() != null) {
            filters.add(gte("createdAt", Date.from(input.from())));
        }
        if (input.before() != null) {
            filters.add(lt("createdAt", Date.from(input.before())));
        }

        Bson sort = switch (input.sort()) {
            case CREATED_AT -> input.direction() ==
                    SortDirection.ASC
                    ? orderBy(ascending("createdAt"),
                              ascending("bookingId"))
                    : orderBy(descending("createdAt"),
                              descending("bookingId"));
            case BOOKING_ID -> input.direction() ==
                    SortDirection.ASC
                    ? ascending("bookingId")
                    : descending("bookingId");
        };

        return collection.find(and(filters))
                .sort(sort)
                .limit(input.limit());
    }
}
~~~~

Here:
- Tenant comes from auth context.
- Field names are fixed.
- Operators come from code.
- Status is a literal enum.
- Dates convert explicitly to Date/BSON types.
- Sort has only two options.
- Limit is bounded.

### 9.1. What Is Still Needed?

- Resource-level authorization.
- Response DTOs stripping internal fields.
- Query timeouts and quotas.
- Proper indices.
- Cursor/pagination policies.
- Read consistency per contract.
- Error and trace redaction.
- Schema constraints.

### 9.2. Builders Do Not Protect Dynamic Fields

~~~~java
Filters.eq(untrustedFieldName, validatedValue)
~~~~

can still violate field authorization. Builders construct valid BSON; they do not know which fields a user may filter on.

## 10. Field Names, Nested Paths, and Normalization

Depending on the DSL, certain characters and paths carry special semantics:
- Dots traverse nested paths.
- Dollar-prefixed keys denote MongoDB operators.
- Reserved identifiers.
- Wildcards/scripts in search.
- Unicode and encoding differences.

Even a valid database field can be internal-only.

### 10.1. Map Aliases to Constants

~~~~java
public static String toDbSortField(SortField sort) {
    return switch (sort) {
        case CREATED_AT -> "createdAt";
        case BOOKING_ID -> "bookingId";
    };
}
~~~~

Never use direct request inputs like:

~~~~text
sortBy = "security.internalRiskScore"
~~~~

or construct database paths by concatenating raw client metadata keys.

### 10.2. Custom Fields Require a Schema Registry

If tenants create custom fields:
- Aliases are registered and checked for collisions.
- Server maps aliases to internal storage paths.
- Types and allowed operators are defined.
- Role and tenant checks apply.
- Cost and sizes are bounded.
- Schemas are versioned.
- Canonicalization is uniform.

### 10.3. Do Not Blindly Lowercase All Identifiers

Identifiers may be case-sensitive or byte-exact. Apply normalization strictly per contract, consistently across validation, authorization, and queries.

## 11. Per-Field / Per-Operator Allowlists

| Field | EQ | IN | GTE/LT | REGEX | SORT |
| --- | :---: | :---: | :---: | :---: | :---: |
| status | Yes | Yes, max 3 | No | No | No |
| createdAt | Optional | No | Yes | No | Yes |
| amountMinor | By role | No | By role | No | By role |
| bookingId | Yes | No | No | No | Yes |
| tenantId | Server-only | No | No | No | No |
| customerName | Per API | No | No | No by default | No |
| internalRiskScore | No | No | No | No | No |

### 11.1. Never Accept Raw Operator Names

~~~~json
{
  "field":"status",
  "operator":"NOT_EQUALS",
  "value":"CANCELLED"
}
~~~~

If `status` supports only `EQ`, reject it. Never map operator strings dynamically into driver builders.

### 11.2. When Flexible Filters Are Needed

Use business-level operator names:
- `EQUALS`.
- `AFTER_OR_EQUAL`.
- `BEFORE`.
- `ONE_OF`.

Then:
1. Parse field enum.
2. Parse operator enum.
3. Verify the `(field, operator)` tuple is allowed.
4. Parse the value according to the field's type.
5. Apply role and tenant checks.
6. Bound list sizes, ranges, and depth.
7. Compile into static driver operations.

### 11.3. Avoid Broad Expression Fallbacks

Never include an "unknown operator → parse raw JSON" branch; that defeats the allowlist completely.

## 12. Domain ASTs: The Safe Way to Scale Expressiveness

~~~~java
import java.time.Instant;

public sealed interface BookingCriterion
        permits StatusEquals, CreatedAfter, CreatedBefore {}

public record StatusEquals(BookingStatus value)
        implements BookingCriterion {}

public record CreatedAfter(Instant value)
        implements BookingCriterion {}

public record CreatedBefore(Instant value)
        implements BookingCriterion {}
~~~~

Compiler:

~~~~java
import static com.mongodb.client.model.Filters.*;
import java.util.Date;
import org.bson.conversions.Bson;

public final class BookingCriterionCompiler {
    public static Bson compile(BookingCriterion criterion) {
        return switch (criterion) {
            case StatusEquals s ->
                    eq("status", s.value().name());
            case CreatedAfter d ->
                    gte("createdAt", Date.from(d.value()));
            case CreatedBefore d ->
                    lt("createdAt", Date.from(d.value()));
        };
    }
}
~~~~

### 12.1. Advantages

There is no variant for:
- `ArbitraryMongoOperator`.
- `RawAggregation`.
- `ScriptExpression`.
- `DynamicCollection`.

Adding a new filter type forces a review of domain policy, authorization, cost/indices, and tests.

### 12.2. Nested Trees Must Still Be Bounded

If the AST supports `AND`/`OR`, cap:
- Max tree depth.
- Max nodes.
- Max OR branches.
- Max IN list size.
- Max time range.
- Max query cost.

An overly huge valid tree can still overload the server.

## 13. Operators Requiring Extra Caution

Categories that carry high risk depending on engine:
- `NE`/`NIN`/`EXISTS` expand result sets.
- `OR`/`NOR`/`NOT` alter logical scope.
- Regex/wildcards can trigger huge scans or ReDoS.
- Scripts/expressions/functions execute out-of-domain logic.
- Aggregation `$lookup`/`$unionWith`/`$group` fan-out.
- Pipeline output/write stages.
- Geo/vector searches with large radii or candidate counts.
- Unbounded graph traversals.

### 13.1. Regex Is Not the Default for Text Search

For plain text lookup:
- Use a proper full-text or search index.
- Treat user input as literal text.
- Cap length.
- Reject raw regexes.
- Bound query execution time and index scan cost.

Escaping metacharacters does not guarantee fast execution.

### 13.2. `IN` and Ranges

Even when `status IN` is allowed, cap max list size. An array of 100,000 IDs blows up query cost and message size.

## 14. Grouping Tenant Filters With the Right Boolean Logic

Desired:

~~~~text
tenant = T42 AND (status = PENDING OR status = CONFIRMED)
~~~~

Never emit:

~~~~text
(tenant = T42 AND status = PENDING) OR status = CONFIRMED
~~~~

because the second branch reads other tenants' data.

~~~~java
Bson scoped = Filters.and(
        Filters.eq("tenantId", authenticatedTenant),
        Filters.or(
                Filters.eq("status", "PENDING"),
                Filters.eq("status", "CONFIRMED")
        )
);
~~~~

The server must own boolean grouping. Never accept raw user `OR` trees and combine them loosely.

### 14.1. Where Does Tenant Come From?

From the verified principal, token, or session—never from the request body. When admins can target other tenants, enforce explicit authorization, auditing, and dedicated API contracts.

### 14.2. Resource-Level Authorization

Tenant scope alone may be insufficient:
- Project ownership.
- Booking owner.
- Field visibility.
- Deleted records.
- Financial roles.
- Organization hierarchy.

Enforce permissions per operation and record as needed.

## 15. Update Validation and Mass Assignment

An endpoint renaming a booking might receive:

~~~~json
{"displayName":"Vacation","expectedVersion":17}
~~~~

Never let a body carrying extra `tenantId`, `role`, `status`, or other internal fields pass straight into the persisted entity.

### 15.1. Dedicated DTO

~~~~java
public record RenameBookingRequest(
        String displayName,
        Long expectedVersion
) {}
~~~~

### 15.2. Fixed Update Operators

~~~~java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

public final class RenameBooking {
    public static boolean execute(
            MongoCollection<Document> collection,
            String authenticatedTenant,
            String bookingId,
            RenameBookingRequest request
    ) {
        if (request == null || request.expectedVersion() == null
                || request.expectedVersion() < 0) {
            throw new IllegalArgumentException("expectedVersion");
        }

        String name = request.displayName();
        if (name == null || name.isBlank()
                || name.codePointCount(0, name.length()) > 120) {
            throw new IllegalArgumentException("displayName");
        }

        // Also enforce record-level authorization.
        UpdateResult result = collection.updateOne(
                and(
                        eq("tenantId", authenticatedTenant),
                        eq("bookingId", bookingId),
                        eq("version", request.expectedVersion())
                ),
                combine(
                        set("displayName", name),
                        inc("version", 1L)
                )
        );

        return result.getMatchedCount() == 1L;
    }
}
~~~~

### 15.3. Remaining Boundaries

- Route `bookingId` must be canonicalized.
- Resource authorization must be explicit.
- `matchedCount == 0` can mean not found or version conflict.
- Timeout retries can leave `UNKNOWN` commit outcomes.
- `operationId`/idempotency helps on side-effecting mutations.
- Audit/versioned events per policy.

### 15.4. Raw Update Documents Are Forbidden

Never accept update operators from request bodies just to implement a generic PATCH quickly. Permission to change `displayName` never grants permission to change `tenantId`, `accountStatus`, or append to `auditEvents`.

## 16. Business State Machines Are Stricter Than Type Validation

A `status` enum may be type-valid yet represent an illegal transition:
- `PENDING → CONFIRMED` may require reserving inventory.
- `CONFIRMED → CANCELLED` carries conditions.
- `CANCELLED → CONFIRMED` may be forbidden.
- One booking slot must never double-confirm.

Enforce:
- Current authoritative state.
- Expected version.
- Actor permissions.
- Conditional updates/transactions.
- Idempotency.
- Auditing.

A generic `setStatus` API checking only enum membership fails to protect business invariants.

## 17. Sort, Projection, and Pagination Are Attack Surfaces

### 17.1. Sort

Sorting by `internalRiskScore` leaks relative ordering even when the field is stripped from responses. Map public sort enums strictly to approved paths.

### 17.2. Projection

~~~~json
{"fields":["bookingId","status","passwordHash"]}
~~~~

must never be served by public APIs. Build role-appropriate response DTOs rather than returning full Documents.

### 17.3. Pagination

- Bounded limit.
- Bounded offset / deep pagination.
- Cursors scoped by tenant and query.
- Stable tie-breakers.
- No client-chosen arbitrary sort keys.
- Query deadlines.
- Separate export APIs for bulk retrieval.

### 17.4. Cursors

Cursors may encode last sort keys, query fingerprints, and tenant. If held by clients:
- Protect integrity (signatures/tokens).
- Bind to principal and tenant.
- Set expiry.
- Never trust raw decoded JSON.
- Reject another tenant's cursor.

## 18. Aggregations: Templates Instead of Raw Pipelines

If a public API accepts arbitrary pipelines:

~~~~json
{
  "pipeline": [
    {"$match":{"status":"CONFIRMED"}},
    {"$group":{"_id":"$tenantId","count":{"$sum":1}}}
  ]
}
~~~~

clients can dictate group keys, joins, expressions, output stages, or data scopes—unacceptable for standard search/report endpoints.

### 18.1. Report Templates

~~~~json
{
  "report":"BOOKING_COUNT_BY_DAY",
  "createdFrom":"2026-11-01T00:00:00Z",
  "createdBefore":"2026-12-01T00:00:00Z"
}
~~~~

The server:
- Selects a static pipeline.
- Inserts the tenant filter in the right place.
- Validates the time range.
- Bounds group cardinality.
- Enforces rate and cost limits.
- Verifies the role may view that report.

### 18.2. Admin Consoles

If raw querying is required for administration, isolate it as its own security boundary: elevated roles, auditing, read-only credentials where appropriate, sandboxes, approvals, timeouts, and data masking.

## 19. DynamoDB: Placeholders Do Not Grant Field Permissions

DynamoDB uses expressions and aliases:
- `KeyConditionExpression`.
- `FilterExpression`.
- `UpdateExpression`.
- `ExpressionAttributeNames`.
- `ExpressionAttributeValues`.

Example:

~~~~text
UpdateExpression = "SET #f = :v"
ExpressionAttributeNames = {"#f": userChosenField}
~~~~

If `userChosenField` names a secret attribute, aliases do not prevent unauthorized writes. **Parameterization and escaping are not field authorization.**

### 19.1. `KeyCondition` vs. `FilterExpression`

`FilterExpression` does not replace partition-key design or make scans cheap. Enforce tenant/partition scope in the API and forbid arbitrary Scans or broad public filters.

### 19.2. `AttributeValue` Types

`S`, `N`, `BOOL`, `NULL`, `L`, `M`, and sets must be validated against domain types. Never let clients choose type tags violating the contract.

### 19.3. IAM

App roles should hold minimal permissions by table, action, and supported conditions. A validation bug does less harm when DB credentials lack system-wide privileges.

## 20. Cassandra CQL: Bind Values, Allowlist Identifiers

Prepared statement:

~~~~sql
SELECT booking_id, status
FROM booking_by_tenant
WHERE tenant_id = ?
  AND bucket_day = ?;
~~~~

Bound values stop literals from altering CQL syntax. Yet table names, column names, and identifiers cannot be bound as values.

Wrong:

~~~~java
String cql = "SELECT * FROM " + untrustedTable
        + " WHERE " + untrustedColumn
        + " = '" + untrustedValue + "'";
~~~~

Right in principle:
- Map tables/columns from constants or enums.
- Bind values via prepared statements.
- Keep query shapes fixed to partition keys.
- Bound page sizes, consistency, and timeouts.
- Disallow arbitrary `ALLOW FILTERING`.
- Enforce appropriate RBAC.

Syntactically valid queries can still fail performance expectations if they scan along the wrong access path.

## 21. Redis: Key Namespaces, Commands, and Scripts

A Redis endpoint shaped like:

~~~~json
{"command":"ARBITRARY_COMMAND","args":["..."]}
~~~~

hands far too much power to callers. Replace with domain commands like `GetCart`, `SetPreference`, and `InvalidateCatalog`.

### 21.1. Key Scope

Never construct:

~~~~text
"tenant:" + tenantFromBody + ":cart:" + cartId
~~~~

without verifying access rights. Take `tenant` from trusted context, validate/canonicalize `cartId`, and follow strict key-encoding rules.

### 21.2. Lua

Never accept raw Lua scripts from clients. Use reviewed scripts with validated keys/arguments, understanding atomicity scope and Redis Cluster constraints.

### 21.3. Redis ACLs

Minimal key-pattern and command permissions provide defense in depth. ACLs do not replace application authorization.

## 22. OpenSearch / Elasticsearch: Raw DSL Is Not a Text Search API

Search DSL supports `bool`, regex, wildcards, `query_string`, scripts, aggregations, sorts, and runtime fields. Public APIs should generally not accept full raw DSLs.

### 22.1. Literal Text

User types:

~~~~text
beachfront apartment
~~~~

That is **text data**, not `query_string` or regex syntax. The server can construct static `match`/`multi_match` queries over allowed fields with:
- Max string length.
- Tenant filter.
- Result size cap.
- Appropriate analyzer and index.
- No raw scripts.
- No arbitrary index aliases.

### 22.2. Expensive Query Controls

Bound:
- Regexes and wildcards.
- Deep pagination.
- Aggregation bucket counts.
- Scripts and runtime fields.
- Nested joins.
- Vector kNN candidate counts.
- Timeouts and rates.

An input free of dangerous characters can still trigger a full scan.

### 22.3. Search Indices Are Not Authorities

GSIs and search indices are eventually consistent; a query miss does not prove the source lacks an item. Input validation and read-consistency contracts are distinct concerns.

## 23. Graph NoSQL: Labels and Traversal Depth

With Cypher or Gremlin:
- Bind values.
- Map labels, edge types, and property names from allowlists.
- Bound traversal depth and fan-out.
- Enforce tenant and resource authorization.
- Reject arbitrary query fragments.

A syntactically valid graph traversal can still cross into unauthorized data or blow up CPU.

## 24. Storage Schema Validation Is a Complementary Layer

Database validators and constraints can:
- Block writes with wrong types or missing fields.
- Curb schema drift.
- Protect against multiple writers.
- Reinforce mandatory fields and role policies.

They do not replace:
- Read authorization.
- Filter/operator allowlists.
- Sort/projection permissions.
- Aggregation cost controls.
- API response redaction.
- Tenant isolation.
- Timeouts and rate limits.

### 24.1. Legacy Data

If v1 records store `amountMinor` as a string while v3 uses Long:
- Maintain a migration strategy.
- Version codecs.
- Test read compatibility.
- Track unmigrated record ratios.
- Never loosen public input to arbitrary Maps merely because historical records are heterogeneous.

## 25. Protecting Query Costs

An illustrative policy:

~~~~yaml
bookingSearch:
  maxBodyBytes: 16384
  maxJsonDepth: 16
  maxFilterNodes: 12
  maxOrBranches: 3
  maxInValues: 50
  maxTimeRangeDays: 90
  maxPageSize: 100
  maxQueryDurationMs: 1000
  maxConcurrentQueriesPerTenant: 20
  allowRawRegex: false
  allowScripts: false
  allowRawAggregation: false
  allowDynamicFieldNames: false
~~~~

Tune real limits against your SLOs, indices, tenant workloads, and capacity.

### 25.1. Query Cost Classes

- Partition-key equality: relatively cheap.
- Indexed bounded range: moderate.
- Cross-partition scan: expensive.
- Unindexed sort: expensive.
- Broad regex/script: deny on public APIs.
- Exports: dedicated privileged route with separate quotas.

### 25.2. Admission and Resource Limits

Add:
- Driver/server query timeouts.
- Connection pool budgets.
- Per-tenant concurrency caps.
- Rate limits.
- Circuit breakers.
- Backpressure.
- Slow-query metrics.

Even a tiny query repeated 100,000 times per second can overwhelm the database.

## 26. Boundary Type Checks

### 26.1. Long Overflow

~~~~json
{"amountMinor":9223372036854775808}
~~~~

Exceeds signed 64-bit `long`. Parsers must reject or use wider numeric types per contract—never wrap or truncate silently.

### 26.2. Decimals

For currency, validate `BigDecimal` precision, scale, rounding, and non-negative bounds; never pass through `double` and lose precision.

### 26.3. Date/Time

- ISO timestamps with explicit offsets.
- `start < end`.
- Max range cap.
- Calendar timezone policy.
- Never trust client clocks as commit versions.

### 26.4. UUID / ObjectId / String Identifiers

- Exact format and length checks.
- Reject objects in place of ID strings.
- Canonicalize where allowed by contract.
- Never drop the filter if an ID is invalid.

### 26.5. Unicode

Java `String.length()` counts UTF-16 code units, not grapheme clusters. Set length policies in bytes or code points as suited to your app, and keep canonicalization consistent across validation, authorization, and cache keys.

## 27. Safe Error Responses

~~~~json
{
  "code":"INVALID_FILTER",
  "message":"The status field must be a supported status.",
  "requestId":"R-486"
}
~~~~

Never return raw database commands, stack traces, connection strings, secrets, or full PII payloads.

| Scenario | Response Direction |
| --- | --- |
| Invalid JSON | 400 |
| Wrong type / unknown field / operator | 400 / 422 |
| Missing authentication | 401 |
| Insufficient permissions | 403 or concealment policy |
| Version conflict | 409 |
| Rate / resource limit | 429 per contract |
| Database unavailable | 5xx, never turn into an input error |

### 27.1. Never Handle Bad Input by Dropping the Filter

If an invalid status causes the app to omit the status condition, queries return broader results. Explicit rejection is far safer.

### 27.2. Never Treat Timeouts as `NOT_FOUND`

A database failure does not prove a record is absent. Never negative-cache errors as `NOT_FOUND`.

## 28. Observability and Incident Signals

Metrics:
- `wrong_type_reject_total`.
- `unknown_field_reject_total`.
- `forbidden_operator_reject_total`.
- `query_cost_reject_total`.
- `authz_denied_total`.
- `normalized_query_shape_counts`.
- Scanned-to-returned ratio.
- p95 / p99.
- Request throttles and errors.

Redacted log:

~~~~json
{
  "event":"QUERY_INPUT_REJECTED",
  "requestId":"R-486",
  "endpoint":"booking-search",
  "reason":"WRONG_TYPE",
  "fieldAlias":"status",
  "expectedType":"enum-string",
  "receivedType":"object",
  "rawValueCaptured":false
}
~~~~

Never put raw JSON, `userId`, tokens, or arbitrary field values into metric labels; that causes high cardinality and data leakage.

### 28.1. Distinguish Client Bugs From Probing

A spike in invalid filters may reflect a buggy client release or active probing. Correlate source, release timelines, frequency, scopes, and impact rather than guessing intent from a single payload.

## 29. Unit Test Matrix

| Input | Expected Result |
| --- | --- |
| status CONFIRMED | Valid |
| status UNKNOWN | Reject |
| status empty string | Reject |
| status object | Reject wrong type |
| status array | Reject under scalar contract |
| status boolean | Reject |
| status number | Reject |
| limit 0 | Reject |
| limit 100 | Valid |
| limit 101 | Reject |
| limit string `"50"` | Reject under strict types |
| Unknown property | Reject |
| Duplicate JSON key | Reject |
| `createdFrom >= createdBefore` | Reject |
| Time range exceeding limit | Reject |
| Raw update operator | Reject |
| Raw aggregation pipeline | Reject |
| Forbidden sort field | Reject |

### 29.1. Assert Query Compilation

For valid requests:
- Tenant filter is always present.
- Field names are fixed.
- Operators match allowlist.
- Limit and sort are bounded.
- Zero raw operators or user-supplied fields.
- Response DTO contains zero secrets.

### 29.2. Cross-Tenant Integration

Create booking A in T1 and B in T2 with identical status. Assert T1 cannot:
- Read B.
- Update B.
- Sort or count across B.
- Reuse T2's cursor.
- Read role-restricted fields.

### 29.3. Mutation Concurrency

Two writers sharing `expectedVersion`:
- Only one valid transition succeeds.
- Version conflict is returned accurately.
- Tenant and role remain unchanged.
- Timeout retries supply `operationId` where side effects exist.

## 30. Property-Based Testing and Fuzzing

Generate in a controlled harness:
- Scalars, arrays, objects.
- Nested operator-like keys.
- Duplicate fields.
- Unknown paths.
- Unusual Unicode inputs.
- Oversized strings.
- Overflow numbers.
- Huge IN/OR lists.
- Null/missing combinations.
- Invalid dates.
- Wrong enum casing.

Properties:
1. Out-of-grammar inputs never produce DB queries outside the allowlist.
2. Tenant scope is never lost.
3. Zero dynamic DB fields originate from clients.
4. Query complexity stays within budget.
5. Invalid payloads are rejected before hitting the database.
6. Errors contain zero secrets or PII.
7. Responses expose zero internal fields.
8. Zero cross-tenant reads or updates.

Run in an isolated test cluster with synthetic data, rate limits, and zero real payment or notification side effects.

## 31. Dynamic Custom Fields

A SaaS platform may let tenants define custom fields, while keeping tight controls:

~~~~json
{
  "fieldAlias":"customPriority",
  "storagePathId":"tenant-field-17",
  "type":"INTEGER",
  "allowedOperations":["EQ","GTE","LTE"],
  "minValue":0,
  "maxValue":100,
  "allowSort":false,
  "visibility":"TENANT_ADMIN"
}
~~~~

The server:
- Queries the right tenant's registry.
- Checks roles.
- Maps `fieldAlias` to an approved internal storage path.
- Parses values by type.
- Caps query cost.
- Versions schema policies.
- Scopes cached query results by tenant, role, and policy version.

A custom field's existence never grants all users access to it.

## 32. Validation Differs From Authorization

A completely valid input can still cause:
- Broken Object-Level Authorization when a user picks another tenant's booking ID.
- Broken Function-Level Authorization when a user calls an admin endpoint.
- Field-level leakage via projection or sorting.
- DoS via overly expensive queries.

Keep these layers distinct:
- DTO and type validation.
- Field and operator allowlists.
- Resource and field authorization.
- Query cost and rate limits.
- Output redaction.

Having only two filters in the frontend is never a reason to trust the API body; attackers or buggy clients can craft requests directly.

## 33. Rolling Out Stricter Validation

Suppose an older app accepted `"50"` as a string for `limit` via implicit coercion. Switching to strict integers:
- Legacy clients may receive 400s.
- Plan API contracts and versioning.
- Canary strict mode.
- Monitor rejection reasons.
- Notify SDK integrators.
- Never keep a permanent raw-filter bypass just for backward compatibility.

Rollout sequence:
1. Inventory active query shapes via redacted metrics.
2. Design DTOs and allowlists.
3. Build the query compiler.
4. Write tests.
5. Run a canary.
6. Migrate clients.
7. Disable legacy raw mode.
8. Audit remaining paths.

If an admin query console exists, isolate it behind its own security boundary with auth, auditing, and quotas.

## 34. Runbook When Suspecting NoSQL Operator Injection

### Step 1 — Identify

- Are cross-tenant records appearing in responses?
- Are unauthorized updates occurring?
- Are DB QPS or p99 spiking abnormally?
- Are objects arriving in scalar fields?
- Are unknown operators or fields spiking?
- Are suspicious sorts or internal projections appearing?

### Step 2 — Contain

- Rate-limit or disable affected endpoints per incident policy.
- Tighten overly broad DB roles.
- Preserve evidence and audit trails.
- Revoke credentials if exposed.
- Never paste raw PII into tickets.

### Step 3 — Gather Metadata

- App build version.
- Driver, Jackson, and framework versions.
- Effective parser configuration.
- Controllers and DTOs.
- Query compiler.
- Database schemas and roles.
- Feature flags.

### Step 4 — Reproduce

Synthetically test:
- Baseline valid request.
- Object instead of scalar.
- Duplicate keys.
- Unknown fields.
- Forbidden operators/sorts.
- Raw updates/aggregations.
- Cross-tenant bodies.
- Huge IN lists / ranges.

Verify invalid inputs never reach the DB.

### Step 5 — Fix

- Typed DTOs.
- Strict parsers.
- Per-field/operator allowlists.
- Trusted identity/tenant context.
- Static driver builders.
- Domain mutations.
- Least privilege.
- Query budgets.
- Sanitized errors.

### Step 6 — Verify

- Unit, integration, and fuzz tests.
- Cross-tenant tests.
- Performance/cost tests.
- Client compatibility checks.
- Audit affected data.
- Monitor post-deploy rejections and DB load.

## 35. Common Misconceptions

1. **"NoSQL has no injection."** Selector, operator, and DSL injection all exist.
2. **"JSON is just data so it can't affect queries."** JSON objects can become query expressions.
3. **"Escaping strings is enough."** Does not stop object or operator injection.
4. **"Driver builders automatically allowlist fields."** False.
5. **"Parameter binding protects dynamic identifiers."** False.
6. **"Blocking dollar signs is enough."** Does not block forbidden fields or costly queries.
7. **"Blacklisting one operator suffices."** Other operators and paths exist.
8. **"Just ignore unknown fields."** Can hide client bugs or mass assignment.
9. **"Mapping unknown enums to null is safe."** May drop filters and widen results.
10. **"Numeric strings and numbers are identical."** Strict contracts distinguish them.
11. **"Booleans and `1` are the same."** False.
12. **"Null and missing are always the same."** False.
13. **"Duplicate JSON keys are harmless."** Causes parser differentials.
14. **"Body byte limits replace depth limits."** False.
15. **"Typed DTOs need no domain validation."** Still need bounds and state checks.
16. **"Client-sent `tenantId` can be trusted."** False.
17. **"`putAll` after setting the tenant predicate is safe."** Can overwrite it.
18. **"`AND tenant` allows any remaining operators safely."** False.
19. **"If a field exists, it's fine to filter or sort on it."** False.
20. **"If a field is readable, it's fine to update it."** False.
21. **"Entities make convenient PATCH DTOs."** Leads to mass assignment.
22. **"Raw update operators belong on every endpoint."** False.
23. **"A valid status enum implies a valid state transition."** False.
24. **"DB schema validators protect reads."** Insufficient.
25. **"Hiding fields in responses protects sorts and filters."** Ordering can still leak info.
26. **"Sorting by risk score doesn't reveal values."** Ordering leaks relative scores.
27. **"Huge limits are safe because they're ints."** Costs still need caps.
28. **"`IN` lists can be unbounded."** Causes resource exhaustion.
29. **"Escaped regexes are always fast."** Can still trigger full scans.
30. **"Raw search DSLs are required for advanced search."** Typed ASTs handle it safely.
31. **"DynamoDB placeholders equal authorization."** False.
32. **"CQL can bind any table or column name."** False.
33. **"Redis key prefixes from bodies act as tenant boundaries."** False.
34. **"Redis ACLs aren't needed if the app validates."** Defense in depth matters.
35. **"Graph traversals need no depth limits."** Fan-out risk.
36. **"Custom fields cannot be allowlisted."** Schema registries enable allowlisting.
37. **"Frontend forms stop query abuse."** Backends must validate.
38. **"Invalid input should return an empty list."** Hides violations.
39. **"Logging full invalid payloads aids investigation."** Creates PII and secret exposure risks.
40. **"Raw input in metric labels is helpful."** Causes high cardinality.
41. **"One happy-path test proves safety."** Negative and integration tests are essential.
42. **"No need for duplicate-key tests."** Parser differentials happen.
43. **"Skipping validation improves performance."** Opens security and cost risks.
44. **"Full-access DB roles for apps are harmless."** Huge blast radius.
45. **"Well-typed queries cannot DoS the DB."** Can still be vastly expensive.
46. **"Timeouts mean `NOT_FOUND`."** False.
47. **"Retrying mutations needs no `operationId`."** Causes duplicate side effects.
48. **"Validation equals authorization."** Different goals entirely.
49. **"Fuzzing against production dumps is normal."** Violates privacy and safety.
50. **"Once fixed, no need to monitor rejections."** Post-deploy monitoring is vital.

## 36. Exercise: Designing a Safe NoSQL Search and Update API

A SaaS system has:
- Java 21, Spring Boot.
- MongoDB for Bookings.
- DynamoDB for read models.
- Redis cache.
- OpenSearch for search.
- Roles: `USER`, `SUPPORT`, `FINANCE`, `ADMIN`.
- Fields: `bookingId`, `tenantId`, `status`, `createdAt`, `amountMinor`, `displayName`, `customerNotes`, `internalRiskScore`.
- Search endpoint by status, time, sort, and page.
- Rename endpoint with `expectedVersion`.
- Per-tenant custom fields.

### A. Object / Operator Injection

Compare:

~~~~json
{"status":"CONFIRMED"}
~~~~

and:

~~~~json
{"status":{"$ne":"CANCELLED"}}
~~~~

Answer:
1. How do their JSON types differ?
2. Why is passing a Map straight into `Document` dangerous?
3. How does an enum DTO handle the second payload?
4. Why doesn't escaping a single character solve the root issue?
5. Which test proves rejection before reaching the DB?

### B. Strict Parser

Design:
- `status` enum.
- `createdFrom`/`before` `Instant`s.
- `sortBy`/`direction` enums.
- `limit` integer 1–100.

Specify unknown fields, duplicate keys, null/missing, wrong types, and max body/depth.

### C. Tenant Authorization

Both T1 and T2 have `CONFIRMED` bookings:
1. Where is tenant resolved?
2. Write the exact tenant `AND` status filter.
3. Show a faulty `OR` grouping.
4. How are counts and sorts protected?
5. Which roles may view `amountMinor`?

### D. Field / Operator Matrix

Allow `status` EQ/IN, `createdAt` range, `amountMinor` range only for `FINANCE`, `bookingId` EQ, and deny `internalRiskScore`. Set max IN = 20, max range = 90 days, allowed sort fields, and 4xx rejection errors.

### E. Java Compiler

Write the DTO, validator, enum mapping, MongoDB `Filters`, stable sort, bounded limit, and response DTO, plus unit/integration tests verifying query structure.

### F. Update / Mass Assignment

The rename endpoint takes `displayName` and `expectedVersion`:
1. Why not deserialize into the entity?
2. Why reject raw update documents?
3. How is the conditional version applied?
4. What do you return on version conflict?
5. When a write times out after committing, how does idempotency help?

### G. DynamoDB / CQL / Redis

Explain:
1. `ExpressionAttributeNames` vs. field authorization.
2. `KeyCondition` vs. `FilterExpression`.
3. CQL bound values vs. identifiers.
4. Redis key namespaces and ACLs.
5. Dynamic scripts and cost limits.

### H. OpenSearch / Graph

A user requests raw regexes, script queries, sorting on `internalRiskScore`, deep pagination, and arbitrary graph traversals. Identify what to reject, what belongs in separate privileged APIs, and query budgets.

### I. Custom Fields

A tenant admin registers `customPriority` integer `0..100`:
1. What does the registry store?
2. How is the path mapped?
3. What operator and role policies apply?
4. What index and cost constraints apply?
5. How do policy versioning and caching interact?

### J. Fuzzing

Create at least 15 negative tests:
- Object instead of enum.
- Array instead of scalar.
- Number instead of string.
- String instead of number.
- Unknown enum.
- Duplicate keys.
- Unknown field.
- Null/missing.
- Deep nesting.
- Huge string.
- Long overflow.
- Oversized IN list.
- Overly deep OR.
- Forbidden sort.
- `tenantId` in body.
- Raw update operator.
- Raw aggregation.
- Invalid date range.
- Another tenant's cursor.
- Authorization-denied field.

For each test, record expected error, whether any DB query is emitted, data exposure, and metrics.

### K. Incident

A tenant sees another tenant's bookings after a search filter release. Build a runbook to contain, collect redacted evidence, inspect parser/compiler AND/OR grouping, reproduce T1/T2, patch policies, test, audit impact, and monitor.

### L. Critique

A colleague argues:

> "The frontend only has two filters, so the backend can just take a Map. Stripping dollar signs is enough. DynamoDB placeholders make every field safe. PATCH directly into the entity for convenience. Skipping validation makes it faster."

Critique across trust boundaries, typed DTOs, field/operator allowlists, parameterization vs. authorization, mass assignment, query cost, least privilege, and security tests.

### Solution Approach

A well-protected API enforces:
1. Strict JSON parsing with duplicate/unknown policies and size/depth caps.
2. Typed DTOs/enums and domain validators.
3. Tenant and role resolved from trusted identities.
4. Per-field, per-operator, and per-action allowlists.
5. Query compilers using fixed DB names and operators.
6. Zero raw JSON filters, updates, or pipelines from clients.
7. Domain commands with conditional updates.
8. Output DTOs with resource/field authorization.
9. Database schemas, ACLs, and least privilege.
10. Query budgets, timeouts, and rate limits.
11. Unit, integration, fuzz, and cross-tenant tests.
12. Redacted observability and controlled rollout plans.

## 37. Implementation Checklist

1. **Have all untrusted input boundaries been inventoried?**
2. **Are typed DTOs used instead of pass-through raw Maps?**
3. **Is there an explicit policy for unknown properties?**
4. **Are duplicate keys rejected or resolved consistently?**
5. **Are body size, nesting depth, and array limits enforced?**
6. **Have coercion settings and Jackson version been verified?**
7. **Are enums, numbers, dates, and IDs strictly typed?**
8. **Are null and missing semantics unambiguous?**
9. **Are objects rejected in scalar fields?**
10. **Do DB field names come from allowlisted mappings?**
11. **Are allowed `(field, operator)` pairs governed by policy?**
12. **Are `IN`, `OR`, range, and node caps enforced?**
13. **Are raw scripts, regexes, and aggregations restricted?**
14. **Are sort, projection, and response fields authorized?**
15. **Are pagination sizes and cursors validated?**
16. **Is tenant derived from a trusted principal?**
17. **Are resource-level permissions checked?**
18. **Is `AND`/`OR` grouping covered by cross-tenant tests?**
19. **Do mutation DTOs prevent mass assignment?**
20. **Do domain state transitions enforce conditional authority?**
21. **Is there a policy for version conflicts and unknown timeout outcomes?**
22. **Are DynamoDB expression names allowlisted?**
23. **Are CQL identifiers constant and values bound?**
24. **Are Redis commands, key namespaces, and ACLs locked down?**
25. **Do search DSLs and graph traversals enforce cost budgets?**
26. **Are database schemas and least privilege applied?**
27. **Are timeouts, rate limits, and concurrency caps enforced?**
28. **Do allowed query shapes have matching indices?**
29. **Do error messages omit raw payloads and secrets?**
30. **Are metrics and logs redacted and low-cardinality?**
31. **Are type, operator, duplicate-key, and overflow unit tests present?**
32. **Are compiled query integration tests present?**
33. **Are cross-tenant read/update tests present?**
34. **Are fuzz and property-based tests present?**
35. **Do response DTOs exclude private fields?**
36. **Is there a security migration/rollout plan?**
37. **Does privileged querying have separate audits and quotas?**
38. **Is there an incident runbook?**
39. **Are invalid inputs and DB costs monitored post-deploy?**
40. **Is validation never mistaken for authorization?**

**Conclusion:** Securing NoSQL takes more than escaping strings or calling driver builders. What matters is **never letting input data turn into arbitrary query syntax**. Define a small business-focused grammar, validate **types, fields, operators, nested paths, sorts, projections, updates, and query costs**, and bind them to principal and tenant permissions. Parse into typed DTOs, reject wrong-type/unknown/duplicate inputs per contract, compile into driver expressions using server-chosen fields and operators, and protect the database with least privilege, quotas, and timeouts. Never pass raw Maps, JSON filters, update documents, or aggregation DSLs into NoSQL, and never confuse parameter binding with authorization. Verify with valid, invalid, cross-tenant, mass-assignment, and query-cost abuse tests so bad input can never widen access, corrupt sensitive data, or overload the store.
