# Preventing Secret-Bearing DTOs from Being Printed in Logs or Error Messages

## Lesson Objectives

In **Spring Vault**, mapping JSON responses to DTOs gives Java code clear types, improves testability, and avoids passing `Map<String, Object>` throughout the application. Yet it also introduces an easily overlooked risk: a DTO holding an API key, password, token, or private key can be **printed unintentionally** via `toString()`, parameterized logging, JSON serializers, exceptions, HTTP request/response logging, traces, or public error messages.

A log entry is often replicated across many destinations: console output, files, log aggregators, monitoring services, customer support tools, and long-term archives. Therefore, **being authorized to read a secret does not imply permission to log that secret**. Vault's workload authentication and policies do not automatically enforce the same access controls on your application's logging pipeline.

This lesson belongs to the **Data Mapping** chapter of the **SPRING_VAULT** module. After completing it, you will be able to:

1. Identify secret leakage paths across DTOs, `VaultResponse`, `Versioned<T>`, `toString()`, serializers, and exceptions.
2. Design secret-bearing DTOs and logging structures that are **safe by default**, rather than relying on a regex filter at the end of the pipeline.
3. Keep secret values separate from diagnostic metadata and error codes.
4. Handle KV v2 read, mapping, Transit, and PKI errors without logging sensitive payloads.
5. Select minimal observability data: operation type, status, stable error code, latency, and vetted metadata.
6. Write leak-prevention tests and review logging/tracing configurations before deployment.

> **Context:** The **SPRING_VAULT** module covers Java access to HashiCorp Vault via `VaultTemplate`/`VaultOperations`, workload authentication, and Vault policies, along with KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. Examples assume the application already connects to Vault and uses dummy data. This lesson focuses on protecting secrets during **mapping and observability**, and does not replace Vault's own security configuration.

## 1. Identifying Assets to Protect and Data Flows

An application reading a KV v2 secret at logical path `payments/gateway` may receive:

```json
{
  "apiKey": "<secret-value>",
  "endpoint": "https://payments.internal.example",
  "timeoutSeconds": 15,
  "retry": {
    "maxAttempts": 3
  }
}
```

The application may map this into `GatewaySecretDto`. HTTP client configuration code is permitted to use `apiKey` when calling the target system, whereas monitoring **does not need to know the value** of the API key.

```text
Vault (workload auth + policy)
    │
    ▼
VaultOperations / VaultTemplate
    │
    ▼
VaultResponseSupport<GatewaySecretDto>
    │ getData()
    ▼
GatewaySecretDto containing apiKey
    ├── Authorized HTTP client component ──────────► Authorization Header
    └── Logging/tracing/exceptions/metrics        ──► NEVER include apiKey

Safe alternative to logging the DTO:
  operation=kv.read
  resource=payment-gateway (predefined safe label)
  outcome=success
  duration_ms=...
```

Different consumers have different data boundaries:

| Recipient | What Data Is Needed? | Must Never Receive |
|---|---|---|
| Spring Vault adapter | Path to access, DTO/schema, values for mapping | Permission to log raw payloads |
| Business client | Minimal values strictly needed, such as API key and endpoint | Vault auth tokens, raw Vault responses |
| Operational logs | Operation type, outcome, error category, latency | Tokens, passwords, API keys, private keys, plaintext |
| Metrics | Operation name and status from a bounded label set | Secret values, request bodies, dynamic paths, tokens |
| Traces | Stable span name, status, and vetted attributes | Authorization headers, request/response bodies, secrets |
| Public API error responses | Public error code, neutral message | Vault values, internal stack traces, sensitive paths |

**Principle:** controlling access into Vault and controlling data leaving the application are two independent layers of defense.

## 2. Sensitive Values Commonly Found in Spring Vault Responses

In practice, not every string in a Vault response is a password. Still, the safest approach is classifying by **data role**, rather than judging whether a string "looks secret".

| Source | Possible Data Present | Risk If Printed |
|---|---|---|
| KV v1/KV v2 | API keys, usernames/passwords, config keys, third-party tokens | Exposes credentials and external system access keys |
| `VaultResponse` / `VaultResponseSupport<T>` | `data`, response metadata, possibly engine details | `toString()`/serializing the full object may include `data` |
| `Versioned<T>` | Typed `data` and KV v2 version | Printing raw `Versioned<T>` can expose `T` |
| Vault auth | `client_token`, auth metadata, session info | Exposes Vault access tokens or identity context |
| Dynamic database credentials | Username/password and lease metadata | Exposes active credentials |
| Transit encrypt/decrypt | Base64 plaintext, ciphertext, context | Exposes plaintext or cryptographic/context data |
| PKI issue | `certificate`, `private_key`, `ca_chain` | Can expose private keys and internal identity structure |
| HTTP/JSON client exceptions | Paths, headers, response snippets, or field names | May leak data in messages/stack traces depending on client |

### 2.1. Non-Secret Values Still Require Care

Internal hostnames, Vault paths, role names, request IDs, certificate serials, and version metadata are not necessarily credentials. However, they can still reveal architecture, tenant names, or operational details. Only log fields **explicitly classified** as appropriate for that observability environment.

### 2.2. Base64 and Ciphertext Are Not "Free Passes"

Base64 is a reversible encoding, **not security encryption**. In Transit, encrypt `plaintext` requests carry Base64 bytes and decrypt `plaintext` responses also carry Base64; anyone who reads them can decode them. Transit ciphertext may not reveal plaintext when used properly, yet it still carries key version metadata and creates operational or frequency-analysis risks. Never log ciphertext, context, or full responses merely because they are not human-readable text.

## 3. Common Ways DTOs Leak Secrets

### 3.1. `toString()` and Parameterized SLF4J Logging

Consider a DTO:

```java
public record GatewaySecret(
        String apiKey,
        String endpoint,
        Integer timeoutSeconds) {
}
```

Java auto-generates `toString()` for a `record` from all components. On a record holding `apiKey`, that behavior is **unsafe for logging**:

```java
GatewaySecret secret = loadFromVault();

// Unsafe:
log.info("Gateway secret: {}", secret);
log.debug("Gateway secret = " + secret);
System.out.println(secret);
```

Likewise, a class annotated with Lombok `@Data` gets a generated `toString()` containing its properties unless configured otherwise.

**Parameterized logging is not secret redaction.** In `log.info("{}", secret)`, the framework still invokes `toString()` to format the object when the log level is enabled. Using `{}` instead of string concatenation only skips formatting cost when the level is disabled; **it does not make the data safe**.

### 3.2. Logging an Entire `Map` or Vault Response

```java
VaultResponse response = kv.get("payments/gateway");

// Unsafe:
log.debug("Vault response={}", response);
log.debug("Vault data={}", response.getData());
```

`Map.toString()` prints keys and values; if `apiKey` or a password is present, it appears directly in the log. Even if a particular version of `VaultResponse.toString()` happens to omit some fields, **never rely on internal implementation details or library versions** for protection when printing raw responses.

With KV v2, raw responses also include metadata and nested `data.data` objects. That does not make the inner contents safe to log.

### 3.3. Writing Objects Through a JSON Serializer

```java
// Unsafe when secret contains sensitive values:
log.info("Mapped DTO={}", objectMapper.writeValueAsString(secret));
```

Here `objectMapper` serializes every serializable property. Overriding `toString()` does **not** stop Jackson from invoking getters or record accessors during JSON serialization.

Some endpoints return objects for debug errors:

```java
// Unsafe:
return Map.of(
        "error", "Vault request failed",
        "secret", secret);
```

Even without a logger call, a REST controller will serialize the returned object and send the secret in the HTTP response. You must govern **logs, exceptions, and all object serialization paths** together.

### 3.4. Exceptions Containing Payloads

```java
// Unsafe:
throw new IllegalStateException(
        "Invalid secret: " + secret);

// Unsafe if value is sensitive:
throw new IllegalArgumentException(
        "Invalid apiKey=" + secret.apiKey());
```

An exception can pass through middleware, log aggregators, tracing agents, or HTTP error handlers. If its message includes a secret, data has already escaped the integration boundary even if the author never called `log.error(...)` directly.

### 3.5. Exception `cause` Chains Can Also Leak Data

```java
try {
    return parseSecret(raw);
} catch (RuntimeException ex) {
    // Needs careful review:
    throw new IllegalStateException("Invalid Vault payload", ex);
}
```

The outer message is neutral, yet if a logger or framework prints the **full stack trace and cause chain**, the underlying exception may contain field names, paths, headers, or snippets of bad values. Not every Spring Vault or Jackson exception leaks secrets; the problem is **assuming the entire cause chain is safe to expose**.

You can retain the cause inside a tightly controlled internal diagnostic boundary, but never send it to client responses or general log sinks without vetting its contents. Do not strip all error visibility blindly either; keep **error codes and safe context** so authentication, policy, schema, and network errors remain distinguishable.

## 4. Designing DTOs with Safe Display Behavior

For types holding secrets, **safe by default** means that even if a developer accidentally calls `toString()`, the resulting string contains no secrets.

### 4.1. A `record` with an Overridden `toString()`

```java
import java.net.URI;
import java.time.Duration;

public record GatewaySettings(
        String apiKey,
        URI endpoint,
        Duration timeout) {

    @Override
    public String toString() {
        return "GatewaySettings[redacted]";
    }
}
```

`GatewaySettings.toString()` exposes none of the data fields, not even `endpoint`, which could reveal sensitive hostnames. This overrides the auto-generated `record` `toString()`.

**Limitation:** the `apiKey()` accessor still returns the value for authorized clients. Jackson, reflection, debuggers, heap dumps, or another serializer can still access fields without calling `toString()`. Overriding `toString()` is **one defensive layer**, not complete secret isolation.

### 4.2. JavaBean DTO with Minimal `toString()`

```java
public final class GatewaySecretDto {

    private String apiKey;
    private String endpoint;
    private Integer timeoutSeconds;

    public GatewaySecretDto() {
    }

    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }

    public String getEndpoint() {
        return endpoint;
    }

    public void setEndpoint(String endpoint) {
        this.endpoint = endpoint;
    }

    public Integer getTimeoutSeconds() {
        return timeoutSeconds;
    }

    public void setTimeoutSeconds(Integer timeoutSeconds) {
        this.timeoutSeconds = timeoutSeconds;
    }

    @Override
    public String toString() {
        return "GatewaySecretDto[redacted]";
    }
}
```

There is no need to use `@Data` just for getters and setters if your codebase lacks a field-masking policy. If the project uses Lombok, mark sensitive fields with `@ToString.Exclude` or prefer `@ToString(onlyExplicitlyIncluded = true)` and opt in only vetted fields. **Never** forget that nested objects, maps, or lists can still hold secrets.

Example with Lombok when already configured in the project:

```java
import lombok.Getter;
import lombok.Setter;
import lombok.ToString;

@Getter
@Setter
@ToString(onlyExplicitlyIncluded = true)
public class LegacyCredentialsDto {

    private String username;
    private String password;
    private String token;

    // No @ToString.Include => prints no fields at all.
}
```

Lombok only controls the generated `toString()` method. **Do not** assume it changes how Jackson, an error renderer, or an APM agent serializes the object.

### 4.3. Avoid Putting Secrets into `equals()`/`hashCode()` and Collections Carelessly

Java records auto-generate `equals()` and `hashCode()` over all components, including secrets. This can introduce secondary risks such as using secrets as map keys, retaining long-lived references, or exposing values in collection inspection tools. That does not mean `hashCode()` itself exposes plaintext; the point is **never treat a credential-bearing record as an ordinary value object to be freely printed, cached, serialized, compared, or keyed in metrics**.

When designing data structures, consider separating **configuration identifiers** from **secret material**. Components comparing whether "a newer version was loaded" should rely on versions or vetted metadata rather than comparing or printing credentials.

## 5. Should You Use Jackson Annotations to Hide Fields?

When a DTO is used to **read JSON from Vault** and might also be serialized, Jackson annotations can reduce some leak paths. However, you must understand their effect on both reads and writes:

| Approach | Primary Effect | Caveat |
|---|---|---|
| `@JsonIgnore` | Skips the property in certain serialize/deserialize paths | Can prevent the field from being read from Vault into the DTO |
| `@JsonProperty(access = WRITE_ONLY)` | Allows deserialization yet omits the property during Jackson serialization | Unsuitable if the same DTO is serialized to **write** secrets back to Vault |
| `@JsonIgnoreProperties` | Excludes a set of properties per configuration | Must verify read/write directions and getters/setters |
| Custom JSON views/mixins/serializers | Controls formatting by context | Easy to misconfigure across multiple `ObjectMapper`s or clients |
| Dedicated public DTO | Contains only fields permitted for external output | Clearest boundary and usually easiest to test |

### 5.1. `WRITE_ONLY` Example for an Inbound-Only DTO

With Jackson 2.x:

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public class InboundCredentialDto {

    private String username;
    private String apiKey;

    public InboundCredentialDto() {
    }

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    @JsonProperty(
            value = "api_key",
            access = JsonProperty.Access.WRITE_ONLY)
    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }

    @Override
    public String toString() {
        return "InboundCredentialDto[redacted]";
    }
}
```

With an annotation-aware Jackson mapper, Jackson's `WRITE_ONLY` semantics mean the property may be **written into the Java object during deserialization**, yet excluded when **serializing the Java object to JSON**. In Java, application code can still call the getter.

This is not a security guarantee across all serializers or frameworks: Gson, reflection-based loggers, or Spring MVC using a different mapper/annotation setup may behave differently. More importantly, if the same object is ever used to **write a secret back to Vault**, `WRITE_ONLY` omits `api_key` during serialization, causing data loss. Therefore:

- Use a dedicated inbound DTO if `WRITE_ONLY` is desired.
- Use a separate outbound DTO containing only export-safe fields; **never** reuse a secret-bearing DTO as a REST response.
- Test with the exact `ObjectMapper`/HTTP converter used by Spring Vault rather than assuming the MVC mapper is the same instance.

### 5.2. Public API Response DTOs Must Differ from Secret-Reading DTOs

Do not return `GatewaySecretDto` directly from a REST controller. Instead, define a dedicated response type:

```java
public record GatewayStatusResponse(
        boolean configured,
        String state) {
}

public final class GatewayStatusMapper {

    private GatewayStatusMapper() {
    }

    public static GatewayStatusResponse toPublicStatus(
            GatewaySecretDto secret) {

        boolean configured = secret != null
                && secret.getApiKey() != null
                && !secret.getApiKey().isBlank();

        return new GatewayStatusResponse(
                configured,
                configured ? "READY" : "UNAVAILABLE");
    }
}
```

In a project, place the two `public` types in their corresponding Java files (`GatewayStatusResponse.java` and `GatewayStatusMapper.java`). `GatewayStatusResponse` contains no `apiKey`, `endpoint`, or sensitive data. `READY` here only reflects that the DTO holds a non-blank API key for this minimal example; it does **not** guarantee the token is still valid or the target endpoint is healthy. Production systems require full validation and clear status semantics.

## 6. Reading KV v2 and Logging Only Curated Observability Data

The snippet below uses `VaultKeyValueOperations` with KV v2 mount `secret`. It never logs the DTO or `VaultResponseSupport<T>`.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

public final class GatewaySecretLoader {

    private static final Logger log =
            LoggerFactory.getLogger(GatewaySecretLoader.class);

    private final VaultKeyValueOperations kv;

    public GatewaySecretLoader(VaultOperations operations) {
        this.kv = operations.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
    }

    public GatewaySecretDto load() {
        long started = System.nanoTime();

        try {
            VaultResponseSupport<GatewaySecretDto> response =
                    kv.get("payments/gateway", GatewaySecretDto.class);

            if (response == null || response.getData() == null) {
                log.warn("vault_operation=kv_read outcome=missing resource=gateway");
                throw new SecretConfigurationException(
                        SecretFailureCode.MISSING_SECRET);
            }

            GatewaySecretDto secret = response.getRequiredData();
            validate(secret);

            log.info("vault_operation=kv_read outcome=success resource=gateway");
            return secret;
        } finally {
            long durationMs =
                    (System.nanoTime() - started) / 1_000_000L;
            log.debug(
                    "vault_operation=kv_read resource=gateway duration_ms={}",
                    durationMs);
        }
    }

    private static void validate(GatewaySecretDto secret) {
        if (secret.getApiKey() == null
                || secret.getApiKey().isBlank()
                || secret.getEndpoint() == null
                || secret.getEndpoint().isBlank()
                || secret.getTimeoutSeconds() == null
                || secret.getTimeoutSeconds() < 1
                || secret.getTimeoutSeconds() > 120) {
            throw new SecretConfigurationException(
                    SecretFailureCode.INVALID_SECRET);
        }
    }
}
```

The example assumes `SecretFailureCode` and `SecretConfigurationException`, defined next. The log uses an **application-defined constant** label `resource=gateway`, never dynamic paths or credential values from input data. Production applications should record status and latency via appropriate observability tools; the readable log syntax here illustrates safe fields.

### 6.1. Stable Error Codes Instead of Secret Content

```java
public enum SecretFailureCode {
    MISSING_SECRET,
    INVALID_SECRET,
    VAULT_UNAVAILABLE
}
```

```java
public final class SecretConfigurationException
        extends RuntimeException {

    private final SecretFailureCode code;

    public SecretConfigurationException(SecretFailureCode code) {
        super(code.name());
        this.code = code;
    }

    public SecretFailureCode code() {
        return code;
    }
}
```

`SecretConfigurationException` carries only a **payload-free error code**. To classify policy denials (403), authentication, TLS, HTTP, or deserialization errors further, build an error-translation layer at the integration boundary based on **error type/status**, never appending raw responses into the message.

One important point: the loader example above does not yet catch exceptions thrown by `kv.get(...)`. I/O, Vault policy, authentication, and deserialization exceptions can propagate to callers. In production, establish an **exception boundary** to classify and handle them before logging or returning client responses; do not assume logging success and missing data alone protects every error path.

### 6.2. Do Not Log Paths or Metadata Indiscriminately

In the example, `"payments/gateway"` is a fixed path chosen in source code. If a path includes a tenant ID or dynamic user info, **never** place the raw path in logs, exceptions, or metric labels. Use a static label like `resource=gateway` and record only vetted metadata.

If using `Versioned<T>` to track KV v2 storage versions, you may record the loaded version number when operations genuinely require it, but never log the full `Versioned<T>` object. Storage version differs from schema version, token lifetime, and lease ID; never infer that "version incremented" means credentials expired or all clients refreshed.

## 7. Handling Exceptions at the API Boundary

In web applications, internal Vault-reading errors should be translated into **information-bounded public responses**. Example with Spring Web:

```java
public record PublicError(String code, String message) {
}
```

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class PublicExceptionHandler {

    @ExceptionHandler(SecretConfigurationException.class)
    public ResponseEntity<PublicError> secretUnavailable(
            SecretConfigurationException ex) {

        // Do not expose DTO, secret path, stack trace, or cause to the client.
        return ResponseEntity
                .status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new PublicError(
                        "SERVICE_CONFIGURATION_UNAVAILABLE",
                        "Service is temporarily unavailable"));
    }
}
```

This snippet handles only the application-defined `SecretConfigurationException`. Other exceptions from the Vault client, converters, or system layers need appropriate handlers/paths; otherwise, the framework may generate unintended responses or error logs. At the same time, do not use a catch-all handler that hides critical outages; **classifying root causes** for operations and **restricting output** to clients coexist as twin goals.

### 7.1. Categorized Error-Handling Matrix

| Error Category | What Operations Need to Know | Must Never Log or Return |
|---|---|---|
| Secret does not exist | `MISSING_SECRET`, static adapter name | Full dynamic path, payload |
| Missing field or wrong type | `INVALID_SECRET`, safe field name when appropriate | Bad values, DTO/Map objects, raw JSON |
| Workload authentication failed | `AUTHENTICATION_FAILED` category, failure count | Vault token, client secret, auth request body |
| Vault policy denied | `ACCESS_DENIED` category, vetted role/mount if needed | Credentials and restricted tenant/path info |
| Connectivity/TLS error | `VAULT_UNAVAILABLE`, latency, retry count | Headers, bodies, authentication details |
| Transit decrypt failed | `TRANSIT_OPERATION_FAILED`, operation name | Base64 plaintext, ciphertext, or sensitive context |
| PKI issue failed | `PKI_ISSUANCE_FAILED`, error category | `private_key`, raw issuance response |

**Do not classify purely by `ex.getMessage()`**: messages are descriptive text and can change across client versions. Classify by exception type and structured HTTP status/details when available, then map to a standardized enum or internal error code.

### 7.2. Preserving Diagnostic Context Without Duplicating Secrets

Dropping the `cause` completely is not always desirable; doing so can hinder outage investigation. A practical pattern uses two channels:

1. **Standard/public log sink:** error code, operation type, duration, outcome, and vetted correlation identifiers.
2. **Restricted high-privilege diagnostic channel:** vetted exception details with strict access controls and retention; still never blindly logging full requests/responses or credentials.

If you cannot guarantee the safety of an underlying exception's contents, **do not** call `log.error("...", ex)` on a general sink. An error-handling policy encompasses not only Java statements, but also web framework settings, log appenders, APM agents, and log collectors.

## 8. Leak Paths Beyond `toString()` to Audit

### 8.1. HTTP Wire Logging

An HTTP client sends:

```text
GET /v1/secret/data/payments/gateway
X-Vault-Token: <vault-auth-token>
```

or a Transit encrypt POST whose body contains Base64 `plaintext`. Enabling **wire logging** or full request/response logging can record:

- `X-Vault-Token` headers and other auth material.
- KV bodies containing API keys/passwords.
- Base64 plaintext before Transit encryption or after Transit decryption.
- PKI private keys when issuance returns a private key.
- Paths/roles/namespaces with internal context.

Never assume debug logging in Spring, `RestTemplate`, `RestClient`, Reactor Netty, or proxies outputs only metadata. Check the exact logger configuration, interceptors, HTTP request/response logging, and redaction features of the libraries **actually in use**.

**Safe approach:** disable body and header logging on the Vault client by default; emit bounded business-level events like `kv_read.success` or `transit_encrypt.failed`. If specific headers must be inspected, configure an explicit allowlist rather than logging everything and trying to scrub it with regexes.

### 8.2. APM, Distributed Tracing, and Baggage

Tracing agents can capture URLs, query parameters, exceptions, headers, bodies, or developer-added custom attributes. Never put tokens, dynamic paths with tenant IDs, or secrets into `Span.setAttribute(...)`, MDC, or baggage. Baggage propagates across services and spreads far beyond a single local log line.

Example of **allowed** structured attributes:

```text
span.name = "vault.kv.read"
attribute["vault.operation"] = "kv_read"
attribute["vault.resource"]  = "gateway"
attribute["vault.outcome"]   = "success"
```

Avoid:

```text
attribute["vault.secret"] = "<secret-value>"
attribute["http.request.header.x-vault-token"] = "<vault-token>"
attribute["vault.raw_response"] = "{...}"
```

These lines illustrate dangerous attributes, not real agent configuration recommendations.

### 8.3. Metric Labels and Cardinality

Never use `apiKey`, emails, user IDs, dynamic secret paths, or request IDs as metric labels. Beyond the security risk, high-cardinality label combinations drive up cost and degrade observability. Example of a reasonable metric:

```text
vault_client_operations_total{
  operation="kv_read",
  resource="gateway",
  outcome="success"
}
```

The `resource` label here comes from a **finite set defined in application code**, never from secret contents. With Micrometer or similar systems, also review histograms/timers, exemplars, and automatic HTTP client tags.

### 8.4. Actuator, Configuration, and Diagnostic Endpoints

Spring Boot Actuator or diagnostic endpoints can expose configuration properties, beans, exceptions, or environment details. Enforce access controls, sanitize/hide sensitive values, and disable unnecessary endpoints. Configuration property masking **does not replace** keeping Vault-secret DTOs out of REST serialization and logs.

### 8.5. Test Failures, Assertions, and Snapshots

Even test and CI environments can leak secrets if real data is used in:

```java
// Never use with real secrets:
// assertEquals(expectedSecret, actualSecret);
// assertThat(dto).isEqualTo(expectedDto);
// System.out.println(vaultResponse);
```

When an assertion fails, test frameworks often print both expected and actual values. Use dummy fixtures only, assert on non-sensitive properties or public behavior, and avoid snapshotting entire Vault responses.

## 9. A Purpose-Built Safe Log Summary Type

Instead of passing full DTOs to a logger, define **explicitly safe log events**. For example:

```java
public enum SecretOperation {
    KV_READ,
    TRANSIT_ENCRYPT,
    TRANSIT_DECRYPT,
    PKI_ISSUE
}
```

```java
public enum OperationOutcome {
    SUCCESS,
    MISSING,
    INVALID_DATA,
    ACCESS_DENIED,
    FAILED
}
```

```java
public record SafeSecretLogEvent(
        SecretOperation operation,
        OperationOutcome outcome,
        long elapsedMillis) {

    public SafeSecretLogEvent {
        if (operation == null || outcome == null) {
            throw new IllegalArgumentException(
                    "Missing operation/outcome");
        }
        if (elapsedMillis < 0) {
            throw new IllegalArgumentException(
                    "elapsedMillis cannot be negative");
        }
    }
}
```

Because this record **contains no secret, path, or exception fields**, its auto-generated `toString()` cannot print secret values. A **field allowlist** approach is usually far safer than "serializing raw DTOs and hoping regex masking catches everything".

Example:

```java
SafeSecretLogEvent event = new SafeSecretLogEvent(
        SecretOperation.KV_READ,
        OperationOutcome.SUCCESS,
        12);

log.info("{}", event);
```

Defining a dedicated log type also helps code reviews: if someone tries to add `String token` to `SafeSecretLogEvent`, the change stands out immediately in the event schema and can be rejected before deployment.

### 9.1. Why "Regex Masking" Should Not Be the Only Defense

Suppose a log formatter only looks for field names `password` or `token` and replaces them with `***`. A DTO may still contain:

- `apiKey`, `clientSecret`, `privateKey`, `authorization`, or legacy field names missing from the regex.
- Nested `Map`s with externally supplied keys.
- Multi-line Base64 plaintext or PEM blocks.
- Secret strings passed inside exceptions without field labels.

Regex masking in appenders or collectors can serve as defense in depth, but it is insufficient to prove "no secret is ever logged". The best defense is **never placing secrets into logged objects in the first place**.

## 10. Spring Vault Specifics: KV, Versioned, Transit, PKI, and Leases

### 10.1. KV and Typed DTOs

`VaultResponseSupport<GatewaySecretDto>` maps payloads into DTOs. Adapters can validate required fields while **reporting only field names**:

```java
if (dto.getApiKey() == null || dto.getApiKey().isBlank()) {
    throw new SecretConfigurationException(
            SecretFailureCode.INVALID_SECRET);
}
```

Never concatenate `dto.getApiKey()` into an exception "to make debugging easier". When JSON has missing fields or type changes, investigate naming conventions, converters, and schemas using dummy data or permitted metadata—not by turning on raw response logging in production.

### 10.2. `Versioned<T>` and KV v2 Metadata

With `VaultVersionedKeyValueOperations`, applications receive `Versioned<T>` containing `data` and version details. Separate them cleanly:

```text
Versioned<GatewaySecretDto>
  ├── getData()       → DTO containing secret, DO NOT LOG
  ├── getVersion()    → storage version, evaluate against logging policy
  └── getMetadata()   → curated metadata, classify before logging
```

Never log the entire `Versioned<T>` just to capture the version. Extract only the version field needed, evaluate whether logging/metrics actually need it, and keep metadata out of business DTOs.

### 10.3. Dynamic Secrets and Tokens/Leases

A dynamic database credentials response may hold a username, password, and lease info. Token and lease IDs are session/access management identifiers, not values to emit in routine logs. When observing renewals or revocations, record operation type, status, latency, and error category rather than raw credentials or lease IDs.

Never assume that having an `expiresAt` or `leaseDuration` field on a DTO means Spring Vault automatically renews or revokes it. Dedicated token/lease lifecycle mechanisms are required. Safe logging and lifecycle management are separate responsibilities.

### 10.4. Transit Encrypt/Decrypt

In Vault Transit, `plaintext` in an encrypt request or decrypt response is typically Base64 of the original bytes. **Base64 is trivial to decode**, so treat it as equally sensitive as plaintext. Never log:

```java
// Unsafe:
// log.debug("plaintextBase64={}", plaintextBase64);
// log.debug("decrypt response={}", response.getData());
```

Transit ciphertext `vault:vN:...` should not be printed by default either. To track failures, log `operation=transit_decrypt`, `outcome=failed`, and a stable error code. If a key uses `context`, protect context values as well when they contain tenant identifiers or sensitive classifications.

### 10.5. PKI Issuance and Private Keys

Certificate issuance responses may contain `certificate`, `issuing_ca`, `serial_number`, `private_key`, and `ca_chain`. Among these, `private_key` is critically sensitive. Never print the full `VaultResponse` or issuance DTO.

To monitor certificate expiration, parse the certificate with `CertificateFactory` and inspect the allowed `notAfter` field; there is no need to log private keys or raw PEM blocks. Expose issuer/subject/serial details only when permitted by security policy.

## 11. Testing Against Secret Leaks via Representations and Errors

### 11.1. Unit Test for `toString()`

Place a recognizable **dummy** sentinel string in the DTO and verify that log-facing string representations omit it:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class GatewaySecretDtoSafetyTest {

    private static final String FAKE_SECRET =
            "FAKE_SECRET_DO_NOT_LOG_12345";

    @Test
    void dtoToStringDoesNotExposeSecret() {
        GatewaySecretDto dto = new GatewaySecretDto();
        dto.setApiKey(FAKE_SECRET);
        dto.setEndpoint("https://payments.internal.example");
        dto.setTimeoutSeconds(15);

        String text = dto.toString();

        assertFalse(text.contains(FAKE_SECRET));
        assertTrue(text.contains("redacted"));
    }

    @Test
    void publicResponseDoesNotHaveSecretField() {
        GatewaySecretDto dto = new GatewaySecretDto();
        dto.setApiKey(FAKE_SECRET);

        GatewayStatusResponse status =
                GatewayStatusMapper.toPublicStatus(dto);

        assertFalse(status.toString().contains(FAKE_SECRET));
    }
}
```

In this test, `GatewayStatusMapper.toPublicStatus(dto)` is the helper from Section 5.2. This verifies that public output paths **contain no secret material**, never as an excuse to use production credentials in fixtures.

### 11.2. Testing Serialized JSON of Public DTOs

A safe `toString()` alone is not enough; verify that serialized public JSON contains no secrets:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class PublicStatusJsonTest {

    @Test
    void publicJsonDoesNotContainSecret() throws Exception {
        String fakeSecret = "FAKE_SECRET_DO_NOT_LOG_12345";

        GatewaySecretDto dto = new GatewaySecretDto();
        dto.setApiKey(fakeSecret);

        GatewayStatusResponse publicDto =
                GatewayStatusMapper.toPublicStatus(dto);
        String json = new ObjectMapper()
                .writeValueAsString(publicDto);

        assertFalse(json.contains(fakeSecret));
        assertFalse(json.contains("apiKey"));
        assertFalse(json.contains("api_key"));
    }
}
```

This scenario tests only **one specific mapper and DTO**. In a web application, test HTTP serialization with the actual converter and configuration, and ensure responses never include secret DTOs through nested fields.

### 11.3. Testing Exceptions and Error Codes

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;

class SecretConfigurationErrorTest {

    @Test
    void exceptionMessageIsStableAndDoesNotRevealPayload() {
        String fakeSecret = "FAKE_SECRET_DO_NOT_LOG_12345";

        SecretConfigurationException ex =
                new SecretConfigurationException(
                        SecretFailureCode.INVALID_SECRET);

        assertEquals(SecretFailureCode.INVALID_SECRET, ex.code());
        assertFalse(ex.getMessage().contains(fakeSecret));
    }
}
```

This tests the application-created exception message. To test **Spring Vault/HTTP client exception causes** as well, add integration or fault-injection tests, route outcomes through the exception boundary, and inspect actual logs and HTTP responses.

### 11.4. Capture Logs Rather Than Only Reading Code

In projects using SLF4J + Logback, attach a test appender such as `ListAppender<ILoggingEvent>` to capture logs from a logger and assert the sentinel string never appears:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;

import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

class SecretLoggingTest {

    @Test
    void doesNotEmitSecretValue() {
        Logger logger = (Logger) LoggerFactory
                .getLogger("vault.security.example");
        Level originalLevel = logger.getLevel();

        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);
        logger.setLevel(Level.INFO);

        String fakeSecret = "FAKE_SECRET_DO_NOT_LOG_12345";
        try {
            GatewaySecretDto dto = new GatewaySecretDto();
            dto.setApiKey(fakeSecret);

            GatewayStatusResponse safeStatus =
                    GatewayStatusMapper.toPublicStatus(dto);
            logger.info(
                    "operation=kv_read configured={}",
                    safeStatus.configured());

            String recorded = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .reduce("", (a, b) -> a + "\n" + b);
            assertFalse(recorded.contains(fakeSecret));
        } finally {
            logger.detachAppender(appender);
            logger.setLevel(originalLevel);
            appender.stop();
        }
    }
}
```

This snippet requires `logback-classic` on the test classpath and tests only the logger configured in the test. It illustrates logging **curated status** instead of secret-bearing DTOs; in real applications, invoke the actual processing path between attaching the appender and asserting. When multiple appenders or agents are active, test each critical sink or enforce centralized config checks. Never assume one simple unit test proves every framework and agent is configured safely.

### 11.5. Essential Test Matrix

| Scenario | What to Verify |
|---|---|
| DTO containing `apiKey`, password | `toString()` exposes no values |
| Newly added Lombok/`record` types | Generated `toString()` policy remains safe |
| Jackson serializes API response objects | Public response DTOs contain no secrets |
| Missing field during KV read | Error messages contain only codes/field names, no payloads |
| JSON mapping type mismatch | Exceptions/causes are not logged raw outside policy |
| Vault returns 403 or token expires | Logs error code and status without tokens/headers |
| HTTP wire logging enabled accidentally | Config check or test catches logged bodies/headers |
| Transit encrypt/decrypt | No Base64 plaintext, ciphertext, or context logged |
| PKI issue | No PEM private key or raw issuance response logged |
| Metrics/traces | No secrets in tags, MDC, baggage, or span attributes |
| Failing CI assertions/snapshots | Never prints real secrets; uses dummy fixtures |

## 12. Pre-Deployment Review Checklist

When reviewing a Spring Vault change, verify:

1. **Data path:** which DTOs, services, loggers, and serializers can see the secret after it leaves Vault?
2. **DTOs:** are there `record.toString()`, Lombok `@Data`, public getters, or nested objects exposing secrets?
3. **Error messages:** is anything concatenated with `dto`, `response`, `value`, JSON bodies, or `ex.getMessage()`?
4. **Exception boundaries:** are 403s, network errors, mapping errors, and missing secrets categorized with safe public messages?
5. **HTTP client:** do any interceptors, wire loggers, or debug configs log `X-Vault-Token` or request/response bodies?
6. **Observability:** are metrics, traces, MDC, baggage, tags, and request IDs vetted and bounded?
7. **PKI/Transit:** are Base64 plaintext, ciphertext, PEM private keys, and contexts protected across every step?
8. **Tests:** do tests with dummy sentinels verify no leaks through `toString()`, JSON, exceptions, and primary log sinks?
9. **Operations:** do log collectors, retention periods, access controls, and support tools comply with secret policies?
10. **Rotation:** when secrets rotate, do clients/caches update and continue logging **status** instead of credential values?

Prevent leaks at the source first. Collector-side redaction or masking is a secondary safety net, not a justification to log entire DTOs and hope filters catch everything.

## 13. Practice Exercises

### Exercise 1 — Fixing a Logger That Exposes a DTO

Given:

```java
VaultResponseSupport<GatewaySecretDto> response =
        kv.get("payments/gateway", GatewaySecretDto.class);

log.info("Vault response={}", response);
log.debug("Secret data={}", response.getData());
```

Rewrite this to:

- Check `response == null` before calling `getData()`.
- Validate the DTO without putting field values into exceptions.
- Log only operation type, outcome, and duration or a fixed resource label.
- Never log raw `response`, DTOs, `Map`s, or tokens.

**Hint:** Apply `GatewaySecretLoader` and an allowlisted event from Sections 6 and 9.

### Exercise 2 — Lombok and JSON

Given the DTO:

```java
@lombok.Data
public class CredentialsDto {
    private String username;
    private String password;
    private String clientSecret;
}
```

Identify the risks of `@Data`, two ways to redesign `toString()`, and why adding `@ToString.Exclude` alone does not stop a JSON serializer from outputting `password`. If the class must also write credentials into Vault, explain the risk of applying `@JsonProperty(access = WRITE_ONLY)` without testing serialization.

### Exercise 3 — Safe Yet Diagnosable Exceptions

An adapter currently does:

```java
try {
    return parseVaultResult(response);
} catch (RuntimeException ex) {
    log.error("Vault data={}, cause={}", response, ex.getMessage());
    throw new IllegalStateException(
            "Vault failed: " + ex.getMessage(), ex);
}
```

Propose replacement rules with error codes, access/schema error classification, no raw response logging, and no unvetted cause exposed over HTTP. When should richer diagnostic info be sent to an access-controlled sink?

### Exercise 4 — Transit, PKI, and Observability

A system emits two spans:

```text
span A: transit.decrypt
  attribute plaintext_base64 = ...

span B: pki.issue
  attribute private_key_pem = ...
```

Why are both attributes inappropriate? Redesign the span attributes to contain only operation type, outcome, latency, and a stable error code. Propose a test that detects a dummy sentinel appearing in spans, logs, or error bodies.

### Exercise 5 — Data Minimization Policy

Take three categories of info: `apiKey`, KV v2 `metadata.version`, and `request_id`. Decide which may enter standard logs, which require additional policy review, and which must be excluded. Explain why version and request ID—even though they are not credentials—must not automatically be treated as unconditionally public.

## 14. Key Takeaways

- **Never log secret-bearing DTOs**, whether `GatewaySecretDto`, `VaultResponse`, `VaultResponseSupport<T>`, `Versioned<T>`, or `Map<String, Object>`.
- SLF4J `{}`, auto-generated `record`/Lombok `toString()`, JSON serialization, exception causes, HTTP wire logging, APM traces, and metric labels can all leak data.
- Overriding `toString()` to a redacted string is a necessary defense, yet **does not** prevent serializers or reflection from reading secret fields.
- In Jackson, `WRITE_ONLY` can help inbound-only DTOs, but causes secret loss if the same DTO is used for **writes**. Prefer separate inbound/outbound DTOs and test the actual mapper.
- Rather than logging DTOs and masking afterward, **define dedicated log event types** containing only allowlisted safe fields.
- Public exceptions should carry stable error codes; internal causes should be classified and stored under access controls without letting unvetted payloads or causes escape through loggers, frameworks, or HTTP responses.
- Transit Base64 plaintext must never be logged. PKI `private_key`, Vault tokens, dynamic credentials, and lease/auth metadata must be protected according to their roles.
- Protecting secrets in observability, CI, and support workflows is just as critical as Vault policies and TLS; test against leaks with **dummy data** before shipping.

## References

- [Spring Vault — Vault Operations](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html): `VaultTemplate`, `VaultOperations`, and Vault responses.
- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV, Transit, PKI, and access APIs.
- [Spring Vault — `VaultResponseSupport<T>` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/support/VaultResponseSupport.html): typed data in responses.
- [Spring Vault — `Versioned<T>` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/support/Versioned.html): KV v2 versioned data and metadata.
- [HashiCorp Vault — Audit Devices](https://developer.hashicorp.com/vault/docs/audit): Vault audit logging and information protection policies.
- [HashiCorp Vault — Transit API](https://developer.hashicorp.com/vault/api-docs/secret/transit): Base64 `plaintext`, ciphertext, and context.
- [HashiCorp Vault — PKI API](https://developer.hashicorp.com/vault/api-docs/secret/pki): response fields when issuing certificates.
- [Jackson — `JsonProperty.Access`](https://fasterxml.github.io/jackson-annotations/javadoc/2.15/com/fasterxml/jackson/annotation/JsonProperty.Access.html): controlling deserialization/serialization direction.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): classifying log contents and avoiding sensitive data logging.
