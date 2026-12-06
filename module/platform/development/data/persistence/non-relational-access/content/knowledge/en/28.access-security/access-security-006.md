# Parameterizing Queries and Preventing Input Data from Becoming Unintended Operators

## 1. Context: NoSQL Injection Is More Than Single Quotes in SQL

In the **Access Security** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications interact with document, key-value, wide-column, and graph stores such as MongoDB, Redis, Cassandra, and Neo4j. Beyond index correctness, consistency, transactions, scaling, and error handling, maintaining the **boundary between user-supplied data and command structure sent to the datastore** is a non-negotiable security invariant.

For instance, an API searching for users by email address might intend:

```text
GET /api/users?email=alice@example.org
    -> Search tenant t-7 for document whose email exactly equals value
    -> Return only authorized fields
```

However, if Java takes raw JSON from the HTTP request and treats it as part of a MongoDB filter, the object:

```json
{
  "email": { "$ne": null }
}
```

can be interpreted as **email is not null** instead of a literal email string. Likewise, input concatenated into Cypher can alter `MATCH/WHERE` patterns, and input concatenated into CQL can turn data into syntax. Redis lacks a general SQL-style query language, yet applications can still execute unintended commands when choosing commands, keys, or scripts from untrusted input.

**The goal of parameterization** is not "stripping bad characters," but ensuring **input is always treated as data in a permitted value position, never allowed to alter operators, filter logic, table/collection names, graph labels, statements, scripts, or access scopes**.

### 1.1. Running Scenario

An order management system uses:

- **MongoDB**: authoritative source for `Order` and `Customer`.
- **Redis**: cache/order receipts and rate-limit state.
- **Cassandra**: events/audits keyed by partition key.
- **Neo4j**: relationships among customers, orders, and products.

A valid request wants to read order `o-42` belonging to tenant `t-7`. Java must guarantee:

1. `tenantId` comes from an authenticated principal or trusted binding.
2. `orderId` is treated as a **value**, never interpreted as a query operator.
3. Executed queries preserve tenant predicates and authorization even when users pass special characters, objects, or arrays.
4. Callers cannot arbitrarily select collections/tables, CQL statements, Cypher labels, Redis commands, or scripts.
5. Results return only fields the caller is permitted to read; parameterization **does not perform authorization on its own**.

### 1.2. Learning Objectives

After this lesson, the learner will be able to:

1. Explain **NoSQL injection, operator injection, query-structure injection, and command/script injection**, distinguishing them from valid queries containing special characters.
2. Separate **trusted query structure** from **bound input values** across Java drivers.
3. Use **MongoDB typed BSON/`Filters`/Spring Data `Query`** properly without letting untrusted JSON become operators.
4. Use **Neo4j Cypher parameters** for property values and explain why dynamic labels, relationship types, or query fragments need allowlists/distinct templates.
5. Use **Cassandra `PreparedStatement`/`BoundStatement`** to pass CQL values while controlling tables/columns/ordering via preselected structures.
6. Use **Redis typed commands**, key namespaces, fixed Lua scripts separating `KEYS`/`ARGV`, and restricted access permissions.
7. Distinguish **validation, parameterization, authorization, least privilege, output minimization, and resource budgets**, without treating any single layer as a replacement for the rest.
8. Test malformed inputs, mixed JSON types, tenant escapes, RegEx/SpEL/JSONPath, dynamic sorts/filters, error handling, and logging.

### 1.3. Technical Scope

Examples use **Java 17+** and common APIs from the MongoDB Java Sync Driver, Spring Data MongoDB, Cassandra Java Driver 4.x, Neo4j Java Driver, and Lettuce/Spring Data Redis in compatible versions. Code samples are educational; exact namespaces/overloads may vary by library version. **There is no universal binding syntax across all NoSQL engines**: MongoDB typically builds a **typed BSON AST**, Cypher/CQL use **parameters**, and Redis uses **command arguments and keys/values**.

## 2. Mental Model: Data, Syntax, Permissions, and Resources

### 2.1. Separating Four Layers of Responsibility

```mermaid
flowchart TD
    A[HTTP/client input: untrusted] --> B[Parse strict DTO + validate value types]
    B --> C[Authorization: principal, tenant, resource policy]
    C --> D[Choose fixed query/command template]
    D --> E[Bind typed values into allowed positions]
    E --> F[Datastore with least-privilege credentials]
    F --> G[Limit result, redact output, audit decision]
```

| Layer | Protective Question | Does Not Replace |
|---|---|---|
| **Parse/validation** | Does this field match expected type and bounds? | Cannot prevent injection if strings are later concatenated into queries |
| **Parameterized/typed query** | Can input alter operators or syntax? | Does not determine which records a user may read |
| **Authorization** | Does the subject have permission for tenant/resource/action? | Does not make raw scripts/statements safe from injection |
| **Least privilege** | If the app is exploited, how far can credentials reach? | Does not fix business logic or API data leaks |
| **Resource limits** | Can a query exhaust CPU/heap or dump an entire collection? | Does not fix broken authorization or injection |
| **Output minimization** | Are returned fields and record counts bounded? | Does not make an unsafe query builder safe |

**No universal list of "forbidden characters" exists.** Emails with plus signs, names with apostrophes, paths with dots, or text containing `$` can all be valid data. When placed into **bound values or typed BSON values**, they never spontaneously become operators.

### 2.2. Source → Sink: Input Taint Flow

```text
Source (untrusted):
  query params, JSON body, headers, uploaded CSV,
  unverified decoded JWT claims, message broker payloads,
  user-controlled cache/DB values

Transform:
  parse, validate, canonicalize, domain authorization

Sensitive sinks:
  MongoDB query BSON/aggregation pipeline
  Neo4j Cypher query text
  Cassandra CQL statement text
  Redis command name/key/script
  Spring Data @Query, SpEL, dynamic sort/filter
```

A value read back from a database **does not automatically become trusted**. If a user previously saved `"$where"` in a profile field and an admin job later concatenates that value into a MongoDB query, it can trigger **second-order injection**.

### 2.3. The Boundary Between "Value" and "Operator"

A MongoDB filter requires the structure:

```json
{
  "tenantId": "t-7",
  "email": "alice@example.org"
}
```

Here `email` is the code-selected field name, and `"alice@example.org"` is the value. If the API allows `email` to hold **an object whose keys start with a dollar sign**, the query engine can interpret:

```json
{
  "tenantId": "t-7",
  "email": {"$ne": null}
}
```

The bug arises **when the application lets an untrusted object define filter structure**. The proper approach is a parser accepting only `String email` and code calling `Filters.eq("email", email)`; mismatched JSON objects must be rejected at the API boundary rather than passed through.

### 2.4. Structural Injection Happens Outside WHERE Clauses Too

Users may be permitted to pick **sort order** or **filter fields**. However, the following positions are typically **structural**, not values:

- MongoDB field paths, pipeline stage names, update operators.
- Cypher node labels, relationship types, property keys, clause names.
- CQL keyspace/table/column names, clause syntax, type identifiers.
- Redis command names, script source, key prefixes/namespaces.
- Aggregation expressions, dynamic regular expressions, JSONPath/SpEL expressions.

No engine promises that **bind parameters** can substitute for arbitrary identifiers or operators. When business logic requires choosing fields or operations, map **enums/allowlists to trusted templates**, and still bind values.

## 3. Threat Model: Who Controls What?

### 3.1. Common Entry Points in Java Systems

| Entry Point | Untrusted Data | Risk When Concatenated/Passed Through |
|---|---|---|
| `GET /users?filter=...` | Free-form filter JSON/string | Operator/structural injection |
| `POST /search` | Arbitrary JSON object | Manipulation of `$or/$regex/$where` or aggregation stages |
| Sort/filter query params | Field name, direction, nested path | Sorting on sensitive fields, regex scans, or filter bypass |
| `@Query` and SpEL | Dynamic expressions/context | Turning input into executable expressions/syntax |
| CSV imports/admin jobs | User-created stored data | Second-order injection |
| Saved dashboard queries | Stored filter definitions | Re-execution under elevated admin privileges |
| Broker events | Field names, tenant IDs, script selection | Cross-tenant updates/projection poisoning |
| Graph traversal APIs | Labels, edge types, depths, variable lengths | Cypher structure/DoS if string-concatenated |
| Redis cache APIs | Key names, prefixes, command options | Cross-tenant key overwrites, Redis Lua injection if scripts are dynamic |

### 3.2. Assets to Protect

- Confidentiality: other tenants' user/order lists, secrets, and sensitive metadata.
- Integrity: prices, balances, permissions, inventory, graph edges, caches, and audit logs.
- Availability: expensive regexes, full collection scans, unbounded graph traversals, CQL fan-outs, Redis `KEYS` in production.
- Auditability: logging source/operation/tenant and invalid-input alerts without storing secrets.

### 3.3. End-to-End Threat Scenario

```text
Caller is authorized to read Orders in tenant t-7.
Caller sends a JSON filter object instead of an orderId String.
Application uses the JSON filter as the query document and merges tenant
with an incorrect override order.
In MongoDB, the filter alters conditions or drops the tenant guard.
API connects via a service account authorized to read all tenants.
=> Cross-tenant data leak.
```

Even when injection is blocked, broken authorization still leaks data if queries omit tenant predicates by default. **Defense in depth**: strict request DTOs, fixed query templates, tenant from authenticated principals, allowed projections, least-privilege database roles, and cross-tenant tests.

### 3.4. Do Not Confuse "Escaping Input" with "Binding Parameters"

The string:

```text
O'Reilly + Keyboard ($Special)
```

is a valid product name. Attempting to defend by replacing `'` with `''`, stripping `$`, or escaping all brackets can **corrupt valid data** while missing other vectors (JSON objects, identifiers, operators, scripts). Separating typed values/ASTs or engine-appropriate bind markers is far more reliable.

## 4. MongoDB: Operator Injection via Uncontrolled JSON

### 4.1. MongoDB Queries Are BSON Structures

MongoDB defines conditions via BSON documents:

```json
{
  "tenantId": "t-7",
  "status": { "$in": ["PAID", "SHIPPED"] }
}
```

Where:

- `tenantId` and `status` are field names chosen by the application.
- `$in` is a **query operator** written by trusted code.
- `["PAID","SHIPPED"]` is a value list governed by policy/validated inputs.

An HTTP request can deliberately send `{"$ne":null}` instead of a String if the API binds into an arbitrary `Map<String,Object>`. When that object enters a filter position where MongoDB parses operators, **the query's meaning changes**.

### 4.2. Anti-Pattern: Treating Request Bodies as BSON Filters

```java
// ANTI-PATTERN: never do this.
@PostMapping("/unsafe-users/search")
public List<Document> unsafeSearch(
        @RequestBody Map<String, Object> rawFilter) {

    Document filter = new Document(rawFilter);
    return userCollection.find(filter).into(new ArrayList<>());
}
```

This hands the caller authority to supply any key/operator MongoDB understands. They can send filter objects instead of an email String, alter logic, trigger broad scans, or even pick operators/expressions outside the intended use case.

**The flaw is not `Document` or `Map` themselves:** they are useful when constructed by code from trusted values. The flaw is ***letting an untrusted data structure dictate the query structure***.

### 4.3. Anti-Pattern: Concatenating JSON Strings

```java
// ANTI-PATTERN: userEmail is untrusted data.
String queryJson = "{ \"email\": \"" + userEmail + "\" }";
Bson filter = Document.parse(queryJson);
```

Quotes, escape sequences, or JSON fragments in input break the assumption that the query represents a literal email. String concatenation also introduces Unicode/escaping bugs and makes auditing difficult. Never call `Document.parse` on a template containing user input; parse JSON only from **controlled, reviewed** query/config sources, never arbitrary requests.

### 4.4. Proper Approach: Typed DTOs and Filters Builders

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import org.bson.Document;
import org.bson.conversions.Bson;
import java.util.ArrayList;
import java.util.List;

final class CustomerLookup {
    private final MongoCollection<Document> customers;

    CustomerLookup(MongoCollection<Document> customers) {
        this.customers = customers;
    }

    List<Document> findByEmail(String tenantId, String email) {
        if (tenantId == null || tenantId.isBlank()
                || email == null || email.isBlank()
                || email.length() > 254) {
            throw new IllegalArgumentException("Invalid lookup input");
        }
        Bson filter = Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("emailNormalized", normalizeEmail(email)));

        return customers.find(filter)
            .projection(Projections.fields(
                Projections.include("customerId", "displayName"),
                Projections.excludeId()))
            .limit(1)
            .into(new ArrayList<>());
    }

    private String normalizeEmail(String email) {
        // Canonicalization policy defined by domain.
        return email.trim().toLowerCase(java.util.Locale.ROOT);
    }
}
```

`Filters.eq("emailNormalized", value)` builds an **equality condition** with an application-supplied value; strings containing `$`, quotes, or JSON-like syntax never become `$ne` or `$or` operators. `normalizeEmail` here illustrates business canonicalization; real applications must align email rules, Unicode handling, and uniqueness at write time rather than lowercasing every domain arbitrarily.

**Separate two input origins:** `tenantId` comes from authentication/authorization, not a caller-mutable body field; `email` is validated String search data.

### 4.5. Using `Filters.in` for Bounded Value Lists

```java
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;
import java.util.List;
import java.util.Set;

Set<String> allowed = Set.of(
    "CREATED", "PAID", "SHIPPED", "CANCELLED");

List<String> requestedStatuses = request.statuses();
if (requestedStatuses == null
        || requestedStatuses.isEmpty()
        || requestedStatuses.size() > 10
        || requestedStatuses.stream().anyMatch(
            s -> s == null || !allowed.contains(s))) {
    throw new IllegalArgumentException("Invalid status set");
}

Bson filter = Filters.and(
    Filters.eq("tenantId", authenticatedTenantId),
    Filters.in("status", requestedStatuses));
```

Here `$in` is an operator **explicitly chosen by code**; callers only pick from permitted values. Validating element count and empty lists prevents overly expensive queries or misconstrued "unfiltered" fallbacks.

### 4.6. A Literal BSON Object Differs from an Operator Object

In some data models, a field legitimately stores a BSON object, for example:

```json
{"preferences": {"theme": "dark", "fontSize": 14}}
```

You cannot claim "every JSON object is injection." An object can be **valid data**, provided code controls query structure, invokes proper APIs, and never treats the object as a **query operator** or fragment. To match object literals by equality, understand MongoDB's exact document-equality semantics, key ordering, and driver encoding. When storing user-sent objects as data, bind via proper serializers/DTOs—**never drop them at the top level as filter documents**.

### 4.7. Never Accept Raw MongoDB Operators from Public APIs

Usually you should **reject** requests like:

```json
{
  "collection": "orders",
  "filter": {
    "$or": [
      {"tenantId": "t-7"},
      {"status": {"$ne": "CANCELLED"}}
    ]
  }
}
```

rather than "appending a tenant condition" after parsing an arbitrary filter. A filter parser supporting `$or`, `$expr`, or nested fields is a **query-language implementation** requiring its own grammar bounds, tenant guards, resource caps, and authentication as a product. For typical business APIs, **fixed fields + fixed operators + typed values** is simpler and verifiable.

## 5. MongoDB with Spring Data: Criteria, Query, and Repositories

### 5.1. Spring Data Query Builder

```java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

final class OrderReadRepository {
    private final MongoTemplate mongoTemplate;

    OrderReadRepository(MongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    OrderDoc findOne(String authenticatedTenant,
                     String orderId) {
        Query query = new Query(
            Criteria.where("tenantId").is(authenticatedTenant)
                .and("orderId").is(orderId));
        query.fields()
            .include("orderId")
            .include("status")
            .include("totalMinor");
        return mongoTemplate.findOne(query, OrderDoc.class);
    }
}
```

`OrderDoc` is an application-defined domain class. Field names `tenantId`/`orderId` are hardcoded; `authenticatedTenant`/`orderId` are passed as values. Still validate `orderId` type/length/format and verify the principal is permitted to read that Order.

### 5.2. `@Query` with Value Placeholders

A repository method can declare:

```java
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.data.mongodb.repository.Query;
import java.util.Optional;

interface OrderRepository
        extends MongoRepository<OrderDoc, String> {

    @Query(
      value = "{ 'tenantId': ?0, 'orderId': ?1 }",
      fields = "{ 'orderId': 1, 'status': 1, 'totalMinor': 1 }")
    Optional<OrderDoc> findAuthorized(
        String tenantId, String orderId);
}
```

Spring Data MongoDB parameter binding in compatible APIs/versions **encodes parameters as values** so strings cannot become JSON operators. Never concatenate user input into strings passed to `@Query` or `BasicQuery`; those are **not equivalent** to binding.

### 5.3. SpEL in `@Query` Is a Different Boundary

Spring Data can support expression syntax and SpEL in certain annotation/query contexts. Expressions can evaluate code or query fragments, unlike simple value placeholders. If users control **expression sources**, templates, or raw query strings, that opens an injection surface even though the library binds regular parameters.

Rules:

1. Prefer `Criteria`/type-safe builders or `?0`, `?1` in fixed query templates.
2. Never feed input into **SpEL expression strings** for evaluation.
3. Never expose public APIs taking raw `@Query` fragments, JSONPath, or Mongo aggregation expressions.
4. If expressions are needed internally, let trusted code define fixed expressions and bind only **validated values** per contract.
5. Review Spring Data version behavior on framework upgrades; never assume all expressions escape identically.

### 5.4. Never Use `BasicQuery(rawJson)` from Request Bodies

```java
// ANTI-PATTERN
BasicQuery query = new BasicQuery(request.getRawJsonFilter());
return mongoTemplate.find(query, OrderDoc.class);
```

If the UI needs advanced filtering, define a **dedicated filter DSL schema**, such as:

```json
{
  "status": ["PAID", "SHIPPED"],
  "createdAfter": "2026-01-01T00:00:00Z",
  "sortBy": "CREATED_AT",
  "sortDirection": "DESC",
  "pageSize": 50
}
```

In Java, parse `sortBy` into an enum, check the status list and instant, and build `Criteria` from allowlisted fields; **never accept** a field named `"$expr"` or arbitrary pipeline stages.

### 5.5. Projections Are Supplemental Protection, Not Authorization

A query returning only `orderId/status` lowers the risk of leaking `paymentToken` or personal addresses if display bugs occur. However, if the tenant predicate is omitted or the principal lacks permission, even partial fields leak data. Enforce:

- Server-side identity-bound tenant filters.
- Resource-level authorization when Orders are private, not just tenant checks.
- Query projections excluding undisclosed fields.
- Response DTOs that never serialize whole secret-bearing entities.

### 5.6. Reactive MongoDB Requires the Same Guarantees

`ReactiveMongoTemplate` and reactive repositories do not grant "injection immunity" merely by being non-blocking. Even when returning `Mono`/`Flux`, filter ASTs/Query bindings must be safe and authorization must execute inside the **execution pipeline**. Never invoke `subscribe()` manually to check permissions on one path while running the query separately; compose authorization and querying cleanly within the same scope and business contract.

## 6. MongoDB: Dynamic Field Paths, Sorting, Projections, and Pagination

### 6.1. Field Names Are Not Values

The MongoDB Java Driver allows:

```java
Filters.eq(fieldName, value)
```

This encodes **value**, yet `fieldName` remains part of **query structure**. Letting users pick `fieldName` lets them target sensitive fields, nested paths, or unindexed fields causing slow scans. Just because a field name is not an SQL keyword does not make it harmless data.

Anti-pattern:

```java
// ANTI-PATTERN: caller picks an arbitrary field name directly.
String field = request.getParameter("field");
Bson filter = Filters.eq(field, request.getParameter("value"));
```

Even with properly bound values, the API **delegates field selection to the caller**. Map public enums to permitted internal fields instead.

### 6.2. Allowlisting with a Small Filter DSL

```java
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;

enum CustomerSearchField {
    CUSTOMER_ID, EMAIL, STATUS
}

static Bson customerPredicate(
        CustomerSearchField field,
        String value) {
    if (value == null || value.isBlank() || value.length() > 256) {
        throw new IllegalArgumentException("Invalid filter value");
    }
    return switch (field) {
        case CUSTOMER_ID -> Filters.eq("customerId", value);
        case EMAIL -> Filters.eq("emailNormalized", value);
        case STATUS -> {
            if (!java.util.Set.of(
                "ACTIVE", "SUSPENDED").contains(value)) {
                throw new IllegalArgumentException("Invalid status");
            }
            yield Filters.eq("status", value);
        }
    };
}
```

If a caller submits `"paymentToken"` or `"$where"` as the field, the enum parser must reject it instead of passing raw field strings. **Allowlists must be curated by domain owners**, never auto-generated from all fields in a Java entity or MongoDB document.

### 6.3. Sort Fields and Directions

```java
import com.mongodb.client.model.Sorts;
import org.bson.conversions.Bson;

enum SortKey { CREATED_AT, TOTAL_MINOR, ORDER_ID }
enum SortDir { ASC, DESC }

static Bson safeOrderSort(SortKey key, SortDir direction) {
    String field = switch (key) {
        case CREATED_AT -> "createdAt";
        case TOTAL_MINOR -> "totalMinor";
        case ORDER_ID -> "orderId";
    };
    return direction == SortDir.DESC
        ? Sorts.descending(field, "orderId")
        : Sorts.ascending(field, "orderId");
}
```

`orderId` acts as a tie-breaker to ensure deterministic sort ordering for queries/pagination. When `key=ORDER_ID`, this example repeats `orderId` twice in the sort definition; production code can deduplicate it, but **sort-key uniqueness** must never be dropped.

**Never** accept sort expressions like `"$natural"` or arbitrary field paths from clients, and never allow callers to customize `$project`/`$lookup` or sort whole collections on unindexed fields under strict API SLAs.

### 6.4. Limits, Skips, and Memory Budgets

```java
int limit = Math.min(Math.max(requestedLimit, 1), 100);
var cursor = collection.find(filter)
    .sort(safeOrderSort(key, direction))
    .limit(limit)
    .maxTime(2, java.util.concurrent.TimeUnit.SECONDS);
```

This snippet illustrates **resource protection**: limits and server-side max execution time. Never call `skip(1_000_000_000)` arbitrarily hoping indexes make it free; use keyset/cursor pagination where appropriate. In security-sensitive services, **reject** invalid limits rather than silently clamping `-500` or `0` to `1` and misleading the client about the contract; the clamp above merely demonstrates a hard cap.

A safely parameterized query can still cause **Denial of Service** if wildcards, regexes, high-cardinality sorts, or unbounded full collection scans are permitted.

### 6.5. Fixed Projections

Never pass raw `fields` from JSON requests into MongoDB `$project`. Fields like `passwordHash`, `ssn`, or `apiKey` must be excluded at query/response layers. If the UI selects visible columns, restrict choices to an enum like `NAME/STATUS/CREATED_AT` merged with a safe baseline projection.

In MongoDB, nested paths like `profile.address.city` carry structural meaning; do not write a naive regex "blocking dots" and assume everything is safe. **Business-field allowlists** work better because dots can represent either path syntax or literal characters inside a field key depending on context.

## 7. MongoDB: Regexes and Conditional Expressions Can Be Abused

### 7.1. Binding Patterns Still Grants Callers Regex Semantics

```java
Filters.regex("displayName", userInput)
```

is not a literal substring match. If `userInput` contains regex metacharacters, MongoDB evaluates them as a regular-expression language. Even though the Java builder separates fields/values from JSON structure, **users still control the regex language**. This can match far more than intended or trigger CPU-heavy queries.

Example of intent mismatch:

```text
Business requirement: name contains the exact string entered by the user.
Actual code: Filters.regex("displayName", userInput)
Result: pattern is interpreted as a regex, not literal text.
```

### 7.2. Escaping Regex Metacharacters for Literal Searches

```java
import com.mongodb.client.model.Filters;
import org.bson.conversions.Bson;
import java.util.regex.Pattern;

static Bson literalDisplayNamePrefix(String rawPrefix) {
    if (rawPrefix == null
            || rawPrefix.isBlank()
            || rawPrefix.codePointCount(0, rawPrefix.length()) > 64) {
        throw new IllegalArgumentException("Invalid prefix");
    }
    String literal = Pattern.quote(rawPrefix);
    return Filters.regex("displayName", "^" + literal);
}
```

`Pattern.quote` expresses the intent **not to treat input as regex** for supported syntax; test patterns against your actual datastore regex engine/driver/server because Java `Pattern` and database regex engines can differ. For `\Q...\E` quoting, verify exact MongoDB version/regex behavior. Never assume Java escaping is universally compatible across engines. If prefix matching is a core need, consider normalized/indexed prefix fields or dedicated search indexes.

### 7.3. Bound Input Does Not Make Regexes Immune to ReDoS

Even when callers cannot alter BSON structure, a deliberately complex regex can saturate CPU. To defend:

- Never expose endpoints accepting "arbitrary regexes" to regular users.
- Bound length, depth, predicate count, and pattern types.
- Prefer literal equality, indexed prefix searches, or quota-bounded full-text search engines.
- Enforce query timeouts/`maxTimeMS`, page limits, and rate limits.
- Test with production-like distributions, query plans/`explain`, and hot-path latencies.

**ReDoS and operator injection are distinct problems**: binding a regex prevents altering the query AST, not slow regex evaluation.

### 7.4. Never Put Input into JavaScript/`$where`

MongoDB offers powerful expression/operator semantics, and some versions/configs have or had server-side JavaScript mechanisms. A severe anti-pattern is building code from user input:

```java
// ANTI-PATTERN: userExpression concatenated into executable code/query.
String expression = "this.totalMinor > " + userExpression;
// Then sent to an expression/script execution mechanism.
```

Never build `$where`, server-side JS, aggregation `$function`, or script sources from input. Even when JS is restricted/disabled on current servers, never design applications around those surfaces for basic filtering.

### 7.5. Operator-Like Strings Can Still Be Legitimate Data

```text
User search: "$ne", "$or", ".*", "{ }", "O'Reilly"
```

These can be valid product names, questions, or search strings. If the API accepts a `String` and builds proper equality filters or literal searches, blocking those characters is unnecessary. Rules like **"strip all dollar signs"** are poor solutions that corrupt valid data while leaving structural vulnerabilities elsewhere.

## 8. MongoDB: Update Operators, Aggregations, and Second-Order Injection

### 8.1. Code Must Choose Update Operators

Anti-pattern:

```java
// ANTI-PATTERN: application treats caller's raw JSON as the update document.
Document update = Document.parse(request.rawMongoUpdateJson());
collection.updateOne(
    Filters.eq("orderId", orderId),
    update);
```

Letting callers pick `$set`, `$unset`, `$inc`, or replacement documents freely allows modifying out-of-contract fields (`tenantId`, `priceMinor`, `role`) or issuing non-idempotent updates. Omitting the tenant guard in the filter makes it worse.

A `PATCH /orders/{id}` API should accept **only the fields users are allowed to edit**, never a MongoDB operator document.

### 8.2. Typed Update Builders and Version Guards

```java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.conversions.Bson;

static UpdateResult renameOrder(
        MongoCollection<Document> orders,
        String tenantId,
        String orderId,
        long expectedRevision,
        String newReference) {
    if (expectedRevision < 0
            || newReference == null
            || newReference.isBlank()
            || newReference.length() > 100) {
        throw new IllegalArgumentException("Invalid update data");
    }

    Bson where = Filters.and(
        Filters.eq("tenantId", tenantId),
        Filters.eq("orderId", orderId),
        Filters.eq("revision", expectedRevision));

    Bson update = Updates.combine(
        Updates.set("reference", newReference),
        Updates.inc("revision", 1));

    return orders.updateOne(where, update);
}
```

`Updates.set` and `Updates.inc` are **operators chosen by trusted code**. The user supplies only literal `newReference`, never field names or operators. The revision check detects races/lost updates; handle `UpdateResult.getMatchedCount()==0` as not-found or revision conflict per domain rules. Never blindly retry version/price increments on unknown outcomes without receipts/idempotency.

### 8.3. Dynamic Update Paths Need Allowlists

Anti-pattern:

```java
// ANTI-PATTERN
Updates.set(request.getFieldName(), request.getValue())
```

Callers can pass `isAdmin`, `status`, `tenantId`, or unintended nested paths. Use an `EditableField` enum mapped to reviewed paths with per-field value-type checks. Never rely solely on blocking keys with `$` or dots, since many fields are **syntactically valid yet unauthorized**.

### 8.4. Aggregation Pipelines Are Executable Structures

MongoDB aggregations contain stages such as `$match`, `$project`, `$group`, `$sort`, `$lookup`, and—with sufficient privileges—write operations like `$merge` or `$out`. Accepting caller-defined raw pipelines lets them alter scopes, read other collections, exhaust resources, or mutate data.

Instead:

```java
import com.mongodb.client.model.Aggregates;
import com.mongodb.client.model.Accumulators;
import com.mongodb.client.model.Filters;
import java.util.List;

var pipeline = List.of(
    Aggregates.match(Filters.and(
        Filters.eq("tenantId", authenticatedTenant),
        Filters.eq("status", "PAID"))),
    Aggregates.group("$currency",
        Accumulators.sum("totalMinor", "$totalMinor")));

var result = orders.aggregate(pipeline)
    .maxTime(2, java.util.concurrent.TimeUnit.SECONDS);
```

`"$currency"` and `"$totalMinor"` here are **developer-chosen field references**, never taken from callers. If users may group by a selectable field, map from a restricted enum. Pipelines joining via `$lookup` must check target collection access rights, memory/CPU budgets, and output filtering.

### 8.5. Second-Order Injection from Saved Filters

An admin dashboard lets users save search criteria; the next day a batch job runs those saved filters under an elevated service account. Even though the new HTTP request holds no dangerous payload, **stored filters remain untrusted input**.

Mitigation:

1. Store filters **in a dedicated DTO DSL** containing values/enums, never raw MongoDB BSON operators.
2. When re-executing, parse/validate against the current schema and current runtime authorization.
3. Never give batch accounts higher privileges than needed for that user's data.
4. Version saved-filter schemas and maintain migrations.
5. Audit creator, runner, and data scope without logging full secrets.

Never treat data as trusted simply because it "already sits inside our MongoDB," skipping validation before turning it into query structure.

## 9. Neo4j: Cypher Injection and Parameters for Property Values

### 9.1. Cypher Is a Structured Query Language

Cypher supports `MATCH`, `WHERE`, `RETURN`, `CREATE`, `MERGE`, `SET`, `DELETE`, relationship patterns, and subqueries. If Java builds Cypher by concatenating caller-supplied values directly:

```java
// ANTI-PATTERN
String cypher = "MATCH (u:User) WHERE u.email = '"
    + userEmail + "' RETURN u";
session.run(cypher);
```

then `userEmail` is no longer constrained as a literal string; it can break syntax and alter query logic. The flaw worsens when users supply entire `WHERE` clauses or relationship patterns.

### 9.2. Neo4j Java Driver: Binding with Parameters

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;
import java.util.List;

record OrderBrief(String id, String status) {}

final class GraphOrderLookup {
    private final Driver driver;

    GraphOrderLookup(Driver driver) {
        this.driver = driver;
    }

    List<OrderBrief> findAuthorized(
            String authenticatedTenant, String orderId) {
        if (orderId == null || orderId.isBlank()
                || orderId.length() > 100) {
            throw new IllegalArgumentException("Invalid order id");
        }
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                Result result = tx.run("""
                    MATCH (o:Order)
                    WHERE o.tenantId = $tenantId
                      AND o.orderId = $orderId
                    RETURN o.orderId AS id, o.status AS status
                    LIMIT 1
                    """,
                    Values.parameters(
                        "tenantId", authenticatedTenant,
                        "orderId", orderId));
                return result.list(record ->
                    new OrderBrief(
                        record.get("id").asString(),
                        record.get("status").asString()));
            });
        }
    }
}
```

In this example:

- **The entire Cypher statement is a trusted template** defined by Java.
- `$tenantId` and `$orderId` are **parameter placeholders**.
- The driver sends values separately from query text; quotes or Cypher-like strings never become clauses.
- `Driver` should be an application-level singleton; `Session` is short-lived and closed after consuming results.

Database name `neo4j` here is a configuration example, never taken from requests. In multi-tenant architectures, database/graph scope may differ, yet **callers must never pick arbitrary databases**.

### 9.3. Cypher Parameters Also Help Query Plan Reuse

Parameterization is not only for security. When query text stays fixed and only values change, the engine can reuse query plans depending on version/config; concatenating each email into a distinct Cypher string churns the plan cache. Still, **plan cache hits are not the sole criterion**: indexes/constraints, cardinality, graph fan-out, and query profiles still govern latency.

### 9.4. Neo4j `MERGE` with Business Identity

A safe relationship writer:

```java
import org.neo4j.driver.Values;

session.executeWrite(tx -> {
    tx.run("""
        MATCH (u:User {tenantId: $tenantId, uid: $uid})
        MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
        MERGE (u)-[:PLACED]->(o)
        """, Values.parameters(
            "tenantId", authenticatedTenant,
            "uid", userId,
            "orderId", orderId)).consume();
    return null;
});
```

`:User`, `:Order`, and `:PLACED` are **static labels/types**. Values are properly bound, yet you still must:

1. Verify the principal has permission to create this relationship.
2. Enforce schema uniqueness constraints/indexes for business IDs.
3. Never assume `MERGE` prevents all races/duplicates across all topologies without constraints.
4. Never place external non-Neo4j side effects inside `session.executeWrite` callbacks that may re-run on transaction retries.

### 9.5. Parameterization Does Not Rescue a Cypher Query with Broken Authorization

```cypher
MATCH (o:Order {orderId: $orderId})
RETURN o
```

is parameterized, yet **lacks a tenant predicate**. It can still return another tenant's Order on colliding keys or guessed `orderId`s. Protect with business authorization, query filters, and role permissions—never use parameter binding as an excuse to skip permission checks.

## 10. Neo4j: Dynamic Labels, Relationship Types, and Query Fragments

### 10.1. Positions That Must Not Be Treated as Values

Inputs might request:

```text
nodeLabel = User | Product | Order
relationshipType = PLACED | BOUGHT | FOLLOWS
sortProperty = createdAt | totalMinor
traversalDepth = 1 | 2 | 3
```

These are **structural or query-control elements**, not simple property values. Cypher's ability to parameterize dynamic labels/types depends on syntax/version support; even where dynamic tokens are supported, the application must **authorize/allowlist** them. Never let the UI send arbitrary strings and concatenate:

```java
// ANTI-PATTERN
String cypher = "MATCH (n:" + userLabel + ") RETURN n";
```

### 10.2. Allowlisting into Reviewed Query Templates

```java
enum GraphView { ORDERS, PRODUCTS }

static String queryFor(GraphView view) {
    return switch (view) {
        case ORDERS -> """
            MATCH (o:Order)
            WHERE o.tenantId = $tenantId
            RETURN o.orderId AS id
            ORDER BY o.createdAt DESC
            LIMIT $limit
            """;
        case PRODUCTS -> """
            MATCH (p:Product)
            WHERE p.tenantId = $tenantId
            RETURN p.productId AS id
            ORDER BY p.createdAt DESC
            LIMIT $limit
            """;
    };
}
```

`GraphView` parses into an enum; callers never pass Cypher text. Each template includes a tenant predicate and limit. Code must validate `limit` within permitted bounds, bind via `Values.parameters("tenantId", tenant, "limit", limit)`, and expose only permitted fields.

### 10.3. Dynamic Relationship Traversals Need Bounds

An endpoint:

```text
GET /users/u-42/recommendations?depth=1000
```

can trigger massive traversals despite parameterization, especially across supernodes. Constrain:

- Permitted relationship types.
- Maximum hops/depth.
- Result counts and time budgets.
- Tenant/policy filters at the start **and during traversal** where appropriate.
- Indexes on anchor nodes.
- Rate limits, concurrency, and cancellation.

If your Cypher version/syntax cannot parameterize hop bounds as normal values, **select from reviewed static query templates** (e.g., depth 1, 2, or 3); never build `"...[*1.." + rawDepth + "]"` from requests.

### 10.4. Query Text in APOC/Dynamic Cypher Is a Sensitive Surface

Procedures/plugins can execute Cypher passed as strings or build dynamic query fragments. Never grant users control over source text sent to `apoc.cypher.run` or equivalents. If dynamic Cypher is genuinely required:

1. Only trusted code constructs templates.
2. Permit a fixed set of variants.
3. Bind values via a separate parameter map.
4. Restrict DB permissions and callable procedures.
5. Test behavior on the exact Neo4j/extension version.

Never assume "the query sits in a string passed as a parameter to a procedure" is safe when **that procedure evaluates the string as executable code**.

### 10.5. Cypher Regex and Full-Text

`WHERE n.name =~ $pattern` binds the pattern value so Cypher text cannot change, yet **the pattern retains regex semantics**. Never let public callers pass arbitrary regexes when approximate name matching is all that is required. Prefer property equality, indexed prefix/suffix strategies, or bounded full-text indexes/queries; if literal regexes are needed, quote properly for the engine and enforce max length/cost.

### 10.6. Never Use Graph Search to Replace Authorization

A query `MATCH (u)-[:MEMBER_OF]->(team)` does not prove the caller may read all nodes linked to `team` if data sync is eventual. Authorization may need to consult the primary policy source rather than a lagging graph projection.

## 11. Cassandra: Parameterizing CQL with PreparedStatements

### 11.1. Why Is Concatenating CQL Dangerous?

An anti-pattern:

```java
// ANTI-PATTERN: requestOrderId concatenated into statement.
String cql = "SELECT * FROM orders_by_tenant "
    + "WHERE tenant_id = '" + tenantId + "'"
    + " AND order_id = '" + requestOrderId + "'";
session.execute(cql);
```

Users can pass quotes or CQL-like syntax, causing parse errors or altering logic if statements are built from untrusted fragments. CQL differs from SQL in certain operators and grammar, yet **string concatenation is never the proper way to bind values**.

### 11.2. `PreparedStatement` and `BoundStatement`

Example schema:

```cql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id text,
    status text,
    total_minor bigint,
    revision bigint,
    PRIMARY KEY ((tenant_id), order_id)
);
```

Java with Cassandra Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;

final class CassandraOrderReader {
    private final CqlSession session;
    private final PreparedStatement selectByKey;

    CassandraOrderReader(CqlSession session) {
        this.session = session;
        this.selectByKey = session.prepare("""
            SELECT order_id, status, total_minor
            FROM orders_by_tenant
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    Optional<Row> find(String tenantId, String orderId) {
        if (orderId == null || orderId.length() > 100
                || orderId.isBlank()) {
            throw new IllegalArgumentException("Invalid order id");
        }
        BoundStatement bound = selectByKey.bind(tenantId, orderId);
        ResultSet result = session.execute(bound);
        return Optional.ofNullable(result.one());
    }
}
```

The CQL template is pre-prepared, and `tenantId` and `orderId` are bound into their positions. Never concatenate raw input to build CQL strings. `CqlSession` is typically a long-lived, thread-safe driver session, unlike MongoDB `ClientSession` or transaction-scoped Neo4j `Session`.

**Note:** Returning `Row` out of the persistence layer leaks driver dependencies and risks mis-deserializing fields; APIs should map to DTOs with allowlisted fields. This example returns `Optional<Row>` to focus on binding; production should return `OrderSummary`.

### 11.3. Named Bind Markers

Some prepared statements use named markers per CQL/driver support:

```cql
SELECT order_id, status FROM orders_by_tenant
WHERE tenant_id = :tenant_id AND order_id = :order_id;
```

With named binding, use the DataStax driver version's identifier/marker APIs rather than assuming automatic mapping across variable names and schema casing. **The core invariant remains fixed statement structure with bound values.**

### 11.4. What `PreparedStatement` Cannot Parameterize Arbitrarily

CQL bind markers primarily represent **values at CQL-permitted positions**, not table/column/keyspace names, whole `WHERE` clauses, `ORDER BY` syntax, or `ALLOW FILTERING` fragments.

Anti-pattern:

```java
// ANTI-PATTERN: table chosen by caller.
String cql = "SELECT * FROM " + request.getTable()
    + " WHERE tenant_id = ?";
```

Even with `tenant_id` bound, table selection is uncontrolled. Use repositories/templates configured for fixed tables or map enums to **static CQL strings**.

### 11.5. Protecting Partition-Key Scope and Data Volume

Cassandra is optimized for queries matching designed partition/primary keys; `ALLOW FILTERING` or fan-outs are not valid "search all tenants" patterns simply because a prepared statement is used. Letting users supply broad predicates/ranges or omit partition keys turns reads into expensive scans or unauthorized queries.

Require:

- `tenant_id`/partition key from the principal.
- Query patterns aligned with the data model.
- Result counts, page sizes, and query timeouts.
- No caller-submitted arbitrary CQL `SELECT *` or raw CQL text.
- No keyspace-admin credentials on read-only APIs.

### 11.6. Conditional `UPDATE` and Idempotency

```cql
UPDATE orders_by_tenant
SET status = ?, revision = ?
WHERE tenant_id = ? AND order_id = ?
IF revision = ?;
```

Bind `newStatus`, `newRevision`, `tenantId`, `orderId`, and `expectedRevision`. LWT conditional updates guard against concurrent races where Cassandra supports them, yet you must still check **the `[applied]` result** rather than treating a network ACK as proof that preconditions held. Never let callers pass arbitrary strings like `"SET status='PAID' WHERE..."` or raw CQL.

If a retry after timeout has an unknown outcome, counter increments or key/ID-mutating writes must not replay automatically without receipts/conditional guards. **Parameterization handles syntax, not exactly-once effects.**

### 11.7. Async Cassandra Does Not Replace Syntactic Safety

`CqlSession.executeAsync(boundStatement)` returns a `CompletionStage`, which can be wrapped in `Mono.defer`. Non-blocking execution does not prevent injection on its own. Apply the same prepared statements and authorization checks whether using `execute` or `executeAsync`.

## 12. Redis: No SQL, Yet Command/Key/Script Injection and Tenant Escape Still Exist

### 12.1. Distinguishing Redis Commands from Value Parts

Redis uses a wire protocol and **typed commands** such as `GET`, `SET`, `HGET`, `HSET`, `INCR`, `EVAL`, `XADD`. Commands built via a proper Java driver:

```java
// Lettuce: redis is a managed connection's RedisCommands<String, String>.
String value = redis.get(key);
redis.set(key, valueToStore);
```

let the driver serialize command names and arguments cleanly per protocol. If `valueToStore` contains newlines, quotes, or Redis-command-looking strings, **it remains strictly a value argument to `SET`**, never becoming a new command.

**What to avoid** is hand-crafting protocol frames or letting users pick command names, key namespaces, script sources, or key counts:

```java
// Conceptual ANTI-PATTERN: building command text from request.
String rawCommand = request.getCommand() + " " + request.getKey();
// Sending rawCommand to a Redis shell/protocol layer.
```

Never invoke user-built `redis-cli` or shell commands instead of typed Redis client APIs in services. If an operational tool requires querying Redis directly, that is a strictly authorized, isolated, and audited admin console—not a general HTTP endpoint.

### 12.2. Key Injection Is Usually a Namespace/Authorization Bug, Not a Parser Bug

Suppose:

```text
cache:order:t-7:o-42
cache:order:t-8:o-42
```

A flawed caching service:

```java
// ANTI-PATTERN: caller supplies the entire Redis key directly.
String key = request.getParameter("key");
return redis.get(key);
```

When the caller changes `key` to another tenant's key, they read unauthorized data if the app service credential can access the whole namespace. Redis needs no parser injection payload for this breach: **arbitrary key access is already an authorization vulnerability**.

### 12.3. Building Namespaces from Verified Business Identities

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

final class RedisKeys {
    static String safeSegment(String value) {
        if (value == null || value.isBlank()
                || value.length() > 128) {
            throw new IllegalArgumentException("Invalid key segment");
        }
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    static String orderSummary(
            String authenticatedTenant, String orderId) {
        return "cache:order:t:" + safeSegment(authenticatedTenant)
            + ":id:" + safeSegment(orderId);
    }
}
```

This illustrative **canonical key format** prevents segment ambiguity when IDs contain delimiters; it does not turn a key into "authorization" by itself. `authenticatedTenant` must come from a trusted principal, and `orderId` must be verified as owned or readable by the caller. Check key lengths/encodings and migration policies if switching from an older format.

**Redis Cluster:** If using `{...}` hash tags to co-locate multi-key operations in one slot, control tag structure in code; never let callers inject braces to shift hash slots. The concern here is **routing and tenant isolation**, not necessarily Redis protocol injection.

### 12.4. Spring Data Redis: Typed Operations

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

final class OrderCacheRepository {
    private final StringRedisTemplate redis;

    OrderCacheRepository(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void put(String authenticatedTenant, String orderId,
             String serializedSummary) {
        String key = RedisKeys.orderSummary(
            authenticatedTenant, orderId);
        redis.opsForValue().set(
            key, serializedSummary, Duration.ofMinutes(5));
    }

    String get(String authenticatedTenant, String orderId) {
        return redis.opsForValue().get(
            RedisKeys.orderSummary(authenticatedTenant, orderId));
    }
}
```

Typed Redis operations keep commands and arguments distinct, yet callers can still send malformed `serializedSummary` or PII payloads if the API lacks validation. Enforce data schemas, size limits, TTLs, encryption where needed, and never let callers pick huge or negative TTLs that defeat policy.

### 12.5. Never Allow Arbitrary Redis Commands

APIs shaped like:

```text
POST /api/redis/execute
{"command":"...", "args":[...]}
```

are unsuitable for regular users. They enable scanning keys, altering config, wiping data, or running scripts depending on Redis ACLs. Even limiting to "read commands" leaves expensive operations like `KEYS` exposed; design **business endpoints** instead of generic datastore proxies.

Redis ACLs can constrain commands/key patterns, yet service credentials are commonly shared across instances; **application-level authorization remains mandatory**. Never grant `CONFIG`/`FLUSH`/`DEBUG`/`EVAL` admin privileges if business logic does not need them.

### 12.6. Redis `SCAN`/`KEYS` Also Have Limits

Never expose:

```java
redis.keys(userPattern);
```

to public users. `KEYS` degrades latency on large keyspaces, and arbitrary patterns leak other tenants' key names. When key iteration is needed, consider bounded `SCAN` with **server-generated prefixes**, or better yet maintain a dedicated index/collection for business lookups. `SCAN` also provides no consistent snapshot and never replaces authorization.

## 13. Redis Lua/Functions: Script Source Must Be Trusted Code

### 13.1. `EVAL` Executes Lua on the Server

Redis supports Lua scripting and/or server-side functions in respective versions. If Java concatenates user input directly into a script:

```java
// ANTI-PATTERN: untrusted expression injected into Lua source.
String lua = "return redis.call('GET', '" + rawKey + "')";
redis.eval(lua, ScriptOutputType.VALUE, new String[] {});
```

users no longer control only a key value: input alters script syntax, and server-side code executes with the connection's ACL privileges. Never pass request-supplied Lua code, function names, or command names into the script engine.

### 13.2. Fixed Scripts with `KEYS` and `ARGV` as Values

Example releasing a lease **only if the token still matches**, avoiding deleting a newer worker's lease:

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

final class LeaseRelease {
    private static final String RELEASE_SCRIPT = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
          return redis.call('DEL', KEYS[1])
        end
        return 0
        """;

    private final RedisCommands<String, String> redis;

    LeaseRelease(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    boolean release(String leaseKey, String ownerToken) {
        Long deleted = redis.eval(
            RELEASE_SCRIPT, ScriptOutputType.INTEGER,
            new String[] { leaseKey }, ownerToken);
        return deleted != null && deleted == 1L;
    }
}
```

Here the **Lua source is constant**, while `leaseKey` and `ownerToken` pass via `KEYS` and `ARGV`. Invoke with server-generated/authorized `leaseKey`s and high-entropy tokens, never logging secrets. In Redis Cluster, multi-key scripts must obey the **same-slot rule**; ACLs/permissions must allow the commands the script runs.

**Important limitation:** Scripts are atomic within the appropriate Redis server/command scope, yet do not create distributed transactions across MongoDB/Cassandra/Neo4j. Leases can expire; when protecting durable sources, use fencing/version guards rather than release-if-owner alone.

### 13.3. `EVALSHA`/Script Caching Does Not Fix Injection

Caching scripts or calling `EVALSHA` lowers transmission overhead, yet if the script was built from untrusted input, the vulnerability persists. Protection comes from **reviewed, immutable script sources**, separated parameters, proper Redis ACLs, and business authorization.

### 13.4. Redis JSON/Path and Module-Specific Syntax

Redis Stack/modules may accept JSONPath, query text, or vector search DSLs depending on the service. These strings can be **structured languages**, not plain literal values. Never assume every Redis/module API is safe simply because core Redis commands are typed. For search/filter APIs, use the module/version's proper parser/binding/escaping or fixed templates + allowlists.

## 14. Comparing Parameterization Boundaries Across the Four Stores

| Store | How Input Stays a Value | Structural Parts to Control | Common Trap |
|---|---|---|---|
| **MongoDB** | BSON typed values, `Filters.eq/in`, Spring Data `Criteria`/binding | Field paths, `$operators`, aggregation stages, update operators, regex semantics | Raw JSON object interpreted as an operator |
| **Neo4j** | Cypher `$parameters` via Java Driver/Spring Data Neo4j | Labels, relationship types, clauses, traversal depth, dynamic query text, regex | String concatenation in `MATCH`/`WHERE` |
| **Cassandra** | CQL `PreparedStatement` and `BoundStatement` | Keyspace/table/column identifiers, query clauses, partition access patterns | Concatenating CQL and taking table names from requests |
| **Redis** | Typed command arguments, `KEYS`/`ARGV` for fixed scripts | Command names, key namespaces, script sources, module query DSLs, ACLs | Callers choosing arbitrary keys/commands/scripts |

### 14.1. An API Should Never Forward a "Query String" Across Layers

Architectural anti-pattern:

```text
HTTP JSON {"query":"..."}
   -> Controller.queryString
   -> Service.queryString
   -> Repository.executeRaw(queryString)
   -> MongoDB/Neo4j/Cassandra/Redis
```

Better design:

```text
HTTP typed SearchRequest
   -> Controller schema validation
   -> Domain SearchSpecification with allowed options
   -> Authorization attaches tenant/resource policy
   -> Store-specific query builder / prepared template
   -> Typed DB values and bounded results
```

If a shared query builder is needed, design a **restricted AST/DSL** exposing only business-approved operators instead of turning the strongest datastore query language into a public API.

### 14.2. Why Parameterization Does Not Mean Authorized Queries

This query:

```cypher
MATCH (u:User) WHERE u.uid = $uid RETURN u
```

is parameterized, yet if any user can bind any `uid` without permission checks, **insecure direct object reference (IDOR)** still occurs. Similarly:

```cql
SELECT * FROM orders_by_tenant WHERE tenant_id = ?;
```

if `tenant_id` is bound from a self-declared, unverified HTTP header. Enforce principal, tenant, object ownership, field-level access, and read-model freshness per business policy.

### 14.3. Do Not Conflate Validation with Canonicalization

Validation answers "is the input of the right type and valid range?" Canonicalization normalizes equivalent representations into a standard form. For example, email/Unicode/phone IDs follow different normalization policies; never blindly lowercase all strings when sources use case-sensitive IDs or byte-level signatures.

Canonicalizing before checking ownership/uniqueness differently from how source data was written can accidentally read or modify the wrong record. **Define canonical forms per business key and apply them consistently on both write and read paths.**

## 15. Designing API Request Schemas: From Raw JSON to Restricted DTOs

### 15.1. Never Let HTTP Dictate Query Shape

Anti-pattern:

```java
// ANTI-PATTERN: unclear contract and unbounded query AST.
public List<Order> search(@RequestBody Map<String, Object> body) {
    return repository.findByRawFilter(body);
}
```

Replace with a request schema decoupled from MongoDB/Cypher/CQL:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.util.List;

enum OrderStatus { CREATED, PAID, SHIPPED, CANCELLED }
enum OrderSort { CREATED_AT, TOTAL_MINOR }
enum Direction { ASC, DESC }

record SearchOrdersRequest(
    @Size(max = 4) List<OrderStatus> statuses,
    Instant createdAfter,
    @NotNull OrderSort sortBy,
    @NotNull Direction direction,
    @Min(1) @Max(100) int limit
) {}
```

In Spring MVC/WebFlux, enforce `@Valid`/controller binding; configure the JSON parser **to reject out-of-contract coercions**. For example, if a caller sends:

```json
{
  "statuses": {
    "$ne": []
  },
  "limit": "unbounded",
  "sortBy": "PASSWORD_HASH",
  "direction": "DESC"
}
```

it must fail with appropriate validation/binding errors (never silently coercing objects into lists or strings passed to query builders). Verify exact Jackson/Spring version behavior, as some frameworks coerce numbers/strings by default depending on settings.

### 15.2. Reject Unknown Fields and Deeply Nested Structures

For a public endpoint exposing only `statuses,createdAfter,sortBy,direction,limit`, fields like `rawQuery` or `$or` must be rejected rather than silently ignored, which could mislead callers into believing the filter applied.

Controls:

- Configure JSON deserialization to reject unknown properties on strict-contract endpoints.
- Disable default polymorphic typing for arbitrary inputs; never deserialize into arbitrary classes.
- Cap payload bytes, nesting depth, and list/map sizes.
- Accept only permitted enum values; never map unknown enums to the broadest default.
- Distinguish `null` vs. absent: never treat `null` as "drop the tenant filter."
- Enforce `schemaVersion` on authenticated broker events.

**Never rely solely on validation annotations** to protect queries. After parsing, the business service must still choose the query template and enforce authorization.

### 15.3. Allowlists Must Distinguish Permissions and Value Types

A filter DSL might look like:

```json
{
  "filters": [
    {"field": "STATUS", "operator": "IN", "values": ["PAID"]},
    {"field": "TOTAL_MINOR", "operator": "GTE", "value": 100000}
  ]
}
```

If an API genuinely needs this DSL, the parser must enforce a **small grammar**:

| Field | Valid Operators | Value Type | Additional Constraints |
|---|---|---|---|
| `STATUS` | `EQ`, `IN` | Enum | `IN` max 5 values |
| `TOTAL_MINOR` | `GTE`, `LTE` | 64-bit integer | Non-negative, within business limit |
| `CREATED_AT` | `GTE`, `LTE` | Instant | Max range per policy |
| `ORDER_ID` | `EQ` | Validated String | Exact match, tenant-scoped |
| `CUSTOMER_ID` | `EQ` if caller permitted | Validated String | Customer authorization required |

Never allow callers to choose `OR ANYTHING`, raw regexes, functions, tables, or collection names. Each field gets its own **type check**, never converting every value into a String and concatenating queries.

### 15.4. Never Build Queries by Merging Inputs and Security Predicates in a Map

Anti-pattern:

```java
Map<String, Object> filter = new HashMap<>();
filter.put("tenantId", trustedTenant);
filter.putAll(userSuppliedMap); // Caller can overwrite tenantId.
```

The vulnerability here can be **mass assignment/overposting**, not just injection. Omit `tenantId` from the DTO if the tenant is already authenticated—or, if selectable by admins, explicitly authorize each scope.

Proper approach:

```java
Bson filter = Filters.and(
    Filters.eq("tenantId", authenticatedTenant),
    buildAllowedBusinessCriteria(parsedRequest));
```

`buildAllowedBusinessCriteria` must return a **BSON AST built from enums and type-safe parameters**, never client-defined raw JSON. Never append an unvetted `$or` that could negate or bypass the tenant condition.

### 15.5. DSL Expansions Need Resource Budgets

Allowing 50 nested `OR` groups with 200 values each produces syntactically valid queries that exhaust CPU/heap or hit planner edge cases. Set hard caps on:

- Predicate count and Boolean expression depth.
- Total list elements and value lengths.
- Indexed-backed filter fields/operators.
- Sort keys, page sizes, max results, and runtime timeouts.
- Per-user/tenant/API-key query rates.

Enforce these decisions **on the backend**; disabling UI controls is not a security boundary.

## 16. Authorization and Tenant Isolation: Parameterization Is Necessary, Not Sufficient

### 16.1. Tenant Comes from the Security Principal, Not Raw Requests

An endpoint:

```text
GET /api/orders/o-42
Authorization: Bearer <signed-token>
X-Tenant-Id: t-8
```

must never blindly use `X-Tenant-Id` as the effective tenant if the user only holds access to `t-7`. Derive tenant context from a principal whose **signature, expiry, audience, and issuer are verified**, or select from authorized memberships.

Example domain interface:

```java
record AuthenticatedCaller(
    String userId,
    String selectedTenantId,
    java.util.Set<String> roles
) {}

record OrderAccessKey(String tenantId, String orderId) {}

OrderAccessKey authorizeRead(
        AuthenticatedCaller caller, String orderId) {
    requireRoleOrPermission(caller, "ORDER_READ");
    validateOrderId(orderId);
    return new OrderAccessKey(caller.selectedTenantId(), orderId);
}
```

`requireRoleOrPermission` and `validateOrderId` are application-implemented domain functions, not built-in libraries. If `selectedTenantId` was not checked against memberships in the auth layer, the service must verify it before constructing the access key.

### 16.2. Tenant-Scoped Queries Are Not Object-Level Authorization

This query:

```java
Filters.and(
    Filters.eq("tenantId", tenantId),
    Filters.eq("orderId", orderId))
```

works when any staff member in the tenant can read Orders. If each Order is restricted to its owner or specific roles, add predicates/decisions such as `customerId in allowedCustomerIds`, relationship authorization, or a policy engine. Never treat a caller-supplied `customerId` as proof of ownership.

### 16.3. Least-Privilege DB Accounts

| Component | Should Have | Should Avoid Unless Needed |
|---|---|---|
| MongoDB Order reader | Read target DB/collection | Drop collection, admin, write user roles |
| MongoDB Order writer | Read/write required collections, transactions if used | Server configuration, arbitrary DBs |
| Cassandra order query service | `SELECT` on required tables | `CREATE/DROP KEYSPACE`, editing permissions |
| Neo4j graph read service | `MATCH/READ` on target graph/database | Arbitrary admin procedures, `WRITE` |
| Redis cache service | `GET/SET/DEL` within matching namespace | `FLUSHALL`, `CONFIG`, admin commands |
| CDC consumer | Required watch/change-stream reads | Unneeded access to private collections |

RBAC/ACL granularity varies by server version/topology; never assume **per-tenant** isolation can always be enforced by DB roles. When tenants share collections/keyspaces, the app must still enforce predicates and key scopes. **Credentials must never be admin** just to simplify APIs.

### 16.4. Query Results Can Contain Unauthorized Fields

An injection-safe query returning:

```json
{
  "orderId": "o-42",
  "status": "PAID",
  "paymentToken": "secret",
  "customerAddress": "..."
}
```

still leaks data if the API must not expose those fields. Use role-based projections/DTO allowlists and restrict logs/traces. For pricing/payment details, read from authoritative sources and apply strict serialization policies instead of dumping source documents.

### 16.5. NoSQL Projections Can Lag

Authoritative MongoDB Orders may be at rev 22 (`PRIVATE`), while Redis/search/Neo4j projections still show rev 21 (`PUBLIC`). Even safely parameterized queries leak data if authorization relies on stale projections. For sensitive data, **revalidate authorization at the source**, or enforce strong, verified revocation/consistency SLAs.

### 16.6. Never Store Tenant-Specific Sessions in Static Fields

Spring singleton beans, `MongoClient`, `CqlSession`, or Neo4j `Driver` can be shared per contract. However, `currentTenant`, request authorization, MongoDB `ClientSession`, or Neo4j transactions must never sit in mutable static fields shared across requests. In reactive apps, unmanaged `ThreadLocal`s lose or mix state when schedulers switch threads. Pass principals/tenants explicitly or use framework-appropriate security contexts.

## 17. Application and Infrastructure Layers of Defense

### 17.1. A Query Request Traverses Multiple Layers

```mermaid
flowchart TD
    A[Client request] --> B[HTTP auth + rate limit]
    B --> C[Strict deserialization + schema validation]
    C --> D[Domain authorization + tenant]
    D --> E[Trusted query templates + typed values]
    E --> F[DB driver with TLS and least privilege]
    F --> G[Bounded query and output projection]
    G --> H[Redacted audit/metrics]
```

If one layer fails, downstream layers still shrink blast radius. If a field slips past validation due to coercion, an enum-allowlisted query builder and a read-only collection-scoped DB account keep impact far lower than admin credentials running raw queries.

### 17.2. TLS, Authentication, and Secret Handling

Parameterization **does not protect network transport**. Connections to MongoDB, Redis, Cassandra, and Neo4j require:

- TLS where required, with CA/hostname verification (never disable verification to move faster).
- Product-appropriate driver authentication/authorization.
- Secrets manager/vault/identity integration, rotation, and zero hardcoded secrets.
- No connection URIs containing usernames/passwords/API keys in logs.
- Timeouts/connection pooling, circuit breakers, and failure budgets.

Never copy production credentials into unit tests; use test instances or secure environment secret injection. Never commit full connection strings containing passwords to repositories.

### 17.3. Audit Security Decisions Without Logging Raw Payloads

Example structured log:

```text
event=QUERY_DENIED
service=orders-api
datastore=mongodb
queryTemplate=FIND_ORDER_BY_ID_V2
tenantHash=...
principalRole=ORDER_READER
reason=INVALID_FILTER_TYPE
traceId=...
```

Never log full request bodies:

```java
log.warn("Bad query: {}", requestBody);
```

because bodies can carry secrets or PII. Injection-like payloads can still contain personal data; log error codes with redaction. Avoid putting `userId`, `orderId`, or raw query strings into high-cardinality metric labels.

### 17.4. Error Handling Must Not Leak Sensitive Details

When a database returns parse/permission errors, HTTP responses must not expose full MongoDB queries, CQL statements with bound sensitive parameters, Cypher contexts, stack traces, or secrets. Return something like:

```json
{
  "code": "INVALID_FILTER",
  "message": "Invalid filter",
  "requestId": "req-42"
}
```

In internal logs, record redacted error classes/template IDs. If a user selects an unauthorized field, return `400`/`403` per API contract rather than silently dropping the field and running a broader query.

### 17.5. Never Mix Debugging/Admin Endpoints with Production Access

Endpoints like "execute Mongo filter," "run Cypher," "execute CQL," or "Redis console" may assist operations, yet **must remain completely isolated from public application APIs**. If truly needed:

1. Admin authentication/MFA and approvals.
2. Read-only/least privilege, namespace restrictions.
3. Auditing, session TTLs, quotas, timeouts.
4. Separate configuration—never unlimited high-privilege service accounts.
5. Restricted or disabled raw scripts/DDL/destructive commands.

A raw-query public endpoint labeled "internal only" yet exposed via reverse proxy remains a critical security risk.

## 18. Resource Exhaustion: Injection Is Not the Only Dynamic-Query Risk

### 18.1. Properly Bound Queries Can Still Cause Overload

Examples:

```text
MongoDB:        broad regex on unindexed field, or massive skip.
Neo4j:          variable-length traversal through a supernode.
Cassandra:      queries outside partition keys / huge data volumes.
Redis:          KEYS on large keyspaces, unbounded SCAN iterations.
Search store:   wildcards, aggregations, deep paging, or CPU-heavy script scoring.
```

All of these can arise from queries with properly bound values. **Parameterization prevents input from altering syntax/AST**, whereas query budgets prevent abusing queries that are **syntactically valid yet prohibitively expensive**.

### 18.2. Query Budget Table

| Factor | Example Policy | How to Enforce |
|---|---|---|
| Page size | 1–100 items per endpoint | Validate DTO, enforce server-side cap |
| Number of predicates | Max 10 conditions | Reject overly complex DSL inputs |
| IN-list length | Max 20 IDs | Validate before building query |
| Regex | Literal prefix only, max 64 code points | Quote/canonicalize, check query plans |
| Graph traversal | Max 2–3 hops for interactive endpoints | Static Cypher templates |
| Query time | Timeout/deadline aligned with SLA | Driver/server timeouts, load testing |
| Result bytes | Cap fields/record count | Projections/DTOs, backpressure |
| Concurrent requests | Per-user/tenant/service limits | Rate limiters/bulkheads |
| Redis scan | Bounded count and iteration budget | Disallow arbitrary key patterns |

Numbers are illustrative. Benchmark on data with realistic skew and distributions; a tenant with many nodes/orders can trigger hot paths even when returning only 10 items.

### 18.3. MongoDB Indexes Supporting Permitted Queries

If an API requires:

```text
tenantId = t-7
status IN (PAID, SHIPPED)
sort createdAt descending
```

evaluate compound indexes matching access patterns, e.g. `(tenantId, status, createdAt)`, along with selectivity and how MongoDB handles actual operators/sorts. Avoid creating an index for every new filter option without measuring write amplification, memory, and query plans.

**Security invariant:** Never let callers drop the tenant predicate "for faster queries" or pick unindexed fields to scan whole collections. Good indexing aids availability, while permission checks remain mandatory.

### 18.4. Cassandra Partition-Local Design

An `orders_by_tenant` table partitioned solely by tenant can form a **huge hot partition** if one tenant holds millions of orders. Queries supplying a valid partition key are not automatically cheap, and large tenants can degrade neighbors. Consider partitioning by `(tenantId, bucket)` or `(tenantId, customerId)` per query patterns and business invariants.

Never fall back to `SELECT * FROM orders ALLOW FILTERING` with client-provided raw tenant IDs for convenience. Changes to data models/indexes/access patterns must be reviewed alongside authorization and consistency.

### 18.5. Neo4j High-Degree/Supernodes

`MATCH (u:User)-[:FOLLOWS*1..10]->(v) RETURN v` can cause combinatorial fan-out even when `u.uid` is parameterized. APIs should:

- Anchor via indexed unique business keys and tenants.
- Constrain relationship types, hops, result counts, and execution time.
- Profile queries on representative graphs.
- Limit concurrency and clarify eventual-projection semantics.
- Never allow arbitrary user-selected relationship patterns.

### 18.6. Cache Key Cardinality and Memory DoS

If cache keys are derived from arbitrary long query strings without normalization/bounds, users can generate **millions of unique keys** and bloat Redis memory. Typed key namespaces alone do not prevent this. Enforce TTLs, size caps, rate limits, business-intent caching policies, and avoid caching arbitrary invalid/raw filter combinations.

## 19. Service Architecture Preventing Raw Queries from Crossing Layers

### 19.1. Clear Boundary Diagram

```mermaid
flowchart LR
    A[HTTP typed request] --> B[Request validation]
    B --> C[Principal and tenant authorization]
    C --> D[Domain SearchSpecification]
    D --> E{Store adapter}
    E --> F[Mongo BSON builder]
    E --> G[Neo4j fixed Cypher + params]
    E --> H[Cassandra prepared CQL + bind]
    E --> I[Redis typed commands/key policy]
    F --> J[Bounded result DTO]
    G --> J
    H --> J
    I --> J
```

The domain layer **needs no knowledge** of `$in` or `MATCH` syntax. It expresses intent:

```java
record FindOrdersSpec(
    String tenantId,
    java.util.Set<OrderStatus> statuses,
    java.time.Instant createdAfter,
    OrderSort sortBy,
    Direction direction,
    int limit
) {}
```

The MongoDB adapter maps `FindOrdersSpec` into `Filters.and`, the Neo4j adapter maps it into a Cypher template with `$parameters`; if an adapter cannot support a requested sort/filter, it must **reject or explicitly document the limitation** rather than translating raw filter text across syntaxes.

### 19.2. Building Specs from Principals and DTOs

```java
FindOrdersSpec toSpec(
        AuthenticatedCaller caller,
        SearchOrdersRequest req) {
    requireRoleOrPermission(caller, "ORDER_READ");
    if (req.limit() < 1 || req.limit() > 100) {
        throw new IllegalArgumentException("Invalid page size");
    }
    java.util.Set<OrderStatus> statuses =
        req.statuses() == null
            ? java.util.Set.of()
            : java.util.Set.copyOf(req.statuses());
    if (statuses.size() > 4) {
        throw new IllegalArgumentException("Too many statuses");
    }
    return new FindOrdersSpec(
        caller.selectedTenantId(),
        statuses,
        req.createdAfter(),
        req.sortBy(),
        req.direction(),
        req.limit());
}
```

Here `selectedTenantId` was already verified by the authorization layer. Define clearly whether `statuses=empty` means "do not filter status" or "empty result" so adapters never diverge in interpretation. If `req.statuses()` contains `null`, `Set.copyOf` throws an exception; the API layer should return a clean validation error rather than an unnecessary 500. `req.sortBy()`/`direction` are required non-null in the DTO.

### 19.3. A Query Source May Span Multiple Consumers

For example, authoritative Order status lives in MongoDB, Neo4j holds a read projection, Redis caches with TTLs, and Cassandra stores an append-only audit trail. An API checking Order access rights must consult the **authoritative authorization source**, not a stale Redis/Neo4j snapshot if policy requires immediate revocation.

**Reuse the same authorization logic when migrating from blocking to reactive code**; `Mono.defer`/`Flux.flatMap` do not replace security constraints.

### 19.4. Separate Execution Identity from End-User Identity

Database connections typically use a **service identity**, while requests carry an **end-user principal**. When the service identity can read all tenants, tenant predicates and app authorization are paramount. Where per-tenant DB users/roles are used, manage pool cardinality and credential rotation.

Never let users supply connection URLs, database names, tenant credentials, or roles inside query requests; dynamic connection endpoints introduce SSRF, exfiltration, and secret-handling vulnerabilities beyond NoSQL injection.

### 19.5. Query Audit Records

Audit:

```text
queryTemplateId=ORDER_SEARCH_V3
datastore=mongodb
tenantScopeHash=...
principalRole=ORDER_VIEWER
filterKinds=STATUS,CREATED_AT
sortKind=CREATED_AT_DESC
limit=50
decision=ALLOWED
durationMs=18
rowsReturned=17
```

Never log raw `filter value`s containing emails, order metadata, or secrets. Query-template IDs and filter kinds suffice to analyze attack patterns without storing raw JSON injection payloads in production logs.

## 20. Testing Against Injection with Unit and Integration Tests

### 20.1. Why Mocked Repository Unit Tests Are Insufficient

A unit test can prove the controller rejects out-of-allowlist fields. It cannot prove:

- BSON serializes as a literal value vs. an operator.
- The Cypher driver transmits the parameter map properly.
- The CQL prepared statement binds positional markers properly.
- Redis key namespaces never collide across tenants.
- MongoDB aggregations do not scan other collections.
- Database queries honor contracted indexes and timeouts.

Combine **unit tests + integration tests** running on exact server/driver versions with representative data. Mocks only verify the test author's own assumptions.

### 20.2. Valid and Invalid Input Test Matrix

| Test | Input | Must Verify |
|---|---|---|
| Literal punctuation | `O'Reilly`, double quotes, backslashes | Bound/encoded properly without altering query |
| Literal dollar text | `$ne`, `$or` as search strings | Treated strictly as literal values |
| JSON object instead of String | `{"$ne":null}` in `email` field | HTTP 400/validation error, no raw filter run |
| Array instead of String | `["a","b"]` in `orderId` | Reject wrong type |
| Unknown property | `"rawQuery":{...}` | Reject, never silently ignore |
| Excessive length | Extremely long ID/email | Reject before reaching DB |
| Null/absent | `tenantId=null`, missing sort | Never drop tenant guard or widen default |
| Field outside allowlist | `passwordHash`, `secret` | Reject filter/sort/projection |
| Dynamic operator | `$where`, arbitrary `$expr` | Reject raw query DSL |
| Regex metacharacters | Pattern-like `displayName` | Literal match or reject arbitrary regex |
| Extreme page limit | `limit=10000000` | Bound/reject, no unbounded scan |
| Extreme graph depth | `depth=9999` | Reject or use fixed-depth template |
| Tenant spoof | Valid `orderId`, different tenant header | `403`/`404` policy, return no data |
| Second-order input | Saved filter holding raw operator key | Revalidate from storage at runtime |
| Prepared CQL | Order ID with CQL punctuation | Bound as value only, CQL text unchanged |
| Redis key namespace | Two tenants with same `orderId` | Distinct keys, no cross-tenant read |
| Redis Lua | `ownerToken` with punctuation | Compared as `ARGV`, script unchanged |
| Permission failure | Read-only service invokes write op | Denied by DB ACL/RBAC |
| Query budget | Legitimate yet broad filters | Timeouts/limits/rate-limits and monitoring |

### 20.3. MongoDB Integration Test for Literal Values

Assuming the test fixture provides `MongoCollection<Document> collection` pointing to an isolated test database:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.ArrayList;

class MongoLiteralFilterTest {
    private MongoCollection<Document> collection; // Injected by test fixture.

    @Test
    void operatorLookingEmailRemainsLiteral() {
        collection.insertOne(new Document("tenantId", "t-7")
            .append("emailNormalized", "real@example.org"));
        String untrustedText = "{\"$ne\": null}";

        var matches = collection.find(Filters.and(
            Filters.eq("tenantId", "t-7"),
            Filters.eq("emailNormalized", untrustedText)))
            .into(new ArrayList<>());

        assertEquals(0, matches.size());
    }
}
```

This test shows that **a string resembling a JSON operator** does not turn into a different condition when passed as a `String` to `Filters.eq`. If the HTTP parser allows actual JSON objects in the email field, add an HTTP test rejecting objects before reaching the repository. `collection` is an illustrative test fixture; running it requires connection setup, test-data isolation, and cleanup.

### 20.4. Testing Tenant Filter Effectiveness

Seed two documents sharing `orderId=o-42` across different tenants:

```json
[
  {"tenantId":"t-7","orderId":"o-42","status":"PAID"},
  {"tenantId":"t-8","orderId":"o-42","status":"CANCELLED"}
]
```

Test a request authenticated as `t-7`:

1. Expect exactly one document belonging to `t-7`.
2. Spoof `t-8` in body/header; backend still uses the principal's tenant.
3. Supply `orderId` containing JSON/Cypher/CQL-like syntax; query remains unchanged.
4. Verify server returns only allowlisted fields, leaking no secret metadata.
5. For private Orders, test role/ownership checks beyond the tenant predicate.

### 20.5. Neo4j Integration Test

In a test graph, create:

```cypher
CREATE (:User {tenantId:'t-7', uid:'u-1', email:"O'Reilly@example.org"})
CREATE (:User {tenantId:'t-8', uid:'u-1', email:'other@example.org'})
```

Query using Cypher `$tenantId`, `$uid`, or `$email` with a parameter map. Assertions:

- Quotes in the email do not break query text.
- Never returns the `t-8` tenant node.
- Callers cannot select `:Admin` labels from raw input.
- Exceeding depth limits is rejected.
- Query timeouts and bounded results hold.

To test label variants, select only static templates via enums; never execute raw `MATCH (n:<input>)` against production-like test data.

### 20.6. Cassandra Prepared Binding Tests

1. Create an isolated test keyspace/table with explicit schema.
2. Prepare CQL by order/tenant key and bind Strings containing punctuation.
3. Verify values are never evaluated as CQL clauses.
4. Verify tenant ID `t-7` never returns `t-8` rows.
5. Verify wrong marker counts/types fail in Java/driver without falling back to string concatenation.
6. Test LWT conditional updates when `expectedRevision` mismatches.
7. Test that requests picking arbitrary tables are rejected **before** the driver call.

### 20.7. Redis Key/Command/Script Tests

1. For the same `orderId`, compute keys for `t-7` and `t-8`; assert they differ.
2. Ensure callers cannot pass raw keys directly to `GET`/`DEL`.
3. Verify inputs with colons, braces, and Unicode canonicalize consistently.
4. Verify script source stays static even when `ownerToken` contains punctuation.
5. Verify releasing a lease with the wrong token does not delete the key.
6. Verify the application's Redis ACL role cannot run `FLUSHALL`/unneeded admin commands.
7. Verify `SCAN`/pagination and cache size/rate limits prevent memory/CPU overload.

### 20.8. Property-Based / Fuzz Testing Semantics

Instead of testing a single `{"$ne":null}` payload, generate:

- Unicode strings, quotes, backslashes, whitespace, newlines.
- Dollar signs, dots, JSON-like/regex-like text.
- Wrong JSON types: objects, arrays, numbers, booleans, nulls.
- Deeply nested objects, oversized lists, unknown fields.
- Duplicate JSON keys (verify parser behavior).
- Values triggering overflow, type coercion, and size-limit errors.

**Invariant test:** after parsing and query building, every request maintains `tenantId = authenticatedTenant`, uses only allowed fields/operators, stays within resource budgets, and sends no raw script/query input. Do not merely assert "no exception thrown"; verify the **exact expected result set** and zero out-of-scope side effects.

### 20.9. Testing Auth Failures and Overprivileged Service Accounts

In staging/test:

- Use real read-only DB roles to confirm write/destructive commands fail.
- Call endpoints with missing principals, wrong tenants, and missing roles.
- Verify database stack traces/query values never leak in HTTP errors.
- Verify security audits contain no PII/secrets.
- Simulate failovers/timeouts to ensure code never falls back to broader queries (e.g. dropping tenant filters if the security service fails).

**Fail closed**: when permissions or policy mappings cannot be verified, reject or defer the request; never execute unconstrained queries "to keep the service up."

## 21. Observing, Detecting, and Responding to Suspected Injection

### 21.1. Signals at API and Datastore Layers

| Category | Signal | Cautious Interpretation |
|---|---|---|
| Validation | Surge in HTTP 400 from wrong types/unknown fields | Could be client bug or API probing |
| Authorization | Surge in 403 or cross-tenant denied events | Distinguish wrong-tenant user selection from abuse |
| MongoDB | Parse errors, unexpected broad scans/slow queries | Possible raw filters or missing indexes |
| Neo4j | Query plan churn, unexpected labels/procedures, timeouts | Check dynamic Cypher sources/query templates |
| Cassandra | Invalid CQL/unprepared statements, coordinator overload | Possible string concatenation or flawed access patterns |
| Redis | Denied ACL commands, unusual `KEYS`/`SCAN`, keyspace surge | Possible generic proxy or cache-key cardinality attack |
| Application | Frequent calls to raw query endpoints | Audit exposure/roles/allowlists |
| Result volume | Sudden spike in returned records per endpoint | Possible missing tenant filter or limit |

Never conclude that any input containing `$` or quotes is automatically an attack. Inspect **query templates, caller authorization, type validation, actual behavior, and redacted logs**. The goal is blocking abuse without causing false positives on valid data.

### 21.2. Metrics to Track

```text
api_validation_reject_total{reason="WRONG_TYPE",endpoint="order-search"}
api_authz_denied_total{reason="CROSS_TENANT"}
db_query_duration_seconds{store="mongodb",template="ORDER_BY_ID"}
db_query_timeout_total{store="neo4j",template="USER_RECOMMENDATIONS"}
db_query_result_count{template="ORDER_SEARCH"}
redis_acl_denied_total{command_group="admin"}
db_slow_query_total{store="cassandra",template="ORDER_BY_TENANT"}
```

These are **illustrative metric names**, not built into every driver. Never place raw request values, user IDs, query strings, or secrets into labels; doing so spikes both cardinality and privacy risk.

### 21.3. Runbook for Suspected MongoDB Operator Injection

1. Identify the endpoint, request schema, and datastore query builder.
2. Check whether controllers bind arbitrary `Map<String,Object>`/`JsonNode`.
3. Check for `Document.parse(userText)`, `new BasicQuery(rawJson)`, or merging user fields with security predicates.
4. Compare output fields/result counts and effective tenant scopes; determine if data leaked.
5. Disable/remove raw query endpoints or enforce strict DTOs/allowlists; never rely on stripping single characters.
6. Narrow DB privileges temporarily if overprivileged accounts are found.
7. Add regression tests: wrong JSON types, nested operators, cross-tenant checks.
8. If unauthorized reads/writes occurred, run security incident response, auditing, and data recovery.

**Never investigate by firing arbitrary test payloads at production holding sensitive data.** Use staging/test or owner-approved procedures.

### 21.4. Runbook for Suspected Cypher/CQL Structural Injection

1. Locate query text constructed via `String.format`, concatenation, or interpolated templates from requests.
2. Distinguish whether the fragment is a **value** or an identifier/label/relationship/table/column/clause.
3. Replace values with Neo4j `$parameters` or CQL `PreparedStatement`s.
4. For valid structural choices, map enums into **fixed templates**.
5. Verify queries preserve tenant/authorization scopes.
6. Inspect database credential permissions/procedures/DDL rights.
7. Benchmark plans/timeouts, since structural control can also trigger resource exhaustion.
8. Log query-template IDs in audits without storing raw sensitive binds.

### 21.5. Runbook for Suspected Redis Arbitrary Key/Command Access

1. Verify whether any API accepts full Redis keys or command names.
2. Locate caller scopes and overly broad Redis ACL patterns.
3. Verify key names apply consistent namespace/tenant encoding.
4. Check whether `KEYS`, `EVAL`, or dynamic script sources are reachable from public APIs.
5. Narrow command/key permissions and remove generic proxy endpoints.
6. If wrong-tenant cache writes occurred, perform controlled invalidation and reconcile against authoritative sources.
7. Add tests for same `orderId` across tenants, Unicode/delimiters, and wrong ownership.
8. Measure command rates, memory/key cardinality, and downtime impacts.

### 21.6. Responding When Validation/Config Services Are Unavailable

If the component resolving permissions/tenants becomes unavailable, **never fall back**:

```java
// ANTI-PATTERN:
String tenantId = authService.resolveTenant()
    .orElse("ALL_TENANTS");
```

allowing queries to run "unrestricted" during outages. Fail closed or degrade to read-only per verified policy. Authorization failures must never become tenant wildcards or `WHERE`-less queries just to preserve SLAs.

### 21.7. Targeted Code-Review Searches

Reviewers can search for patterns such as:

```text
MongoDB:
    Document.parse( + user input
    BasicQuery(request...)
    raw $where / $function source from user
    Updates.set(request.getField(), ...)

Neo4j:
    "MATCH ... " + user...
    "WHERE ..." + rawFilter
    apoc.cypher.run + dynamic untrusted query

Cassandra:
    "SELECT ... " + request.getTable()
    "WHERE ..." + rawValue

Redis:
    request.getKey() used as full key
    request.getCommand()
    dynamic EVAL script source
    KEYS(userPattern)
```

These are **review indicators**, not automatic proof that every concatenated line is vulnerable. Concatenating a **constant/enum-allowlisted fragment** can be safe, whereas calling a safe query builder with an **untrusted field path** still needs fixing.

## 22. Common False Assumptions

| False Assumption | Why It Is Wrong | Proper Approach |
|---|---|---|
| "We don't use SQL, so injection isn't possible" | MongoDB BSON operators, Cypher/CQL syntax, and Redis scripts/key scopes can still be abused | Separate command structure from values in every store |
| "JSON is just data, not commands" | Objects with `$operator` keys are parsed as query ASTs | Strict DTOs, typed BSON builders |
| "Blocking quotes and dollar signs is enough" | Misses JSON structure, field names, scripts, and unauthorized scopes | Bind values + allowlists/query templates |
| "Every JSON object is dangerous" | Objects can be legitimate literal BSON values | Distinguish typed data from query documents |
| "Strings looking like `$ne` are always operator injection" | Properly bound as literals, they are just Strings | Test serialized semantics |
| "`Filters.eq(field,value)` protects `field` too" | Values are encoded, yet `field` is caller-controllable structure | Allowlisted field mappings |
| "Spring Data `@Query` is automatically safe with any SpEL source" | User-controlled expression text is a separate execution surface | Fixed templates + value placeholders |
| "`BasicQuery(rawJson)` equals `Criteria`" | Raw JSON can contain caller-chosen operators | `Criteria` builders from validated DTOs |
| "Bound regex parameters carry no risk" | Regexes still carry pattern semantics and performance risks | Literal escaping + budgets |
| "Exposing regex to all users won't hurt the DB" | Broad patterns/scans are expensive | Full-text/indexes/trusted prefixes |
| "Checking `tenantId` in the request body is enough" | Callers can alter the tenant | Derive from authenticated principal/memberships |
| "Parameterization provides authorization" | Bound values can still read unauthorized IDs | Resource ownership/permission checks |
| "Putting tenant in a Map then `putAll` user filters is safe" | Callers overwrite security predicates | Build ASTs separately, never merge raw objects |
| "Dynamic Cypher labels bind as Strings in all versions" | Identifier syntax/version behavior differs | Static query templates/enums |
| "`MERGE` alone guarantees zero duplicate graph entities" | Concurrent writes/constraints still matter | Uniqueness constraints and idempotency |
| "`PreparedStatement` can bind table names too" | Bind markers do not represent arbitrary CQL syntax | Fixed CQL templates |
| "CQL queries using valid keys are always cheap" | Hot/large partitions, scans/`ALLOW FILTERING` | Model by access patterns + limits |
| "Redis has no SQL injection so caller-chosen keys are fine" | Cross-tenant key access still leaks data | Server-side namespaces and ownership |
| "Redis `EVALSHA` is safe even with dynamic script source" | Caching scripts does not remove injection risk | Fixed scripts, `KEYS`/`ARGV`, ACLs |
| "Typed Redis commands make public arbitrary command execution safe" | ACLs/authorization/resource impacts differ | Domain-specific endpoints |
| "Reactive drivers block injection automatically" | Async only changes the I/O model | Same typed builders/parameter binding |
| "Keeping only a few fields in projection is enough" | Wrong tenant/role still leaks data | Authorization + output minimization |
| "Data already in the DB is trusted" | Stored user input can cause second-order injection | Revalidate before building query structures |
| "TLS removes the need for parameterization" | TLS protects transit, not query logic | Defense in depth |
| "Letting users pick arbitrary query timeouts is helpful" | Can disable limits or set excessive budgets | Server-configured caps |
| "Mock repositories prove injection resistance" | Mocks do not test actual query semantics | Integration tests on real versions |
| "Failing open on auth service errors preserves availability" | Risks mass data exposure | Fail closed/degrade per approved policy |
| "Logging raw payloads helps catch attacks better" | Leaks PII/secrets and bloats log volume | Structured redacted security events |

## 23. Practice Exercises

### Exercise 1 — Analyzing a MongoDB API Vulnerable to Operator Injection

Initial code:

```java
@PostMapping("/customers/search")
public List<Document> search(
        @RequestBody Map<String, Object> filter) {
    return customers.find(new Document(filter))
        .into(new ArrayList<>());
}
```

Requirements:

1. Identify the **untrusted source** and **sensitive sink**.
2. Analyze the difference between an email `String` and an object containing MongoDB operator keys.
3. Design `CustomerLookupRequest` with `email`/`status`/`limit` fields and validation.
4. Use `Filters.eq`/`Filters.in`, tenant from principal, and server-side limit/projection.
5. Reject unknown JSON fields, objects in place of Strings, and oversized inputs.
6. Write an integration test proving a string like `"$ne"` does not alter filter logic.
7. Test identical `customerId` across two tenants, ensuring zero cross-tenant data returns.
8. Explain why stripping single quotes alone fails to solve the problem.

**Deliverable:** safe Java method, request DTO, permission model, and at least six tests.

### Exercise 2 — Preventing Raw Query Fragments from Crossing Layers

A service exposes:

```json
{
  "query": "{\"status\":{\"$ne\":\"CANCELLED\"}}",
  "sort": "{\"createdAt\":-1}",
  "project": "{\"paymentToken\":1}"
}
```

1. Identify which input elements represent **MongoDB structure** rather than data.
2. Propose a public filter DSL using enum fields/operators and typed values.
3. Use `Criteria`/Query Builder with a fixed tenant policy.
4. Block projections containing `paymentToken`.
5. Cap page size, filter count, and sort keys.
6. Define response DTOs and error codes for invalid fields.
7. Explain why hiding the "paymentToken" button in the UI is insufficient if the backend still accepts raw fields.

### Exercise 3 — Spring Data MongoDB and SpEL

1. Write a repository method using `@Query("{ 'tenantId': ?0, 'orderId': ?1 }")`.
2. Write the equivalent logic using `Criteria.where().is().and().is()`.
3. Compare with `new BasicQuery(request.getRawFilter())`.
4. Explain the risk if a developer builds a SpEL expression source by concatenating user input.
5. Test values containing JSON-like text, quotes, and Unicode.
6. Verify queries retain the tenant predicate after adding dynamic filters/sorts.
7. Explain the difference between binding literal values and letting callers pick fields/paths.

### Exercise 4 — Safe MongoDB Updates and Optimistic Concurrency

An Order document:

```json
{
  "tenantId": "t-7",
  "orderId": "o-42",
  "status": "CREATED",
  "reference": "A-001",
  "revision": 10,
  "totalMinor": 1199000
}
```

Requirements:

1. Allow callers to update `reference` while prohibiting changes to `tenantId`/`status`/`totalMinor`.
2. Write a DTO containing only `newReference` and `expectedRevision`.
3. Use `Filters.and` for tenant/`orderId`/revision.
4. Use `Updates.set("reference", ...)` and `Updates.inc("revision", 1)`.
5. Reject arbitrary `fieldName`s and raw update operator documents.
6. When `matchedCount == 0`, distinguish not-found from revision conflict.
7. Test two writers racing on the same revision; one must not silently overwrite the other.
8. Explain why parameterization alone does not make non-idempotent retries safe.

### Exercise 5 — Literal Regex Search and Mitigating DoS

1. Accept product-name search queries containing quotes, dollar signs, brackets, or `.*` as literal text.
2. Compare `Filters.regex("title", userPattern)` with literal prefix search.
3. Apply server-compatible regex escaping/quoting and test actual engine behavior.
4. Enforce max length, query timeout, page limit, and rate limit.
5. Inspect index/query plans for prefix use cases.
6. For full-text Vietnamese search requirements, propose a search index/analyzer instead of opening arbitrary regexes.
7. Contrast the threat model of ReDoS with operator injection.

### Exercise 6 — Neo4j Cypher Parameters

Initial code:

```java
String cypher = "MATCH (o:Order) WHERE o.orderId = '"
    + orderId + "' RETURN o";
```

1. Rewrite using `$tenantId`/`$orderId` and `Values.parameters`.
2. Close `Session` per lifecycle while keeping `Driver` singleton.
3. Ensure only disclosed fields return and results are bounded.
4. Test `orderId` containing quotes and Cypher-like text.
5. Test another tenant cannot read the Order.
6. Add ownership/role policies for private Orders.
7. Explain why property values are bindable while dynamic `MATCH` clauses must not come from callers.

### Exercise 7 — Dynamic Labels/Relationships in Neo4j

An endpoint lets users pick a graph view:

```text
view=ORDERS | PRODUCTS
depth=1 | 2 | 3
```

1. Parse `view`/`depth` into bounded enums/ints.
2. Write reviewed **static Cypher templates** for each view/depth.
3. Bind values with parameters without concatenating raw labels from requests.
4. Enforce tenant filters and indexed anchor nodes.
5. Test that `view=ADMIN_USERS` is rejected.
6. Test excessive depths and graph supernodes.
7. State the policy if a newer version supports dynamic labels: are authorization and allowlists still needed?

### Exercise 8 — Cassandra Prepared CQL

Given table:

```cql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY ((tenant_id), order_id)
);
```

1. Prepare a `SELECT` by `tenant_id` and `order_id`.
2. Bind both String arguments in order via `BoundStatement`.
3. Test `orderId` containing CQL punctuation without altering the query.
4. Disallow callers from selecting arbitrary tables/keyspaces.
5. Propose an enum of query templates when supporting reads from `orders_by_tenant` or `orders_by_customer`.
6. Explain why omitting partition keys breaks access patterns or causes costly scans.
7. Try an LWT conditional update on revision and explain the `[applied]` result.

### Exercise 9 — Redis Multi-Tenant Cache Keys

Initial API:

```java
String key = request.getParameter("key");
return redis.opsForValue().get(key);
```

1. Identify why this is an **authorization/key-namespace vulnerability** without needing SQL injection.
2. Build a key factory from `authenticatedTenant` + validated `orderId`.
3. Use URL-safe Base64 for segments and enforce max length.
4. Test identical `orderId`s across two tenants producing different keys.
5. Test raw `key` requests being rejected.
6. Restrict Redis ACL command/key patterns.
7. Never expose `KEYS(userPattern)` on public APIs; design proper business lookups.
8. Design TTL, cache invalidation, and size/rate limits.

### Exercise 10 — Redis Lua with `KEYS`/`ARGV`

A worker uses Redis leases to coordinate batch jobs:

1. Write a **constant** Lua source that deletes a key only when `ownerToken` matches.
2. Pass `leaseKey` via `KEYS[1]` and the token via `ARGV[1]`.
3. Test `ownerToken` containing quotes, newlines, and Unicode.
4. Test that a wrong token does not delete another worker's lease.
5. Test an expired lease where an old worker tries to release; ensure it does not delete the new lease.
6. In Redis Cluster, explain the same-slot constraint for multi-key scripts.
7. Explain why atomic Redis scripts do not replace fencing in MongoDB/Cassandra.
8. Identify which ACLs are/aren't needed when a service only reads cache.

### Exercise 11 — Saved Filters and Second-Order Injection

A user saves a filter in MongoDB; overnight an admin scheduler reads and executes it:

```text
SavedFilter.rawQueryJson -> BasicQuery -> AdminMongoTemplate
```

1. Explain why untrusted sources persist even after passing through the database.
2. Replace raw filters with a versioned domain DSL.
3. Migrate saved records from schema v1 to v2 or reject invalid ones.
4. Validate against the **owner's current permissions** when the job runs.
5. Never use admin Mongo credentials for routine business read queries that do not require admin rights.
6. Test a filter referencing a field disallowed after a policy change.
7. Audit query template/version without logging sensitive payloads.

### Exercise 12 — Multi-Store Security Regression Suite

Design a test matrix with columns **Source, Sink, Validation, Authorization, Bound Value, Expected Result, Resource Budget**. At least 12 cases:

1. MongoDB email String resembling an operator.
2. MongoDB email object containing an operator.
3. MongoDB dynamic field outside allowlist.
4. MongoDB update attempting to modify `tenantId`.
5. MongoDB literal regex input and timeout.
6. Neo4j Cypher value containing quotes.
7. Neo4j invalid dynamic label.
8. Neo4j excessive traversal depth.
9. Cassandra bound ID containing punctuation.
10. Cassandra caller-selected table name.
11. Redis cross-tenant arbitrary key.
12. Redis Lua `ownerToken` never evaluated as script.
13. Auth service unavailable: fail closed.
14. DB service account denied destructive commands.

Run integration tests against real project server/driver versions. Never claim injection immunity simply because mocks return `Mono.just(...)` or `Optional.empty()`.

### Exercise 13 — Architecture and Access-Control Analysis

A system comprises:

```text
MongoDB   : Order/Customer authoritative
Redis     : cache and rate-limit
Cassandra : audit timeline
Neo4j     : User-Order-Product graph
Search    : text index and facets
```

1. Identify authoritative sources for Price, Status, Tenant, and Visibility.
2. Describe query builders per store, noting where values bind vs. where structural allowlists apply.
3. When Elasticsearch/Neo4j projections lag, where should sensitive authorization read from?
4. Design least-privilege credentials for read/write/CDC services.
5. Separate public business endpoints from admin query tooling.
6. Define PII-free logging/metrics sufficient for triage.
7. Simulate auth outages and DB timeouts; never drop tenant filters or retry as broader queries.
8. Write a review checklist for adding a new frontend filter/sort field.

### Exercise 14 — Query Budgets and Security Benchmarking

Under 500 requests/s with several large tenants:

1. Choose page size, filter count, timeout, and concurrency budgets.
2. Benchmark indexed MongoDB equality vs. broad regex.
3. Benchmark Neo4j 1-hop vs. 3-hop over supernodes.
4. Evaluate Cassandra hot partitions when querying by tenant.
5. Measure Redis keyspace cardinality/cache growth across diverse query inputs.
6. Track query plans, p95/p99 latency, and rejection rates.
7. Verify resource limits **never strip security predicates** during optimization.
8. Write a runbook for spikes in query timeouts and input validation errors.

### Exercise 15 — Reviewing a Pull Request

A PR adds dynamic filtering:

```java
String field = request.getParameter("field");
String value = request.getParameter("value");
var mongoFilter = Filters.eq(field, value);
String cypher = "MATCH (n:" + field + ") WHERE n.name = $name RETURN n";
String cql = "SELECT * FROM " + field + " WHERE name = ?";
String redisKey = request.getParameter("key");
```

1. Pinpoint where values are bound yet structure remains unsafe.
2. Rewrite using field enums and per-datastore query templates.
3. Require principal/tenant policies on all read paths.
4. Add limits and output projections.
5. Propose tests for structural choices and cross-tenant isolation.
6. Explain why "the developer used `Filters.eq`" is insufficient to approve the PR.
7. Write concise, actionable code-review comments beyond "sanitize input."

## 24. Self-Check Questions

1. How does NoSQL injection differ from SQL injection in syntax, and how are they identical in principle?
2. What does "input data becomes an operator" mean in MongoDB?
3. Why is an email `String` containing `$ne` **not injection by itself** when passed properly as a literal?
4. What is dangerous about an API accepting `Map<String,Object>` and using it directly as a MongoDB filter?
5. Why do `Document.parse(requestRawJson)` and `Filters.eq("email", emailString)` establish different security boundaries?
6. Does MongoDB use bind markers like CQL, or primarily typed BSON query builders?
7. Why does `Filters.eq(fieldName, value)` not automatically protect a caller-chosen `fieldName`?
8. Are there legitimate cases where users send JSON objects **as data**? What must still be protected?
9. Why does Spring Data `@Query` parameter binding differ from `BasicQuery(rawUserJson)`?
10. How does a user-controlled SpEL source differ from a value placeholder?
11. Why should public APIs reject raw `$or/$expr/$where`?
12. Should all dollar signs and quotes be banned from product titles? Why or why not?
13. How can a properly bound regex parameter still violate business intent?
14. Why can complex regexes cause resource exhaustion even without breaking query syntax?
15. When should you use literal prefix search vs. a full-text search engine?
16. Why must users never supply raw `$set/$inc/$unset` update documents?
17. What does optimistic concurrency with `revision` protect that parameterization does not?
18. Besides data leakage, what risks arise from caller-chosen aggregation pipelines?
19. Is a filter stored in a database still untrusted input when re-run by a scheduler?
20. How do Cypher `$parameter` bindings in the Neo4j Java Driver differ from Cypher string concatenation?
21. Why can a parameterized query still suffer IDOR/cross-tenant access?
22. Can node labels/relationship types always be replaced by value placeholders in all Neo4j versions?
23. When callers choose graph depth, what controls are needed beyond parameterization?
24. Why does `MERGE` fail to guarantee business-entity uniqueness without constraints?
25. How can a plugin procedure accepting dynamic query strings alter the threat model?
26. How do Cassandra `PreparedStatement` and `BoundStatement` separate structure and values?
27. Why cannot a CQL bind marker represent an arbitrary table name?
28. Why can a CQL query lacking a partition key or using `ALLOW FILTERING` cause an availability incident?
29. When CQL LWT returns network success, does it always mean the `IF` condition applied?
30. Does `CqlSession.executeAsync` change injection protection compared to synchronous execution?
31. How do typed Redis commands handle string data differently from hand-built raw Redis protocol?
32. Why can accepting full Redis keys from HTTP callers leak other tenants even without parser injection?
33. Which components should construct a Redis key namespace?
34. Which routing constraints can Redis Cluster hash tags affect?
35. Why is exposing `KEYS` on public endpoints dangerous for both resources and data exposure?
36. Why is a constant Redis Lua script safer than source built by concatenating input?
37. What problem does `KEYS`/`ARGV` solve, and what does it not solve?
38. Does `EVALSHA` make an unsafe script source safe?
39. Do query syntaxes in Redis modules/Search/JSONPath require separate review?
40. How do validation, parameterization, authorization, and least privilege differ?
41. Should `tenantId` come from an authenticated principal or the client body?
42. When an auth service fails, should queries fail closed or drop the tenant filter?
43. Why cannot UI-hidden buttons replace backend authorization?
44. When a DTO uses an enum sort field, does the backend still need limits and timeouts?
45. If a query returns only three fields, does that prove the user is authorized to read the record?
46. How can authorizing against stale Redis/search/Neo4j projections leak data?
47. Why do mock-only tests fail to prove BSON/Cypher/CQL are actually bound properly?
48. What must an integration test prove for inputs containing quotes and JSON-like text?
49. Why keep query-template IDs instead of raw sensitive inputs in logs?
50. When reviewing a PR with dynamic filters, where must **field/operator allowlists** be checked?

## 25. Implementation Checklist and Conclusion

### 25.1. Flow for Building a Safe Query

```mermaid
flowchart TD
    A[Untrusted input enters Java API] --> B[Strict DTO parsing and type checking]
    B --> C[Validate length, range, enum, list size]
    C --> D[Resolve authenticated principal/tenant]
    D --> E[Authorize action, object, fields]
    E --> F[Choose reviewed query template/allowed AST]
    F --> G[Bind typed values]
    G --> H[Enforce query budget + DB privileges]
    H --> I[Execute on intended datastore]
    I --> J[Project allowed output + audit]
```

Every error branch across validation, authorization, and query timeouts must have defined behavior: **reject or fail closed**, never silently dropping predicates to make a query "succeed."

### 25.2. General Checklist for Java APIs

| Question | Technical Evidence |
|---|---|
| Do requests use typed DTOs rather than raw query bodies? | Controller/request schemas |
| Are wrong JSON types/unknown fields rejected? | Integration tests, deserializer config |
| Do values have domain validation/bounds? | Bean Validation + business checks |
| Where do security principals and tenants originate? | Auth layer, membership/resource checks |
| Can callers select raw collections/tables/keyspaces/labels/scripts? | No; enum/template allowlists |
| Are any strings concatenated into query/command sources? | Static analysis + code review |
| Are query values bound/encoded per engine? | Real driver integration tests |
| Are field/operator/sort/label choices allowlisted? | DSL/enum mappings and regression tests |
| Are results and resources bounded? | Limits, timeouts, rate-limits, explain/benchmarks |
| Are outputs minimized to permitted fields? | Projection/DTO tests |
| Are credentials least-privilege? | DB role/ACL tests |
| Are networks authenticated and TLS properly configured? | Connection config/secret rotation |
| Do errors/logs avoid leaking queries/values/secrets? | Redaction tests/security audits |
| Do auth/policy outages fail closed? | Fault injection |
| Are stored/scheduled filters revalidated? | Second-order injection tests |

### 25.3. Per-Datastore Checklist

| Store | Mandatory Review Items |
|---|---|
| **MongoDB** | No user-supplied raw JSON filters/updates; typed `Filters`/`Criteria`; fixed/allowlisted field paths and operators; literal/bounded regexes; reviewed aggregation stages; tenant predicates |
| **Spring Data MongoDB** | Proper `@Query` parameter binding; no user-defined SpEL/query sources; no `BasicQuery(raw JSON)`; projections and authorization |
| **Neo4j** | Cypher `$parameters` for values; static templates/allowlisted dynamic labels/types; traversal bounds; uniqueness/tenant checks; procedure permissions |
| **Cassandra** | `PreparedStatement`/`BoundStatement`; static keyspace/table/column choices; proper partition keys; LWT results; rate/timeout budgets |
| **Redis** | Typed commands; namespaces from trusted tenants; encoded key segments; no arbitrary commands/keys/scripts; `KEYS`/`ARGV` with static Lua; ACL/TTL/size limits |
| **Cross-store** | Never use stale projections for strict authorization; explicit source identities and business invariants; never turn stored events into query fragments |

### 25.4. Principles to Remember

1. **Trusted code dictates query structure; input is strictly values in permitted positions.** In MongoDB this means typed BSON ASTs, in Neo4j Cypher parameters, in Cassandra prepared CQL bindings, and in Redis typed commands and `KEYS`/`ARGV` for fixed scripts.
2. **Never confuse values with identifiers or operators.** Parameterization does not protect caller-chosen field names, labels, table names, command names, or query fragments.
3. **Target validation deliberately rather than stripping characters.** Strings containing quotes, `$ne`, or Unicode can be completely valid; what matters are type, range, and bind position.
4. **Authorization is separate from injection prevention.** A properly bound query missing tenant/ownership guards still leaks data.
5. **Scripts, regexes, aggregations, and graph traversals are powerful languages/operations.** Never open raw syntax on public APIs; enforce allowlists and performance limits.
6. **Never trust data merely because it sits in the database.** Saved filters, event payloads, and cache values must be revalidated before shaping queries.
7. **Least privilege and resource budgets contain bug impact.** If credentials hold admin rights and APIs lack quotas, a small bug escalates into a major incident.
8. **Test real semantics.** Verify operator-looking data stays literal, wrong types reject, cross-tenant access fails, query budgets apply, and logs emit no secrets.

**Conclusion:** In Java applications accessing MongoDB, Redis, Cassandra, and Neo4j, preventing NoSQL injection cannot be reduced to string escaping or blocking a few special characters. Sound design **separates data from commands from the start**, parses HTTP inputs into typed DTOs, chooses **controlled query/command templates**, binds values through official APIs, restricts all dynamic structure with allowlists, and enforces tenant/resource authorization. Combined with **least privilege, query budgets, output minimization, redacted audits, and integration tests** on actual datastores, the application lets legitimate data pass unscathed while preventing inputs from altering operators, permissions, or unintended command effects.
