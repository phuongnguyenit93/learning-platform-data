# Do Not Log Passwords

Not logging passwords is the principle of protecting authentication credentials and key material from being copied into logging, monitoring, and analytics systems. Logs are typically sent to far more destinations than business data: container stdout, log collectors, SIEMs, APMs, tracing backends, support systems, and long-term archives. If a password or cryptographic key appears in a log event, anyone and any system authorized to read that record may gain additional ability to access accounts, data, or services.

The protection scope extends far beyond a `password` field. Never log raw passwords, passphrases, PINs, OTPs, reset tokens, API keys, bearer tokens, session cookies, private keys, symmetric keys, DEKs, KEKs, recovery shares, keystore passwords, or plaintext keys returned from a KMS. Also never log password hashes, verifiers, or encrypted secret blobs if they could aid offline guessing or escalate access.

In cryptographic key management, logs must provide evidence of **who requested what operation, on which key/version, with what outcome, and when**, without needing to store the secret value used to perform the operation. Sound designs use safe metadata allowlists, redaction at the source, controls over secondary log paths, and tests proving secrets do not appear in logs, traces, or telemetry.

## 1. Why must passwords never be logged?

Passwords are authentication secrets. If logs contain passwords, the impact can outlast the password's active lifetime in the application:

- Logs can be replicated across many systems and storage tiers.
- Operators, developers, support vendors, or SIEM accounts may read logs even when unauthorized to use business accounts.
- Logs typically have long retention periods, backups, and exports that are hard to recall uniformly.
- A log index can be bulk-searched, downloaded, or shared inside incident tickets.
- Passwords may be reused across services; a single leak can lead to credential stuffing.
- Logs are frequently fed into AI tools, analytics, or test environments if clear data classification is absent.
- Secrets in logs can persist in snapshots, replicas, caches, archives, support bundles, and third-party copies.

Logs are part of the attack surface. Encrypting log disks or restricting read permissions is necessary, yet does not make logging passwords safe. Once a secret is logged, the number of copies and systems requiring incident remediation grows rapidly.

## 2. What data must be treated as a secret?

Fields other than one literally named `password` can be sensitive. Classify data based on whether it enables authentication, decryption, signing, recovery, or takeover.

| Category | Examples | Logging rule |
|---|---|---|
| Password / passphrase | Login password, database password, keystore password | Never log values, even on failed logins |
| PIN / OTP | HSM User PIN, smart-card PIN, TOTP, recovery code | Never log values or single-use codes |
| Access credential | API key, bearer token, OAuth refresh token, cloud credential | Never log raw tokens or headers holding tokens |
| Session material | Session ID, cookie, CSRF token, signed URL | Never log values reusable to hijack sessions or access resources |
| Private key | RSA/EC/EdDSA private key, SSH private key | Never log encoded keys, PEM, DER, or object serializations |
| Symmetric key | AES key, HMAC key, MAC key | Never log raw keys or byte arrays |
| Key encryption material | DEK, KEK, wrapping key, plaintext key from KMS | Never log plaintext keys; wrapped keys also require classification per policy |
| Recovery material | HSM backup share, recovery phrase, seed, unlock token | Never log any piece capable of aiding recovery |
| Password verifier | Password hash, salt paired with verifier, authentication proof | Never log; verifiers can be used for offline guessing |
| Connection secret | JDBC URL containing password, connection string, DSN credential | Never log full strings if credentials are present |
| Challenge / reset data | Password reset link, email verification token, enrollment secret | Never log reusable URLs/tokens |

Certain metadata may be logged after classification and access restriction:

- Principal or workload identifiers pseudonymized per policy.
- Secret references, key IDs, key versions, or certificate serials/fingerprints.
- Provider names, algorithms, operation types, and outcomes.
- Authentication method, reason codes, and correlation IDs.
- Timestamps, service, environment, and deployment version.

Metadata is not automatically safe. Usernames/emails may be personal data; key IDs may reveal topology; certificate subjects may contain internal details. Apply data classification and minimization to every field.

## 3. Distinguishing operational logs from audit events

Operational logs help diagnose errors and monitor service health. Audit events record actions of security or business significance. Neither needs to contain passwords or key material.

| Record type | Purpose | Appropriate data |
|---|---|---|
| Application log | Investigate errors and trace processing flows | Event name, error code, correlation ID, component, duration |
| Security audit | Trace actions and accountability | Actor ID, action, target reference, policy decision, outcome, timestamp |
| Authentication event | Record logins / failures | Principal reference, auth method, outcome, reason code, minimized source metadata |
| Key operation event | Track cryptographic operations | Key ID/version, algorithm, operation, provider/HSM reference, result |
| Access log | Request statistics and anomaly detection | Method, route template, status, latency; avoid raw bodies, secret headers, and query tokens |
| Trace / span | Follow requests across services | Trace ID, span name, allowlisted attributes; do not capture secret payloads |

Audit events require integrity protection, access control, retention, and time synchronization. Never log secrets "as evidence"; log that a secret reference or key version was used, along with the KMS/HSM operation ID if available.

## 4. Common secret leakage paths

Secrets can enter logs through many components, even when business code never calls `logger.info(password)`.

### 4.1. Application logging

- Interpolating passwords or tokens directly into messages.
- Logging entire request DTOs, form objects, or authentication objects.
- Calling `toString()`, `JSON.stringify`, or serializing objects with secret fields.
- Logging maps containing all request parameters or environment variables.
- Logging `char[]`/`byte[]` values after converting them to `String` for debugging.
- Logging SQL statements or connection strings containing credentials.

### 4.2. Exceptions and error handling

- Exception messages containing URLs, query parameters, request bodies, or credentials.
- Validation exceptions containing the `rejectedValue` of a password field.
- HTTP client exceptions containing request headers or response bodies.
- Database exceptions displaying JDBC URLs or statements holding sensitive data.
- Debug stack traces from third-party libraries containing object dumps or serialized requests.

### 4.3. HTTP servers, proxies, and gateways

- Access logs recording `Authorization`, `Cookie`, `Set-Cookie`, or custom API-key headers.
- Request/response body logging capturing login payloads or token exchanges.
- URL query strings containing `access_token`, reset tokens, or signed URLs.
- Reverse proxies logging full headers or bodies when debugging.
- Gateways logging form fields upon authentication failures.

### 4.4. APM, tracing, and metrics

- Auto-instrumentation capturing full HTTP headers or bodies.
- Span attributes recording `url.full` with sensitive query strings.
- Exception events recording messages or stack traces containing secrets.
- Baggage/MDC carrying passwords or tokens across multiple services.
- Metric labels using raw usernames, tokens, or caller-controlled key aliases.

### 4.5. Infrastructure and developer tooling

- CI/CD commands echoing secrets or shell tracing.
- Container stdout/stderr, sidecar log shippers, and crash reports.
- Heap dumps, core dumps, thread dumps, or diagnostic bundles containing in-memory data.
- Kubernetes event/manifest rendering or debug output from secret controllers.
- Shell history, process arguments, terminal recordings, and support tickets.
- Data warehouses, SIEM exports, archives, and backups containing raw logs.

Controls must cover the entire path from the application to downstream storage and tools. Configuring the application logger alone is insufficient.

## 5. Design principle: allowlist first, redaction as defense-in-depth

The safest design logs only fields explicitly identified as necessary and permitted. This is allowlist logging. Do not serialize entire requests or business objects and attempt to scrub secrets afterward.

A safe event should be constructed from fields with explicit types and semantics:

```json
{
  "event": "authentication_failed",
  "principal_ref": "user-ref-7f31",
  "auth_method": "password",
  "reason_code": "INVALID_CREDENTIALS",
  "request_id": "req-8c2d",
  "service": "identity-api",
  "environment": "production",
  "outcome": "DENY"
}
```

The example above contains no password, password hash, raw username/email, request body, cookie, or `Authorization` header. `principal_ref` is a policy-generated reference identifier; if specific identification is unnecessary, log only the principal type or aggregate counters.

Redaction/masking at the logger or collector serves as an additional defense layer. It helps detect and mask certain structured fields, yet cannot catch every form of secret: strings may be encoded, split, embedded in exceptions, compressed, or placed in free-form text. Never use regex redaction as an excuse to allow logging entire requests.

## 6. Unsafe logging patterns

The following examples illustrate common mistakes. Never use them in production:

```java
// Do not log passwords directly.
logger.info("Login attempt username={} password={}", username, password);

// Do not log entire DTOs containing credentials.
logger.debug("Authentication request: {}", request);

// Do not convert secrets into String for debugging.
logger.trace("Secret bytes={}", new String(secretBytes));

// Do not log URLs/connection strings containing credentials.
logger.error("Database connection failed: {}", jdbcUrl, exception);
```

SLF4J `{}` placeholders only defer message formatting; they do not automatically detect or mask secrets. Using parameterized logging does not make `logger.info("password={}", password)` safe.

Never log an object merely because its current `toString()` looks safe. `toString()` may be auto-generated by Java records, Lombok `@Data`, IDEs, or serialization libraries; future field additions can cause secrets to appear without touching the log statement.

## 7. Logging authentication events safely in Java

On login success or failure, log the outcome and a standardized reason code. Never log passwords, password hashes, OTPs, reset tokens, session cookies, or entire authentication objects.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class AuthenticationService {
    private static final Logger log =
        LoggerFactory.getLogger(AuthenticationService.class);

    public boolean authenticate(
            String principalRef,
            char[] password,
            PasswordVerifier verifier,
            String requestId) {
        try {
            boolean accepted = verifier.verify(principalRef, password);
            log.info(
                "authentication_completed principalRef={} outcome={} requestId={}",
                principalRef,
                accepted ? "ALLOW" : "DENY",
                requestId
            );
            return accepted;
        } catch (InvalidCredentialsException exception) {
            log.warn(
                "authentication_failed principalRef={} reason={} requestId={}",
                principalRef,
                "INVALID_CREDENTIALS",
                requestId
            );
            return false;
        } finally {
            if (password != null) {
                java.util.Arrays.fill(password, '\0');
            }
        }
    }
}
```

This is an illustrative example; `principalRef` must be an identifier classified and approved for logging. The method clears the passed-in password array, so the caller must not reuse the array after calling it. Clearing the array is best-effort and does not prove all copies in the JVM/provider are removed from memory.

`requestId` must also be server-generated or validated for length/characters before logging; never pass arbitrary caller strings into logs because CR/LF characters can cause log injection. If a library API accepts only `String`, avoid creating extra `String` objects from passwords; `String` is immutable and its contents cannot be reliably wiped after use.

Do not distinguish overly specifically between "user does not exist" and "wrong password" in logs or responses if doing so enables account enumeration. If the security team needs deeper analytics, use internal reason codes under appropriate access control and never disclose them to clients.

## 8. Do not log exceptions containing sensitive data

Not every exception is safe to log with a stack trace. Some libraries embed URLs, request headers, SQL, form values, or response bodies inside messages or causes. When uncertain what an exception might contain, translate it into a safe error code and keep detailed exceptions inside a controlled investigation channel if permitted by policy.

```java
try {
    tokenClient.exchange(credentials);
} catch (TokenExchangeException exception) {
    // Log only standardized error code; do not log message/body/headers.
    logger.error(
        "token_exchange_failed requestId={} errorCode={}",
        requestId,
        "UPSTREAM_AUTH_FAILURE"
    );
    throw new AuthenticationDependencyException(
        "Authentication dependency unavailable"
    );
}
```

If stack traces are needed, verify the library does not embed secrets into exceptions and apply tested sanitization mechanisms. Never call `exception.getMessage()` or `exception.toString()` indiscriminately. Some systems store full exceptions in a separate forensic store; that store still requires classification, access control, retention, and secret scanning.

Never include passwords inside validation exception messages. Instead of `throw new IllegalArgumentException("Invalid password: " + password)`, use a reason code like `PASSWORD_POLICY_VIOLATION` and reference the request ID.

## 9. Caution with Java records, Lombok, and serialization

Java records automatically generate `toString()` containing component names and values. Lombok `@Data` likewise generates `toString()` from fields. If a DTO holds a password or token, a seemingly harmless log line can leak a secret.

```java
// Unsafe: generated toString() contains password.
public record LoginRequest(String username, String password) {}

// Unsafe: Lombok @Data can generate toString() containing all fields.
// @Data
// class Credentials { String username; String password; }
```

A better solution is keeping secrets out of objects that get logged or serialized. Separate input DTOs from event logging; construct a new event containing only allowlisted metadata. If a wrapper for secrets is needed, override `toString()` to return a fixed redacted value and provide no automatic serializer for the secret. This is only an extra guardrail; still prohibit logging wrapper objects or accidentally serializing secret fields.

Minimal wrapper example:

```java
import java.util.Arrays;

public final class SecretChars implements AutoCloseable {
    private char[] value;

    public SecretChars(char[] input) {
        if (input == null) {
            throw new IllegalArgumentException("Secret is required");
        }
        this.value = input.clone();
    }

    public char[] copyForUse() {
        if (value == null) {
            throw new IllegalStateException("Secret is closed");
        }
        return value.clone();
    }

    @Override
    public String toString() {
        return "[REDACTED]";
    }

    @Override
    public void close() {
        if (value != null) {
            Arrays.fill(value, '\0');
            value = null;
        }
    }
}
```

`SecretChars` only illustrates reducing accidental value printing. `copyForUse()` allocates a fresh copy, so the caller must wipe that copy after use. The wrapper does not stop debuggers, heap dumps, reflection, or privileged code from extracting the secret; designs must still restrict permissions and lifetime.

The constructor clones the input array, so the caller retains ownership of the original array and must wipe it when no longer needed. Do not convert the wrapper into a record or enable automatic serializers capable of reading the `value` field.

## 10. HTTP request, header, and body logging

HTTP logging middleware is often enabled to debug integration issues. If it logs full requests/responses, it can capture login passwords, tokens, cookies, private data, and secrets in query strings.

Headers to exclude from logs by default:

- `Authorization` and `Proxy-Authorization`.
- `Cookie` and `Set-Cookie`.
- Organization-specific API key, access token, or HMAC signature headers.
- Headers carrying client assertions, enrollment secrets, or internal credentials.

Never log bodies for endpoints such as login, token exchange, password reset, key import, key unwrap, enrollment, or secret retrieval. If payloads must be debugged, create a dedicated log schema containing only allowlisted fields, never raw bodies. For other endpoints, still classify payloads because business data may include secrets.

URL query strings can also contain credentials such as `?access_token=...`, reset tokens, or signed URLs. Never put secrets in URLs; if legacy systems mandate them, strip query values from access logs and migrate to protected headers/bodies.

### 10.1. Access logs record only necessary fields

Prefer logging method, route template, status, latency, and request ID. Use route templates like `/users/{id}` instead of raw URLs if paths/queries can contain sensitive data. Never enable "log all headers" mode in production.

If certain headers must be logged, use an explicit allowlist such as `X-Request-ID` after validating length and characters. Never rely on a narrow denylist like "mask password only" because secrets may appear under new field names.

### 10.2. Spring and framework logging

With Spring Boot/Spring Security or similar frameworks:

- Never log entire `Authentication`, `Principal`, `UserDetails`, or request DTO objects.
- Never log `BindingResult` if it contains `rejectedValue` for password fields.
- Disable request/response body logging on endpoints handling credentials.
- Audit debug logs of security filters, HTTP clients, and database drivers.
- Never expose `env`, `configprops`, heap dumps, or diagnostics endpoints to unauthorized users.
- Use event listeners to emit safe audit events extracting only necessary principal references, outcomes, and reason codes.

Never turn on `DEBUG`/`TRACE` in production just to investigate a bug without reviewing what data the framework will emit. If temporary activation is required, restrict packages, duration, and viewers, and verify log output using secret canaries.

## 11. Tracing, APM, and distributed context

Tracing can automatically collect HTTP attributes, exception events, SQL statements, baggage, and custom span attributes. A secret inside one span can be replicated across many services and sent to an APM vendor.

Principles:

- Never capture full request/response bodies for authentication or key management flows.
- Never capture `Authorization`, `Cookie`, `Set-Cookie`, API keys, or custom secret headers.
- Strip sensitive query parameters from `url.full`; prefer route templates and classified hosts.
- Never put passwords, tokens, or key bytes into span names, attributes, events, or baggage.
- Never place secrets in MDC because MDC is frequently copied automatically to logs and async contexts.
- Review auto-instrumentation for HTTP, JDBC, messaging, and cloud SDKs.
- Restrict access permissions and retention on tracing backends identically to logging systems.

Never use raw secrets as metric labels. Labels may be stored long-term and cause massive cardinality; use only bounded-value outcomes, error codes, services, and operation types.

### 11.1. MDC holds only safe context

MDC (Mapped Diagnostic Context) is useful for attaching request IDs or trace IDs to logs. Add only validated and permitted values. Always clear the context in a `finally` block so prior request data does not leak onto reused threads.

```java
import org.slf4j.MDC;

try {
    MDC.put("request_id", validatedRequestId);
    MDC.put("service", "identity-api");
    handleRequest();
} finally {
    MDC.remove("request_id");
    MDC.remove("service");
}
```

Never put `password`, `Authorization`, cookies, session IDs, or raw usernames into MDC. With async/reactive processing, verify context propagation behavior; MDC can be copied across executors or Reactor contexts depending on framework configuration.

## 12. Do not log password hashes or verifiers

A password hash is not the original password, yet it remains a sensitive asset. If an attacker obtains hashes and salts, they can test password guesses offline without facing the login system's rate limits. Logging hashes multiplies verifier copies and expands who can access them.

Do not log:

- Password hashes or encoded Argon2/bcrypt/PBKDF2 strings.
- Salts alongside verifiers in the same log event.
- Peppers, KDF secrets, or HSM references paired with data that could derive verifiers.
- Replayable authentication proofs or challenge responses.

If password migration diagnostics are required, log only algorithm/profile versions, cost parameters, upgrade status, and pseudonymized user identifiers. Never log input or output hashes.

## 13. Logging in KMS/HSM and key operations

KMS/HSM audits usually must record key operations to prove accountability and detect abuse. Appropriate events include:

- `GenerateKey`, `ImportKey`, `Encrypt`, `Decrypt`, `Sign`, `Verify`, `WrapKey`, `UnwrapKey`, `RotateKey`, `DisableKey`, `ScheduleDeletion`.
- Principal/service identity and authorization decision.
- Key ID/version, algorithm, operation context, and provider/partition reference.
- Request/operation ID, timestamp, result/error code, and latency.
- Changes to policies, roles, key states, replication, or backup metadata.

Never log raw keys, plaintext DEKs, KEKs, private keys, PINs, HSM authentication data, recovery shares, or plaintext payloads. For `Decrypt`/`UnwrapKey`, log operation metadata and control outcomes, not the returned plaintext.

Wrapped keys also require classification. They are generally not equivalent to raw keys if they can only be unwrapped inside the proper security boundary, yet they can still reveal metadata or facilitate replay/misuse. Never put wrapped keys into debug logs without explicit justification and approval.

## 14. Redaction and masking

Redaction removes sensitive fields from logs; masking replaces part of a value with placeholder characters. Both techniques are useful, yet must be applied at the right layer.

| Technique | Advantages | Limitations |
|---|---|---|
| Allowlist fields | Logs only approved data | Requires designing event schemas and updating as business logic evolves |
| Typed safe events | Hard to accidentally serialize request objects | Must avoid placing secrets in fields or alternate serializers |
| Source-level redaction | Blocks secrets before data leaves the application | Must cover every logger and framework |
| Collector-side masking | Defense-in-depth across multiple log sources | Secrets have already left the application and may sit in buffers/queues |
| Regex filters | Can mask some obvious patterns | Easily misses encodings, new field names, multiline text, and exceptions |
| Access control | Limits who can read logs | Does not prevent secrets from existing in records or backups |

Never use partial password masking such as `p****d` for debugging. Even a few leading/trailing characters can assist correlation or narrow down guessing spaces. For credentials, the default choice is logging zero characters.

### 14.1. Collector-side redaction is the last line of defense

Collectors can run processors to strip sensitive fields before storing into backends. Ensure redaction occurs before any queues, retry buffers, dead-letter stores, and exports. If a shipper sends raw logs through Kafka or object storage and masks only at the SIEM, secrets already exist in intermediate systems.

Inspect structured JSON, multiline stack traces, nested fields, escaped strings, Base64/URL encodings, and compressed data. Never assume a single regex can detect every secret.

## 15. Keeping secrets out of CI/CD and shells

Build/deploy pipelines frequently print commands, environments, test outputs, and diagnostics. Risks include:

- Shell tracing (`set -x`) printing commands containing passwords or tokens.
- CLIs taking `--password secret`, exposing secrets in process arguments and job logs.
- Build tools printing entire environments or configurations upon failure.
- Test assertions printing request/response objects holding credentials.
- Container builds caching secrets in layers, caches, or build metadata.
- Deployment templates rendering Secrets into outputs or artifacts.
- Debug artifacts and test reports attaching keystores, `.env` files, heap dumps, or HTTP captures.

Use CI secret masking as a defense-in-depth layer; it typically masks only registered exact strings and can be bypassed by encodings, substrings, or alternate formats. Never echo a secret to "check if it was injected." Verify presence via boolean flags, secret versions, or a safely designed test authentication call.

Avoid passing secrets via command-line arguments. Prefer file descriptors, protected stdin, secret file mounts, or secret manager APIs depending on tooling. Never leave secrets in shell history, script arguments, URLs, or environment variables persisting longer than necessary.

## 16. Heap dumps, crash dumps, and support bundles

Passwords and keys can reside in memory during processing. Heap dumps, core dumps, flight recordings, debugger snapshots, or support bundles may contain copies of `String`s, byte arrays, object graphs, and request buffers.

Required controls:

- Restrict who can trigger and download heap/core dumps.
- Never attach dumps to tickets or send them to vendors without triage.
- Encrypt and bound retention for permitted dumps.
- Delete dumps per procedure once investigation ends.
- Restrict dumps in production or use controlled diagnostic mechanisms.
- Never assume `char[]` and `Arrays.fill` remove every copy in the JVM.
- Check whether crash reporters and APM agents capture local variables or request contexts.

Even for non-exportable private keys in an HSM, heap dumps can still hold PINs, tokens, key handles, plaintext DEKs, or decrypted application data. Non-exportability does not eliminate all risks from process memory.

## 17. Designing safe audit events

Audit events should record enough to investigate without requiring secrets. Example of an HSM signing operation:

```json
{
  "event": "key_operation",
  "operation": "SIGN",
  "actor_ref": "workload:release-signer",
  "key_id": "artifact-signing",
  "key_version": "v12",
  "algorithm": "RSASSA-PSS-SHA256",
  "provider": "SunPKCS11-HSM",
  "hsm_operation_id": "op-91d2",
  "authorization": "ALLOW",
  "outcome": "SUCCESS",
  "request_id": "req-8c2d",
  "timestamp": "2026-11-28T04:00:00Z"
}
```

The event omits private keys, PINs, signature inputs, and raw signatures unless needed. If a signature is a public output, store it in the appropriate artifact/repository rather than pushing it into logs by default. For decrypt operations, never log plaintext or plaintext DEKs.

## 18. Schema control and data classification

Structured logging helps define schemas and enforce allowlists. Each field needs an owner, purpose, classification tier, retention, and allowed destinations.

Example schema:

| Field | Suggested classification | Rule |
|---|---|---|
| `event_name` | Internal | Fixed set of values |
| `principal_ref` | Confidential or pseudonymous | Log only if needed and approved |
| `auth_method` | Internal | Enum such as password, mTLS, OIDC |
| `reason_code` | Internal | Standardized code, containing no user input |
| `request_id` | Internal | Random identifier, embedding no secrets |
| `key_id` / `key_version` | Internal / Confidential | Logged per audit requirements |
| `algorithm` / `provider` | Internal | Records active profile |
| `password` / `token` / `private_key` | Restricted secret | Prohibited from logging |
| `request_body` | Variable | Raw capture prohibited on sensitive endpoints; allowlisted fields only |
| `exception_message` | Variable | Logged only after evaluation or normalization |

Schema validation can reject events containing prohibited or non-allowlisted fields. This catches new code accidentally introducing sensitive fields rather than relying solely on convention or manual review.

## 19. Testing to prove secrets are not logged

You cannot prove every log path is safe by reading code once. Test proactively by injecting fake canary secrets into flows and checking whether they appear in logs, traces, metrics, events, or test artifacts.

Testing workflow:

1. Create fake, unique canary secrets for each data category; never use real passwords/keys.
2. Execute login success, failure, timeout, and validation error flows.
3. Execute password resets, token exchanges, mTLS, KMS decrypt/sign, and key imports in a test environment.
4. Enable logging/tracing configurations closely matching production.
5. Collect application logs, access logs, proxy logs, traces, APM events, CI outputs, and test reports.
6. Search for canaries in raw, URL-encoded, JSON-escaped, and Base64 forms if the app encodes them.
7. Inspect exceptions, rejected values, MDC, HTTP headers/bodies, and serialized DTOs.
8. Confirm safe audit events still carry enough metadata for investigation.
9. Repeat when upgrading frameworks, agents, Logback/Log4j, gateways, or instrumentation.

Example canaries:

```text
TEST_ONLY_PASSWORD_CANARY_7c91
TEST_ONLY_BEARER_CANARY_a82e
TEST_ONLY_PRIVATE_KEY_MARKER_19bd
```

These strings are strictly for test environments. Never use real secrets as canaries and never push canaries into production. Tests must fail if a canary appears in any unauthorized output; do not inspect only a single application log file.

### 19.1. Negative tests for loggers

A test appender or log capture can verify events contain no canaries. Inspect `message`, arguments, MDC/context, throwables, serialized fields, and structured attributes. If a logger defers formatting, check the final output at the appender/backend rather than only the raw format string.

Redaction tests should include cases for new password fields, new headers, nested exceptions, multiline payloads, nested JSON, and URL/Base64-encoded secrets. Still, allowlisted event schemas remain the primary control.

## 20. Incident response when passwords appear in logs

When a secret is found in logs, treat it as a credential exposure incident until investigation proves a narrower scope. Deleting a log line in one dashboard does not recall copies already shipped downstream.

Response steps:

1. **Identify the secret:** secret type, owner, principal, key ID/version, environment, and timestamp written.
2. **Map the propagation path:** application logs, collectors, queues, SIEM, APM, archives, backups, exports, and third parties.
3. **Assess access exposure:** who could read, download, search, or copy the record; check access audits.
4. **Contain:** restrict log access permissions, halt the leaking pipeline, and disable the leaking capture.
5. **Rotate/revoke:** change passwords, revoke tokens/sessions, replace API keys, or execute key compromise procedures accordingly.
6. **Preserve evidence:** retain audits and investigation metadata in a controlled store; do not destroy traces before checking legal/forensic obligations.
7. **Remediate copies:** coordinate with log/backup/vendor owners to purge or shorten retention per policy and retention duties.
8. **Inspect downstream:** review tickets, exports, analytics, developer workstations, caches, and downloads.
9. **Verify:** use canaries/tests to confirm the leak path is closed and the old secret is no longer accepted.
10. **Document root cause:** update schemas, code, framework configs, CI rules, and runbooks.

If a private key or DEK was logged, treat it as a key material compromise: generate a new key, update certificates/data protection, and evaluate re-encryption or revocation per key type. Deleting logs while keeping an exposed key does not resolve the risk.

## 21. Retention and log access permissions

Even logs stripped of secrets may contain personal data, workload identifiers, key metadata, and topology details. Apply:

- Role-based access control and least privilege for log search/export.
- Separation between log pipeline administration and business system usage.
- MFA and auditing for accounts permitted to search or download logs.
- Encryption in transit and at rest; manage log encryption keys separately.
- Retention aligned with purpose, law, and policy; never retain indefinitely by default.
- Controls on exports, downloads, support bundles, and vendor sharing.
- Integrity protection for audit logs and alerts for anomalous access.
- Verification of backups, replicas, archives, and deletion propagation.

Masking does not replace access control. Access control does not replace removing secrets at the source. Combine data minimization, source-level allowlists, defense-in-depth redaction, access controls, and retention.

## 22. Real-world scenario: password leaked to APM on failed login

An Identity API service built with Java/Spring accepts passwords via a JSON body. When authentication fails, the controller logs `logger.warn("login failed request={}", request)`. Because the DTO is a Java record, `toString()` prints both username and password. In the same deployment, APM HTTP instrumentation also captures request bodies when a span throws an exception. Passwords appeared in application logs and the tracing backend despite no `logger.info("password={}")` call in the code.

The response team disabled body capture for login endpoints and replaced DTO logging with an allowlisted event containing principal reference, outcome, reason code, and request ID. They audited `BindingResult`, exception messages, access logs, and MDC for additional leak paths. Affected passwords were reset or forced to change per scope; related sessions/tokens were revoked as needed. Log/trace backend access was restricted and copies handled per retention/incident policies.

After remediation, the team added canary tests covering login success/failure, validation errors, and APM instrumentation. CI collects application logs and test traces and fails if any canary appears. Sensitive DTOs are no longer serialized in logs, while audit events retain sufficient data to track authentication failures without containing passwords.

## 23. Common mistakes in logging implementations

- **Assuming placeholders are safe:** `{}` does not mask secrets.
- **Logging DTOs or records:** `toString()` may include all components.
- **Logging exception messages by default:** libraries may embed URLs, headers, bodies, or credentials.
- **Masking only a `password` field:** tokens, cookies, API keys, and new secret fields still leak.
- **Masking in the SIEM after ingestion:** upstream queues or collectors already received raw secrets.
- **Enabling HTTP body logging globally:** login and key-management endpoints get captured.
- **Capturing all headers:** `Authorization`/`Cookie` get sent to APM.
- **Using URL queries for tokens:** access logs and proxy logs record query strings.
- **Putting secrets in MDC/baggage:** values propagate across multiple logs/spans.
- **Logging password hashes:** enables offline guessing attacks.
- **Using real secrets in tests:** test canaries become valid credentials.
- **Relying solely on CI masking:** encoded/partial values can bypass filters.
- **Deleting logs only in the UI:** archives, exports, backups, and vendor copies remain.
- **Failing to rotate secrets after exposure:** leaked secrets remain usable.
- **Not re-testing after upgrading agents/frameworks:** instrumentation changes may alter capture behavior.

## 24. Checklist for not logging passwords

- [ ] Passwords, passphrases, PINs, OTPs, and recovery codes never appear in any log event.
- [ ] API keys, bearer/refresh tokens, session cookies, and reset tokens are never logged.
- [ ] Private keys, symmetric keys, DEKs, KEKs, plaintext key responses, and recovery shares are never logged.
- [ ] Password hashes/verifiers never appear in logs, traces, or metrics.
- [ ] Never log request DTOs, authentication objects, records, or objects with secret fields.
- [ ] `toString()`, Lombok-generated outputs, and serializations have been audited.
- [ ] Exception messages/stack traces are evaluated; raw requests/bodies/headers are never logged.
- [ ] HTTP access logs record only allowlisted routes/fields; queries and secret headers are excluded.
- [ ] APM/tracing does not capture credential headers, bodies, URL queries, or secret baggage.
- [ ] MDC contains only approved correlation/context fields and is always cleared.
- [ ] CI/CD never echoes secrets and disables shell tracing on sensitive commands.
- [ ] Heap dumps, crash dumps, support bundles, and diagnostic endpoints are protected.
- [ ] Structured audits record actor/action/key reference/outcome without logging key material.
- [ ] Collector redaction is defense-in-depth only; source logging uses allowlists.
- [ ] Canary tests search for secrets across app logs, proxy logs, traces, APM, CI, and test artifacts.
- [ ] Log backends enforce least privilege, MFA, auditing, encryption, and proper retention.
- [ ] Incident runbooks cover revoke/rotate and handling log/backup/vendor copies.
- [ ] All logger, framework, instrumentation, and gateway changes include regression tests.

## 25. Self-check questions

1. Why can logging drastically expand the blast radius when a password is exposed?
2. Which data types besides a `password` field must be treated as secrets?
3. Why should password hashes also never appear in logs?
4. What metadata can audit events record to investigate KMS/HSM operations?
5. Does SLF4J parameterized logging perform automatic redaction?
6. Why can Java records or Lombok `@Data` leak secrets via `toString()`?
7. Why should exception messages and stack traces not be logged indiscriminately by default?
8. Which HTTP headers must be excluded from access logs?
9. Why are URL query strings unsuitable for transmitting tokens?
10. Through what mechanisms can APM/tracing capture secrets?
11. What principles must MDC and baggage follow?
12. Why is allowlisting better than relying solely on regex denylists to hide passwords?
13. In what cases might collector-side redaction happen too late in the pipeline?
14. What key-management-related data can heap dumps and core dumps contain?
15. What does CI/CD masking fail to guarantee?
16. Which outputs must secret canary tests inspect?
17. When a password leaks into logs, why is deleting the log line insufficient?
18. When a private key appears in logs, which key lifecycle steps must be reviewed?
19. How must log backends control access, integrity, and retention?
20. How can key operations be audited thoroughly without logging plaintext keys or payloads?

Keeping passwords out of logs is a requirement spanning the entire data path—from applications to collectors, APM, SIEMs, backups, and support tooling. When systems log only approved metadata, control exceptions/serialization/HTTP instrumentation, test with secret canaries, and execute rotation procedures upon exposure, organizations preserve investigative visibility while avoiding turning logs into stores of credentials and cryptographic keys.
