# NoSQL injection and query manipulation from untrusted data

## Lesson objectives

Many web applications and APIs store data in MongoDB, Elasticsearch, Couchbase, DynamoDB, or other NoSQL engines. Even without constructing traditional SQL statements, an application can suffer **injection** if client-controlled data is used as **query structure**, operators, filter expressions, or field names without server-side control. A syntactically harmless JSON object can carry special meaning to the query engine when passed directly to a driver.

This lesson belongs to the **Input Validation Testing** chapter of the **DEVSECOPS_SAST_DAST** module. Its goal is to understand **NoSQL injection and query manipulation from untrusted data**, verify findings from **SAST (Semgrep, CodeQL)**, and test runtime behavior with **DAST (OWASP ZAP)** in authorized environments. The focus is controlling the **boundary between data and query structure**, rather than treating NoSQL usage as proof of immunity to injection.

After this lesson, you can:

- Explain the difference between **data values** and **query structure interpreted by the database**.
- Identify common sources, propagation steps, and sinks in Node.js/Express applications connected to MongoDB.
- Distinguish **operator injection**, filter manipulation, dynamic queries/aggregations, and related risks such as overly expensive regexes.
- Read vulnerable code examples and write fixes using **schema validation, allowlists, and server-determined query conditions**.
- Build a safe DAST test matrix for string/object/array inputs, per-tenant permissions, and test data.
- Evaluate false positives/false negatives, rule limitations, and CI/CD coverage.

## 1. What is NoSQL injection?

**NoSQL injection** is a condition where untrusted input can alter the logic of a query or data operation in a NoSQL system beyond the application's intent. The exact mechanism depends on the **database**, driver, language, and how the application constructs queries. There is no single injection syntax shared across all NoSQL engines.

In document databases like MongoDB, a query is commonly represented as an **object**. Keys starting with **$** are interpreted as query operators when placed in **structural positions of a filter**, such as `$eq`, `$ne`, `$in`, or `$or`. If an application expects a string but allows the client to pass an operator-containing object directly into a filter, the query semantics can change.

Example of two different structures:

~~~javascript
// Fixed value placed into the filter by the server.
const fixedFilter = { status: "active" };

// Query structure with an operator; should only be constructed by trusted server logic.
const operatorFilter = { status: { $ne: "archived" } };
~~~

In this example, the **$ne** operator means "not equal" when interpreted by the driver/database in a filter. That is normal MongoDB functionality; the security flaw arises when **the client chooses the structure/operator** where the server only intended the client to supply a value.

**Key takeaway:** JSON, NoSQL, and `$` operators are not vulnerabilities by themselves. The risk lies in the application **granting control over query structure to untrusted data** or allowing the scope of read/written data to be altered.

### Possible impacts

| Impact type | Scenario | Harm to assess |
| --- | --- | --- |
| Broadening filter conditions | Client supplies conditions outside search rules | Returning more records than intended |
| Bypassing business conditions | Client filter replaces fixed status/owner condition | Reading unpublished or unauthorized data |
| Crossing tenant boundaries | Query lacks server-side tenant binding | Cross-customer/cross-unit access |
| Altering authentication logic | Structured data enters principal lookup query | Can contribute to auth bypass if the surrounding auth flow is also flawed |
| Altering update operations | Client controls update document or field names | Modifying sensitive fields or multiple records |
| Resource-intensive queries | Complex regex or overly broad search scope | Elevated latency, CPU/memory spikes, or denial of service |

Do not equate every case above with **remote code execution**. Ordinary query operator injection, for instance, can cause **data logic manipulation** without any ability to run OS commands. Features that execute dynamic expressions, where supported by a given engine/version, require separate evaluation.

## 2. Understanding the boundary between data and query structure

Consider an API that searches accounts by status. The server intends to let authenticated users search only accounts whose status is in an approved list.

~~~mermaid
flowchart LR
    A["Client sends JSON body"] --> B["Express parser"]
    B --> C{"Validate schema and values?"}
    C -->|No| D["Pass object directly into MongoDB filter"]
    D --> E["Client can control query structure"]
    C -->|Yes| F["Server builds fixed filter by principal/tenant"]
    F --> G["MongoDB query with validated values"]
    E --> H["Finding needing verification"]
~~~

A request can be parsed into a string, number, boolean, array, or object. **Using a JSON parser does not sanitize the semantics of the data**: the parser only turns JSON syntax into matching runtime types; it does not know which field must be a string, which field must be allowlisted, or which operators are permitted.

### From a value filter to a logic filter

~~~json
{
  "status": "active"
}
~~~

This is the normal input shape if the API contract allows selecting status by string.

~~~json
{
  "status": {
    "$ne": "archived"
  }
}
~~~

This is data with a **different shape**: `status` becomes an object instead of a string. If the application builds the filter directly from the request, MongoDB may interpret it as a filter operator. In real environments, do not send this kind of input against out-of-scope accounts or data; use only synthetic fixtures in approved staging.

Placing the same text inside a **string value** does not mean the driver will automatically interpret it as an operator. You must distinguish data types clearly and check where objects are placed in a query.

## 3. Where untrusted data enters the system

| Source | Example | What to check |
| --- | --- | --- |
| JSON request body | req.body.status, req.body.filter | Does the schema reject object/array types? |
| Query string | req.query.status, req.query.sort | Does the query parser allow nested objects/arrays depending on configuration? |
| Path parameter | req.params.id | Is it cast/validated to the exact ID format? |
| HTTP header | Header specifying tenant, filter, or query mode | Is the header authenticated by a gateway and bound to the principal? |
| Webhook/queue message | Payload from partner or external service | Are source authentication/signatures and strict schemas enforced? |
| Stored data | Filter saved in database from a prior request | Is there risk of **second-order injection** on reuse? |
| Configuration/admin tools | JSON filter or aggregation stage from internal UI | Is the user authorized to control query syntax? |

**Note on Express:** depending on the version and query parser configuration, URL query strings can be parsed differently. Do not assume nested query syntax becomes an object in every app. Verify the runtime types **that actually reach the controller** under the deployed configuration.

### Sinks to identify

In the MongoDB driver for Node.js, review the following calls **when arguments or structures contain untrusted data**:

- `collection.find(filter)` and `collection.findOne(filter)`.
- `collection.countDocuments(filter)`, `deleteOne/deleteMany(filter)`.
- `collection.updateOne/updateMany(filter, update)` and `findOneAndUpdate(...)`.
- `collection.aggregate(pipeline)`, when pipelines/stages are built dynamically.
- `.sort(spec)`, `.project(spec)`, and field/operator selectors derived from input.

The presence of an API name **does not mean injection exists**. For instance, `findOne({username: validatedUsername})` uses a validated string value inside a fixed filter structure, fundamentally different from `findOne(req.body.filter)` letting the client dictate the entire expression.

## 4. Unsafe example: accepting a raw filter from the client

Suppose an internal API searches accounts. The following Node.js/Express snippet is **intentionally unsafe, for analysis only**, and must not be deployed against real data:

~~~javascript
// Assumes app has express.json() configured and db is a valid MongoDB Db.
app.post("/api/accounts/search", async (req, res) => {
  // SOURCE: client can control the filter object.
  const filter = req.body.filter;

  // SINK: filter is passed directly as a MongoDB query document.
  const accounts = await db.collection("accounts")
    .find(filter)
    .limit(20)
    .toArray();

  res.json(accounts);
});
~~~

In this case, the application **does not fix the query structure, does not bind the tenant, and does not restrict returned fields**. The client can supply conditions not allowed by the API contract, rather than merely choosing a controlled status or name.

### Data flow analysis

1. **Source:** `req.body.filter` receives an object from the HTTP request.
2. **Propagation:** the `filter` variable directly references that object.
3. **Sink:** `.find(filter)` interprets the object as MongoDB query criteria.
4. **Gaps:** no schema validation, no operator/field allowlist, and no trusted tenant binding.
5. **Possible impact:** broad queries, reading unauthorized data; exact risk depends on API authorization, data sensitivity, and response handling.

Adding `.limit(20)` caps the number of records returned per request, but **does not fix the query logic**: twenty records belonging to another tenant are still unauthorized data. A limit also does not inherently ensure the query is inexpensive at the database.

### Not only `find` is risky

~~~javascript
// Also dangerous if the update document is client-controlled.
app.patch("/api/accounts/update", async (req, res) => {
  await db.collection("accounts").updateMany(
    req.body.filter, // client decides affected records
    req.body.update  // client decides how to update
  );
  res.sendStatus(204);
});
~~~

This snippet is more dangerous because it can cause **state changes** across multiple records. Checking which fields may be modified, record counts, and tenant ownership must happen **on the server**. Do not use this example for active testing on production, even with an internal account.

## 5. Remediation: accept values, not filter structure

A safer design defines an **input contract** with permitted fields and types, then builds the filter in server code. The following example illustrates the approach, not a full production Express app.

~~~javascript
// Assumes req.principal is set by a trusted auth middleware,
// and db.collection("accounts") has least-privilege permissions.
const STATUS_VALUES = new Set(["active", "pending"]);

function parseSearchBody(body) {
  if (body === null || typeof body !== "object" || Array.isArray(body)) {
    return null;
  }

  const allowedKeys = new Set(["status", "email"]);
  if (Object.keys(body).some((key) => !allowedKeys.has(key))) {
    return null;
  }

  if (typeof body.status !== "string" || !STATUS_VALUES.has(body.status)) {
    return null;
  }

  if (body.email !== undefined &&
      (typeof body.email !== "string" ||
       body.email.length < 1 ||
       body.email.length > 254)) {
    return null;
  }

  return { status: body.status, email: body.email };
}

app.post("/api/accounts/search", requireAuthenticatedPrincipal, async (req, res) => {
  const input = parseSearchBody(req.body);
  if (!input) {
    return res.status(400).json({ error: "Invalid search input" });
  }

  // tenantId comes from the authenticated principal, not from the request body.
  const filter = {
    tenantId: req.principal.tenantId,
    status: input.status
  };
  if (input.email !== undefined) {
    filter.email = input.email;
  }

  const accounts = await db.collection("accounts")
    .find(filter)
    .project({ _id: 0, email: 1, status: 1 })
    .limit(20)
    .toArray();

  return res.json(accounts);
});
~~~

**Why is this better?**

- The body must be a root-level object; `status` must be a **string** in the permitted set.
- If a client sends `status` as an object containing an operator, the type check fails.
- The **tenantId** filter key is taken from the server-verified principal; the client cannot choose the tenant.
- The filter only contains fixed fields constructed by server code.
- The projection only returns fields appropriate for the feature.
- The query caps results; proper indexes, timeouts/resource limits, and data policies are still needed.

**Limitations of this example:** the email check here only constrains type and length and does not perform full email normalization/contract validation; add business requirements as needed. Principal middleware, TLS, per-operation authorization, and database error handling must be properly implemented. This illustrates query boundary control, **not a complete application security suite**.

### Avoid spreading input back into the filter after validation

A subtle mistake is validating `status` successfully and then still merging a raw client object:

~~~javascript
// UNSAFE: client fields can override server conditions.
const filter = { tenantId: principal.tenantId, ...req.body.filters };
~~~

Even with some outer checks, a spread/merge can allow unexpected keys to overwrite `tenantId` or fixed conditions. The reliable approach is **constructing the object solely from validated fields** and never merging arbitrary keys into the query.

## 6. Variants of NoSQL injection and query manipulation

### 6.1. Operator injection in filter objects

In MongoDB, query operators are represented by special keys in structural positions. If a field expected to be a string accepts an object instead, a client can switch from equality matching to other logical conditions.

**Mitigation:** enforce strict schemas; for strings, require an actual string, bound length, and validate allowed values. Do not simply coerce every object to a string or strip `$` characters and assume safety.

### 6.2. Client-controlled field names

~~~javascript
// Risky if field is not allowlisted.
const filter = { [req.body.field]: req.body.value };
~~~

If the system only allows searching by email or username, letting clients pick arbitrary field names can allow querying sensitive fields, nested paths, or unintended criteria. The fix is mapping valid client selections to fixed field names:

~~~javascript
const fieldMap = new Map([
  ["email", "email"],
  ["displayName", "publicProfile.displayName"]
]);

const selectedField = fieldMap.get(req.body.searchBy);
if (!selectedField) {
  return res.status(400).json({ error: "Unsupported search field" });
}
~~~

After selecting the field, you must still validate the **type and bounds of the value**; a field allowlist does not replace value validation.

### 6.3. Sort, projection, and aggregation pipelines

Search APIs often accept sort parameters, fields to return, and advanced filters. Passing raw client objects to **sort**, **projection**, or **aggregate(pipeline)** can let clients select sensitive fields, unintended search conditions, or unapproved stages.

Sort allowlist example:

~~~javascript
const allowedSort = new Map([
  ["created", "createdAt"],
  ["name", "displayName"]
]);
const field = allowedSort.get(req.body.sortBy);
const dir = req.body.direction === "asc" ? 1 :
            req.body.direction === "desc" ? -1 : null;

if (!field || dir === null) {
  return res.status(400).json({ error: "Invalid sorting options" });
}

const sort = { [field]: dir };
// Server can safely use .sort(sort) after fixing filter/tenant.
~~~

If complex aggregations are required, **the server should own the list of stages and templates**. Clients should only supply validated values into designated slots; never accept arbitrary JSON pipelines from ordinary users.

### 6.4. Input-constructed regular expressions

~~~javascript
// Needs review: client controls the regex expression.
const regex = new RegExp(req.body.q);
const result = await db.collection("items")
  .find({ title: { $regex: regex } })
  .toArray();
~~~

Uncontrolled regex expressions can produce unintended matches, trigger expensive queries, or broaden returned records. One solution is **not supporting client regexes**, offering only indexed string-search methods; if regexes are legitimately required, enforce length limits, semantics, escaping/allowlists, and query budgets, and test engine behavior.

Regex injection and regex denial-of-service are related, though not always identical to NoSQL operator injection. Triage must classify them accurately.

### 6.5. String-concatenated queries

Not every NoSQL system uses object filters. Some use **query DSLs, N1QL/SQL++, or graph query languages**. Directly concatenating client values into a query string can create vulnerabilities analogous to SQL injection.

**Mitigation:** use driver/language-supported parameterization; keep statement structure fixed, allowlist non-parameterizable identifiers/operations, and enforce principal-based authorization.

### 6.6. Characteristics of different NoSQL engines

| Engine or family | Typical query form | Risks to evaluate |
| --- | --- | --- |
| MongoDB | BSON/JSON-like query documents, aggregation pipelines | Operators in filters, client-controlled fields/stages |
| Elasticsearch/OpenSearch | JSON Query DSL | Allowing arbitrary client DSL, broad searches, expensive queries, or improper data access |
| Couchbase N1QL/SQL++ | Statement-based query language | String concatenation and skipping parameterization |
| Neo4j/Cypher | Graph query statements | Concatenating data into queries, dynamic identifiers |
| DynamoDB | ConditionExpression, ExpressionAttributeValues/Names | Building expressions/fields from untrusted input or omitting authorization checks |

This table lists **representative risk patterns**. Do not assume MongoDB operators like `$ne` mean the same thing in every engine. Query/driver APIs, parameter binding, and permission models must be verified against the exact engine in use.

## 7. Authentication and authorization must not rely on client filters

In multi-tenant applications, every critical query must be bound to a **trusted principal** and resource permissions. Schema validation is part of input control; it **does not replace authorization**.

Example:

~~~javascript
// Unsafe for tenant boundaries if client chooses tenantId.
const rows = await collection.find({
  tenantId: req.body.tenantId,
  status: "active"
}).toArray();
~~~

Even when `tenantId` is a string with no operators, the application can still read another tenant's resources if the server does not verify permissions. This is **broken authorization**, not necessarily NoSQL injection.

A more principled approach:

~~~javascript
const rows = await collection.find({
  tenantId: req.principal.tenantId,
  status: "active"
}).toArray();
~~~

Here the `tenantId` constraint comes from the authenticated principal and is verified server-side. If a principal has access to multiple tenants, provide a mechanism to select and **verify the permitted tenant**, rather than assuming any value is valid.

### Caution with login flows

Do not verify passwords by placing both request username and password into a MongoDB filter; that risks both operator injection if types are unconstrained and improper password handling. Authentication flows should look up accounts by a **type-validated identifier**, then verify the **password hash using a dedicated algorithm**, accompanied by rate limiting, anti-enumeration measures, and MFA where appropriate.

**Do not conclude "login bypass" solely because `$ne` appears in a request.** Whether authentication can be bypassed also depends on how the app checks passwords, roles, and sessions after querying.

## 8. Designing safe DAST tests for NoSQL injection

OWASP ZAP can observe and send HTTP requests to a running API. For NoSQL injection, the test objective **is not running destructive payloads**, but verifying that the server **does not let out-of-contract data turn into query structure**, does not return out-of-scope records, and does not cause abnormal load.

### 8.1. Mandatory preconditions

- Use only **isolated staging/test environments** with explicit authorization and known test data.
- Seed **A/B** test accounts, tenants, and synthetic records with different statuses; never use real customer data.
- Start with **read-only** search or lookup endpoints; test update/delete endpoints only under a separate plan.
- Have a valid baseline request and concrete expected results.
- Cap request count, RPS, concurrency, timeout, body size, and total duration.
- Define stop triggers if 5xx, 429, latency, or database resource usage spike abnormally.
- Redact cookies/tokens, real usernames, and sensitive data from saved requests/responses.

### 8.2. One valid request and one wrong-type request

Suppose the API contract allows `status` only as the string `active` or `pending`.

~~~http
POST /api/accounts/search HTTP/1.1
Host: staging-accounts.example.test
Content-Type: application/json
Authorization: Bearer REDACTED_TEST_TOKEN

{"status":"active"}
~~~

With input-validated design, the request above returns test records belonging to the right tenant. Inspect the count and returned fields, not merely HTTP 200.

A safe **negative test** in staging:

~~~http
POST /api/accounts/search HTTP/1.1
Host: staging-accounts.example.test
Content-Type: application/json
Authorization: Bearer REDACTED_TEST_TOKEN

{"status":{"$ne":"archived"}}
~~~

**Expectation under the described contract:** the server **rejects the wrong-type input** (for example HTTP 400), does not turn that object into a query operator, and returns no data. If an API defines another filter contract, evaluate it against its actual contract; there is no single status code correct for all APIs.

Never send requests capable of modifying data or triggering expensive queries against production or out-of-scope services, even if the payload looks small.

### 8.3. Test matrix

| Case | Illustrative input | Expectation |
| --- | --- | --- |
| Valid string | status = "active" | Returns matching test data for current tenant |
| Out-of-allowlist string | status = "hidden" | Rejected or handled per contract, does not broaden data |
| Object instead of string | status = object containing operator | Does not become query criteria able to alter logic |
| Array instead of string | status = ["active"] | Rejected if schema only accepts string |
| Null or missing field | status = null / omitted | Consistent schema behavior; does not unintentionally query everything |
| Deeply nested object | Nested JSON violating contract | Rejected with appropriate size/depth limits |
| Out-of-schema field | extraFilter or tenantId in body | Rejected or ignored per policy, never crosses server boundary |
| Oversized value | String exceeding limit | Blocked before creating expensive query |
| Different tenant | Key A + ID belonging to tenant B | Does not return B's data, even if syntactically valid |
| Invalid sort field | sortBy = field outside allowlist | Does not create arbitrary sort/projection |
| Valid input, missing permission | Read-only account calls write operation | Does not modify data |

**Test outcomes must evaluate the response, returned records, data ownership, and side effects together**, not just status codes.

### 8.4. Planning ZAP execution

A practical workflow:

1. Import the API spec or valid requests captured from a test browser/client.
2. Configure the context to allow only approved hosts, paths, and methods.
3. Configure test accounts and reliable session maintenance.
4. Confirm baseline requests reach the business endpoint, not 401/403 from scanner auth issues.
5. Run controlled negative tests for data types and filter contracts; if using active scan, enable only appropriate rule groups.
6. Monitor responses, latency, request counts, and database resources.
7. Export redacted evidence, results, and untested cases.

**Do not expect a default ZAP active scan to automatically cover all NoSQL injection variants.** Detection depends on add-ons/rules, JSON content-type handling, actual operations, and versions. Combining API contract tests and source inspection is essential.

## 9. Static checks: Semgrep and CodeQL

DAST shows how the API **actually responds**, whereas SAST helps locate where the application builds and sends queries.

### 9.1. Risky patterns to review in code

~~~javascript
// Client input passed directly as a MongoDB filter.
collection.find(req.body.filter);

// Arbitrary object passed directly into an aggregation pipeline.
collection.aggregate(req.body.pipeline);

// Query field name driven by unvalidated input.
collection.find({ [req.body.field]: req.body.value });

// Letting client control the update document.
collection.updateMany(req.body.filter, req.body.update);
~~~

These are **indicators for review**, not automatic proof of vulnerabilities everywhere. You must verify input types, schema middleware, authorization, and call paths.

### 9.2. Structural Semgrep rule example

An educational rule can directly match patterns passing `req.body.filter` into `find` or `findOne`:

~~~yaml
rules:
  - id: demo.javascript.mongodb-client-filter
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Detected MongoDB filter receiving req.body.filter directly.
      Verify data types and trust boundaries; build filters from
      schemas/allowlists and a server-authenticated principal.
    pattern-either:
      - pattern: $COLLECTION.find(req.body.filter)
      - pattern: $COLLECTION.findOne(req.body.filter)
    metadata:
      category: security
      confidence: MEDIUM
      cwe: ["CWE-943: Improper Neutralization of Special Elements in Data Query Logic"]
~~~

**Limitations:** the rule only matches a specific structure named `req.body.filter`. It can **miss** values assigned to another variable, different request names, helper functions, or objects passed to `update`/`aggregate`. Conversely, if prior middleware transformed the filter into a controlled object, a syntactic match might not be a vulnerability. Test rules with your Semgrep version and real repo; never turn an example directly into a blocking gate.

### 9.3. Source–sink reasoning with CodeQL

With CodeQL (when supported by the query pack and language model in use), you can analyze:

- **Source:** `req.body`, `req.query`, JSON payloads, previously stored data.
- **Propagation:** destructuring, object spread, variable assignment, filter-handling helpers.
- **Sink:** filter/update/pipeline arguments of drivers or query libraries.
- **Barrier:** schema validation, allowlists, and server-side reconstruction of objects into data positions.

A dataflow query must model **types and structure** properly: an HTTP string entering a filter as a string value is not operator injection. Conversely, an object where the client dictates the whole filter is a stronger signal. Usage of ODMs (such as Mongoose), internal wrappers, generic query builders, or custom pipelines must be checked for rule coverage.

**Do not treat the existence of `find(...)` as a vulnerability.** Accuracy depends on rules, defined sources/sinks, scanner version, and code context.

### 9.4. SAST and DAST complement each other

| Question | SAST | DAST |
| --- | --- | --- |
| Does the request object enter a query? | Follows data path in code, if modeled by engine | Sees responses differ when input changes; cannot directly view query |
| Is schema checked before the sink? | Can inspect branches/middleware/validators | Observes invalid input rejected, does not prove every path checks it |
| Is there a server-side tenant filter? | Reads code and principal propagation | Uses tenant A/B to verify in practice |
| Can queries cause overload? | Spots risky regex/aggregations via rules/review | Observes latency and resources in capped staging |
| Is the running release affected? | Depends on commit/build analyzed | Observes exact deployed build and reachable APIs |
| Is the entire app covered? | Does not prove on its own | Does not prove on its own |

## 10. Reading findings and verifying results

Suppose Semgrep reports:

~~~text
Tool       : Semgrep
Rule       : demo.javascript.mongodb-client-filter
File       : src/routes/accounts.js
Line       : 18
Finding    : MongoDB filter may be client-controlled
Severity   : WARNING
Commit     : example-commit-id
~~~

Do not immediately conclude a data breach occurred. Follow this sequence:

1. **Right code version?** Check repository, commit, file, rule version, and build status.
2. **Right source?** Is `req.body.filter` truly client-controlled, or did server middleware replace it with schema-validated data?
3. **Right type?** Is the input reaching the sink a string, plain object, array, or reconstructed object?
4. **Right sink?** Does the driver interpret that object as a query operator in that position?
5. **Controls before sink?** Are schemas, field/operator allowlists, tenant, scope, and authorization applied on all paths?
6. **What resource and data?** Does the endpoint return sensitive fields, permit update/delete, or only expose public data?
7. **Is the call path reachable?** How is the route deployed, authenticated, and authorized?
8. **Runtime evidence?** Do negative tests in staging show the server accepting or rejecting wrong types, and whose data is returned?
9. **Remediation plan?** Fix query structure, enforce types, bind principal, and cap resources.
10. **Retest:** run relevant unit/integration tests and SAST/DAST on the fixed commit.

### Result classification

| Conclusion | Illustrative criteria | Action |
| --- | --- | --- |
| **True positive** | Client controls operators/filters outside contract and query returns wrong or out-of-scope data | Fix root cause; audit affected data/authorization |
| **False positive** | Evidence shows object is strictly validated and server reconstructs a safe query before sink | Document evidence, consider refining the rule |
| **Needs information** | Unclear middleware, principal, or actual deployed build | Gather code/traces/tests; do not close prematurely |
| **Duplicate** | Two tools report the exact same source→sink and root cause | Merge tickets while preserving both report sources |
| **Risk accepted** | Verified risk accepted by authorized owner within a time bound | Record conditions, owner, review deadline, and monitoring |

A rule that only flags **client-supplied filters** can still match accurately in a system intentionally designed as a tightly authorized administrative query API. That is a **true match** for the rule, while actual risk depends on permissions and logic limits; do not label it "auth bypass" without proof.

## 11. Regression testing: right data and no privilege expansion

After fixing, tests must cover both **valid cases** and **wrong-type/out-of-scope cases**.

### Testing the schema validator

~~~javascript
// Illustrative Jest example for parseSearchBody above.
describe("parseSearchBody", () => {
  test("accepts allowed scalar status", () => {
    expect(parseSearchBody({ status: "active" }))
      .toEqual({ status: "active", email: undefined });
  });

  test("rejects MongoDB operator object", () => {
    expect(parseSearchBody({ status: { $ne: "archived" } }))
      .toBeNull();
  });

  test("rejects arrays and unknown keys", () => {
    expect(parseSearchBody({ status: ["active"] })).toBeNull();
    expect(parseSearchBody({ status: "active", tenantId: "other" }))
      .toBeNull();
  });

  test("rejects missing and invalid status", () => {
    expect(parseSearchBody({})).toBeNull();
    expect(parseSearchBody({ status: "hidden" })).toBeNull();
  });
});
~~~

This is an illustrative unit test assuming `parseSearchBody` can be imported into tests. **No database connection or payload execution is needed** to verify that the schema rejects wrong-type objects.

### Per-tenant integration tests

Use fixtures with at least two tenants:

| Test | Principal | Request | What must be verified |
| --- | --- | --- | --- |
| IT-01 | A | status=active | Only A's records are returned |
| IT-02 | A | status contains object/operator | Rejected; no records returned |
| IT-03 | A | Body includes tenantId=B | Client cannot override tenant |
| IT-04 | B | status=pending | Only matching B records returned |
| IT-05 | Anonymous | Search requiring auth | No data returned and no side effects |
| IT-06 | A | Unknown sort field | Rejected per schema |

A test asserting "returns HTTP 400" is not enough if the backend still ran a query or logged secrets before returning the error. Verify side effects, safe audit logs, query instrumentation where possible, and service resources in the test environment.

## 12. CI/CD configuration and test coverage

~~~mermaid
flowchart LR
    PR["Commit / Pull request"] --> SAST["Semgrep + CodeQL"]
    SAST --> UNIT["Schema + query builder unit tests"]
    UNIT --> BUILD["Build / deploy staging"]
    BUILD --> DATA["Seed tenant A/B fixtures & test accounts"]
    DATA --> BASELINE["Valid API baseline"]
    BASELINE --> NEG["Data type and scope negative tests"]
    NEG --> DAST["Approved ZAP passive/active"]
    DAST --> REVIEW["Findings + coverage + secret-redacted evidence"]
    REVIEW --> GATE["Security policy gate / retest"]
~~~

| Stage | What to verify |
| --- | --- |
| PR SAST | Query builder, controller, filter code, and rules run on the right language/commit |
| Unit tests | String/number/object/array/null/unknown keys and allowlists |
| Integration tests | Filters from trusted principal, tenant/scope isolation, no side effects |
| Staging DAST | Valid requests + negative tests, auth/roles, responses, and coverage |
| Monitoring | 429/5xx rates, query latency, CPU/database usage, requests within budget |
| Reporting | Tool version, rule ID, commit/deploy, endpoint, redacted evidence, owner |

**Do not treat a scan as complete if every request received 401/403 due to scanner session loss.** Do not interpret "no findings" as safe if the DAST engine lacks appropriate NoSQL rules or never reached the filter-handling endpoint.

### Statuses to distinguish

- **COMPLETED_WITH_FINDINGS:** indicators requiring triage were observed within tested scope.
- **COMPLETED_NO_FINDINGS:** no findings under configured rules and test data; does not certify the entire app is safe.
- **INCOMPLETE_AUTH/COVERAGE:** missing roles, fixtures, or endpoints.
- **INCOMPLETE_BUDGET:** time/request budget exhausted before finishing tests.
- **FAILED_TOOL_OR_ENV:** tool or environment failed; must not be marked as security pass.
- **STOPPED_FOR_SAFETY:** halted due to data impact, overload, or scope boundary.

For verified findings, policy may block release when an API permits cross-tenant reads or unauthorized query structure control. Tool severity is an initial reference; blocking decisions must rest on real impact, confidence, and organizational policy.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming NoSQL prevents injection | Overlooks query DSL and object filter manipulation | Separate data from query structure |
| Treating JSON parser as a security layer | Nested objects/operators still reach driver | Enforce schema validation and type restrictions |
| Only filtering `$` characters in strings | Fails to protect object/field positions | Build server-side filters from allowlists |
| Using `req.body` as raw filter/update | Client controls query or update scope | Accept values only, never arbitrary query documents |
| Merging client object after tenant filter | Can overwrite permission boundaries | Rebuild filter from principal and validated fields |
| Allowing arbitrary sort/projection | Leaks fields or causes expensive queries | Allowlist fields, sort directions, and projections |
| Passing user regex directly | Broad matches / high query cost | Use safe search methods and resource caps |
| Checking only HTTP status | Misses cross-tenant data or side effects | Verify response body, data ownership, and state |
| Broad active scanning on update/delete | Unintended changes to test/prod data | Test only approved endpoints with fixtures and safety stops |
| Treating pattern match as proven exploit | False positives and misprioritization | Trace source→sink, verify types/rules, reproduce on staging |
| Running all DAST flows with admin keys | Misses low-role authorization flaws | Test role/tenant matrix with least privilege |
| Using broken DAST scan as proof of safety | False negatives | Report incomplete status and actual coverage |

## 14. Practical exercise

A reporting API running on staging has these requirements:

- Users may only search orders of their **authenticated tenant**.
- Clients may select `status` from **paid** or **pending**.
- Clients may sort by creation date ascending or descending.
- The server returns only `orderId`, `status`, and `createdAt`.

Current code contains:

~~~javascript
app.post("/api/orders/search", async (req, res) => {
  const filter = { tenantId: req.principal.tenantId, ...req.body.filter };
  const rows = await db.collection("orders")
    .find(filter)
    .sort(req.body.sort)
    .toArray();
  res.json(rows);
});
~~~

### Questions

1. Why is the filter above still risky even though `tenantId` is placed first?
2. Can `req.body.sort` be used directly?
3. What data type validation is required for `status`?
4. How should returned data and query cost be constrained?
5. Which negative tests would you design to verify tenant boundaries and query operators?

### Reference answers

1. **The client object spread comes after `tenantId`**, so if the body includes a `tenantId` field it can overwrite the server condition; clients can also add out-of-contract operators/fields.
2. **No.** The server should allowlist the `createdAt` field and `asc`/`desc` direction, then construct the sort object.
3. `status` must be a **string** restricted to `paid`/`pending`; reject objects, arrays, and other values.
4. Return projection `{orderId, status, createdAt}`, enforce reasonable limit/pagination, index by tenant/status, and control timeouts/resources.
5. Test tenant A sending `tenantId: B` in the body, `status` as an operator object, unknown sort fields, out-of-allowlist statuses, arrays/nulls, and unauthenticated users. All tests use synthetic fixtures, enforce RPS/timeouts, and verify actual results.

A sound design **completely drops arbitrary `req.body.filter` and `req.body.sort`**, replacing them with explicit business parameters and constructing fixed queries on the server.

## 15. Checklist before closing a NoSQL injection finding

**Code and data review**

- [ ] Identified exact endpoint, commit, database/driver, and query calls.
- [ ] Traced whether data reaches the sink from HTTP, queue, file, or stored sources.
- [ ] Distinguished client sending **scalar values** from client controlling **operators/fields/pipelines**.
- [ ] Audited schemas, data types, nested objects, arrays, nulls, and out-of-allowlist fields.
- [ ] Verified tenant/scope/role are bound server-side, never trusted from the body.
- [ ] Evaluated filter, sort, projection, aggregation, and update paths where relevant.

**Testing and remediation**

- [ ] Synthetic staging data, test accounts, and explicit test authorization are in place.
- [ ] DAST includes positive/negative tests, request/load limits, and stop conditions.
- [ ] Verified response body, data ownership, state, and side effects, not just HTTP 200/400.
- [ ] Finding classified as true positive, false positive, duplicate, or needs information with evidence.
- [ ] Fix safely reconstructs the query rather than merely silencing the scanner.
- [ ] Unit/integration tests and SAST/DAST on the fixed commit pass within defined scope.
- [ ] Results record tool/rule versions, endpoints, coverage, owner, and redacted artifacts.

## Key takeaways

NoSQL injection typically begins when an application **confuses untrusted data with query structure meaningful to the database**. For MongoDB, watch out for objects containing query operators, dynamic fields/pipelines, and update operations; for other NoSQL systems, understand each engine's query DSL or parameterization mechanisms. Core defenses are **schema validation, allowlists, server-side filter construction, tenant/authorization binding, and query resource limits**. Combine SAST to inspect data paths in code and DAST to verify responses on staging, then accurately report severity, coverage, and evidence when integrating into CI/CD.
