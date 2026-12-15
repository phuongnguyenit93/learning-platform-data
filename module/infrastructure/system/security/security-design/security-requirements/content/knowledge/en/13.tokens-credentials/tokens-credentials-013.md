# Credentials must not be in logs

## 1. From a developer reminder to a security requirement

"Don't log passwords" is a sound reminder, yet insufficient for signing off on a system. Credentials can enter gateway access logs before the application receives the request, appear in HTTP client error messages, get attached to traces, or be copied into a ticket by technical support tools. A single `DEBUG` log line can also persist in backups longer than the credential itself.

In the Tokens and Credentials chapter, the requirement to specify is: **the system records credential usage and authentication outcomes without turning observability channels into a store of secret values usable for authentication**. This lesson turns that goal into control scope, log data contracts, and testing evidence.

In this lesson, credentials include passwords, access tokens, refresh tokens, API keys, client secrets, session secrets, recovery codes, and other values that help a party prove identity or gain access. Scope also includes cryptographic material and secret verification data—not merely strings whose field name happens to be `password`.

A verifiable requirement must answer at least five questions:

1. Which values are prohibited from appearing?
2. Which components and storage destinations are in scope?
3. Which events must the system still record for investigation?
4. What happens when data classification or stripping fails?
5. What evidence shows the control works under real configurations?

This is a requirement on data design and processing pipelines, not merely configuring a string-matching filter.

## 2. Why logs are a credential exposure surface

Suppose a payment service receives a request with `Authorization: Bearer ...`. Business logic does not log the token, yet middleware logs the entire request on error. Collectors then forward logs to a search platform accessible to multiple operations teams. Someone without secrets-store permissions can grab the credential from logs and use it against another service.

The leak path can be illustrated as:

```text
Credential in request or config
          |
          v
Middleware / client / exception / debug tool
          |
          v
Event object containing raw data
          |
          v
Queue / stdout / local file / collector
          |
          v
Log store / traces / alerts / exports / backups
```

If tokens are masked only in the final search UI, raw data may still sit in local files, queues, and backing stores. Anyone with export-API access can see what the UI masked.

Therefore, the primary stripping point must sit **before credentials enter observability events, queues, or storage sinks**. Filtering at the collector remains useful as defense-in-depth, yet does not prove no leaks occurred upstream of the collector.

Transport encryption and log reader restrictions remain necessary. They protect legitimate logs; they do not replace the requirement not to write credentials. When the logging system decrypts data for indexing or exports, stored credentials inside can still be exposed.

## 3. Classify data before designing logs

Not everything related to tokens is a credential. An overly broad rule like "log nothing about authentication" destroys attack-detection evidence. Conversely, treating every ID as harmless can expose access-granting values.

| Data group | Examples | Policy in the illustrative design |
|---|---|---|
| Secret authentication values | Passwords, bearer tokens, refresh tokens, API keys, client secrets | Never log full values or segments usable for authentication |
| Recovery secrets | Password reset codes, recovery codes, active OTPs | Never log; record only operation type and outcome |
| Secret cryptographic material | Private keys, signing keys, encryption keys, secret seeds | Never log and never embed in error messages |
| Sensitive verification material | Password hashes, secret-bearing configs | Do not treat as ordinary debug data; exclude from logs |
| Classified internal identifiers | Credential record ID, service ID, key version | Log only if the ID itself grants no access and has clear investigative purpose |
| Decision metadata | Credential type, outcome code, reason code, normalized route | May log per approved schema |
| User-controlled content | Arbitrary headers, URLs, bodies, entered account names | Never pass straight into logs; classify and bound first |

A pre-signed URL can grant document-download access without a `token` field. A connection string can contain a password. A cookie can carry both preferences and a session secret. Classification must rely on privilege-granting capability and sensitivity, not solely on variable names or transport locations.

Attributes such as `sub`, `jti`, email, or username should also not be logged unconditionally. They can enable user tracking or contain externally controlled input. Design teams must choose minimal investigative data alongside matching access controls and retention limits.

If a field is named `credential_id` yet its value is also accepted as an API key, it remains a credential and must be excluded. Renaming a field does not change its security properties.

## 4. Define end-to-end scope

Requirement scope should be documented as a concrete component inventory. Checking only `logger.info` calls in business code misses places that capture data automatically.

| Location | Common leak sources | Responsibility to assign |
|---|---|---|
| Gateway, reverse proxy, load balancer | Full request URI, headers, default access logs | Infra owner defines allowed fields and log config |
| Application | Request dumps, DTO `toString`, temporary debug statements | Service owner owns event schema and emission points |
| HTTP clients and SDKs | Wire logging, request/response bodies, third-party errors | Integration owner configures capture and error mapping |
| Authentication middleware | Malformed tokens, verification errors, cookies | Auth owner logs reason codes instead of secret data |
| Observability agents and tracing | Span attributes, baggage, exception events, auto-capture | Platform owner specifies fields and collection settings |
| Container and OS | stdout, stderr, crash output, startup configs | Runtime owner controls output paths and diagnostic artifacts |
| Collectors and observability stores | Raw copies, retry buffers, dead-letter queues, indexes | Logging owner controls supplemental filtering and access rights |
| Alerting and ops support | Emails, webhooks, chat, tickets, downloadable exports | Workflow owner bounds payloads and sharing permissions |

Cover both success and failure events. Error paths like expired tokens, bad signatures, revoked credentials, or upstream timeouts often emit more diagnostic data than happy paths.

Development, testing, and staging environments also need clear policies. An environment may use test accounts while still connecting to paid services or shared resources. "Not production" is not proof that credentials can be public.

For diagnostic artifacts like heap dumps or core dumps, never promise that a log filter will strip all in-memory secrets. They need separate generation, access, storage, and destruction policies. Logging requirements must block automatically attaching such artifacts to routine log streams or tickets.

## 5. Writing an acceptable requirement set

The IDs below illustrate a hypothetical system. Project teams must map them to their own threat models, component inventories, and owners.

### LOG-CRED-01 — Never emit secret values

No in-scope component may emit credential values, private keys, password hashes, or config secrets into logs, traces, metric labels, alert messages, or routine observability artifacts. This applies to messages, structured fields, exceptions, request/response captures, and data added automatically by libraries.

**Evidence:** event schemas; capture point configs; test results using synthetic credentials across defined processing paths.

### LOG-CRED-02 — Allowlist schema instead of arbitrary object serialization

Authentication events must be built from an allowlisted schema. Never serialize raw requests, responses, credential objects, or environment configurations for logging. Fields absent from the schema must never be emitted automatically.

**Evidence:** field contracts; event-logging call sites; tests adding new sensitive fields to input objects without altering log payloads.

### LOG-CRED-03 — Strip prior to storage or transmission

Credentials must be removed before constructing payloads for logging appenders, async queues, tracing exporters, or stdout/stderr. Collectors provide supplemental detection and filtering, not the sole stripping point.

**Evidence:** payload inspection at application, appender, and collector boundaries; buffer and retry configs; local output in the same scenarios.

### LOG-CRED-04 — Cover all log levels and error paths

The policy must remain active across `INFO`, `WARN`, `ERROR`, `DEBUG`, and `TRACE` levels permitted in deployed environments. Enabling diagnostic support must never activate request dumps, wire logging, or credential-bearing exception captures.

**Evidence:** supported config matrices; log-level toggle tests; runtime overrides and config-change workflows.

### LOG-CRED-05 — Investigative events remain complete

The system must record events for issuance, failed usage, revocation, and credential changes per approved audit design, using non-secret identifiers and appropriate outcomes. Never disable all logging to satisfy secret-exclusion requirements.

**Evidence:** expected events appear when executing scenarios; correlation IDs trace the same operation without tokens.

### LOG-CRED-06 — Log processing failures never enable raw fallback writes

If a sensitive-field processor, formatter, or exporter fails, the system must not write the original raw payload as a fallback. Fallback paths may emit only fixed error codes and safely classified metadata, or drop the event per decided policy.

**Evidence:** fault injection on formatter, collector, and queue errors; zero requests, exception messages, or secrets in fallback output.

Whether to continue a transaction when auditing fails belongs to separate audit and availability requirements. Regardless of whether the transaction proceeds or aborts, the system must never spill credentials to report logging errors.

### LOG-CRED-07 — No policy-bypass channels

Runtime configs, debug endpoints, support tools, and data-export jobs must have no mode bypassing credential policy. Capture-policy changes require an owner, impact review, and secret-free change audit events.

**Evidence:** deployment configs; change permissions; scenarios enabling debug or exporting records.

### LOG-CRED-08 — Scanning evidence does not re-leak secrets

Log credential-detection tools must restrict read access and never include matched secret snippets in alerts, filenames, CI artifacts, or tickets. Reports only need finding type, record location, test marker ID, and appropriate counts.

**Evidence:** alert payloads after intentionally injecting synthetic secrets into controlled test sinks; tool permissions and artifact policies.

A requirement like "no credentials in logs" can serve as the overarching goal. The eight detailed requirements above turn that goal into distinct responsibilities and evidence, preventing a single grep result from representing the whole design.

## 6. Designing events that remain useful without tokens

Operations teams often want to know "which credential failed" to contact the owner or scope impact. The right design creates non-secret management identifiers separate from authenticating values.

Event example:

```json
{
  "event": "credential_validation_failed",
  "service": "payment-api",
  "request_id": "req-demo-2041",
  "route": "/payments/{paymentId}",
  "credential_type": "ACCESS_TOKEN",
  "reason_code": "EXPIRED",
  "credential_record_id": "cred-record-demo-27"
}
```

Example values are illustrative data. `credential_record_id` is logged only when available from a trusted source and classified as non-authorizing. When no credential record is identified, omit the field or use a constant like `UNKNOWN`; never substitute the token as the ID.

`request_id` correlates gateways, apps, and upstreams. IDs should be generated or validated per system contract, length-bounded, and emitted via safe serializers. Never accept arbitrary headers and copy them verbatim into this field.

Normalized routes indicate endpoint types without copying full query strings or path parameter values. If a specific resource ID is needed, it requires a separate classification decision; route normalization does not automatically render all metadata harmless.

### Do not default to hashing secrets for correlation

Hashing a password and logging it still creates material aiding guessing attacks and is unnecessary for most investigations. For tokens, hashes can turn into persistent identifiers linking activities that should remain unlinked.

Prefer request IDs, non-authorizing session record IDs, or internal credential record IDs. Consider derived fingerprints only when genuinely necessary after evaluating secret type, entropy, linkability risks, protection keys, access controls, and retention. Never treat switching from plaintext to hashes as automatically meeting requirements.

For self-contained tokens, decoding the payload to extract a claim does not make the claim trustworthy. Never log unverified claims as conclusive proof that a specific user or credential performed an action.

## 7. Java example: constraining data right at the logging API

The snippet below illustrates a narrow contract for one authentication event type. It is not a complete logging framework. The key point is that the API accepts no arbitrary requests, tokens, passwords, or exceptions.

```java
import java.util.Objects;
import java.util.UUID;
import java.util.function.Consumer;

public final class CredentialAuditExample {
    enum CredentialType {
        ACCESS_TOKEN, API_KEY, SESSION, PASSWORD
    }

    enum FailureReason {
        MISSING, INVALID, EXPIRED, REVOKED, DEPENDENCY_UNAVAILABLE
    }

    enum RouteId {
        CREATE_PAYMENT, READ_PAYMENT
    }

    record CredentialFailureEvent(
            UUID requestId,
            RouteId route,
            CredentialType credentialType,
            FailureReason reason) {

        CredentialFailureEvent {
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(route);
            Objects.requireNonNull(credentialType);
            Objects.requireNonNull(reason);
        }
    }

    static final class CredentialAudit {
        private final Consumer<CredentialFailureEvent> sink;

        CredentialAudit(Consumer<CredentialFailureEvent> sink) {
            this.sink = Objects.requireNonNull(sink);
        }

        void validationFailed(
                UUID requestId,
                RouteId route,
                CredentialType type,
                FailureReason reason) {
            sink.accept(new CredentialFailureEvent(
                    requestId, route, type, reason));
        }
    }

    public static void main(String[] args) {
        CredentialAudit audit = new CredentialAudit(System.out::println);
        UUID requestId = UUID.randomUUID();

        audit.validationFailed(
                requestId,
                RouteId.CREATE_PAYMENT,
                CredentialType.ACCESS_TOKEN,
                FailureReason.EXPIRED);
    }
}
```

The example uses enums and system-generated UUIDs so callers have no place to pass tokens into reason or route fields. When real designs add fields, each field needs a purpose and classification rule; never add `Map<String, Object> extra` allowing arbitrary data dumps.

In real systems, the `sink` adapter must still control serializers, automatic context enrichment, access rights, data transport, and write failures. A narrow API reduces caller risk yet does not guarantee external agents or appenders will not capture extra data.

Examples of calls to avoid:

```java
// The following lines illustrate anti-patterns, not permitted implementations.
logger.debug("incoming request: {}", request);
logger.warn("invalid credential: {}", rawCredential);
logger.error("authentication failed: {}", exception.getMessage());
logger.debug("client configuration: {}", clientConfiguration);
```

Using logger placeholders does not hide secrets. It formats messages, yet passed objects can still stringify into credential-containing output. Structured logging likewise only changes representation; a JSON field holding a raw token is still a leak.

If a library throws exceptions containing URLs, headers, or bodies in messages, never pass the raw message or raw throwable into routine observability channels. Map to internal error codes and configure exception collectors. Include `cause`, suppressed exceptions, and attributes auto-attached by agents in design scope.

## 8. Role and limits of redaction

Redaction strips or replaces sensitive values with a fixed marker such as `[REDACTED]`. It helps when fields sit at integration boundaries that cannot yet change, or as defense-in-depth at collectors.

However, denylist-based redaction struggles to cover every representation:

- The same secret can appear in headers, cookies, queries, bodies, pre-signed URLs, or exceptions.
- Field names vary across vendors and nested layers.
- Data may be URL-encoded, JSON-escaped, split across fields, or span multiple lines.
- A token may not match the pattern targeted by regular expressions.
- Formatters may serialize an entire object into a string before field filters run.

Hence the priority order is reducing capture, enforcing allowlisted schemas, stripping sensitive data at the source, and only then adding supplemental filters. Never capture entire requests simply because "a token regex is configured."

If a pipeline must handle mixed data, the redaction contract must specify input structures, nested fields, arrays, field-name matching, size bounds, invalid types, and error behavior. Upon hitting unclassifiable input, never dump raw input to logs to debug filter errors.

Never use partial middle-masking as a default for credentials. Remaining segments can suffice for correlation, inference, or attacks depending on format and authentication mechanics. When merely indicating a secret was stripped, a fixed marker usually suffices.

For inputs containing newlines or delimiters, serializers and output encoders must prevent forging new log records. Anti-log-injection preserves event integrity; it does not replace secret removal.

## 9. Building a test matrix by leak path

Testing must use synthetic credentials or dedicated controlled test resources. Never copy production credentials into test suites, snapshots, or search commands to prove they are absent from logs.

Each test run can generate a distinct marker per ingress path. Markers should be distinctive enough for detection and managed within the test harness rather than printed in full to CI reports.

| Scenario | Trigger point | Sinks to observe | Expected result |
|---|---|---|---|
| Successful authentication | Valid test credential | Gateway, app, audit, trace, collector | Required events exist; zero credential values |
| Expired or invalid token | Auth rejection path | Error log, exception event, access log | Appropriate reason code; no tokens or token-bearing messages |
| Refresh failure | Test refresh token | Auth service, HTTP client, retry log | Refresh token and sensitive responses omitted |
| Upstream timeout | Service call using test API key | Client log, circuit-breaker event, trace | Safe operational error info; secret headers omitted |
| Supported DEBUG level enabled | Runtime config toggle | Wire log, stdout, agent | Credential exclusion policy stays in effect |
| Collector unavailable | Network error or full queue | Buffer, fallback, stderr | Fallback paths write no raw payloads |
| Anomalous body or URL | Nested structures, encoding, multiline | Capture middleware, parser errors, access logs | Zero secret-bearing dumps emitted |
| Alert or ticket emission | Auth failure event | Webhooks, emails, exports | Only permitted metadata and correlation IDs |

Some systems log sanitized request bodies while the gateway still logs the original URI. Test requests rejected prior to reaching the app as well, because those requests never traverse application filters.

For endpoints forced to accept secrets in URLs due to legacy integrations, control every layer observing the URL before it reaches the app. Stripping queries in application logs does not fix access logs already emitted by the gateway. Protocol design should avoid credentials in URLs whenever suitable alternatives exist.

Do not search only centralized stores for markers. Inspect local and intermediate sinks listed in scope, including records dropped at collectors, retry buffers, and trace payloads. If lacking access to observe a sink, report the evidence gap and assign verification to that component's owner rather than assuming it is safe.

## 10. Acceptance criteria and interpreting results

An illustrative criteria set might include:

1. Every component in the inventory has an owner and documented capture configuration.
2. Authentication events use only approved schemas; no arbitrary fields carry requests or secrets.
3. Every scenario in the matrix has executed under supported configurations.
4. Zero test credential markers appear at any inspected sink, including `stderr` and fallback outputs.
5. Expected investigative events still appear and correlate via non-secret IDs.
6. When filters or exporters fail, zero raw data records are emitted.
7. Test reports and alerts contain no detected secret values.

"Zero findings" reflects outcomes within the tested scope and timeframe, not a mathematical proof that no future input can ever leak. Stronger assurance combines schema design, capture reduction, layered configuration, and error-path testing.

If using coverage percentages, the denominator must be a concrete inventory. "100% safe logs" means little without knowing whether you count components, event types, or scenarios. A more useful metric is "12/12 in-scope capture points configured and tested in production-equivalent settings." This number is purely an example, not a minimum threshold for every system.

Empty scan results can also occur because tests never hit the target branch, logs were not flushed, sampling dropped records, or collectors missed events. Test harnesses must confirm corresponding safe control events reached expected sinks, distinguishing no-leak from no-observation.

For delayed logs, specify wait windows and test-completion conditions. For sampled layers, configure test runs to guarantee the test path is observed or gather equivalent substitute evidence. Never infer a token stayed out of logs simply because sampling dropped the record.

## 11. Handling credentials discovered in logs

Finding a secret in logs must trigger an incident workflow matching the likelihood that the credential was accessed. Fixing the log statement only curbs partial future emissions; it does not make already-logged credentials safe.

The workflow should include:

1. Stop the leaking capture branch and restrict read access to affected data.
2. Identify credential type, permission scope, exposure window, receiving sinks, and likely copies.
3. Revoke or rotate the credential per system capabilities while updating affected dependencies.
4. Assess signs of anomalous usage during the exposure window using safe metadata.
5. Preserve needed evidence in restricted storage per incident workflow, then manage data and copies under agreed policy.
6. Add controls and leak-path regression tests without using real secrets.

Never paste secrets into tickets to prove an incident. Use record IDs, time windows, source names, and credential types. When raw evidence access is needed, use separately authorized channels.

Log deletion must coordinate with evidence-preservation and system-retention duties; never wipe an entire audit trail merely because one entry holds a secret. At the same time, do not wait until all copies are purged before handling the compromised credential. Where possible, early revocation or rotation disables continued abuse of the value.

## 12. Misleading specification phrasings

| Insufficient phrasing | Why hard to accept | How to clarify |
|---|---|---|
| "Do not log passwords" | Misses tokens, API keys, cookies, recovery codes | List credential groups and secret material by privilege capability |
| "Logger auto-masks data" | Unclear whether at source or final UI | Specify stripping points prior to queues and all observability sinks |
| "Production logs have no secrets" | Debug or staging may use real credentials | Cover all supported environments and configurations |
| "Regex detects tokens" | Misses arbitrary structures and formats | Reduce capture, use allowlist schemas, supplemental filters, and testing |
| "JSON logs are used" | JSON can still carry raw credentials | Constrain fields and value sources per field |
| "Logs are encrypted" | Authorized readers or services can still extract credentials | Exclude credentials; protect log access as a separate requirement |
| "Disable all auth logs" | Destroys detection and investigation capability | Log operation type, outcome, reason code, and non-secret IDs |
| "Scan found no tokens so PASS" | May have missed branches or delayed logs | Confirm control events arrived and verify sink coverage |

A sound specification clarifies both prohibited data and required data. It aligns development, platform, and operations on the exact same outcome without assuming everyone shares the same mental model of the word "log."

## 13. Applied exercise

A login API does not log passwords in its controller. Upon auth failure, the HTTP client embeds the response body from the identity provider into an exception; an observability agent captures exceptions automatically. The gateway logs full URIs, while support staff can download application logs yet lack access to the secrets store.

Perform the following steps on this scenario's design:

1. Map the points where credentials or credential-bearing payloads can copy into observability channels.
2. Write one requirement for source-side data exclusion and one for the observability agent.
3. Select safe fields to retain for investigating a failed authentication attempt.
4. Design a test where the identity provider returns a message containing a synthetic secret.
5. State PASS criteria, control data, and sinks to check beyond application logs.
6. Describe how to report a finding without copying secret values into tickets.

Results must pinpoint concrete control boundaries. Answering "add a regex at the collector" fails to address gateway logs, exception events, and copies emitted upstream of the collector.

## 14. References and further direction

OWASP recommends excluding or sanitizing sensitive data such as passwords, access tokens, and private keys before logging, while protecting collected log data. This serves as reference grounding for data classification; schemas, scope, and requirement IDs in this lesson are separate illustrative designs. See [OWASP Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

When applying to a real system, bind requirements to the capture-point inventory, event contract, runtime configurations, and test matrix. Evidence must simultaneously demonstrate two things: credentials do not become observability data, and the system retains the information needed to detect, investigate, and recover from authentication issues.
