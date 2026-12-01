# NoSQL Injection via Query Strings, Filter Objects, or Operators

In a Java API accessing NoSQL, parameters like `email`, `productId`, `status`, or `sortBy` typically arrive from HTTP query strings, JSON bodies, GraphQL variables, message queues, or other services. These values are **data**, not database instructions. A **NoSQL injection** vulnerability occurs when a program inadvertently places untrusted data into a position that determines **query structure, operators, field names, filtering logic, or update commands**.

A simple example: an account-lookup API expects to find **exactly one email**. Yet the backend takes a client-sent object and plugs it straight into a MongoDB filter. If that object carries an operator key such as `$ne`, the database may interpret it as a comparison predicate instead of an email string. The same endpoint can then return unintended records. Similarly, a string-based NoSQL query can change meaning when inputs are concatenated; an update object can unintentionally permit `$unset`, `$inc`, or modifying privilege fields.

Specifically, the claim "NoSQL does not use SQL so there is no SQL injection" is **wrong as a security model**. Many NoSQL systems expose query languages using JSON, CQL, SQL++, Cypher, JSON DSLs, expression strings, or scripts. Every language draws a boundary between **values to match** and **structures controlling execution**.

This lesson belongs to the **Data Security** chapter of the **Database NoSQL** module and focuses on the three attack paths named in the title: **query strings**, **filter objects**, and **operators**. From there, it expands to updates, aggregations, per-tenant authorization, regexes, pagination/sorting, script execution, and concrete defenses in Java with MongoDB, Spring Data, Cassandra, DynamoDB, Cosmos DB, and related systems.

> **Core rule:** Clients may supply **values** for server-defined conditions, never **entire queries, operators, field paths, pipelines, or access rights**. Build command structures in trusted code, bind values with strict types, validate access scope server-side, and grant least-privilege database accounts.

## 1. Understanding "Injection" Across the Data–Code Boundary

A query command has two distinct parts:

~~~text
Trusted structure:
    FIND products WHERE tenantId = ? AND status = ?

Untrusted values:
    tenantId (must come from authenticated server context)
    status   (must be validated against allowed enum)
~~~

The application must decide **structure** first; input data fills only permitted **value** slots.

### 1.1. When Does Data Become Syntax?

Whenever a client string is concatenated into a query source, or an unchecked Map/JSON object is passed directly as an expression tree, quotes, operators, and field names inside the input can be interpreted by the query engine.

### 1.2. NoSQL Injection Is Not Only Unauthorized Reads

Consequences include authentication bypass, tenant-filter bypass, returning more records than intended, modifying/deleting unauthorized fields, triggering resource-exhausting queries, or altering search/aggregation semantics.

### 1.3. Input Validation Does Not Replace Authorization

Even when `productId` is a valid UUID, that does not mean the caller may read that Product. **Format validation** and **object-level authorization** are two separate layers.

### 1.4. Syntactically Valid Queries Can Still Be Dangerous

A filter returning all records may be completely valid syntax to the database. The flaw is that **the client has no right to ask for that broad filter**.

## 2. Exploited Data-Flow Model

~~~mermaid
flowchart TD
    IN["Untrusted HTTP / JSON / event input"] --> DEC["Decoder / deserializer"]
    DEC -->|"Raw string concat"| Q1["Query string"]
    DEC -->|"Raw Map / JSON"| Q2["Filter or update object"]
    DEC -->|"Dynamic operators / fields"| Q3["Expression tree"]
    Q1 --> DB["NoSQL query engine"]
    Q2 --> DB
    Q3 --> DB
    DB --> IMP["Unexpected read / write / resource cost"]
~~~

Bugs can appear in controllers, services, repositories, query builders, custom SDK adapters, migration workers, or background consumers. Never limit your threat model to a single HTTP endpoint.

### 2.1. Inputs to Treat as Untrusted

- JSON bodies, URL query parameters, and route variables.
- Client-supplied HTTP headers carrying sort/filter or tenant metadata.
- GraphQL arguments and variables, WebSocket messages.
- Data read from another database or message queue lacking verified provenance.
- Saved search templates or serialized filters previously stored by users.
- Fields re-entering the system via CSV/JSON imports, ETL, and CDC.

### 2.2. "Parsed Into a JSON Object" Does Not Make It Safe

A parser only validates JSON syntax. `{"$ne":null}` is perfectly valid JSON; placed inside a MongoDB predicate, `$ne` takes on operator semantics.

### 2.3. ORMs and ODMs Have Boundaries Too

`MongoTemplate`, repository frameworks, and fluent query builders can support safe parameter binding, yet if code passes raw JSON/pipelines or client-chosen dynamic field names into the framework, injection vulnerabilities still emerge.

### 2.4. Define Trusted Sources Explicitly

A `tenantId` resolved from a verified identity provider and mapped into a security context differs from a `tenantId` sent by a client in JSON. Sharing a field name does not give them equal trust.

## 3. Three Primary Injection Families

| Flaw Family | How It Happens | Example Components | Core Defense |
|---|---|---|---|
| **Query-string injection** | Concatenating input into query language | CQL, SQL++, Cypher, Cosmos SQL, script expressions | Prepared/bound parameters, avoid string interpolation |
| **Filter-object injection** | Passing client JSON/Maps straight into filters | MongoDB BSON filters, Elastic DSL, aggregation stages | Typed DTOs, server-defined query ASTs |
| **Operator injection** | Client picks `$ne`, `$or`, `$regex`, `$where`, update operators, or expression functions | MongoDB, query DSLs, update pipelines | Server-fixed operators, strict allowlists |

These families often combine. An API accepting a filter JSON string and calling `Document.parse()` sits right at the intersection of query-string and filter-object injection.

## 4. Query-String Injection: Concatenating Query Text

A dangerous design:

~~~java
// BAD: input from HTTP becomes part of query language.
String cql = "SELECT * FROM users_by_email WHERE email = '"
    + userSuppliedEmail + "'";
~~~

If the input contains characters special to the query language, the expression structure changes. Never build manual escaping routines and treat them as a universal fix.

### 4.1. Parameter Binding

With the Cassandra Java Driver:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class UserByEmailReader {
    private final CqlSession session;
    private final PreparedStatement find;

    public UserByEmailReader(CqlSession session) {
        this.session = session;
        this.find = session.prepare(
            "SELECT user_id, email FROM users_by_email "
            + "WHERE email = ?"
        );
    }

    public ResultSet findByEmail(String email) {
        if (email == null || email.isBlank()
                || email.length() > 254) {
            throw new IllegalArgumentException("invalid email");
        }
        BoundStatement bound = find.bind(email);
        return session.execute(bound);
    }
}
~~~

Prepared statements separate the fixed **CQL structure** from the **email value**. Production code still needs business/context checks, timeouts, and exception handling.

### 4.2. Value Binding Does Not Bind Everything

Table names, column names, sort directions, and grammar fragments cannot be passed as string value parameters. When clients choose fields or sort orders, map from a **server-defined allowlist** instead of interpolating strings.

### 4.3. CQL Is Not MongoDB BSON

Both are called NoSQL, yet their query models differ. Prepared CQL prevents string injection; typed MongoDB `Filters.eq` prevents JSON from turning into operators. Never apply one mechanical escaping recipe across both.

## 5. Filter-Object Injection in MongoDB

Suppose the server intends to look up an account by email:

~~~javascript
db.users.findOne({
  email: "user@example.test"
});
~~~

Instead, the application pulls a raw JSON value from the request and drops it into a filter:

~~~java
// BAD: input object is accepted without type validation.
Object untrustedEmail = requestBody.get("email");
org.bson.Document filter =
    new org.bson.Document("email", untrustedEmail);
var user = users.find(filter).first();
~~~

If the client sends `email` as an object instead of a string:

~~~json
{
  "email": {
    "$ne": null
  }
}
~~~

When interpreted as a BSON predicate, `$ne` means **not equal** rather than a literal email string. This illustrates the type/syntax boundary in a test setting, not a valid login payload.

### 5.1. Type Confusion Is the Root Issue

The API expects `email: String`, yet the code accepts `Object` or `Map<String,Object>` and hands it straight to the database. A JSON object gets interpreted as an expression.

### 5.2. Not Just `$ne`

Keys beginning with `$` can denote comparison, logical, pattern, or expression operators depending on position and MongoDB version. Not every position accepts every operator; **semantics depend on query context**.

### 5.3. `Document.parse()` Is Not Sanitization

Parsing turns JSON/Extended JSON strings into data structures; it never proves the caller is allowed to dictate the entire predicate.

### 5.4. Enforce Types Before Querying

Deserialize input into a DTO with `String email`, enforce length/format rules, reject arrays/objects and unknown fields, and build the filter via `Filters.eq` on a fixed field name.

## 6. Finding One Matching Record Is Not Authentication

Bad code example:

~~~java
// BAD: illustrative anti-pattern; never authenticate this way.
var filter = new org.bson.Document()
    .append("username", rawBody.get("username"))
    .append("password", rawBody.get("password"));
var matched = users.find(filter).first();
~~~

This commits two errors at once:

1. Arbitrary JSON objects gain authority as query predicates.
2. Passwords are used directly as query filters instead of verifying against safely hashed stored passwords.

### 6.1. Proper Login Design

Accept `username` and `password` as **strictly typed, bounded strings**, look up the account via equality on the canonicalized username, and verify the password using a dedicated configured password-hashing function. Never store plaintext passwords and never query by raw passwords.

### 6.2. Never Return an Account Just Because "One Record Matched"

An unexpectedly broad query returning the first document does not prove the caller owns that account. Verify credentials, account state, MFA where applicable, auditing, and rate limits.

### 6.3. Deliberate Account Canonicalization

Normalize usernames/emails consistently with product policy and stored data; avoid differing normalization between registration and login or creating logical duplicate accounts. Normalization is not a defense against operator injection.

### 6.4. Never Log Passwords or Full Request Bodies

When injection is suspected, log error category, requestId, endpoint, and field validation failure—never dump secrets into SIEMs or error messages.

## 7. Safe MongoDB Equality with the Mongo Java Driver

An adapter building filters entirely server-side:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.Optional;

public final class UserLookup {
    private final MongoCollection<Document> users;

    public UserLookup(MongoCollection<Document> users) {
        this.users = users;
    }

    public Optional<Document> findByUsername(
            String trustedTenantId,
            String normalizedUsername) {
        if (trustedTenantId == null
                || normalizedUsername == null
                || normalizedUsername.isBlank()
                || normalizedUsername.length() > 128) {
            throw new IllegalArgumentException("invalid identity");
        }

        Bson filter = Filters.and(
            Filters.eq("tenantId", trustedTenantId),
            Filters.eq("usernameNormalized", normalizedUsername)
        );

        return Optional.ofNullable(users.find(filter).first());
    }
}
~~~

### 7.1. Never Take `tenantId` From the Client Body

The parameter name `trustedTenantId` reminds developers the value must come from an **authenticated security context**, not an unverified client string.

### 7.2. `Filters.eq` Fixes the Structure

The application dictates equality on two fixed field names. The user supplies only String values, making `$ne` or `$or` branches impossible.

### 7.3. Account Documents Remain Sensitive

Never return raw documents containing password hashes, reset tokens, permissions, or private metadata. Response DTOs/projections and authorization policies remain mandatory.

### 7.4. Type Safety Alone Does Not Prove Authorization

A valid username string may belong to another tenant. Equality queries alone fail if the app trusts user-supplied tenant contexts or skips permission checks.

## 8. HTTP Query Strings Can Parse Into Objects

A client sends:

~~~text
GET /api/products?status=ACTIVE
~~~

The server expects `status` to be a String enum. Yet certain web frameworks or query parsers accept bracket syntax:

~~~text
GET /api/products?status[$ne]=ARCHIVED
~~~

If a parser converts that into a nested object and the app passes it to a Mongo filter, operator injection occurs. Whether bracket syntax parses into objects **depends on the framework and configuration**; not every Java web stack does this automatically.

### 8.1. Never Assume "It's a Query Parameter, So It Must Be a String"

Some layers bind multi-values, arrays, nested keys, or JSON strings. Declare explicit schemas and reject unexpected shapes.

### 8.2. `status` Is an Enum, Not an Expression

Allow `"ACTIVE"` or `"ARCHIVED"` per business contract; reject `{"$ne":"ARCHIVED"}` or raw Mongo predicates.

### 8.3. Duplicate Parameters

`?status=ACTIVE&status=ARCHIVED` may resolve to first, last, or a list depending on framework. Define exact single-value rules so authorization and query layers never see different values.

### 8.4. Normalize in One Place

If a gateway decodes URLs differently from the backend service, parser differentials arise. Canonicalize under one shared contract and never assume frontend validation suffices.

## 9. Operator Injection: Letting Clients Choose Logic

MongoDB defines many operators with distinct semantics:

| Category | Conceptual Examples | Risk If Client Chooses Arbitrarily |
|---|---|---|
| Comparison | `$eq`, `$ne`, `$gt`, `$lt`, `$in` | Turns exact lookup into broad scan |
| Logical | `$and`, `$or`, `$nor` | Inverts logic or bypasses conditions |
| Pattern | `$regex` | Broad matches, high CPU/regex abuse |
| Expression | `$expr`, `$where` per version | Injects expressions or scripts into evaluation |
| Array | `$elemMatch`, `$all` | Probes nested data unexpectedly |
| Existence/type | `$exists`, `$type` | Probes schemas/fields, widens filters |
| Update | `$set`, `$unset`, `$inc`, `$rename` | Modifies or deletes forbidden fields |
| Pipeline | `$lookup`, `$group`, `$project`… | Query cost, leakage, and side effects per stages/rights |

This list is illustrative. Availability of any operator depends on position, version, and engine. **The `$` character itself is not inherently dangerous everywhere**; danger arises when untrusted input is interpreted as an operator instead of literal data.

### 9.1. User-Defined Operators Are Not a Default Filter Feature

A filter interface should explicitly define `status IN enum`, `priceMinor between min/max`, and `createdAt after`, never exposing the entire MongoDB expression language.

### 9.2. If Advanced Filters Are Needed

Build a **bounded DSL** with explicit grammar, max depth, allowed fields, allowed operators, type checks, and cost budgets. A trusted compiler translates the DSL into a BSON/SDK AST.

### 9.3. Do Not "Fix" by Stripping `$` From All Values

A literal product title can legitimately contain `$`, whereas **values** in equality comparisons should never parse as operators. Type boundaries and server-defined query structures beat character blacklists.

### 9.4. Authorize Operators per API

Customer endpoints must not execute arbitrary admin-only filters even if the query engine supports them. Partition query capabilities by role and use case.

## 10. Injection via Tenant Logic and `$or` Operators

A security requirement states every Product read must stay inside the authenticated tenant.

Flawed logical structure:

~~~javascript
// BAD: conceptual MongoDB predicate.
{
  "$or": [
    {"tenantId": "trusted-tenant"},
    {"status": "ACTIVE"}
  ]
}
~~~

`status=ACTIVE` becomes an independent branch matching records across other tenants. This is not an "escaping" bug—it is a **broken authorization predicate structure**.

### 10.1. Server-Enforced AND

Construct filters as:

~~~java
Bson filter = Filters.and(
    Filters.eq("tenantId", trustedTenantFromPrincipal),
    Filters.eq("status", validatedStatus)
);
~~~

### 10.2. Never Attach Raw Client Filters Into an OR Branch

Even with a valid server tenant filter, wrong boolean composition lets client conditions bypass tenant checks.

### 10.3. Never Trust Client-Selected `tenantId`

A request carrying `"tenantId":"other-tenant"` must not route there if the principal lacks rights. Where cross-tenant admin access exists, verify roles explicitly and audit.

### 10.4. Bind Authorization to Object IDs Too

When looking up by `_id`, include tenant/owner filters where appropriate. Technical uniqueness of `_id` does not grant the bearer access to the record.

### 10.5. Never Treat Database Filters as the Only Security Layer

DB RBAC, IAM, route authorization, ownership policies, audits, and response projections provide defense in depth. Even if an application query has a bug, blast radius shrinks when the DB principal cannot read unrelated collections.

## 11. Injection via Update Objects

An endpoint for changing a display name should **only** edit `displayName`. Dangerous code:

~~~java
// BAD: untrusted update document controls update operators.
Document rawUpdate = Document.parse(request.getUpdateJson());
users.updateOne(
    Filters.eq("_id", trustedUserId),
    rawUpdate
);
~~~

Clients could submit unintended update operators. Example purely to recognize the shape:

~~~json
{
  "$set": {
    "role": "ADMIN"
  }
}
~~~

Passing raw updates to the database when the DB principal has write rights allows **mass assignment / operator injection**. Exact acceptance or rejection of a given update form depends on API, version, and update syntax.

### 11.1. Update Only Allowlisted Fields

~~~java
import com.mongodb.client.model.Updates;

Bson safeUpdate = Updates.combine(
    Updates.set("displayName", validatedDisplayName),
    Updates.currentDate("updatedAt")
);

users.updateOne(
    Filters.and(
        Filters.eq("_id", trustedUserId),
        Filters.eq("tenantId", trustedTenantId)
    ),
    safeUpdate
);
~~~

### 11.2. Never Accept Raw Update Stages for Simple Patch DTOs

Define `PATCH /me` with `{ "displayName":"..." }`, not `{"$set":...}`. Reject disallowed fields or handle per explicit contract.

### 11.3. Sensitive Fields

`role`, `tenantId`, `billingStatus`, `balance`, `isAdmin`, `deleted`, `version`, and `passwordHash` must never be editable through a generic patch endpoint merely because they live in the same document.

### 11.4. Conditional Updates and Idempotency

For business-critical updates, include expected versions/CAS, `commandId`, and authorization. Injection prevention does not replace transactional correctness.

## 12. Dynamic Field-Path Injection

Even when using `Updates.set`, letting clients pick the **field name** is dangerous:

~~~java
// BAD: user controls the field path.
String field = request.getFieldName();
Bson update = Updates.set(field, request.getValue());
~~~

`field` could point to nested, sensitive, or special-syntax paths. Never assume "an SDK builder makes everything safe" when **the field path itself is syntax** passed into the builder.

### 12.1. Allowlist Field Names

~~~java
public enum EditableField {
    DISPLAY_NAME("displayName"),
    PREFERRED_LANGUAGE("preferredLanguage");

    private final String dbPath;

    EditableField(String dbPath) {
        this.dbPath = dbPath;
    }

    public String dbPath() {
        return dbPath;
    }
}
~~~

Map an allowed enum to a fixed database path on the server. Never pass raw text as a field path.

### 12.2. Dots and Special Prefixes

In many query/update languages, dots traverse nested paths and special symbols carry operator meaning. Merely "escaping characters" does not verify permission to edit a field.

### 12.3. Never Accept `Map<String,Object>` as an Unrestricted Update

When patching multiple fields, use a typed DTO or a bounded patch DSL where every field has its own type, range, and write permission.

### 12.4. Keep Internal Paths Protected

Audit, version, tombstone, and owner fields must never be writable from public APIs even if a user guesses their path names.

## 13. Injection via Sort, Projection, and Pagination

Filters are not the only syntax surface. Parameters like `sortBy`, `order`, `fields`, `groupBy`, `pageSize`, and `skip` also affect query plans and returned data.

### 13.1. Dynamic Sort Fields

~~~java
// BAD: free-form field name from HTTP.
var sort = com.mongodb.client.model.Sorts.ascending(
    request.getSortBy()
);
~~~

The builder emits valid BSON syntax while letting clients pick arbitrary fields—potentially triggering heavy unindexed sorts or probing sensitive fields.

### 13.2. Safe Sort Mapping

~~~java
private static String allowedSortPath(String sortBy) {
    return switch (sortBy) {
        case "created" -> "createdAt";
        case "price"   -> "priceMinor";
        default -> throw new IllegalArgumentException(
            "unsupported sort"
        );
    };
}
~~~

### 13.3. Projections Need Allowlists Too

If clients can request custom fields, prevent them from pulling `passwordHash`, `internalNotes`, `resetToken`, or cross-tenant metadata. Build response DTOs server-side; treat DB projections as transfer optimizations.

### 13.4. Cap `limit` and `skip`

`limit=1000000` or deep `skip` triggers heavy scans, network load, and GC pressure without any `$` operator. Enforce upper bounds on pagination and prefer keyset/continuation tokens where suitable.

### 13.5. Never Trust Unchecked Cursor Tokens

Client-returned continuation tokens act like capabilities and must be validated for structure, integrity/signature, and tenant scope; never trust raw bookmarks carrying field or query overrides.

## 14. JSON DSLs: Structure Can Be Injected Without String Concatenation

An endpoint accepting:

~~~json
{
  "filter": {
    "status": "ACTIVE"
  }
}
~~~

and running:

~~~java
// BAD: arbitrary JSON is used directly as MongoDB filter.
Document filter = Document.parse(request.getFilterJson());
return collection.find(filter).into(new java.util.ArrayList<>());
~~~

is vulnerable to **query-by-JSON injection**: no SQL quotes are escaped; the object itself is the command.

### 14.1. Never Parse "Filter JSON" From Public APIs

Unless your product purposefully exposes a sandboxed, authorized query language, accept typed fields like `status`, `minPrice`, and `maxPrice`.

### 14.2. If Saved Filters Are Required

Store ASTs in a **versioned, validated DSL** rather than raw vendor queries. Re-validate schemas and roles on execution, because older saved filters may violate newer policies.

### 14.3. JSON Nesting Depth

A filter with thousands of nested `$or`/conditions spikes parsing, planning, and memory usage. Cap max depth, max terms, max list lengths, and query cost.

### 14.4. Stored Database Data Can Also Be Untrusted

If users save report configs containing raw queries and a scheduler runs them later under DB admin credentials, **second-order injection** occurs at execution time rather than during the original HTTP call.

## 15. Designing Safe Filter DTOs in Java

Instead of accepting raw MongoDB queries:

~~~json
{
  "status": "ACTIVE",
  "minPriceMinor": 1000,
  "maxPriceMinor": 500000,
  "sortBy": "created",
  "limit": 50
}
~~~

Define a strictly typed record:

~~~java
public enum ProductStatus {
    ACTIVE, ARCHIVED
}

public enum ProductSort {
    CREATED, PRICE
}

public record ProductSearchRequest(
    ProductStatus status,
    Long minPriceMinor,
    Long maxPriceMinor,
    ProductSort sortBy,
    Integer limit
) {}
~~~

### 15.1. Strict Schema Binding

JSON `{"status":{"$ne":"ARCHIVED"}}` cannot deserialize into `ProductStatus`. Return `400 Bad Request` on type mismatch instead of silently converting objects into Maps and passing them to the DB.

### 15.2. Unknown Fields

A payload containing `"includeAllTenants":true` must never alter queries. Rejecting unknown fields helps catch client bugs and injection probes; compatibility choices must be explicit.

### 15.3. Numeric Ranges

Validate `minPriceMinor`, `maxPriceMinor`, and `limit` for non-negativity, upper bounds, and `min <= max`. Type checks do not replace business validation.

### 15.4. Never Let DTOs Choose Data Authority

DTOs express allowed business criteria only; resolve trusted tenant context and authorization from server-side security state, never from the client DTO.

## 16. Java MongoDB: Compiling DTOs Into Fixed Filters

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.FindIterable;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;

import java.util.ArrayList;
import java.util.List;

public final class ProductSearchRepository {
    private final MongoCollection<Document> products;

    public ProductSearchRepository(
            MongoCollection<Document> products) {
        this.products = products;
    }

    public List<Document> search(
            String tenantIdFromPrincipal,
            ProductSearchRequest req) {

        if (req == null || req.status() == null) {
            throw new IllegalArgumentException(
                "status required"
            );
        }

        long min = req.minPriceMinor() == null
            ? 0 : req.minPriceMinor();
        long max = req.maxPriceMinor() == null
            ? 10_000_000_000L : req.maxPriceMinor();

        if (min < 0 || min > max
                || max > 10_000_000_000L) {
            throw new IllegalArgumentException(
                "invalid price range"
            );
        }

        int limit = req.limit() == null ? 50 : req.limit();
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException(
                "limit out of range"
            );
        }

        Bson filter = Filters.and(
            Filters.eq("tenantId", tenantIdFromPrincipal),
            Filters.eq("status", req.status().name()),
            Filters.gte("priceMinor", min),
            Filters.lte("priceMinor", max)
        );

        Bson sort = req.sortBy() == ProductSort.PRICE
            ? Sorts.ascending("priceMinor", "_id")
            : Sorts.descending("createdAt", "_id");

        FindIterable<Document> cursor = products.find(filter)
            .sort(sort)
            .limit(limit);

        return cursor.into(new ArrayList<>());
    }
}
~~~

### 16.1. Why Is This Structure Safer?

Operators, field paths, tenant equality, sort fields, and limit bounds are all chosen by the server. Clients influence only bounded typed values within the contract.

### 16.2. What Else Is Needed for Production?

Add principal authorization, response DTO/projections, proper indexing, timeouts/`maxTimeMS`, consistent keyset pagination, metrics, read concerns, and SDK error handling.

### 16.3. Valid Syntax Can Still Be Expensive

Wide price ranges can scan many documents without proper indices. Validate inputs and measure query plans and resource consumption.

### 16.4. Enforce Types on Numeric Values

If raw JSON sends `minPriceMinor` as an object or array, Jackson must reject it rather than converting it into BSON structures.

### 16.5. Preserve Tenant Scope Always

Every search branch must pass through `tenantIdFromPrincipal` and tenant authorization checks. Never add a "generic search" endpoint that skips `tenantId` based on a client-supplied flag.

## 17. Jackson and Validation at the HTTP Boundary

Configure `ObjectMapper` to catch unknown properties:

~~~java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper()
    .configure(
        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
        true
    );

ProductSearchRequest request = mapper.readValue(
    jsonBody,
    ProductSearchRequest.class
);
~~~

### 17.1. Choose DTOs Over `Map<String,Object>`

DTOs enforce that `status` is an enum and `limit` is an integer. Still govern deserialization configs and custom deserializers; having a Java class is not enough if polymorphic deserialization bypasses types.

### 17.2. Never Enable Default Typing Indiscriminately

Polymorphic deserialization over untrusted input introduces its own risks if unconstrained. Stick to fixed target types, allowlisted subtypes, and patched SDKs.

### 17.3. Bean Validation Is a Complement

`@NotNull`, `@Min`, `@Max`, and `@Size` return 4xx early. Yet injection prevention relies primarily on constructing query shapes in code, not regex checks on inputs.

### 17.4. Stop Parse Failures Before the Repository

When type mismatches occur, never fall back to raw `JsonNode` or re-parse as `Document` to "accommodate legacy clients."

### 17.5. Canonicalization Does Not Replace Binding

Trimming, Unicode normalization, or lowercasing aids domain matching; it never substitutes for `Filters.eq`, parameterization, and authorization.

## 18. Spring Data MongoDB: Safety via Query Builders

With Spring Data MongoDB, build queries from fixed fields:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

public final class ProductSearchDao {
    private final MongoTemplate template;

    public ProductSearchDao(MongoTemplate template) {
        this.template = template;
    }

    public java.util.List<ProductDocument> find(
            String trustedTenantId,
            ProductStatus status,
            int limit) {
        if (status == null || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("invalid request");
        }

        Query query = new Query(
            Criteria.where("tenantId").is(trustedTenantId)
                .and("status").is(status.name())
        );
        query.with(
            Sort.by(Sort.Direction.DESC, "createdAt")
        );
        query.limit(limit);
        return template.find(
            query, ProductDocument.class, "products"
        );
    }
}
~~~

`ProductDocument` is an application-defined domain/repository class, not built into Spring.

### 18.1. Query Builders Do Not Guard Raw Escape Hatches

Using `BasicQuery` with client-supplied JSON, or `Criteria` with dynamic user-chosen fields/operators, reintroduces injection risks.

### 18.2. Repository Query Annotations

Spring's parameter binding safely serializes/escapes bound String values per API, yet string interpolation, SpEL, or raw JSON construction inside `@Query` must be audited per version and context. Never assume every `@Query` expression is automatically safe.

### 18.3. Never Return Entities Directly

`ProductDocument` may hold internal fields; map to response DTOs and enforce field-level authorization.

### 18.4. Validate Ownership on Write Paths

Updating by `_id` without `tenantId` or expected version can mutate out-of-scope records even without operator injection.

## 19. `$regex`: Escaped Values Do Not Mean Cheap Queries

A name-search API may allow literal text matching, not arbitrary regexes.

~~~java
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;
import java.util.regex.Pattern;

public Bson nameContainsLiteral(String input) {
    if (input == null || input.length() > 64) {
        throw new IllegalArgumentException("search term too long");
    }
    String quoted = Pattern.quote(input);
    return Filters.regex("nameNormalized", quoted, "i");
}
~~~

### 19.1. Prefer Literal Matching Over User-Defined Patterns

`Pattern.quote` expresses literal-matching intent without letting users inject regex operators. Check how your MongoDB/PCRE version and client encoding interpret quoted patterns and options.

### 19.2. Regex DoS Still Exists

Allowing arbitrary regexes lets complex patterns or unbounded fields spike CPU. Even escaped literal regexes can trigger collection scans if indices cannot be used.

### 19.3. Index Design for Search

Text search, autocomplete, prefix indices, or dedicated search engines suit large datasets better than substring regexes. Query timeouts and limits remain mandatory.

### 19.4. Character Blacklists Are Not the Answer

Banning `$` or `*` in product names breaks valid data. Build expressions from bounded literals and cap execution cost instead of blacklisting characters.

### 19.5. Cross-Tenant Regex

Regex filters must still combine with principal-derived tenant equality; never let search act as an authz bypass.

## 20. `$where`, Expressions, and Server-Side Scripts

Several NoSQL APIs support expression or script evaluation (JavaScript, Lua, or custom expression languages). Concatenating input into script source breaks the data–code boundary.

### 20.1. Never Accept Raw Source Code From Users

APIs passing user `filterScript` strings into `$where` or dynamic code carry high risk. Such features may be deprecated, disabled, or restricted in modern versions; never build public queries with them.

### 20.2. Replace With Fixed Query Operators

A rule like `price between min and max` belongs in typed `$gte`/`$lte` predicates, not user-supplied JavaScript expressions.

### 20.3. When a Rule Engine Is Genuinely Needed

Build a DSL with a restricted grammar, sandboxed interpreter, timeouts, memory/step budgets, role permissions, and auditing—treating it as a dedicated capability rather than a raw database filter.

### 20.4. Least-Privilege DB Principals

Application accounts must not hold scripting, admin, or unneeded write rights. Any internal server-side scripts require code provenance reviews and data-access audits.

## 21. Aggregation Pipeline Injection

MongoDB aggregations chain multiple stages—match, project, lookup, group, sort, merge/write—depending on API and permissions.

~~~java
// BAD: accepting arbitrary pipeline stages as client input.
java.util.List<org.bson.Document> stagesFromUser =
    request.getPipelineStages();
collection.aggregate(stagesFromUser);
~~~

### 21.1. Pipelines Are Query Programs

Letting clients inject `$lookup`, `$group`, or other stages causes fan-out, memory pressure, unintended cross-collection reads, or even writes if permissions allow.

### 21.2. Constrain Stage Grammars

If a product offers a report builder, expose only permitted dimensions, measures, limits, fixed lookup paths, and query cost budgets. Let a server compiler build the pipeline.

### 21.3. Never "Block a Few Dangerous Stages" and Allow Everything Else

Denylists fall behind as vendors add operators. Capability allowlists and typed ASTs are far safer.

### 21.4. Enforce Read-Only Execution

Service credentials must read only required collections; never run report APIs with admin DB credentials.

### 21.5. Bound Result Sizes

Aggregations can emit millions of rows. Cap page sizes, max execution time, memory/spill, concurrency, and response bytes—never rely on filters alone.

## 22. Query-by-Example and Mass Assignment

An anti-pattern:

~~~java
// BAD: all fields from request are treated as database predicates.
Document query = new Document(requestBody);
collection.find(query);
~~~

Unexpected request fields alter query semantics. Similarly, `save(requestBodyAsEntity)` can let callers set fields like `role` or `tenantId`.

### 22.1. Accept Only Explicitly Defined Fields

Search and update APIs need dedicated DTOs rather than exposing internal persistence models directly as public inputs.

### 22.2. Entity Models Are Not Public API Schemas

Storing a field in the database does not mean clients may search or edit it. Public contracts must remain separate from internal schemas.

### 22.3. Hidden Form Fields Are Not Security

Hiding an input in a UI form does not prevent clients from sending it in JSON. The server must enforce allowlists.

### 22.4. Policy for Unknown Properties

Rejecting unknown fields catches contract errors and operator probes. If ignoring unknown fields for backward compatibility, never forward the raw request map down to the database.

## 23. DynamoDB: Expression Strings and Placeholders

DynamoDB uses expressions like `KeyConditionExpression`, `FilterExpression`, `UpdateExpression`, and `ConditionExpression`. **Expression syntax** belongs to the server, while **values** pass through `ExpressionAttributeValues`.

AWS SDK for Java v2 example:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;

String tenantPartitionKey = "TENANT#" + trustedTenantId;

QueryRequest req = QueryRequest.builder()
    .tableName("OrdersByTenant")
    .keyConditionExpression("#pk = :tenantPk")
    .expressionAttributeNames(Map.of(
        "#pk", "PK"
    ))
    .expressionAttributeValues(Map.of(
        ":tenantPk", AttributeValue.builder()
            .s(tenantPartitionKey)
            .build()
    ))
    .limit(50)
    .build();
~~~

### 23.1. Placeholders Bind Values

`:tenantPk` is never interpolated into expression syntax; the SDK sends it as a typed attribute value. Table names and attribute names cannot be protected by value placeholders.

### 23.2. `ExpressionAttributeNames` Is Not Authorization by Itself

Mapping `#field -> rawUserInput` still lets users pick disallowed attribute paths. Allowlist attribute names from a fixed server set.

### 23.3. `FilterExpression` Costs

In DynamoDB, filters run after items are read, so broad scans with filters do not become cheap point lookups. Constrain query costs, key design, and pagination.

### 23.4. Conditional Writes

`ConditionExpression` enforcing versions or quotas must be constructed server-side from business invariants; never let clients alter conditions to bypass constraints.

### 23.5. IAM

DB roles must constrain tables, operations, and access conditions; application parameterization does not replace IAM.

## 24. Cosmos DB for NoSQL: Parameterized SQL Queries

Cosmos DB for NoSQL provides a SQL-like query language supporting parameters. With the Azure Cosmos DB Java SDK, use `SqlQuerySpec`:

~~~java
import com.azure.cosmos.models.SqlParameter;
import com.azure.cosmos.models.SqlQuerySpec;
import java.util.List;

SqlQuerySpec query = new SqlQuerySpec(
    "SELECT * FROM c "
      + "WHERE c.tenantId = @tenant "
      + "AND c.status = @status",
    List.of(
        new SqlParameter("@tenant", trustedTenantId),
        new SqlParameter("@status", validatedStatus)
    )
);
~~~

### 24.1. Value Parameters Differ From Identifiers

`@status` is a value parameter. If supporting dynamic field names, map from an allowlist instead of interpolating into `c.<field>`.

### 24.2. Partition Keys

Queries lacking partition keys or routing broadly cause cross-partition fan-out and high RU usage. Injection-safe syntax does not guarantee cost-safe queries.

### 24.3. Tenant Boundaries

Never trust client-supplied `tenantId`; enforce via verified identity and authorization. Align Cosmos resource roles, data permissions, and query predicates.

### 24.4. RU Limits and Timeouts

Even parameterized queries consume heavy Request Units over large datasets. Enforce max page sizes, timeouts, rate limits, and query charge telemetry.

## 25. Couchbase SQL++ and Dynamic Field Names

SQL++/N1QL is a full expression query language. Never concatenate input directly:

~~~java
// BAD conceptual pattern:
String query = "SELECT o.* FROM orders o WHERE o.status = '"
    + suppliedStatus + "'";
~~~

Use **parameterized values** per SDK, conceptually:

~~~text
SELECT o.*
FROM `bucket`.`scope`.`orders` AS o
WHERE o.tenantId = $tenant
  AND o.status = $status
LIMIT 50
~~~

Bind `$tenant` and `$status` via query options instead of string concatenation.

### 25.1. Bucket, Scope, and Collection Names

Statement identifiers must be chosen by the server, never raw user input. For multi-tenant collection mappings, resolve via trusted server-side tenant context lookups.

### 25.2. Query Service vs. KV Operations

KV GETs by key follow different paths than SQL++ queries. Never assume parameterized queries are automatically fast; index design still matters.

### 25.3. Reject Free-Form `query` Inputs

Public APIs should never execute client-supplied SQL++ statements under broad DB rights unless built specifically as a read-only analytics sandbox with quotas, allowlists, and authorization.

## 26. Neo4j Cypher: Bind Properties, Allowlist Labels

Graph databases like Neo4j use Cypher:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
RETURN o
LIMIT 1
~~~

With modern Java drivers, pass values via named parameters. Conceptual pattern:

~~~java
var result = driver.executableQuery(
    "MATCH (o:Order {tenantId: $tenantId, orderId: $orderId}) "
  + "RETURN o LIMIT 1"
).withParameters(Map.of(
    "tenantId", trustedTenantId,
    "orderId", validatedOrderId
)).execute();
~~~

### 26.1. Labels, Relationship Types, and Property Paths

Structural positions that accept parameterization depend on Cypher/driver versions; never concatenate raw labels or relationship names from clients. Use domain allowlists and fixed query templates.

### 26.2. Traversal Cost

Letting users choose arbitrary path lengths and relationship patterns triggers query explosions even with bound parameters. Cap traversal depth, result sizes, and allowed relationships.

### 26.3. Tenant Isolation

Graph traversals can cross from a tenant node into out-of-scope relationships unless data models and authorization guard against it. Bind tenant filters and enforce graph-level permissions.

## 27. Elasticsearch / OpenSearch JSON Query DSL

Search engines consume JSON query DSLs. If an API accepts raw DSL from clients, requests can inject wildcards, expensive regexes, scripts, broad matches, or unauthorized fields depending on engine and permissions.

### 27.1. Query DSL Is Still Search Control Code

Lacking SQL single quotes does not make raw JSON queries safe. JSON carries operator keys and nesting semantics.

### 27.2. `query_string` vs. Literal Search

`query_string` implements its own operator grammar. Feeding raw "plain search keywords" into `query_string` lets users alter search logic. Prefer `match`, `term`, or `simple_query_string` with well-understood semantics or proper escaping—remembering none of them replaces authorization.

### 27.3. Fixed Fields

Let the server select searched indices and fields; never let clients pick sensitive `_source` fields, arbitrary sort/script fields, or wildcard index names.

### 27.4. Query Cost Budgets

Cap `size`/`from`, depth, wildcard/regex complexity, script execution, timeouts, and per-tenant quotas. Resource exhaustion is another consequence of unconstrained queries.

### 27.5. Search Indices Can Be Stale

Search indices are not always authoritative for permissions or financial state. Enforce authorization and strong business checks against the proper source of truth.

## 28. Redis: Distinguishing Key Values From Command/Script Construction

Redis protocols send structured commands and arguments. Passing a user string as a key to `GET key` does not magically turn it into a separate `DEL` command. However, **dynamically building Lua scripts or generic commands from input** turns data into executable instructions.

### 28.1. Never Concatenate User Data Into Lua Code

~~~java
// BAD conceptual approach: dynamically concatenate user text
// into a Lua script that will later be evaluated.
String script = trustedPrefix + untrustedExpression;
~~~

### 28.2. Fixed Scripts, Data via Arguments

A safer Redis Lua pattern uses **fixed, reviewed scripts**, passing keys and values solely through `KEYS`/`ARGV` per API after validating key ownership and capabilities.

### 28.3. Key Namespaces and Tenants

Never let clients freely target another tenant's key merely because keys are strings. Keys may be data in Redis, yet which key a caller can touch remains an **application authorization decision**.

### 28.4. Wildcards and Key Scans

APIs accepting raw glob patterns or arbitrary key-range scans risk high resource usage or crossing tenant boundaries. Restrict allowed commands and key patterns.

### 28.5. Is Redis a Cache or a Source of Truth?

If Redis is only a cache, injection exposes cached data; if Redis holds authoritative state, unauthorized deletes/updates corrupt core state. Classify Redis's role when assessing impact.

## 29. Why Character Blacklists Are Insufficient

Common flawed patches:

~~~text
Reject requests containing "$"
Remove quotes from text
Replace "[" and "]"
Escape every brace
Delete keys starting with "$"
~~~

### 29.1. Blacklists Lack Context

`$` may be legitimate inside a product name yet act as an operator prefix inside a BSON object. A character cannot be judged in isolation from where it appears.

### 29.2. Multi-Layer Encoding/Decoding

URL percent-decoding, JSON escaping, Unicode normalization, and framework parsing can produce different representations of the same payload. A blacklist at one layer can be bypassed by another.

### 29.3. Operators Are Not Always `$`

CQL, Cypher, and SQL++ use different syntax, scripts have their own grammars, and dynamic field names require no special symbols at all. Blacklists focused on MongoDB's `$` miss everything else.

### 29.4. Rejecting Operator-Shaped Objects Properly

The right fix is **never accepting raw objects where only Strings or enums belong**, or parsing strictly into an explicit DSL grammar. Recursively scanning Maps for `$` is at best defense in depth, never a substitute for building a trusted AST.

## 30. Regexes, Sorts, Range Queries, and Expensive-Query Incidents

Sometimes NoSQL injection does not leak data—it causes **query-based denial of service**:

- Unbounded regexes over large fields.
- Huge `$or`/`$in` lists spiking planning and execution cost.
- Deep aggregation stages or `$lookup` chains.
- Full table Scans lacking partition keys.
- Deep offset pagination or unindexed sorts.
- Huge `limit` values causing response and GC pressure.

### 30.1. Defend With Complexity Limits

Cap max depth, max terms, max selected fields, max page size, permitted filter combinations, and query timeouts per use case.

### 30.2. Defend With Query Plans and Indices

Even injection-safe query syntax can scan too much data. Track read units, docs scanned vs. returned, RU/RCU, execution duration, and per-tenant quotas.

### 30.3. Rate Limits and Concurrency

Bound concurrent expensive queries so one user cannot exhaust connection pools or shard bandwidth.

### 30.4. Never Return Detailed Internal Errors

Errors exposing stack traces, query plans, index names, or raw database responses leak internals. Return stable error codes externally while logging details securely internally.

### 30.5. Monitor Resource Abuse

Track schema validation failures, timeouts per query shape, and high-cost queries—without logging full payloads containing credentials or PII outside policy.

## 31. Multi-Layer Authorization: Limiting Damage When Queries Go Wrong

### 31.1. HTTP/API Layer

Authenticate principals, authorize endpoints, check tenant/owner, validate schemas, and enforce rate limits.

### 31.2. Application Service Layer

Construct query ASTs from trusted code, deny fields/operations by default, and bind `tenantId = principalTenant`.

### 31.3. Database Layer

Grant application accounts only required read/write access on designated collections, tables, and indices—never superuser/admin for public APIs.

### 31.4. Network Layer

Keep databases off the public Internet; enforce TLS, authenticated connections, network restrictions, and secret rotation.

### 31.5. Response Layer

Map to response DTOs, strip private fields, and enforce field-level authorization. Even a correctly filtered record leaks data if sensitive properties sneak into the response.

## 32. Multi-Tenant Security: Logic Bugs Persist Even With Value Binding

Suppose an API runs a prepared query with a client-supplied tenant:

~~~text
SELECT * FROM orders
WHERE tenantId = @tenant
~~~

`@tenant` is safely parameterized, yet **if the client chooses its value**, users can request another tenant's data. That is an authorization flaw rather than syntax injection.

### 32.1. From Principal to Repository

Derive tenant and role from the verified identity on the server and pass them to repositories; accept a client tenant selector **only** when the principal is authorized for that set of tenants.

### 32.2. Permissions per Record and Operation

Reading an Order and updating an Order require separate permissions. Filtering by `Filter.eq("tenantId", tenant)` does not authorize editing `billingStatus`.

### 32.3. Shared Collections vs. Per-Tenant Collections

In shared collections, every query requires tenant/owner constraints. In per-tenant collections, map collection names through trusted server configuration rather than interpolating raw user `tenantId` into database identifiers.

### 32.4. Overly Broad Service Accounts

One injection can expose every tenant if the app's DB credentials hold cluster-wide rights. Least privilege, row/partition controls where supported, and tenant-isolation architecture shrink blast radius.

### 32.5. Test Unauthorized-but-Valid Values

A valid UUID belonging to another tenant must be rejected. Testing only `$ne` payloads misses IDOR/BOLA and authorization scope flaws.

## 33. Securing Write Commands and Bulk Operations

Endpoints backed by `bulkUpdate`, `deleteMany`, `findAndModify`, or `upsert` carry high impact if predicates or fields come from clients.

### 33.1. Avoid Raw `deleteMany(filterJson)` From APIs

Clients can send overly broad filters. Public delete endpoints should accept a validated ID, bind server-derived tenant/owner filters, and check authorization.

### 33.2. `upsert` Can Create Unintended Records

Building upsert filters/updates from raw input can insert documents with forbidden fields. Use canonical keys, server-owned defaults, validated patches, and unique constraints.

### 33.3. Bound Bulk Inputs

Cap batch sizes, item counts, total bytes, transaction scopes, and retry semantics. A JSON array with millions of items creates a resource outage even without injection operators.

### 33.4. Audit Immutable Business Actions

For privilege, quota, or payment mutations, record events/receipts/`commandId`s in an authoritative store rather than relying solely on request-handler logs.

### 33.5. Unknown Commits After Timeouts

A committed delete or update may lose its ACK. Blind retries can cause duplicate effects; use stable `commandId`s, version guards, or idempotent operations per contract.

## 34. Validation and Query Builders in Spring Controllers

Conceptual Spring MVC example:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/products")
public class ProductController {
    private final ProductApplicationService service;

    public ProductController(ProductApplicationService service) {
        this.service = service;
    }

    @PostMapping("/search")
    public ResponseEntity<?> search(
            @RequestBody ProductSearchRequest input) {
        // Resolve trusted tenant from authenticated principal
        // inside service/security adapter, not from request body.
        return ResponseEntity.ok(service.search(input));
    }
}
~~~

`ProductApplicationService` is a project-defined component. This example illustrates only the boundary; real services require authentication, `@Valid`/validation, error mapping, request-size limits, and permission checks.

### 34.1. Application Services Own Business Semantics

Controllers must never hand `input` straight to `MongoCollection.find(Document.parse(...))`. Services/repositories compile DTOs into fixed query ASTs.

### 34.2. Never Assume `@RequestBody` Auto-Validates

Spring deserializes JSON, yet validation annotations and type/range rules must be enabled and enforced. A DTO record does not validate string lengths or numeric bounds by itself.

### 34.3. Global Exception Mapping

Type mismatches or unsupported filters should return 400/422 per API contract—never 500 with stack traces, and never falling back to raw queries.

### 34.4. Test From Controller to Repository Boundary

Prove malicious objects are rejected **before** hitting the driver, and verify emitted queries always contain the trusted tenant predicate.

## 35. When Does a Custom Filter DSL Make Sense?

Sometimes products legitimately need advanced search:

~~~json
{
  "and": [
    {"field": "status", "op": "eq", "value": "ACTIVE"},
    {"field": "priceMinor", "op": "gte", "value": 1000}
  ]
}
~~~

This is not raw MongoDB BSON. It is a **domain filter DSL** where the server validates schema, depth, and field/operator permissions.

### 35.1. DSL Schema

`field` comes from enum `STATUS`, `PRICE`; `op` comes from enum `EQ`, `GTE` allowed per field; `value` has matching type. Never permit arbitrary `$where` or nested vendor ASTs.

### 35.2. Controlled Compilation

The server compiles `(field=PRICE, op=GTE, value=1000)` into `Filters.gte("priceMinor", 1000L)` instead of building raw query strings.

### 35.3. Always Wrap Tenant Predicates Outside

Even if the DSL supports `OR`, wrap the tenant filter via outer `AND`:

~~~text
SERVER_SCOPE AND (VALIDATED_USER_DSL)
~~~

Never allow user DSLs to choose or negate security predicates.

### 35.4. Complexity and Budgets

For example, cap depth ≤ 3, terms ≤ 20, list values ≤ 50, limit ≤ 100 in one sample policy; set real thresholds from workload measurements rather than universal constants.

### 35.5. Versioning

Saved filter DSLs need `schemaVersion` for safe migration when business fields evolve; never persist uncontracted raw Mongo pipelines.

## 36. Validation by Field and Role

| Field / Request | Type / Bounds | Authorization |
|---|---|---|
| `status` | Enum `ACTIVE/ARCHIVED` | Public search within tenant |
| `minPriceMinor` | Integer ≥ 0 | Read filter |
| `sortBy` | Enum `CREATED/PRICE` | Search |
| `limit` | 1..100 | Read pagination |
| `displayName` | Length-bounded String | User editing own profile |
| `role` | Excluded from public patch | Admin-controlled workflow |
| `tenantId` | Trusted principal context | Never from request body |
| `balance` | Excluded from public patch | Ledger authority |
| `version` | Validated client expected condition | Source CAS decides |
| `filterDsl` | Typed and bounded grammar | Only roles granted the feature |

### 36.1. Authorization and Validation Are Distinct

`"ADMIN"` is a valid role string, yet normal users must not assign it to themselves. Enum checks never replace security authorization.

### 36.2. Type Coercion

Avoid implicitly converting objects or arrays into strings "for convenience." When an endpoint expects a scalar, reject nested structures.

### 36.3. Unicode / Canonicalization

Normalize consistently per business rules, especially for usernames, keys, and paths. Never treat normalization as an excuse to skip prepared parameters.

### 36.4. Numeric Overflow

`gt/lt` values, pagination offsets, and prices can overflow if parsed loosely; use bounded numeric types and validate before hitting the database.

## 37. Case Study 1: Account Lookup Using Raw JSON

An API accepts:

~~~json
{
  "email": "alice@example.test"
}
~~~

The backend uses `Map<String,Object>` and passes `email` straight into a Mongo predicate.

### 37.1. Symptoms

Requests occasionally parse into `Map`s instead of strings; the query matcher returns multiple accounts when the service expected one exact email.

### 37.2. Root Cause

No type boundary existed, letting raw objects carrying operators enter the query engine.

### 37.3. Fix

Strict DTO `email: String`, type/length validation, fixed `Filters.eq("emailNormalized", email)`, tenant/authorization checks, and password-hash verification on login flows.

### 37.4. Test

Valid string input matches one exact account; object/array inputs return 4xx; invalid credentials never return an account.

### 37.5. Never Conclude With "Strip `$`"

Maintain the data-vs.-expression boundary and server-side query builders; blacklisting one character is incomplete and breaks legitimate values.

## 38. Case Study 2: Report API With Free-Form Filter JSON

An app lets users save `filterJson` for dashboards querying MongoDB, then runs a scheduled job under a service account with read access across many collections.

### 38.1. Risk

Saved JSON can invoke operators, cross-collection joins, or filters exceeding the user's rights; the scheduled job runs later under higher privileges—a **second-order injection** vector.

### 38.2. Investigation

Trace filter provenance, validation at save and run time, effective principals/tenants, query shapes, and exported report contents.

### 38.3. Fix

Versioned allowlisted DSL, re-validation at execution time, execute-as-user/tenant-scoped execution, narrow read-only DB principals, complexity caps, and auditing.

### 38.4. Do Not Fix Only the Input Endpoint

If historical rows already store raw filters, migrate or quarantine them; otherwise schedulers will keep executing legacy payloads.

### 38.5. Measure Impact

Audit data access by tenant, exported records, query costs, and duration—without logging raw private report payloads.

## 39. Case Study 3: Dynamic Sort Fields and Cross-Tenant Deletes

A public API lets clients pick `sortBy` freely and call `deleteMany` with UI-sent filters. These represent two separate dangerous boundaries.

### 39.1. Risky Sorts Hit Performance and Metadata

Picking unindexed fields triggers memory-heavy sorts. Allowing arbitrary projections leaks internal metadata.

### 39.2. Risky Deletes Hit Scope

A flawed or overly broad client filter can wipe mass records if DB credentials allow it. Calling the database "NoSQL" does not make deletes gentler.

### 39.3. Fix

Map `sortBy` enums to 2–3 indexed paths; make delete endpoints take explicit entity IDs paired with trusted tenant/owner/version predicates, authorization, and auditing.

### 39.4. When Bulk Deletes Are Needed

Build a separate workflow with previews, bounded selections, approvals where required, `commandId`s, dry-run reports, and durable audits—never expose unrestricted raw filters.

## 40. Case Study 4: Broken Tenant Isolation via a Faulty OR

A service constructs tenant conditions as:

~~~text
tenantIsCurrentUser OR (clientFilter)
~~~

instead of:

~~~text
tenantIsCurrentUser AND (validatedClientFilter)
~~~

### 40.1. A Logic Bug Even With Full Parameterization

An `OR` written by server code leaks another tenant's records without needing `$ne` or escaping bypasses.

### 40.2. Defensive Technique

Provide repository methods that always enforce security scope and accept specific domain fields, rather than accepting raw ASTs that let callers alter security predicates.

### 40.3. Cross-Tenant Tests

Seed Products with identical `status=ACTIVE` across Tenants A and B; queries as Principal A must never return B. Test ORs, empty filters, and spoofed client flags.

### 40.4. Least Privilege

Shrink blast radius wherever DB roles or partitions can isolate data, while keeping application authorization airtight.

## 41. Automated Testing Against NoSQL Injection

Build an **isolated** test dataset without real accounts:

~~~text
tenant-A: alice@example.test (ACTIVE)
tenant-A: bob@example.test   (ARCHIVED)
tenant-B: carol@example.test (ACTIVE)
~~~

Test matrix:

| Scenario | Expectation |
|---|---|
| Valid email string | Exact equality match inside tenant |
| Email as JSON object | 400/422 before hitting DB |
| Email as array/number/null | Rejected |
| Status object containing `$ne` | Rejected, never treated as operator |
| `sortBy` outside allowlist | Rejected |
| Update containing `role` outside DTO | Rejected, source unchanged |
| Spoofed `tenantId` in JSON | Never alters authenticated tenant scope |
| Duplicate URL query params | Handled per explicit contract |
| Raw filter/pipeline submitted | Rejected by endpoint |
| Huge limit / deeply nested filter | Bounded, never triggers heavy query |
| Valid query for another tenant | Returns zero cross-tenant data |
| Source timeout | Never turns into "not found" or skips authz |

### 41.1. Test at the Right Boundary

Unit-testing DTO validation is necessary but insufficient. Integration tests must prove repositories, brokers, and databases **never receive** raw operators from untrusted input.

### 41.2. Test Both Authentication and Authorization

Blocking filter-object injection does not prove users cannot access another tenant's ID. Test owner, tenant, role, and field projections too.

### 41.3. Test Both Reads and Writes

Delete, update, bulk, and upsert paths often carry higher severity than read-only search. Verify audits, versions, and protected fields remain intact.

### 41.4. Test Resource Limits

Advanced search DSLs need tests for depth, term counts, page sizes, and expensive-query caps—not just syntax checks.

### 41.5. Test When Schemas Evolve

When adding fields like `billingStatus` or `isAdmin`, ensure public DTOs and allowlists do not automatically expose search or update access to the new fields.

## 42. JUnit Example: Rejecting Objects Instead of Querying

Test illustrating strict Jackson DTO binding:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

final class ProductSearchDeserializationTest {
    private final ObjectMapper mapper = new ObjectMapper()
        .configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES,
            true
        );

    @Test
    void rejectsOperatorObjectForStatusEnum() {
        String json = """
            {
              "status": {"$ne": "ARCHIVED"},
              "limit": 10
            }
            """;

        assertThrows(
            com.fasterxml.jackson.core.JsonProcessingException.class,
            () -> mapper.readValue(
                json, ProductSearchRequest.class
            )
        );
    }

    @Test
    void acceptsTypedStatus() throws Exception {
        String json = """
            {
              "status": "ACTIVE",
              "limit": 10
            }
            """;

        ProductSearchRequest req = mapper.readValue(
            json, ProductSearchRequest.class
        );
        assertEquals(ProductStatus.ACTIVE, req.status());
    }
}
~~~

### 42.1. What This Tests

It proves JSON objects cannot pass as enum values. This tests the **typing boundary**, not database authorization or filter assembly.

### 42.2. Integration Tests Must Inspect Emitted Queries

Send a request as Tenant A, assert the actual filter binds `tenantId=A`, contains zero raw `$or/$ne` from the request, and returns zero Tenant B records—using an isolated container or staging database.

### 42.3. Test Beyond Known Payloads

Property-based/fuzz testing across mixed types, nested objects, duplicate keys, and Unicode uncovers parser and canonicalization mismatches.

### 42.4. Never Aim Fuzzers at Live Production Traffic

Run automated security tests in authorized environments with synthetic data to avoid real side effects and query cost spikes.

## 43. Logging, Monitoring, and Incident Response

### 43.1. Signals to Watch

- Spikes in 400 errors from objects/arrays arriving in expected String fields.
- Inputs containing non-allowlisted fields or deeply nested filters.
- Anomalous jumps in query cost or scanned document counts.
- Bulk updates/deletes from inappropriate public roles.
- Cross-tenant access attempts, 403/404 spikes, and API rate bursts.
- Database users holding broader rights than app needs.

### 43.2. Structured Logs

Record `requestId`, controlled principal ID, endpoint, validation category, auth outcome, query shape ID, duration, and cost. Never log passwords, tokens, full JSON bodies, or sensitive raw documents.

### 43.3. Query Shape Identifiers

Instead of logging raw queries with PII, log query template IDs (`product_search_v2`) and predicate categories. When raw queries must be inspected for forensics, gate behind strict privileges and redaction.

### 43.4. Suspected Exploitation Response

Rate-limit or disable the affected endpoint/feature, preserve evidence per policy, rotate credentials if warranted, audit accessed/modified data, tighten DB permissions, and fix the boundary. Never delete logs valuable for investigation.

### 43.5. Clean Up Stored Payloads Too

If saved filters or jobs exist, quarantine or migrate them. Patching only the controller while ignoring schedulers leaves second-order injection open.

## 44. Code Review Methodology for NoSQL Injection

Trace **source → transform → sink** flows:

~~~text
SOURCE:
    HTTP body / query params / headers / saved JSON / queue
    |
    v
TRANSFORM:
    Map<String,Object>, JsonNode, Document.parse,
    string interpolation, dynamic field name,
    generic query/update DTO
    |
    v
SINK:
    collection.find/update/delete/aggregate,
    CQL/SQL++/Cypher string, DynamoDB expressions,
    search JSON DSL, Redis script/eval
~~~

### 44.1. Questions for Reviewers

At every sink, which parts are controlled by the server and which arrive from clients? Can any input reach an **operator, identifier, expression, statement, or script** slot?

### 44.2. Red Flags in Java Code

Look closely at `Document.parse(request...)`, `new Document(requestMap)`, `updateOne(filter, rawUpdate)`, `String.format(query, input)`, dynamic `.and(field)`, `.sort(userField)`, and hand-built JSON query strings.

### 44.3. Do Not Condemn Every Raw String

A URL or product title containing `$` is not a vulnerability if bound strictly as a literal value. Reviews must trace actual dataflow, not just grep for characters.

### 44.4. Review Dependencies and Versions

Drivers, ODMs, query binders, and database features evolve; track security advisories, supported versions, and configs. Never assume a framework protects all escape hatches automatically.

### 44.5. Negative Security Tests

Every filter/update endpoint needs tests for invalid types, unknown fields, cross-tenant probes, forbidden paths, and resource bounds.

## 45. Safe NoSQL API Design Checklist

1. **Never accept raw DB queries** from public users unless behind a purpose-built sandboxed query language.
2. **Never concatenate string input** into CQL, SQL++, Cypher, Cosmos SQL, or script source.
3. **Use prepared/bound parameters** for values in string-based query languages.
4. **Use typed SDK query builders** for filter and update structures.
5. **Never pass raw JSON/Map/JsonNode** directly as MongoDB filters or update documents.
6. **Define strictly typed DTOs** for string, enum, numeric, and filter fields.
7. **Reject invalid types**, especially objects or arrays in scalar fields.
8. **Enforce an unknown-fields policy** without falling back to raw JSON.
9. **Select operators server-side**, never from client-sent `$...` keys.
10. **Allowlist field names and paths**, including sorts, projections, and updates.
11. **Derive tenant/owner filters from the verified principal**, never from client-supplied tenants.
12. **Enforce object-, field-, and operation-level authorization**, not just route checks.
13. **Never query logins with plaintext passwords**; verify against dedicated password hashes.
14. **Return only response DTOs** holding permitted fields.
15. **Cap query complexity**, depth, terms, page sizes, result bytes, and timeouts.
16. **Validate numeric ranges** to prevent unbounded scans or overflows.
17. **Restrict expensive regexes, scripts, and aggregations** per use case.
18. **Keep DB principals least-privileged**, never admin for public APIs.
19. **Enforce network controls, TLS, and credential lifecycle** per security policy.
20. **Audit ORM/ODM raw-query escape hatches**.
21. **Review update, delete, and bulk paths** separately from reads.
22. **Protect idempotency and CAS** on business writes.
23. **Test multi-tenancy**, including valid IDs belonging to other tenants.
24. **Test injection-shaped typed inputs** and assert rejection before reaching the DB.
25. **Monitor query shapes/costs and validation failures** without logging secrets.
26. **Audit saved filters and scheduled jobs** against second-order injection.
27. **Track SDK and DB versions** when using query or scripting features.
28. **Maintain an exploitation response runbook** and proper audit trails.

### 45.1. Sample Review Contract for a Search Endpoint

~~~yaml
endpoint: POST /api/products/search

authentication:
  required: true
  tenantSource: "verified principal / authorized tenancy"

requestSchema:
  status: "enum ACTIVE|ARCHIVED"
  minPriceMinor: "integer 0..10000000000"
  maxPriceMinor: "integer 0..10000000000"
  sortBy: "enum CREATED|PRICE"
  limit: "integer 1..100"
  unknownFields: "reject"
  rawFilterJsonAccepted: false

queryConstruction:
  trustedPredicate: "tenantId = principal.tenantId"
  allowedOperators: ["eq", "gte", "lte"]
  allowedSortFields: ["createdAt", "priceMinor"]
  typedDriverBuilder: true
  maxExecutionTime: "<measured policy>"

authorization:
  objectScope: "current tenant"
  responseProjection: "public product fields only"
  databaseRole: "read-only required collection(s)"

testing:
  rejectsObjectInScalarField: required
  rejectsUnknownOperators: required
  rejectsForbiddenFieldNames: required
  preservesTenantIsolation: required
  limitsQueryCost: required
~~~

This template is a design contract, not a self-enforcing security config file. Implement and verify every placeholder within your concrete stack.

## 46. Hands-On Exercises

### Exercise 1 — Identifying the Boundary

Explain the difference between `status = "ACTIVE"` as a literal value and `{"status":{"$ne":"ARCHIVED"}}` as a MongoDB predicate. At which step does the risk arise?

### Exercise 2 — CQL Strings

A DAO concatenates user `email` into a CQL string. Rewrite it using `PreparedStatement` and bound values, and explain why parameterization does not cover table or column names.

### Exercise 3 — Raw JSON Filters

An API receives `{filterJson:"..."}`, calls `Document.parse()`, and passes it to `collection.find`. Design a typed DTO and filter builder replacement.

### Exercise 4 — Scalar Types

`email` is expected as a String, yet a client sends an object or array. Specify the HTTP response policy and write a test ensuring the database is never queried.

### Exercise 5 — Operator Allowlists

Design a DSL supporting only `status eq`, `price gte/lte`, and at most three AND conditions. Why must you reject arbitrary MongoDB operators?

### Exercise 6 — Login Flows

An endpoint queries `{username: rawBody.username, password: rawBody.password}`. List at least four flaws and design an appropriate authentication flow.

### Exercise 7 — Tenant Bypass

A predicate uses `tenant==A OR status==ACTIVE`. Show how it can return Tenant B's Products and rewrite it as a server-enforced AND wrapping validated client filters.

### Exercise 8 — Trusted Context

A client sends tenantId `T2` while their token covers only `T1`. Even with sound parameterization, what must happen? How do you test for BOLA/IDOR?

### Exercise 9 — Update Operators

An API changing `displayName` accepts raw update JSON. Design a patch DTO and allowlisted `Updates.set` protecting `role`.

### Exercise 10 — Dynamic Fields

An app calls `Updates.set(request.field, request.value)`. Why is a typed SDK builder insufficient? Write an enum mapping field names to DB paths.

### Exercise 11 — Sort Fields

Clients supply raw `sortBy`. Build an allowlist for `CREATED`/`PRICE`, add bounded limits, and define an indexed access plan.

### Exercise 12 — Projections

An API lets users pick arbitrary response fields. Design a response DTO that never exposes `passwordHash`, `resetToken`, or `internalNotes`.

### Exercise 13 — Nested URL Parameters

A framework can parse `status[$ne]=X` into an object. Specify what schema validation rejects it and why behavior depends on parser configuration.

### Exercise 14 — Duplicate Query Parameters

A request includes two `status` parameters. Define a single-value contract, first/last/list handling, and how to avoid parser differentials.

### Exercise 15 — Regexes

A text search accepts a 1,000-character raw regex. Propose literal matching/escaping, max length, query timeouts, and search-index alternatives.

### Exercise 16 — Aggregations

An analytics endpoint accepts raw user pipelines. Design a dimensions/measures DSL capping stages, memory, concurrency, and collections.

### Exercise 17 — `$where` and Scripts

Explain why users must never submit script source to the database; propose typed expression operators or a constrained sandbox.

### Exercise 18 — Jackson

Create `ProductSearchRequest` with an enum `status` and `limit`, configure Jackson to reject unknown fields, and write a test verifying an object inside `status` fails deserialization.

### Exercise 19 — Spring Data

Write a `MongoTemplate` `Query` with fixed tenant equality, enum status, and sort allowlist. What non-injection risks still remain?

### Exercise 20 — DynamoDB

Use `ExpressionAttributeValues` for a tenant key; explain why dynamic attribute names still require allowlists and why `Scan` + `FilterExpression` can be expensive.

### Exercise 21 — Cosmos DB

Write a `SqlQuerySpec` with `@tenant` and `@status`, distinguishing value parameters from dynamic `c.field` identifiers.

### Exercise 22 — Couchbase SQL++

A SQL++ query concatenates `status` directly; convert it to named parameters while keeping bucket, scope, and collection names server-owned.

### Exercise 23 — Neo4j Cypher

Write Cypher using `$tenantId` and `$orderId`; explain why dynamic relationship types and path lengths must still be bounded.

### Exercise 24 — Elasticsearch DSL

An endpoint accepts raw query JSON with arbitrary scripts and wildcards. Design a safer search DTO and query cost budget.

### Exercise 25 — Redis Lua

An app concatenates user text into a Lua script. Why is that dangerous? Contrast fixed scripts using `KEYS`/`ARGV` with key-namespace access control.

### Exercise 26 — Second-Order Injection

Users save filter JSON that a scheduler executes a week later under an admin DB role. Identify the trust boundary and design a migration/quarantine plan for saved filters.

### Exercise 27 — Query DoS

A valid filter returns millions of rows, spiking p99 and CPU. Define complexity, rate, page-size, and timeout guardrails.

### Exercise 28 — AuthZ vs. Injection

An API uses parameterized queries yet accepts another tenant's `tenantId` from the client. Is this injection or an authorization failure? Which defensive layers are required?

### Exercise 29 — Bulk Deletes

A public API accepts raw filters for `deleteMany`. Design delete-by-ID with tenant scope, auditing, version guards, and a separate gated bulk-delete workflow if needed.

### Exercise 30 — Negative Tests

Build a test matrix covering valid strings, `$ne` objects, nested `$or`, arrays, nulls, unknown fields, unauthorized tenants, and oversized limits; state expected outcomes.

### Exercise 31 — Incident Response

Logs reveal spikes in object-in-string validation errors, rising query cost, and cross-tenant read attempts. Draft a containment, audit, and remediation plan without logging secrets.

### Exercise 32 — Threat Modeling

Diagram controller → DTO → service → repository → DB; mark trust boundaries and controls over operators, fields, and values at each step.

### Exercise 33 — Code Review

Given five snippets: `Filters.eq` with a String; `Document.parse(rawBody)`; `String.format(CQL, input)`; `Updates.set(rawField, val)`; `SqlQuerySpec` with bound parameters. Rank their risk and state conditions required to prove safety.

### Exercise 34 — Multi-Tenant Integration Test

Seed two tenants with matching `productId`/`status`, run search/lookup as Principal T1, and assert T2 records are never returned even when inputs ask for another tenant.

### Exercise 35 — End-to-End Design

Design `POST /products/search` and `PATCH /products/{id}` in Java/MongoDB: DTOs, validation, server-owned ASTs, tenant/field authz, cost caps, concurrency controls, JUnit tests, and PII-free metrics.

---

**Conclusion:** **NoSQL injection** arises whenever untrusted data gets promoted into **query syntax or update commands**: concatenating CQL/SQL++/Cypher strings, passing raw JSON/Maps as BSON filters, or letting clients pick `$` operators, field paths, aggregation stages, or scripts. Parsing valid JSON, using an ORM/ODM, or banning a handful of special characters **is not enough**. In Java, **define strictly typed DTOs, validate enums/ranges/sizes, build queries via trusted SDK builders or prepared parameters, allowlist every customizable field and operator**, bind tenant/owner scopes from verified principals, and run least-privilege database credentials. Pair these with query cost caps, negative tests for invalid types and cross-tenant probes, auditing/monitoring, and saved-filter governance. The goal is keeping the **data–query structure–access control** boundary unmistakable across every read, write, and background path.
