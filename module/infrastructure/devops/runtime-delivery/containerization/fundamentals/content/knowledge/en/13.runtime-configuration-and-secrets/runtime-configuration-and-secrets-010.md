# Runtime Configuration and Sensitive Information Management

## Validating Required Configuration at Startup Without Logging Secrets

Applications running in containers typically receive configuration from environment variables, mounted files, secret managers, or orchestration platforms. Before accepting traffic, the application must verify that required values are present, properly formatted, and usable. If an endpoint is missing, a port is invalid, a secret file is unreadable, or credentials are invalid, the application should stop starting with a message clear enough for operations to act on.

Validation must protect sensitive values. Logs should report **which configuration key** has an issue and **what type of error** occurred, without writing passwords, tokens, private keys, credential-bearing connection strings, or secret file contents. Never print the entire environment, configuration objects, or exceptions that might include input values.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Startup configuration validation connects directly to how containers receive environments, mount secrets, report readiness status, and get restarted when processes exit.

### 1. Why Validate Configuration Before Serving Traffic?

An application may launch its process successfully yet still be unable to work if configuration is missing. Examples:

- An API lacks `DATABASE_HOST` or `DATABASE_URL` and cannot connect to the database.
- A worker lacks a queue endpoint or queue name to process.
- A payment service lacks an API token or its token file was not mounted.
- A server receives `PORT=abc` or a port outside the valid range.
- A TLS client cannot find the required certificate/key.
- Two configuration options conflict, such as enabling TLS without providing a certificate path.

If the application continues running and discovers the error only when the first request arrives, the system might place a non-functional instance into the load balancer, causing partial failures and slowing diagnosis. Early checks enable failing fast: catching bad configuration during startup, exiting with a non-zero exit code, and letting the deployment system mark the instance not ready.

Not every failure should immediately terminate the process. Missing or invalid static configuration usually requires fixing before running. A temporarily unresponsive dependency may warrant bounded retries or holding readiness false, depending on architecture. Distinguish unrecoverable configuration errors from recoverable dependency outages.

### 2. Classifying Configuration Before Checking

Not all variables have the same requirement level or sensitivity. Establish a clear configuration schema:

| Category | Examples | Handling |
|---|---|---|
| Required, non-sensitive | `APP_ENV`, `DATABASE_HOST`, `HTTP_PORT` | Check presence, non-empty, valid format, and range |
| Required, sensitive | `PAYMENT_API_TOKEN`, `DB_PASSWORD`, private key | Check provisioning source, readability, and format; never log values |
| Optional with defaults | `LOG_LEVEL`, `HTTP_PORT` if a valid default exists | Apply intentional defaults; document clearly |
| Feature-conditional | `SMTP_HOST` when email is enabled | Required only when the corresponding feature is enabled |
| Cross-field configuration | `TLS_ENABLED` and certificate path | Validate conditional constraints across multiple fields |

Distinguish "unset", "empty string", "whitespace-only", "invalid format", and "source inaccessible". These states have different remedies.

### 3. Startup Configuration Validation Workflow

A practical workflow can be divided into steps:

1. **Load configuration:** read defaults, environment, mounted files, or secret providers according to the defined precedence order.
2. **Check required fields:** detect keys that are missing, null, empty, or whitespace-only.
3. **Controlled normalization:** trim whitespace or normalize casing only on fields permitted by the schema; never alter secrets arbitrarily.
4. **Parse data types:** parse ports, booleans, durations, URIs, enums, and counts into concrete types.
5. **Validate constraints:** verify ranges, formats, allowlists, and cross-field relationships.
6. **Verify secret sources:** ensure files exist, are readable, and non-empty; secret providers return data per contract.
7. **Verify essential dependencies:** if startup requires verifying connectivity or credentials, run a minimal handshake with timeouts and sanitized logs.
8. **Publish status:** mark the application ready only once required checks complete.

```mermaid
flowchart TD
    A[Container starts] --> B[Load config and secret sources]
    B --> C{All required fields present?}
    C -->|No| X[Log key + error type, without value]
    X --> E[Exit with error code]
    C -->|Yes| D[Parse types and check constraints]
    D --> F{Config valid?}
    F -->|No| X
    F -->|Yes| G[Check required secrets/dependencies]
    G --> H{Checks succeed?}
    H -->|Config/credential error| X
    H -->|Transient dependency error| R[Bounded retry or remain Not Ready]
    R --> G
    H -->|Yes| I[Start listener and mark Ready]
```

Validation should occur before the application accepts traffic. For web servers, run validation during application context initialization or prior to starting the listener. When using frameworks with their own lifecycles, determine exactly when validation runs; a callback after the server already accepts requests is too late for required configuration.

### 4. Fail Fast, but Keep Error Messages Safe

When configuration is invalid, messages should identify the key and cause to the necessary level:

```text
startup configuration validation failed
property=PAYMENT_API_TOKEN
reason=required value is missing
```

Or:

```text
startup configuration validation failed
property=HTTP_PORT
reason=must be an integer between 1 and 65535
```

Never log content such as:

```text
PAYMENT_API_TOKEN=sk_live_...
Database connection failed for jdbc:postgresql://user:password@db/ledger
Invalid secret value: <entire token>
```

A good error indicates which variable needs fixing, in which configuration source, and why validation failed, without echoing input data. Using stable error codes such as `CONFIG_REQUIRED_MISSING`, `CONFIG_FORMAT_INVALID`, and `SECRET_FILE_UNREADABLE` helps dashboards and alerts categorize incidents without needing secret values.

If the application throws exceptions from parser libraries or clients, inspect exception contents before logging. Some exceptions include URIs, headers, payloads, or rejected values. Log only sanitized information; never automatically log full exceptions/causes without knowing whether they contain secrets.

### 5. Checking Required Variables in a Shell Entrypoint

An entrypoint script can check required variables before executing the main process. Example:

```sh
#!/bin/sh
set -eu

fail() {
  printf '%s\n' "startup configuration error: $1" >&2
  exit 78
}

# Check presence only; never print variable values.
case "${APP_ENV:-}" in
  *[![:space:]]*) ;;
  *) fail "APP_ENV is required" ;;
esac

case "${DATABASE_HOST:-}" in
  *[![:space:]]*) ;;
  *) fail "DATABASE_HOST is required" ;;
esac

case "${PAYMENT_TOKEN_FILE:-}" in
  *[![:space:]]*) ;;
  *) fail "PAYMENT_TOKEN_FILE is required" ;;
esac

if [ ! -r "$PAYMENT_TOKEN_FILE" ]; then
  fail "payment token file is not readable"
fi

if [ ! -s "$PAYMENT_TOKEN_FILE" ]; then
  fail "payment token file is empty"
fi

HTTP_PORT=${HTTP_PORT:-8080}
case "$HTTP_PORT" in
  ''|*[!0-9]*) fail "HTTP_PORT must contain digits only" ;;
esac

if [ "$HTTP_PORT" -lt 1 ] || [ "$HTTP_PORT" -gt 65535 ]; then
  fail "HTTP_PORT must be between 1 and 65535"
fi

exec /app/server
```

The script verifies the existence and readability of the secret file without using `cat`, `echo`, or `set -x` to print contents. The application still must read and validate the secret format according to its protocol. For ports, verify numeric digits and valid bounds before launching the server.

`exec` replaces the shell with the application process so the main process receives signals cleanly from the runtime. Never enable `set -x` in production entrypoints because the shell can log expanded commands, including secret values passed via arguments.

Do not rely on shell checks as the sole validation for all configuration. Semantic validation such as URIs, certificates, credentials, and cross-field constraints usually belongs inside the application, since the application knows its exact schema.

### 6. Configuration Validation Example in Spring Boot

With Spring Boot, you can create an eager bean to validate configuration when the application context initializes. The example below reads required properties, validates the URI and port, and emits messages containing only property names and error categories:

```java
import java.net.URI;
import java.util.Set;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public final class StartupConfigurationValidator {
    private static final Set<String> DATABASE_SCHEMES =
            Set.of("postgres", "postgresql");

    public StartupConfigurationValidator(Environment environment) {
        String databaseUrl = required(environment, "APP_DATABASE_URL");
        validateDatabaseUrl(databaseUrl);

        // Verify presence only; never include the token in messages or logs.
        required(environment, "PAYMENT_API_TOKEN");

        String rawPort = environment.getProperty("SERVER_PORT", "8080");
        validatePort(rawPort);
    }

    private static String required(Environment environment, String key) {
        String value = environment.getProperty(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Invalid startup configuration: " + key + " is required");
        }
        return value;
    }

    private static void validateDatabaseUrl(String value) {
        try {
            URI uri = URI.create(value);
            if (!DATABASE_SCHEMES.contains(uri.getScheme()) || uri.getHost() == null) {
                throw new IllegalStateException(
                        "Invalid startup configuration: APP_DATABASE_URL has invalid format");
            }
        } catch (IllegalArgumentException ex) {
            // Do not append ex.getMessage() or value to the error as they may contain the URL.
            throw new IllegalStateException(
                    "Invalid startup configuration: APP_DATABASE_URL has invalid format");
        }
    }

    private static void validatePort(String rawPort) {
        final int port;
        try {
            port = Integer.parseInt(rawPort);
        } catch (NumberFormatException ex) {
            throw new IllegalStateException(
                    "Invalid startup configuration: SERVER_PORT must be an integer");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalStateException(
                    "Invalid startup configuration: SERVER_PORT is out of range");
        }
    }
}
```

This bean is instantiated while building the application context; if configuration is invalid, the application will not complete normal startup. Ensure the bean is not configured as lazy if the goal is immediate startup validation.

This example demonstrates basic presence and format checks only. `APP_DATABASE_URL` may contain userinfo if the design permits; in real systems, consider separating host/database name from username/password and retrieving credentials from a secret provider. Never log `databaseUrl`, avoid calling `toString()` on config objects holding secrets, and never append values to exceptions.

If using `@ConfigurationProperties` with Bean Validation, default framework error messages can display field names, rejected values, or binding details depending on version and error type. For sensitive properties, test actual output, customize messages/handlers to strip rejected values, and ensure loggers do not record input values.

### 7. Validating Secret Files Without Printing Secrets

In containers, secrets are commonly mounted as files. The application can receive the path via a non-sensitive variable such as `PAYMENT_TOKEN_FILE=/run/secrets/payment_token`, then read the file contents.

Safe workflow:

1. Verify the variable holding the secret file path is configured.
2. Verify the file exists and the process has read permission.
3. Verify the file is non-empty.
4. Read the secret into memory via an appropriate API and check required formatting.
5. Never write the contents, partial contents, or encoded values to logs.
6. Never include secrets in `toString()`, exception messages, metric labels, or trace attributes.

Java example reading a secret file:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class SecretFileReader {
    static String readRequiredSecret(Path path, String propertyName) {
        if (!Files.isRegularFile(path) || !Files.isReadable(path)) {
            throw new IllegalStateException(
                    propertyName + " must point to a readable secret file");
        }

        try {
            String value = Files.readString(path);
            if (value.isBlank()) {
                throw new IllegalStateException(propertyName + " secret file is empty");
            }
            return value;
        } catch (IOException ex) {
            // Do not log sensitive paths or exception messages.
            throw new IllegalStateException(propertyName + " secret file cannot be read");
        }
    }
}
```

The example preserves trailing newlines if the secret source writes files with newlines. For tokens or passwords, agree on file formatting and newline stripping per the secret provider's contract; never call `trim()` indiscriminately if whitespace can be a valid part of the secret.

In Java, `String` is immutable, so memory erasure immediately after use cannot be guaranteed. Where high security is required, minimize copies, scope, and lifetime of secrets; use APIs supporting overwriteable buffers when appropriate, while understanding that the garbage collector and runtime still affect physical erasure.

### 8. Verifying That Credentials Are Actually Valid

A present and non-empty secret does not prove the credential is valid. Validation can be split into two tiers:

- **Local validation:** verify the secret source is readable, non-empty, formatted per contract, certificates parse properly, or private keys match certificates.
- **Remote validation:** perform a minimal authentication request to the target service to confirm the credential is accepted and holds required scopes.

Remote validation requires timeouts, bounded retries, and error classification. HTTP `401`/`403` may indicate wrong credentials or insufficient permissions; timeout/DNS/connection refused may be transient network errors. Never log `Authorization` headers, cookies, sensitive request bodies, query URLs containing tokens, or response bodies with secret info.

Safe log example:

```text
event=dependency_credential_check_failed
dependency=payments-provider
property=PAYMENT_API_TOKEN
reason=authentication_rejected
```

Do not log request headers or entire client requests/responses by enabling wire logging in production. If an SDK has a debug mode that logs headers, disable it or configure redaction before starting the application.

If an external service is temporarily unavailable, decide between failing startup and bounded retries based on operational requirements. Avoid infinite retry loops with zero backoff or no alerting, as they make persistent configuration errors hard to spot.

### 9. Distinguishing Required and Optional Configuration

Do not require every environment variable to be present. A field should only be required when the active feature or operating mode actually needs it.

Examples:

| Condition | Required Fields | Unneeded Fields |
|---|---|---|
| `EMAIL_ENABLED=true` | `SMTP_HOST`, `SMTP_PORT`, `SMTP_CREDENTIAL_FILE` | SMTP settings when email is disabled |
| `TLS_ENABLED=true` | `TLS_CERT_FILE`, `TLS_KEY_FILE` | Certificate paths when TLS is unused in that app |
| `QUEUE_MODE=consumer` | `QUEUE_URL`, `QUEUE_NAME` | Queue settings when running HTTP-only |
| `STORAGE_BACKEND=s3` | Bucket, region, workload identity/credential source | S3 settings when using local filesystem |

Conditional validation avoids bloated configuration and reduces the risk of an unrelated deployment being blocked by an unneeded secret. However, if a feature is enabled, fail fast if its corresponding fields are missing.

### 10. Checking Types, Ranges, and Cross-Field Constraints

A configuration value can exist yet still be invalid. Common checks:

| Data Type | Example | Validation |
|---|---|---|
| Port | `HTTP_PORT=8080` | Integer in `1..65535` |
| Boolean | `TLS_ENABLED=true` | Accept explicit literals such as `true/false` |
| Duration | `REQUEST_TIMEOUT=5s` | Parse supported format and enforce upper bound |
| URI | `APP_DATABASE_URL=postgresql://db:5432/app` | Required scheme, host, port, and path |
| Enum | `LOG_LEVEL=INFO` | Within allowlist `TRACE/DEBUG/INFO/WARN/ERROR` |
| File path | `TLS_CERT_FILE=/run/secrets/tls.crt` | Exists, readable, and proper file type |
| Cross-field | `TLS_ENABLED=true` | Both certificate and key must be present |

Never put invalid values into logs just to aid debugging. Log the expected type and key name:

```text
property=HTTP_PORT reason=out_of_range expected=1..65535
property=TLS_KEY_FILE reason=required_when_TLS_ENABLED
```

For fields with wide value ranges or internal details, avoid placing values in metric labels or trace attributes. Use a finite set of reason codes for tracking.

### 11. Secrets via Docker Environment, File Mounts, and Compose

You can pass non-sensitive configuration via environment variables:

```bash
docker run -d \
  --name orders-api \
  -e APP_ENV=production \
  -e HTTP_PORT=8080 \
  -e PAYMENT_TOKEN_FILE=/run/secrets/payment_token \
  --mount type=bind,src=/srv/secrets/payment_token,dst=/run/secrets/payment_token,readonly \
  my-company/orders-api:1.0
```

In this example, the environment holds the file path; the token content resides in the mounted file. Do not pass tokens directly via `-e PAYMENT_API_TOKEN=...` if a secret file/provider option is available. Environments can appear in container configuration and be read by anyone with Docker daemon access via `docker inspect`; processes can also read their own environment.

Docker Compose can declare secrets:

```yaml
services:
  api:
    image: my-company/orders-api:1.0
    environment:
      APP_ENV: production
      HTTP_PORT: "8080"
      PAYMENT_TOKEN_FILE: /run/secrets/payment_token
    secrets:
      - payment_token

secrets:
  payment_token:
    file: ./secrets/payment_token
```

The application verifies `PAYMENT_TOKEN_FILE` exists and is readable before serving traffic. Source files must be protected from Git commits, uncontrolled backups, and broad read permissions. Compose secrets behavior and isolation levels depend on the implementation; verify actual file permissions on the host and inside the container.

### 12. Secrets in Kubernetes

Kubernetes can supply Secrets via environment variables or volumes. For secret files, mount a read-only volume at a controlled path:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders/api:1.0
          env:
            - name: APP_ENV
              value: production
            - name: PAYMENT_TOKEN_FILE
              value: /run/secrets/payment_token
          volumeMounts:
            - name: payment-secret
              mountPath: /run/secrets
              readOnly: true
      volumes:
        - name: payment-secret
          secret:
            secretName: orders-api-credentials
            items:
              - key: payment-token
                path: payment_token
```

The container must verify `/run/secrets/payment_token` exists, is readable, and is non-empty. Never run `cat /run/secrets/payment_token` in init logs or startup logs. Kubernetes Secrets are represented as Base64 in API objects; Base64 is not encryption. Use RBAC to restrict Secret read permissions, enable encryption at rest, and avoid printing manifests with sensitive data into logs/CI artifacts.

### 13. Readiness, Liveness, and Startup Probes

Required configuration validation and health probes solve different problems:

- **Startup validation:** verifies required configuration and dependencies before the application starts serving.
- **Startup probe:** tells Kubernetes whether the application has finished starting up; prevents liveness probes from declaring the app dead prematurely.
- **Readiness probe:** indicates whether the instance can accept traffic.
- **Liveness probe:** detects whether the process is deadlocked or unrecoverable by chosen criteria.

If required configuration is missing, the application should usually fail startup and exit. If configuration is valid yet the database is temporarily unavailable, keep readiness false or retry per policy. Do not use liveness probes to check every external dependency, because a database outage could make Kubernetes restart healthy application instances en masse.

Readiness endpoints must not return secrets, tokens, or configuration contents. They only need to return overall status and safe internal error codes.

### 14. Avoiding Writing Secrets to Logs, Traces, and Telemetry

Secrets can leak through paths beyond `print` statements:

- Logging the entire environment or configuration objects.
- Shell tracing (`set -x`) exposing expanded commands.
- Exception messages containing rejected values, URIs with userinfo, or payloads.
- HTTP client wire logging recording `Authorization`, cookies, or headers.
- APM/tracing recording request headers, query strings, or span attributes.
- Metric labels containing tokens, usernames, credentialed endpoints, or sensitive config values.
- CI logs printing command lines, build args, or secret file contents.
- `docker inspect`, process environments, or debug endpoints displaying runtime configuration.

Protection principles:

1. Log using an allowlist of non-sensitive keys; never dump the entire environment.
2. Log property names, reason codes, and general configuration source; never log values.
3. Disable shell tracing in environments handling secrets.
4. Redact headers/tokens in HTTP clients, reverse proxies, APM, and log collectors.
5. Never serialize objects containing secrets via automatic `toString()` or JSON.
6. Never attach secrets to metric labels, trace baggage, or URL query strings.
7. Never log raw exceptions if messages/causes can hold sensitive inputs.
8. Protect log read permissions and retention windows; even without secrets, other sensitive config data still requires restriction.

Do not log hashes of secrets as a substitute. For low-entropy or predictable secrets, hashes can aid offline guessing. If correlation is needed, use a non-secret identifier issued by the secret manager rather than computing a fingerprint from the credential.

### 15. Logging Configuration Safely Using an Allowlist

You can record certain non-sensitive configuration once validation passes:

```text
event=startup_configuration_validated
app=orders-api
environment=production
http_port=8080
payment_token_configured=true
database_endpoint_configured=true
```

Log boolean status only when policy allows; never log tokens, passwords, or credentialed URIs. Even internal hostnames or database names may be sensitive in some environments, so allowlists should be approved by the system owner.

Logger example in Java:

```java
logger.info("Startup configuration validated: app={}, environment={}, tokenConfigured={}",
        "orders-api", appEnvironment, paymentTokenConfigured);
```

Avoid:

```java
logger.info("Runtime configuration: {}", configuration);
logger.debug("Environment: {}", System.getenv());
logger.error("Invalid token: {}", token);
```

If using Lombok `@Data`, Java records, or automatic serializers for config objects holding secret fields, `toString()`/JSON can emit values into logs. Separate secrets from logged objects or implement a safe representation containing only configuration status.

### 16. Exit Codes, Restart Policies, and Configuration Errors

When required configuration is missing, the application should terminate with a non-zero exit code so monitoring recognizes startup failure. Use a generic application exit code or a documented convention; never use exit codes to encode secret values or sensitive details.

If containers use restart policies like `always` or `on-failure`, persistent configuration errors can create restart loops. Therefore:

- Log keys and reasons safely and clearly so operators see the cause.
- Rely on runtime/orchestrator restart backoff and alert on restart counts.
- Never retry infinitely inside entrypoints with zero sleep delay.
- Distinguish invalid configuration errors from temporarily unreachable secret managers or dependencies.
- When secrets are updated, determine whether the application needs a restart to re-read them or supports safe reloading.

For file-mounted secrets, some platforms update volume contents via their own mechanisms. Applications do not automatically re-read files if they load them only once at startup. Design controlled reloads, rotation, and connection refreshes; never assume every secret update applies automatically to running processes.

### 17. Testing Validation Without Real Secrets

Validation must be tested using dummy data and controlled error cases:

| Case | Expected Outcome |
|---|---|
| Missing required variable | Startup fails; logs key name and reason |
| Whitespace-only variable | Treated as empty if schema requires non-blank |
| Non-numeric port | Startup fails with format message, without printing value |
| Out-of-range port | Startup fails with range message |
| Missing secret file | Startup fails with file missing/unreadable reason |
| Empty secret file | Startup fails with empty reason |
| Invalid secret format | Startup fails with format invalid reason, without printing content |
| Credential rejected by service | Logs dependency, property, and authentication rejected reason |
| Dependency timeout | Retry/readiness follows defined policy |
| Valid configuration | Startup completes and readiness passes |

Additionally, test that logs do not contain the dummy values used in tests. Place an easily recognizable dummy marker in test secrets, run the app with invalid configuration, capture logs, and confirm the marker never appears. Never use production tokens to test redaction.

### 18. Implementation Checklist

- [ ] Schema or documentation lists required, optional, and default configuration.
- [ ] Sensitive fields are classified and appropriate secret sources are chosen.
- [ ] Non-blank, type, range, format, and cross-field constraints are checked before serving.
- [ ] Secret files are checked for existence, readability, and non-emptiness without printing contents.
- [ ] Remote credentials are verified via minimal requests with timeouts and bounded retries if needed.
- [ ] Property names and reason codes are logged; raw values and unsanitized exceptions are not.
- [ ] `set -x` is disabled; `env`, `printenv`, `cat` on secrets, and dumping config objects are avoided.
- [ ] Headers, URLs, request/response bodies, and telemetry attributes are redacted.
- [ ] Secrets are never stored in Dockerfiles, image layers, labels, build args, or CI logs.
- [ ] Readiness is marked true only after required validation passes.
- [ ] Restart/backoff behavior and secret update/rotation procedures are designed.
- [ ] Logs are tested with dummy secrets to confirm zero leakage.

Validating required configuration at startup ensures containers fail early when essential data is missing or wrong, preventing unready instances from receiving traffic. The safe approach verifies presence, format, range, readability, and credential validity while logging only property names and reason codes. When secrets are supplied via file mounts or secret providers, keep contents out of environment dumps, exceptions, traces, and telemetry—allowing operations to diagnose startup issues without turning logs into credential stores.
