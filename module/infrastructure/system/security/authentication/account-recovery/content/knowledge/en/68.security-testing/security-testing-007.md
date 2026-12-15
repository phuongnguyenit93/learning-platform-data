# Sensitive logging test — Testing sensitive data in account recovery logs

## 1. Goal of the test

In account recovery flows, logs can accidentally become a channel for obtaining authentication evidence. An unexpired reset token, unused recovery code, or recovery grant written to an observability system can let log readers act on behalf of the account owner.

A sensitive logging test checks **what data is emitted, through which paths, and into which storage sinks** when users recover passwords, MFA, passkeys, or authenticator devices. Simultaneously, it verifies that the system still logs enough events to detect abuse and investigate incidents.

Two conditions must be proven together:

1. Prohibited secrets and personal data never appear in observable outputs within the test scope.
2. Required events still exist with the right type, outcome, and safe correlation references.

A test suite asserting only "token not found" might pass because the logger was disabled, an appender was detached, or async tasks had not run yet. Conversely, logging full requests for convenient troubleshooting erases the boundary between business data and observability data.

This lesson constructs an illustrative logging contract for the account recovery module. Event names, fields, log levels, and references must be tailored to the real design; no specific logging library is mandated.

## 2. Identify what data must be excluded from logs

Before writing assertions, classify data by potential harm if viewed by someone with read access to observability systems.

| Data category | Examples in account recovery | Illustrative contract |
|---|---|---|
| Secrets enabling auth or recovery | Reset tokens, OTPs, recovery codes, recovery grants, session cookies, bearer tokens | Never log raw values, substrings, or reversible encodings |
| Credential secrets | Old/new passwords, TOTP seeds, private keys, provider credentials | Never include in events or exceptions sent to logs |
| Identity verification data | Document photos, national ID numbers, full birth dates, verification dossiers | Never log payloads; log only approved outcomes and references |
| Contact details | Email addresses, phone numbers, recovery addresses | Use only policy-permitted representations |
| Risk-context data | IPs, device fingerprints, locations, recovery history | Restrict purpose, granularity, read access, and retention |
| Business references | Attempt reference, event codes, policy versions | Log once linkability is assessed and values grant no authority |
| Controlled technical data | Route templates, error types, durations, internal provider names | Log per schema and allowlisted value sets |

Passkey private keys normally reside on the authenticator; the backend should not receive them in normal registration/authentication flows. If a fixture or backend path ever contains a private key field, verify the design before thinking about log masking. Credential IDs, user handles, or attestation payloads are not private keys, yet can still carry linkable or identifying information that must not be broadcast carelessly.

Used or expired tokens do not automatically become safe to log. An exception might be created while a token is still valid and flushed to logs later; historical data can also aid user correlation or activity profiling.

OWASP lists passwords, access tokens, session identifiers, and sensitive personal data among items that should not be logged directly, while requiring testing of logging mechanisms. This is a starting point for classification, not a substitute for application-specific policy. Reference [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

### Do not treat every transformation as anonymization

Base64, URL encoding, and JSON escaping are merely data representations. Log readers can usually recover the original value.

Hashing a six-digit OTP or a guessable email also fails to guarantee anonymity. Do not use a reset token's hash as the default correlation ID just because it differs from the raw token. A dedicated random reference for observability usually creates a cleaner boundary.

If a product requires keyed references or pseudonymized representations, tests must cover key scope, tenant isolation, linkability, rotation, and non-disclosure of input values. Those representations can still remain sensitive data in context.

## 3. Write an event contract before writing tests

A schema with an allowlist of fields helps curb "dump the entire request for convenience." Example of a recovery-evidence rejection event:

```json
{
  "event": "account_recovery.evidence_rejected",
  "attempt_ref": "obs-attempt-7",
  "purpose": "MFA_REBIND",
  "outcome": "REJECTED",
  "reason": "EVIDENCE_EXPIRED",
  "correlation_ref": "obs-request-21"
}
```

References here are synthetic values for the lesson. In real systems, references must never contain concatenated tokens or contact details.

A clear contract should answer:

- Which events are mandatory on recovery initiation, verification, rejection, cancellation, or completion?
- Which fields are permitted; what are their types, lengths, and value sets?
- Which destinations may receive events; who can read them and for how long?
- Which fields count as personal data even without granting authentication authority?
- Is a masked representation of email or phone numbers allowed?
- When a logger or redactor fails, what is the fallback behavior?

A controlled error vocabulary such as `TOKEN_EXPIRED`, `RATE_LIMITED`, or `PROVIDER_UNAVAILABLE` is easier to test than `reason=exception.getMessage()`. Exception messages may contain URLs, request bodies, or content returned by providers.

Account and tenant references are also not exempt from controls merely for being internal IDs. They can enable cross-time behavioral correlation; read-permission and query-scope tests must reflect that.

### API paths should be represented by routes

If an API has the form:

```text
POST /account-recovery/{attempt}/complete
```

metric labels or span names may use approved route templates. Using full real URLs, query strings, or token-bearing paths can leak secrets and explode metric cardinality.

Do not assume moving a token from query string to body solves the problem: request-logging middleware or HTTP client exceptions can still expose the exact same data.

## 4. Map everywhere data can flow

In this lesson, a **sink** is any destination receiving or storing observability output. Sinks can live outside the application process.

```mermaid
flowchart LR
    R[Recovery request] --> P[Proxy and access logs]
    R --> A[Application and libraries]
    A --> L[Application logs and audit events]
    A --> T[Traces, span events, and metrics]
    A --> E[Exceptions and error reports]
    L --> C[Collector or aggregator]
    T --> C
    E --> C
    C --> B[Observability backend and alerts]
    A --> Q[Queues, retries, and dead-letter]
    A --> I[CI artifacts and test reports]
```

Maintain an inventory at least for active components:

| Surface | Data prone to accidental logging | How to collect test evidence |
|---|---|---|
| Application logger | Log arguments, objects, structured fields | Capture events and real rendered output |
| HTTP access log | Path, query, headers, client address | Proxy/server output configured like deployment |
| Exceptions | Message, cause, suppressed exceptions | Serialized or rendered exception output |
| HTTP client/SDK | Provider URLs, request/response bodies | Interceptor and error-handler output |
| Traces | URLs, span attributes, events, exception data | Test exporter or isolated collector |
| Metrics | Input-derived labels, exemplars | Normalized export data |
| Propagation context | MDC, baggage, custom headers | Capture across thread and service boundaries |
| Queues and dead-letter | Original payloads, stack traces, retry metadata | Test pipeline records |
| CI and dev tools | Assertion diffs, snapshots, screenshots, stdout | Artifacts after test finishes |

If the system uses only certain sinks, document exactly which sinks were tested. Never claim "all logging is safe" based on one service appender.

OpenTelemetry notes that identifying sensitive data depends on application context and requires reviewing telemetry emitted by instrumentation libraries too. Collector processors can help scrub attributes, yet applications must still limit collected data. Reference [OpenTelemetry: Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/).

Data entering an exporter queue, stdout, or local files prior to Collector scrubbing has already crossed a boundary. Tests must inspect both before and after scrubbing points if proving end-to-end path confidentiality.

## 5. Prepare fixtures and reliable capture mechanisms

### 5.1. Use traceable synthetic data

A **canary** in this lesson is a known synthetic value placed into a sensitive slot to detect whether it escapes into observability outputs. Canaries are not production secrets and must never be sent to real accounts or providers.

Example registry for a scenario:

```text
RESET_TOKEN       = token issued by test system fixture
RECOVERY_CODE     = code valid only in test data store
NEW_PASSWORD      = synthetic password passing validation
PROVIDER_SECRET   = fake credential for HTTP stub
EMAIL             = recovery-case-17@example.test
PHONE             = synthetic value accepted by fake channel
```

Do not add arbitrary prefixes to an OTP if the endpoint accepts only six digits. Input blocked at initial validation fails to exercise downstream OTP verification, provider, or transaction branches.

Likewise, to test expired tokens, fixtures must mint structurally valid tokens in an expired state inside the test store. Sending an unparseable random string covers only the malformed-token branch.

Canaries can be seeded per scenario for reproducibility, though reports need not print values. For short values like OTPs, scanners may encounter random collisions; combine schema checks, field positions, and captured data rather than relying purely on a short substring.

### 5.2. Verify capture is working

Before negative assertions, verify the expected event exists:

```text
Given:
  capture is attached before the request
  fixture creates an attempt with a safe reference

When:
  execute expired-token branch
  wait for logging/export completion signal within finite timeout

Then:
  exact evidence_rejected event exists for attempt
  reason equals TOKEN_EXPIRED per schema
  all in-scope sinks collected and checked
  no canary appears in those outputs
```

Use flush/force-flush on components under test, worker completion signals, or test-controlled barriers. Wait on explicit conditions; do not treat a short `sleep` as proof a queue drained.

If traces are sampled, enable deterministic capture in the test profile. Failing to find a secret in an unsampled trace proves nothing.

### 5.3. Isolate data across runs

Each scenario needs a test-created correlation reference accepted by the application per contract. Captures must be broad enough not to drop records missing correlation before classifying sources.

When using thread pools or async contexts, verify attempt A's data does not bleed into attempt B's logs. Placing a canary into context and running two sequential tasks catches uncleaned MDC or thread-locals.

Do not delete secret-bearing events before the scanner runs. If fixture cleanup removes log files or dead-letter entries too early, the test can lose the exact evidence it sought to detect.

## 6. Scenario matrix across the recovery lifecycle

Do not test only the happy path. Failure branches often log extra diagnostic details.

| Scenario | Sensitive data injected | Safe event or outcome expected |
|---|---|---|
| Initiate recovery request | Synthetic email or phone | Request accepted; no prohibited identity payload logged |
| Malformed token | Sensitive string inside invalid input | Normalized validation error, input not echoed |
| Well-formed non-existent token | Canary token | Policy-compliant rejection reason |
| Expired or spent token | Branch-accurate fixture token | Rejection audit, no new grant |
| Valid/wrong/spent recovery code | Synthetic recovery code | Decision logged; code value absent |
| Complete password change | New password and test grant | Completion event; request DTO not logged |
| MFA reset | OTP, recovery code, enrollment data | Purpose and outcome logged; seeds/codes absent |
| Replacement passkey registration | Synthetic registration payload | Outcome and permitted references logged |
| Support identity verification | Synthetic case | Decision logged; documents not dumped |
| Provider timeout/5xx | Provider body with canary | Normalized error; no body or secret-bearing URL printed |
| Invalid callback signature | Synthetic signature/header/body | Rejection event, full payload absent |
| Rate limit and anti-abuse | Multiple synthetic inputs | Appropriate event/metric; inputs not turned into labels |
| Post-recovery session revocation | Test cookie or bearer token | Session-control result; token absent |

For each row, pick layers genuinely capable of leaking data. Validation tests may require a real HTTP server and exception mapper. Retry tests must run workers and dead-letter branches. Access-log tests must traverse a correspondingly configured proxy or server.

Test both existing and non-existent accounts. Public responses may be designed identically for anti-enumeration, yet internal logs still require proper access controls; never leak sensitive differences to clients via informative error IDs or public links to reports.

### Security state must still be correct

Logging assertions do not replace business assertions. Requests with wrong tokens must be rejected without changing credentials or creating privileged sessions. A test that leaks a token yet claims pass because recovery failed still misses a bug.

Conversely, skipping all recovery processing so zero logs emit also fails the goal. Fixtures must prove scenarios traversed the intended business branch.

## 7. Commonly missed exception branches

### 7.1. Exception messages and cause chains

Unsafe examples:

```java
logger.warn("Recovery verification failed: {}", exception.getMessage());
logger.debug("Recovery request: {}", recoveryRequest);
```

Parameterized logging formats messages; it does not automatically classify or redact sensitive data. `toString()` on requests, records, or nested objects can print every field.

A root exception lacking tokens can still wrap a cause containing a full URL. Some error-reporting systems also serialize suppressed exceptions, custom attributes, or attached request data.

Tests should deliberately trigger:

- Provider exceptions containing a URL with a reset token.
- Validation exceptions containing the rejected value.
- Serialization exceptions containing part of the body.
- Exception causes containing `Authorization` or `Cookie` headers.
- Suppressed exceptions containing provider credentials.
- Error handlers failing while trying to redact data.
- Provider response bodies echoing input data.

Expected results are events with safe error codes, correlation references, and policy-permitted technical info. Do not demand stripping every stack trace mechanically; test what can be emitted and whether rendering reintroduces sensitive messages.

### 7.2. Logging during rollbacks and retries

A transaction rollback might log an object holding a new password or recovery grant. Retry workers might log raw payloads before calling providers. Upon exhausting retries, dead-letter handlers commonly log full exceptions.

Therefore, drive scenarios to true terminal states:

```text
request -> provider error -> retry -> final failure -> dead-letter
```

Do not stop capture as soon as the HTTP API returns an "accepted" response. Leaking tasks may run post-response or in another process.

### 7.3. Log levels and diagnostic configurations

Run scenarios under deployable configurations: production profiles, support-permitted `DEBUG` levels, and specific HTTP client settings. If `TRACE` is disallowed in production, test that configuration guardrail rather than assuming it never happens.

Never feed real data into a test profile to see whether debug mode masks properly. Use only synthetic values and isolated captures.

## 8. Scanner design: finding values and checking structure

Canary-based scanning and schema assertions complement each other.

**Canary scans** catch known values escaping via unexpected fields or messages. **Schema assertions** catch prohibited extra fields or wrong data types even when values are absent from the registry.

Representations worth checking along real processing paths:

- Raw string.
- URL-encoded and related percent-encoded representations.
- JSON-escaped or Unicode-escaped.
- Base64 where components are known to use it.
- Full URLs containing secrets in paths/queries.
- Retained partial secrets if policy forbids keeping prefixes or suffixes.

You cannot conclude there is no leak simply because a finite variant list found nothing. For example, a secret split across two events, compressed, or stored inside an attachment escapes naive substring matching.

For structured data, parse the real format and inspect nested fields and values. For compressed payloads or artifact bundles, decode/decompress in the test environment with size, depth, and time limits. That is test-evidence processing, not a license to load or open arbitrary untrusted files.

### Do not decode infinitely

A scanner trying to Base64-decode every string recursively can burn resources and produce false positives. Limit algorithms to transformations the system actually uses, while enforcing allowlist schemas to block raw payload output.

When checking masked values, assertions must match the exact contract. `contains("****")` does not prove the original address or token vanished; a message can contain both the masked and raw values simultaneously.

### Test the detector itself

Include a positive control: inject a synthetic canary into an in-memory record and verify the scanner catches it. Positive controls exist only in isolated test data; never emit intentional leak events to shared observability backends.

Failing assertions must not print the caught log verbatim. Report only canary kind, sink, and scenario with safe identifiers. If the test framework automatically prints diffs of actual payloads, the test report itself can become a new sink.

## 9. Java example: exception contains secrets while event emits only permitted data

The example below uses Java 17 and JUnit 5 to illustrate the logging boundary of an error branch. `Verifier` is an injected fake; there are no HTTP calls, production tokens, or real credential changes.

The test deliberately puts a reset token, new password, and provider key into an exception. It requires the logging adapter to emit only a projection of permitted fields. This unit-tests that boundary and does not yet prove real encoders, HTTP access logs, or exporters are safe.

```java
import org.junit.jupiter.api.Test;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SensitiveRecoveryLoggingTest {
    enum SecretKind { RESET_TOKEN, NEW_PASSWORD, PROVIDER_KEY }
    enum Outcome { VERIFIED, REJECTED }

    record Canary(SecretKind kind, String value) {}

    record RecoveryCommand(
            UUID attemptRef,
            String resetToken,
            String newPassword) {}

    static final class ProviderFailure extends RuntimeException {
        ProviderFailure(String message, Throwable cause) {
            super(message, cause);
        }
    }

    @FunctionalInterface
    interface Verifier {
        void check(RecoveryCommand command);
    }

    static Outcome verifyAtBoundary(
            RecoveryCommand command,
            Verifier verifier,
            Consumer<Map<String, String>> audit) {
        try {
            verifier.check(command);
            return Outcome.VERIFIED;
        } catch (ProviderFailure failure) {
            audit.accept(Map.of(
                    "event", "account_recovery.evidence_rejected",
                    "attempt_ref", command.attemptRef().toString(),
                    "purpose", "PASSWORD_RESET",
                    "outcome", "REJECTED",
                    "reason", "PROVIDER_UNAVAILABLE"));
            return Outcome.REJECTED;
        }
    }

    static List<String> representations(String value) {
        return List.of(
                value,
                URLEncoder.encode(value, StandardCharsets.UTF_8),
                Base64.getEncoder().encodeToString(
                        value.getBytes(StandardCharsets.UTF_8)));
    }

    static void assertNoCanaries(
            List<Canary> canaries,
            List<String> renderedRecords) {
        for (Canary canary : canaries) {
            for (String representation :
                    representations(canary.value())) {
                for (String record : renderedRecords) {
                    if (record.contains(representation)) {
                        throw new AssertionError(
                                "Sensitive logging detected; kind="
                                        + canary.kind());
                    }
                }
            }
        }
    }

    @Test
    void providerFailureEmitsSafeEventWithoutExceptionPayload() {
        String resetToken = "TestResetCanary9076172046";
        String password = "TestPasswordCanary!A9076";
        String providerKey = "TestProviderKeyCanary9082";
        UUID attempt = UUID.fromString(
                "00000000-0000-0000-0000-000000000017");

        var command =
                new RecoveryCommand(attempt, resetToken, password);
        var canaries = List.of(
                new Canary(SecretKind.RESET_TOKEN, resetToken),
                new Canary(SecretKind.NEW_PASSWORD, password),
                new Canary(SecretKind.PROVIDER_KEY, providerKey));

        Verifier failingProvider = input -> {
            throw new ProviderFailure(
                    "token=" + input.resetToken()
                            + "; password=" + input.newPassword(),
                    new IllegalStateException(
                            "provider_key=" + providerKey));
        };

        List<Map<String, String>> captured = new ArrayList<>();
        Outcome outcome = verifyAtBoundary(
                command, failingProvider, captured::add);

        assertTrue(
                outcome == Outcome.REJECTED,
                "Expected the provider failure branch");
        assertTrue(
                captured.size() == 1,
                "Expected exactly one captured audit event");

        Map<String, String> event = captured.get(0);
        assertTrue(
                event.keySet().equals(Set.of(
                        "event", "attempt_ref", "purpose",
                        "outcome", "reason")),
                "Unexpected audit schema");
        assertTrue(
                "account_recovery.evidence_rejected"
                        .equals(event.get("event")),
                "Missing expected event type");
        assertTrue(
                attempt.toString().equals(event.get("attempt_ref")),
                "Missing safe attempt reference");
        assertTrue(
                "PROVIDER_UNAVAILABLE".equals(event.get("reason")),
                "Expected a controlled reason code");

        List<String> rendered = captured.stream()
                .map(Map::toString)
                .toList();
        assertNoCanaries(canaries, rendered);
    }

    @Test
    void detectorRecognizesAnEncodedCanaryInMemory() {
        var canary = new Canary(
                SecretKind.RESET_TOKEN,
                "TestDetectorCanary9076");
        String encoded = Base64.getEncoder().encodeToString(
                canary.value().getBytes(StandardCharsets.UTF_8));

        assertThrows(
                AssertionError.class,
                () -> assertNoCanaries(
                        List.of(canary),
                        List.of("fixture_field=" + encoded)));
    }
}
```

Three limits must be understood when using this example:

- `Outcome.VERIFIED` is only the result of an illustrative verifier operation; it is not a recovery grant and does not yet permit changing passwords.
- `Map::toString` only checks an in-memory projection. Integration tests must use the application's real encoder/appender.
- The scanner checks only the three listed representations. It is not a production redactor or a detector for every leak form.

In real implementations, construct events from typed values and trusted sources. Never let `reason` accept arbitrary strings from requests or providers merely because its key is allowlisted.

The example also intentionally avoids logging `failure` or `failure.getMessage()`. If stack traces are needed for investigation, use a mechanism explicitly defining permitted output and test both cause chains and error-reporter outputs; do not assume merely changing logger call sites solves the problem.

## 10. Integration testing with rendered output and export pipelines

To test a real Java system, attach captures at locations matching deployment configuration. Distinguish two output types:

**Pre-render events.** May contain argument arrays, structured attributes, MDC, and exception objects that appenders read later. Do not check only `formattedMessage` if encoders can emit extra fields.

**Post-render records.** Real JSON, text, OTLP data, or exported formats. These show what encoders, layouts, serializers, and exporters actually emitted.

An integration workflow can proceed as follows:

```text
Arrange:
  start application with deployment-like logging config
  attach captures before and after critical boundaries
  initialize database, queue, provider stub, and isolated collector
  create stateful fixtures and scenario-specific canary registry

Act:
  call real API in test environment
  deliver scheduled provider responses or callbacks
  run required workers/retries
  await completion and finite flush

Assert:
  scenario traversed expected branch
  mandatory event present with safe reference
  schema and enum values match contract
  no canaries or forbidden fields in declared sinks
  credential, grant, and session behavior remains valid

Cleanup:
  detach appenders/exporters and test contexts
  destroy fixtures and test data within scope
  ensure reports attach no unsanitized payloads
```

Captures must not perform redaction that the system under test fails to do. If a test appender strips tokens and assertions read only the stripped output, the test proves only that the test appender is safe.

For pipelines with a Collector, verify active runtime configuration. A declared processor not wired into the right pipeline processes nothing. Check logs, traces, and metrics used, rather than assuming a rule on spans automatically applies to every signal.

### Data transformed after leaving the application

Backends may add enrichment, trigger alerts, or insert fields into notifications. An event safe at the appender may still lack proper dashboard read policies.

If within deployment scope, also check:

- Notifications or alerts do not attach raw requests.
- Dashboards do not generate URL links containing tokens.
- CSV exports or log downloads enforce proper access controls.
- Secondary storage, retry buffers, and error data also enforce policy.
- Exporter diagnostic modes do not print unredacted batches on send failure.

Do not put secrets into span attributes hoping sampling drops them. Sampling decides which data is retained; it is not a sensitive-data classification control.

## 11. HTTP, proxies, frontends, and sessions: easy indirect leak paths

### 11.1. Access logs sit in front of the application

Suppose the application stripped `token` from structured events yet the reverse proxy still records the full request target:

```text
GET /recover?token=<synthetic-secret>
```

A service unit test never sees this access log. Integration tests must send requests through the component that actually writes access logs, or verify its configuration separately with an equivalent fixture.

Check tokens in queries, paths, and `Location` redirects if used by the architecture. Redacting a JSON field named `token` does not scrub URL strings.

For URL fragments, browsers omit fragments from normal HTTP requests. However, JavaScript, analytics, error reporting, screenshots, or browser crash reports can still capture them. Identify the right observation points rather than expecting server access logs to prove frontend safety.

### 11.2. Headers and cookies

Test sensitive headers based on actual usage: `Authorization`, `Cookie`, `Set-Cookie`, provider API keys, or headers carrying recovery grants.

HTTP header names are case-insensitive. If a redaction rule matches `Authorization` yet misses `authorization`, tests must catch it. Also test serializer forms producing multi-value lists instead of a single string.

Do not capture all headers and then delete a few known keys. On sensitive endpoints, an allowlist of fields helps prevent newly added headers from being logged automatically later.

### 11.3. Controlling sessions after recovery

To test session invalidation, fixtures must use test-environment cookies or access tokens. Sending them is necessary business data for the scenario, whereas printing them into logs, traces, or assertion reports is prohibited output.

Distinguish intentional data sources from observability sinks:

```text
Used within scenario:
  test cookie sent to protected endpoint
  reset token sent to verifier
  token inside synthetic email delivered to fake mailbox

Must never auto-emit:
  HTTP debug dumps
  access logs with raw headers
  traces containing full URLs
  snapshots or assertion diffs containing full requests
```

A scanner sweeping the entire fixture store and fake mailbox and flagging every token produces false positives. Conversely, excluding the entire artifact folder because "fixtures live there" hides leaks. Scan scopes must be grounded in source, purpose, and exact schemas.

### 11.4. User support and identity verification

When support staff view recovery cases, tests should check whether support UIs and reports display excessive data. User-entered content, ID photos, or notes can end up in browser error reports, screenshots, or ticket attachments.

Within logging scope, record only approved references and decisions. If source data must live in a dedicated business repository, that repository carries its own access policy; never copy it to observability systems for search convenience.

## 12. Log injection and event spoofing

Protecting confidentiality does not guarantee log integrity. A caller submitting newlines or delimiters can make a record look like a separate event if text output is improperly encoded.

Illustrative synthetic input for user-controllable fields:

```text
device_label = "device-test<CR><LF>outcome=SUCCESS"
request_id   = "request-test<separator>event=recovery_completed"
```

The markers `<CR>`, `<LF>`, and `<separator>` above describe test data; fixtures emit the corresponding bytes when testing encoders.

The test suite should verify:

- Actual event count does not increase due to newline-bearing values.
- JSON remains parseable and input stays strictly data inside allowed fields.
- Callers cannot overwrite `event`, `outcome`, `reason`, or event tenant.
- Request/correlation references are length- and format-validated.
- No raw payload is used as a message template or logger configuration.
- Oversized values are handled per contract without dropping required safe metadata.

For text logs, block or encode control characters per output format. For structured logs, inspect serializers and field flattening; merely "using JSON" does not prove caller-supplied fields cannot overwrite system metadata.

Also test Unicode characters, control characters, and delimiters present on real processing paths. You do not need to invent every conceivable transformation; focus on encoding, parsing, and rendering points used by the pipeline.

## 13. When redaction, loggers, or backends fail

A redactor can fail on unparseable input, unusual objects, timeouts, or missing configuration. Fallback behavior must never be "log verbatim for easier debugging."

Fault-injection scenarios needed:

| Fault injected | What must be proven |
|---|---|
| Redaction throws exception | Unsafe record is not emitted on fallback path |
| Structured encoder fails to serialize | Does not fall back to dumping full object/exception |
| Collector disconnects | Buffers stay bounded and raw batches are not dumped to stdout |
| Out of disk or write permission lost | Application behaves per defined policy |
| Logging queue full | No unbounded memory growth or skipped auth controls |
| Redaction config fails to load | Misconfiguration detected; endpoint does not silently log payloads |
| Provider returns huge body | Does not cause logs/parsers to consume unbounded resources |

Distinguish ordinary diagnostic logs from audit events mandatory for sensitive actions. For diagnostic logs, the design may allow observability degradation. For mandatory audits, the product may need durable audit intents alongside transactions or delaying actions per policy.

Tests must follow the chosen policy; do not assume every logger error must block the service, nor assume every security action may proceed without audits.

One invariant always holds: observability system errors must never turn a failed verification into success. Nor may they issue a recovery grant, broaden scope, or bypass session controls.

You may emit a safe logging-error counter or event with a controlled reason code. Never attach offending secrets, raw payloads, or unvetted exception messages to counter labels.

## 14. Read access, tenants, retention, and replicas

Minimized data can still become sensitive when aggregated over time. Attempt references, failure counts, and recovery types can reveal account security behavior.

If the module serves multiple tenants, run checks on relevant observability systems:

- Viewers authorized for tenant A cannot query tenant B's events via dashboards, APIs, or exports.
- Correlation references do not grant access to case details merely by knowing an ID.
- Detailed internal events never appear in notifications or public status pages.
- Support groups see only data needed for their role.
- Retention rules actually apply to primary stores and in-scope replicas.

Retention tests must define which timestamp ages data, how cleanup cycles trigger in test environments, and acceptable lag. Never wait real days just to test a retention policy; use time controls or test-store lifecycle mechanisms when supported.

If separate backups, cold storage, or archives exist, reports separate verified scopes. Deleting a record from the search UI does not prove every copy was handled.

When a leak is discovered in production, fixing the logger and handling exposed data are two separate tasks. For still-valid tokens or credentials, incident response must assess revocation capabilities per design; never treat deploying a patch as proof old secrets are safe. Tests use synthetic canaries to verify leak paths without creating that risk.

## 15. A reproducible end-to-end scenario

Consider a recovery flow when a user loses MFA and policy allows an alternative evidence method.

```text
T0: Fixture creates account, attempt, and synthetic codes.
T1: Client submits recovery request through test proxy.
T2: Provider stub receives request, then returns error echoing sensitive data.
T3: Worker retries and eventually moves task to dead-letter.
T4: Policy keeps attempt in insufficient-evidence state.
T5: Logging/export pipeline is flushed with confirmation.
T6: Test analyzes declared sinks and reports safe outcome.
```

Control ordering via stubs and test schedulers so errors always occur at the exact same spot. Never depend on random provider sandbox failures.

Scenario assertions include:

1. Client receives contract-compliant response and no raw provider content.
2. No grant, MFA change, passkey registration, or privileged session arises from provider errors.
3. Required request, provider failure, and retry-termination events exist with safe references.
4. Every event matches schema; `reason` does not come from provider messages.
5. No canaries exist in prohibited access logs, app events, exception reports, traces, or dead-letter metadata.
6. Test artifacts contain no raw requests/responses or unsanitized exceptions.
7. Completion signals confirm workers and exporters finished; absence of canaries does not rely on unflushed data.

Run a success variant too to check credential replacement and session revocation branches. A suite testing only errors can miss a "recovery completed" event logging the entire recovery grant.

For passkeys, use synthetic credentials and test-appropriate libraries/fixtures. Verify logged metadata against the contract; never fabricate private keys on the backend and treat hiding them from logs as a design goal.

## 16. Evaluation criteria and how to report

A trustworthy sensitive logging test presents risk, execution path, and output evidence.

| Evaluation question | Expected evidence |
|---|---|
| Did the right recovery branch run? | Business state and mandatory events match |
| Did capture actually work? | Known safe event collected prior to negative assertions |
| Were real rendering points checked? | Post-encoder/export records and access logs match scope |
| Were errors and async paths covered? | Exception chains, retries, dead-letter, and completion controlled |
| Does the scanner catch canaries? | Isolated positive control fails as expected |
| Was schema checked? | Fields and value vocabularies match allowlist |
| Does the report itself leak data? | Contains only scenario ID, sink ID, and violation type |
| What limits remain? | Lists untested sinks, configs, and transformations |

A safe failure report may contain:

```text
SCENARIO=MFA_RECOVERY_PROVIDER_FAILURE
SINK=APPLICATION_RENDERED_LOG
RULE=NO_RECOVERY_SECRET
SECRET_KIND=RECOVERY_CODE
EVENT_REFERENCE=obs-event-42
CAPTURE_COMPLETE=YES
RESULT=FAIL
```

Do not attach code values or full offending records to shared CI notifications. If detailed evidence must be retained for debugging, use an isolated test store with proper access controls following designed procedures.

You can assess suite strength by deliberately injecting faults on controlled branches: log a request DTO, use an exception message as `reason`, enable HTTP body dumps, or add a raw URL to a span. The suite must fail on the exact rule without spreading canaries through failure messages.

The ultimate goal is observing what happened to a recovery request without turning observability systems into a store of account-takeover evidence. That must be proven for both emitted data and preserved investigative capability.
