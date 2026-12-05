# Managing sensitive parameters and keeping secrets out of error messages

When a platform sends a request to create or update a service instance via the Open Service Broker API (OSB API), the request may include a user-supplied `parameters` object. Some values are ordinary configuration options such as storage size or deployment region; others can be secrets such as administrator passwords, external system access tokens, encryption keys, or private keys. A service broker must accurately identify sensitive data, use it only for permitted purposes, and ensure it never appears in logs, traces, error messages, or unnecessary state records.

For `SPRING_CLOUD_SERVICE_BROKER`, this is especially important because the broker orchestrates provisioning, updating, binding, and deprovisioning resources. A provider error sometimes includes the full request, URLs containing credentials, or SDK messages echoing input values. If the broker forwards that raw error back to the platform or logs the entire exception, a failed operation can leak secrets to unauthorized parties.

## 1. Input parameters in the OSB API

Platforms send custom parameters inside the `parameters` object of lifecycle requests. For example, when provisioning PostgreSQL, a user might specify storage capacity, deployment region, and an initial password they manage:

```http
PUT /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
X-Broker-API-Version: 2.14
Content-Type: application/json

{
  "service_id": "postgres-service-id",
  "plan_id": "postgres-standard-plan",
  "organization_guid": "org-001",
  "space_guid": "space-001",
  "parameters": {
    "storage_gb": 50,
    "region": "ap-southeast-1",
    "admin_password": "<secret-value>",
    "external_api_token": "<secret-value>"
  }
}
```

The `parameters` object is business input for the broker. The broker must validate it against the service, plan, schema, and tenant policies before calling the provider. Never assume the platform has performed complete validation or that the sender is always trustworthy: requests must still be authenticated and checked for data types, limits, and usage permissions.

Parameters can also appear in binding or update requests if the service and platform support those fields. Secret-protection rules must apply to every request carrying sensitive data, not just provisioning.

## 2. Classifying data before processing

A broker should classify parameters by purpose and sensitivity. This classification governs which data may be logged, which data is persisted, and which data must be cleared immediately after use.

| Category | Examples | Handling |
|---|---|---|
| Standard configuration | `storage_gb`, `region`, `replica_count` | Validate, persist if needed for instance management; log selectively. |
| Identity/organization info | `organization_guid`, `space_guid`, `tenant_id` | Verify against platform identity; limit logging and avoid using as standalone authentication proof. |
| Authentication secrets | `admin_password`, `external_api_token`, `client_secret` | Never log; transmit over secure channels; do not persist unless required. |
| Cryptographic keys | `encryption_key`, `private_key`, `signing_key` | Avoid accepting raw keys when a secret manager or dedicated key-management mechanism can be used. |
| Personal/sensitive data | Email, user details, or customer data | Collect only when necessary; restrict access and retention duration. |

Do not rely solely on field names to identify secrets. A field named `config` could still hold a password; a `url` field might contain userinfo or a token in the query string. Define schemas per service/plan, classify fields by business meaning, and enforce a default policy of not logging raw request contents.

## 3. Declaring schemas and validating parameters

Catalog schemas tell the platform which parameters the broker accepts and can power input UIs. With the OSB API, the instance creation parameter schema can be published via `schemas.service_instance.create.parameters` when supported by the broker and platform. Schemas serve as structural contracts; the broker must still revalidate on the server side.

Illustrative schema example:

```json
{
  "schemas": {
    "service_instance": {
      "create": {
        "parameters": {
          "$schema": "http://json-schema.org/draft-04/schema#",
          "type": "object",
          "additionalProperties": false,
          "required": ["storage_gb", "region"],
          "properties": {
            "storage_gb": {
              "type": "integer",
              "minimum": 10,
              "maximum": 500,
              "description": "Database storage capacity in GB"
            },
            "region": {
              "type": "string",
              "enum": ["ap-southeast-1", "ap-northeast-1"]
            },
            "admin_password": {
              "type": "string",
              "minLength": 16,
              "maxLength": 128,
              "description": "Initial administrator password"
            }
          }
        }
      }
    }
  }
}
```

The schema above only illustrates structure and constraints. Do not assume every platform will automatically mask `admin_password` in the UI or logs. How sensitive fields are represented and displayed depends on the schema dialect and platform implementation. The broker must protect data itself even if a client displays it insecurely.

On the server side, verify:

- Accept only defined properties; reject or intentionally handle unknown properties.
- Validate data types, required fields, lengths, numeric bounds, and allowed value sets.
- Validate relationships between parameters and plan, tenant, quota, and instance state.
- Limit request size and JSON depth to prevent excessive memory consumption.
- Never include input values in validation messages if those values might be secrets.
- Never use parameter strings directly to construct SQL statements, shell commands, or uncontrolled URLs.

For example, `storage_gb=5000` may be a valid integer yet exceed the plan limit. `region=unknown-region` may be syntactically a valid string yet absent from the broker's offered regions. Validation must verify both syntax and business rules.

## 4. Secret-handling principles

A secret should only be accessible to the component that needs it, only for as long as needed, and with least privilege.

1. **Minimal collection:** do not ask users to submit passwords or keys if the provider can generate secure credentials itself.
2. **Never log values:** do not log request bodies, parameter maps, authorization headers, or full provider requests/responses.
3. **Never reflect values:** do not place secrets into exception messages, validation messages, HTTP responses, metric labels, or trace attributes.
4. **Secure transit:** use TLS to the provider and secret manager; avoid placing secrets in URLs or query strings.
5. **Controlled storage:** if persistence is unavoidable, use a secret store or envelope encryption with separately managed keys; restrict read access and retention.
6. **Timely cleanup:** wipe temporary in-memory copies once no longer needed, delete secret references when the operation finishes, and enforce strict retention for stored copies.
7. **Revocation:** when credentials become invalid or an instance is deprovisioned, the broker must call the provider/secret manager to revoke or delete the corresponding secret.

Never store plaintext passwords in the service instance state database. If the broker only needs to verify a user-supplied value, consider an appropriate hashing mechanism. If the provider needs the secret later for asynchronous work, prefer storing it in a secret manager and persisting only a scoped, time-bound, instance-specific reference.

## 5. Separating business data from secrets

A safe design is splitting the request into two parts immediately after validation:

- **Non-sensitive configuration:** storage, region, replica count, feature flags; can be stored in the instance record if needed for updates/reconciliation.
- **Secrets:** passwords, tokens, private keys; passed only to components that need them or stored in a secret manager. The instance record stores only a secret reference, never the secret value.

Example internal models:

```java
public record ProvisionSettings(
        int storageGb,
        String region,
        int replicaCount
) {}

public record ProvisionSecrets(
        char[] adminPassword,
        String externalApiToken
) {}

public record ValidatedProvisionInput(
        ProvisionSettings settings,
        ProvisionSecrets secrets
) {}
```

These are illustrative models. In real implementations, verify how your JSON library deserializes and manages sensitive data lifecycles. `char[]` allows overwriting contents after use, though it does not guarantee every string copy created in the JVM has been cleared. Java `String` is immutable and can remain on the heap until garbage collection; thus, what matters most is minimizing copies, limiting lifetime, and never writing them to logs or persistent storage.

Example of separating parameters after checking types and limits:

```java
import java.util.Map;
import java.util.Set;

public final class ProvisionInputMapper {
    public static ValidatedProvisionInput map(Map<String, Object> parameters) {
        Object storageValue = parameters.get("storage_gb");
        if (!(storageValue instanceof Integer storageGb)
                || storageGb < 10 || storageGb > 500) {
            throw new InvalidProvisionParametersException(
                    "Invalid configuration parameter.");
        }

        Object regionValue = parameters.get("region");
        if (!(regionValue instanceof String region)
                || !Set.of("ap-southeast-1", "ap-northeast-1").contains(region)) {
            throw new InvalidProvisionParametersException(
                    "Invalid configuration parameter.");
        }

        Object passwordValue = parameters.get("admin_password");
        if (!(passwordValue instanceof String password)
                || password.length() < 16 || password.length() > 128) {
            throw new InvalidProvisionParametersException(
                    "Invalid configuration parameter.");
        }

        ProvisionSettings settings = new ProvisionSettings(storageGb, region, 1);
        ProvisionSecrets secrets = new ProvisionSecrets(
                password.toCharArray(),
                (String) parameters.get("external_api_token")
        );
        return new ValidatedProvisionInput(settings, secrets);
    }

    private ProvisionInputMapper() {}
}
```

In a real project, this illustrative snippet requires imports, schema-appropriate token validation, and `null` handling. The key point is that the thrown error contains no input values. Also avoid retaining the original `Map<String, Object>` inside operation objects or background closures after extracting secrets.

## 6. Keeping secrets out of error messages

Errors can arise across many layers: JSON deserialization, validation, business services, HTTP clients, provider SDKs, databases, or background workers. Some libraries embed request bodies, URLs, headers, or parameters in exception messages for debugging. The broker must never forward those raw messages to the platform.

Unsafe error examples:

```text
Provision failed for admin_password=MyRealPassword123!
Provider returned: invalid token eyJhbGciOi...
POST https://provider.internal/create?api_key=secret-value failed
```

Safer message:

```text
Unable to complete provisioning request. Reference code: op-7f2a91.
```

Error construction principles:

- Return a general description sufficient for the user to know the operation failed, with a reference code for support.
- Never return raw exception messages, provider response bodies, request parameters, tokens, passwords, URLs with userinfo, or sensitive query strings.
- Never return stack traces, file paths, internal hostnames, SQL statements, or topology details to the platform.
- Distinguish fixable input errors from system failures; name an offending field or violated rule only if doing so does not reveal a secret value.
- Record a correlation ID or operation ID to cross-reference against redacted logs.

The OSB API defines error structures per the deployed specification version; error responses typically carry a description in the `description` field. The broker should let Spring Cloud Open Service Broker's integration layer map exceptions via framework-supported mechanisms, supplying only sanitized descriptions. Do not craft custom responses that alter expected status codes or schemas.

Safe error response example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "description": "Invalid configuration parameter. Check the service and plan schema."
}
```

For internal provider failures, the message can be even more generic:

```json
{
  "description": "Unable to complete provisioning operation. Reference code: op-7f2a91."
}
```

Specific status codes and error types must follow OSB API conditions and framework mappings. Do not return `400` for every failure merely to hide information; preserve contract error classifications while sanitizing descriptions.

## 7. Creating safe exceptions in the business layer

Separate caller-facing information from internal technical details. Business exceptions can hold a stable error code and an approved public description; the root cause is handled strictly by a secure logging component.

```java
public final class BrokerOperationException extends RuntimeException {
    private final String publicCode;
    private final String publicDescription;

    public BrokerOperationException(
            String publicCode,
            String publicDescription,
            Throwable cause
    ) {
        super(publicCode, cause);
        this.publicCode = publicCode;
        this.publicDescription = publicDescription;
    }

    public String publicCode() {
        return publicCode;
    }

    public String publicDescription() {
        return publicDescription;
    }
}
```

When catching provider errors, never concatenate `cause.getMessage()` into `publicDescription`:

```java
try {
    providerClient.createDatabase(settings, secrets);
} catch (ProviderException ex) {
    throw new BrokerOperationException(
            "PROVISION_PROVIDER_FAILURE",
            "Unable to complete provisioning operation.",
            ex
    );
}
```

The snippet above illustrates the boundary between public messages and internal causes. When logging, also avoid passing the raw exception object blindly to a logger, since stack traces print cause messages. Use controlled exception filtering or log safe diagnostic fields such as error type, normalized provider error code, and operation ID.

For custom application-managed endpoints, `@RestControllerAdvice` can map exceptions to sanitized responses. For OSB API endpoints handled by the library, use the library version's extension points/error mappings rather than adding a global handler that could override framework response contracts.

## 8. Redaction in logs, traces, and metrics

Hiding secrets in HTTP responses is insufficient. Data can still leak via application logs, HTTP client logs, tracing spans, APM agents, metric labels, audit events, or alerting notifications.

### Never log entire requests

Avoid patterns like these:

```java
// Unsafe
log.info("Provision request: {}", request);
log.debug("Parameters: {}", request.getParameters());
log.error("Provider request failed: {}", providerRequest, exception);
```

These lines can invoke `toString()` on DTOs or maps and emit every sensitive field. Some HTTP clients also offer wire logging that dumps headers and bodies; never enable that mode in production without guaranteed redaction.

Log using an allowlist of fields required for operations:

```java
log.info(
        "Starting provision: instanceId={}, serviceId={}, planId={}, operationId={}",
        instanceId,
        serviceId,
        planId,
        operationId
);
```

Do not log parameters. If tracking configuration choices is necessary, log only approved non-sensitive values such as `storage_gb` and `region`, while still considering tenant data or customer-identifying details.

### Structural redaction when payload handling is mandatory

Best practice is not logging payloads at all. If an audit system mandates recording request structures, use an allowlist or a schema-aware recursive filter. Never rely on a simple regex replacement because secrets can live inside nested objects, arrays, URLs, or fields without obvious names.

A key-name redaction helper is only a supplemental defense, never a substitute for allowlisting:

```java
import java.util.Locale;
import java.util.Set;

public final class SecretRedactor {
    private static final Set<String> SENSITIVE_KEYS = Set.of(
            "password", "admin_password", "token", "access_token",
            "client_secret", "api_key", "private_key", "encryption_key"
    );

    public static String redact(String key, Object value) {
        String normalized = key.toLowerCase(Locale.ROOT);
        if (SENSITIVE_KEYS.contains(normalized)) {
            return "[REDACTED]";
        }
        return String.valueOf(value);
    }

    private SecretRedactor() {}
}
```

This helper does not handle nested objects, aliases, URL queries, key-name variations, or secrets embedded inside error strings. Therefore, never treat it as proof that an arbitrary payload is safe to log. A predefined allowlist of non-sensitive fields is far safer than attempting to detect every possible secret.

### Tracing and metrics

- Never place passwords, tokens, private keys, request bodies, or provider responses into span attributes or baggage.
- Never use parameter values as metric labels; besides leaking data, dynamic labels create excessive cardinality.
- You may record operation type, service ID, plan ID, outcome, normalized error category, and processing duration.
- Never include secrets in span names, exception events, or full URLs when URLs carry credentials/sensitive queries.
- Configure agents/APMs to scrub headers like `Authorization`, cookies, and sensitive body fields.

## 9. Handling errors from providers and external systems

Providers may return errors containing sensitive details. For instance, an SDK may echo a rejected token in its body, a database driver may include a username in a connection string, or an HTTP client may print a URL with a query key. The broker must normalize errors at the adapter boundary:

1. Catch errors inside the provider-calling adapter.
2. Classify errors into known categories: provider auth, quota, missing resource, timeout, conflict, or unknown error.
3. Generate a stable internal error code and correlation ID for the operation.
4. Translate into a business exception with a sanitized public description.
5. Log only approved attributes; strip request/response bodies and credentials.
6. Return an error mapped per the OSB API for the current operation and state.

Never pass raw provider error text into the `description` field. To support operations, persist normalized provider error codes and operation IDs; sensitive diagnostic details belong in a separate secured system with appropriate access controls and retention limits.

## 10. Secrets in asynchronous processing

Provisioning or updating can take several minutes. The broker typically returns `202 Accepted` and lets the platform poll the `last_operation` endpoint. When offloading work to background workers, avoid putting raw secrets into message queues or operation records.

A secure workflow can look like this:

```mermaid
sequenceDiagram
    autonumber
    participant Platform
    participant Broker
    participant SecretStore
    participant DB as State Store
    participant Worker
    participant Provider

    Platform->>Broker: PUT service_instances + parameters
    Broker->>Broker: Authenticate, validate, classify secrets
    Broker->>SecretStore: Store secret with scoped TTL (if required)
    SecretStore-->>Broker: Secret reference
    Broker->>DB: Save operation + non-secret config + secret reference
    Broker-->>Platform: 202 Accepted + operation
    Worker->>DB: Load operation and secret reference
    Worker->>SecretStore: Resolve secret with least privilege
    SecretStore-->>Worker: Secret value
    Worker->>Provider: Provision using config and secret
    Provider-->>Worker: Result / sanitized error code
    Worker->>DB: Save final state, remove temporary reference
    Platform->>Broker: GET last_operation
    Broker->>DB: Read operation state
    DB-->>Broker: State and safe description
    Broker-->>Platform: in progress / succeeded / failed
```

In this diagram, a secret store is used when the worker genuinely needs to retrieve the secret after the HTTP request ends. If the provider can accept the secret immediately during a synchronous call and does not require retention, avoid creating an extra stored copy. When storage is required, scope the reference to the specific instance, operation, tenant, and TTL; workers should only have permission to read references for their assigned jobs.

Message queues or transactional outboxes should carry only operation ID, instance ID, operation type, non-sensitive data, and the secret reference. Never serialize the full original request into messages. Once the operation finishes or is canceled, purge temporary secrets per policy. The `last_operation` endpoint returns only state and a sanitized description, never parameters or internal secret references.

## 11. Idempotency and fingerprints for requests with secrets

Platforms can retry requests after timeouts. The broker must ensure the same request does not create duplicate resources or credentials. However, when comparing duplicate requests, never store raw secrets or plain hashes of secrets as fingerprints.

- Use instance ID or binding ID per the OSB API contract as the lifecycle key.
- Persist operation state and non-sensitive attributes needed to identify the operation.
- If comparing payloads containing secrets is required, use an HMAC with a securely managed dedicated key instead of a plain hash; never write the HMAC into public logs.
- Check whether the same ID with a different plan or configuration represents a conflict or a valid continuation under the current operation state.
- Never use a dictionary-attackable fingerprint to verify passwords or tokens.
- Worker retries must use still-valid secret references and avoid generating unexpected extra credentials.

An operation may fail after the provider created the resource yet before the broker saved the result. During reconciliation, the broker should use an external resource ID or provider idempotency key to locate the existing resource. Never ask users to resend a password through an error message or log to recover a job.

## 12. Example of returning sanitized errors in Spring

For application-managed internal endpoints, a response DTO containing only a public description could be:

```java
public record SafeErrorResponse(String description) {}
```

An illustrative handler:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice(basePackages = "com.example.broker.internalapi")
public class InternalApiExceptionHandler {

    @ExceptionHandler(InvalidProvisionParametersException.class)
    ResponseEntity<SafeErrorResponse> handleInvalidParameters() {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .body(new SafeErrorResponse(
                        "Invalid configuration parameter. Check the service and plan schema."
                ));
    }

    @ExceptionHandler(BrokerOperationException.class)
    ResponseEntity<SafeErrorResponse> handleBrokerFailure(
            BrokerOperationException exception
    ) {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new SafeErrorResponse(
                        "Unable to complete operation. Error code: " + exception.publicCode()
                ));
    }
}
```

This is an example for an application's internal API, not a status-code mapping for all OSB endpoints. For the OSB API, use exception mappings supported by your Spring Cloud Open Service Broker version and ensure responses conform to the contract status and body. In handlers, never put `exception.getMessage()` or `exception.getCause().getMessage()` into responses.

To record failure events, you can log the operation ID, error category, and normalized provider code:

```java
log.warn(
        "Provision operation failed: operationId={}, errorCode={}, causeType={}",
        operationId,
        exception.publicCode(),
        exception.getCause() == null
                ? "none"
                : exception.getCause().getClass().getSimpleName()
);
```

Do not pass the exception object as the final logger argument if its message or stack trace is unsanitized. For incidents requiring deep investigation, use controlled diagnostic mechanisms and enforce access checks before storing or viewing sensitive details.

## 13. Testing against secret leakage

Testing must verify more than whether requests succeed or fail. It must prove secrets never appear in observable outputs.

Recommended test cases:

1. Submit a valid password/token and verify via a safe mock that the provider receives the exact value.
2. Submit mismatched types, missing required fields, or out-of-range values; verify the response contains only approved validation messages.
3. Force the provider to throw an exception whose message contains a fake secret sentinel string; verify the response does not contain the sentinel.
4. Capture logs during a failed provision and verify the sentinel never appears in logs, stack traces, trace attributes, or audit events.
5. Submit a request with a secret and create an async operation; verify the operation record and message queue contain only the secret reference or non-sensitive data.
6. Retry with the same instance ID; verify no duplicate resources or credentials are created and secrets are not logged again.
7. Test unbind/deprovision revoking secrets or credentials per policy.
8. Verify `last_operation` messages contain neither provider response bodies nor raw input data.

Example sentinel check on a response:

```java
String sentinel = "TEST_SECRET_DO_NOT_LEAK_91A7";
ProviderException providerFailure = new ProviderException(
        "Authentication failed for token " + sentinel
);

// Simulate adapter converting provider error into a sanitized business error.
BrokerOperationException safeFailure = new BrokerOperationException(
        "PROVISION_PROVIDER_FAILURE",
        "Unable to complete provisioning operation.",
        providerFailure
);

assertFalse(safeFailure.publicDescription().contains(sentinel));
assertFalse(safeFailure.publicCode().contains(sentinel));
```

This is only a unit test for public fields. Integration tests must inspect both HTTP responses and the project's configured log/trace appenders, because a secret can leak in another layer even when the business exception itself is safe.

## 14. Operational checklist

- Collect only parameters necessary for the service and plan.
- Publish accurate schemas for supported fields; revalidate every request on the server.
- Classify sensitive data per schema and business semantics.
- Never log raw request bodies, parameters, authorization headers, or provider responses.
- Never expose raw exception messages in OSB API responses.
- Log using an allowlist and use operation/correlation IDs for tracing.
- Never place secrets into traces, metric labels, events, or queue payloads.
- If secrets must be retained for async workers, use a scoped, TTL-bounded secret manager/reference; never store in ordinary state tables.
- Encrypt and restrict access to any sensitive data that must be persisted.
- Maintain sentinel tests to detect secrets in responses and logs.
- Revoke credentials and delete temporary secrets when bindings/instances or operations conclude per policy.

A secure service broker does more than authenticate callers and protect transport connections. It also controls the lifecycle of every sensitive value after a request is accepted. When the broker separates configuration from secrets, stores only necessary references, normalizes errors at provider boundaries, and applies allowlists to logs and traces, OSB API operations can be retried, processed asynchronously, and supported operationally without turning error messages into secret-leakage channels.
