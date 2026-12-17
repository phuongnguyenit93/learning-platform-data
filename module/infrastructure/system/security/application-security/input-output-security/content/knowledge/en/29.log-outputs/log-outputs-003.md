# Never Log Passwords, Tokens, Secrets, or Sensitive Data

Logs support system operations, incident investigation, and understanding application behavior. However, logs are frequently replicated across many places: server files, collection agents, message queues, search systems, dashboards, alerts, exports, and backups. People authorized to view logs may differ from those authorized to access business data. Logging sensitive data can therefore create an unintended data leakage path.

The core principle is **never log passwords, tokens, secrets, or sensitive data**. Do not log entire requests/responses, user objects, cookies, authentication headers, SQL parameters, or exceptions that may contain credentials. Log only the minimum fields needed for operational purposes, following an explicit schema and allowlist. When correlating events, use a random request ID or correlation ID; never use a secret itself as a correlation identifier.

Redaction at the collector can serve as an additional layer of defense, but it does not replace preventing sensitive data from entering logs at the source. Once a secret is logged, it can exist across multiple copies, indexes, exports, and backups; deleting a line from a dashboard does not guarantee every copy is gone.

## Learning Outcomes

After this lesson, you will be able to:

- Identify passwords, tokens, secrets, personal data, and sensitive business data that must not be logged.
- Apply data minimization and field allowlists for structured logs.
- Design source-level redaction for requests, responses, exceptions, SQL, and telemetry.
- Distinguish masking, hashing, tokenization, and pseudonymization, and understand each approach's limits.
- Prevent log injection from CR/LF, delimiters, and untrusted data.
- Configure access control, retention, encryption, and auditing for logging systems.
- Handle incidents when credentials or sensitive data have leaked into logs.
- Test to verify logs contain no secrets, even on error and debug paths.

## 1. Why Logs Are a Data Leakage Vector

A request can pass through many components:

~~~text
Browser / Client
      |
      v
API Gateway / Reverse Proxy
      |
      v
Application
   |       \
   |        \--> Error tracker / APM
   v
Logging agent
      |
      v
Queue / Collector
      |
      v
Log index / Search / Dashboard
      |
      +--> Export / Alert / Archive / Backup
~~~

Each component can generate additional logs or copy payloads. A field logged in the application can continue to appear in:

- Proxy and web server access logs.
- Application logs and audit logs.
- Trace spans, metric labels, or APM breadcrumbs.
- Error trackers and crash reports.
- Queue retries, dead-letter queues, and event archives.
- Dashboards, alert notifications, emails, and chat integrations.
- File exports, data lakes, backups, and snapshots.
- Local debug logs or developer terminals.

A secret logged once can spread to multiple systems with differing retention periods. Never assume logs only exist on the application server or are viewable only by direct operators.

### Logs Should Answer Operational Questions, Not Store All Data

To diagnose failed requests, you usually only need:

- Timestamp and request/correlation ID.
- Route template or operation name.
- HTTP method and status code.
- Processing duration and categorized error code.
- Internal actor ID or policy-compliant pseudonymous identifier.
- Internal tenant ID if needed and permitted.
- Event-level authentication/authorization outcome, without credentials.
- Application version, deployment region, and trace ID.

You normally do not need passwords, `Authorization` headers, `Cookie` headers, full request bodies, full response bodies, password reset tokens, or SQL statements with all parameters.

## 2. Data That Must Not Be Logged

Classify data before designing a log schema. Policies may be stricter depending on industry and organization; the groups below should be treated as do-not-log by default.

| Category | Examples | Handling |
|---|---|---|
| Passwords and authentication secrets | Passwords, password reset secrets, OTPs, recovery codes, PINs | Do not log; do not partially mask |
| Session and bearer credentials | Session IDs, access tokens, refresh tokens, API keys, `Authorization` headers | Do not log; revoke/rotate if exposed |
| System secrets | Private keys, signing keys, client secrets, database passwords, connection strings with credentials | Do not log; manage via secret manager |
| Cookies | Session cookies, CSRF tokens, cookies holding sensitive state | Do not log raw `Cookie` or `Set-Cookie` |
| Payment data | CVV/CVC, full card data, payment credentials | Do not log; apply payment data protection requirements |
| Personal data | Government ID numbers, addresses, phone numbers, personal emails, dates of birth | Log only with valid purpose and minimization |
| Contextually sensitive data | Health records, biometrics, precise location, children's information | Avoid logging; require separate policy and permissions if truly needed |
| Private/business content | Message contents, documents, uploaded files, secret answers | Do not log full content |
| Recovery/account data | Reset links, invite tokens, magic links, signed URLs | Do not log URLs or secret values |

Not every email, user ID, or IP address has the same sensitivity across all contexts. However, they can be personal data or data linkable to a person. Log them only with a specific purpose, limited viewer access, and corresponding retention.

### No "Debug-Only Logging" Exception

Debug logging is often enabled during incidents, when many people need rapid diagnostics and logs may be routed to external systems. Never log secrets merely because an environment is development, staging, or debug mode. Test data should also be synthetic.

If you need to reproduce credential-related errors, use short-lived, narrowly scoped test credentials created specifically in an isolated environment; do not log their values. It is better to log states like `credential_missing`, `credential_expired`, or `auth_failed`.

## 3. Data Minimization: Log as Little as Possible

Before adding a field to logs, answer:

1. Which event needs to be observed?
2. What does this field help diagnose or detect?
3. Can an event code, status, or count be used instead of the raw value?
4. Who needs to read this field and for how long?
5. Can this field combine with other fields to identify an individual?
6. If logs are exported or accessed with improper permissions, what is the impact?

If there is no clear answer, do not add the field. Do not log entire objects and rely on a filter to strip sensitive fields. The log schema should pre-specify permitted fields.

### Allowlist Is Better Than Denylist

A denylist typically begins by stripping fields named `password`, `token`, or `secret`. Yet sensitive data can appear under other names, inside nested objects, error messages, URLs, custom headers, or serialized strings.

An allowlist specifies the exact fields permitted for logging:

~~~javascript
function buildRequestLog(request, response, durationMs) {
  return {
    event: "http.request.completed",
    requestId: request.serverRequestId,
    route: request.routeTemplate,
    method: request.method,
    statusCode: response.statusCode,
    durationMs: Math.round(durationMs),
    actorRef: request.auditActorRef || null
  };
}

logger.info(buildRequestLog(request, response, durationMs));
~~~

This example does not read the whole request object, headers, or body. `routeTemplate` should be the framework-defined route, not a raw URL that might contain query tokens. `actorRef` is a policy-generated internal identifier; if user identification is unnecessary, omit the field.

Avoid patterns like this:

~~~javascript
// Unsafe: request may contain credentials and private content
logger.info({ request });
~~~

Even a logger with a default serializer cannot know every field that is sensitive in your application's domain.

## 4. Redaction at the Source

Redaction is replacing or removing sensitive values before logging. It should be done where logs are created, before data is sent to `stdout`, files, agents, or collectors.

For example, if you need to log request metadata, extract only permitted headers:

~~~javascript
function safeRequestMetadata(request) {
  return {
    requestId: request.serverRequestId,
    method: request.method,
    route: request.routeTemplate,
    contentType: request.headers["content-type"] || null
  };
}
~~~

Do not copy all headers and try to delete a few known names. Custom headers can carry tokens or private information. Specifically, do not log:

- `Authorization` and `Proxy-Authorization`.
- `Cookie` and `Set-Cookie`.
- `X-Api-Key` or headers carrying internal credentials.
- Headers containing reset tokens, invites, or signed URLs.
- URL query strings when queries can contain secrets.
- Full `Referer` if it may contain sensitive information.

### Schema-Based Redaction, Not Just Regex

Regex patterns looking for token-like strings can be useful as an extra detector, but they are not guaranteed to catch every secret and can mistakenly strip normal data. The data producer must know which fields are secrets and omit them deliberately.

Example login event log:

~~~javascript
logger.warn({
  event: "auth.login.failed",
  requestId: request.serverRequestId,
  accountRef: safeAccountReference,
  reasonCode: "invalid_credentials",
  sourceNetwork: approvedNetworkCategory
});
~~~

Do not log the submitted password, password hash, OTP, session ID, token, or full body. `reasonCode` should be a server-defined enum, not an arbitrary error string from a provider.

### Masking Is Unsuitable for Secrets

Partial masking such as displaying only the last few characters may be appropriate for certain reference codes or account numbers when an approved support purpose exists. However, for passwords, session IDs, access tokens, API keys, and private keys, do not log even partially masked values. Part of a token can aid guessing, correlation, or expose structure; more importantly, masking often leads teams to mistakenly believe the value is safe to store.

For credentials, the default choice is complete removal from logs.

## 5. Hashing, HMAC, and Pseudonymization

Sometimes multiple events for the same entity need correlation without logging the original value. You can use a random reference code or a policy-generated pseudonymous identifier.

### Do Not Use Plain Hashes for Low-Entropy Secrets

Hashing is not automatic redaction. If logs contain a SHA-256 of a password, PIN, or guessable value, anyone with log access can test candidates and compare hashes. Plain hashes also create a stable identifier enabling behavioral correlation over time.

For internal correlation purposes, consider HMAC with a dedicated key managed in a secret manager:

~~~text
pseudonymousRef = HMAC-SHA-256(loggingKey, canonicalInternalId)
~~~

Do not use a token or password itself as input to generate a correlation code. If an account needs correlation, use an appropriate internal ID or HMAC over a canonicalized internal identifier. The HMAC key must be protected, access-restricted, and have a rotation plan.

Pseudonymization remains linkable data and does not equate to anonymization. Enforce access control, purpose limitation, and retention matching the corresponding sensitive data.

### Do Not Fingerprint Every Secret

If you need to detect whether a specific credential was exposed, prefer a secret/token management system that provides non-sensitive IDs or metadata. Do not log hashes of every bearer token yourself. A stable fingerprint can allow linking sessions or users; implement it only with a clear threat model and explicit approval.

## 6. Do Not Log Request and Response Bodies by Default

Request/response bodies frequently contain more data than needed: passwords, tokens, addresses, user content, file metadata, or business data. Logging middleware that captures entire bodies can accidentally apply to every route, including authentication, payment, upload, and export routes.

Safe approach:

- Do not log bodies by default.
- If an endpoint needs content telemetry, define a dedicated log schema with a field allowlist.
- Log size, content type, element count, or status instead of the body.
- Exclude authentication, password reset, payment, upload, and secret-handling routes from body capture.
- Bound the length of logged fields.
- Do not let debug configurations automatically turn on body capture in production.
- Check whether middleware, APM agents, and error trackers automatically capture request bodies.

Example logging only size and outcome:

~~~javascript
logger.info({
  event: "document.upload.completed",
  requestId: request.serverRequestId,
  uploadRef: generatedUploadRef,
  byteCount: validatedByteCount,
  mediaType: validatedMediaType,
  result: "accepted"
});
~~~

Do not log file contents, raw filenames if they may contain personal data, multipart bodies, or URLs with signed queries.

## 7. Exceptions, Stack Traces, and Error Trackers

Exceptions can contain raw inputs, SQL text, URLs, headers, or connection details. Logging the whole error object can leak data:

~~~javascript
// Risk of logging message, cause, request context, or query parameters
logger.error({ err: error }, "Request failed");
~~~

Not every logger or error SDK serializes errors the same way. Inspect serializers, plugins, breadcrumbs, local variable capture, and request context settings in your stack.

A safer pattern is logging an error code and selected metadata:

~~~javascript
logger.error({
  event: "payment.authorization.failed",
  requestId: request.serverRequestId,
  errorCode: "provider_timeout",
  errorClass: safeErrorClass(error),
  retryable: true
});
~~~

If stack traces are needed for investigation, store them in a system with restricted access, short retention, and tested redaction workflows. Do not send raw exceptions to broad-access dashboards or notifications with many recipients.

### Dependency Error Messages Are Also Untrusted

Providers, database drivers, or HTTP clients can include request URLs, queries, response bodies, or credentials in error messages. Do not assume library errors are sanitized. Select safe codes, classes, and metadata; avoid logging raw messages without inspection.

## 8. SQL Query and Parameter Logging

Parameterized queries protect SQL structure, but parameter values can contain passwords, emails, tokens, or private data. Some ORMs, drivers, and APMs have modes that log queries alongside bind values.

Do not enable broad bind-parameter logging in production. If query observability is needed:

- Log an application-defined operation name or query fingerprint.
- Log duration, row count, logical database target, and outcome.
- Redact or omit bind values.
- Avoid logging raw SQL if the query contains sensitive literals or schema names.
- Restrict access to database traces.
- Use controlled sampling; sampling is not an excuse to allow secrets into logs.

Example:

~~~javascript
logger.info({
  event: "database.query.completed",
  operation: "documents.search",
  queryId: "documents-search-v3",
  durationMs: elapsedMs,
  rowCount: result.rowCount
});
~~~

`queryId` is a fixed logical label. Do not put query strings or parameter objects into this field.

## 9. URLs, Query Strings, and Headers Can Contain Secrets

Tokens are often mistakenly placed in URL queries or paths: reset links, invite links, magic login links, signed download URLs, or callback state. URLs can appear in access logs, proxy logs, browser history, analytics, `Referer`, and error trackers.

If a system must use URLs with signed parameters, configure logging to record only the route template or a path stripped of queries; consider avoiding logging even the path if tokens reside in path segments.

Example:

~~~javascript
logger.info({
  event: "http.request.completed",
  requestId: request.serverRequestId,
  route: request.routeTemplate,
  method: request.method,
  statusCode: response.statusCode
});
~~~

Do not log `request.originalUrl`, full URLs, query strings, or full `Referer` if they can carry tokens.

Similarly, do not log raw header maps. Pick non-sensitive headers like `Content-Type` when genuinely needed. Custom header names can carry credentials and should not be logged by default.

## 10. Log Injection: Untrusted Data Can Forge Log Events

Even without secrets, input written to logs can contain CR, LF, tabs, delimiters, or control characters. If the log format is line-oriented text, data can create forged lines, break parsing, or cause dashboards to render incorrectly.

Example:

~~~text
username = "guest
level=ERROR event=admin_login"
~~~

If concatenated directly into a log message, viewers may mistake the user-created line for a real event.

Mitigations:

- Use structured logging with a standard serializer; do not concatenate strings manually.
- Limit lengths of user-supplied fields.
- Strip or encode control characters according to the field schema.
- Clearly mark fields as untrusted data.
- Do not use input as the log level, event name, or field name.
- Do not let input dictate format strings.
- Test CR/LF, delimiters, Unicode controls, and very long data.

Structured JSON serializers typically escape control characters per JSON rules, yet downstream parsers, line splitters, or viewers must still be verified. Do not use log encoding as an excuse to log passwords/tokens; secret data must be excluded beforehand.

## 11. Structured Logging and Stable Schemas

Structured logging records events as typed fields, enabling filtering and querying without parsing free-form sentences. However, structured logging does not automatically make data safe; if an object contains a token, the serializer can still log that token.

A log schema should define:

- Event name as an enum or fixed string.
- System-generated timestamp.
- Request ID/trace ID with a defined format and trusted source.
- Actor reference per policy.
- Route template or operation name.
- Status/result code.
- Range-bounded duration, count, and size.
- Categorized error code/class.
- No raw credentials, request bodies, or response bodies.

Example:

~~~json
{
  "event": "auth.session.created",
  "timestamp": "2026-12-12T10:15:00Z",
  "requestId": "req_7f2a",
  "actorRef": "usr_ref_31",
  "authMethod": "password",
  "result": "success"
}
~~~

This example uses pseudonymous reference codes. It does not log session IDs, passwords, tokens, or secrets. If `actorRef` can be linked to an individual, still apply corresponding permissions and retention.

### Do Not Let Users Control Event Names

Do not use input as event name, log level, logger category, or field name. A fixed event name like `auth.login.failed` is easy to filter and prevents user data from forging other events.

## 12. Audit Logs Differ from Application Logs

Audit logs record security- or business-significant actions: logins, permission changes, data downloads, API key creation, configuration changes, or transaction approvals. Audit logs may require different integrity and retention guarantees than application logs.

Audit events still must not contain secrets. Log:

- Actor reference and tenant scope per policy.
- Fixed action code.
- Appropriate resource reference.
- Server-generated timestamp.
- Outcome and reason code.
- Request/correlation ID.
- Minimum context needed to reconstruct the decision.

Do not log passwords, tokens, document contents, or full requests to prove an action occurred. If business evidence must be stored, use a dedicated record/evidence system with separate permissions, encryption, and retention; do not turn logs into a secondary data store.

## 13. Access Control, Protection, and Log Retention

Minimizing data written to logs is the first control. Logs still need protection as assets that may hold operational data and identifiers.

### Access Control

- Apply role-based access by duty.
- Separate permissions for reading, searching, exporting, deleting, and pipeline administration.
- Restrict access to production logs.
- Audit queries and exports of sensitive logs.
- Do not share dashboard accounts.
- Control alert, chat, and email integrations since they can copy logs outward.

### Encryption and Integrity

- Encrypt logs in transit and at rest.
- Manage keys separately from the logging system.
- Restrict permissions to modify pipelines and retention policies.
- Use immutable/WORM storage for audit logs when integrity is required.
- Protect logging agents and credentials; do not let applications write to arbitrary indexes.
- Synchronize clocks for event correlation, while not relying on client timestamps as the sole source.

### Retention and Deletion

Set retention according to purpose, risk, and legal/contractual requirements. Do not retain logs indefinitely merely because they might be useful someday. Check retention across hot indexes, archives, exports, snapshots, backups, and dead-letter queues.

When mistakenly logged data must be deleted, identify all copies and their corresponding purge/expiration workflows. Deleting from a dashboard may clear only the display index without deleting backups or exports. Document the scope, timing, and outcome of remediation.

## 14. Collector Redaction Is Only a Secondary Layer

A pipeline may include a processor that removes fields like `password` or `Authorization` before storage. This is useful defense in depth, but it has limitations:

- Secrets have already passed through application `stdout`, agents, and queues before the processor runs.
- A field may carry a secret under an unexpected name.
- Regexes may miss new encodings or formats.
- Collectors can fail or have bypass paths.
- Dead-letter queues or debug logs may retain originals.
- Some sinks such as APM breadcrumbs or alerts fire before the processor.

Therefore, prevent secrets at the source first, and then apply redaction at collectors, indexes, dashboards, and exports as an additional control layer. Test every path, not just the main processor.

## 15. Handling Incidents When Secrets Leak into Logs

Treat any credential written to logs as potentially compromised across the scope of people and systems with access to those logs. Do not wait for proof that someone read it before acting.

Basic procedure:

1. **Identify the data type:** password, session ID, access token, API key, private key, PII, or payment data.
2. **Scope the exposure:** find affected events, services, timeframes, indexes, queues, archives, exports, and log-receiving integrations.
3. **Stop further leakage:** disable or fix the offending field logging, middleware, debug flag, or telemetry capture.
4. **Revoke credentials:** revoke sessions/tokens/API keys; rotate server-side secrets across the affected scope.
5. **Restrict access:** tighten read/export permissions on relevant logs during investigation.
6. **Handle copies:** execute purge/retention procedures across indexes, queues, archives, and backups; document places where immediate deletion is not possible.
7. **Assess access:** inspect the log platform's audit trail to see who searched/exported, if audit data is sufficient.
8. **Assess data impact:** identify personal/business data and notification obligations per organizational procedure.
9. **Add regression tests:** verify the field is excluded from all log paths, including exceptions and debug mode.
10. **Record results:** store incident references and action codes; do not copy leaked secrets into incident reports.

Do not paste exposed secrets into tickets, chats, or reports as examples. Use the credential type, an approved safe fingerprint, or a secret manager reference.

## 16. Testing to Prove Logs Contain No Secrets

Tests need to inspect logs across multiple layers, not just check that a mocked logger was called with an expected object.

### Test Cases

- Incorrect and correct passwords in login flows.
- OTPs, recovery codes, reset tokens, and magic links.
- `Authorization` headers, `Cookie`, `Set-Cookie`, API keys, and refresh tokens.
- Request bodies for forms, JSON, multipart uploads, and payment endpoints.
- URLs with query or path tokens.
- Exceptions from databases, HTTP clients, and providers.
- SQL query logging, bind parameter tracing, and ORM debug mode.
- APM auto-capture, breadcrumbs, crash reports, and alert payloads.
- CR/LF, tabs, Unicode controls, delimiters, and long strings.
- Nested objects with sensitive fields or unusual field names.
- Debug flags toggled on/off and retry/dead-letter paths.

### PASS Criteria

- No passwords, OTPs, session IDs, bearer tokens, API keys, or private keys appear in any log sink.
- No full request/response bodies appear on sensitive routes.
- No URL queries/paths contain tokens or signed secrets.
- Error logs contain only selected codes/classes and metadata.
- SQL logs contain no sensitive bind values.
- Event names, log levels, and field names cannot be controlled by input.
- CR/LF cannot forge log lines or corrupt record structure.
- Actor references are irreversible if policy requires pseudonymization.
- Retention, access control, and exports are enforced as designed.
- Regression tests run through the application logger, collector, and telemetry integrations.

### Secret Scanning

Secret scanners can be run on log fixtures and test artifacts to catch token/key patterns. A scanner is a supplemental control; it is not guaranteed to find all credentials and does not replace schema allowlists. Use synthetic test secrets matching realistic patterns without real system access.

## 17. Implementation Example: Safe Request Logging

A logger should receive an object constructed from permitted fields:

~~~javascript
function logRequestCompleted(request, response, durationMs) {
  const event = {
    event: "http.request.completed",
    timestamp: new Date().toISOString(),
    requestId: request.serverRequestId,
    route: request.routeTemplate,
    method: request.method,
    statusCode: response.statusCode,
    durationMs: Math.max(0, Math.round(durationMs))
  };

  logger.info(event);
}
~~~

Do not include raw URLs, headers, bodies, cookies, `Authorization`, or exceptions in the event. If an actor reference is needed, add a policy-permitted field and pseudonymize if required. Do not call `JSON.stringify(request)` for debugging convenience.

### Authentication Failure Logging Example

~~~javascript
function logAuthenticationFailure(request, reasonCode) {
  const allowedReasons = new Set([
    "invalid_credentials",
    "account_locked",
    "mfa_required"
  ]);

  if (!allowedReasons.has(reasonCode)) {
    reasonCode = "other";
  }

  logger.warn({
    event: "auth.login.failed",
    requestId: request.serverRequestId,
    reasonCode,
    sourceCategory: classifyNetworkSource(request)
  });
}
~~~

Do not log passwords, password hashes, OTPs, account recovery secrets, or the full request. If an account reference is necessary, use an internal policy-compliant code and avoid logging full email addresses by default.

## 18. Common Mistakes and Fixes

| Mistake | Why it is unsafe | Remediation |
|---|---|---|
| Logging entire request/response | Bodies and headers may contain credentials, PII, and private content | Field allowlist; do not log bodies by default |
| Stripping only fields named `password` | Secrets may appear under other names or in nested objects | Schema allowlist and source-level redaction |
| Logging tokens masked to a few characters | Still creates linkable records or reveals structure | Do not log bearer secrets |
| Hashing passwords/tokens and logging them | Hashes can be brute-forced or used for correlation | Omit secrets; use separate references if needed |
| Trusting the collector to redact | Secrets already traversed layers upstream of the collector | Redact at source; collector is a secondary layer |
| Logging raw exceptions | Message/cause/context may contain queries, URLs, and credentials | Log error code/class and selected metadata |
| Enabling ORM bind logging in production | Parameters may contain sensitive data | Log operation/query ID; do not log bind values |
| Logging full URLs and `Referer` | Queries/paths may contain reset or signed tokens | Log route template; strip queries and secret paths |
| Logging CR/LF in text messages | Can forge lines or break parsers | Structured logging, serialize, and bound fields |
| Using user input as event/level | Can spoof event types or pollute dashboards | Fixed event names and levels |
| Retaining logs indefinitely | Expands exposure window and leakage scope | Purpose-based retention, delete all copies |
| Deleting one line on dashboard and assuming deletion | Indexes, archives, queues, or backups may still hold copies | Check every sink and purge process |
| Using audit logs to store full evidence | Audit logs can become a sensitive data store | Store references and use a separate controlled evidence store |

## 19. Design and Code Review Checklist

- [ ] Data classification and an explicit list of do-not-log fields exist.
- [ ] Passwords, OTPs, recovery codes, session IDs, access/refresh tokens, API keys, and private keys are completely excluded.
- [ ] Cookies, `Authorization`, request bodies, and response bodies are not logged by default.
- [ ] Log schemas use field allowlists; whole requests, responses, or domain objects are not serialized.
- [ ] Route templates are used instead of raw URLs/queries where appropriate.
- [ ] Error trackers/APM/breadcrumbs/crash reporters are checked for auto-capture.
- [ ] ORMs/drivers do not log sensitive bind parameters in production.
- [ ] Redaction occurs at the source; collectors and downstream act as supplemental layers.
- [ ] Masking/hashing is used only with clear purpose, threat model, and policy; never for bearer secrets.
- [ ] Pseudonymous references contain no secrets and enforce key controls when HMAC is used.
- [ ] Structured loggers serialize control characters; input does not control event name, level, or field names.
- [ ] User-supplied log fields have length limits and log injection protection.
- [ ] Log access, exports, retention, encryption, and backups are managed.
- [ ] Alert/chat/email integrations do not copy secrets or raw payloads.
- [ ] Incident response includes revoking/rotating credentials and handling all log copies.
- [ ] Secret-scanning fixtures and regression tests run across application, collector, APM, and export paths.

## Conclusion

Never logging passwords, tokens, secrets, or sensitive data is a control that must be enforced right where logs are created. Define permitted data via an allowlist, minimize fields, use structured logging, never log raw request/response bodies or exceptions, and inspect APM, SQL tracing, proxies, alerts, and collectors as well. Downstream redaction, encryption, access control, and retention are supplemental layers; they do not make a logged secret safe. If credentials have leaked into logs, stop further leakage, revoke or rotate the credentials, and remediate all copies according to incident response procedures.
