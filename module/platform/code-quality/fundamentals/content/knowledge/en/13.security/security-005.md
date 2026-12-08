# Protecting Secrets in Code, Configuration, and Error Messages

A system may use HTTPS, complete authentication, and careful access-control checks yet still leak secrets through a single log line:

```java
logger.info("Calling payment provider with token {}", apiToken);
```

Or a single error handler:

```java
return ResponseEntity.internalServerError()
        .body(exception.getMessage());
```

If the exception message contains a database connection string, token, or sensitive data, the API can send it to unauthorized recipients. Secrets can also appear in committed configuration files, Git history, build system logs, or copied configs used in test environments.

In the **Security** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on protecting **secrets** across three commonly overlooked surfaces: **source code, configuration, and error messages**. This connects directly to the module's goal: understanding the properties that make source code **reliable, understandable, and maintainable**. Reliable code does more than perform its function correctly; it also avoids leaking access-granting information through side channels.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish secrets needing protection from public configuration and other sensitive data.
2. Identify secret leakage paths via source code, Git, runtime environments, logs, exceptions, and HTTP responses.
3. Design runtime secret provisioning instead of embedding secrets in code or Git-tracked configuration files.
4. Apply the principle of **least privilege**, usage scoping, rotation, and revocation of credentials.
5. Write Java code with safe public errors that preserve diagnosability without exposing secrets.
6. Design tests and response procedures for when a secret may have been exposed.

## 1. What Is a Secret and Why Classify It?

A **secret** is data that, if known or used by an unauthorized party, can allow them to access resources, impersonate identities, sign requests, or decrypt information. Examples:

| Data Category | Examples | Handling Approach |
| --- | --- | --- |
| **Authentication secrets** | Service passwords, API keys, access tokens, refresh tokens. | Keep out of code, logs, and responses; control read permissions and lifetimes. |
| **Private cryptographic keys** | Private keys for signing JWTs or TLS connections. | Keep in an appropriate key/secret management system, restrict usage rights, and support rotation. |
| **Credential-bearing connection info** | Database URLs with username/password, integration connection strings. | Separate credentials from non-sensitive configuration whenever possible. |
| **Regular configuration** | Timeouts, retry counts, feature names, public endpoints. | Can live in controlled configuration; not secret by default. |
| **Sensitive data** | Government ID numbers, addresses, customer profiles, personal data. | Protect via access controls and data minimization, even though they are not authentication "secrets." |

A **secret reference** like `billing-api-token` is a **name used to look up a secret**, not the secret value itself. Storing reference names in configuration is usually safer than storing values; however, resource names or internal endpoints may still need restricted disclosure depending on deployment context.

Not every string named `token` is a secret. For instance, a public request identifier and an authenticating access token serve different roles. Classify by **harm upon disclosure**, not solely by variable name.

### A Secret Has a Lifecycle

```mermaid
flowchart LR
    A["Create / issue secret"] --> B["Controlled storage"]
    B --> C["Provide to authorized workload"]
    C --> D["Use for permitted purpose"]
    D --> E["Rotate / expire"]
    E --> F["Revoke and delete old copy"]
```

Every stage carries risk. Hiding values from a repository is not enough if a process permitted to read the secret prints it to logs, or if a token is issued overly broad permissions and never expires.

## 2. Mapping the Path of a Secret

Consider a Java service calling a payment API using an access token. The token value crosses multiple boundaries:

```text
Secret issuance system
         |
         v
Secret manager / deployment environment
         |
         v
Java process (memory)
         |
         v
HTTP client builds Authorization header
         |
         v
Trusted provider over secure channel
```

Unwanted side branches can include:

```text
source code -------> Git history / code review / fork
configuration -----> CI log / artifact / backup
HTTP client -------> debug log / proxy / tracing header
exception --------> server log / API error response
process memory ----> heap dump / debugger / crash report
```

Each branch is a **potential leakage surface**. When reviewing code, do not only scan `.java` files for password literals; ask where values are passed and which tools might automatically record them.

### Brief Threat Model

For each secret, answer:

1. What permissions does the secret grant, and to which systems?
2. Which components or people genuinely need access?
3. How is the secret created, fetched, held in memory, and transmitted?
4. Which logs, exceptions, metrics, traces, build files, or backups could capture that value?
5. If the secret leaks, how long does it take to revoke and issue a replacement?

A leaked token that can only **read prices** generally has different impact from one that can **transfer funds**. Scope of privileges, lifetime, and revocation capability matter just as much as storage location.

## 3. Do Not Embed Secrets in Source Code

An obvious anti-pattern:

```java
// UNSAFE example: string below is purely illustrative dummy data.
final class PaymentClient {
    private static final String API_TOKEN = "DEMO-DO-NOT-USE";
}
```

Whether the value is real or replaced with a demo placeholder in an article, this structure shows the risk: a real secret can be copied into source, committed, compiled into bytecode, replicated via forks, and remain in Git history even after the current line of code is deleted.

Common "obfuscation" tricks fail to fix the root issue:

- **Renaming variables** from `password` to `p` does not protect the value.
- **Base64** is representational encoding, not encryption; anyone reading the source can decode it.
- **Splitting strings into pieces** and concatenating at runtime still leaves all components in source.
- **Putting values in `.env` and adding `.gitignore`** helps prevent future commits if the file is not yet tracked by Git, yet does not erase previously committed copies; nor does it prevent copying, file reads, or process-level leaks.
- **Switching to a private repository** only narrows access if permissions are properly configured; it does not solve code using over-privileged secrets or logging them.

### What Should Configuration Store?

A Git-tracked configuration file can hold reference names and non-sensitive settings:

```yaml
billing:
  base-url: https://api.example.invalid
  connect-timeout-ms: 2000
  secret-reference: billing-api-token
```

`api.example.invalid` is an example host, not a real endpoint. The configuration **contains no** token. The deployment environment is responsible for mapping `billing-api-token` to the secret issued to the right workload.

When configuration is resolved dynamically at runtime, a useful principle is: **an application artifact can run across multiple environments without bundling environment-specific secrets inside the artifact**. The runtime environment supplies workload identity, secret lookup permissions, and environment-appropriate parameters.

## 4. Providing Secrets to the Application at Runtime

Several mechanisms exist:

| Delivery Method | Suitable When | Risks / Limitations |
| --- | --- | --- |
| **Secret manager / key-management service** | Multiple environments, auditing, access control, rotation needed. | Requires configuring workload identity, access rights, and failure handling when the service is unavailable. |
| **Environment variables** | Simple environments, containers, deployment platform integration. | Can leak via environment dumps, crash dumps, diagnostic tools, or users able to inspect process environments. |
| **Controlled mounted secret files** | Platform delivers secrets via volumes/files, app reads locally. | Requires file permissions, lifecycle handling, refresh mechanisms, and avoiding copying to other disk paths. |
| **Workload identity / short-lived tokens** | Infrastructure supports machine-to-machine auth without long-lived passwords. | Requires managing permissions, audience restrictions, and proper token renewal. |

A secret manager reduces long-term secret storage inside the application, yet **does not exempt the code from protecting the secret once loaded into memory**. If code prints the token to the console, no matter how secure the provider is, it will not help.

### Avoid Defaulting to Real Secrets

Do not write:

```java
// UNSAFE: uses a fallback value when configuration is missing.
String apiToken = System.getenv()
        .getOrDefault("BILLING_API_TOKEN", "DEMO-DO-NOT-USE");
```

Here the fallback string is fake, yet if a real application leaves a shared token as its default, an unconfigured environment can call external systems with unintended privileges. **Fail closed**: missing a required secret must trigger a configuration error or prevent the dependent feature from starting.

For a simple application, illustrating reading from environment variables:

```java
final class EnvSecrets implements SecretProvider {
    @Override
    public String require(String reference) {
        if (!"billing-api-token".equals(reference)) {
            throw new IllegalArgumentException("Unknown secret reference");
        }
        String value = System.getenv("BILLING_API_TOKEN");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Required billing credential is unavailable");
        }
        return value;
    }
}
```

`SecretProvider` is an interface defined in the next example. This snippet only illustrates **fetching a secret at runtime**, not claiming environment variables are the safest mechanism for every system. In production, `EnvSecrets` can be swapped for a secret manager adapter without changing the API-calling policy.

## 5. Java: Avoid Keeping Secrets in Easily Printed Data Objects

Java `record`s auto-generate `toString()` containing their components. If a record directly holds an API token, logging the object can leak the token without the caller realizing it.

```java
// Do not store secrets directly in DTOs that may be logged.
record BillingConfig(String endpoint, String apiToken) {}

// A call like this could print apiToken:
// logger.info("Billing config: {}", config);
```

Instead, store a **reference** in business configuration:

```java
import java.net.URI;
import java.util.Objects;

record BillingConfig(URI endpoint, String secretReference) {
    public BillingConfig {
        Objects.requireNonNull(endpoint, "endpoint");
        if (!"https".equalsIgnoreCase(endpoint.getScheme())) {
            throw new IllegalArgumentException(
                    "Billing endpoint must use HTTPS");
        }
        if (secretReference == null || secretReference.isBlank()) {
            throw new IllegalArgumentException(
                    "Secret reference is required");
        }
    }
}
```

This improves both logging surface and separation of concerns: `BillingConfig` holds only the destination and reference name, while secret provisioning lives in another component. **Do not assume every configuration object's `toString()` is safe just because this record lacks a token**: endpoints, resource names, and metadata can also be sensitive in some environments.

### Secret Provider Interface

```java
interface SecretProvider {
    String require(String reference);
}
```

With this small interface, callers only state "I need a secret by name," decoupled from how it is supplied (env, file, or secret manager). This separation also clarifies **the exact point where secrets enter application memory**.

### `String` and Clearing Memory

In Java, `String` is immutable and cannot be wiped in place. A `char[]` can be overwritten after use, yet that **does not guarantee all copies vanish**: libraries can convert it to a `String`, copy it on the heap, or retain it in native buffers. Many Java HTTP APIs require header values as `String`.

Therefore, avoid claiming "using `char[]` solves memory secrecy." Choose safe APIs, limit credential lifetime and scope, avoid arbitrary logging/dumps, protect debugging privileges, and prefer short-lived tokens when supported by the platform.

## 6. Separating Secret Usage from Public Errors

The following example focuses on how a Java HTTP client uses a token **without putting the token into exceptions or API messages**. All types in the example are hypothetical: the endpoint is configured by trusted deployment owners; the provider accepts bearer tokens in the `Authorization` header; the invoice submission call holds appropriate permissions.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Objects;

final class BillingGateway {
    private final HttpClient client;
    private final BillingConfig config;
    private final SecretProvider secrets;

    BillingGateway(
            HttpClient client,
            BillingConfig config,
            SecretProvider secrets) {
        this.client = Objects.requireNonNull(client);
        this.config = Objects.requireNonNull(config);
        this.secrets = Objects.requireNonNull(secrets);
    }

    void submitInvoice(String invoiceJson) {
        if (invoiceJson == null || invoiceJson.isBlank()) {
            throw new IllegalArgumentException("Invoice payload is required");
        }

        String token = secrets.require(config.secretReference());
        if (token == null || token.isBlank()) {
            throw new IllegalStateException(
                    "Required billing credential is unavailable");
        }

        HttpRequest request = HttpRequest.newBuilder(config.endpoint())
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Authorization", "Bearer " + token)
                .POST(HttpRequest.BodyPublishers.ofString(
                        invoiceJson, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            if (response.statusCode() < 200
                    || response.statusCode() >= 300) {
                throw new BillingFailure("BILLING_UPSTREAM_REJECTED");
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new BillingFailure("BILLING_INTERRUPTED");
        } catch (IOException io) {
            throw new BillingFailure("BILLING_UNAVAILABLE");
        }
    }
}

final class BillingFailure extends RuntimeException {
    BillingFailure(String stableCode) {
        super(stableCode);
    }
}
```

Key points to note:

- `BillingGateway` **contains no literal token**. It retrieves the secret from `SecretProvider` at execution time.
- It does not call `logger.info(request.toString())`, does not log the `Authorization` header, and does not log invoice JSON if it contains sensitive data.
- When HTTP fails, errors are represented with **stable codes**, rather than passing raw provider response bodies or full `IOException` messages back to the client.
- `HttpResponse.BodyHandlers.discarding()` avoids storing unnecessary response content in the example, though production code may need to parse receipts **per contract**; do not discard responses when outcomes must be verified.
- On interruption, the thread's interrupt flag is restored before throwing the business failure.

**Security and reliability limitations:** this example does not yet configure an allowed-host list, redirect restrictions, infrastructure-specific certificate validation, connection timeouts, idempotency for POST, or detailed response handling. HTTPS protects data in transit when properly verified, yet tokens can still be sent to an untrusted party if `endpoint` is misconfigured or altered by an unauthorized person. Production requires controlling config sources, target hosts, and outbound permissions; checking only the `https` scheme is **insufficient** to stop sending secrets to an attacker-controlled server.

### Do Not Embed Secrets in URLs

Avoid patterns like:

```text
https://api.example.invalid/charge?apiKey=DEMO-DO-NOT-USE
```

This is a dummy URL. Query strings readily appear in access logs, proxy logs, request histories, traces, and monitoring tools. When supported by the provider, use published authentication methods like the `Authorization` header and ensure intermediaries do not log sensitive headers. Do not arbitrarily alter auth mechanisms if a provider requires another protocol; in that case, explicitly evaluate risks and compensating controls.

## 7. Public Error Messages Must Not Leak Internal Details

A user-facing error message should tell callers whether their request succeeded, **without** revealing tokens, passwords, SQL queries, internal file paths, or full stack traces.

Unsafe example:

```java
// UNSAFE: response may contain messages from DB, SDK,
// proxies, or externally controlled providers.
catch (Exception error) {
    return error.getMessage();
}
```

An API should use **stable error codes and preselected messages**, such as:

```json
{
  "code": "UPSTREAM_UNAVAILABLE",
  "message": "Unable to process the request right now.",
  "requestId": "req-8f52"
}
```

`requestId` must be generated or format-validated by the application or trusted infrastructure; never take an unverified client-supplied string verbatim into logs or responses as a verified ID.

### Java Example Separating Internal Errors from Public Output

```java
record ApiError(String code, String message, String requestId) {}

final class PublicErrorMapper {
    private PublicErrorMapper() {}

    static ApiError map(Throwable error, String requestId) {
        if (error instanceof IllegalArgumentException) {
            return new ApiError(
                    "INVALID_REQUEST",
                    "Invalid request data.",
                    requestId);
        }

        if (error instanceof BillingFailure) {
            return new ApiError(
                    "UPSTREAM_UNAVAILABLE",
                    "Unable to process the request right now.",
                    requestId);
        }

        return new ApiError(
                "INTERNAL_ERROR",
                "An error occurred during processing.",
                requestId);
    }
}
```

This is an **error-content mapping example**, not a complete controller. The web layer must pick HTTP statuses and response structures matching the contract, e.g., `400` for invalid input, `502` or `503` for upstream failures as appropriate, and `500` for internal errors. Security, authentication, and authorization failures must have dedicated branches: never lump `401`, `403`, or "not found" into infrastructure errors by default.

**Never return `error.getMessage()` of an arbitrary exception externally.** Messages may contain:

- Hosts, usernames, DB connection strings, or local file paths.
- URLs with query strings holding keys or session info.
- Table names, SQL structures, network configurations.
- Request/response fragments echoed from providers or users.
- Secret values interpolated into strings by another component.

Mapping to fixed codes also keeps APIs maintainable: callers handle `code` instead of parsing error prose that changes across library versions.

### Balancing Concealment and Diagnostics

Omitting stack traces from client responses does not mean eliminating debugging capability. Separate two channels:

| Channel | Should Contain | Should Avoid |
| --- | --- | --- |
| **API response** | Public error code, friendly message, request ID. | Secrets, stack traces, SQL queries, raw SDK messages. |
| **Application logs** | Request ID, operation type, internal error code, timestamp, outcome. | Tokens, passwords, unnecessary personal data, full requests/headers. |
| **Traces/metrics** | Operation name, duration, error category, controlled correlation IDs. | Secrets as tags/attributes, sensitive payloads, overly high-cardinality data. |
| **Restricted-access diagnostic store** | Technical details needed for remediation, time-bounded retention. | Any secret data not genuinely needed; must also enforce access control and review. |

Many loggers support logging exceptions with stack traces. That helps debugging, yet **stack traces cannot be assumed harmless by default**: exception messages, causes, and suppressed exceptions can carry sensitive data. When logging raw exceptions, enforce appropriate filtering and access controls; at certain integration boundaries, logging only categorized error types and correlation IDs is safer.

## 8. Log by Allowlist, Not Just String Redaction

A dangerous practice is logging entire objects and trying to mask tokens via string replacement:

```java
// Do not treat this as a strong enough protection:
String safe = rawMessage.replace(apiToken, "[REDACTED]");
logger.info(safe);
```

Variants of a secret can appear after URL encoding, Base64, truncation, prefixing, or framework transformations. If `apiToken` is empty, string replacement can also behave unexpectedly. **Pattern redaction is a supplementary defense**, not a substitute for avoiding logging sensitive data in the first place.

Prefer building logs from **explicitly chosen safe fields**:

```java
// requestId and operation are generated/controlled by the application.
logger.info(
        "Billing call result: operation={}, outcome={}, requestId={}",
        "submitInvoice", "UPSTREAM_UNAVAILABLE", requestId);
```

Do not automatically pass `request`, `response`, `config`, `headers`, or `exception` objects to logs just for extra context. When HTTP details are required, use a filter defining an **allowlist of permitted headers** and refuse to log `Authorization`, `Cookie`, `Set-Cookie`, and other credential-bearing headers.

### User-Supplied Data Also Carries Log Injection Risk

A user-sent string can contain newlines or content that makes logs hard to parse. Log only genuinely necessary fields, limit length, use structured logging, and encode/normalize appropriately for the log format. Never place untrusted error messages or arbitrary user IDs directly where they control log structure.

## 9. Access Control, Lifetimes, and Secret Rotation

No secret-storage mechanism limits leak damage as effectively as **granting minimal privileges and adequate lifetimes**.

### Principle of Least Privilege

For example, a service that only needs to submit invoices to a provider:

- Issue credentials with only the corresponding permission; never use an admin token with blanket privileges.
- Separate credentials across development, testing, and production.
- Separate credentials across workloads or data domains needing distinct permissions.
- Allow only the workload calling the provider to read the secret.
- Prevent routine build pipelines from automatically accessing production secrets when jobs do not need them.

Treat secret-manager access permissions and permissions **granted by the secret itself** as two separate layers. Blocking secret reads does not replace narrowing a token's permissions once that token is leaked.

### Rotation

Illustrative procedure:

1. Create a new credential with equivalent least privilege.
2. Deliver the new credential to the workload via a secure channel.
3. Switch the workload to the new credential and verify required operations still work.
4. Revoke the old credential and verify no dependencies remain.
5. Document outcomes and execution steps for next time.

Not every provider supports **two concurrently valid credentials**; if unsupported, plan switchover windows and acceptable downtime. Secret managers or apps may also cache values: if an app only reads at startup, rotation will not take effect until reload/restart. The model must specify refresh behavior and expiration handling for old values.

### Runtime Environment Constraints

When using mounted files, restrict OS-level read permissions and avoid accidentally bundling files into artifacts or unprotected backups. When using environment variables, avoid printing the full environment in debug commands or sending crash reports externally. In CI/CD tools, minimize how long jobs can access secrets and **never print secret variables** even when masking features exist.

## 10. Testing Against Secret Leakage

Security tests can verify the **no sensitive data disclosed** contract alongside functional tests.

### 10.1. Testing Public Errors with Fake Values

JUnit 5 example for `PublicErrorMapper`:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class PublicErrorMapperTest {
    private static final String FAKE_SECRET =
            "FAKE-TEST-TOKEN-NOT-VALID";

    @Test
    void neverReturnsInternalExceptionMessageToCaller() {
        RuntimeException internal = new RuntimeException(
                "Authorization header: Bearer " + FAKE_SECRET);

        ApiError response = PublicErrorMapper.map(
                internal, "req-test-01");

        assertEquals("INTERNAL_ERROR", response.code());
        assertEquals("req-test-01", response.requestId());
        assertFalse(response.message().contains(FAKE_SECRET));
        assertFalse(response.message().contains("Authorization"));
    }

    @Test
    void translatesKnownFailureToStablePublicCode() {
        ApiError response = PublicErrorMapper.map(
                new BillingFailure("BILLING_UPSTREAM_REJECTED"),
                "req-test-02");

        assertEquals("UPSTREAM_UNAVAILABLE", response.code());
        assertFalse(response.message().contains("BILLING_UPSTREAM"));
    }
}
```

The test uses a **completely fake credential**, never pulling real secrets from the environment. It checks only one channel: `ApiError` contents. For stronger evidence, also test **HTTP serialization**: real JSON responses have safe fields, proper status codes, and do not leak stack traces or root exceptions.

### 10.2. Testing Logs and Tracing

In integration tests, attach a fake logger sink/appender or log-capture utility, trigger error scenarios, and verify:

```text
Given fake token "FAKE-TEST-TOKEN-NOT-VALID"
When  provider returns an error or throws an exception containing the fake token
Then  public response does not contain the fake token
And   application logs do not contain the fake token
And   traces do not contain the fake token
And   requestId and error code remain present for investigation
```

Never use production credentials in leak tests. Clearly marked fake tokens can serve as **canaries** in test environments to catch unexpected data writes.

A clean log in one scenario does not prove all error paths are safe. Test diverse failure points: missing-secret config errors, HTTP timeouts, provider `4xx/5xx` responses, response parsing errors, exceptions with causes, and malformed inputs.

### 10.3. Repository and Pipeline Checks

Include multiple check layers:

| Mechanism | Purpose | Limitations |
| --- | --- | --- |
| **Pre-commit/PR secret scanning** | Detect tokens, keys, and credential patterns potentially entering source. | Has false positives/negatives; misses custom or transformed secrets. |
| **Git history and artifact audits** | Find data previously committed or packaged. | Deleting current files does not remove copies and history elsewhere. |
| **Response/log/tracing tests** | Catch runtime leakage paths. | Covers only tested scenarios. |
| **Access permission audits** | Verify workloads read only required secrets. | Must be re-run when environments and roles change. |
| **Rotation and revocation drills** | Ensure credentials can be replaced during incidents. | Depends on providers and secret-consuming workloads. |

Secret scanning should run before changes are released, yet does not replace access controls. A secret committed and flagged by a tool must be **revoked/rotated**, not just deleted from the offending line.

## 11. What to Do If a Secret Is Suspected Exposed?

Suppose a developer discovers a real access token in a repository or staging logs. Appropriate steps depend on privilege level and exposure channel, yet typically follow this priority order:

1. **Contain spread:** never copy the token into new issues, chat, docs, or bug reports; restrict read access to exposed locations.
2. **Notify per the organization's incident response process**; identify the credential owner and affected system scope.
3. **Revoke or rotate the credential** as promptly as risk warrants, updating active workloads needing continued operation.
4. **Review scope and signs of anomalous use:** what permissions did the token hold, which repositories, artifacts, logs, caches, or backups saw it, and was there unauthorized access?
5. **Clean up leaked locations:** remove from config, logs/artifacts/copies following evidence-retention procedures; if rewriting Git history is needed, coordinate with repository admins since rewrites impact other contributors.
6. **Fix root causes and add test guardrails:** eliminate hardcoding, stop logging headers, filter exceptions, and add scans and tests.

**Crucially:** deleting the latest commit, adding `.gitignore`, or purging logs **does not invalidate an old token**. When exposure is possible, evaluate and execute **revoke/rotate** according to urgency and incident policy.

## 12. Common Mistakes

**"Keeping tokens in `.env` files is completely safe."** Uncommitted files can still be backed up, misread, synced, or printed in logs. File permissions, deployment separation, and credential lifecycles are still needed.

**"Base64 encoding stops anyone from reading the secret."** Base64 provides zero security; anyone with the string can decode it.

**"A secret manager prevents all leaks automatically."** An application that fetches a secret and logs entire headers still exposes it. Secret managers protect issuance and storage; code must control usage flows.

**"Exceptions stay on the server, so logging them verbatim is fine."** Server logs may export to monitoring systems, dashboards, or external support teams. Messages from libraries or providers can include sensitive data.

**"Detailed errors help users fix issues."** Users need error codes and actionable guidance—not file paths, passwords, stack traces, or internal structures.

**"Redacting one token string is enough."** Secrets can appear in transformed forms or inside other payloads. Building logs from allowlists and minimizing logged data upfront is safer.

**"HTTPS is enough to send tokens."** HTTPS requires validating the right endpoint; if an untrusted party controls the URL, the app can still send credentials to the wrong destination over an encrypted connection.

**"As long as tokens work, broader permissions are convenient."** Broad permissions amplify leak impact. Grant only necessary actions, resources, and lifetimes.

**"Removing the secret from Git finishes the job."** History and copies may persist; the credential must be considered for revocation and impact investigation.

## 13. Practical Checklist When Adding a Credentialed Integration

1. **Classify the secret and permission scope.** What is the token for, what permissions are truly needed, and can it expire or be revoked?
2. **Choose a secret source.** Prefer centralized management / appropriate workload identity; separate references from values.
3. **Never place secrets in code, Git-tracked config, artifacts, or default fallbacks.** Ensure the application fails safely when secrets are missing.
4. **Restrict usage points.** Which component may fetch the token, which endpoints may receive it, and what protocols need protection?
5. **Design logs and error messages.** Build responses with fixed error codes; log allowlisted fields and correlation IDs; never forward raw exception messages or headers externally.
6. **Test with fake secrets.** Cover happy paths, misconfiguration, timeouts, provider errors, response serialization, and logs/traces.
7. **Add pipeline checks.** Secret scanning, CI access controls, artifact management, and backup policies.
8. **Prepare rotation and incident response.** Know how to swap/revoke tokens, refresh config, investigate anomalous usage, and update dependent workloads.
9. **Review periodically.** Permissions, lifetimes, and where secrets appear can drift as features, providers, and runtime environments evolve.

## 14. Self-Check Questions

**Question 1.** A real token was committed to Git, then the developer removed the line and added `.env` to `.gitignore`. Is the secret safe now?

*Hint:* No. Git history and copies may still hold the token. Assess exposure, revoke/rotate the token, and fix release workflows.

**Question 2.** Why should you not return `exception.getMessage()` to clients even when most errors contain harmless English sentences?

*Hint:* Rare failure paths can include URLs, SQL, tokens, or sensitive data from SDKs/DBs/providers. Use controlled error codes and public messages.

**Question 3.** Does moving a token from source code to an environment variable eliminate all risks?

*Hint:* No. Environment variables can still be read by privileged processes/users, printed in debug output, or captured in dumps. Provisioning, permissions, and usage points must still be controlled.

**Question 4.** A gateway sends an `Authorization` header over HTTPS, but takes the endpoint directly from the user's request. What is the problem?

*Hint:* HTTPS does not guarantee the endpoint is trusted. Restrict/control allowed hosts and config sources to avoid sending credentials to unauthorized destinations.

**Question 5.** If the API returns safe error messages while logs still record the access token, is the issue solved?

*Hint:* No. Logs are also a dissemination channel. Testing and allowlist/redaction policies are required across loggers, traces, and collection pipelines.

**Question 6.** A secret manager supports automatic rotation, yet the application only reads the secret at startup and caches it forever. What risk remains?

*Hint:* The application may continue using an old token after expiration/revocation. Refresh or controlled restart mechanisms and rotation testing are needed.

## Key Takeaways

- **Secrets must be protected across their entire path**, from issuance, config files, and memory through HTTP clients, logs, error responses, and operational copies.
- **No hardcoding, no committing, no secrets in sample configs or fallbacks.** Store references and supply values at runtime via appropriate channels.
- **Separate public errors from internal diagnostics.** APIs use stable error codes; logging/tracing follows allowlists and read-access restrictions.
- **HTTPS must be paired with verified endpoints and least privilege.** Tokens should never appear in URLs, logs, or auto-printed data structures.
- **Rotation, revocation, and leak testing** are part of system design, not after-incident chores.

**Review question to ask:** "If someone could view this source code, artifact, log, or error message, could they extract information granting access to the system? If yes, at which boundary must we change how that information is provisioned, used, or disclosed?"
