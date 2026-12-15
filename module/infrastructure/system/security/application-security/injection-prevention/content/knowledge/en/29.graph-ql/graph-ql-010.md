# GraphQL Error Masking: Hiding Internal Error Details While Preserving Response Contracts

## 1. What Is GraphQL Error Masking?

**GraphQL error masking** is the practice of controlling error information returned by a GraphQL server to clients: exposing only **safe, intentional codes and messages**, while keeping technical details—such as stack traces, database queries, file paths, internal service responses, and root causes—inside **internal observability systems**.

A GraphQL resolver might fail while reading a report:

~~~graphql
query ReportScreen($id: ID!) {
  report(id: $id) {
    id
    title
  }
}
~~~

The backend uses databases, storage, and other services. If an operation fails, the application **must not** return raw errors like:

~~~json
{
  "errors": [
    {
      "message": "Database connection failed at db-primary.internal:5432; query SELECT ...; token=...",
      "extensions": {
        "exception": {
          "stacktrace": ["...internal paths and source lines..."]
        }
      }
    }
  ]
}
~~~

This is a **hypothetical response illustrating a leak**, not the default format of every library. The problem is not the word "database," but that **clients do not need and are typically not permitted to know** internal hostnames, queries, tokens, or stack traces.

Public responses can be restricted to:

~~~json
{
  "data": {
    "report": null
  },
  "errors": [
    {
      "message": "Unable to process request.",
      "path": ["report"],
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "requestId": "req_abc123"
      }
    }
  ]
}
~~~

This example assumes `report` is nullable. For **non-null** fields or ancestors, null propagation alters the `data` shape; error masking **must never alter null propagation** to fabricate a response that looks successful.

The lesson **"GraphQL error masking"** belongs to the **"GraphQL"** chapter in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module studies injection vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defenses. In GraphQL, masking protects the **backend → caller response boundary**, alongside critical layers like validation, authorization, query cost, and parameter binding.

### Learning Objectives

After this lesson, you will be able to:

1. Explain GraphQL error structures and distinguish **request errors** from **field/execution errors**.
2. Identify internal data that must never appear in `message`, `extensions`, stack traces, or other metadata.
3. Design a **public error allowlist** policy rather than relying on arbitrary exception strings.
4. Mask errors at the **right output boundaries**, covering parser/validator/resolvers, gateways, and upstream services.
5. Preserve `data`, `errors`, `path`, and **null bubbling** semantics.
6. Understand the limits of `formatError`, debug flags, introspection restrictions, and HTTP status codes.
7. Combine masking with **multi-tenant authorization**, structured logging, request correlation, and safe tracing.
8. Write tests verifying internal details do not leak while clients still receive actionable error info.

## 2. How Do GraphQL Errors Differ from a Simple REST API?

In GraphQL, the client specifies a **selection set**, and the server executes one or more fields via resolvers. A single operation can succeed on some fields while failing on others.

Example query:

~~~graphql
query Dashboard($id: ID!) {
  viewer {
    displayName
  }
  report(id: $id) {
    title
  }
}
~~~

If `viewer` succeeds while `report` fails, the response can contain **both `data` and `errors`**:

~~~json
{
  "data": {
    "viewer": {
      "displayName": "Mai"
    },
    "report": null
  },
  "errors": [
    {
      "message": "Unable to retrieve report.",
      "path": ["report"],
      "extensions": {
        "code": "REPORT_UNAVAILABLE"
      }
    }
  ]
}
~~~

GraphQL clients must inspect **both data and errors**, never assuming HTTP 200 means every field succeeded.

### 2.1. GraphQL error components

In a typical GraphQL response, each error object can carry:

| Property | Role | Security considerations |
| --- | --- | --- |
| `message` | Text explanation of error | Never echo raw exceptions, SQL, secrets, or sensitive existence info |
| `locations` | Position in GraphQL document if identifiable | May aid debugging; never replaces authentication info |
| `path` | Response path of field where execution error occurred | May contain client-chosen aliases and list indexes; bound its size |
| `extensions` | Implementation/application metadata | Not a place to dump exception objects, stacks, or internal context |
| `data` | Operation result, potentially partial/null | Authorization and null bubbling determine data; masking does not fix it |

Per GraphQL semantics, `message` is required on **every error object**. `locations`, `path`, and `extensions` are conditional or optional depending on error type. Codes like `BAD_USER_INPUT`, `FORBIDDEN`, or `INTERNAL_SERVER_ERROR` inside `extensions.code` are **common framework/application conventions**, not a single mandatory error enum enforced by the GraphQL spec across all implementations.

### 2.2. Three stages where errors arise

1. **Parse/syntax error:** GraphQL document is syntactically malformed.
2. **Validation/request error:** document violates schema, lacks required variables, fails variable coercion, or cannot execute.
3. **Execution/field error:** resolver, data source, authorization, timeout, or business operation fails while resolving a field.

A masking policy must cover **all three**, not only exceptions thrown inside resolvers.

## 3. Threat Model: Potential Information Leak Sources

An error can carry information originating from:

- **Database:** SQL/NoSQL queries, table/column names, connection strings, hostnames.
- **Filesystem:** internal absolute paths, temporary filenames, stack locations.
- **Upstream APIs:** raw JSON bodies, bearer tokens, internal URLs, HTTP response headers.
- **Authentication:** whether a user exists, session/token details.
- **Authorization:** IDs/tenants of unauthorized resources.
- **Application runtime:** stack traces, module/class names, dependency versions.
- **GraphQL schema:** field/type/directive names, argument suggestions, or introspection details.
- **User-controlled input:** aliases, variable values, input text, or exception messages produced by dependent plugins/services.
- **Observability:** trace IDs, span attributes, and debug metadata.

A GraphQL server may intentionally expose its schema to clients. **Schema visibility is a product decision**, which does not make exposing database topology or stack traces acceptable.

### 3.1. Common consequences

| Risk | Example | Why masking is needed |
| --- | --- | --- |
| Information disclosure | DB hostname, query text | Reduces reconnaissance info for probing the system |
| Secret leakage | Token inside upstream error | Prevents credentials from crossing the trust boundary |
| Account enumeration | "Email exists but password wrong" | Stops errors from revealing account status outside policy |
| Resource enumeration | Error differs between nonexistent ID and another tenant's ID | Reduces ability to infer ownership |
| Schema enumeration | Validation error suggests internal field | Limits metadata when schema access is restricted |
| Cross-tenant leakage | Error mentions another tenant's name/ID | Avoids exposing unauthorized resource metadata |
| Secondary log/HTML injection | Error message logged/rendered raw | Requires encoding at the new sink, not masking alone |
| Operational instability | Oversized error payloads | Bound error count and payload size |

**Masking only limits error info.** If a resolver accidentally returns secret data in `data`, hiding `errors` does not fix that flaw.

## 4. Trust Boundary in the GraphQL Pipeline

~~~mermaid
flowchart TD
    A["HTTP / WebSocket / SSE request"] --> B["Authentication + request limits"]
    B --> C["Parse and validate GraphQL operation"]
    C -->|Request error| M["Public error policy"]
    C --> D["Complexity/depth + ACL checks"]
    D --> E["Resolvers"]
    E --> F["DB / filesystem / upstream services"]
    F --> E
    E -->|Execution error| M
    E -->|Data| G["GraphQL execution result"]
    M --> G
    G --> H["Mask / normalize public errors"]
    H --> I["GraphQL transport response"]
    H -.-> J["Structured internal logs/traces<br/>access-controlled, redacted"]
    K["Raw exceptions / stacks / tokens"] -. "Never sent to client" .-> I
~~~

The boundary to guard sits **right before errors leave for the caller**, yet not in only one place in code:

- Parse/validation errors occur **before resolvers**.
- Resolver errors can be `GraphQLError` or ordinary runtime errors.
- Federation/gateways can receive `errors` from subgraphs.
- Subscriptions or incremental transports can emit errors **across multiple payloads**, not one HTTP body.
- A proxy or application wrapper may inject debug info **after masking** if misconfigured.

Identify **every public error emission path**.

## 5. Error Masking Does Not Mean Deleting All `errors`

A broken "fix" is deleting `errors` and returning only `data`:

~~~javascript
// ANTI-PATTERN: silently turns errors into fake success.
delete executionResult.errors;
~~~

Consequences:

- Clients cannot tell which field failed.
- UX may treat null data as "no report exists" instead of a service error.
- Client-side monitoring loses error signals.
- Mutations may trigger erroneous retries or duplicate side effects.
- Some GraphQL clients rely on `errors.path` to handle partial data.

**Masking should preserve error occurrence and useful categorization**, stripping only details inappropriate for the public audience.

### 5.1. Distinguishing internal errors from public business errors

Illustrative classification:

| Category | Illustrative public message | Public code |
| --- | --- | --- |
| Invalid client input | "Invalid input data." | `BAD_USER_INPUT` |
| Unauthenticated | "Authentication required." | `UNAUTHENTICATED` |
| Unauthorized action | "Operation not permitted." | `FORBIDDEN` |
| Not found or existence hidden | "Resource not found." | `NOT_FOUND` |
| Rate/query budget exceeded | "Request exceeds allowed limits." | `RESOURCE_LIMIT` |
| Internal service error | "Unable to process request." | `INTERNAL_SERVER_ERROR` |
| Upstream temporarily unavailable | "Service temporarily unavailable." | `SERVICE_UNAVAILABLE` |

These are **illustrative conventions, not mandatory standard codes**. Classify only states meaningful to clients. Never automatically pass upstream error codes/messages straight to public codes, as upstreams may contain untrusted or sensitive messages.

## 6. Why Never Return Raw `error.message`?

A resolver might write:

~~~javascript
// ANTI-PATTERN: data source error forwarded directly.
async function report(parent, args, ctx) {
  try {
    return await ctx.db.getReport(args.id);
  } catch (err) {
    throw new Error("Cannot load report: " + err.message);
  }
}
~~~

`err.message` can change across dependency versions or contain query parameters or secrets. Once the GraphQL serializer puts that message in `errors[].message`, it becomes **public API surface**.

Better approach:

~~~javascript
async function report(parent, args, ctx) {
  try {
    return await ctx.db.getReport(args.id);
  } catch (err) {
    ctx.audit.recordInternalFailure({
      event: "report_lookup_failed",
      requestId: ctx.requestId,
      errorCategory: "DATA_SOURCE_FAILURE",
      // Do not put raw queries, tokens, or bodies into public fields.
    });

    throw new Error("Internal report lookup failure");
  }
}
~~~

A **centralized mask** is still needed: an internally hardcoded message in a resolver could become unsafe after future edits. Masking at the GraphQL boundary is defense-in-depth, not a substitute for controlling data before logging.

### 6.1. Do not classify by matching error message strings

Wrong:

~~~javascript
// ANTI-PATTERN: library error text is not a security contract.
if (error.message.includes("permission")) {
  return { message: "FORBIDDEN" };
}
~~~

A dependency message or attacker-influenced input could include the word `permission`, causing misclassification. Use **typed domain errors** or explicit server-owned status codes from verified sources.

## 7. Designing a Public Error Allowlist

A sound pattern defines the **set of publishable errors**:

~~~text
INTERNAL DOMAIN ERROR
  |
  +-- KnownPublicError("BAD_USER_INPUT")
  |       -> Fixed public message + approved code
  |
  +-- KnownPublicError("NOT_FOUND")
  |       -> Fixed public message + approved code
  |
  +-- Anything else
          -> Generic message + INTERNAL_SERVER_ERROR
~~~

Principles:

1. **Public error codes** are code-defined from a finite list.
2. **Public messages** are typically literals, never built from raw exceptions.
3. **Developer/private details** reside only in redacted internal logs/traces.
4. **Unknown exception classes/codes** always fall back to a generic error.
5. Fields like `requestId` must be backend-generated or verified.
6. Bound `path` length, error count, and payload size if workflows need limits.
7. Never put raw stack, cause, SQL, or query text into `extensions`.
8. Apply the policy across HTTP and all other GraphQL transports.

### 7.1. Why is a "public allowlist" better than a denylist?

Denylists must anticipate every sensitive string in advance. Whenever libraries change messages, add fields, or shift exception formats, denylists fail. Allowlists emit **only data intentionally constructed by the application**, decoupling public output from dependency internals.

## 8. GraphQL.js: Building a Result Masker

Here is a self-contained example at the **response boundary** using GraphQL.js. It illustrates publishing only approved domain errors while turning everything else into a generic error.

~~~javascript
import { buildSchema, graphql } from "graphql";

// Messages and codes are server-side constants.
const PUBLIC_ERRORS = Object.freeze({
  BAD_USER_INPUT: "Invalid input data.",
  NOT_FOUND: "Resource not found.",
  FORBIDDEN: "Operation not permitted.",
});

class PublicDomainError extends Error {
  constructor(code) {
    super("Public domain error");
    this.name = "PublicDomainError";
    this.code = code;
  }
}

function safeResponsePath(path) {
  if (!Array.isArray(path) || path.length > 12) return undefined;

  const valid = path.every((part) => {
    if (typeof part === "number") {
      return Number.isSafeInteger(part) && part >= 0;
    }
    return typeof part === "string" &&
      /^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(part);
  });

  return valid ? [...path] : undefined;
}

function maskOneError(error, requestId) {
  const original = error.originalError;
  const recognized = original instanceof PublicDomainError &&
    Object.prototype.hasOwnProperty.call(PUBLIC_ERRORS, original.code);

  const code = recognized
    ? original.code
    : "INTERNAL_SERVER_ERROR";

  const message = recognized
    ? PUBLIC_ERRORS[code]
    : "Unable to process request.";

  // Never copy error.extensions, originalError, stack, or cause.
  const sanitized = {
    message,
    extensions: {
      code,
      requestId,
    },
  };

  const path = safeResponsePath(error.path);
  if (path !== undefined) sanitized.path = path;

  return sanitized;
}

function maskExecutionResult(result, requestId) {
  const publicResult = {};

  // Preserve data key if provided by the engine.
  // "data": null and missing "data" are distinct states.
  if (Object.prototype.hasOwnProperty.call(result, "data")) {
    publicResult.data = result.data;
  }

  if (Array.isArray(result.errors) && result.errors.length > 0) {
    publicResult.errors = result.errors.map((error) =>
      maskOneError(error, requestId)
    );
  }

  return publicResult;
}

const schema = buildSchema(
  "type Report { id: ID!, title: String! }" +
  "type Query { report(id: ID!): Report }"
);

const rootValue = {
  async report({ id }, context) {
    if (typeof id !== "string" || id.length > 64) {
      throw new PublicDomainError("BAD_USER_INPUT");
    }

    const record = await context.repository.findReport(id);

    // Do not reveal whether the resource belongs to another tenant.
    if (!record || record.tenantId !== context.actor.tenantId) {
      throw new PublicDomainError("NOT_FOUND");
    }

    return { id: record.id, title: record.title };
  },
};

export async function executeGraphQL(
  source,
  variableValues,
  context
) {
  // context.actor, context.requestId, and repository must be
  // server-created/verified, never taken from raw request JSON.
  const result = await graphql({
    schema,
    source,
    rootValue,
    contextValue: context,
    variableValues,
  });

  return maskExecutionResult(result, context.requestId);
}
~~~

### 8.1. What is protected?

- `PublicDomainError` is a **server-controlled error class**, not a client-chosen string code.
- `PUBLIC_ERRORS` is an **allowlist of exact keys**.
- Syntax/validation errors or non-allowlisted runtime errors receive a generic message.
- Raw `error.extensions` and `originalError` are never copied to responses.
- `data` retains the engine's exact state, including `null`.
- `path` is returned only when structurally valid and bounded; policy may drop it altogether if needed.
- The resolver verifies tenant ownership before returning data.

### 8.2. What this example intentionally does not solve

This is a **masking** example, not a complete HTTP server:

- Lacks authentication, CSRF/security headers, rate limits, and query cost limits.
- Lacks bounds on max operation bytes, variable sizes, query depth/complexity, and error count.
- Lacks GraphQL streaming/subscriptions.
- Lacks HTTP status/content-type handling per transport contract.
- Lacks bounds on GraphQL error counts or JSON result bytes.
- Lacks internal structured logging/tracing with redaction.
- `safeResponsePath` only bounds path shape; it is not an authorization check.
- Lacks role checks on `report` or pagination; code only illustrates tenant ownership.

### 8.3. Trade-off of generic parse/validation errors

Even a misspelled field name returns `"Unable to process request."`. That reduces schema hints, at the cost of developer experience. A policy may permit **a reviewed subset of validation messages** for authenticated developer clients or dev environments. Never enable internal messages in production just for debugging convenience.

## 9. Apollo Server: `formatError` as a Common Extension Point

In Apollo Server (e.g., versions using `@apollo/server`), the `formatError` callback lets you transform response errors. For resolver errors, Apollo provides `unwrapResolverError` in the corresponding API to inspect the underlying error.

Illustrative example:

~~~javascript
import { ApolloServer } from "@apollo/server";
import { unwrapResolverError } from "@apollo/server/errors";

const PUBLIC_MESSAGES = Object.freeze({
  BAD_USER_INPUT: "Invalid input data.",
  FORBIDDEN: "Operation not permitted.",
});

class PublicDomainError extends Error {
  constructor(code) {
    super("Controlled domain error");
    this.code = code;
  }
}

const server = new ApolloServer({
  typeDefs,
  resolvers,

  formatError(formattedError, rawError) {
    const original = unwrapResolverError(rawError);

    const trustedCode =
      original instanceof PublicDomainError &&
      Object.prototype.hasOwnProperty.call(
        PUBLIC_MESSAGES,
        original.code
      )
        ? original.code
        : undefined;

    return {
      message: trustedCode
        ? PUBLIC_MESSAGES[trustedCode]
        : "Unable to process request.",
      // Path can be kept or stripped per policy;
      // this path comes from GraphQL's formatter.
      ...(formattedError.path
        ? { path: formattedError.path }
        : {}),
      extensions: {
        code: trustedCode || "INTERNAL_SERVER_ERROR",
      },
    };
  },
});
~~~

`typeDefs` and `resolvers` must be provided by your application. The example focuses on **never copying raw error details into public extensions**; verify the exact API signature for your **deployed Apollo Server version**, test plugin integration, and enforce your path policy in the real system.

### 9.1. What to avoid in `formatError`

~~~javascript
// ANTI-PATTERN: forwarding raw framework/upstream extensions.
return {
  ...formattedError,
  extensions: {
    ...formattedError.extensions,
    debug: rawError,
  },
};
~~~

`formattedError.extensions` may already hold framework or dependency metadata you must not expose; `rawError` can carry stacks or original causes. **Never use arbitrary object spreading** as a security policy.

### 9.2. Debug/stacktrace configuration

Frameworks may toggle stacktrace output between development and production or via config flags. Always:

- Verify production env/settings; **never assume `NODE_ENV` is always set accurately**.
- Keep debug plugins and exception extensions disabled per policy.
- Test through the **real HTTP entrypoint**, not only unit tests on the mapper.
- Verify logging/tracing plugins and reverse proxies do not inject error info after masking.
- Pin/version-test libraries and check behavior on upgrades.

### 9.3. A public domain error should not carry arbitrary public messages

Even `PublicDomainError` should carry a **stable code** rather than a message derived from client input. Our snippet intentionally uses a fixed message map instead of returning `original.message`.

## 10. Masking Parse, Validation, and Variable Coercion Errors

Some GraphQL errors occur **before any resolver is called**:

~~~graphql
query {
  report(id: ) {
    title
  }
}
~~~

Or a client queries a nonexistent field:

~~~graphql
query {
  report(secretInternalField: "x") {
    title
  }
}
~~~

A GraphQL engine can return detailed parser or validation messages, sometimes including **close field/type name suggestions**. Those hints help developers yet can leak extra schema information when an endpoint restricts metadata.

### 10.1. Why resolver-level `try/catch` is not enough

Wrapping only the `report` resolver in `try/catch` misses syntax and validation errors handled by the GraphQL parser/validator, which **never enter resolver code**. Masking must live at the **execution-result boundary** or in framework error-formatting hooks covering the entire pipeline.

### 10.2. Policies can vary by audience

| Audience | Illustrative policy |
| --- | --- |
| Anonymous public endpoint | Generic message for syntax/schema errors outside a stable code set |
| Authenticated regular client | Fixed messages for select input errors per contract |
| Internal developer sandbox | Expanded schema/validation info based on permissions and environment |
| Production administrator | View details in dedicated observability, not public GraphQL errors |
| Automated service client | Stable error code + correlation ID, no stacks or query text |

**Never trust a client-sent `X-Debug: true` header to enable stack traces.** When developer diagnostics are needed, use authenticated/authorized internal channels and internal logging.

### 10.3. Masking does not replace request validation

Malformed queries must be rejected cleanly—never try to auto-correct field names or loosen the schema to "help clients." Hiding error text does not make a query valid to run. Enforce spec-compliant parsing/validation and limits before execution.

## 11. Error Masking and Schema Introspection

GraphQL supports introspection for clients and dev tools to explore the schema. A system can enable or restrict introspection per product design.

Keep distinct:

1. **Schema introspection policy:** who may query which types/fields exist?
2. **Validation error policy:** emit suggestions and type names on bad queries?
3. **Resolver error policy:** hide stacks/DB details when a field fails?
4. **Authorization:** is the caller permitted to read data and run mutations?

**Disabling introspection is not an authorization control.** If a field exists and the resolver lacks permission checks, attackers can still call it once they know or guess the name.

### 11.1. Avoiding schema enumeration through errors

When an endpoint intentionally avoids publishing its schema to anonymous callers, validation errors like `"Did you mean secretAdminField?"` leak metadata against policy. Replace with generic public messages or an approved subset of validation details while keeping full **query validation** active.

### 11.2. Do not over-mask to cover up a flawed schema

If an internal field must not appear on a public API, hiding error messages **does not remove the field from the schema**. Fix schema exposure and resolver authorization properly.

## 12. Authorization Errors: Beware Resource Existence Oracles

Suppose Tenant A sends:

~~~graphql
query {
  report(id: "tenant_b_report") {
    id
    title
  }
}
~~~

If the server responds:

~~~text
Report exists but belongs to tenant B.
~~~

the message leaks **both existence and ownership** of an unauthorized resource.

A policy can return the same message:

~~~text
Resource not found.
~~~

for both **nonexistent** and **not permitted to know it exists**, depending on your threat model. Internally, logs can still record the exact cause for investigations where privacy policy permits.

### 12.1. Distinguishing authentication and authorization

- Unauthenticated session: `UNAUTHENTICATED`.
- Authenticated session, disallowed operation: `FORBIDDEN`.
- Resource ID that could leak existence: `NOT_FOUND` or unified message.
- Authorized operation, data-source failure: `INTERNAL_SERVER_ERROR`.

No single mapping fits every API; what matters is **public status never leaks info the actor is not permitted to know**.

### 12.2. Masking must align with `data`

Even if the public error says `NOT_FOUND`, the resolver must never emit metadata of another tenant's object in `data` or sibling fields, and never copy exception data into GraphQL `extensions`.

### 12.3. Timing and side channels

Unifying error messages does not eliminate all inference channels: differences in processing time, response size, cache status, or error paths can still leak info. Assess according to risk and permissions. Never claim "identical messages" guarantee complete anti-enumeration protection.

## 13. Partial Data and Null Bubbling

GraphQL defines null handling via the schema:

~~~graphql
type Query {
  report(id: ID!): Report
  viewer: Viewer!
}

type Report {
  id: ID!
  title: String!
}

type Viewer {
  displayName: String!
}
~~~

If nullable `report` errors, `data.report` becomes `null` while `viewer` still returns data. If a `Non-Null` field fails or returns null illegally, the GraphQL executor **propagates null up to the parent** until reaching a nullable field, sometimes turning top-level `data` into `null`.

### 13.1. Error masking must not break non-null semantics

Replacing `errors[].message` while **fabricating fake default data** to prevent null bubbling corrupts business semantics.

Anti-pattern example:

~~~javascript
// Do not fabricate fake data just to appear successful.
result.data.report = {
  id: requestedId,
  title: "Unknown"
};
~~~

If `report` is unauthorized or the service failed, inventing an object can feed untrusted data into client logic.

### 13.2. Keep `data` and `errors` faithful to the cause

Maskers should transform **error objects**, never delete errors or invent data. Clients handling partial data rely on `path` and approved error codes to tell which field failed.

### 13.3. `path` contains client-chosen aliases

Query:

~~~graphql
query {
  customAlias: report(id: "rpt_123") {
    title
  }
}
~~~

The error path can be `["customAlias"]` instead of `["report"]`. Aliases are **client-controlled**. Never use raw paths as unbounded log keys or metric labels; when returning them to clients, bound length and format. When `path` is needed to render partial results, **preserve bounded paths**, never treating `path` as proof of permissions.

## 14. Extensions: Metadata Must Not Become an Exception Dump

GraphQL `extensions` is convenient for machine-readable error metadata, yet turns into a leak channel if code copies objects blindly.

Avoid:

~~~json
{
  "errors": [
    {
      "message": "Operation failed",
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "dbQuery": "SELECT ...",
        "connectionString": "...",
        "stacktrace": ["..."],
        "upstreamResponse": {"authorization": "..."}
      }
    }
  ]
}
~~~

Prefer:

~~~json
{
  "errors": [
    {
      "message": "Unable to process request.",
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "requestId": "req_abc123"
      }
    }
  ]
}
~~~

### 14.1. Keep public metadata minimal and stable

Consider:

- `code`: a code from the allowlist.
- `requestId`: server-generated/verified correlation ID.
- `retryable`: server-determined Boolean for safe retries.
- `retryAfterSeconds`: bounded value per throttling policy.
- `field`: fixed business field name, avoiding raw user text unless needed.

Never expose:

- `stack`, `cause`, `exception`, runtime classpaths.
- SQL queries, connection strings, tokens, cookies, raw headers.
- Full GraphQL variables containing secrets/PII.
- Raw error contents from uncontrolled microservices.
- Internal security decisions such as the tenant owner of a denied resource.

### 14.2. `extensions.code` is not a standard authorization oracle

GraphQL clients and frameworks use varying code conventions. Never build security decisions solely from codes emitted by **untrusted clients or subgraphs**; the executing server must check authorization itself.

## 15. Request IDs: Internal Lookup Without Leaking Stacks

A correlation ID lets support and incident responders locate detailed logs without sending stack traces to clients:

~~~json
{
  "message": "Unable to process request.",
  "extensions": {
    "code": "INTERNAL_SERVER_ERROR",
    "requestId": "req_abc123"
  }
}
~~~

### 15.1. Request ID provenance

- Prefer server/gateway-generated IDs.
- If accepting a client correlation header, **validate schema and length**, and distinguish it from the internal trusted trace ID.
- Never treat request IDs as authorization tokens.
- Never use raw user-supplied IDs as dynamic metric labels.
- Never insert unvalidated request IDs into HTTP headers or plaintext logs.

### 15.2. Never embed PII in IDs

Avoid IDs containing emails, usernames, access tokens, or tenant secrets. Correlation IDs should be opaque, length-bounded values revealing no unnecessary internal structure.

### 15.3. Support workflow

Client shares `requestId` with support → authorized support looks up **private logs/traces** → system verifies scope/role before showing stacks/diagnostics. Public APIs must never expose an unauthenticated "send requestId to fetch full stack trace" endpoint.

## 16. Structured Logging: Detailed Errors in the Right Place

Masking does not mean discarding operational telemetry. Engineers need root causes to fix bugs, yet **logs are a separate sink with their own sensitive-data concerns**.

Internal log event example:

~~~json
{
  "event": "graphql_execution_failed",
  "service": "report-api",
  "request_id": "req_abc123",
  "operation_type": "query",
  "error_category": "DATA_SOURCE_FAILURE",
  "public_error_code": "INTERNAL_SERVER_ERROR",
  "duration_ms": 128,
  "resolver": "Query.report"
}
~~~

This log is **illustrative**, not a live event. Principles to apply:

1. Fixed field names and structured serializers.
2. Log sufficient diagnostic cause with controlled redaction.
3. Avoid logging full queries/variables that can carry credentials/PII.
4. Never build metric labels from user aliases, query text, or raw inputs.
5. Bound exception stacks and frame counts.
6. Enforce RBAC and retention on log storage.
7. Prevent users/tenants from querying detailed logs outside their scope.
8. Include `requestId` to link public errors to private diagnostics.

### 16.1. Why not log all GraphQL variables?

GraphQL mutations often pass passwords, tokens, PII, or payment metadata in variables. Logging raw variables leaks secrets even when error masking works. To observe request shape, log **operation type, persisted-operation ID, allowlisted variable keys, and sizes**—never all values.

### 16.2. Log injection

Downstream error messages may contain newlines or terminal control characters. Serialize logs using JSON/logfmt serializers matching log grammar; **never concatenate raw `error.message` into plaintext log lines**. Masking public responses does not replace log field encoding.

## 17. Tracing and Observability: Avoid Leaking Sensitive Data in Span Attributes

APM/tracing tools can auto-capture exceptions:

~~~text
exception.type
exception.message
exception.stacktrace
db.statement
http.url
graphql.operation.name
graphql.variables
~~~

These fields can capture secrets or user data depending on SDK instrumentation.

### 17.1. Two distinct policies

- **Public response policy:** strictly minimal—code + fixed message + correlation ID.
- **Internal trace policy:** sufficient for diagnostics, redacted, retention-bound, and access-controlled.

Never let SDK debug toggles leak stacks into GraphQL `extensions` in production. Review tracing configs alongside HTTP response formatters.

### 17.2. Client-supplied operation names

GraphQL `operationName` can be chosen by the client. When used as a metric label, bound cardinality, validate format, and prefer allowlists or persisted operation IDs. A self-declared operation name is never trustworthy for identifying a security principal.

## 18. Federation/Gateway: Subgraph Errors Must Cross a Trust Boundary

In GraphQL federation, a gateway aggregates data from multiple **subgraphs**. Each subgraph can emit `errors` with `message`, `path`, `locations`, and `extensions`.

Mistake:

~~~javascript
// ANTI-PATTERN: gateway copies upstream errors verbatim.
response.errors.push(...subgraphResponse.errors);
~~~

Subgraphs may expose:

- Internal service names and URLs.
- SQL/ORM errors.
- Stack traces from another framework.
- Inconsistently defined extension codes.
- Tenant metadata or sensitive arguments.
- Upstream correlation IDs inappropriate for public release.

### 18.1. Mask at each layer

1. **Subgraph:** strip sensitive details before leaving the service boundary.
2. **Gateway:** enforce a unified public error policy and never forward blindly.
3. **Client-facing edge:** never append debug data after masking.
4. **Logs/traces:** correlate gateway and subgraphs internally, restricted to authorized users/roles.

Internal subgraphs communicating over trusted channels need not mask identically to the gateway, yet **the gateway remains the final public boundary**.

### 18.2. Never trust upstream `extensions.code` as authorization

A subgraph might emit `FORBIDDEN` or `NOT_FOUND`, yet the gateway needs an authoritative classification policy per service contract rather than letting arbitrary upstream text/codes dictate unverified public semantics.

### 18.3. Preserve `path`/`locations` where appropriate

Gateways can remap error paths to the client selection set. When keeping `path` for partial data, validate format and bound size; never leak internal federation service paths or subgraph routing details in extensions.

## 19. GraphQL Subscriptions and Incremental Responses

GraphQL does not always emit **one single JSON response**. Transports include:

- Subscriptions over WebSockets.
- GraphQL over Server-Sent Events (SSE).
- Incremental delivery with `@defer`/`@stream` where supported.
- Long-running operations, streaming, or live queries.

When sending **multiple payloads**, an error can occur **after HTTP headers are sent**. Masking only at `res.json(finalResult)` misses subsequent error chunks.

### 19.1. Policy for every payload

- Pass every error object/patch through the sanitizer.
- Never put raw upstream errors into WebSocket close reasons or SSE comments.
- Never log raw secret payloads just to "debug streams."
- Provide a transport-compliant way to signal operation termination or terminal errors.
- Enforce authentication, authorization, and rate limits while subscriptions stay open.
- Clean up and close resources on client disconnect.

**Never assume HTTP status can change once streaming begins.** Design error semantics for each transport.

## 20. HTTP Status Codes and GraphQL Errors

A GraphQL error **does not equal** an HTTP transport-layer failure.

Common cases:

- Malformed HTTP request, invalid JSON body, or unsupported content type: typically **HTTP 4xx**.
- GraphQL document syntax/validation error: transport status depends on the GraphQL-over-HTTP media type and server contract.
- Resolver field error alongside partial `data`: commonly HTTP 200 with `errors`.
- Authentication failure in HTTP middleware: may return 401/403 before GraphQL execution.
- Upstream/proxy outage: may return non-GraphQL 502/503/504 outside GraphQL JSON.

### 20.1. Do not hardcode "every GraphQL error must return HTTP 500"

If `report` hits a business error while the query returns partial data, HTTP 500 for the whole response can break transport contracts and client behavior. Conversely, do not force invalid HTTP requests to return 200 when server/network specs require 4xx.

### 20.2. `Content-Type` and transport specs

Some GraphQL-over-HTTP deployments support `application/graphql-response+json`, where HTTP status selection for request errors differs from legacy `application/json`. Verify your transport spec version, negotiation, and client library behavior.

**Masking governs GraphQL error objects**, whereas HTTP status is a **transport/protocol contract** decision. Keep them consistent without conflating them.

## 21. Error Codes for Retries and Idempotency

Not every error is safe to retry:

| Public error | Auto-retry? | Notes |
| --- | --- | --- |
| `BAD_USER_INPUT` | No, unless input changes | Client must fix input |
| `UNAUTHENTICATED` | Possible after token refresh/auth flow | Never retry infinitely |
| `FORBIDDEN` | No | Permissions do not change via retries |
| `NOT_FOUND` | Business-dependent | Do not assume resource will appear |
| `RESOURCE_LIMIT` | Possible after backoff/quota reset | Use safe `retryAfter` policy |
| `SERVICE_UNAVAILABLE` | Possible with backoff | Only if operation is idempotent or uses an idempotency key |
| `INTERNAL_SERVER_ERROR` | Not by default | Mutation may have caused side effects before failing |

### 21.1. Mutations with side effects: proceed with caution

If `createPayment` writes to the database and then fails building the response, the client receives a generic error. Retrying without idempotency creates duplicate transactions. **Masking does not imply mutation rollback.**

Public errors should advertise retryability only when backend semantics guarantee it; never let clients assume `INTERNAL_SERVER_ERROR` means "nothing happened."

### 21.2. Never expose internal error details as a "retry hint"

Never return raw transaction IDs, SQL deadlock details, or upstream tokens to explain retries. To signal retryability, use a Boolean/stable code and server-determined bounded delay.

## 22. Security Errors and User Enumeration

These two messages leak sensitive state:

~~~text
Email exists in the system, but the password is wrong.
No account found for this email.
~~~

In authentication, password-reset, or invite flows, design public messages under an anti-enumeration policy:

~~~text
If the information is valid, next instructions will be sent.
~~~

Depending on the feature, even differing GraphQL `extensions.code` values like `USER_NOT_FOUND` versus `WRONG_PASSWORD` leak just as much as `message`.

### 22.1. Mask codes too, not just messages

A response with a generic message yet distinct codes:

~~~json
{
  "message": "Authentication failed.",
  "extensions": {
    "code": "EMAIL_EXISTS"
  }
}
~~~

still leaks what you wanted to hide. Audit **the entire public error shape**, including HTTP status, error code, path, response size, and timing.

### 22.2. Rate limits and auditing

Preventing enumeration also needs rate limiting, anti-automation, abuse monitoring, and proper auth flows. Error masking does not replace those controls.

## 23. GraphQL Error Masking Does Not Fix Injection in Resolvers

An application may accept a GraphQL variable:

~~~graphql
query Search($term: String!) {
  searchReports(term: $term) {
    id
    title
  }
}
~~~

If the resolver concatenates `term` into SQL:

~~~python
# ANTI-PATTERN: GraphQL variables remain untrusted data.
sql = "SELECT id, title FROM reports WHERE title LIKE '%" + term + "%'"
~~~

then **SQL injection** still exists even if every error is masked to `INTERNAL_SERVER_ERROR`. Only the error text is hidden; the query-execution vulnerability remains.

### 23.1. Sink-specific defenses

- SQL/NoSQL: parameterized queries and typed query builders.
- OS commands: direct APIs or argv arrays, never shell interpolation.
- Templates: trusted template sources, untrusted variables strictly as data.
- HTML: contextual output encoding and safe DOM APIs.
- URLs/paths: canonicalization, allowlists, authorization, and filesystem-safe APIs.
- Regexes: literal escaping and resource limits.
- GraphQL: field/argument schema validation, resolver authorization, query cost controls.
- **GraphQL errors:** public allowlists, sanitization, tracing/logging policies.

Masking is **an information-boundary layer**, not a substitute for deeper security controls.

## 24. Query Complexity, Depth, and Batching

An attacker can submit GraphQL queries with many nested fields, aliases, or batched operations to exhaust resources.

Illustrative query with two aliases:

~~~graphql
query {
  first: report(id: "rpt_1") { title }
  second: report(id: "rpt_2") { title }
}
~~~

Errors on both fields produce multiple error objects. In huge queries, error counts and error payloads can grow dramatically.

### 24.1. Complementary resource controls

- Cap request body and variable bytes.
- Enforce query depth and complexity/cost budgets.
- Cap aliases, selections, directives, and field counts as needed.
- Batch/cache resolvers with properly scoped DataLoaders.
- Enforce pagination limits and query/DB timeouts with cancellation.
- Bound subscription concurrency and event rates.
- Cap max public error count/bytes **per contract**, without silently masking failures into fake success.
- Apply rate limits and circuit breakers per actor/tenant.

### 24.2. Why error masking does not replace complexity limits

Even when returning a single generic message, the server may have already executed thousands of resolvers and hit the database repeatedly. DoS occurs **before** response masking.

### 24.3. Handling too many errors

If a system caps error counts, define a clear policy signaling incomplete results; never drop most errors and pretend the request succeeded. For requests rejected by query budgets, emit **one error with code `RESOURCE_LIMIT`** before execution.

## 25. Difference Between Public GraphQL Errors and Private Exceptions

Code organization pattern:

~~~text
Domain / infrastructure exception
    - type: DatabaseUnavailable
    - stack/cause: private
    - retry semantics: internal
               |
               v
         Error classifier
               |
               +--> PublicDomainError, known code
               |
               +--> Generic internal error
               |
               v
    GraphQL public error serializer
               |
               v
    message + approved extensions + optional path
~~~

### 25.1. Raw exceptions are not an API contract

Database drivers, cloud SDKs, and frameworks change messages and stacks across versions. Never expose them as public APIs. Define error codes around **server-controlled business semantics**.

### 25.2. Keep cause chains internal per policy

Some languages provide `cause` chains. They help internal logs/traces, but never put `cause` or `stack` into `errors[].extensions`. Apply redaction when logging because even nested causes can hold secrets.

### 25.3. Never build public errors from raw upstream JSON

An upstream service might return:

~~~json
{"error":{"message":"Internal DB URL ...","code":"FORBIDDEN"}}
~~~

Do not copy `message` and `code` directly into GraphQL. Map **verified upstream statuses/contracts** to internal errors and then through the public allowlist. Distinguish trusted upstreams from data an attacker could influence.

## 26. Case Study: Multi-Tenant Reporting Dashboard

A platform lets tenants A and B view reports. GraphQL schema:

~~~graphql
type Query {
  report(id: ID!): Report
}

type Report {
  id: ID!
  title: String!
  downloadUrl: String
}
~~~

### 26.1. Flawed design

~~~javascript
async function report(_, { id }, ctx) {
  try {
    return await ctx.db.reportById(id);
  } catch (err) {
    throw new GraphQLError(err.message, {
      extensions: {
        code: err.code,
        query: err.sql,
        stack: err.stack,
      },
    });
  }
}
~~~

Flaws:

1. DB error messages and SQL queries go straight to clients.
2. Library `err.code` becomes a public code without policy filtering.
3. No check verifying which tenant's report the actor may view.
4. `downloadUrl` may expose a sensitive signed URL to the wrong actor.
5. GraphQL formatters may add stack/exception metadata if debug flags are misconfigured.
6. Similar mutations or report jobs may cause side effects before erroring.
7. Gateway error masking might miss subscriptions/streaming.

### 26.2. Better design

Resolver:

~~~javascript
async function report(_, { id }, ctx) {
  if (typeof id !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(id)) {
    throw new PublicDomainError("BAD_USER_INPUT");
  }

  // Repo scopes by actor itself. Never query globally then leak metadata.
  const record = await ctx.repository.findAuthorizedReport(
    ctx.actor,
    id
  );

  if (!record) {
    throw new PublicDomainError("NOT_FOUND");
  }

  return {
    id: record.id,
    title: record.title,
    // downloadUrl issued under permissions in a dedicated resolver.
  };
}
~~~

Server:

- Authenticate and build a trusted actor context.
- Validate variables and query budgets.
- Resolvers call authorization-aware repositories.
- Generic errors go through a central mask without copying raw exceptions.
- Log internal failures with `requestId`, redaction, and access control.
- Clients receive only fixed codes and messages.
- Artifact download endpoints re-verify permissions independently.

`PublicDomainError` and `ctx.repository.findAuthorizedReport` are **application interfaces**, not GraphQL built-ins. Real safety depends on the concrete authorization implementation, race protection, and caching isolation.

### 26.3. Acceptance criteria

- Zero stacks, SQL, connection strings, or tokens in `errors`.
- Tenant A users cannot learn private report names or IDs of Tenant B via `data` or `errors`.
- Unauthorized resource errors emit an anti-enumeration public message.
- DB and upstream failures emit a generic public message.
- Public `requestId` links to private logs without granting log access.
- Partial data and null bubbling follow the schema.
- HTTP/clients inspect `errors` even when `data` is present.
- Gateways/subgraphs never reintroduce debug fields.
- Tested across parse, validation, execution, and subscriptions if supported.
- Query cost and rate limits operate independently of masking.

## 27. Unit Tests: No Internal Error Leaks

Node.js `node:test` example testing the mapper from Section 8:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("unknown error becomes generic", () => {
  const raw = {
    message: "SELECT private_token FROM users",
    path: ["report"],
    extensions: {
      stacktrace: ["internal.js:42"],
      dbHost: "db.internal",
    },
    originalError: new Error("secret connection string"),
  };

  const safe = maskOneError(raw, "req_test123");

  assert.equal(safe.message, "Unable to process request.");
  assert.equal(
    safe.extensions.code,
    "INTERNAL_SERVER_ERROR"
  );
  assert.equal(safe.extensions.requestId, "req_test123");

  const serialized = JSON.stringify(safe);
  assert.equal(serialized.includes("private_token"), false);
  assert.equal(serialized.includes("db.internal"), false);
  assert.equal(serialized.includes("connection string"), false);
  assert.equal(serialized.includes("stacktrace"), false);
});

test("known domain error uses fixed message", () => {
  const raw = {
    message: "Sensitive original message",
    originalError: new PublicDomainError("NOT_FOUND"),
    path: ["report"],
  };

  const safe = maskOneError(raw, "req_test123");

  assert.equal(safe.extensions.code, "NOT_FOUND");
  assert.equal(safe.message, "Resource not found.");
  assert.equal(
    JSON.stringify(safe).includes("Sensitive original"),
    false
  );
});

test("unrecognized public error code is rejected", () => {
  const raw = {
    originalError: new PublicDomainError("LEAK_SECRET"),
    message: "Sensitive",
  };

  const safe = maskOneError(raw, "req_test123");
  assert.equal(safe.extensions.code, "INTERNAL_SERVER_ERROR");
});

test("unsafe or oversized path is dropped", () => {
  const raw = {
    originalError: new Error("private"),
    path: ["x".repeat(1000), "report"],
  };

  const safe = maskOneError(raw, "req_test123");
  assert.equal("path" in safe, false);
});
~~~

These tests assume `maskOneError` and `PublicDomainError` are imported from the example module. **They are conceptual illustrations, not tests executed during authoring.**

### 27.1. Testing absence of raw extensions

A vital check is confirming **raw `GraphQLError` metadata is never spread**. Inject a fake secret field into `extensions` in a test and assert the output omits it.

### 27.2. Testing that users cannot choose public codes

If any user-controlled field resembles `code`, prove it cannot set the public `extensions.code`. An exception or raw upstream payload carrying `code="FORBIDDEN"` is not necessarily a real authorization failure; only a trusted classifier decides.

## 28. Integration Tests with Real GraphQL Execution

Unit-testing a mapper is insufficient if an HTTP route returns `error.stack` at another layer. Write integration tests through the GraphQL API or GraphQL.js execution boundary.

Example:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import { buildSchema, graphql } from "graphql";

const schema = buildSchema(
  "type Query { report(id: ID!): String }"
);

test("resolver error is masked, data semantics preserved", async () => {
  const result = await graphql({
    schema,
    source: '{ report(id: "rpt_123") }',
    rootValue: {
      report: () => {
        throw new Error("DB hostname and private SQL");
      },
    },
  });

  const safe = maskExecutionResult(result, "req_test123");

  assert.equal(safe.data.report, null);
  assert.equal(safe.errors.length, 1);
  assert.equal(
    safe.errors[0].extensions.code,
    "INTERNAL_SERVER_ERROR"
  );
  assert.equal(
    JSON.stringify(safe).includes("private SQL"),
    false
  );
});

test("validation errors are also masked", async () => {
  const result = await graphql({
    schema,
    source: "{ unknownField }",
  });

  const safe = maskExecutionResult(result, "req_test123");
  assert.equal(Array.isArray(safe.errors), true);
  assert.equal(
    JSON.stringify(safe).includes("Did you mean"),
    false
  );
});
~~~

`result.data.report` is `null` because the sample schema makes `report` nullable. For a `String!` field, null bubbling alters `data`; match tests to your real schema.

### 28.1. Inspect both response bodies and headers

A route might mask the JSON body while stuffing raw exceptions into custom HTTP headers, reverse-transmitted logs, or proxy error pages. Integration tests should verify **HTTP status, content type, headers, JSON body, and CORS/error middleware**.

### 28.2. Never emit raw exceptions in WebSocket close reasons

When using GraphQL subscriptions, test error payloads across that transport too. Never rely solely on HTTP query integration tests to claim all error paths are masked.

## 29. GraphQL Error Masking Test Matrix

| Scenario | Expectation |
| --- | --- |
| Invalid GraphQL syntax | Bounded public error; no parser internals leaked beyond policy |
| Unknown field/type | No schema hints leaked if discovery is restricted |
| Invalid variable coercion | Appropriate public validation code; secret variables not echoed |
| Resolver throws generic `Error` | Generic message and code |
| Resolver throws valid `PublicDomainError` | Fixed public message and known code |
| Resolver throws unallowlisted code | Generic error |
| Error carries `extensions.stacktrace` | Stripped from public output |
| Error carries SQL/DB host/secret | Stripped from public output |
| Upstream returns raw body with token | Never copied into public extensions |
| Error path has long alias | Bounded or dropped per policy |
| Partial data | Preserves valid field data and errors |
| Non-null field failure | Preserves schema-compliant null propagation |
| Many errors | Count/size obeys contract; never fakes success |
| Missing authentication | Correct public state; no session internals leaked |
| Cross-tenant report ID | Leaks zero unauthorized resource metadata |
| Account enumeration | Messages/codes indistinguishable per policy |
| Gateway/subgraph error | Public gateway mask hides subgraph internals |
| WebSocket subscription error | Payloads/close reasons carry no private causes |
| SSE/incremental error | Every chunk masked |
| Production debug settings | Stack traces and dev diagnostics suppressed |
| HTTP transport error | Status/content type match contract |
| Trace/log events | Correlated, redacted, role-restricted |
| Query complexity exceeded | Early rejection without heavy resolver load |
| Mutation fails after side effect | Retry policy and idempotency tested |
| Library upgrade | Error serializer and plugin regressions checked |
| Client UI | Never renders raw error messages as HTML/JS |
| Multi-tenant log access | Other tenants cannot read private diagnostics |
| Persisted queries | Unknown operation IDs handled cleanly in public output |

## 30. Error Masking on the Client and UI

Clients must handle errors responsibly too:

~~~javascript
function renderGraphQLError(container, error) {
  const code = error?.extensions?.code;

  const displayText =
    code === "BAD_USER_INPUT"
      ? "Please check the entered data."
      : "An error occurred. Please try again.";

  // Never insert error.message into HTML source.
  container.textContent = displayText;
}
~~~

### 30.1. The client cannot be the only place masking errors

If the server returns a stack trace and the UI displays a generic string, the sensitive data **already left the server** and sits in network responses and devtools. Masking must happen at the **server boundary**, not only in the frontend.

### 30.2. Never pass raw errors to `innerHTML`

Error messages can hold user-controlled text, especially if servers or upstreams echo input. When rendering text in the UI, use safe text binding/`textContent`. If linking to a help page, select the URL from a code-controlled map rather than reading a raw URL from error extensions.

### 30.3. UX can let users copy `requestId`

Let clients display and copy a server-generated/verified `requestId` for support. Never turn `requestId` into an unauthenticated endpoint exposing private logs or stacks.

## 31. Classifying Errors in Sensitive Mutations

A GraphQL mutation can alter critical state:

~~~graphql
mutation CreateExport($id: ID!) {
  createExport(reportId: $id) {
    jobId
    status
  }
}
~~~

Suppose the backend:

1. Successfully writes an export job.
2. Queue service times out.
3. Resolver throws an exception.
4. Masker returns a generic error.

The client cannot tell whether the job was created. Retrying without idempotency creates two jobs. Therefore:

- Domain models need **idempotency keys** or deduplication when operations are retryable.
- Verify transaction/queue consistency.
- Public docs/codes must not promise "no side effects occurred" unless guaranteed.
- Provide authorized status-querying alongside mutation results where appropriate.
- Never return raw queue exceptions just to explain state.

Masking protects private diagnostics, **not transactional correctness**.

## 32. Error Masking and Persisted Operations

Systems can use **persisted queries/allowlisted operations** to limit which queries clients may submit, shrinking schema exploration and query-cost abuse.

Still:

- Operation allowlists do not replace resolver authorization.
- Unknown persisted-operation IDs need controlled public errors.
- Never dump the full operation list inside an error.
- Validate client-sent hashes/operation IDs; never use them as raw log labels.
- If an endpoint still accepts arbitrary operations, enforce policy there too.
- Errors from persisted-query resolvers still need masking.

### 32.1. Never treat an operation hash as a secret capability

Query hashes identify operations; never assume a hash proves the actor is authorized to read data. Authentication and tenant/resource authorization remain mandatory.

## 33. Common Misconceptions

**"GraphQL errors only happen when HTTP status is 500."** No. Resolver errors can appear in responses with partial `data` and HTTP 200.

**"Wrapping every resolver in `try/catch` is enough."** No. Parser/validation errors, gateway/subgraph errors, subscription errors, and framework plugins take other paths.

**"Deleting `errors` eliminates leaks."** No. Clients lose failure signals and misinterpret partial or null data.

**"Turning on production mode removes the need to test."** No. Configs, plugins, or versions can still leak stacks or extensions; verify against the real runtime.

**"`extensions` isn't `message`, so stacks can go there."** False. Clients read `extensions` too.

**"Database driver exception messages are already sanitized."** There is no guarantee driver messages are safe for public callers.

**"Replacing `message` with a generic string is enough."** Not if `extensions`, error codes, paths, response headers, or `data` still leak sensitive details.

**"Returning `FORBIDDEN` for cross-tenant resources is always safe."** It can leak existence; choose public classifications per your threat model.

**"Disabling introspection is authorization."** No. Resolver and resource ACLs must still run independently.

**"Masking SQL errors fixes SQL injection."** No. Parameter binding and query construction must still be verified.

**"All error codes in `extensions` are GraphQL standards."** No. Codes and semantics are framework- or application-defined.

**"Apollo `formatError` catches all errors outside GraphQL."** No. HTTP middleware, proxy-generated errors, and streaming paths can bypass it.

**"Masking at the subgraph means the gateway needs none."** Do not assume that. The gateway is the public boundary and may add or transform metadata.

**"Request IDs can be taken arbitrarily from clients."** No. Values must be server-generated or validated, length-capped, and safe against log/header injection.

**"Logging full errors is always safe because logs are internal."** No. Logs hold PII/secrets and carry log-injection, access-control, and retention risks.

**"The client displays generic text anyway, so the server can send stacks."** No. Network payloads still expose the data.

**"GraphQL `data: null` is identical to omitting `data`."** No. Request errors and execution results carry distinct semantics that masking must not break.

**"Returning fewer errors is always safer."** Dropping errors breaks contracts and creates fake successes—introducing new business bugs.

**"A retryable public error guarantees the mutation didn't run."** No. Enforce idempotency and transaction semantics.

**"GraphQL is HTTP JSON only."** No. Subscriptions and incremental delivery emit errors over WebSockets, SSE, and streaming.

## 34. Code Review Checklist — GraphQL Error Masking

1. Which exact GraphQL engine, framework, and transport versions does the server run?
2. Are **all public error emission paths** mapped: parse, validate, execute, gateway, subscriptions?
3. Are public `message` strings taken from a fixed allowlist rather than raw exceptions?
4. Are stacks, causes, DB queries, connection strings, hostnames, tokens, and source paths blocked from responses?
5. Are `extensions` strictly controlled without spreading raw error metadata?
6. Are public error codes chosen by a backend classifier rather than forwarded straight from upstreams or clients?
7. Do unknown exceptions/codes fall back consistently to a generic error?
8. Are trusted domain errors distinguished from arbitrary `GraphQLError` instances thrown by libraries/plugins?
9. Do client-facing input errors use safe messages without echoing secrets or PII?
10. Do unknown-field validation suggestions align with your schema-discovery policy?
11. Are introspection controls kept separate from authorization?
12. Are resolver, object, field, and tenant/resource ACLs verified independently of masking?
13. Do not-found/forbidden responses avoid resource/account enumeration where required?
14. Are `data` and `errors` preserved per GraphQL execution semantics?
15. Do nullable/non-null fields bubble nulls accurately without inventing dummy data?
16. Do `path` and `locations` obey retention and size-bounding policies?
17. Are client-chosen aliases, paths, and `operationName` kept out of free-form log/metric labels?
18. Does `requestId` have a trusted source and schema without containing PII or secrets?
19. Are private structured logs/traces redacted and access-controlled?
20. Is logging of query text and variables restricted, especially passwords and tokens?
21. Does the gateway mask subgraph errors and avoid forwarding raw `extensions`?
22. Are WebSocket close reasons and SSE/incremental payload errors checked?
23. Do HTTP status codes and content types match the GraphQL transport contract and media type?
24. Are query depth, complexity, alias counts, request sizes, rates, and error sizes bounded?
25. Do SQL, NoSQL, shell, template, and URL sinks in resolvers have independent injection defenses?
26. Do mutations enforce idempotency and retry policies when errors follow side effects?
27. Are `SERVICE_UNAVAILABLE` and `RESOURCE_LIMIT` retry semantics server-determined?
28. Does the client UI render errors safely as text rather than raw `innerHTML`?
29. Do tests cover unknown errors, known errors, raw extensions, parse/validation, null bubbling, and partial data?
30. Do integration tests exercise real routes, gateways, and supported transports?
31. Are production debug flags and plugin behaviors re-tested after upgrades?
32. Is the error code contract documented for clients with a deprecation/migration plan?
33. Are security-sensitive failures audited without leaking tenant metadata to clients?
34. Is there an incident support workflow using request IDs without public diagnostics endpoints?

## 35. Hands-On Exercises

### Exercise 1 — Classifying errors

A response includes a SQL error inside `message` and `extensions.exception.stacktrace`.

**Task:** identify what must be masked, design a public error with code `INTERNAL_SERVER_ERROR` and a request ID, and state where original details should be stored safely.

### Exercise 2 — Request errors vs. execution errors

One query misspells a field name; another parses cleanly yet its resolver throws an exception.

**Task:** distinguish when each occurs, explain why resolver-level `try/catch` is insufficient, and show how to test `formatError`/result sanitizers for both.

### Exercise 3 — Partial data

A query requests `viewer` and `report`, where nullable `report` fails.

**Task:** produce a response with valid `viewer` data, `report: null`, and one masked error; explain why `errors` must not be deleted.

### Exercise 4 — Null bubbling

The schema defines `viewer: Viewer!` and `displayName: String!`. The `displayName` resolver fails.

**Task:** trace null propagation up to the nullable boundary or top-level `data`; explain why a masker must never fill in a fake `displayName`.

### Exercise 5 — Account enumeration

An email registration mutation returns `EMAIL_ALREADY_EXISTS` or `EMAIL_NOT_FOUND` depending on input, even with a generic message.

**Task:** design an anti-enumeration public code/message policy paired with independent rate limiting and abuse monitoring.

### Exercise 6 — Apollo extension leakage

A `formatError` callback replaces `message` with a generic string yet preserves `...formattedError.extensions`.

**Task:** fix it with an allowlist of approved extensions; test that `stacktrace` and `dbHost` are stripped.

### Exercise 7 — Federation

A gateway receives raw subgraph errors carrying `extensions.serviceName` and `extensions.sql`.

**Task:** design masking policies at subgraph and gateway, log correlation, and tests verifying topology does not leak.

### Exercise 8 — GraphQL mutation idempotency

A mutation creates a job successfully, then fails with a queue timeout.

**Task:** explain why a generic error does not prove zero side effects occurred; propose an idempotency key, status query, and retry policy.

### Exercise 9 — Multi-tenant reports

Tenant A requests Tenant B's ID; the server responds "Resource belongs to tenant B."

**Task:** fix resolver authorization and error classification to curb resource enumeration while leaking nothing via sibling fields.

### Exercise 10 — GraphQL subscriptions

A subscription emits several events successfully, then an upstream resolver throws an error carrying a stack trace.

**Task:** describe masking per payload and close reason, permission/cleanup handling, and preserving correlation IDs.

## 36. Summary

**GraphQL error masking** controls **what clients learn when an operation fails**, rather than disguising failures as successes. Sound designs preserve GraphQL semantics: parse/validation and execution errors, partial or null `data`, necessary `errors` messages, and `path` where appropriate. Meanwhile, stack traces, SQL/DB details, internal hostnames, access tokens, deep causes, and sensitive tenant metadata **never leave protected internal observability systems**.

Focus on **allowlisting public error codes and messages**, placing a masking layer across **all error emission paths** (parsers, validators, resolvers, gateways, streaming), issuing trusted request IDs for lookups, and enforcing redacted, access-controlled structured logging/tracing. Never copy raw `extensions` or match exception strings, and never treat a production flag as proof of safety without testing.

Finally, **masking does not replace other security layers**: actor/tenant resolver authorization, parameterized SQL/NoSQL, input validation, query complexity/rate limits, idempotent mutations, and sink-specific encoding for HTML/CSV/logs. Across the injection prevention module, the core principle holds: **keep external data from dictating interpreter syntax or privileges**, while disclosing only audience-appropriate information at every trust boundary.
