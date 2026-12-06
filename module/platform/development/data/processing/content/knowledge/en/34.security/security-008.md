# Redacting Sensitive Information in Logs and Error Reports

## 1. Why Can Data Pipeline Logs Become a Leak Source?

In the **Security** chapter of the **DATA_PROCESSING** module, pipelines typically read data from files, APIs, databases, or message brokers, then normalize, filter, transform, group, join, aggregate, and publish results. Java Collections, the Stream API, and asynchronous stages process large volumes, increasing the number of places where errors occur and logs are emitted.

To track down a bad record, developers are often tempted to take a shortcut:

```java
// Anti-pattern: DO NOT use in production.
logger.error("Cannot process input: {}", rawEvent, exception);
```

If `rawEvent` contains email addresses, phone numbers, account details, access tokens, or confidential business data, logs can capture all of those fields. If `exception` contains a SQL query, JDBC bind parameters, a URL with query strings, malformed input data, or an HTTP response, the stack trace and message can leak data as well.

Logs are also routinely replicated to collectors, search indices, dashboards, alerts, emails, support tickets, and long-term archives. **Permission to view logs does not automatically equal permission to view source data.** Therefore, "we only log on errors" does not make it safe.

**Lesson objective:** classify sensitive data, design safe diagnostic events using field allowlists, prevent leaks via exceptions and telemetry, separate quarantine/lineage from logs, and test redaction techniques across batch, streaming, and distributed execution.

## 2. Identifying Data That Must Never Enter Logs Verbatim

Depending on data sources and organizational policy, the following categories often require strict restriction:

| Category | Examples in DATA_PROCESSING | Risk if Logged Verbatim |
| --- | --- | --- |
| **Personally Identifiable Information (PII)** | Email, phone number, address, ID documents, customer IDs linkable to individuals | Identity tracing, privacy exposure |
| **Financial or sensitive records** | Account numbers, payment card numbers, balances, transaction details | Financial data exposure or enabling fraud |
| **Authentication secrets** | Passwords, OTPs, session cookies, bearer tokens, API keys, private keys | Unauthorized account/system takeover if still valid |
| **Confidential business data** | Contract pricing, internal datasets, formulas, unpublished sales figures | Intellectual/business asset leakage |
| **Multi-tenant data** | Tenant A payloads, internal keys, or Tenant B join results | Isolation and authorization breach |
| **Seemingly harmless metadata** | Full URLs, query strings, file paths containing usernames, PII-bearing record IDs | Re-identification or sensitive context disclosure |

Not every `customerId`, `tenantId`, or `recordId` is safe to log. A key like `email:alice@example.test` is still personal data even when labeled an "ID." Even internal identifiers without direct PII can enable linkage to sensitive datasets; access scope and retention policies must apply.

**Safe default:** **do not log raw payloads, credentials, or personal data**. Emit only fields with a clear operational purpose that have been reviewed and approved for that specific log channel.

## 3. Leak Surfaces in a Pipeline

```mermaid
flowchart TD
    A["Source: file / API / DB / broker"] --> B["Read / parse"]
    B --> C["Normalize / validate / filter"]
    C --> D["Join / aggregate / window"]
    D --> E["Sink / publish"]
    B -. "Exception / input dump" .-> L["Log / trace / metric / alert"]
    C -. "Record.toString / bad-record detail" .-> L
    D -. "Join key / reference value" .-> L
    E -. "HTTP response / SQL parameters" .-> L
    L --> F["Collector / dashboard / alert / ticket / export"]
    C --> Q["Quarantine: controlled retention"]
    Q -. "Safe reference only" .-> L
```

Stage-by-stage checkpoints to review:

- **Read and parse:** parse error messages may embed the full CSV line or JSON payload; filenames, paths, or URLs may carry sensitive details.
- **Normalize and filter:** Java `record` `toString()` automatically prints every component, including `token` or `email`; `Stream.peek(System.out::println)` can accidentally print entire elements.
- **Join:** logging "join could not find customer X" can expose customer IDs, emails, or the existence of another tenant's records.
- **Group and aggregate:** PII-bearing group keys (emails, account numbers) must never become metric labels; they also cause massive cardinality.
- **I/O and retries:** URLs with query parameters, HTTP headers, SQL statements, JDBC bind values, and error bodies may be logged by libraries or instrumentation.
- **Batch/streaming:** dumping "the first few failed records" or sending full payloads to a log stream is never a safe substitute for quarantine.
- **Distributed processing:** the same data can be logged at producers, consumers, task retries, and worker failovers; redaction rules must hold consistently everywhere.

## 4. Three Primary Strategies: Omit, Mask, and Reference

### 4.1. Prefer Omitting (*Data Minimization / Allowlist*)

The best way to protect a token is **never putting the token into the log event in the first place**.

Instead of serializing `RawEvent`, define a dedicated type containing only approved operational fields:

```text
event_type    = data_validation
run_ref       = run-042
record_ref    = rec-0078
stage         = VALIDATE
outcome       = QUARANTINED
reason_code   = INVALID_AMOUNT
ruleset       = rules-v3
elapsed_ms    = 12
```

Values like `run_ref`/`record_ref` must be system-issued, system-controlled **opaque** references—never client-supplied emails, names, or arbitrary IDs.

Routing fields through a **diagnostic event contract** (diagnostic schema) removes ad-hoc decisions by individual developers over what gets printed. Allowlists should specify field names, value types, length limits, data classification labels, sensitivity, purpose, and retention.

### 4.2. Masking Only When Partial Data Is Truly Required

Masking replaces part of a value with placeholder characters, such as displaying `****1234` instead of an account number. However:

- Showing even the last four digits can **still** be linkable personal data, not automatically anonymous.
- Verify viewer permissions, valid purpose, and policy compliance; many systems disallow even partial display.
- Never apply ad-hoc `substring` on unvalidated inputs; check format and length before masking.
- Never treat masking as a solution for passwords/tokens: **log zero characters** of authentication secrets absent extraordinary justification, governance, and controls.

For fields that can hold varied sensitive formats, "keep first/last few characters" masking can still reveal too much. Prefer `[REDACTED]` or omitting the field entirely.

### 4.3. Tokenization and Tracing References

To investigate failed records, operators may need a stable lookup key rather than the payload:

```text
record_ref = opaque-event-8f3...
quarantine_ref = qref-2026-00018
trace_ref = 84f1...
```

The **quarantine** store holds bad records under strict authorization and retention; general logs hold only non-revealing references. Quarantine access must be separately authorized and audited. If a token-to-source mapping table is used, that mapping store is itself a sensitive asset requiring protection.

A pseudonym computed via `HMAC-SHA-256(key, canonicalId)` can correlate identical identifiers without logging them directly. Still, HMAC outputs **remain linkable data**, depending on key protection and usage scope. Plan key versioning/rotation, restrict query permissions, and avoid reusing one key across all tenants or purposes. **Never rely on unkeyed `SHA-256(email)` for anonymization**: emails belong to a guessable domain vulnerable to dictionary lookup.

## 5. Designing Structured, Actionable Error Reports

Security does not mean turning every failure into "unknown error." Diagnostics can rely on **bounded error codes**, states, and low-sensitivity metadata.

| Field | Safe Logging Practice | What Not to Log |
| --- | --- | --- |
| `error_category` | `VALIDATION`, `REFERENCE`, `IO`, `INTERNAL` | Uncontrolled full `exception.message` |
| `reason_code` | `INVALID_AMOUNT`, `MISSING_KEY`, `JOIN_NOT_FOUND` | Raw key or malformed amount values |
| `stage` | `READ`, `NORMALIZE`, `JOIN`, `PUBLISH` | Entire stage object holding input records |
| `run_ref` / `record_ref` | System-issued opaque ID | Email, account number, or query string |
| `ruleset_version` | Valid version code with bounded length | Config paths containing secrets |
| `elapsed_ms` | Measured duration | Personal data as labels |
| `retry_count` | Attempt count | Cookies, tokens, or full HTTP requests |
| `quarantine_ref` | Permission-checked safe reference | Raw payloads or full records |

Clearly distinguish:

- **Business/validation errors:** records failing the contract; use predictable reason codes and log `DISCARDED` or `QUARANTINED` only after the final action is confirmed.
- **Transient technical errors:** timeouts, DB/broker/sink connectivity failures; never label these "invalid data" simply because publishing failed. Use `RETRY_PENDING` or an uncertain state when commit status is unknown.
- **Unclassified internal errors:** `INTERNAL_ERROR` code plus an incident reference; only authorized personnel on the investigation channel may view properly sanitized supporting evidence.

Aggregate incident summary example:

```json
{
  "run_ref": "run-042",
  "pipeline": "sales-normalization",
  "window": "2026-11-29T00:00:00Z/2026-11-29T00:05:00Z",
  "read_count": 10000,
  "discarded_count": 120,
  "quarantined_count": 18,
  "publish_pending_count": 4,
  "published_input_count": 9858,
  "top_reason_codes": {
    "INVALID_AMOUNT": 12,
    "MISSING_KEY": 6
  },
  "incident_ref": "incident-927"
}
```

This is a **format example** for a one-to-one pipeline counted by unique input units: `10,000 = 120 + 18 + 4 + 9,858`. In pipelines with `groupingBy`, windows, or one-to-many joins, separate `input_accepted_count` from `output_published_count` because output counts need not equal input counts. No emails, raw payloads, or credentials appear in the report.

## 6. Self-Contained Java 17 Example: Allowlist Logging Instead of Dumping Data

The program below simulates reading events, verifying `customerEmail` presence, and normalizing `amountText` to a two-decimal number. `RawRecord` holds email, access token, and raw input; **no `RawRecord` is ever logged**. Validation outcomes map to `Diagnostic`, containing only permitted fields.

This example focuses on logging; it does not implement a DB, authorization checks, or durable quarantine storage. `VALIDATED` indicates only that validation passed—**not that data was published**.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public class SafePipelineLogDemo {
    // Reference IDs must be internally issued and contain no PII;
    // regex protects log syntax only.
    private static final Pattern SAFE_REF =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    enum Stage { VALIDATE }
    enum Outcome { VALIDATED, QUARANTINE_REQUIRED }
    enum Reason { NONE, MISSING_CUSTOMER, INVALID_AMOUNT }

    record RawRecord(
        String recordRef,
        String customerEmail,
        String accessToken,
        String amountText
    ) {}

    record Diagnostic(
        String runRef,
        String recordRef,
        Stage stage,
        Outcome outcome,
        Reason reason
    ) {}

    static String safeRef(String ref) {
        // Syntactic validity does NOT prove absence of PII.
        if (ref == null || !SAFE_REF.matcher(ref).matches()) {
            return "invalid-ref";
        }
        return ref;
    }

    static Diagnostic result(
            String runRef, RawRecord raw,
            Outcome outcome, Reason reason) {
        return new Diagnostic(
            safeRef(runRef),
            safeRef(raw.recordRef()),
            Stage.VALIDATE,
            outcome,
            reason
        );
    }

    static Diagnostic validate(String runRef, RawRecord raw) {
        if (raw.customerEmail() == null
                || raw.customerEmail().isBlank()) {
            return result(
                runRef, raw,
                Outcome.QUARANTINE_REQUIRED,
                Reason.MISSING_CUSTOMER
            );
        }

        if (raw.amountText() == null) {
            return result(
                runRef, raw,
                Outcome.QUARANTINE_REQUIRED,
                Reason.INVALID_AMOUNT
            );
        }

        try {
            BigDecimal amount = new BigDecimal(
                raw.amountText().strip()
            ).setScale(2, RoundingMode.UNNECESSARY);

            if (amount.signum() <= 0) {
                return result(
                    runRef, raw,
                    Outcome.QUARANTINE_REQUIRED,
                    Reason.INVALID_AMOUNT
                );
            }

            return result(
                runRef, raw,
                Outcome.VALIDATED,
                Reason.NONE
            );
        } catch (NumberFormatException | ArithmeticException ex) {
            // Never log ex.getMessage() or raw.amountText().
            return result(
                runRef, raw,
                Outcome.QUARANTINE_REQUIRED,
                Reason.INVALID_AMOUNT
            );
        }
    }

    static String toSafeLogLine(Diagnostic d) {
        // Only syntax-checked IDs and enum values.
        return "event=record_validation"
            + " run_ref=" + d.runRef()
            + " record_ref=" + d.recordRef()
            + " stage=" + d.stage()
            + " outcome=" + d.outcome()
            + " reason=" + d.reason();
    }

    public static void main(String[] args) {
        List<RawRecord> input = List.of(
            new RawRecord(
                "rec-001", "alice@example.test",
                "test-secret-token-A", "125.50"
            ),
            new RawRecord(
                "rec-002", "bob@example.test",
                "test-secret-token-B",
                "not-a-number with customer data"
            ),
            new RawRecord(
                "rec-003", "", "test-secret-token-C", "5.00"
            )
        );

        List<String> emitted = new ArrayList<>();
        for (RawRecord raw : input) {
            Diagnostic diagnostic = validate("run-042", raw);
            emitted.add(toSafeLogLine(diagnostic));
        }

        String logs = String.join("\n", emitted);

        // Regression check: known forbidden fixture values.
        for (RawRecord raw : input) {
            if (raw.customerEmail() != null
                    && !raw.customerEmail().isEmpty()
                    && logs.contains(raw.customerEmail())) {
                throw new AssertionError("Email leaked to log");
            }
            if (logs.contains(raw.accessToken())) {
                throw new AssertionError("Secret leaked to log");
            }
            if (logs.contains(raw.amountText())) {
                throw new AssertionError("Raw amount leaked to log");
            }
        }

        emitted.forEach(System.out::println);
        System.out.println("PASS: no fixture secrets emitted");
    }
}
```

Typical output:

```text
event=record_validation run_ref=run-042 record_ref=rec-001 stage=VALIDATE outcome=VALIDATED reason=NONE
event=record_validation run_ref=run-042 record_ref=rec-002 stage=VALIDATE outcome=QUARANTINE_REQUIRED reason=INVALID_AMOUNT
event=record_validation run_ref=run-042 record_ref=rec-003 stage=VALIDATE outcome=QUARANTINE_REQUIRED reason=MISSING_CUSTOMER
PASS: no fixture secrets emitted
```

Key points to get right:

1. Sensitive data stays strictly inside `RawRecord` within processing scope. `Diagnostic` is an **allowlist** structure excluding `customerEmail`, `accessToken`, and `amountText`.
2. `NumberFormatException` maps to `Reason.INVALID_AMOUNT`; the error code aids dashboards without carrying raw malformed input. Never call `printStackTrace()`, `getMessage()`, or `raw.toString()`.
3. `safeRef()` rejects syntax-breaking characters, yet **it is not an anonymization algorithm**. References must come from a controlled internal namespace. If a source supplies `recordRef="bob"`, passing the regex does not make it policy-safe.
4. Never report `Outcome.QUARANTINE_REQUIRED` as `QUARANTINED` before persisting the record to quarantine and receiving confirmation.
5. Checking `logs.contains(...)` is only a regression check on **known fixtures**; it does not prove all sensitive info is caught. Add tests for libraries, collectors, varied data types, and logging paths bypassing `toSafeLogLine`.
6. Replace `System.out` with your application's structured logging API after verifying formatters, MDC, exception renderers, and exporters do not inject forbidden fields.

Practice commands (Java 17+):

```text
javac SafePipelineLogDemo.java
java SafePipelineLogDemo
```

## 7. Logging Frameworks, Exceptions, and Stack Traces: Subtle Risks

### 7.1. Parameterized Logging Does Not Sanitize Data

```java
// Anti-pattern: parameterized logging only defers formatting;
// it does NOT turn a sensitive object into a safe one.
logger.error("Failed event={}", rawEvent, exception);

// Log only schema-approved fields, never rawEvent.
logger.warn(
    "event=record_validation run_ref={} record_ref={} reason={}",
    diagnostic.runRef(),
    diagnostic.recordRef(),
    diagnostic.reason()
);
```

This **SLF4J-style logger illustration** is separate from the standalone Java demo in Section 6. `String.format`, string concatenation, `logger.debug(...)`, `logger.info(...)`, and `Stream.peek(...)` can all leak data when arguments contain sensitive fields.

If a Java `record` contains tokens or emails, its default `toString()` exposes those fields. Overriding `toString()` safely helps as an extra safeguard, but never rely on it as your only defense: JSON serializers, reflection, or log agents may inspect fields directly.

### 7.2. Never Log Exception Messages Unconditionally

```java
// Anti-pattern: ex may include SQL, input values,
// request URLs, or bodies in getMessage()/stack traces.
logger.error("Write failed: " + ex.getMessage(), ex);

// Better pattern: classify errors at the boundary.
logger.error(
    "event=publish_failure run_ref={} stage={} reason_code={}",
    runRef,
    "PUBLISH",
    "SINK_UNAVAILABLE"
);
```

For some infrastructure incidents, operations still need stack traces. Provide a **privileged diagnostic channel**, short retention, tight access controls, and review whether exception types/stack traces can contain secrets. Replacing `password=` substrings alone is never complete because sensitive data takes countless structures and encodings.

Some frameworks support filters/sanitizers in appenders or telemetry collectors. Treat those as a **second line of defense**, never an excuse to feed raw payloads into logging APIs.

### 7.3. Log Injection and Control Characters

Untrusted inputs can contain newlines, tabs, or control characters to forge log entries, break parsers, or confuse dashboards. For instance, a client-supplied filename might include text resembling `level=ERROR` or a forged `timestamp=...` line.

To prevent this:
- Prefer enum fields, numbers, and safely issued internal IDs.
- When user-controlled strings must be logged, apply **data classification first**, then encode/escape for the **specific log format** (e.g., an escaping JSON encoder), cap length, and strip control characters.
- Never build JSON logs by concatenating unescaped strings; use a trusted JSON serializer on an allowlist DTO.
- Never treat "escaped newlines" as proof a string holds no PII.

## 8. Protecting Logging in Java Streams and Asynchronous Tasks

### 8.1. Avoid Debug `peek` and `parallelStream().forEach` on Raw Records

```java
// Anti-pattern: may print every field of raw records.
events.stream()
    .peek(System.out::println)
    .filter(this::valid)
    .toList();
```

`peek` may execute across multiple threads in parallel pipelines, or be skipped altogether by certain optimizations or terminal operations. It is not a reliable audit mechanism. Logging sensitive data inside `peek` is both dangerous and unreliable for accounting processed records.

Instead, emit **counts by reason**, structured audit records, or diagnostic events at proper boundaries. With `parallelStream()`, avoid sharing unsynchronized mutable `StringBuilder` or `HashMap` instances to collect logs; call thread-safe logging APIs and attach the right job reference to every diagnostic record.

### 8.2. MDC, Context Propagation, and Trace Attributes

An HTTP request may spawn multiple `CompletableFuture` or executor tasks. MDC is thread-bound in many logging frameworks and does not propagate automatically to worker threads. Copying the entire MDC blindly can leak emails, `Authorization` headers, or inappropriate tenant data to unrelated work.

- Place only **approved keys** in MDC, such as an opaque `trace_ref` and normalized `stage`.
- Verify propagation across thread hops; set and **restore/clear in `finally`** as required by your framework to prevent leaks across requests on thread pools.
- Never store query strings, JWTs, payloads, or raw exceptions in trace baggage, span attributes, or event attributes.
- With OpenTelemetry, configure scrubbing/masking for sensitive attributes emitted by automatic HTTP, DB, or messaging instrumentation before export. Sampling does not make sensitive data inside sampled traces safe.

### 8.3. Group Keys and Metric Labels

With `groupingBy(email)`, emitting each email as a metric label like `invalid_records{email="..."}` creates both PII exposure and **high cardinality**. Metric labels should have bounded value sets: `pipeline`, `stage`, `reason_code`, `outcome`, and tenant only when authorized and cardinality-bounded by policy.

Per-record tracing belongs in access-controlled audit/quarantine stores, not metric labels. Per-request `traceId`/record references should not become metric labels either, as they explode time-series counts.

## 9. Handling Quarantine and Data Lineage Without Data Exposure

Failed input records often must be stored for reprocessing. Logging full lines and "fixing from logs" is not a solution.

A sound design separates two flows:

```mermaid
flowchart LR
    A["Input record"] --> B{"Validate"}
    B -->|"Valid"| C["Process / publish"]
    B -->|"Data error"| Q["Protected quarantine"]
    Q --> R["Access-controlled replay / investigation"]
    B -.-> D["Safe diagnostic: code, stage, opaque ref"]
    C -.-> D
    Q -. "opaque quarantine_ref only" .-> D
    D --> L["Log / metric / dashboard"]
```

Quarantine records should store `inputRecordId`, `runId`, `reasonCode`, schema/rule version, and a managed payload reference. Because payloads may contain PII/secrets:
- Encrypt and restrict access by role, tenant, and genuine need;
- Enforce retention and deletion windows;
- Audit accesses and replay actions;
- Restrict bulk downloads or copying payloads into tickets;
- If payloads hold credentials, consider stripping/sanitizing them and following compromised-credential procedures rather than retaining them indefinitely for debugging.

**Lineage** can link `inputRef → stage → outputRef` without duplicating entire input payloads. Define which identifiers and metadata are viewable; drill-down queries by record ref must enforce authorization rather than assuming knowledge of a ref grants full record access.

Error reports can show `reasonCode`, record counts, and **policy-sanitized** samples; if sensitive evidence is needed for investigation, provide a separate access-controlled path instead of embedding it in emails or public dashboards.

## 10. Additional Protections at Collection, Storage, and Reporting Layers

Log security requires defense in depth:

1. **Emission source:** log allowlist DTOs; configure frameworks to disable body/header logging, SQL bind parameters, and sensitive debug dumps.
2. **Collection and transport:** TLS, agent/collector authentication, restricted telemetry export permissions; test scrubbing rules on realistic data **before** copying across trust boundaries.
3. **Storage:** role-based read/write permissions, encryption, retention limits, environment and tenant isolation, and bulk-export caps.
4. **Queries, alerts, and tickets:** never embed payloads in alert titles/bodies, webhooks, dashboard screenshots, or attachments.
5. **Deletion and incident response:** maintain procedures to locate, isolate, and purge leaked logs—including replicas in search indices, archives, or partner systems—and rotate/revoke exposed secrets.

A collector-side DLP/regex filter can catch some tokens, emails, or card patterns, yet data may be URL-encoded, JSON-escaped, Base64-encoded, split across fields, or lack fixed patterns. **Source-side allowlisting is the primary defense**; regex scrubbing is only secondary.

For HTTP tracing, never assume `Authorization` headers are scrubbed automatically by libraries. For JDBC, driver/debug logging can print bind values. Inspect the actual behavior of every library, agent, and observability pipeline in use.

## 11. Testing and Investigating Information Leaks

Testing must span unit tests through telemetry pipeline integration. Testing only `toSafeLogLine` output does not prove other log calls, stack traces, exporters, or alerts are clean.

| Test Scenario | What Must Be Proven |
| --- | --- |
| Payload with synthetic email, phone, token, password | Never appears verbatim in ordinary logs/traces/reports |
| Parse error on input containing secrets | Only approved `reason_code` logged; no raw parse input or `exception.message` |
| Data with newlines or control characters | No forged log entries; JSON structure remains intact |
| `record.toString()` and default serializers | Not invoked on paths logging raw records |
| Sink retries, timeouts, fault injection | Request bodies, DB parameters, and response text are not dumped |
| Two tenants interleaved on same thread pool | Prior tenant context or records never leak via MDC |
| `parallelStream()`, `CompletableFuture`, executors | Diagnostics bind the right run/record ref with no shared-state leaks |
| Quarantine or DLQ holding payloads | Accessible only to authorized roles; logs/alerts carry only safe refs |
| Collectors, exporters, tracing agents | Do not inject sensitive headers, bodies, or attributes |
| Dashboards, CSV exports, emails/tickets | Do not replay copied forbidden fields |
| Input-derived metric labels | Contain zero PII or unbounded IDs |
| Statistical reports after `groupBy`/join | Accurate counting units; sensitive group keys excluded from labels |

### 11.1. Adversarial Fixture Testing

Create fixtures with **synthetic values** resembling risky data to uncover leaks: emails, Bearer-style tokens, strings with newlines, nested JSON, Unicode, oversized strings, mixed-case keys, and synthetic exceptions containing fake secrets in messages. For each case, exercise **every reachable telemetry path** in test environments and scan outputs against the canary list.

Canaries must be fake values—never active credentials. Strings can also appear escaped, encoded, or reformatted; scan for derived encodings as well as literal matches. Combine automated scanning with code/config review to catch fields your fixtures do not cover.

### 11.2. Security and Operational Invariants

A system can verify:

```text
normal_log.fields ⊆ approved_diagnostic_schema
normal_log ∩ {password, token, raw_payload, secret_header} = ∅

reason_code ∈ documented_error_codes
record_ref is a system-issued opaque ID

outcome == QUARANTINED  => quarantine write confirmed
outcome == PUBLISHED    => sink ack/commit confirmed

changing batchSize/parallelism
    => does not alter redaction or authorization policy
```

Here set notation represents a **design contract**, not an automated check by field name alone. A value can still be sensitive inside a field named `message` or `details`; verify both provenance and allowed content.

## 12. Checklist for DATA_PROCESSING

Before deploying logging for normalization, filtering, joining, or aggregation stages:

1. Classify sensitive data categories and retention/deletion rules by source, tenant, and jurisdiction.
2. Document the purpose of each log event; allow only needed fields, preferring enums and aggregate counts.
3. Never pass `RawRecord`, full exceptions, payloads, SQL parameters, or raw requests/responses to logging APIs.
4. Use stable `reasonCode` values and opaque references for bad records; store replayable payloads in protected quarantine.
5. Audit libraries, appenders, MDC, tracing, metrics, collectors, alerts, and report exports; never assume they sanitize automatically.
6. Bound lengths and escape untrusted values for the output format against log injection; remember escaping **does not replace** removing PII.
7. Separate business errors from technical errors; never mark `PUBLISHED` or `QUARANTINED` before sink confirmation.
8. Test with canaries across failure modes, multi-tenancy, async execution, batch, streaming, retries, and worker failovers.
9. Enforce least privilege, encryption, retention, export auditing, and incident response if a secret ever enters logs.
10. Re-review allowlists whenever input fields, schemas, logging frameworks, agent configs, or dashboards change.

**Conclusion:** Logs and error reports should explain **which stage failed, what kind of reason occurred, which job was affected, and where to investigate**—not copy input data. In DATA_PROCESSING, **diagnostic allowlists + reason codes + opaque references + protected quarantine** support pipeline verification while reducing sensitive data leaks across batch, streaming, and distributed execution.
