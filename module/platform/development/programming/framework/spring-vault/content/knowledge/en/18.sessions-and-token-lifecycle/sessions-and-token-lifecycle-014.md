# Keeping Token Information Out of User-Facing Responses

## 1. Purpose and context

In the **SPRING_VAULT** module, Java applications use Spring Vault and `VaultTemplate` to access HashiCorp Vault: reading KV secrets, encrypting via Transit, using PKI, or interacting with other secrets engines. Whether authenticating via Kubernetes/JWT, AppRole, userpass, or a workload identity mechanism, after logging in the application typically receives a **Vault token** to call Vault according to granted policies.

This lesson belongs to the **Sessions and Token Lifecycle** chapter and focuses on a security boundary: **a Vault token is internal backend state, not business data to return to application users**. An HTTP endpoint may only need to return a functional status, processing result, or message. Accidentally returning `auth.client_token`, `X-Vault-Token`, a token accessor, session metadata, or an entire Vault object creates a risk of leaking Vault access.

After this lesson, you will be able to:

1. Identify where Vault session/token data must stay within a Java application.
2. Separate **Vault authentication** from **authenticating users calling your application's API**.
3. Design allowlist DTOs so responses cannot accidentally leak tokens and sensitive metadata.
4. Handle error messages, logging, HTTP headers, tracing, and monitoring without exposing credentials.
5. Use `VaultTemplate`/`SessionManager` in their proper role across the token lifecycle, including during renewal and re-login.
6. Write integration tests inspecting **the entire actual HTTP response**, rather than looking only at what the UI renders.
7. Respond when a token has leaked and distinguish token revocation from secret rotation.

> **Core principle:** Any token capable of calling Vault must be treated as a credential. Expose only explicitly approved fields across trust boundaries for each API. Even admin endpoints must not implicitly return the application's Vault token.

## 2. Data classification: what must never appear in an API response?

A Vault login may return a response like the **simulated** example below:

```json
{
  "auth": {
    "client_token": "<VAULT_TOKEN_REDACTED>",
    "accessor": "<TOKEN_ACCESSOR_REDACTED>",
    "policies": ["default", "orders-read"],
    "lease_duration": 1800,
    "renewable": true,
    "token_type": "service"
  }
}
```

In practice, token lookup can also return `id`, `entity_id`, `creation_time`, `expire_time`, `path`, and identity metadata. Some secrets engines return `lease_id`, `lease_duration`, or private keys/credentials.

| Data | Characteristics | Should it be returned to API users? |
| --- | --- | --- |
| `auth.client_token`, `X-Vault-Token`, `VaultToken` value | **Bearer credential** usable to call Vault | **No**; never put in JSON, headers, cookies, URLs, or errors |
| `token_accessor` / `auth.accessor` | Reference ID to the token; usable with admin lookup/revoke APIs per permissions | **No**; restrict to authorized admin/audit systems |
| `auth.policies`, `entity_id`, `token_type`, `auth.metadata` | Internal identity, permission, and auth structure details | Do not include in ordinary business responses |
| `auth.lease_duration`, `renewable`, `expire_time` | Vault session lifecycle details | Emit only to sanitized internal telemetry, never return by default |
| `lease_id` from dynamic secret | Lease identifier for a dynamic credential/secret | Do not expose to business users; manage in internal lease layer |
| KV secret values, PKI private keys, Transit key material | Business secrets or keys | Do not return unless the API has an **explicit approved provisioning purpose** with strict protection |
| Vault's `request_id` | Request correlation ID, not a bearer token itself | Minimize exposure; prefer the application's own correlation ID |
| Order status, notice, or approved public feature flag | Authorized business data verified for sensitivity | Yes, via a defined DTO |

**A token accessor is not a token for reading secrets directly**, yet it remains sensitive administrative metadata: with appropriate permissions, it can be used in lookup/revocation operations. Never include accessors in public responses or casual logs.

Another case is Vault's **response wrapping token**: this too is a credential usable to unwrap data per policy and TTL. If an application designs a secret-delivery flow using response wrapping, it must be a dedicated API with an explicit threat model and approved permissions. Never return a wrapping token accidentally by serializing raw Vault responses.

### Do not confuse three types of tokens

- **Vault token:** used by the backend to call HashiCorp Vault. This is the asset protected in this lesson.
- **End-user access token/JWT:** may be sent by a browser or mobile client to your API itself. Rules for issuing/returning it belong to your application's user authentication system and require separate policies.
- **Input token/JWT used to log into Vault:** such as a Kubernetes ServiceAccount JWT or AppRole `secret_id`; must also remain inside trusted backend boundaries.

Even when multiple strings are named `token`, never take the backend's `VaultToken` and send it to the frontend so the frontend calls Vault directly. That breaks the boundary between the application and the secrets manager.

## 3. Architectural boundary: Vault is an internal backend service

```mermaid
flowchart LR
    U["Browser / Mobile / Client"] -->|HTTPS + user auth| C["REST Controller"]
    C --> D["Application Service"]
    D --> V["VaultTemplate"]
    A["ClientAuthentication"] --> S["SessionManager"]
    S -->|Internal Vault token| V
    V -->|X-Vault-Token over TLS| H["HashiCorp Vault"]
    H -->|Secret / operation result| V
    V --> D
    D -->|Select public fields| R["Response DTO"]
    R --> C
    C -->|Bounded JSON| U
```

These are two independent authentication loops:

1. **Client → application:** Spring Security or an equivalent mechanism authenticates the caller and checks business authorization.
2. **Application → Vault:** Spring Vault authenticates the application/workload and acquires a Vault token. `SessionManager` manages that token for `VaultTemplate` to use.

`SessionManager` is Spring Vault's interface for managing a Vault session. `LifecycleAwareSessionManager` can renew tokens and manage lifecycles appropriately; `AbstractVaultConfiguration` normally configures a lifecycle-aware session manager. Business services simply call high-level `VaultTemplate` APIs without pulling tokens out of the session manager into responses.

Two patterns to contrast:

| Approach | Consequence |
| --- | --- |
| `VaultTemplate` reads secret; service extracts needed fields into a DTO | Maintains a clean boundary between internal data and client-facing data |
| Controller returns `VaultResponse`, raw `Map`, auth response, or `VaultToken` directly | Risks leaking metadata, secrets, or newly added sensitive backend fields |
| Service returns `SessionManager.getSessionToken()` to the frontend | Frontend gains backend credentials, violating privilege separation |
| Controller calls a Vault HTTP endpoint and forwards full body and headers | Risks forwarding `auth`, `lease_id`, `client_token`, `X-Vault-*`, and internal errors |

**No frontend layer can "hide" data that already arrived at the browser.** If the browser Network tab receives JSON containing a token, omitting that field from UI rendering does nothing to protect the token.

## 4. Bad vs. good response patterns

Suppose an application exposes `GET /api/orders/public-notice` to display maintenance notices, while KV v2 stores both public notices and internal config together.

Simulated internal data read from Vault:

```json
{
  "enabled": true,
  "publicMessage": "Payment service maintenance at 22:00",
  "paymentApiKey": "DEMO_SECRET_DO_NOT_EXPOSE",
  "privateCallbackUrl": "https://internal.example.invalid/callback"
}
```

### Don't: pass raw Vault data out in the response

```java
@GetMapping("/api/orders/public-notice")
public VaultResponse unsafe(VaultTemplate vaultTemplate) {
    return vaultTemplate
            .opsForKeyValue("kv", KeyValueBackend.KV_2)
            .get("apps/orders-notice");
}
```

This snippet illustrates a **design flaw** and must never be used in production. It returns the entire `VaultResponse`, including secret data containing `paymentApiKey` and any new fields added later. Even if this response **does not include the Vault token** by default, returning raw data leaks application secrets. If similar code is used with a login or token-lookup response, the risk is even worse because authentication credentials appear directly.

Also never do this:

```java
// Anti-pattern: NEVER return the Vault session token.
@GetMapping("/api/debug/vault-token")
public String unsafeToken(SessionManager sessionManager) {
    return sessionManager.getSessionToken().getToken();
}
```

Never create a debug endpoint like this in real environments. `VaultToken.getToken()` returns the bearer token value; anyone receiving it can call Vault directly with the token's full permissions.

### Do: define a response with explicitly allowed fields

Expected HTTP response:

```json
{
  "enabled": true,
  "message": "Payment service maintenance at 22:00"
}
```

This response contains only the two display properties. Internal field names, API keys, session tokens, Vault policies, and token TTLs never appear. Using an explicit DTO lets code review verify exactly what is allowed to leave the service.

## 5. Implementation with `VaultTemplate` and a safe DTO

The example below uses **Java 17+**, Spring Boot, and Spring Vault. Assume `VaultTemplate` is configured with workload authentication (Kubernetes/JWT, AppRole, or appropriate method), KV v2 is mounted at `kv`, and path `apps/orders-notice` exists.

### 5.1. Least-privilege Vault policy for the workload

```hcl
path "kv/data/apps/orders-notice" {
  capabilities = ["read"]
}
```

This policy lets the application read only the needed secret. It does not permit listing all of Vault, managing tokens, or modifying data. If the app uses Transit/PKI, grant permissions per **specific business endpoint** instead of broad admin policies.

### 5.2. Specify a public DTO

```java
package example.orders.api;

// Dedicated response for HTTP clients. Contains no token, policy, or secret fields.
public record PublicNoticeResponse(
        boolean enabled,
        String message
) {}
```

Never declare `Map<String, Object>` or `VaultResponse` as a public response type when a predictable contract can be defined. Here a `record` fixes the field list; adding any new field requires an intentional code change.

### 5.3. Service reading KV and selecting fields

```java
package example.orders.service;

import java.util.Map;

import example.orders.api.PublicNoticeResponse;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PublicNoticeService {

    private final VaultKeyValueOperations kv;

    public PublicNoticeService(VaultOperations vaultOperations) {
        // "kv" is the KV v2 mount; Spring Vault constructs the /data/... endpoint.
        this.kv = vaultOperations.opsForKeyValue("kv", KeyValueBackend.KV_2);
    }

    public PublicNoticeResponse getCurrentNotice() {
        VaultResponse response = kv.get("apps/orders-notice");

        if (response == null || response.getData() == null) {
            throw new NoticeUnavailableException();
        }

        Map<String, Object> data = response.getData();
        Object enabled = data.get("enabled");
        Object publicMessage = data.get("publicMessage");

        if (!(enabled instanceof Boolean) || !(publicMessage instanceof String)) {
            throw new NoticeUnavailableException();
        }

        // Only these two fields cross the API boundary.
        return new PublicNoticeResponse((Boolean) enabled, (String) publicMessage);
    }
}
```

Minimal business exception definition:

```java
package example.orders.service;

public final class NoticeUnavailableException extends RuntimeException {
    public NoticeUnavailableException() {
        super("Public notice cannot be loaded");
    }
}
```

The service never calls `getSessionToken()` or reads `auth.client_token`. `VaultOperations` is supplied by Spring Vault with its session configuration, and the framework uses the token solely for requests sent to Vault. Even when the secret contains `paymentApiKey`, the service **never puts that field into the DTO**.

In projects using Spring Cloud Vault, ensure the `VaultOperations`/`VaultTemplate` bean uses the intended auth/session config. Never construct a separate `VaultTemplate` with a fixed token or store tokens inside HTTP response objects.

### 5.4. Controller returning only the DTO

```java
package example.orders.api;

import example.orders.service.PublicNoticeService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class PublicNoticeController {

    private final PublicNoticeService noticeService;

    public PublicNoticeController(PublicNoticeService noticeService) {
        this.noticeService = noticeService;
    }

    @GetMapping("/public-notice")
    public PublicNoticeResponse currentNotice() {
        return noticeService.getCurrentNotice();
    }
}
```

The controller layer knows nothing about Vault auth role names, tokens, token accessors, or TTLs. It knows only the business data contract. This design helps prevent token exposure even when Vault authentication mechanisms change in the future.

A safe DTO **does not replace** API authentication and authorization: endpoints for customers, admins, or internal callers still require separate Spring Security/authorization checks. If data from Vault is a secret approved for delivery to a specific client, build a dedicated provisioning API with access controls, lifetimes, and auditing; never treat returning secrets as default DTO behavior.

## 6. Keep tokens out of logs, errors, and HTTP headers

Protecting JSON responses is necessary but insufficient. Tokens can leak through many other channels:

| Leakage point | Common mistake | How to protect |
| --- | --- | --- |
| JSON response | Returning `VaultResponse`, `auth`, or serializing objects holding tokens | Allowlist DTO; test raw HTTP responses |
| HTTP headers | Copying all upstream Vault headers downstream, including `X-Vault-Token` | Emit only defined response headers; never forward internal auth headers |
| Cookies | Storing a Vault token as a browser session cookie | Use **application** sessions/tokens; keep Vault sessions backend-only |
| Query string / redirect URL | Putting tokens in `?token=...`, `Location`, or callback URLs | Never put tokens in URLs; URLs end up in history and access logs |
| Exception messages | Returning `exception.getMessage()` or `toString()` from Vault client | Return static error codes and messages; keep details in restricted internal channels |
| Application logs | Logging full requests, responses, auth headers, exceptions, or `VaultToken` | Redaction, field-allowlisted structured logging, avoid DEBUG/TRACE in prod |
| APM/tracing | Auto-capturing request/response bodies, headers, URLs | Strip `Authorization`, `X-Vault-Token`, `client_token`, and secret fields |
| Metrics | Using tokens or accessors as labels | Use counts, outcomes, categorized auth/mount types; never use credentials as labels |
| Actuator/diagnostics | Exposing `/env`, `/configprops`, heapdump, thread dump | Restrict endpoints, permissions, network access, and value-masking policies |
| Crash/heap dumps | In-memory credentials captured in diagnostic files | Restrict capture privileges, storage, and retention; enforce strict access controls |

Although Vault's audit device typically HMACs sensitive string values, **Java application logs do not receive that protection automatically**. Never assume logging `VaultResponse` or HTTP bodies in your app will be masked by Vault.

### Logging examples to avoid

```java
// WRONG: logs the token directly and risks credential exposure.
// logger.info("Vault token={}", sessionManager.getSessionToken().getToken());

// WRONG: logs raw response that may contain auth metadata or secrets.
// logger.debug("Vault response={}", response);

// DO: log only non-sensitive operational metadata.
logger.info("Vault operation={}, result={}", "read-public-notice", "success");
```

Even logging only the `accessor` must follow operational authorization rules, since accessors support administrative token actions. Do not log full accessors just because "it isn't the raw token."

## 7. Safe error handling in Spring Boot

This is an often-overlooked risk:

```java
// WRONG: may expose internal messages and system details.
return ResponseEntity.status(500)
        .body(Map.of("error", vaultException.getMessage()));
```

Some exceptions carry internal paths, metadata, or data from upstream responses. Never assume every Spring Vault exception is safe to return verbatim. Define a simple error contract containing no tokens, passwords, private keys, or raw error messages.

### Illustrative error handler

```java
package example.orders.api;

import example.orders.service.NoticeUnavailableException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.vault.VaultException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class SafeApiErrorHandler {

    record ApiError(String code, String message) {}

    @ExceptionHandler(NoticeUnavailableException.class)
    public ResponseEntity<ApiError> missingNotice() {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new ApiError(
                        "NOTICE_UNAVAILABLE",
                        "Notice is temporarily unavailable"));
    }

    @ExceptionHandler(VaultException.class)
    public ResponseEntity<ApiError> vaultFailure() {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(new ApiError(
                        "BACKEND_TEMPORARILY_UNAVAILABLE",
                        "Service is temporarily unavailable"));
    }
}
```

The example above uses HTTP 503 for both to keep the lesson simple. In real production systems, distinguish **transient** failures (Vault unavailable, timeout) from **internal configuration/permission** errors (wrong policy, wrong auth role) to pick appropriate HTTP codes, alerts, and retries. Crucially, **never forward raw 403/500 statuses or error bodies from Vault externally**, because frontend callers must never learn backend Vault permissions.

Safe response:

```json
{
  "code": "BACKEND_TEMPORARILY_UNAVAILABLE",
  "message": "Service is temporarily unavailable"
}
```

You can add an **application-generated** `requestId` for log correlation; it must not be a Vault token or accessor. For Vault 403 errors, inspect internal logs/audits to tell ACL failures from expired tokens without exposing policy details or admin paths to clients.

## 8. Do not treat `@JsonIgnore` as the sole line of defense

Jackson supports `@JsonIgnore` and serialization-restricting annotations. However, relying solely on annotations inside internal objects carries risks:

- A teammate may create a new DTO and forget the annotation.
- Returning a `Map` or `JsonNode` bypasses annotations on the original class.
- Nested objects, exception bodies, or other API responses can still expose tokens.
- Accidental field renames or library-added fields can leak unreviewed data.

Compare:

```java
// Risky: public model includes sensitive fields and tries to hide them with annotations.
class MixedResponse {
    public String notice;
    @com.fasterxml.jackson.annotation.JsonIgnore
    public String vaultToken;
}

// Better: public contract has no place to hold a token at all.
record PublicNoticeResponse(boolean enabled, String message) {}
```

In good design, **tokens do not exist in public response models in the first place**. Annotations can act as defense-in-depth for internal objects serialized elsewhere, yet an allowlist DTO remains clearer and easier to test.

Similarly, global regex filters dropping fields named `token` are unreliable: tokens appear under other field names, and legitimate business fields named `token` may have nothing to do with Vault. Classify data at the source and define explicit contracts.

## 9. Token lifecycle still runs entirely inside the backend

Crucially, **you never need to expose the Vault token to clients for it to be renewed or replaced**. Spring Vault provides:

- `ClientAuthentication`: logs into Vault via Kubernetes, JWT, AppRole, userpass, etc., and receives a token.
- `SessionManager`: supplies tokens to requests; `getSessionToken()` is an internal method, not a helper for building API responses.
- `LifecycleAwareSessionManager`: manages token lifecycle, scheduling renewals when renewable and handling re-login per configuration when tokens become unusable.
- `VaultTemplate`: performs KV/Transit/PKI operations using the internal session; controllers receive only results processed by business services.

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Controller + Service
    participant S as SessionManager
    participant V as Vault
    B->>C: GET /api/orders/public-notice
    C->>S: Acquire internal Vault session
    alt No token yet or cannot continue
        S->>V: Re-login with workload auth credentials
        V-->>S: New Vault token + TTL
    else Token still valid
        S-->>S: Use existing session / renew when appropriate
    end
    C->>V: VaultTemplate reads KV using session token
    V-->>C: KV data
    C-->>B: { enabled, message }
    Note over B,V: Vault token never appears in traffic with the browser
```

Vault token TTL is an operational matter **between the application and Vault**. Users never need `client_token` or `renewable` to view a notice. If "user session expired" must be returned by the app, that must reflect the **application session** managed by client-facing authentication; never infer user login lifetime from Vault token TTL.

### Lifecycle transition scenarios

| Scenario | Internal handling | HTTP response to user |
| --- | --- | --- |
| Vault token valid | `VaultTemplate` keeps using session | Normal business DTO |
| Token near TTL and renewable | `SessionManager` attempts renewal via appropriate mechanism | Business DTO if operation succeeds |
| Token expired/revoked, re-login possible | Uses `ClientAuthentication` to re-login | Business DTO after recovery |
| Re-login fails or Vault unreachable | Logs internal error, backs off by error type, alerts | Safe app error code; never exposes credentials |
| A secret lease needs renewal/revocation | Manages lease via appropriate Vault mechanism | Returns business status only when authorized |
| Suspected token leak | Revokes/rotates/re-logs in per incident process | Never returns new token in response as a "fix" |

Never use one Vault user's token for all clients without per-user authorization. Even when API responses leak no tokens, the backend must enforce **caller authorization**, preventing an API from reading backend secrets on behalf of unauthorized users.

## 10. Logging, Actuator, tracing, and supporting infrastructure

### 10.1. Restricted Actuator configuration

For apps using Spring Boot Actuator, you can start with an illustrative configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

This limits management endpoints exposed over HTTP and hides sensitive config values in those endpoints if enabled elsewhere. In production, still protect `health`/`info` access according to sensitivity, and block data exposure via heap dumps, thread dumps, log files, and other debug mechanisms.

### 10.2. Tracing and proxy rules

If traffic passes through gateways, reverse proxies, service meshes, or APMs:

- Never record raw `Authorization`, `X-Vault-Token`, `X-Vault-Wrap-Token`, cookies, passwords, or service account JWTs.
- Never auto-capture request/response bodies containing secrets or Vault auth responses.
- Protect backend ↔ Vault transport with TLS and CA/hostname verification.
- Use metric labels like `operation=kv_read`, `result=success`, `auth_method=kubernetes`—never credential strings or accessors.
- Trigger alerts on login/renew/revoke failures, 403 spikes, latency, and availability; tokens do not belong on dashboards.

Vault's audit device logs Vault-side activity and HMACs most sensitive strings by default, yet audit access and configuration still need protection. Logs collected by **Spring Boot, proxies, SDKs, or APMs** are separate systems; verify every single one.

### 10.3. Avoid creating support shortcuts that accidentally leak data

Common troubleshooting anti-patterns:

- Creating `/debug/vault-login` returning the raw auth response to "check TTL."
- Pasting `curl -v` containing token headers into support tickets.
- Printing the entire data `Map` when secret parsing fails.
- Putting tokens into MDC/correlation IDs to join logs.
- Using tokens as Prometheus labels for easier request filtering.
- Copying raw Vault HTTP responses into JSON errors for the frontend to parse.

To inspect TTL, use lookup/renewal telemetry in **internal** monitoring with proper privileges. A lab CLI example can extract only non-credential fields:

```bash
# Run in a lab environment with a securely provisioned token.
# Do not print id or accessor fields; do not save raw responses.
vault token lookup -format=json |
  jq '.data | {ttl, renewable, creation_ttl, expire_time}'
```

Even this TTL value should not necessarily go to clients. An app API might return a coarse status like `available=true` if business logic requires it, without surfacing token identifiers or policies.

## 11. Testing against token leaks

Do not unit test DTOs alone. Test at the **HTTP boundary**: full status, headers, body, and error responses. Use a dev/Testcontainers Vault or controlled Vault mock with **dummy** tokens to avoid leaking real credentials in test output.

### Test matrix

| Scenario | Expected outcome |
| --- | --- |
| KV read succeeds, secret has extra `paymentApiKey` field | HTTP JSON contains only `enabled` and `message` |
| Vault auth returns dummy `client_token` and `accessor` | Neither value appears in the application's HTTP response |
| Vault token renews between two requests | Business response contract stays identical, no TTL metadata added |
| Vault token expires and session re-logs in cleanly | Returns normal DTO; new token never exposed |
| Vault returns 403 due to wrong policy | Client receives app error code; no raw Vault error/headers/token |
| Vault timeout/unavailable | Sanitized error response; zero credentials in logs/traces |
| Secret missing | Contract-compliant business error, never raw Vault data/metadata |
| New secret field added to KV v2 | New field does not appear in JSON response |
| Unauthorized access to Actuator/log endpoints | No sensitive config, tokens, heap, or logs exposed |
| Spring Vault/Jackson version upgrade | Snapshot/schema tests still permit only public fields |

### Example HTTP-level JSON inspection

When running integration tests with `MockMvc` or hitting a test app, inspect the **actual response body**:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Set;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PublicNoticeResponseIT {

    @Autowired MockMvc mockMvc;
    @Autowired ObjectMapper objectMapper;

    @Test
    void publicResponseOnlyHasApprovedFields() throws Exception {
        // Test Vault fixture must contain valid data and
        // dummy values in internal fields such as paymentApiKey.
        String json = mockMvc.perform(get("/api/orders/public-notice"))
                .andExpect(status().isOk())
                .andReturn()
                .getResponse()
                .getContentAsString();

        JsonNode payload = objectMapper.readTree(json);
        Set<String> fields = new java.util.HashSet<>();
        payload.fieldNames().forEachRemaining(fields::add);

        assertThat(fields).containsExactlyInAnyOrder("enabled", "message");
        assertThat(json).doesNotContain(
                "DEMO_SECRET_DO_NOT_EXPOSE",
                "client_token",
                "accessor",
                "lease_id",
                "paymentApiKey");
    }
}
```

This test template assumes an external test Vault fixture is prepared; it does not start Vault itself. In real tests, **plant unique dummy sentinel values in source data and auth responses**, then verify those sentinels never appear in response bodies, headers, error responses, or captured logs. Do not treat the absence of a field literally named `token` as sufficient: tokens can be printed inside a `message` field or error text.

To verify HTTP headers, inspect `result.getResponse().getHeaderNames()` against an allowlist across both `2xx` and `4xx/5xx` paths. Tests should measure what clients actually receive, not rely solely on `@JsonIgnore` in domain models.

### Testing without causing real leaks

- Use only test/dummy tokens in fixtures; never commit live Vault tokens.
- If a real Vault is needed for integration tests, use an isolated instance, least-privilege policies, short TTLs, and token/lease cleanup.
- For logging and APM checks, test with recognizable sentinels to prove redaction works without real secrets.
- Never print full Vault HTTP requests/responses into CI artifacts or test reports.

## 12. Incident workflow when a Vault token was accidentally returned

Suppose an API release accidentally returned `auth.client_token` to clients. Treat that token as **potentially copied**, even if the frontend UI never displayed it.

1. **Stop further exposure:** halt or patch the endpoint, deploy an allowlist-only response DTO, and disable logging/forwarding of auth responses outbound.
2. **Identify the token and blast radius:** via protected audit and admin sources, verify Vault policies, token type, TTL, and actions performed using the issued token. Never paste the token into incident reports.
3. **Revoke related credentials:** use Vault token revocation or accessor-based admin revocation if authorized; assess child tokens and dynamic secret leases that may be affected.
4. **Replace with a valid session:** let the workload re-authenticate via a secure auth mechanism so the app stays operational and clients never receive the new token.
5. **Purge secondary copies:** check browser caches, proxies, CDNs, API logs, traces, APMs, screenshots, test artifacts, and tickets that may have stored the token; purge/restrict access per organizational procedure.
6. **Post-incident monitoring:** watch for anomalous Vault calls, abused permissions, accessed endpoints, dynamic secret/credential issuance, and alert coverage.
7. **Add regression tests:** test sentinels, DTO schemas, logging, and error paths to prevent recurrence.

**Merely waiting for TTL to expire is usually insufficient** if the token could already be abused within its remaining window. Meanwhile, revoking a Vault token can invalidate dependent leases and affect running workloads; coordinate with secret rotation and application recovery plans.

## 13. Pre-release API review checklist

| Review question | Passing sign |
| --- | --- |
| Does the controller return `VaultResponse`, `VaultToken`, or internal `Map`? | No; returns approved DTO only |
| Do new KV fields automatically appear in the response? | No; DTO stays fixed unless code changes |
| Does any code call `getSessionToken().getToken()` to build a response? | No |
| Does the API forward raw auth/error headers from Vault? | No |
| Does the error handler return `Exception.getMessage()` directly? | No; uses safe error codes/messages |
| Do logs, traces, or metrics contain tokens/accessors/passwords/secrets? | No; capture/redaction verified |
| Do user APIs and Vault workloads enforce separate permissions? | Yes; both API authorization and Vault ACL apply |
| Do renew/re-login require clients to receive tokens? | No; handled internally by session manager |
| Do integration tests use dummy sentinels to check body/headers/error leaks? | Yes |
| Is there an incident revocation and audit-check procedure if a token leaks? | Yes |

## 14. Summary and practice exercise

Principles to remember:

- **Vault tokens belong strictly to the backend.** `SessionManager` and `VaultTemplate` manage token usage, renewal, and re-login; application HTTP clients never need the token.
- Never forward raw `VaultResponse`, auth responses, `VaultToken`, secret `Map`s, or raw exceptions to the frontend.
- Return data via **allowlist DTOs**. Public API models should have no token fields in the first place.
- Tokens can leak through **headers, error bodies, logs, traces, Actuator, heap dumps, and CI artifacts** even when happy-path JSON is clean.
- Token accessors, session metadata, and `lease_id` are also internal operational data requiring access control.
- Test full HTTP responses and error paths with **dummy sentinels**; never use real secrets/tokens as test fixtures.
- When a credential leaks, assess access blast radius, perform controlled revocation/rotation, and purge copies across supporting systems.

**Practice exercise:** Create a test KV v2 secret containing `enabled`, `publicMessage`, and a private field `paymentApiKey` holding a dummy sentinel. Use `VaultTemplate` to read the secret and implement `GET /api/orders/public-notice` returning strictly the two public fields. Try adding a field named `auth.client_token` with a dummy value to KV and confirm the endpoint response stays unchanged. Trigger a 403 or timeout from dev Vault and inspect the error response and captured logs. Finally, explain why neither the Vault token nor newly added secret fields can "automatically appear" in responses as features evolve.

## References

- [Spring Vault — Introduction to VaultTemplate and Session Management](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — SessionManager API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/authentication/SessionManager.html)
- [Spring Vault — LifecycleAwareSessionManager API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html)
- [Spring Vault — VaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html)
- [HashiCorp Vault — Token auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/token)
- [HashiCorp Vault — Tokens and token lifecycle](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [HashiCorp Vault — Audit devices and protecting sensitive data](https://developer.hashicorp.com/vault/docs/audit)
- [OWASP — API Excessive Data Exposure](https://owasp.github.io/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/12-API_Testing/03-Excessive_Data_Exposure)
