# NoSQL injection

## 1. Not using SQL does not mean there is no injection

NoSQL injection occurs when untrusted data is placed in a position where it can control the structure or behavior of a query operation. Input that should only be a search value instead becomes an operator, expression, field name, code fragment, or part of the execution structure.

In security requirements design, the crucial question is: **who is authorized to determine the meaning of the operation sent to the database?** Clients may choose values and published search features; that does not implicitly grant clients permission to send the database's native query language.

This lesson uses MongoDB as a concrete example because filter structures make the boundary between data and instructions easy to observe. Do not infer that every NoSQL system shares the same operators, drivers, or exploitation mechanisms. For another system, you must identify its syntax, APIs, and the places where data could be interpreted as instructions for that specific system.

A verifiable requirement is:

> Every entry point accepting untrusted data must map inputs onto a server-defined set of query operations. Clients must not directly supply filters, update documents, pipelines, or executable expressions. Field names, operators, and access scopes must be controlled by the server; values must be schema-validated before being passed to a query builder.

This requirement must be demonstrated across APIs, asynchronous jobs, saved filters, and administrative tools sharing the same data access privileges, not solely on a single search form.

## 2. Distinguishing values, operators, and permission scopes

Suppose an order lookup API accepts a customer reference and status:

```json
{
  "customerRef": "cust-example-042",
  "status": "PAID"
}
```

The intended contract is comparing two validated values against fixed fields. If the API accepts an object where a string is expected and passes it directly as a query condition, the meaning can change.

The following synthetic test example replaces a string with an object:

```json
{
  "customerRef": {"$ne": null},
  "status": "PAID"
}
```

In an unsafe MongoDB filter, the structure `{"customerRef": {"$ne": null}}` is a different query condition from searching for a specific customer reference. MongoDB documentation describes the specific risk of objects replacing scalars when converting unvalidated JSON to BSON. See [MongoDB — Validate Untrusted Input Before Converting JSON to BSON](https://www.mongodb.com/docs/drivers/client-libraries-best-practices/#validate-untrusted-input-before-converting-json-to-bson).

A common confusion is thinking a string containing `$`, `{`, or `}` automatically becomes an operator. Risk depends on where and how the value enters the operation. A string kept strictly as a string in an equality condition differs from an object used as a query document or a string re-parsed into a filter.

| Component | Who should decide in the illustrative API? | Example |
|---|---|---|
| Search value | Proposed by client, validated by server | Customer reference to find |
| Database fields | Server | `customerRef`, `status` |
| Operators | Server | Equality for customer reference |
| Tenant and data scope | Server from verified permission context | Tenant the principal is permitted to read |
| Sort, projection, and limits | Server defines selection set | Sort by time, capped at defined maximum results |
| Pipeline or executable code | Not within ordinary client submission rights | Do not accept an arbitrary MongoDB pipeline |

Input validation does not replace authorization. A filter built safely against injection can still read unauthorized data if it lacks tenant conditions or resource permission checks.

## 3. Paths that commonly break the boundary

### 3.1. Using the raw request as a query

The following Java pattern illustrates a design to avoid if the body is controlled by the caller:

```java
// Do not use this pattern for untrusted bodies.
Document filter = Document.parse(requestBody);
collection.find(filter);
```

The issue is not whether the parser succeeds or fails at reading JSON. The issue is granting the entire caller-submitted structure control over the filter. Parsing into a BSON object does not mean that object satisfies the endpoint's schema.

Another variant is the server creating the outer filter itself but copying child objects from the request into condition positions. Outwardly, the server appears to be “using a query object,” yet the client can control the inner structure.

### 3.2. Concatenating strings then parsing or re-evaluating

If the server concatenates data into a filter JSON string, delimiters and syntax can alter the structure after parsing. If the server also evaluates strings as code, the risk surface expands beyond ordinary queries.

The countermeasure is building operations using structured APIs with defined value slots. Still, value types and structurally significant parameters must be checked. Do not merely shift the problem from string concatenation to a builder function accepting arbitrary objects.

OWASP emphasizes that query objects do not automatically prevent operator injection when untrusted values remain objects. This recommendation goes alongside checking scalars and rejecting raw query JSON from clients. See [OWASP — NoSQL Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/NoSQL_Security_Cheat_Sheet.html#prevent-nosql-injection).

### 3.3. Letting clients choose field names, sort, or update paths

An API that takes `field`, `operator`, and `value` and directly uses all three as database structure grants broader control than a simple search form. Having `value` as a string does not protect `field` or `operator`.

Similarly, a profile update API should not accept an entire update document. The server must select editable attributes and build the corresponding operation, rather than letting the request dictate administrative fields, nested paths, or update types.

Projection is also an output data decision. Letting the client request arbitrary fields can expose sensitive attributes even when the search condition is completely sound.

### 3.4. Re-parsing stored data

A filter stored in the database does not automatically become trusted data. If a user once controlled its contents, a report export job reading and interpreting it back into a query can still cause injection later.

The design must preserve provenance: who can create, who can edit, which schema version was validated, and which consumption step is authorized to interpret it. Data having passed through storage is not evidence that it can be executed as a database operation.

## 4. Turning defensive goals into an input contract

An order search endpoint can define a contract as follows:

| API field | Type and constraints | Server-owned mapping |
|---|---|---|
| `customerRef` | Required string, non-blank, bounded length | Equality on `customerRef` field |
| `status` | One published enum value | Equality on `status` field |
| `sort` | `CREATED_ASC` or `CREATED_DESC` | Fixed set of sort fields |
| `limit` | Integer within defined range | Result count limit |
| Other fields | Rejected per endpoint policy | Not copied into filter |

Tenant is not among the fields the client can decide on its own. If the API features tenant selection for multi-tenant users, the proposed value must be checked against permissions before constructing the scope; do not use it straight from the body as an already-verified fact.

The contract must also specify:

- Whether `null`, arrays, or objects are accepted in place of scalars.
- Whether missing fields broaden the query, and whether that matches business intent.
- Whether coercing objects or numbers to strings is permitted.
- How duplicate field names are handled by the parser.
- Whether any layer automatically decodes or re-parses values after validation.
- Whether HTTP JSON, query parameter, message, and file input formats carry identical semantics.

Do not let the parser silently construct objects from nested query parameters if the endpoint only accepts strings. Input must be checked after actual parsing, because the same wire representation can yield different types depending on framework configuration.

### Rejecting out-of-contract structures

Under the contract in the table above, `customerRef` as an object must be rejected before calling the database. Do not “sanitize” by stripping keys starting with `$` and continuing with an empty object. That operation can alter semantics or drop a mandatory filter condition.

A normal string containing operator-like characters must be handled per the field's schema and published search semantics. Do not apply a generic character denylist across all data and treat it as the primary defense. A denylist can both miss dangerous structures and reject valid data.

## 5. Keeping access scope independent of user conditions

Let `S` be the server-established scope and `U` be a valid search condition the user is allowed to choose. Results must satisfy:

```text
S AND U
```

If the endpoint supports multiple alternative conditions, grouping must be preserved:

```text
Matches scope goal: S AND (U1 OR U2)
Not equivalent:     (S AND U1) OR U2
```

In the second expression, a record matching `U2` might not need to satisfy `S`. This is an authorization design flaw even when every operator is created by the server using a builder.

Do not merge two maps in a way that lets client data overwrite `tenantId` or protective conditions. Also avoid fallback paths where “an invalid filter searches everything.” Filter construction errors must result in controlled rejection, not scope expansion.

Scope must exist across count, export, detail view, update, and delete queries if they share authorization constraints. Protecting only the list endpoint while omitting the condition on the count endpoint can still leak out-of-scope information.

In real systems, tenant alone may not suffice to determine full permissions. Owner, group, data classification, or operation-specific permissions may also be needed. Scope in this example is only one part of an authorization model, not a conclusion that adding `tenantId` solves all access control.

## 6. Query builders are helpful, not policy decision makers

The MongoDB Java driver provides `Filters` to build conditions such as `eq` and `and`, returning `Bson` objects. This helps code explicitly specify fields and operations rather than concatenating query strings. See [MongoDB Java Driver — Filters Builders](https://www.mongodb.com/docs/drivers/java/sync/current/builders/filters/).

Driver documentation also notes that builders do not automatically sanitize passed-in data. Therefore, the application must still verify types, fields, and permitted operations before calling the builder. See [MongoDB Java Driver — Builders, Input Validation](https://www.mongodb.com/docs/drivers/java/sync/current/builders/#overview).

Do not pass an entire `Document` received from a request into a slot meant to be a string simply because a library overload or generic type allows compilation. A broad Java type does not imply broad permitted business semantics.

MongoDB documentation distinguishes explicit equality from certain implicit matching forms and recommends explicit `$eq` for user-supplied input. This is why understanding exact filter semantics matters, not just checking whether input is valid JSON. See [MongoDB Manual — `$eq`, Security Implications](https://www.mongodb.com/docs/manual/reference/operator/query/eq/#security-implications).

In the illustrative design, the server passes only validated string values into fixed equality checks. It does not accept regex objects, query documents, or operator names in those positions.

## 7. Java example: building a query from a narrow command

The example uses Java 17 and MongoDB Java Sync Driver APIs. It illustrates query construction, without configuring connections or implementing a full authorization system.

The upstream ingestion layer must schema-validate JSON: do not coerce objects to strings, reject unknown fields, and do not turn a query document into `SearchInput`. `AccessScope` must be created by the server-side authentication and authorization flow; do not bind this record from the request body.

```java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.conversions.Bson;

public final class OrderSearchQueries {

    private OrderSearchQueries() {
    }

    public enum OrderStatus {
        OPEN,
        PAID,
        CANCELLED
    }

    public enum SortMode {
        CREATED_ASC,
        CREATED_DESC
    }

    public record AccessScope(String tenantId) {
    }

    public record SearchInput(
        String customerRef,
        OrderStatus status,
        SortMode sort,
        int limit
    ) {
    }

    public record QueryPlan(Bson filter, Bson sort, int limit) {
    }

    public static QueryPlan build(AccessScope scope, SearchInput input) {
        if (scope == null
                || scope.tenantId() == null
                || scope.tenantId().isBlank()) {
            throw new IllegalStateException("ACCESS_SCOPE_REQUIRED");
        }

        if (input == null
                || input.customerRef() == null
                || input.customerRef().isBlank()
                || input.customerRef().length() > 64
                || input.status() == null
                || input.sort() == null
                || input.limit() < 1
                || input.limit() > 100) {
            throw new IllegalArgumentException("INVALID_SEARCH_INPUT");
        }

        Bson filter = Filters.and(
            Filters.eq("tenantId", scope.tenantId()),
            Filters.eq("customerRef", input.customerRef()),
            Filters.eq("status", input.status().name())
        );

        Bson sort = switch (input.sort()) {
            case CREATED_ASC -> Sorts.ascending("createdAt", "orderId");
            case CREATED_DESC -> Sorts.descending("createdAt", "orderId");
        };

        return new QueryPlan(filter, sort, input.limit());
    }
}
```

The limits of 64 UTF-16 units for customer reference and a maximum of 100 results are illustrative endpoint choices. Real systems must choose limits based on business needs and resource budgets; these numbers are not universal standards.

The repository can apply the result at the known driver positions:

```java
// plan is created by OrderSearchQueries.build after control gates.
collection.find(plan.filter())
    .sort(plan.sort())
    .limit(plan.limit());
```

This call does not yet cover projection, timeout, pagination, or response mapping. Those requirements must be added in the actual repository and API. Do not return every field of a document solely because the filter was safely built.

Protective points in the design are:

- Fields and operators are chosen in code, not derived from arbitrary request strings.
- Search values are narrowly typed before entering the builder.
- Tenant is a mandatory condition taken from a verified scope.
- Sort chooses only between two predefined structures.
- There is no JSON concatenation or re-parsing of `customerRef` into a query.
- Missing scope or invalid input results in an error; never replaced with an empty filter.

A record named `AccessScope` does not make the data inside it trusted. If the HTTP layer binds `tenantId` from the request body into the record and passes it here, the scope-source requirement is violated even though the filter-building code is unchanged.

Similarly, checks inside `build` do not replace schema validation at the entry point. It cannot detect that the client originally sent an object if a binder coerced that object into a string. Integration tests must verify the entire path from message to command.

## 8. If business needs require advanced filters

Do not turn the requirement “users select search conditions” into “users submit raw MongoDB queries.” A narrow domain language can be designed instead, for example:

```json
{
  "conditions": [
    {
      "field": "createdAt",
      "operation": "AFTER",
      "value": "2026-01-01T00:00:00Z"
    }
  ]
}
```

This is still untrusted input. The server must define:

- Which fields can be searched, sorted, or exported according to the principal's permissions.
- Which operations are valid for each field and its value type.
- Number of conditions, nesting depth, elements per list, and value length.
- Permitted AND/OR relationships and how mandatory scope is kept outside user conditions.
- How a validated node is translated into a server-created structure.
- Policy for empty conditions, conflicting conditions, or unsupported conditions.

Do not map `operation` by prepending `$` and turning it directly into a database operator. Use a server-owned finite mapping table or branch, with separately validated data types.

If a filter is saved, store the schema version and owner metadata per the permission model. When read back, current permissions and compatibility must be checked before execution. A user who once had permission to read a field does not necessarily still hold that permission when a report runs later.

Advanced search privileges are also a capability that can incur cost or infer information. Allowing users to search by a field does not imply they are permitted to receive that field's value in the projection, and vice versa.

## 9. Regex, scripting, and resource limits

### 9.1. Do not turn text search into an unintended regex language

If the contract is searching for a literal string or prefix, do not pass that string directly as a regex merely for implementation convenience. Doing so lets users control search semantics beyond the published capability.

If a feature genuinely needs regex or a search language, specify it as a distinct capability: who may use it, which syntax is accepted, cost limits, execution time, result caps, and cancellation behavior. Input length limits do not prove every expression has acceptable cost.

A query returning few results can still consume substantial resources finding them. Hence, `limit` caps output, not total query cost. Indexes, execution plans, and budgets must be evaluated for permitted query patterns.

### 9.2. Do not accept executable code from users

Do not place user input into database-side JavaScript function bodies or expressions. MongoDB recommends using standard operators instead of building code from input, and disabling server-side scripting when the application does not require it. Configuration options must be verified against the actual deployment. See [MongoDB — Restrict Server-Side JavaScript Execution](https://www.mongodb.com/docs/drivers/client-libraries-best-practices/#restrict-server-side-javascript-execution).

Disabling scripting does not eliminate operator injection or scope bugs. A plain equality query or comparison operator is enough to leak data if the server lets clients alter conditions outside their permissions.

### 9.3. Limits must cover the entire flow

Requirements may need to cap body size, JSON depth, condition count, list element count, records per page, processing time, and concurrent queries. Chosen values must align with the system's availability and resource targets.

Have no unbounded fallbacks on timeouts or parser errors. A dependency failure must not drop conditions, fall back to a full scan, or issue a broader alternative operation.

## 10. Supplementary defense layers and their limitations

The application's database account needs permissions commensurate with business operations. A read-only service should not hold administrative privileges or rights to modify unrelated data. This reduces blast radius when a flaw occurs, but it cannot fix a query reading outside a user's scope if the service account itself can read broad data.

Collection-level schema validation helps protect stored document structure. MongoDB documentation describes checking inserts and updates per configuration; this is not a per-request query contract validator. See [MongoDB Manual — Schema Validation](https://www.mongodb.com/docs/manual/core/schema-validation/).

Accordingly, stored data schemas do not replace request schemas. A collection may contain only valid documents, yet an altered filter can still select the wrong set of documents.

TLS, network access restrictions, secret management, and admin interface protection are also needed per the threat model. They protect other surfaces, not grant input the right to control query structure.

A WAF or character-matching rules can help detect certain anomalous patterns. A payload being blocked by a WAF should not be used as proof that every sink in the application is safe. Import flows, consumers, or stored data might not traverse that same layer.

## 11. Verifiable security requirements set

The IDs below are an illustrative design and must be tied to the specific product's entry points and database operations.

| ID | Requirement | Acceptance evidence |
|---|---|---|
| NOSQL-01 | Every endpoint and consumer has a schema of permitted fields, types, and structures | Input contract, parser/binder configuration, and wrong-type tests |
| NOSQL-02 | Do not pass client-controlled raw filters, update documents, pipelines, or executable code to the driver | Trace sinks and inspect flows from input to operation |
| NOSQL-03 | Field names, operators, sorts, projections, and collections are chosen by the server from a permitted set per function | Mapping tables and test cases sending out-of-set choices |
| NOSQL-04 | Values are type-checked before query construction; values are not re-parsed into executable structures | Tests with objects replacing scalars and query-like strings |
| NOSQL-05 | Mandatory permission scope is established by the server and cannot be overwritten or bypassed via grouping | Multi-tenant, OR, duplicate-field, and count/export path tests |
| NOSQL-06 | Regex or expression languages exist only with explicit requirements, permissions, and separate budgets | Feature inventory, limits, and cost checks under permitted patterns |
| NOSQL-07 | Malformed input or filter construction failure does not result in a broader query | Failure scenarios and observation of actual operations sent to the database |
| NOSQL-08 | Saved filters are checked against schema, provenance, and permissions at time of use | Store-then-rerun, permission-change, and schema-version-change scenarios |
| NOSQL-09 | Operations bound input, output, and resources according to defined budgets | Limit checks, timeouts, and cancellation behavior results |
| NOSQL-10 | Responses and logs do not leak raw queries, credentials, or unauthorized data | Inspection of error branches, diagnostics, and exported reports |
| NOSQL-11 | Database privileges and execution feature settings suffice only for business needs | Privilege policies and tests of out-of-scope operations |

Each requirement needs a specific owner and scope. The API team owns schemas; the application team owns operation construction; the data or platform team owns database privileges and configuration; the testing team verifies effectiveness across layers.

The sink inventory should include both reads and writes. A place without direct search queries can still ingest dangerous structures via updates, reporting jobs, or bulk filters.

## 12. Designing test data and acceptance scenarios

Execute scenarios only in authorized environments with synthetic data. Two tenants A and B can be created, each with distinctly marked orders. Within tenant A, create both matching and non-matching records to test whether a query expands even within the same tenant.

| Scenario | Expected outcome in illustrative endpoint |
|---|---|
| Schema-compliant request | Returns exact permitted records, honoring conditions and limits |
| `customerRef` is an object with operator keys | Rejected at boundary, not converted into a database condition |
| `customerRef` is an array or `null` | Rejected per schema, search condition not dropped |
| `status` is an object instead of enum | Rejected, structure not put into query |
| Extra `filter`, `pipeline`, or `tenantId` fields sent | Rejected per contract, not copied into operation |
| String containing query-like text | Handled as literal if schema permits, or rejected per field rules; structure unaltered |
| Unpublished sort or field sent | Rejected, not used as database field name |
| Duplicate field names in one object | Handled per defined parser policy, no divergent interpretation across layers |
| OR conditions in advanced features | All results remain within mandatory scope |
| Missing scope or unauthorized scope | Does not run broad query or fall back to a default tenant |
| Invalid filter or dependency error | Does not fall back to an empty filter |
| User-saved filter rerun by worker | Required schema and permissions still applied; not trusted because stored |
| Input or condition list exceeds limits | Controlled rejection, no unbounded cost |
| Corresponding count, export, or update path called | Does not bypass scope merely by using another endpoint |

Returning an error is not sufficient proof that no query ran. In the test environment, inspect the sink or use corresponding verification tools to confirm no dangerous operation was sent before the error response appeared.

A valid control request is also needed. An implementation rejecting all requests will not leak data, yet fails functionality. Good evidence must show that valid data is processed properly and unauthorized structures cannot expand privileges or query semantics.

For permitted filter options, the generated BSON structure and actual result set can be inspected. Comparing only display text of queries can mislead across equivalent representations; what must be protected are operators, fields, grouping, value types, and scope.

If operations must be captured for testing, use synthetic data and appropriate access controls. Do not enable logging of all production queries solely to prove absence of injection, as filter values may contain personal data or sensitive information.

## 13. Error responses and incident investigation

The API can return a stable code like `INVALID_SEARCH_INPUT` along with a request ID and controlled field path. Do not expose raw parser or database exceptions externally; exceptions can contain queries, collection names, internal paths, or input data.

Logs should suffice to identify the endpoint, schema violation type, server-defined operation pattern, and scope per data policy. Logging raw bodies or credentials is unnecessary to know that an object was sent in a scalar field.

Indicators warranting investigation may include spikes in type errors, requests for unpublished fields, or many queries hitting resource budgets. These are signals, not automatic proof that every such request is an attack; determinations must tie to context and authoritative data.

When an injection path is discovered, assess the scope of alterable operations, accessible data, and database account privileges. Fix the query construction site and add regression checks; also audit sinks sharing the same input mapping pattern. Do not treat blocking one specific operator as having addressed all variants of the design flaw.

## 14. Misconceptions and applied exercise

| Misconception | What to re-verify |
|---|---|
| “NoSQL doesn't use SQL so there's no injection” | Does data control the operation's structure or expressions? |
| “JSON parsed successfully means input is safe” | Syntactically valid input may still be an out-of-contract query |
| “Using objects or builders is enough” | Are fields, operators, and child objects controlled by the client? |
| “Just forbid the `$` character” | Are schemas, types, and all control positions restricted? |
| “Disabling JavaScript eliminates all risk” | Operator injection and scope flaws can still exist |
| “The database has a schema” | Stored data schema differs from the application's query contract |
| “Having tenant in the query is enough” | Do grouping and fallback paths allow escaping scope? |
| “Returning only 20 records keeps queries light” | Are pre-return search and filter costs bounded? |

A reporting service allows users to save filters as JSON. The save API validates that JSON is valid without validating fields or operators. A report export worker later parses the JSON back into a filter, adds tenant via map merging, and sends it to the database using an account with read access across all tenants.

Perform the following on this design:

1. Identify boundaries where data is granted control over operations.
2. Propose a business schema for filters instead of accepting raw database queries.
3. Describe how mandatory scope is constructed and preserved when OR groups exist.
4. Write one requirement for saved filters and one requirement for worker privileges.
5. Design test data covering two tenants and control records within the same tenant.
6. State evidence showing errors do not cause broader exports or sensitive query logging.

The outcome must be a contract governing query control, not merely a character replacement function. NoSQL injection is effectively defended against when the server retains operation structure, values are strictly type-checked, and every execution path remains bound by verified permission scopes.
