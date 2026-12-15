# No secret disclosure in errors

## 1. From error message to credential exposure incident

A service calls a payment provider using an API key. When a request fails, the client library creates an exception containing the request description and headers. The application already hides stack traces from responses, yet still returns `exception.getMessage()` to the frontend and sends the raw exception to an error-tracking system. The API key can appear in both places.

The issue here does not lie solely in the shape of a stack trace. A secret moved from its authentication context to outputs with completely different audiences, access permissions, and retention periods.

In the Error handling chapter, the requirement **no secret disclosure in errors** must protect the entire data path upon failure: error construction, error mapping, logging, telemetry collection, UI presentation, and support handoff.

Within the security requirements specification module, the objective is to build the chain:

```text
Secret and where it is used
    -> error paths that can carry the secret
    -> outputs and potential recipients
    -> requirements preventing data release
    -> error-handling design
    -> test cases and evidence
    -> response plan if exposure is still detected
```

After this lesson, learners can classify data needing protection, specify secret-free error contracts, recognize the limits of redaction, and define reproducible acceptance criteria.

## 2. What is a secret in the context of error handling?

A secret is data whose possession or knowledge enables authenticating, signing, decrypting, recovering access, or performing a protected action. Secrets must be identified by data capability, not merely by field name.

| Category | Examples | Consequence of unauthorized release |
|---|---|---|
| Long-lived credentials | Passwords, API keys, database credentials | Accessing systems or resources with another principal's privileges |
| Session data | Session cookies, access tokens, refresh tokens | Hijacking or extending an active session's privileges |
| Short-lived secrets | One-time codes, password-reset tokens, confirmation codes | Completing an unintended authentication or recovery step |
| Cryptographic keys | Private keys, symmetric keys, webhook signing secrets | Forging signatures, decrypting data, or spoofing trust relationships depending on context |
| Bearer-capability data | Signed URLs, download links with embedded tokens | Exercising the privileges bound to the URL or token |
| Composite strings containing secrets | Connection strings, config objects, request dumps | Exposing multiple secrets even under an ordinary top-level field name |

A public key or public product code does not become a secret merely by being a long string. Conversely, a field named `reference` is still a secret if anyone holding its value can change a password or download private documents.

Personal data, business data, and internal addresses may also require protection, though not all of them are secrets in the authentication or authorization sense. Separate classification helps set accurate requirements; do not use "not a secret" to permit logging personal data indiscriminately.

### 2.1. Assumptions insufficient to allow disclosure

- **"The token expires soon."** Recipients can still use it during its remaining lifetime; short TTLs do not justify exposure.
- **"It is the caller's own secret."** Responses, browser histories, and support systems can be forwarded to others.
- **"Logs are internal only."** The audience with log access can be far broader than those authorized to use the secret.
- **"Transport is encrypted."** TLS does not restrict recipients from storing, searching, or forwarding received values.
- **"Only the last few characters are kept."** Exposed fragments may still aid guessing, correlation, or linking; this requires separate justification and assessment.
- **"The value is hashed."** Low-entropy values can be brute-forced; stable fingerprints can also enable unintended correlation.

Even a revoked secret should not be retained arbitrarily in error history. It can reveal structure, relationships, or other data, and revocation does not delete copies already issued.

## 3. Modeling sources, transformations, and outputs

### 3.1. Sources go beyond request bodies

Secrets can originate from:

- Authorization headers, cookies, query parameters, or path parameters.
- Login, account recovery, or connection configuration payloads.
- Secrets fetched by the server from a secret store to call dependencies.
- Environment configurations or connection info on startup failure.
- Signed URLs generated during business workflows.
- Upstream responses, callbacks, or queue messages.
- Objects combining public data with authentication data.

Server-fetched secrets deserve special attention: the caller may never have known the secret prior to triggering an error. Checking only for reflection of client-sent data is insufficient.

### 3.2. Transformations can still preserve usability

```text
Original secret
  -> URL string / request object / connection string
  -> exception or cause message
  -> log formatter / trace exporter / error DTO
  -> response, log, telemetry, support ticket
```

URL encoding, Base64, JSON escaping, and compression do not protect secrets from any party capable of decoding them. Masking one representation does not prove all other representations were removed.

String truncation is likewise not reliable redaction. A token may remain intact at the start of a long message, or truncation may strip the field name so downstream filters no longer recognize it.

### 3.3. Output inventory must be locked before writing criteria

| Output | Common secret leak points | Illustrative owner |
|---|---|---|
| API, HTML, RPC | Messages, error details, headers, metadata | Application and platform teams |
| Application and console logs | Exception renderers, request dumps, startup configs | Application and operations teams |
| Tracing and error reporting | Automatic exception capture, HTTP capture, span attributes | Observability and application teams |
| Metrics | Labels or metric names concatenated from inputs or messages | Application and observability teams |
| Queues and dead-letter queues | Original payloads plus error descriptions | Integration and data platform teams |
| UI and client tools | Notifications, browser consoles, crash reporters | Frontend or mobile teams |
| Support and data exports | Diagnostic emails, tickets, downloadable files | Support and operations teams |
| Artifacts and copies | Diagnostic files, search indices, log backups | Relevant infrastructure teams |

Metrics are not an appropriate place to put request IDs or token values as labels. Beyond data exposure, high-cardinality values create massive numbers of time series. Use finite allowlisted route codes and error categories.

Do not lump every artifact into a single vague requirement. Explicitly state the scope under control, sink owners, and items requiring separate requirements—for example, memory dumps may contain process-wide data.

## 4. Which risk scenarios drive which requirements?

A risk statement should specify condition, behavior, recipient, and consequence:

> When the provider rejects a request, the HTTP client exception includes the authorization header. An automatic error collector sends the exception to a telemetry store with broader access than the secret store. Anyone with telemetry read access can extract the credential to call the provider with the system's privileges.

Additional scenarios:

| ID | Secret path | Potential consequence |
|---|---|---|
| R-01 | Exception message placed into response | Caller obtains credentials or tokens they were never permitted to know |
| R-02 | Formatter logs both cause and request object | Log readers obtain secrets even though the main log message is masked |
| R-03 | Agent captures exception before application filtering | Secret leaves the process before redaction runs |
| R-04 | Secret in URL enters access logs or traces | Multiple recipients receive copies of a capability value |
| R-05 | Frontend sends raw error response to tracking service | Disclosure scope expands beyond backend intent |
| R-06 | Current logs are cleaned, but exports and backups remain intact | Secrets remain discoverable in historical records |
| R-07 | Failed startup config dumped to console | Server secrets enter infrastructure log aggregation |

Masking at the API only partially addresses R-01. It does not address R-02, R-03, or historical copies in R-06. Every path requires its own controls and evidence.

## 5. Design principle: minimize data before constructing errors

### 5.1. Exclude secrets from exceptions unless needed

An exception used for control flow or failure classification typically needs only an error type, internal code, and non-secret metadata.

Dangerous example:

```java
throw new IllegalStateException(
    "Provider rejected apiKey=" + apiKey + ", request=" + request
);
```

Even if the response is mapped safely, the secret already sits inside the exception and can be captured by another agent, debugger, or formatter.

A better internal message uses an event code and an approved dependency name, omitting credentials, raw payloads, or objects with uncontrolled `toString()` methods. Fixing only the outer message line is insufficient if an attached cause still holds raw data; inspect the entire exception tree and collection mechanisms.

### 5.2. Select fields by allowlist

A schema-compliant safe error record may include:

```json
{
  "event": "dependency_call_failed",
  "requestId": "46c3385b-8d63-41af-8fe6-7c6068e79548",
  "routeId": "payment.create",
  "dependencyId": "payment-provider",
  "failureCategory": "UPSTREAM_UNAVAILABLE",
  "deploymentRevision": "candidate-build-15"
}
```

These values are illustrative data. Route ID is a defined route name, not a raw URL; dependency ID is a logical name, not a connection string; failure category is a finite code, not an upstream-supplied message.

Do not take a large context object and merely strip a few fields named `password` or `token`. New fields, nested structures, array elements, or unpredictable names can slip secrets past a denylist.

For data outside the approved schema, the default behavior should be exclusion from error events. Update the schema and assess purpose before adding new fields.

### 5.3. Separate diagnostic identifiers from capability data

Request IDs should be generated by a trusted component, contain no secrets, and grant no log-reading rights. Never use session IDs, access tokens, or recovery tokens as correlation IDs.

If correlating usage of a credential is necessary, prefer a non-secret credential identifier provided by the credential management system, if available and appropriate. Do not generate fingerprints from arbitrary secrets and assume they are safe by default. Linkage purpose, sensitivity, access rights, and retention still require review.

## 6. Secret-free public error contract

Example response for an unexpected processing failure:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{
  "code": "INTERNAL_ERROR",
  "message": "Unable to process the request right now.",
  "requestId": "46c3385b-8d63-41af-8fe6-7c6068e79548"
}
```

`code` is a stable client code, `message` is chosen from approved public wording, and `requestId` is for correlation. None of the fields pull values from raw exceptions or authentication payloads.

For input errors, approved field names and rule codes can be returned without returning the secret value:

```json
{
  "code": "INVALID_INPUT",
  "message": "Input does not meet published rules.",
  "fields": [
    {"field": "password", "rule": "POLICY_NOT_MET"}
  ],
  "requestId": "e3d287a7-dd51-40f3-b955-688a466fa296"
}
```

Some flows require generic messages to avoid revealing whether an account exists. That rule must be designed alongside the authentication policy rather than inferred directly from exception types.

Do not replace all errors with a success status merely to hide details. Statuses and business semantics must still follow the contract. Likewise, do not promise a transaction did not happen or instruct blind retries when dependency state is indeterminate.

Headers intentionally created to carry tokens per an authentication contract—such as when issuing a session—are a distinct data flow from secrets accidentally appearing in error diagnostics. Distinguish designed credential-issuance flows from unintended disclosures; do not use this distinction as an excuse to echo old credentials in error bodies or debug headers.

## 7. Java example: error schema that rejects raw exceptions

The example below uses Java 17+ syntax. It illustrates two separate data types for public responses and minimal operational events.

```java
import java.util.UUID;

public final class SecretSafeErrors {
    private SecretSafeErrors() {}

    public enum RouteId {
        LOGIN,
        PAYMENT_CREATE
    }

    public enum FailureKind {
        CREDENTIAL_REJECTED,
        UNEXPECTED_FAILURE
    }

    public record PublicBody(
        String code,
        String message,
        String requestId
    ) {}

    public record PublicReply(int status, PublicBody body) {}

    public record SafeEvent(
        UUID requestId,
        RouteId route,
        FailureKind failure
    ) {}

    public static PublicReply credentialRejected(UUID requestId) {
        return new PublicReply(
            401,
            new PublicBody(
                "AUTHENTICATION_FAILED",
                "Unable to authenticate with the provided credentials.",
                requestId.toString()
            )
        );
    }

    public static PublicReply unexpected(UUID requestId) {
        return new PublicReply(
            500,
            new PublicBody(
                "INTERNAL_ERROR",
                "Unable to process the request right now.",
                requestId.toString()
            )
        );
    }
}
```

Security-significant decisions:

- Neither response factory accepts passwords, tokens, exceptions, or request objects.
- Public messages are fixed literals, never concatenated with inputs or upstream messages.
- `SafeEvent` holds only UUIDs and enums, with no free-form fields carrying diagnostic payloads.
- Request ID is generated and passed from a trusted layer; it is never derived from a secret.
- Operational events go to appropriate sinks and are never merged into client-facing DTOs.

This represents a design-level data-flow constraint, not proof that the entire application is secure. Constructors must still be used properly, request IDs must be valid, and the HTTP layer must fully uphold the authentication protocol contract. The `status` value inside the object must be applied by the adapter as the actual HTTP status.

The pattern does not yet address parsers, middleware, gateways, auto-capturing error agents, or logger outages. Nor does it protect a secret already printed to console by a library before the mapper is invoked.

When integrating logging, do not accidentally pass the raw exception alongside a safe event:

```java
// Having a safe event does not make the exception itself safe.
// Do not treat this call as satisfying anti-secret-disclosure requirements.
logger.error("dependency_call_failed", exception);
```

Verify active exception renderers and all exporters. Unless exception contents are proven policy-compliant, standard events should not attach them.

## 8. Redaction: proper placement and understanding limits

### 8.1. Redact before release boundaries

Redaction is the removal or replacement of disallowed data, such as with the constant `[REDACTED]`. It serves as an additional control layer for data with known schemas and semantics.

Processing order must be explicitly designed:

```text
Schema-bound data
  -> select permitted fields
  -> remove or mask identified sensitive fields
  -> build message / serialize for output context
  -> enforce size limits and emit
```

If data has already been written to temporary files, sent via an exporter, or enqueued before masking, downstream redaction does not protect that copy.

Application log formatters do not automatically control agents that capture exceptions prior to the formatter. Similarly, a frontend masking an error on screen does not erase the response already visible in network inspectors or sent to telemetry.

### 8.2. Specific rules to confirm

| Case | Requirement to clarify |
|---|---|
| Authorization headers and cookies | Never log values; identify by protocol semantics, including valid name variants |
| Nested JSON or arrays | Apply schema policy at every depth in scope, not only top-level fields |
| URLs and connection strings | Do not emit originals; prefer route or dependency IDs instead |
| Exceptions with causes and suppressed exceptions | Do not scrub only the outer message and render the rest verbatim |
| Arbitrary objects | Do not call `toString()` first hoping filters understand every format |
| Oversized data or unsupported structures | Drop unsafe parts; emit minimal event and payload-free internal signal |
| Filter failures | Never fall back to raw data when redaction cannot complete |

Masking with a number of asterisks equal to the secret's length can reveal length. A fixed placeholder avoids that leak, though it does not replace checking other fields and copies.

### 8.3. Why regex or exact-value matching is insufficient

Regexes can miss secrets without familiar prefixes, encoded values, split strings, or library-generated field names. Exact-value filters may also fail to recognize new secrets issued by dependencies.

Do not distribute real secrets across every logging system just to populate find-and-mask lists. That practice creates even more places holding secrets.

Prioritize keeping secrets out of error data at the source, using field-restricted schemas, and disabling unnecessary payload capture. Scanners and regexes assist in detecting or reducing known patterns; they are not complete proof against all possible strings.

## 9. Verifiable security requirements suite

The IDs below are project templates, not verification results of a live system.

| ID | Requirement | Evidence |
|---|---|---|
| SECERR-01 | Secret inventory and usage sources are identified for in-scope flows | Data diagrams and field classifications |
| SECERR-02 | Public error messages and DTOs draw only from approved schemas and wording lists | Schemas, mappers, and unknown-error cases |
| SECERR-03 | Standard logs and error telemetry receive no credentials, secrets, or raw request objects outside defined policy | Collector configs and observed emitted data |
| SECERR-04 | Secrets, session tokens, or capability URLs are never used as correlation IDs or metric labels | Event schemas and metric catalogs |
| SECERR-05 | Exception handling inspects messages, causes, suppressed exceptions, and framework-added fields | Multi-layer fixtures and collector outputs |
| SECERR-06 | Upstream bodies and connection configs are not forwarded verbatim to clients on error | Dependency and startup failure tests |
| SECERR-07 | Redaction completes before data reaches sinks unauthorized for raw data | Processing-order diagrams and per-sink observations |
| SECERR-08 | When redaction or logging fails, the system does not fall back to emitting raw payloads | Fault injection and minimal responses/events |
| SECERR-09 | Parsers, middleware, edge layers, and client telemetry each have designated error-control owners in scope | Layer matrix and test results |
| SECERR-10 | Deployments do not enable request dumps, debug payloads, or secret capture outside confirmed configs | Effective config and tests on candidate build |
| SECERR-11 | Acceptance evidence uses synthetic secrets with no real access privileges | Fixture records and inspection results |
| SECERR-12 | Exposure-response procedures identify affected credentials, recipients, and revocation or rotation actions | Drills and owner roster |

### 9.1. A detailed specification for a dependency error path

```text
Scope:
  Order creation API and calls to the payment provider on the candidate build.

Data prohibited from diagnostic release:
  Server API keys, authorization headers, cookies, signed URL tokens,
  connection strings, and raw bodies classified as containing secrets.

Outputs to inspect:
  API responses, standard logs, trace exporters, error stores, and client telemetry.

Behavior:
  Use fixed public error codes and messages.
  Record minimal schema-compliant events without attaching raw requests or Throwables.
  Do not fall back to raw payloads if redaction or logging fails.

Pass criteria:
  Mandatory error cases are genuinely triggered.
  Zero canary secrets appear in prohibited sinks within the locked observation window.
  Responses preserve schema and business semantics for each case.

Limitations:
  Explicitly list unobservable sinks, untested platforms, and missing evidence.
```

Do not use "masking enabled" as a closing criterion. Prove the actual values received at exact boundaries under the configuration applied to the build under acceptance.

## 10. Test design using synthetic secrets

### 10.1. Canaries with defined sources and placements

A canary in testing is a marker value with no real access rights, placed in positions capable of carrying secrets.

```text
SYNTHETIC_ONLY_AUTH_A_6D3F
SYNTHETIC_ONLY_SERVER_KEY_B_8A42
SYNTHETIC_ONLY_RESET_C_5E19
```

Separate canaries by source to pinpoint which path leaked: client-sent secrets, server-used credentials, and upstream-returned secrets. Distinct markers can be added for messages, causes, and suppressed exceptions.

Do not create live production credentials to act as test canaries. Fixtures need only be distinctive enough to detect in a controlled environment.

If a scanner requires specific formats, generate synthetic values per the scanner's fixtures and confirm they carry no real access rights. Avoid having test data mistaken for active credentials.

### 10.2. Illustrative test matrix

| Case | Scenario setup | Verification condition |
|---|---|---|
| TC-01 | Login failure with canary password | Responses and logs contain no raw password or rejected value |
| TC-02 | Auth header or cookie carries canary, request fails | Request-receiving layers emit no canary to prohibited sinks |
| TC-03 | Server's synthetic API key reflected in mocked dependency error | Client, standard logs, and exporters do not receive that value |
| TC-04 | Canary placed in cause and suppressed exception | Not rendered indirectly alongside outer exception |
| TC-05 | Tokenized URL or synthetic connection string fails | Access logs, traces, and messages do not retain raw capability strings |
| TC-06 | Sensitive fields inside nested objects or arrays | Not missed due to top-level-only filtering |
| TC-07 | Data represented in URL-encoded, JSON-escaped, or Base64 form in fixtures | Do not rely solely on plain-text string search to conclude safety |
| TC-08 | Very long error message with secrets before and after truncation boundary | Neither secret fragment leaks nor raw fallback triggers |
| TC-09 | Redaction filter throws error or encounters unsupported structure | Unsafe data dropped; minimal error path maintained |
| TC-10 | Logger or exporter fails, retries, or spools data | No side sink or spool retains out-of-policy payloads |
| TC-11 | Parser, middleware, or startup config failure | Disclosure controls hold without reaching the controller |
| TC-12 | Frontend receives error body containing canary from test server | Does not forward raw body to telemetry or tickets |
| TC-13 | Export records and search related indices within test scope | No shadow copies bypassed by the main pipeline |
| TC-14 | Swap canary credential A for B in the same scenario | Public content does not vary with secret value, barring explicitly allowed independent fields |

Case TC-14 helps detect error content depending on secrets, though it does not by itself rule out all side channels. Timing, length, status, and authentication behavior differences may need separate threat-model analysis.

### 10.3. Oracles must know what they observed

Minimum checks include:

1. Confirm the target error branch executed and the intended fixture was used.
2. Capture full responses including body, headers, and protocol metadata.
3. Wait for or confirm export completion within the locked observation window; not seeing data immediately does not mean it was not sent.
4. Inspect every sink in the catalog, including exception formatters and auto-capture mechanisms.
5. Search for both raw and transformed fixture variants; inspect structures to catch unauthorized placements.
6. Verify permitted content remains intact: code, schema, status, and request ID match the contract.
7. Document latency, sampling, access permissions, and unobservable areas.

Sampling can cause an event to miss a single run. In test environments, configure or verify deterministically so data demonstrably traverses inspection points. Never count unobserved branches as PASS.

Canary searches do not replace inspecting message sources and agent configs. Both evidence types complement each other: one shows observed behavior, the other identifies unexecuted paths.

## 11. Logs, telemetry, and artifacts must be protected across their lifecycle

### 11.1. Internal does not mean permitted to store secrets

Log stores, traces, and tickets exist for debugging, have broad user access, and support exports. Runtime permission to use a credential does not translate into permission to read that credential in a diagnostic store.

Restrict read permissions, retention periods, and recipients for permitted diagnostic data. These measures support data protection; they do not replace the goal of avoiding unnecessary secret logging.

A response with `Cache-Control: no-store` does not stop applications from logging bodies or users from taking screenshots. Likewise, encrypting log storage does not eliminate the risk of authorized search users extracting secrets.

### 11.2. Copies, retries, and recovery

Observability pipelines can create spool files, retry records, search indices, and backups. If filtering happens after a buffering step, secrets may persist in buffers even though the final displayed record is masked.

For error data deleted or restricted after an incident, restore procedures must consider whether old copies could return to searchable stores. Document recovery behaviors, inability to selectively purge, and corresponding access controls.

Do not claim "clean everywhere" merely by editing one record in a log UI. Remediation scope must follow the actual recipient and copy inventory.

### 11.3. Deep diagnostic artifacts

Memory dumps, heap dumps, or process snapshots can contain in-memory secrets even when DTOs and logs are clean. This surface requires dedicated policy for generation, access, transport, retention, and use.

Do not attach these artifacts automatically to every bug ticket. If the project requires them for investigations, explicitly specify scope and limits; do not treat masked logs as proof that artifacts are safe.

## 12. If a secret leak through errors is discovered

Discovering a secret leak requires two parallel tracks: reducing the secret's continued usability and stopping the leak path from producing more copies.

An incident response sequence may include:

1. **Block the emission source:** disable unnecessary capture, fix mappers or formatters, restrict affected export streams.
2. **Determine scope:** credential type, environment, timeframe, recipients, and potential copies.
3. **Revoke or replace:** apply revocation, rotation, or session termination suited to the credential type; verify old credentials are no longer accepted within required scope.
4. **Check dependents:** ensure new credentials reach intended consumers without rotation errors or re-entering the same error path.
5. **Contain copies:** delete or isolate data where actionable, tighten search and export permissions, and document limits of backups or immutable archives.
6. **Investigate usage:** review access evidence and related activity per organizational process; neither assume exposure equals exploitation nor absence of indicators equals safety.
7. **Add regression tests:** reproduce with synthetic canaries and verify previously missed sinks.

Rotating a secret does not erase historical copies. Deleting logs does not invalidate a still-active credential. Both actions address different parts of the incident.

Never copy secrets into ticket titles, screenshots, support chats, or incident reports to describe the leak itself. Use non-secret identifiers and minimized evidence; keep necessary investigative data within appropriate permission boundaries.

## 13. Traceability from requirements to acceptance decisions

An illustrative chain for R-03:

```text
Risk:
  Agent auto-captures raw exceptions before application filtering.
    -> SECERR-03, SECERR-05, SECERR-07, SECERR-10
    -> Design: disable payload capture and adopt safe event schema
    -> Test cases: TC-03, TC-04, TC-07, TC-10
    -> Evidence: effective configuration and actual data received at exporter
    -> Conclusion: passed items, unobserved areas, and remaining actions
```

Acceptance records should capture:

| Component | What to record |
|---|---|
| Scope | Inspected routes, dependencies, environments, and sinks |
| Versions | Application build, collection configs, and policy revision |
| Fixtures | Canary types, injection points, and target error branches |
| Results | Schema, status, data exports, and per-case outcomes |
| Limitations | Sampling, latency, sinks lacking inspection access, or untested branches |
| Owners | Parties responsible for data sources, agents, exporters, clients, and support workflows |
| Residual risk | Unresolved issues and decisions under applicable authority |

A closing criterion may be:

> On the build and configuration recorded in the dossier, every mandatory case for in-scope flows and sinks genuinely executed; no canaries appeared in prohibited channels within the locked observation window; permitted responses and events remained contract-compliant; unverified items are listed separately and not counted as passed.

This is a conclusion within the scope of evidence. It is not a guarantee that every library, future configuration, or possible secret has been verified.

When changing HTTP clients, error agents, log formatters, request schemas, providers, or export paths, re-examine assumptions and related tests. A new capture configuration can reopen leak paths even when the public mapper is unchanged.

## 14. Mistakes to avoid

| Mistake | Why insufficient | Improvement |
|---|---|---|
| Hiding stack traces while returning raw messages | Secrets may sit directly in the message | Use allowlisted public codes and messages |
| Masking only fields named `password` | Secrets can appear in URLs, headers, or other field names | Classify by source and schema |
| Masking after serialization or export | Raw copies may already be stored or transmitted | Place controls before each release boundary |
| Logging raw exceptions alongside safe structured events | Exception renderers still output messages and causes | Control every parameter and auto-capture mechanism |
| Using secrets as correlation IDs | Moves capability data into diagnostic stores | Use independent, non-capability request IDs |
| Relying on regex as sole proof | Misses encodings, formats, or new secrets | Prevent at source, restrict schemas, and test across layers |
| Falling back to raw data when masking fails | Leaks secrets precisely when protection breaks | Drop unsafe data and keep minimal events |
| Scanning only the primary log store | Exporters, clients, queues, and backups may hold copies | Maintain a sink inventory and ownership list |
| Rotating and considering the incident closed | Historical copies and error paths may persist | Combine revocation, source blocking, and copy containment |
| Using real secrets to prove leaks | Recreates the very incident to be prevented | Use synthetic canaries with no real privileges |

## 15. Specification practice for a password-reset flow

A system generates password-reset URLs with one-time tokens. When the email service fails, the exception contains the full URL. The backend returns the message to the frontend, writes the exception to logs, and sends the error to a tracking service. Support teams can export error records to files. The log aggregation system maintains search indices and separate backups.

Build a specification containing:

1. Classification of the token and URL by capability, noting non-secret data that still requires restriction.
2. Data flow diagram from token generation to exception, response, logs, exporter, and support file.
3. At least three risk scenarios with specific recipients and consequences.
4. Public error schema and minimal operational event carrying neither URL nor token.
5. Exact locations to strip data before exception creation and before remaining release boundaries.
6. Behavior when logging or redaction fails, avoiding fallback to the raw URL.
7. Distinct canaries for outer message, cause, suppressed exception, and exporter data.
8. Locked sink list, observation window, test config, and rules against counting unobserved branches as PASS.
9. Procedures to invalidate issued tokens upon leak detection, plus handling limits for logs, exports, and backups.
10. Mapping of each requirement to owners, test cases, and acceptance evidence.

The completed dossier must show others where secrets were excluded, which outputs were observed, where evidence is still lacking, and how the system keeps error messages helpful without turning diagnostics into unintended capability channels.
