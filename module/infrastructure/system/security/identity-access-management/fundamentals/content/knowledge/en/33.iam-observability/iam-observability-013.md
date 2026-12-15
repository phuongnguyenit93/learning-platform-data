# Correlation ID in IAM

## 1. Why must a single login be linked across systems?

A single login can traverse a reverse proxy, application, IAM service, identity provider, account store, MFA component, and token-issuance service. When one step fails, each component typically sees only part of the journey.

For example, the application logs “login incomplete,” the IAM service logs “directory timeout,” and the directory logs a slow query. Without a way to link them, operators must rely on close timestamps or usernames to guess whether events belong to the same transaction. That is error-prone under concurrent logins and increases the need to access identity data.

A **Correlation ID** is an identifier used to link events belonging to a defined processing scope. In IAM, that scope is typically an authentication transaction, an authorization check request, or an account provisioning job.

Correlation ID answers: “Which events belong to the same journey?”. It does not by itself answer who the user is, what permissions they hold, or whether the outcome is trustworthy.

## 2. Choosing scope before choosing format

The term correlation ID can be used by different systems at different scopes. Therefore, explicitly state whether the ID links one HTTP request or an entire multi-request IAM transaction.

One model can use separate identifiers:

| Identifier | Illustrative scope | Role |
| --- | --- | --- |
| `request_id` | One HTTP request at a chosen boundary | Look up one specific call |
| `correlation_id` | One logical IAM transaction | Group related requests and events |
| `trace_id` | One trace in distributed observability | Link spans and execution relationships |
| `span_id` | One operation within a trace | Show which step did what and how long it took |
| `event_id` | One emitted event | Identify the event record and aid deduplication under an appropriate contract |

Every system does not have to include all fields above. However, when multiple types are used, their meanings must remain stable.

A browser login transaction may include an initial request, redirects, callbacks, and backend server-to-server exchanges. Requests can have different `request_id`s while sharing the same transaction `correlation_id`.

An asynchronous account provisioning job may span multiple executions separated by minutes. It may need several short traces linked to a shared job ID or correlation ID. There is no need to force every long-running activity into a single span.

Conversely, never use a single correlation ID for a user's entire lifecycle. That kind of ID cannot separate transactions, produces oversized result sets, and turns into a long-term tracking identifier.

## 3. Correlation ID does not replace protocol security material

IAM already uses many kinds of identifiers and random values. They may look alike yet carry different contracts.

| Value | Purpose to keep distinct | Relationship to observability |
| --- | --- | --- |
| Correlation ID | Link events within an operational scope | Used to search and reconcile events |
| `state` in OAuth/OIDC flows that use it | Bind response to client transaction and perform checks per flow design | Can be mapped internally to transaction; do not replace with an arbitrary log tag |
| `nonce` in OIDC flows that use it | Binding per authentication and protocol verification contract | Do not reuse correlation ID as if both served the same role |
| Request/response IDs in identity federation | Reconcile messages per active protocol | Link only after validating messages per protocol rules |
| Session ID or token | Identify or carry session/access info per respective mechanism | Do not copy into correlation ID or log raw sensitive values |
| Idempotency key | Control repeat-execution handling per API contract | Do not assume correlation ID prevents duplicate execution |

Knowing a correlation ID must never let a caller access an account, obtain a token, bypass MFA, or skip authorization checks. Nor is it proof that an event came from a trusted client.

If a correlation ID is returned to a user for troubleshooting support, the support interface must still authenticate and authorize the data viewer. Never expose an API reading all logs merely because the caller knows an ID.

## 4. Generating and accepting IDs at trust boundaries

A trusted entry point can generate a correlation ID when initializing a transaction. The ID should contain no business or personal information and have a value space large enough to keep collision probability low within its usage scope.

Do not construct IDs by concatenating email, phone number, tenant, and login timestamp. That structure leaks data, is guessable, and tightly binds observability to personal identity. IDs also do not need to encode permissions or roles.

### When an external request already carries an ID

A client may send a header proposing an ID for lookup. This value is untrusted data until processed according to system contracts.

An easily controlled approach is:

1. Generate an internal ID at the transaction entry point.
2. If needed for integration, accept the client-sent ID into a separate field like `external_request_id`.
3. Validate format, length, and characters of the external value before storing or returning it.
4. Permit only authenticated internal components to propagate internal IDs per organizational policy.

An organization may also choose to inherit an ID from a trusted gateway. In that case, there must be a way to identify the gateway and handle headers attached by external clients; a header name alone does not establish trust.

Bounding length and character sets prevents malformed values from corrupting observability data. For example, accept only a fixed ID format per integration contract. Never interpolate arbitrary values directly into text log lines or search queries.

Syntax validation does not guarantee an ID is unique or from an authoritative source. Two clients can still intentionally send the same syntactically valid ID. That is why external IDs must be separated from internal IDs and queries always scoped to authorized boundaries.

## 5. Propagating context across IAM steps

### Synchronous service-to-service calls

When the IAM service calls a directory adapter, MFA adapter, or policy service, observability context must be attached to requests per internal contract. The receiver logs the ID in corresponding events and forwards it when invoking permitted sub-steps.

An illustrative flow:

```mermaid
flowchart LR
    A[App starts login] --> B[IAM creates transaction]
    B --> C[Identity lookup adapter]
    B --> D[MFA adapter]
    B --> E[Policy service]
    C --> F[Directory]
    D --> G[MFA provider]
```

Transaction correlation IDs can appear in components controlled by the organization. Do not assume external directories or providers support the same headers or log fields. Adapters can store mappings between internal transaction IDs and provider-returned request IDs.

Services must know which context may be propagated outward. Do not forward all internal metadata, identity attributes, or observability data to every external target merely because the request carries correlation context.

### Browser redirects and SSO

Browsers make fresh requests after each redirect; internal headers cannot be assumed to survive the whole journey. Transaction linking must be designed into the component managing the authentication flow.

One approach stores the correlation ID in server-side transaction state. When a valid callback returns, the system locates the right transaction via protocol mechanisms, completes all required checks, and restores observability context.

Do not alter the semantics of `state`, `nonce`, signatures, or message-matching checks for logging convenience. Never add identifiers or secrets into redirect URLs for correlation: URLs appear in histories, logs, and other observation channels.

If an SSO partner supplies a support request ID, record it under a dedicated field name after validating the response per protocol. Never treat an ID field inside an unverified message as identity confirmation.

### Queues and asynchronous jobs

A message can carry correlation metadata alongside an event ID. Consumers restore context upon starting processing and record the specific execution attempt.

```text
correlation_id: links logical IAM work item
event_id: identifies emitted event
execution_attempt: identifies consumer processing attempt
```

If the same message is redelivered, correlation ID can remain the same to show attempts belonging to the same job. That does not by itself prevent creating an account twice; duplicate-execution prevention requires separate idempotency mechanisms per business contract.

When one request spawns multiple child jobs, keep distinct IDs per child job linked to the parent job. One overly broad shared ID can erase visibility into separate branches or retry causes.

## 6. Preserving correct context under concurrency

A service may handle thousands of concurrent transactions across threads or asynchronous tasks. Correlation ID must bind to each transaction's context, not a shared process-wide variable.

In Java applications, never store the current ID in a `static` field mutable by any request. When using thread-bound logging contexts, remember that thread pools reuse threads, while asynchronous flows can jump across threads.

Two classic bugs are:

- Child tasks do not inherit context, leaving logs without an ID or with an unrelated ID.
- Context is not cleared after the prior request, causing a new request to inherit another user's ID.

A conceptual handling pattern:

```text
Receive request
  → resolve or create valid transaction context
  → set context for current execution scope
  → propagate appropriate context snapshot to child tasks
  → write structured events
  → restore or clear context in finally
```

For nested execution, restore prior context instead of unconditionally clearing. Context propagation must match the application's execution model and observability tools; do not assume a thread-local mechanism solves every asynchronous pattern.

Authentication context and observability context also serve different roles. Propagating a correlation ID does not mean propagating a principal or proving authorization. All authentication, authorization, and tenant-isolation checks must still run at appropriate boundaries.

## 7. Writing structured and meaningful logs

Good logs carry more than an ID; they state which activity occurred and what the outcome was. An illustrative schema may include timestamp, service, event, correlation ID, request ID, outcome, duration, and error category.

The examples below use short IDs for readability and do not prescribe production ID formats:

```json
{
  "timestamp": "2026-01-01T02:00:00.100Z",
  "service": "iam-login",
  "event": "authentication.started",
  "correlation_id": "auth-demo-01",
  "request_id": "req-demo-01",
  "outcome": "started"
}
```

Another event belonging to the same transaction:

```json
{
  "timestamp": "2026-01-01T02:00:00.850Z",
  "service": "directory-adapter",
  "event": "identity.lookup.completed",
  "correlation_id": "auth-demo-01",
  "request_id": "req-demo-02",
  "outcome": "timeout",
  "duration_ms": 700,
  "error_category": "dependency_timeout"
}
```

These two records help operators find the right transaction and spot a dependency error. They do not need passwords, tokens, OTP codes, authorization codes, or full user attributes.

Event names should express stable processing milestones, such as `authentication.started`, `mfa.challenge.completed`, `authorization.decided`, or `provisioning.completed`. When expressing outcomes, separate technical errors from policy denials; do not lump every failed user login into a server error.

If a step can run multiple times, record appropriate attempt information. Sharing a correlation ID does not mean every log line is a duplicate. Conversely, multiple identical records do not guarantee multiple executions; the pipeline may have redelivered the same event.

## 8. Investigating a transaction with a correlation ID

Suppose a user receives a support code corresponding to an internal correlation ID. An operator with appropriate permissions performs these steps:

1. Identify the application, environment, and incident timeframe.
2. Query the ID within authorized scope rather than searching across all tenants by default.
3. Identify start, policy-decision, dependency, and completion milestones.
4. Follow related trace or request IDs to examine duration and call paths.
5. Check for missing data, retries, and deployed versions before concluding.

An illustrative reconstruction table:

| Milestone | Component | Outcome | What can be inferred |
| --- | --- | --- | --- |
| Start | IAM login | Transaction admitted | Request entered the system |
| Identity lookup | Directory adapter | Succeeded | This lookup step completed |
| Policy evaluation | Policy service | MFA required | Flow must perform additional verification |
| Challenge issuance | MFA adapter | Dependency error | Issuance step did not complete per contract |
| End | IAM login | Login incomplete | Terminal outcome exists to assess impact |

Correlation ID links milestones, yet chronological log order alone does not prove causality. Logs can arrive late, clocks can drift, and steps can run in parallel. Call relationships in traces, decision IDs, and transaction states strengthen conclusions.

Absence of a completion event is also insufficient to claim a transaction hung. Telemetry collection may have dropped data, events may have been filtered, or the application exited before flushing logs. Check telemetry health and transaction state if persisted.

## 9. Separating roles of logs, traces, metrics, and audits

| Data type | How correlation ID helps | Limitations to remember |
| --- | --- | --- |
| Logs | Find events belonging to a transaction | Logs need appropriate content, permissions, and collection quality |
| Traces | Connect transaction to call paths and durations | Traces may be sampled or split across system boundaries |
| Metrics | Support pivoting from charts to detailed data via controlled linking | Do not use transaction IDs as regular metric labels |
| Audit events | Link related actions and decisions for investigation | ID does not guarantee integrity, origin, or completeness of audits |

Correlation ID cardinality grows with every transaction. Putting it in metric labels like `login_total{correlation_id="..."}` typically creates huge numbers of time series. Aggregate metrics should use bounded dimensions such as environment, flow type, and outcome group; detailed data is looked up in logs or traces.

Having a correlation ID also does not guarantee a trace was stored. If traces are sampled, only logs of the transaction may remain. Design lookup capabilities and retention policies accordingly rather than assuming every ID opens a full trace.

For audits, continue recording business-required fields such as actor, action, target, and outcome within permitted scope. Correlation ID supplements relationships across events; it neither replaces those fields nor audit-log protection mechanisms.

## 10. Data protection and tenant boundaries

Correlation IDs are usually not access-granting secrets, yet the events they link to can be sensitive. Related data can reveal access times, application names, verification steps, account states, or administrative actions.

Therefore, segregate log-viewing permissions by role and tenant or environment scope. When support tools search by ID, the system must enforce authorization filters from the querier's context; never take tenant from a caller-supplied parameter and assume it is authorized.

IDs exposed externally should strictly serve support needs. Do not embed infrastructure details, account names, roles, or sensitive denial reasons inside ID structures. If internal IDs need hiding, use mapped support codes by system design.

Even a random ID containing no username can still link indirectly to an individual via other data. Retention, access, sharing, and deletion policies for observability data must account for that linkability.

## 11. Common design mistakes

| Mistake | Consequence | Design-level fix |
| --- | --- | --- |
| Using one ID for every request of one user | Cannot separate transactions and enables long-term tracking | Scope IDs to specific transactions or jobs |
| Trusting every ID sent by clients | Can mis-link or intentionally pollute events | Generate internal IDs; separate external values and trusted sources |
| Every service generates a new ID without recording links | Journey breaks across service boundaries | Propagate context or explicitly log mapping relationships |
| Passing IDs via shared mutable variables | Events from concurrent transactions mix | Bind context to execution scope and clean up properly |
| Using correlation ID instead of `state` or idempotency keys | Breaks protocol contracts or duplicate-handling | Keep distinct roles per value type and link internally when needed |
| Embedding tokens or emails in IDs | Data leaks across multiple channels | Use IDs carrying no sensitive data |
| Treating ID as audit proof | Conclusions exceed actual evidence | Verify audit origin, completeness, and integrity protections |

An IAM observability system uses correlation IDs effectively when operators can follow a transaction across related steps, understand boundaries where context drops, and distinguish what was observed from what remains to be verified. The ID is the connector; event quality, context propagation, and access control are what make that connector useful.
