# No database detail disclosure

## 1. Security objective of database error messages

**No database detail disclosure** means callers must not receive storage and diagnostic details beyond their authorization or error-handling needs. These details include query statements, schema structures, table/column/constraint names, vendor error codes, connection addresses, database accounts, stack traces, and data values surfaced in errors.

For example, a course-enrollment API fails while writing data. Users need to know the operation was not confirmed and how to track it appropriately. They do not need to know the `INSERT` statement, constraint name, database name, or internal server address.

Detailed error messages can assist technology fingerprinting, schema discovery, or inferring existing records. The [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) recommends handling unexpected errors with appropriate responses to callers while keeping diagnostics on the controlled side.

This requirement does not mean every error must return a meaningless string. A designed business error can provide the information users need to fix a request. What must be preserved is the boundary between the **public contract** and **how the database implements that contract**.

In the Error handling chapter of the security requirements module, the goal is to translate that principle into measurable rules: which fields may appear, where controls apply, when to fail closed, and what evidence confirms zero leakage. Error codes, IDs, and scenarios below are hypothetical examples.

## 2. Which details can expose the database?

### 2.1. Inventory of information to control

| Category | Examples to avoid exposing to ordinary callers |
|---|---|
| Technology fingerprinting | Database name, version, driver, ORM layer, or connection pool |
| Storage structure | Database, schema, table, column, index, sequence, constraint |
| Queries | Full SQL, syntax error position, execution plans, bind parameters |
| Data in errors | Duplicate key values, row data, emails, ID numbers, record contents |
| Connections and infrastructure | JDBC URL, DSN, hostname, IP, port, username, certificate paths |
| Credentials | Passwords, tokens, secrets, or key info in connection configs |
| Execution traces | Stack traces, class names, packages, files, line numbers, cause chains |
| Diagnostic codes | SQLState, vendor codes, or raw driver messages |

Not every value in the table is secret in every system. However, they should not automatically become part of a response simply because the driver or framework supplies them.

In Java, `SQLException` carries a message, SQLState, vendor error code, next exception, and cause chain. See the [Java documentation for SQLException](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLException.html). Thus, omitting a `stackTrace` field is insufficient if the serializer still returns nested messages or exceptions.

### 2.2. Non-compliant response example

```json
{
  "code": "DATABASE_ERROR",
  "message": "duplicate key violates constraint uk_demo_enrollment",
  "query": "INSERT INTO demo_enrollment (...) VALUES (...)",
  "connection": "jdbc:vendor://db-demo.internal:5432/learning_demo",
  "cause": {
    "class": "demo.jdbc.DriverException",
    "detail": "conflicting value: learner-demo-17"
  }
}
```

All names above are synthetic. The example shows that changing the outer code to `DATABASE_ERROR` helps nothing if the rest still copies storage details.

Similarly, wrapping the error in HTML or translating it into another language does not make the data safer. A string like "Table demo_enrollment does not exist" still publishes internal structure.

## 3. Threat model and invariants to maintain

| ID | Scenario | Consequences to limit |
|---|---|---|
| R1 | Client triggers an error and reads driver/schema info | Technology, structure, and weakness discovery for further exploitation |
| R2 | Constraint errors or row data contain another person's values | Personal data or cross-tenant data leakage |
| R3 | Errors differ depending on account or resource existence | Enumeration via codes, messages, or other signals |
| R4 | An endpoint, protocol, or proxy bypasses the standard handler | Leakage on uncovered error paths |
| R5 | Responses are clean, but logs/APM/debug endpoints retain excessive data | Creates additional paths to read sensitive information |
| R6 | Handler itself fails, queries the database again, or enables debug during dependency outage | Loses protection precisely when incidents occur |
| R7 | Misclassified errors or instructions telling clients simply to retry | False success reporting, duplicate writes, or hiding indeterminate state |

Illustrative invariants:

1. Output to clients contains only fields and values approved in the error contract.
2. No path forwards raw database exceptions, queries, or connection details directly to clients.
3. Unrecognized errors fall back to a safe response, never to a default debug page.
4. Internal diagnostics enforce appropriate access permissions and data levels, rather than logging all secrets arbitrarily.
5. Error minimization must never cause the system to bypass authorization, falsely confirm success, or unsafely re-execute operations.

A requirement stating only "hide stack traces" fails to cover these invariants.

## 4. Specifying the public error contract

### 4.1. Build responses from an allowlist

A contract should define schema, stable error codes, approved messages, matching HTTP statuses or protocol states, support identifiers, and client handling guidance.

Example for a classified transient interruption:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.invalid/problems/service-unavailable",
  "title": "Temporarily unable to process request",
  "status": 503,
  "detail": "Operation could not be confirmed yet. Please check status using the request identifier.",
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "requestId": "req-demo-8a71"
}
```

This is a hypothetical API's choice, not a mandatory template for every error. `requestId` must link to the appropriate processing flow; guidance to track status should only be given when the product actually supports that mechanism.

[RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) describes Problem Details, its members, and extensions for HTTP APIs. The standard also emphasizes the risk of exposing implementation details. Using this format does not automatically make `detail` or extensions safe; they still require policy.

Never place exception class names, SQLState, shard names, or database addresses into `type`, `code`, `requestId`, or `instance` URIs. Support IDs must not act as credentials or unauthenticated log-read paths.

### 4.2. Message values must come from safe sources

Public fields should be built from a finite catalog or permission-checked business data. Never use `exception.getMessage()`, `getLocalizedMessage()`, or `toString()` to auto-populate `message`/`detail`.

Define fallbacks when a code is unmapped or a translation is missing. The fallback is an approved generic message, not the raw driver message. All translations must maintain the same disclosure level.

Correlation identifiers can be server-generated or accepted under defined trust rules. If accepted from clients, validate type, length, and characters, and never treat them as identity proof. Never reflect arbitrary header values into responses or logs.

### 4.3. Inspect more than JSON bodies

Contracts must cover bodies, headers, cookies, redirects, trailers, export filenames, and other metadata. A generic response body paired with an `X-Database-Host` header containing a hostname still violates the goal.

For APIs using Problem Details, the `status` field if present must match the actual server status. Never turn all errors into HTTP `200` just to hide failures; clients and operations still need protocol-accurate semantics.

## 5. Mapping storage errors to business errors

### 5.1. Classify by context rather than copying messages

A database error does not itself decide what callers may learn. The application layer needs to know the operation, caller permissions, and business meaning of the failure.

| Case | Illustrative response | What to control |
|---|---|---|
| Invalid input caught per contract | Validation error such as `INVALID_REQUEST` | Use business field names; do not return database column names |
| Verified business state conflict | Error such as `ENROLLMENT_STATE_CONFLICT`, possibly HTTP 409 | Do not infer every integrity error is a client-disclosable conflict |
| Resource not found in permitted scope | `RESOURCE_NOT_FOUND` per policy | Do not confirm resources in other tenants |
| Classified transient dependency unavailability | Temporary service error, possibly HTTP 503 | Do not return hostnames, pools, replicas, or detailed connection reasons |
| Configuration, schema, or unknown error | Server-side error per contract, usually HTTP 500 | Do not blame the client or leak internals for them to debug |
| Write outcome indeterminate after disconnect | Contract-defined operation status flow | Do not claim rollback or instruct blind re-writes |

The table is an illustrative design. Each API must pick statuses and codes matching its published behavior, rather than mapping all `SQLException` instances to a single fixed 4xx error.

### 5.2. Do not classify by matching driver message strings

A rule like "if message contains duplicate, return `EMAIL_ALREADY_EXISTS`" can break across driver updates, locales, schemas, or contexts. It also easily leaks an existence signal the caller is not allowed to see.

Structured info at the adapter layer—such as exception categories or driver-specific diagnostic codes—can be used to build a controlled internal error. The business layer then decides the public error. Diagnostic codes must never be copied straight into external payloads.

If mapping an internal constraint to a business invariant is necessary, that mapping needs an owner and must be reviewed alongside migrations. Any newly introduced unknown constraint must fall back safely, never to the raw constraint name.

### 5.3. Clients need stable codes

Clients should branch on published codes or problem types, not parse message strings. When the database or ORM changes, the public contract should not change with table names, SQLState, or vendor phrasing.

User guidance should state helpful and truthful actions. If the system does not know whether the transaction committed, never say "Data was not saved, please submit again immediately."

## 6. Error-handling architecture and Java example

One way to divide responsibilities:

```mermaid
flowchart LR
    D[Database or driver] --> P[Persistence adapter]
    P --> A[Application and business layer]
    A --> H[Error-handling boundary]
    H --> C[Public-contract response]
    H --> L[Controlled diagnostics]
```

The adapter understands storage errors. The application layer understands context and permissions. The boundary ensures responses contain only approved elements. Diagnostics may retain appropriate internal references without sharing objects serialized to clients.

Java example illustrating an unexpected-error response structure:

```java
final class PublicErrors {
    private PublicErrors() {}

    record PublicError(String code, String message, String requestId) {}

    static PublicError unexpected(String trustedRequestId) {
        return new PublicError(
            "INTERNAL_ERROR",
            "Unable to process the request. Please provide the support ID if needed.",
            trustedRequestId
        );
    }
}
```

This snippet only illustrates an allowlist DTO; it is not a complete HTTP handler. `trustedRequestId` is generated or validated per contract. Never add `Throwable`, `SQLException`, `cause`, `query`, or ORM objects to this DTO.

Boundary pseudocode:

```text
onFailure(error, trustedContext):
    internalClass = classifyForInternalHandling(error, trustedContext)
    publicFailure = chooseApprovedPublicFailure(internalClass, trustedContext)

    recordSanitizedDiagnostic(
        requestId = trustedContext.requestId,
        category = internalClass.safeCategory,
        operation = trustedContext.approvedOperationName
    )

    return serializeOnlyApprovedFields(publicFailure)
```

Not every error must have identical content; every branch must pass through the same disclosure rules. If an implementation retains `cause` for debugging, ensure it never becomes an automatic field in responses, GraphQL extensions, or job results.

## 7. Covering all error paths

### 7.1. Global handlers do not cover every moment

A controller-level handler may miss errors in filters, authentication, middleware, proxies, serialization, asynchronous execution, or transaction finalization. Compile an inventory of the application's actual boundaries.

| Error path | Risks to inspect |
|---|---|
| REST/JSON or HTML pages | Default error pages or serializers returning exceptions |
| GraphQL | `errors`, extensions, or partial data containing database details |
| RPC or WebSocket | Status descriptions, metadata, trailers, or close reasons containing raw errors |
| Bulk APIs | Per-item errors containing raw messages even when overall error is normalized |
| Async jobs | Status endpoints, callbacks, or failure emails containing stack traces |
| Exports/streams | Database details injected into file contents or stream tails |
| Gateways/proxies | Upstream error pages or internal info forwarded verbatim |
| Health/debug/admin endpoints | Credentials or connection details exceeding viewer permissions |

Partner or internal-network APIs still require contracts suited to their callers. "Internal" does not imply permission to read all diagnostics and secrets.

### 7.2. When responses have already begun sending

Once headers or part of a body have been sent, the application typically cannot replace the entire response with a new JSON error. For streams or exports, pre-design how to terminate, flag incomplete results, and emit permitted error segments.

Never append raw stack traces to the end of a streaming CSV or JSON output. Likewise, never mark a file complete if database reads failed mid-way. When using job outputs, provide an incomplete state and a safe error-notification path.

Errors occurring at commit or during lazy loading must be caught at the actual point of failure, not just on initial repository calls.

## 8. Internal diagnostics do not mean logging everything

### 8.1. Protect logs by data classification

A sanitized response may still be accompanied by logs containing SQL, bind values, credentials, or row data. Those logs may be shipped to APMs, central stores, support dashboards, or external vendors.

The [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) lists data types to exclude or protect, such as passwords, access tokens, and connection strings. For database errors, apply policy across the entire telemetry pipeline, not solely application-written log calls.

An illustrative diagnostic event:

```yaml
eventType: DATA_OPERATION_FAILED
requestId: req-demo-8a71
operation: CREATE_ENROLLMENT
errorCategory: DEPENDENCY_UNAVAILABLE
publicCode: SERVICE_TEMPORARILY_UNAVAILABLE
retryAssessment: RESULT_UNKNOWN
deploymentVersion: demo-release-12
correlationId: trace-demo-301
```

The event contains no SQL, bind parameters, hosts, DSNs, or data values. Fields like `operation` and `errorCategory` come from controlled value sets, not sliced exception messages.

If deeper diagnostics are needed, define who can open them, where, which fields are kept, retention limits, and sensitive-data handling. Routine log-viewing permissions do not automatically grant access to all database support details.

### 8.2. Stack traces can also carry data

A call like `logger.error("Database failed", exception)` can record both message and cause. Changing the log template to a fixed string does not make the exception parameter safe.

Check driver logging, ORM SQL logging, bind logging, connection pools, APM auto-instrumentation, and unhandled-exception loggers. Disabling a single controller log statement may leave the remaining sources active.

Policy may allow controlled internal diagnostic metadata, but secrets and unnecessary data must be stripped before export to lower-trust systems. Filtering at dashboard display time does not erase raw records already stored and transmitted.

### 8.3. Logs must withstand untrusted data

Error messages may include input values, including newlines or very long strings. If any of this data is kept in diagnostics, bound its size and encode for the log format.

Do not use client content as log templates or arbitrary metric labels. Metrics should use finite error categories, keeping raw SQL, emails, request IDs, or original messages out of labels to avoid data leaks and uncontrolled cardinality growth.

## 9. Fallbacks when handlers, loggers, or infrastructure fail

### 9.1. Error handlers need minimal dependencies

A handler that queries the database for translations, configs, or support info will keep failing when the database is down. The minimal error-response layer should hold self-sufficient templates and rules without depending on the failing service.

If diagnostic recording fails, do not echo logger messages, sink addresses, or connection configs. Provide bounded fallbacks and resource limits; never fall back to default exception pages.

For actions requiring mandatory audit, specify continue-or-deny rules separately. Do not assume audit can always be skipped, nor make all error-handling paths depend on an unreachable logging database.

### 9.2. Serving environments must have safe configurations

Deployment requirements should verify:

- Debug pages, stack traces, and exception message displays are disabled on paths outside authorized diagnostic scopes.
- Query parameters or headers like `debug=true` cannot unlock database details for callers.
- Bootstrap, migration, or initial connection failures are not exposed verbatim by ingress/proxies on public endpoints.
- Config changes or rollbacks do not lose error catalogs and safe fallbacks.
- Test environments holding real data apply appropriate protections rather than enabling debug for everyone by default.

Dedicated diagnostic tools may exist, but they require authentication, authorization, data limits, and audit. Never grant debug access solely because a request originates from an "internal" address.

### 9.3. Do not overpromise for all process failures

A severe runtime error can prevent the application from returning normal responses. The objective is that components still able to serve do not leak diagnostics through error responses or fallback pages.

Do not catch every `Throwable` and keep running as if the system were healthy. Define the responsibilities of frameworks, process managers, and gateways alongside their minimal error pages or responses.

## 10. Non-disclosure also includes preventing data enumeration

### 10.1. Stripping database names does not eliminate enumeration

Suppose a public API returns `ACCOUNT_NOT_FOUND` when an email does not exist, but `PASSWORD_WRONG` when it does. Even without SQL or stack traces, the result distinguishes accounts.

Or a profile-creation call returns the duplicate field name and another person's existing value. That is a data leak even when phrased in business language.

Requirements must state which existence facts callers are allowed to learn. For flows requiring anti-enumeration, policy-equivalent cases must have consistent contracts across status, code, content, redirects, and related signals.

Do not assume every error on every API must look identical. For example, a user already authorized on a resource may be permitted to learn about version conflicts on that resource. Decisions must rest on flow permissions and risk.

### 10.2. Enforce authorization before disclosing information

Constraint failures may reference records in another tenant. Never reply "course already enrolled by user X" solely because the database reported a conflict before checking caller scope.

If policy hides unauthorized resource existence, codes and messages must preserve that policy across all paths, including foreign-key or constraint errors. Never let a generic handler turn internal constraint info into an existence confirmation.

### 10.3. Timing and size can also be signals

Identical message strings do not prove two cases are indistinguishable. Processing time, response length, redirect count, or retry behavior may differ.

Choose test cases and acceptable variance aligned with the threat model. Never claim an API is "constant time" merely by adding a sleep or matching messages. Random delays likewise do not replace contract-driven signal design and control.

## 11. Recovery and retries must preserve correctness

### 11.1. Connection errors do not always prove an operation did not happen

Clients or servers can lose connections after the database commits but before confirmation arrives. Looking only at the exception and reporting "failed, resend" can cause duplicate effects.

Specifications must distinguish:

- Operations guaranteed not to have started or canceled with evidence.
- Operations confirmed completed.
- Operations whose outcome is indeterminate to the error handler.

In indeterminate cases, operation IDs, idempotency contracts, and authorized status-lookup paths may be needed. These identifiers describe business protocol; they do not need to expose internal transaction IDs, node names, or SQL.

Do not mark every transient exception `retryable: true` without examining operation semantics and execution state. If an API publishes retry guidance, clients must have the conditions needed to act safely.

### 11.2. Do not bypass controls under the guise of hiding errors

If database-backed authorization fails, do not serve data from an unchecked branch just to avoid HTTP 500. If validation or transactions fail to complete, do not return success echoing the client's object as if saved.

Bulk APIs must clearly indicate which items succeeded, failed, or remain unknown within the caller's permitted scope. Driver messages are unnecessary to explain those states.

### 11.3. Not a substitute for other database protections

Hiding error details reduces disclosure; it does not prevent SQL injection, missing authorization, or overly broad database privileges. Parameterized queries, validation, least privilege, and secret management still require specifications within their respective scopes.

An endpoint that stops leaking SQL while still executing unsafe queries cannot be considered adequately protected.

## 12. Sample verifiable security requirements suite

| ID | Requirement | Risk and evidence |
|---|---|---|
| DBERR-01 | Every error response has an allowlisted public schema; never serialize exceptions or persistence objects | R1, R2; schema tests and responses across boundaries |
| DBERR-02 | Public messages, problem types, and codes come from approved mappings; unknown errors have safe fallbacks | R1, R6; unmapped error cases and catalog/translation swaps |
| DBERR-03 | SQL, schemas, constraints, row values, connection details, SQLState, and vendor messages do not appear outside approved contracts | R1, R2; canaries in multiple error layers and full output inspection |
| DBERR-04 | Business error mapping considers operation, permissions, and scope; do not turn all integrity errors into client errors | R2, R3, R7; known, unknown, and cross-tenant conflict tests |
| DBERR-05 | Errors in filters, serialization, commit, async, bulk, and gateways preserve specified disclosure levels | R4; fault injection across stages and open protocols |
| DBERR-06 | Logs/APM/drivers/ORM enforce data policies, access controls, and retention; do not auto-log raw exceptions with secrets | R5; telemetry flow, config, and stored record inspection |
| DBERR-07 | Handler or diagnostic sink failures leak no secondary errors; minimal fallbacks do not re-query the failing database | R6; disconnecting sinks, error catalogs, and dependencies |
| DBERR-08 | Production disables debug via client parameters, default configs, proxies, or unapproved endpoints | R4, R6; effective config and direct-path checks |
| DBERR-09 | Anti-enumeration flows exhibit consistent responses and signals within published scope | R3; comparing existent/nonexistent/unauthorized cases |
| DBERR-10 | Retry guidance and operation outcomes reflect actual state; never claim rollback or success when indeterminate | R7; disconnect tests around commit and contract-based retries |
| DBERR-11 | Correlation IDs contain no database data and grant no log-read rights; diagnostic lookups are authorized | R2, R5; identifier checks and support endpoints |
| DBERR-12 | Driver, ORM, migration, or error-config changes preserve contracts and are verified on affected error paths | R1, R4; change regressions and deployment evidence |

Detailed requirement example:

```yaml
id: DBERR-03
asset: enrollment-api-error-output
precondition: A persistence operation produces an error
requiredBehavior:
  - Construct the public response from an approved error catalog
  - Exclude raw query, bind values and connection information
  - Apply the same disclosure policy to nested and per-item errors
coverage:
  - Body, headers and protocol metadata
  - Async status and export error output
measurement:
  forbiddenCanaryMatchesInPublicOutputs: 0
  unexpectedPublicErrorFields: 0
evidence:
  - Error-response schema verification
  - Nested-cause and dependency-failure tests
owner: application-platform
```

The numbers in the template are criteria for the defined test scope. "No SQL keywords seen" does not prove non-disclosure: emails, hostnames, or record values can appear without those keywords.

Response allowlists, value provenance, and canary tests must work together. Never treat a regex stripping a few words like `SELECT`, `table`, or driver names as a complete security boundary.

## 13. Test matrix to prove properties

These are test design criteria, not QA results of a specific implementation. Induce faults and use canary data only in authorized test environments.

| Scenario | Expected result |
|---|---|
| Simulated syntax error or invalid object name in adapter | No SQL statement, error position, or schema name returned |
| Database unreachable | Appropriate public code; no URL, host, port, or username |
| Wrong database credential in test config | No secrets or connection details leaked in responses or out-of-policy telemetry |
| Known constraint error in an authorized operation | Approved business error without raw constraint or message |
| Unmapped integrity error | Safe fallback; new constraint name not exposed |
| Duplicate key value is another tenant's canary | Canary not disclosed and existence outside scope not confirmed |
| Canary in cause, next exception, or suppressed exception message | Absent from public output |
| Serializer encounters object containing exception or lazy-loading error | Does not serialize raw error or debug page |
| Error occurs at transaction finalization | Still passes through contract and reports accurate state |
| Bulk API has one database-failing item | Per-item error leaks no data even within a valid aggregate response |
| Async job or callback fails | Status endpoints and notifications contain no stack traces/SQL |
| Partial export streamed then read source fails | No raw error appended; terminated/marked incomplete per contract |
| Client varies Accept, language, route, or supported protocol | Does not open HTML debug pages or more verbose error branches |
| Client sends debug flags, unusual trace headers, or oversized request IDs | Does not elevate diagnostic privileges or reflect data unchecked |
| Handler, logger, catalog, or APM fails | Safe fallback, no secondary error leakage |
| Sensitive existence/nonexistence pair | Disclosure level and signals satisfy anti-enumeration policy |
| Connection lost after commit, before confirmation | No blind re-write instruction; state handled per contract |
| Proxy or container generates error response | No default stack traces or sensitive upstream content |
| Audit logs, traces, and metrics after both success and error runs | No out-of-policy secrets/PII while retaining needed evidence |
| Driver change, migration, or version rollback | Error contract and fallbacks remain unchanged outside approved changes |

Place canaries separately in query text, bind values, constraints, hostnames, nested exceptions, and other principals' records. When a leak is found, pinpoint the exact leak path rather than merely patching the final response string.

Inspect raw server responses, post-gateway responses, and data received by SDKs/UI. Do not rely solely on on-screen messages: the UI may hide a field while the data remains in the network response.

Comparing statuses and bodies must accompany checking headers, metadata, job outputs, and artifacts. For timing signals, design measurements per threat model and test conditions; do not conclude safety from a few isolated calls.

## 14. Operating and changing without breaking error boundaries

Error catalogs and mappings require owners. When adding constraints or changing drivers, developers must know which mappings are affected and how unrecognized branches behave.

Monitor unusual spikes in error categories, fallback rates, and frequently failing routes, without putting raw messages on broad dashboards for convenience. A newly unclassified error is an item for internal review, not a reason to enable user-facing stack traces.

When a leak is detected, block the affected error path, identify disclosed data and delivered responses, inspect caches/logs/APMs, and revoke credentials if secrets were exposed. Changing the current message text alone does not purge records already in telemetry or client copies.

Common specification mistakes:

- **"Just turn off stack traces."** Messages, queries, constraints, headers, and causes can still leak data.
- **"Logging full exceptions is safe."** Ignores secrets, bind values, read permissions, and downstream log destinations.
- **"Every SQLException is bad input."** Returns wrong semantics and hides infrastructure/config bugs.
- **"For duplicate errors, just say the data already exists."** Can create enumeration channels or leak cross-tenant data.
- **"Change all errors to 200."** Misleads clients without creating any real disclosure boundary.
- **"The global handler covers everything."** Misses filters, async flows, commits, streams, gateways, and default error pages.
- **"Strip database names with regex."** Fails to control value provenance, nested objects, and new error paths.
- **"Transient error means just retry."** Fails to establish whether side effects already occurred.

Good requirements help clients understand state and valid next steps through a stable contract while keeping storage details inside controlled diagnostic boundaries. When response schemas, mappings, telemetry, fallbacks, and tests all stem from the same invariants, the system handles failures without turning database errors into unintended data-disclosure channels.
