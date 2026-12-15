# NoSQL injection surface: identifying and preventing query injection

NoSQL refers to non-relational database management systems commonly used for JSON/BSON documents, key-value pairs, graphs, or columnar data. Applications may use NoSQL to store user profiles, orders, sessions, events, configurations, or analytics data. When an API receives JSON from a client and passes it directly into a query filter, operator, expression, or aggregation pipeline, input data can alter the meaning of the query. This is a form of **NoSQL injection**.

NoSQL injection occurs when untrusted data is interpreted as part of query structure or logic rather than solely as a data value. Impacts can include authentication bypass, out-of-scope data reads or modifications, document deletion, cross-tenant access, increased database load, or expression execution in configurations that support that capability. A syntactically valid query can still be wrong in terms of authorization and business logic.

In module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, NoSQL query construction points must be treated as part of the input attack surface. Reviews must identify data sources, parsing layers, query construction points, database account privileges, tenant boundaries, APIs capable of triggering data operations, and monitoring for anomalous queries. The goal is to reduce the ability of external data to alter query structure while limiting blast radius if an endpoint or workload is compromised.

## 1. NoSQL and injection contexts

NoSQL is not a single product or query language. Different systems have different data models and query mechanisms:

| Database family | Data model | Areas to review |
|---|---|---|
| Document database | JSON/BSON documents queried by field/operator | Filters, operators, update documents, aggregation pipelines, and data types |
| Key-value store | Values looked up by key | Key control, namespaces, tenant prefixes, commands, and access permissions |
| Wide-column store | Tables/column families and partition keys | Query statements, partitions, filters, read/write permissions, and scan limits |
| Graph database | Nodes, edges, and traversals | Query language, variables, labels, relationships, traversal depth, and graph permissions |

Different products have their own APIs, syntaxes, and protection mechanisms. The examples below use a document database with MongoDB-style query syntax for illustration. Do not apply operator names or sample code verbatim to other systems; consult the official documentation of the driver, database, and framework in use.

NoSQL injection commonly arises when an application:

- Converts an entire client-sent JSON object into a query filter.
- Allows clients to supply operator names, fields, sort expressions, or aggregation stages.
- Concatenates strings from input into a query language or expression.
- Uses loose type checking where a string, array, or object is interpreted differently than intended.
- Maps a request directly into a document or update object without an allowlist.
- Builds queries based on client-asserted IDs, tenants, or permissions.
- Runs queries under a database account with privileges broader than the endpoint requires.

NoSQL is not inherently safer than SQL. Parameterization, query builders, and ODMs help reduce errors, but can still be misused if query structure is client-controlled or resource permissions are not checked.

## 2. Common types of NoSQL injection

### 2.1. Operator injection in document queries

In document databases, a query filter is typically an object containing fields and operators. For example, an account lookup query might look like:

```javascript
db.users.findOne({
  email: "mai@example.test",
  status: "active"
});
```

If an API accepts an arbitrary object for the `email` field and places it into the filter, the caller can send an object value containing an operator instead of an email string. As a result, the query can take on a meaning different from what the endpoint intended.

Example of an input shape that must be treated as invalid for a scalar email field:

```json
{
  "email": {"$ne": null}
}
```

If an endpoint expects an email, it should reject objects and accept only strings with appropriate format and length. Do not pass caller-supplied objects into a query filter.

### 2.2. Injection through authentication conditions

A common design mistake is building a login query by using the raw request object as a filter:

```javascript
// Unsafe pattern: do not use the request body as a query filter.
const user = await users.findOne(req.body);
```

A login endpoint only needs specific fields, such as email and password. If the body is used as-is, callers can supply extra fields or operator objects that alter conditions. The proper design is to validate the type and value of each field, look up the account by a normalized identifier, and verify the password using appropriate password hashing.

Do not let the database decide login solely by evaluating a client-controlled filter object. The authentication flow must follow explicit steps: identify the account, check account status, verify the password, apply MFA/risk policies, and issue a session/token only after all conditions pass.

### 2.3. Injection through update documents

A profile update API may receive JSON and pass it directly into an update operation. If callers are allowed to send update operators or arbitrary fields, they may modify server-managed attributes such as role, owner, tenant, payment status, or verification flags.

For example, an endpoint to change a display name should not use the entire request body as the update document. It should accept only a DTO with allowed fields, after which the backend constructs the update operation itself. Operators such as `$set`, `$unset`, `$inc`, `$rename`, or equivalent mechanisms must be determined by server-side logic, not taken directly from input.

### 2.4. Injection through aggregation pipelines

Aggregation pipelines can perform filtering, joining, grouping, calculations, and data transformations. If an API allows callers to send an entire pipeline or arbitrary stages, users can ask the database to perform operations beyond the endpoint's purpose, read other datasets, or consume massive resources.

Construct pipelines from server-defined components. Callers can provide validated filter values, date ranges, or allowlisted report options; they should not send arbitrary stages or expressions directly unless the product is explicitly designed for flexible querying.

### 2.5. Injection through sort, projection, and field paths

Parameters such as `sort`, `fields`, `select`, `include`, `groupBy`, or `filter` often appear harmless but can alter query structure. If an endpoint concatenates client-sent strings directly into field paths or expressions, sensitive field access, query errors, or expensive queries can occur.

Allowlist field names and sort directions. For example, an API may support sorting by `createdAt` or `displayName` with direction `asc`/`desc` and reject all other choices. Do not accept arbitrary paths such as `credentials.resetToken` or `billing.internalStatus` simply because the database supports querying nested fields.

### 2.6. Injection through data types and type coercion

JSON can represent strings, numbers, booleans, null, arrays, and objects. A field expected to be a string may be sent as an array or object. Frameworks or ODMs may automatically coerce types, ignore values, or interpret them according to varying rules.

For scalar fields, verify the exact type before building the query. Do not rely on automatic coercion to convert data into strings or numbers. Explicitly check `null`, missing fields, empty strings, single-element arrays, and objects. For ObjectId, UUID, or date/time types, parse with standard functions and reject malformed values prior to querying.

## 3. Trust boundaries and query data flow

NoSQL injection is often the result of multiple decisions across a processing pipeline. A common flow:

```mermaid
flowchart LR
    Client["Client / Partner"] --> Edge["API Gateway\nTLS, rate limit, size limit"]
    Edge --> Parse["JSON parser"]
    Parse --> Schema["Type + schema validation"]
    Schema --> Auth["Authentication + authorization"]
    Auth --> Builder["Server-side query builder"]
    Builder --> DB["NoSQL database"]
    DB --> Result["Response shaping / projection"]
    Result --> Client
    Builder --> Audit["Redacted query telemetry"]
```

At each step, determine which data comes from the caller, which is managed by the server, and which has been verified. A request may pass schema validation yet still request another tenant's resources. A query may be constructed safely yet execute under a database account with read access to the entire database. Therefore, preventing injection requires combining validation, authorization, query construction, and least privilege.

### 3.1. Questions to answer during mapping

- Which endpoints receive JSON and perform read, write, delete, or aggregation operations?
- Which fields are caller-controlled? Which are derived by the server from a session or access token?
- Are there code paths passing raw request objects into filters, updates, sorts, or pipelines?
- Does the ODM/driver automatically coerce types or interpret special operators?
- Under which database role does the query run, and which collections/databases can that role access?
- From which trusted source are tenant ID and owner ID obtained?
- Can results return sensitive fields beyond the endpoint's needs?
- Are there limits on execution time, record count, stage count, depth, and concurrency?
- Could logs record queries, credentials, or sensitive data?

### 3.2. Inventorying query construction points

In the inventory, beyond the API route, record the module or function building the query, operation type, involved collection/table/graph, owner, database role, schema, and services consuming the results. One endpoint may invoke multiple queries; one query builder may be shared by multiple endpoints. Capture sufficient relationships to assess impact when an input source changes.

## 4. Prevention via schema and type validation

Validation should occur before data is used to build a query. For each endpoint, define the exact allowed fields, data types, lengths, ranges, enums, and nested structures.

Example contract for an order lookup endpoint:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["orderNumber"],
  "properties": {
    "orderNumber": {
      "type": "string",
      "minLength": 6,
      "maxLength": 32,
      "pattern": "^[A-Z0-9-]+$"
    },
    "includeHistory": {
      "type": "boolean"
    }
  }
}
```

This schema permits only two defined fields. It does not allow callers to specify tenant, database operators, or arbitrary fields. The backend must still verify the caller is authorized to view the corresponding order.

Validation principles:

- Reject objects or arrays in fields defined as scalars.
- Reject unsupported fields or ignore them according to a documented compatibility policy.
- Limit string length, array element count, object depth, and request size.
- Validate numeric ranges and avoid ambiguous type coercion.
- Parse IDs/dates/enums using standard libraries and fixed rules.
- Normalize identifier data according to consistent rules before lookup.
- Avoid complex regexes or unbounded backtracking on large inputs.
- Do not allow clients to supply query operators merely because a schema permits a generic object.

`additionalProperties: false` works well for narrow endpoint contracts. For extensible APIs, create a separate extension object with its own namespace, schema, and limits rather than turning every object into a free-form query.

## 5. Server-side safe query construction

### 5.1. Use only validated values in query builders

Queries should be constructed from fixed structures in code and verified scalar values. Example with the MongoDB Node.js driver:

```javascript
// Accept only a validated string email.
const email = validatedInput.email;

const user = await db.collection("users").findOne(
  { email: email },
  {
    projection: {
      _id: 1,
      email: 1,
      passwordHash: 1,
      status: 1
    },
    maxTimeMS: 2000
  }
);
```

This example illustrates the backend building the filter itself, imposing a time limit, and retrieving only the fields needed for authentication. In a real application, do not return `passwordHash` in the response; use it internally only to verify credentials and omit it from external outputs. Configure projections and data permissions appropriately for each operation.

For login, after looking up the account, verify the password hash with an appropriate library, check account status, and evaluate other authentication factors. Do not build filters by passing the entire `req.body` to the database.

### 5.2. Do not let clients control operators

Avoid patterns like:

```javascript
// Unsafe: the client controls the filter structure.
const filter = req.body.filter;
const records = await collection.find(filter).toArray();
```

Instead, define in code the fields and operators the endpoint supports:

```javascript
const filter = {
  tenantId: authenticatedPrincipal.tenantId,
  status: validatedInput.status
};

const records = await collection
  .find(filter)
  .limit(validatedInput.limit)
  .maxTimeMS(2000)
  .toArray();
```

This example assumes `status` has been enum-checked and `limit` has been bounded. `tenantId` is obtained from the authenticated principal, not from the body. Collection names, fields, and operators are decided by the backend.

### 5.3. Allowlist sort and projection

If the API requires sorting, accept an enum value such as `createdAt` or `displayName` and map it to the database field in code. Sort direction should accept only `asc` or `desc`. Projections should be defined by the backend to exclude password hashes, tokens, secrets, internal fields, and unnecessary attributes.

Do not pass `sort`, `projection`, `select`, or `fields` objects directly from the request into the driver. A small allowlist keeps the API contract clear and easy to test.

### 5.4. Update using field allowlists

A profile update endpoint should build the update document from allowed fields:

```javascript
const update = {
  $set: {
    displayName: validatedInput.displayName
  }
};

await db.collection("users").updateOne(
  {
    _id: authenticatedPrincipal.userId,
    tenantId: authenticatedPrincipal.tenantId
  },
  update
);
```

In this example, the update operator and field are fixed by the backend; the caller cannot submit `$set`, `$inc`, `$unset`, `role`, or `tenantId`. For features with multiple fields, build per-action allowlists and enforce field-level permissions on sensitive fields.

### 5.5. Server-defined aggregation pipelines

Do not accept arbitrary pipelines from clients. If users select report filters, convert selections into validated values and insert them into fixed server-created stages. Restrict date ranges, group counts, result counts, stage counts, execution time, and permissions on source collections. For flexible reporting features, provide a bounded DSL rather than exposing the full query language.

## 6. Authorization and tenant isolation

A query free of injection can still leak data if authorization is missing. This must be verified separately in every NoSQL read/write API.

### 6.1. Tenant ID must come from trusted identity

In multi-tenant applications, tenant ID should be obtained from a verified session/access token or server-side mapping. Do not trust `tenantId`, `organizationId`, `ownerId`, or `accountId` in JSON to determine data scope if the caller is not permitted to select tenants freely.

Every read, update, or delete query must include the corresponding tenant condition or execute through a data access layer that automatically enforces tenant boundaries. Do not check tenant only in the UI or controller and omit it from the query.

### 6.2. Enforce permissions per operation

Define distinct permissions for read, create, update, delete, export, aggregation, and administration. An API key or user session authorized to read an object is not automatically authorized to modify or delete it. Enforce both object-level and field-level authorization.

### 6.3. Do not substitute unguessable IDs for authorization

ObjectIds, UUIDs, or random IDs make enumeration harder, but do not replace authorization. Users may obtain IDs through URLs, logs, emails, or sharing. Every request must verify the caller has permission on the referenced object.

## 7. Reducing database account privileges

If an application only needs to read certain collections, its database credentials should not hold database administration rights or access to all data. Least privilege limits damage when injection or application flaws occur.

Measures:

- Use separate database identities for services or feature groups with different trust boundaries.
- Grant read/write permissions only on required collections or databases.
- Separate migration, backup, and administration privileges from runtime credentials.
- Do not use root/admin accounts in production applications.
- Restrict privileges to create users, create indexes, alter schemas, run admin commands, or read system collections.
- Protect database credentials in a secret manager and rotate them per policy.
- Restrict network connectivity to the database to authorized workloads/subnets.
- Monitor anomalous queries and administrative actions.

Database roles should be audited periodically because privileges tend to accumulate over time. An endpoint using a safe query builder can still cause major impact if the database account has overly broad privileges and code execution is compromised.

## 8. Resource limits and preventing expensive queries

NoSQL injection does not only lead to unauthorized access. A request can trigger overly broad queries, expensive regexes, sorts on unindexed fields, multi-stage aggregations, or full collection scans. Impacts include latency spikes, CPU/memory exhaustion, queue backlogs, and denial of service.

Recommended controls:

- Limit request size, array length, filter count, and object depth.
- Limit page size and use appropriate cursor-based pagination.
- Enforce query timeouts (`maxTimeMS` or equivalent) and cancel queries on client disconnect where the driver supports it.
- Allowlist sort/filter fields and favor indexed queries.
- Avoid letting callers supply arbitrary regexes; if pattern search is needed, use bounded syntax, short lengths, and appropriate timeouts.
- Disable or restrict server-side database JavaScript execution if unneeded, per product guidance.
- Limit concurrency, request rate, and total work generated by a single client.
- Control aggregation pipelines, join/traversal depth, batch sizes, and returned results.
- Monitor query plans and slow queries via processes that do not expose data.

Do not assume `limit` alone provides sufficient protection. A query with a small limit may still scan or sort a large dataset before returning results. Examine execution plans, indexes, and actual cost.

## 9. Regex and query expressions

Some search APIs permit regexes or similar expressions. Caller-controlled regexes can cause heavy CPU consumption, especially with complex backtracking patterns or long fields. This is an input-driven risk even when it is not strictly query-structure injection.

If search functionality is required:

- Prefer full-text search or dedicated search engines.
- Limit query length and permitted characters.
- Escape metacharacters if the intent is a literal string search.
- Do not allow callers to submit arbitrary regexes or expressions unless explicitly designed and bounded.
- Use timeouts, rate limits, and query latency monitoring.
- Test with long inputs and potential backtracking patterns in test environments.

Server-side expression execution operators or features, such as JavaScript expressions in certain products/configurations, should be disabled or restricted if the application does not require them. Never pass client strings into database-executed expressions.

## 10. Errors, logging, and monitoring

Overly detailed database error messages can expose collection names, fields, indexes, document structures, query fragments, or product versions. APIs should return structured error codes rather than forwarding raw database exceptions to clients.

Example safe response:

```json
{
  "error": {
    "code": "INVALID_FILTER",
    "message": "Invalid search condition.",
    "requestId": "req_example_01"
  }
}
```

In internal logs, record metadata necessary for investigation:

- Request ID, endpoint, method, and timestamp.
- Authenticated caller/client ID, internal tenant ID, and authorization outcome.
- Operation/collection name at an allowed level, without logging full documents.
- Schema validation failure, field path, and normalized error category.
- Query duration, read/written record counts, timeouts, and limit status.
- Database role/service identity and application version when needed.
- Events for changes to permissions, indexes, configurations, and credentials.

Do not log passwords, API keys, session tokens, secrets, or entire sensitive documents. If query shape logging is needed, strip data values or use a query fingerprint designed so sensitive content cannot be recovered. Check redaction across drivers, ODMs, application logs, APM, traces, and database audit logs.

Signals to monitor:

- Increases in requests carrying object/array values in expected scalar fields.
- Repeated requests containing operators or fields outside the schema.
- Sudden spikes in query time, scanned document counts, or aggregation cost.
- Increased authorization failure rates or cross-tenant access attempts.
- Endpoints beginning to use unapproved sort/filter fields.
- Query timeouts, connection pool exhaustion, or database CPU spikes.
- A service identity accessing collections outside its baseline.
- Application accounts performing administrative actions outside their function.

Not every unusual field indicates an attack; it may reflect an outdated client or schema drift. Combine source, caller, frequency, impact, and recent changes for triage.

## 11. Inventorying the NoSQL query surface

The inventory must trace paths from inputs to queries and database privileges. The following fields can be used:

| Field | Content to record |
|---|---|
| Surface ID | Endpoint, consumer, or query builder identifier |
| Application/owner | Application and responsible team |
| Input source | Client, webhook, queue, import, or internal service |
| Endpoint/operation | Route, method, message type, and CRUD/aggregation operation |
| Database/collection | Product, database, and involved collection/table/graph |
| Query construction | Driver/ODM, query builder, and where filters/updates/pipelines are built |
| Accepted schema | Fields, types, enums, ranges, and unknown-field policy |
| Caller identity | Authentication mechanism and client/user identity |
| Authorization | Tenant, owner, object, and field-level policies |
| Database role | Read/write/admin privileges and resource scope |
| Resource limits | Query timeout, page size, depth, rate, and concurrency |
| Downstream | Services, queues, files, or APIs receiving results |
| Telemetry | Query duration, errors, audit, and redaction |
| Evidence | Schema, code path, role configuration, test results, and verification date |
| Remediation | Risk, owner, action, and remediation status |

Do not include secrets or real user data in the inventory. Use collection identifiers, query fingerprints, role names, and secret manager references when needed.

## 12. Controlled NoSQL injection review process

A review should follow the flow from input to database:

1. **Define scope:** list approved APIs, webhooks, queue consumers, import jobs, and databases within scope.
2. **Gather schemas:** collect OpenAPI, JSON Schema, DTOs, model/ODM schemas, and data contracts.
3. **Locate query construction points:** identify functions receiving request objects, filters, updates, sorts, projections, regexes, and aggregation pipelines.
4. **Verify types:** check scalar/object/array/null handling, automatic coercion, duplicate key behavior, and unsupported fields.
5. **Check permissions:** verify identity, tenant, owner, field-level authorization, and database account privileges.
6. **Check limits:** body size, page size, query timeout, regexes, pipeline depth, concurrency, and rate limits.
7. **Check errors/logs:** confirm exceptions do not leak schemas and logs contain no secrets or sensitive documents.
8. **Test in an authorized environment:** use mock data to verify operator-like objects are rejected, unexpected fields do not alter permissions, and tenant boundaries hold.
9. **Prioritize findings:** assess accessible data, executable operations, reachability, and blast radius.
10. **Remediate and verify:** switch to server-side query builders, reduce privileges, update schemas, and re-test both valid and invalid flows.

Do not test payloads against third-party systems or out-of-scope production environments. Do not run queries that modify or delete real data without explicit approval and a recovery plan. Prefer staging, test tenants, and mock records.

## 13. Example: order search API in a multi-tenant system

Suppose an API lets users search orders by status and creation date. An unsafe design might accept a `filter` object from the client and pass it directly to the database. Callers could then alter conditions, select unexpected fields, or attempt to access data outside their tenant.

A safer design:

1. Authenticate the caller via session/access token.
2. Obtain `tenantId` from the verified principal.
3. Accept only `status`, `fromDate`, `toDate`, and `pageSize` under a narrow schema.
4. Validate `status` against an enum and ensure dates are within business bounds.
5. Build the filter server-side with `tenantId` and the validated conditions.
6. Select sort fields from an allowlist, enforce maximum page size, and set a query timeout.
7. Use a projection that returns only the fields required by the UI.
8. Log query metadata and request ID without logging sensitive documents.

Example query builder:

```javascript
const filter = {
  tenantId: principal.tenantId
};

if (input.status !== undefined) {
  filter.status = input.status;
}

if (input.fromDate !== undefined || input.toDate !== undefined) {
  filter.createdAt = {};
  if (input.fromDate !== undefined) {
    filter.createdAt.$gte = input.fromDate;
  }
  if (input.toDate !== undefined) {
    filter.createdAt.$lte = input.toDate;
  }
}

const pageSize = Math.min(input.pageSize ?? 25, 100);
const orders = await db.collection("orders")
  .find(filter, {
    projection: { orderNumber: 1, status: 1, createdAt: 1 },
    maxTimeMS: 2000
  })
  .sort({ createdAt: -1 })
  .limit(pageSize)
  .toArray();
```

This example assumes `principal` is authenticated and `input` has passed schema/type validation. The backend constructs the `$gte`/`$lte` operators, sort field, and projection; callers provide only date and status values. Also check date range bounds, timezones, indexes, and per-order view permissions per actual policy.

## 14. Responding when NoSQL injection is discovered

If an endpoint is found to allow query control or shows signs of out-of-scope access:

- Identify the affected endpoints, query builders, database identities, collections, and potentially impacted data.
- Preserve necessary logs/audit records per investigation procedures, ensuring sensitive data remains controlled.
- Temporarily restrict routes, scopes, or database roles if needed to reduce impact during investigation.
- Replace dynamic queries with schemas and server-side query builders; remove disallowed fields/operators.
- Verify tenant isolation and permissions across read, write, delete, export, and aggregation operations.
- Revoke or rotate credentials if there is evidence database/API secrets were exposed.
- Review query history, anomalous data access, and unexpected modifications.
- Restore data or state per backup/incident response procedures if unauthorized changes occurred.
- Add regression tests, telemetry, and update the inventory.

Do not fix only the specific payload observed. Find all code paths sharing the query builder or the same request-mapping pattern to address the root cause.

## 15. Testing checklist

Execute in staging or a test database with mock data:

| Case | Expected outcome |
|---|---|
| Scalar field receives valid string/number/boolean | Processed if schema and permissions are valid |
| Scalar field receives object or array | Rejected per schema |
| Input contains keys/operators outside the contract | Rejected or ignored per explicit policy; does not alter query structure |
| Request sends `role`, `owner`, `tenantId` outside allowlist | Does not modify server-managed attributes |
| Caller accesses an ID belonging to another tenant | Denied by authorization |
| Sort/projection field outside allowlist | Rejected |
| Caller-supplied update operators | Not passed directly into update document |
| Arbitrary aggregation stages | Not executed unless the API permits that functionality |
| Long or complex regex | Bounded or rejected per policy |
| Query exceeds timeout or page size | Bounded and captured in telemetry |
| Database role invokes admin operations | Rejected if runtime role lacks privilege |
| Query error | Response does not leak collection/schema/stack trace |
| Logs and traces | Do not contain secrets or unnecessary sensitive documents |

Record endpoint, schema version, test caller, query behavior, timestamp, and outcome. Do not store payloads containing secrets or real data in reports.

## 16. Common mistakes

- **Assuming NoSQL is immune to injection:** query documents still have operators, expressions, and structure that can be controlled.
- **Passing raw request bodies into filters:** gives callers control over fields and operators.
- **Trusting ODMs to protect every case:** ODMs may coerce types or build dynamic queries unsafely if misused.
- **Validating only strings:** overlooks objects, arrays, null, duplicate keys, and type coercion.
- **Allowing clients to send arbitrary sorts/projections/pipelines:** can expand exposed data or query cost.
- **Binding requests directly into documents:** creates mass assignment via updates.
- **Taking tenant ID from the body:** allows callers to attempt cross-tenant access.
- **Using admin-privileged database accounts:** widens the blast radius when code is exploited.
- **Limiting only result count:** queries can still scan or sort large datasets.
- **Putting arbitrary regexes into queries:** can trigger high CPU load.
- **Returning raw database errors:** discloses internal structure and details.
- **Logging full queries/documents:** creates an additional data leakage channel.
- **Inspecting only synchronous APIs:** misses queue consumers and background workers.
- **Fixing one endpoint while overlooking a shared query builder:** the same flaw persists elsewhere.

## 17. Self-check

1. When does NoSQL injection occur, and why can valid JSON still alter query structure?
2. Why should a login endpoint never pass the raw request body as a query filter?
3. How do schema validation and server-side query builders complement each other?
4. Why must `tenantId` be obtained from verified identity instead of trusting JSON values?
5. What risks arise when callers can freely choose update operators, sort fields, or aggregation stages?
6. How does database account least privilege limit injection impact?
7. Why must `limit` and rate limits be combined with query timeouts, indexes, and regex/pipeline limits?
8. Which details must the inventory record to link input sources to query builders and database roles?

When you can answer these questions, you can pinpoint where untrusted data enters NoSQL queries, distinguish syntax flaws from authorization flaws, design narrow schemas and server-side query builders, protect tenant boundaries, restrict database privileges, and monitor query behavior. This provides the foundation for reducing the injection surface and containing impact when an API or workload is compromised.
