# Trace Context: Tracking Authentication Flows Without Exposing Secrets

A single login can traverse an API gateway, authentication service, database, secret manager, Argon2id library, MFA, and session issuance service. When users report intermittent login failures, operations teams need to know **where the request traveled, which step was slow or failed, and whether the components processed the same request**. Trace context connects spans within a distributed trace to answer those questions.

However, password-hashing flows handle sensitive data: **candidate passwords, password verifiers, salts, peppers, reset tokens, session tokens, and account information**. Placing them into trace attributes, baggage, captured headers, exceptions, or correlated logs can turn an observability platform into a duplicate credential store.

In the **Security Cryptography Password Hashing** module, the goal is storing and verifying passwords safely against offline guessing, distinguishing password hashing from encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, tuning costs, and securing login flows. The lesson **"Trace Context"** belongs to the **Logging and Telemetry** chapter: designing trace context to observe authentication paths while preserving secrecy and bounding what propagates across systems.

Core principle: **trace context is metadata for correlating distributed activity, not a vehicle for transmitting credentials or making access-control decisions**. Propagate only standard trace fields and approved metadata; never attach passwords, tokens, peppers, verifiers, or personal data to the context.

## 1. What Problem Does Trace Context Solve?

A trace describes the journey of an operation across multiple components. Each unit of work in a trace is a **span**, which may have parent/child relationships or links to other spans.

```mermaid
flowchart TD
    A[HTTP POST login] --> B[API gateway]
    B --> C[Auth service]
    C --> D[Lookup credential row]
    C --> E[Password KDF verify]
    C --> F[MFA challenge]
    F --> G[Issue session]
    E --> H[Response]
    G --> H
    B -. trace context .-> C
    C -. trace context .-> D
    C -. trace context .-> E
    C -. trace context .-> F
    F -. trace context .-> G
```

Without trace context, each service logs independently and operations must piece events together using timestamps, request IDs, or guesswork. With trace context, spans share a **trace ID** so tracing tools render a unified end-to-end journey.

Traces help answer:

- When did the API gateway receive the request and how did it forward it to the auth service?
- How long did the database lookup take?
- How much time did password KDF verification consume?
- Was the request slowed down in Argon2id, a queue, the database, the secret manager, or MFA?
- In which service did an `AUTH_UNAVAILABLE` error originate?
- Did rehash-on-login increase latency or memory pressure?
- Which authentication action spawned a given asynchronous job?

A trace **does not itself answer** whether a user is authorized to access an account or whether a password matched, and **is not a complete audit log**. Authentication decisions still belong strictly to service logic.

## 2. Distinguishing Trace Context, Request ID, and Credential Context

These three concepts are often conflated:

| Concept | Purpose | Examples | Contains Secrets? |
| --- | --- | --- | --- |
| **Trace context** | Links spans across services | trace ID, parent span ID, trace flags | Should not; tracing metadata only |
| **Request/correlation ID** | Identifies a request or event in logs | Gateway-generated random ID | No; never use as an access token |
| **Credential/authentication context** | Business state of an authentication step | account, MFA state, candidate password, session | May be sensitive; never place in trace context |

A request ID is useful for finding logs, yet does not necessarily express parent/child relationships across services. A trace can contain multiple spans, retries, or parallel branches. Conversely, an asynchronous job can carry a span link or context propagated from a received message.

**Never use a trace ID as a session ID, reset token, password reset code, or proof that a user authenticated.** Trace IDs are not designed as authentication secrets; clients can supply or modify tracing headers.

## 3. W3C Trace Context: `traceparent`, `tracestate`, and Baggage

The W3C Trace Context specification defines standard headers for propagating tracing context over HTTP.

### `traceparent`

For version `00`, a header looks like:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Components:

| Component | Example | Meaning |
| --- | --- | --- |
| Version | 00 | Format version |
| Trace ID | 4bf92f3577b34da6a3ce929d0e0e4736 | 16 bytes encoded as 32 hex characters, shared across the trace |
| Parent ID | 00f067aa0ba902b7 | 8 bytes encoded as 16 hex characters, identifying the parent span |
| Trace flags | 01 | Tracing flags; the `sampled` bit is carried in this byte |

In version `00`, the format is **55 characters** long. All-zero trace IDs and parent IDs are invalid under this version's rules. Other versions may introduce extended rules; do not parse future headers by assuming every version matches `00`.

**A trace ID is not a password hash, not a password KDF nonce, and not a secret.** It merely allows observability systems to group spans belonging to the same trace.

### `tracestate`

`tracestate` lets vendors or tracing systems carry vendor-specific state under standard rules. It should never hold:

- emails, usernames, or account IDs;
- passwords, password verifiers, or salts;
- peppers, API keys, reset tokens, or session cookies;
- detailed MFA outcomes or personal data;
- SQL strings, request bodies, or unnecessary internal details.

A `tracestate` value may traverse multiple services and observability platforms. Treat it as **metadata that can be stored, copied, and shared**.

### Baggage

W3C Baggage propagates additional key-value pairs alongside trace context, such as an approved deployment group or service classification. Baggage **is not automatically a safe place to carry business data**.

In authentication flows, the default should be **no baggage** or a small allowlist with bounded sizes and values. Never place `user.email`, `account.id`, passwords, tokens, peppers, `auth.header`, or MFA data into baggage. A downstream service may automatically attach baggage to spans or logs, spreading data farther than intended.

## 4. Trace Context Is Not a Trust Boundary

External `traceparent` and `tracestate` headers can be forged by clients. An attacker can send:

- chosen trace IDs to disrupt investigations;
- trace flags requesting `sampled` to inflate telemetry volume;
- oversized or malformed `tracestate` to probe parsers;
- baggage containing PII, tokens, or huge strings;
- duplicate, invalid, or inconsistent headers.

**Never use trace context for identity verification, authorization, CSRF defense, or proving a request came from a trusted service.** Service authentication must rely on TLS/mTLS, workload identity, credentials, and corresponding policies.

### Ingress Policy

Depending on its tracing model, a public API can choose one of two approaches:

1. **Continue valid trace context from the client** to preserve end-to-end visibility, while never blindly trusting client trace flags or baggage; enforce local sampling and allowlists.
2. **Start a fresh trace at the trust boundary** when internal traces must be isolated from external context, or when clients are outside the trusted tracing ecosystem.

This is an operational decision; no single approach fits every product. Either way, **trace context must never grant extra permissions or alter authentication outcomes**.

### Input Controls

- Bound header count and total size.
- Use a standard propagation library rather than splitting strings on hyphens manually.
- Ignore or create a new context when headers are malformed per policy.
- Never automatically copy all client baggage downstream.
- Choose samplers at the service/collector side; never let a client force every request to be sampled.
- Enforce rate limits and span/trace caps to mitigate telemetry flooding.

## 5. Span Model for a Password-Hashing Flow

A trace can be divided into short, clearly named spans free of account details:

| Span Name | Scope | Safe Attributes to Consider |
| --- | --- | --- |
| `http.server /login` | Receive and handle request | HTTP method, route template, status code |
| `auth.credential.lookup` | Read credential row | Coarse outcome, DB duration |
| `auth.password.verify` | Execute password KDF | Scheme bucket, coarse outcome, duration |
| `auth.password.rehash` | Create new verifier after valid verify | Rehash attempted/succeeded, policy version |
| `auth.mfa.challenge` | Initiate/verify MFA step | Generic step type, enum outcome |
| `auth.session.issue` | Create session after all factors pass | Success/failure, duration |
| `http.server response` | Return response | HTTP status code, route template |

Never name spans after emails, usernames, account IDs, or password values. Span names must be **stable and low-cardinality**; if every user produces a unique span name, trace backends can rapidly balloon in size and storage cost.

### Attributes to Avoid

| Never Record in Spans/Logs/Baggage | Rationale |
| --- | --- |
| `password`, `password_candidate`, `new_password` | Plaintext passwords |
| `password_hash`, `verifier`, `digest` | Sensitive auth material vulnerable to offline guessing |
| `salt` | Not strictly secret, yet unnecessary in telemetry; avoids overexposing verifier metadata |
| `pepper`, `pepper_key`, `secret_manager_value` | Secret keys |
| `Authorization`, `Cookie`, `Set-Cookie` | Bearer/session tokens allowing session hijacking |
| `reset_token`, `mfa_secret`, `otp` | Authentication and recovery secrets |
| `email`, `phone`, `username`, `account_id` | PII or high-cardinality identifiers |
| Login request body | May contain the entire password and personal data |
| SQL parameter values | May contain credentials, emails, or tokens |
| Unfiltered exception strings | Libraries/middleware may embed input or variables in messages |

**Never assume other data is safe merely because the dashboard displays only selected fields.** Collectors, exporters, storage backends, or crash reporters may retain attributes the dashboard does not render.

## 6. Safe, Low-Cardinality Attributes

To diagnose a password-hashing system, you can record coarse metadata when it genuinely aids operations:

| Example Attribute | Illustrative Valid Values | Notes |
| --- | --- | --- |
| `auth.method` | `password` | Fixed enum |
| `password.hash.scheme` | `argon2id`, `bcrypt`, `scrypt`, `pbkdf2` | Never log the encoded verifier |
| `password.verify.result` | `match`, `mismatch`, `unavailable` | Never log candidate password |
| `password.rehash.attempted` | `true` / `false` | Boolean |
| `password.rehash.result` | `success`, `skipped`, `conflict`, `unavailable` | Fixed enum |
| `auth.mfa.required` | `true` / `false` | Never log OTP codes or seeds |
| `auth.mfa.result` | `success`, `failure`, `unavailable` | Never log factor secrets |
| `auth.failure.class` | `credential_mismatch`, `rate_limited`, `dependency_unavailable` | Coarse failure categories |
| `kdf.policy.version` | `v2`, `v3` | Only when policy does not treat it as sensitive internal config |

Work factors can help investigate parameter upgrades, yet consider **buckets or policy versions** instead of recording every parameter tuple on every span. If your organization classifies cost as sensitive internal configuration, restrict it to permission-bounded telemetry.

**Never use dynamic values with millions of possibilities as metric labels.** For example, `account_id`, `trace_id`, `email`, and `request_id` are unsuitable as Prometheus labels; trace IDs belong in span contexts, not high-cardinality metric dimensions.

## 7. Combining Traces, Logs, Metrics, and Audit Events

Trace context connects telemetry types, yet each serves a distinct purpose:

| Data Type | Used For | Password-Hashing Examples |
| --- | --- | --- |
| **Trace** | Following one request across services | DB lookup time, KDF verify, MFA |
| **Log** | Recording contextual events or errors | `password_verify_unavailable`, `rehash_cas_conflict` |
| **Metric** | Measuring aggregate trends | KDF p95 latency, active KDFs, 429/503 |
| **Audit event** | Recording meaningful security actions | Password changed, MFA factor reset, session revoked |

**Traces do not replace audit logs.** Sampling can drop traces; spans can be lost to exporter errors or short retention. Security events require guaranteed durability, access controls, and retention governed by dedicated policy.

### Correlating Logs with Traces

Logs may include:

- `trace_id` and `span_id` provided by the OpenTelemetry context;
- service name, environment, and deployment version;
- generic error code;
- route template or operation name;
- duration and policy version if permitted.

There is no need to re-log full request headers, request bodies, credential rows, or exception locals just to add context. A trace ID inside a log is **only a correlation key**, not a secret or authorization to view traces.

### What Should Audit Events Contain?

For example, a password-change event may store a **policy-compliant internal account reference**, actor, timestamp, outcome, source service, and event ID—never old/new passwords, verifiers, peppers, or reset tokens. Audit storage may require integrity protection and separate retention; traces only aid execution-path debugging.

## 8. Sampling: Do Not Let Tracing Overload the System

Sampling decides which traces/spans are retained. Strategies include:

- **Head sampling**: decided early at the start of a trace.
- **Parent-based sampling**: respects the parent span's sampling decision.
- **Tail sampling**: decided at the collector after seeing more trace details.
- **Error/latency-aware sampling**: prioritizes keeping error or slow traces where supported.

In an auth service, there is no need to keep every successful login. A policy can sample a small fraction of normal requests while prioritizing error or high-latency traces. However, **never rely on trace sampling to preserve audit events**.

### The Remote `sampled` Flag Is Not a Mandatory Directive

A client sending `traceparent` with the `sampled` bit set does not obligate the service to collect every span. An external actor could attempt to inflate telemetry volume. Enforce samplers and quotas at the trust boundary, cap ingestion, and never let an external header drive unbounded costs.

Tail sampling also consumes memory by buffering trace fragments prior to decision. If used, set queue, memory, hold-time, and overload fallback limits.

## 9. Propagation Over HTTP

Over HTTP, services issuing downstream requests typically use an OpenTelemetry propagator to inject context into headers; receiving services use a propagator to extract it and create child spans.

Illustrative flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Auth Service
    participant D as Credential DB
    participant K as KDF Library
    C->>G: POST login (TLS)
    Note over G: Create or continue trace per ingress policy
    G->>A: HTTP + controlled traceparent/tracestate
    A->>D: Lookup credential
    Note over A,D: Trace context propagates; password never enters trace
    A->>K: verify(candidate, stored_verifier)
    Note over A,K: Password goes only to KDF API, never to attributes
    K-->>A: match / mismatch / error
    A-->>G: Generic authentication outcome
    G-->>C: HTTP response
```

### Python: Injecting and Extracting Trace Context

Example using the OpenTelemetry API. Module/package names may require installing and configuring an SDK/exporter per your application.

```python
from opentelemetry import trace
from opentelemetry.propagate import inject, extract

tracer = trace.get_tracer("auth-service")


def call_profile_service(http_client, url):
    # Inject the current span's context into the HTTP carrier.
    headers = {}
    inject(headers)

    # Send only tracing headers and required HTTP headers.
    # Never add passwords, verifiers, peppers, or tokens to baggage.
    return http_client.get(url, headers=headers, timeout=2.0)


def handle_incoming_request(headers, request_metadata):
    # Extract W3C context via the configured propagator.
    # headers should be a carrier bounded/validated at ingress.
    parent_context = extract(headers)

    with tracer.start_as_current_span(
        "auth.request",
        context=parent_context,
    ) as span:
        span.set_attribute("auth.method", "password")
        span.set_attribute("http.route", "/login")
        # Non-sensitive metadata only; never record request body.
        return process_login(request_metadata)
```

In this example, `request_metadata` must already be filtered and contain no plaintext password. **Never pass the full request object into span attributes or baggage.** `extract()` only restores tracing context; it does not authenticate the caller or make the request more trustworthy.

## 10. Propagation Through Queues and Background Workers

Some systems enqueue jobs after login, such as sending security alerts or updating aggregate metrics. Trace context can travel in message headers so workers connect the trace.

**Never place passwords into a queue to rehash later.** Password rehashing must occur while the verified candidate password is still inside the protected verification flow, or use a reset workflow where the user sets a new secret. Queues should carry only necessary job metadata, never plaintext passwords.

### Python: Propagating Context in Message Headers

```python
from opentelemetry import trace
from opentelemetry.propagate import inject, extract

tracer = trace.get_tracer("auth-events")


def publish_security_notice(producer, event_id: str):
    headers = {}
    inject(headers)

    # Payload holds only an internal event ID; never passwords,
    # session tokens, reset tokens, or password verifiers.
    producer.send(
        topic="security-notices",
        value={"event_id": event_id},
        headers=list(headers.items()),
    )


def consume_security_notice(message):
    carrier = dict(message.headers or [])
    parent_context = extract(carrier)

    with tracer.start_as_current_span(
        "security_notice.process",
        context=parent_context,
    ) as span:
        span.set_attribute("messaging.operation", "process")
        # event_id is handled per policy; avoid placing PII/secrets
        # on spans unless strictly necessary.
        handle_notice(message.value)
```

### Items to Verify

- Does the broker preserve headers intact or alter byte/string types?
- Are headers size-bounded and validated prior to `extract()`?
- Can messages be replayed or produced by untrusted sources?
- Should retries create child spans or use span links under your architecture?
- Is trace context retained longer than the job's retention window?
- Does baggage get copied automatically into worker logs?
- Could jobs inadvertently carry passwords or tokens in payloads, DLQs, or retry stores?

For batch jobs processing messages from multiple parent traces, **span links** may fit better than forcing an artificial single parent/child hierarchy. Choose the representation matching the actual semantics of the work.

## 11. OpenTelemetry: Wrapping KDFs in Spans Without Recording Input

A span can measure password KDF execution time and record an enum outcome without knowing what the password is.

Example:

```python
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode


class VerifyResult(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    UNAVAILABLE = "unavailable"


tracer = trace.get_tracer("password-verification")
hasher = PasswordHasher(
    memory_cost=65536,  # KiB: example requiring benchmarking
    time_cost=3,
    parallelism=1,
)


def verify_with_trace(candidate: str, stored_verifier: str) -> VerifyResult:
    # Never put candidate or stored_verifier onto the span.
    with tracer.start_as_current_span("auth.password.verify") as span:
        span.set_attribute("auth.method", "password")
        span.set_attribute("password.hash.scheme", "argon2id")

        try:
            matched = hasher.verify(stored_verifier, candidate)
        except VerifyMismatchError:
            span.set_attribute("password.verify.result", "mismatch")
            return VerifyResult.MISMATCH
        except (InvalidHashError, VerificationError, ValueError, MemoryError):
            # Do not record exception text/locals as they may hold input.
            span.set_attribute("password.verify.result", "unavailable")
            span.set_attribute("error.type", "KDF_OR_FORMAT_FAILURE")
            span.set_status(Status(StatusCode.ERROR))
            return VerifyResult.UNAVAILABLE

        span.set_attribute(
            "password.verify.result",
            "match" if matched else "mismatch",
        )
        return VerifyResult.MATCH if matched else VerifyResult.MISMATCH
```

### Notes on the Example

- `stored_verifier` must be validated against an allowlist and cost bounds **before calling the KDF**; this example focuses on tracing.
- 64 MiB and 3 passes are illustrative settings only, not universal recommendations.
- `VerifyResult.MATCH` covers only the password step; **it does not mean MFA is complete or a session has been issued**.
- Do not call `record_exception(exc)` mechanically if exceptions can contain input values, SQL parameters, or secrets. You can record a **classified error code** and controlled stack traces in an appropriate channel.
- Disable or reconfigure auto-instrumentation if it captures local variables, request bodies, or sensitive headers.

## 12. Auto-Instrumentation: Convenient, Yet Needs Review

OpenTelemetry auto-instrumentation automatically generates spans for HTTP frameworks, database clients, message brokers, and runtimes. That cuts boilerplate, yet can silently capture metadata the app team never intended to trace.

| Instrumentation | Data Potentially Collected | Configuration to Review |
| --- | --- | --- |
| HTTP server/client | URL, headers, route, status, sometimes request/response attributes | Allowlist captured headers; exclude `Authorization`, `Cookie`, `Set-Cookie`; disable login body capture |
| Database client | SQL statement, query parameters, connection attributes | Never record parameter values holding emails, tokens, or credentials; use parameterized statements |
| Exception/error | Exception message, stack trace, local variables depending on agent | Do not attach locals/request bodies; classify errors before export |
| Messaging | Topic, key, headers, payload metadata | Never capture secret-bearing message bodies; audit baggage propagation |
| Runtime/profiler | Heap, threads, memory snapshots | Restrict full snapshots; protect core/heap dumps separately |
| Framework auth | User ID, principal, session state depending on plugin | Disable automatic user context or allow only approved IDs |

**Redaction at the collector is a backup layer**, not an excuse for applications to ship secrets to the collector. Prioritize avoiding collection at the source, then apply SDK/collector filters as additional defense.

### Header Capture Allowlist

If a service needs headers for diagnostics, select only approved harmless headers—such as an anonymous client-version header. Never capture "all headers except a few known ones," because new credential-bearing headers may appear later.

Headers that must be treated as sensitive include:

- `Authorization`
- `Cookie`
- `Set-Cookie`
- Internal headers carrying API keys or service tokens
- Custom headers that may carry reset, MFA, or session tokens
- `traceparent`/`tracestate` must follow propagation policy rather than being treated as credentials; still avoid placing them in metric labels

## 13. SQL Tracing and Credential Lookup

Database spans measure lookup latency and connection-pool waits, yet **do not need full query parameters** to pinpoint a slow query.

Structurally safe query example:

```sql
SELECT password_verifier, credential_version
FROM local_password_credentials
WHERE account_id = :account_id;
```

Table/column names and query structure may be traced if policy allows; **the `account_id` value need not appear in the span**. `password_verifier` must likewise never be attached to span results or query events.

### Why Keep Verifiers Out of Traces?

A password verifier is not plaintext, yet it is **sensitive authentication data**. If both a database dump and traces are compromised, traces can help link verifiers to accounts or expose algorithms and costs. Salts need not be kept secret for password hashing to work, yet there is no reason to put them into telemetry. Peppers are secrets and must stay out of both traces and logs.

To diagnose why a record failed, you can record:

- allowlisted scheme bucket;
- policy version;
- enum format error;
- bucketed byte length of the encoded verifier if genuinely needed;
- random request/trace ID linking to secure logs.

Never record full verifier values, salts, peppers, or account emails.

## 14. Protecting Sampling, Cardinality, and Telemetry Costs

KDFs already consume CPU and RAM. Overly granular tracing adds extra overhead during peak login load.

### Risks

- **Too many spans:** creating a span for every tiny function inflates exporter/collector throughput.
- **High attribute cardinality:** account IDs, emails, and request IDs bloat indexes and storage.
- **Bloated baggage:** every downstream request carries extra headers, increasing network size and parser overhead.
- **Remote sampling abuse:** clients requesting `sampled` on every request.
- **Tail sampling pressure:** collectors buffering excessive trace fragments increase RAM usage.
- **Exception capture:** mass failures generate large volumes of stack traces and metadata.

### Mitigations

1. Place spans at **meaningful business boundaries**, not around every minor helper inside the password KDF.
2. Use enums, booleans, route templates, and policy versions instead of dynamic values.
3. Cap baggage entry count, value length, and total header bytes.
4. Enforce samplers and quotas at trust boundaries; never blindly honor remote `sampled` flags.
5. Use bounded error/latency sampling where the collector supports it.
6. Size exporter batches, queues, and timeouts properly; when the collector fails, the auth service must never hang logins indefinitely.
7. Benchmark tracing overhead against tracing-off under representative load.

**Never lower Argon2id work factors merely to offset telemetry overhead** without a security review. Reduce span/attribute volume, fix sampling, and tune the collector first.

## 15. Trace Context and Failures in the Login Flow

A useful trace must distinguish failure types:

| Internal Outcome | Meaning | Telemetry Hint |
| --- | --- | --- |
| `PASSWORD_MISMATCH` | Candidate did not match valid verifier | `password.verify.result=mismatch` |
| `HASH_FORMAT_INVALID` | Record unparseable or unsupported scheme | `error.type=HASH_FORMAT_INVALID` |
| `KDF_RESOURCE_UNAVAILABLE` | Insufficient RAM/CPU or KDF failure | `error.type=KDF_RESOURCE_UNAVAILABLE` |
| `PEPPER_UNAVAILABLE` | Required pepper key inaccessible | `error.type=PEPPER_UNAVAILABLE` |
| `RATE_LIMITED` | Request blocked from KDF by quota | `auth.failure.class=rate_limited` |
| `MFA_REQUIRED` | Password matched; MFA step remains | `auth.mfa.required=true` |
| `CREDENTIAL_VERSION_STALE` | Record changed during rehash/login | `auth.credential_update=conflict` |
| `SESSION_ISSUE_FAILED` | Password/MFA passed, session creation failed | `auth.session.result=unavailable` |

**Never collapse all failures into mismatch.** If the KDF cannot run or the pepper is unavailable, the system cannot conclude the password was wrong. Traces help operations locate root causes; public responses must still be designed to prevent account enumeration.

### Exception Hygiene

- Record generic error codes, never raw passwords or tokens.
- Avoid automatic capture of exception locals.
- Never embed request content into exception messages.
- Never attach full verifiers or query parameter values.
- Separate `mismatch` from `unavailable` in metrics and traces.
- Never name spans after exception messages or user input.

## 16. Tracing Rehash-on-Login

When an old password verifies successfully and the verifier needs upgrading, traces can represent the steps:

```mermaid
flowchart TD
    A[auth.password.verify] --> B{Match?}
    B -->|No| C[auth result mismatch]
    B -->|Yes| D{Rehash allowed by policy?}
    D -->|No| E[MFA / session policy]
    D -->|Yes| F[auth.password.rehash]
    F --> G[DB CAS update]
    G --> H{CAS success?}
    H -->|Yes| E
    H -->|No| I[credential version stale]
    I --> J[Re-read/reverify per policy]
```

Safe span attributes can include:

- `password.rehash.attempted=true`
- `password.rehash.result=success|skipped|conflict|unavailable`
- `password.hash.scheme=argon2id`
- `kdf.policy.version=v3`
- `db.operation=credential.cas_update`

There is no need to record candidate passwords, old/new hashes, salts, peppers, or account IDs. To analyze cohorts still on older hashes, use **aggregate metrics by scheme/policy version**, not per-account spans carrying identity.

### Rehashes and Rollbacks

When a write policy is rolled back, traces should reflect the **selected policy version** and rehash outcome. `check_needs_rehash` reporting a config difference does not automatically justify downgrading; never let trace instrumentation or middleware trigger rehashes on arbitrary mismatches.

Generating a new verifier requires a **verified password**, credential-version CAS, and intact MFA checks. Tracing only observes progress; it never alters policy or modifies verifiers.

## 17. Safe Logging: Correlation Without Copying Secrets

A compliant log event might look like:

```json
{
  "timestamp": "2026-11-29T10:15:30Z",
  "level": "INFO",
  "service.name": "auth-service",
  "event.name": "password.verify",
  "event.result": "mismatch",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "auth.method": "password",
  "password.hash.scheme": "argon2id"
}
```

This is an **illustrative aggregate log example**. Omit emails, usernames, passwords, verifiers, and tokens. If an account reference is needed for auditing, use a dedicated audit system with proper access control and retention rather than turning every trace into identifying data.

### Redaction Must Happen Before Export

Some agents automatically attach HTTP headers, SQL parameters, or exception data. Hiding a field only in the UI still allows data to reach the collector. Settings to inspect include:

- SDK instrumentation;
- exporters;
- collector processors;
- backend ingestion;
- retention and access controls;
- backups and telemetry copies.

Prioritize **non-collection of secrets in the SDK**, followed by redaction at the collector and backend. Test with easily identifiable synthetic values to verify they appear at no layer.

## 18. Can Trace Context Be Used as a Leak Channel?

Yes. Trace context itself carries no secrets, yet **baggage and custom attributes** can be misused to carry sensitive data.

Unsafe example:

```text
baggage: user.email=alice@example.test,
         password=CorrectHorseBatteryStaple,
         reset_token=...
```

This illustrates a severe flaw: downstream services may propagate baggage and telemetry platforms may store it. Never use baggage to carry login credentials or detailed security state.

### Header Injection and Log Injection

External headers can contain unusual characters or extreme lengths. Use standard parsers and enforce policy; when logging, **never concatenate raw header strings directly** onto unescaped log lines. When logging propagation status, record only:

- whether the header was valid;
- whether trace context was continued or freshly created;
- enum rejection reason;
- handling service/route.

Never dump raw client `tracestate`/`baggage` into general logs.

### Cross-Tenant and Topology Disclosure

A trace ID grants no authorization, yet trace backends can reveal **service topology, component names, latencies, and system behavior**. Restrict trace viewing by environment and tenant, protect query endpoints, and avoid sending production traces to inappropriate shared workspaces.

## 19. Access Controls and Retention for Trace Backends

Telemetry can expose sensitive operational information even without passwords. Tracing backends require:

- IAM/SSO and separate roles for viewers, administrators, and exporters;
- separation between production and development/staging;
- query scoping by tenant/service in multi-tenant setups;
- auditing of queries and exports where supported;
- operationally justified retention rather than infinite storage;
- encryption in transit and at rest per policy;
- aligned backup, replication, and deletion policies;
- no public links or sharing sensitive traces in tickets/chat.

**Trace IDs are not secrets**, yet access to traces still requires protection because traces reveal topology, errors, account states, and operational metadata.

## 20. Testing Propagation and Redaction

A test plan should prove both that **traces link properly** and that **secrets never propagate**.

| Test Case | Expected Result |
| --- | --- |
| Valid HTTP request with `traceparent` | Downstream creates spans in the expected trace per policy |
| Missing `traceparent` | Ingress starts a new trace |
| Malformed `traceparent` or all-zero ID | Ignored/new context created without crashing |
| Unsupported header version | Handled per spec/policy without misparsing |
| Remote `sampled` bit enabled | Local sampler still enforces quotas/policy |
| Baggage carrying synthetic password | Neither propagated nor exported |
| Oversized baggage / too many keys | Bounded/rejected per policy |
| `Authorization`/`Cookie` headers | Absent from spans and logs |
| Login request body with synthetic password | Absent from traces, logs, and APM |
| SQL credential lookup query | Parameter values and verifier results not captured |
| KDF mismatch | Enum `mismatch` logged; candidate omitted |
| KDF resource error | `unavailable` logged; not counted as password mismatch |
| Successful rehash | Policy version and coarse result logged; new hash omitted |
| CAS conflict | `conflict` logged; no session issued from stale credentials |
| Queue message | Trace context propagates; payload holds no password/token |
| Retry/dead-letter queue | No secrets in payload, headers, or error dumps |
| Collector unavailable | Auth requests neither hang indefinitely nor fail-open |
| Abnormally high trace sampling | Ingest quotas bound total load |
| Log correlation | Trace/span IDs link logs with zero PII/secrets |
| Audit event | Still persisted per policy even if trace is sampled out/dropped |
| Export/backup check | No credentials found in telemetry copies |

### Using Synthetic Canary Secrets

In staging, create recognizable values such as `TRACE_REDACTION_TEST_PASSWORD_DO_NOT_USE` and synthetic tokens. Send them through controlled test paths and inspect:

1. SDK span attributes and events;
2. HTTP auto-instrumentation;
3. database spans;
4. collectors/exporters;
5. log sinks and crash reports;
6. trace backends, query/export outputs, and test backups.

Synthetic values must **never be usable as real credentials**. After testing, clean up fixtures and results per procedure. Never test redaction with production passwords.

## 21. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Putting passwords in baggage for downstream use | Secrets spread across services and telemetry | Never propagate passwords; verify within owning service |
| Recording encoded verifiers on spans | Creates extra copies vulnerable to offline guessing | Record only scheme/policy buckets if needed |
| Capturing full HTTP request bodies | Exposes passwords, reset data, and PII | Disable body capture on auth endpoints |
| Capturing `Authorization` and cookies | Leaks bearer/session tokens | Allowlist headers; redact in SDK |
| Using trace IDs as session tokens | Confuses tracing metadata with credentials | Use CSPRNG session tokens and dedicated session handling |
| Trusting client `sampled` flags | Attackers can inflate telemetry load | Enforce sampling policies/quotas at ingress |
| Copying all baggage downstream | Untrusted baggage travels outside boundaries | Allowlist, cap sizes, drop unneeded baggage |
| Embedding email/account IDs in span names | Explodes cardinality and exposes identity | Keep span names stable; store IDs in audit stores if needed |
| Collapsing KDF unavailable into wrong password | Wrongfully locks accounts and hides outages | Separate `mismatch` from `unavailable` |
| Replacing audit logs with traces | Sampling/retention drops security events | Maintain separate durable, controlled audit events |
| Logging full exceptions without review | Exceptions may hold inputs/locals | Emit error enums and controlled stack traces |
| Redacting only in the dashboard UI | Data already entered collectors/backends | Avoid SDK collection; filter before export |
| Recording SQL parameter values | Leaks accounts, tokens, or verifiers | Disable parameter capture or log query metadata only |
| Leaving baggage/header sizes unbounded | Header bloat, parser abuse, ingest overload | Enforce size/count caps and validation |
| Slow trace exporters stalling logins | Observability degrades auth availability | Use bounded queues, timeouts, non-blocking export |
| Lowering Argon2id cost to offset tracing overhead | Weakens offline guessing resistance | Trim instrumentation/sampling overhead; never drop cost arbitrarily |
| Using trace context to trust downstream callers | Headers do not authenticate callers | Use mTLS/workload identity and explicit authorization |
| Sending production traces to shared workspaces | Broadens who can inspect topology/metadata | Separate tenants/environments, IAM, and retention |

## 22. Self-Assessment Scenarios

### Scenario A — Putting Passwords into Baggage

A team wants a downstream worker to re-verify passwords, so it puts the password into W3C baggage for automatic propagation.

**Question:** What is wrong here?

**Suggested Answer:** Baggage can be copied across multiple services, spans, and logs. Never pass plaintext passwords in trace context or queues. Password verification must stay within the protected request path; if rehashing is needed, use the verified candidate directly inside that service.

### Scenario B — Trace ID as Session Token

The frontend reads the trace ID from a response and sends it back in a header on the next request. The backend looks up the session using that ID.

**Question:** Why is this unsafe?

**Suggested Answer:** A trace ID is not an authentication secret, and clients can choose or alter it. Sessions require high-entropy random tokens, protected cookies/headers, expiration, rotation, and dedicated revocation.

### Scenario C — Remote `sampled` Bit

A bot sends millions of login requests with `traceparent` having the `sampled` flag set. The collector suddenly experiences a spike in spans.

**Question:** What controls are needed?

**Suggested Answer:** Enforce samplers and quotas at ingress/SDK/collector, enforce request rate limits, and never unconditionally honor external `sampled` bits; tracing must not overload the auth service.

### Scenario D — APM Captures Request Bodies

The dashboard hides passwords, yet an export inspection shows the SDK shipped login bodies to the collector.

**Question:** Is hiding fields on the dashboard enough?

**Suggested Answer:** No. The data was already collected and stored in the backend. Disable body capture/redact in the SDK before export, and audit collectors, storage, backups, and retention.

### Scenario E — KDF Failures Logged as Wrong Passwords

Traces show 503s caused by insufficient RAM for Argon2id, yet business logs record `invalid_password`, locking user accounts.

**Question:** Which outcomes must be separated?

**Suggested Answer:** `mismatch` applies only when verification runs properly and the candidate fails to match; `unavailable` covers KDF/DB/pepper/resource failures. Never increment password failure counters when verification could not run.

### Scenario F — Traces Replacing Audits

A team relies solely on sampled traces to record password changes and session revocations.

**Question:** What is missing?

**Suggested Answer:** Traces can be dropped or age out of retention; dedicated durable audit events with access control, integrity, and policy-driven retention are required. Traces only link operations.

### Scenario G — SQL Span Exposes Verifiers

Auto-instrumentation captures query results and writes `password_verifier` onto spans to debug DB issues.

**Question:** Can we keep it because verifiers are not plaintext?

**Suggested Answer:** No. Verifiers are still sensitive authentication data vulnerable to offline guessing. Log only scheme, policy version, classified errors, and timing; disable result and parameter capture.

### Scenario H — Baggage from Another Tenant

A message queue receives a tenant baggage value from an external producer and the worker uses it to pick the tenant database.

**Question:** Can baggage be trusted?

**Suggested Answer:** No. Baggage is propagation metadata, not identity or authorization. Tenants must be verified via message contracts/workload identity and explicit policy; baggage can only serve as observational metadata after verification.

## 23. Checklist for Implementing Trace Context in Auth Services

1. **Clear purpose:** use traces to link spans and measure latency; never as credentials, sessions, or authorization proof.
2. **Standard propagation:** use maintained W3C Trace Context/OpenTelemetry propagators; never hand-parse headers.
3. **Ingress trust policy:** decide whether to continue or start fresh traces; never blindly trust remote sampling or baggage.
4. **Input bounds:** cap header sizes/counts, baggage keys/values, and handle parser failures safely.
5. **Minimal default baggage:** allowlist only; never emails, account IDs, passwords, verifiers, peppers, tokens, or MFA secrets.
6. **Stable span names:** never embed PII or dynamic IDs; keep cardinality low.
7. **Safe attributes:** enums, schemes, policy versions, and coarse outcomes when needed.
8. **No body capture:** disable request/response body capture on login, reset, and MFA endpoints.
9. **Header allowlist:** exclude `Authorization`, `Cookie`, `Set-Cookie`, and credential-bearing headers.
10. **Database instrumentation:** never capture SQL parameter values, verifier results, or peppers.
11. **Exception hygiene:** never record unreviewed locals, inputs, or raw exception messages.
12. **KDF timing:** separate spans for verify/rehash; never log passwords or full PHC strings.
13. **Accurate outcomes:** distinguish mismatch from unavailable, rate-limited, stale, and MFA pending.
14. **Async propagation:** propagate trace headers through queues without putting plaintext passwords in payloads.
15. **Sampling and quotas:** local policies, bounded exporters/collectors, trace-flooding protection.
16. **Never replace audits:** store critical security events in a separate audit store.
17. **Backend security:** IAM, environment/tenant isolation, retention, encryption, and export auditing.
18. **Redaction testing:** test synthetic canary secrets end-to-end across SDKs, collectors, backends, logs, and backups.
19. **Measure overhead:** track latency, CPU, memory, queues, and ingest under rising auth load.
20. **Fail safely:** collector outages must neither hang auth indefinitely nor skip verify/MFA.

**Trace context makes authentication flows observable across multiple components without needing to know what secrets were entered.** Propagate standard trace IDs and span IDs, wrap database lookups, password KDFs, rehashes, and MFA in spans, record outcomes with low-cardinality enums, restrict baggage, and enforce header trust at system boundaries. By combining **no credential collection in SDKs, pre-export redaction, dedicated audit logs, quota-bounded sampling, and synthetic canary testing**, operations teams can diagnose latency and errors without turning telemetry into a second store of password verifiers or tokens.
