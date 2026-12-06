# Classifying Startup-Required Data vs. Deferrable Data

## 1. Why Classify Before Integrating Vault?

A Java application using **Spring Vault** may require several kinds of data from HashiCorp Vault: service keys or credentials, KV configurations, database connection details, dynamic credentials with leases, Transit encryption results, PKI certificates, and tokens for accessing Vault itself. Not every piece of data needs to be present at the exact same moment.

For example, an `orders-api` service accepting HMAC-signed orders **must not accept orders** without the right environment's verification key. Yet sending secondary notification webhooks can pause for a few minutes, persist events to an outbox, and deliver once Vault returns. Applying one blanket policy to both forces the system either to boot with security risks or to halt completely whenever an auxiliary component blips.

Within the **Errors and Resilience** chapter of the **SPRING_VAULT** module, this lesson covers classifying data and choosing between **fail-fast startup**, **on-demand loading**, **controlled degradation**, **retries**, and **readiness**. These principles apply together across `VaultTemplate`/`VaultOperations`, Spring Cloud Vault Config Data, workload authentication, KV secrets, tokens/leases, Transit, PKI, monitoring, and integration testing.

After this lesson, you will be able to:

- Identify which data is **mandatory before serving traffic**, which data can be **loaded lazily**, and which is **required only for a single feature**.
- Express those decisions as a contract with clear ownership, failure policy, TTL, and availability tiers.
- Configure Spring Cloud Vault Config Data to load only startup-required contexts, reading remaining data on demand via Spring Vault.
- Distinguish retryable Vault errors from configuration, ACL, or invalid-data errors.
- Manage readiness, fallbacks, caches, tokens, and leases to avoid continuing with expired or revoked data.
- Write test cases proving actual startup and degraded-mode behavior.

## 2. Classification Rule: What Does That Data Protect?

Start from the **business and security contract**, then pick the library mechanism. Never decide whether a secret can wait based merely on whether an API returned `404` or `503`.

| Group | Decision Question | Recommended Behavior |
| --- | --- | --- |
| **A — Required for safe startup** | If missing or invalid, could the app authenticate wrongly, corrupt data, or fail core business logic? | Load and validate before **READY**; fail startup or keep readiness unready on error. |
| **B — Required for a specific feature** | Does only one endpoint/job need the data while other features remain safe? | Allow app startup; the affected feature reports `UNAVAILABLE`/deferred without silently skipping security checks. |
| **C — Optional or quality-enhancing** | Can the feature pause cleanly when missing without breaching primary requirements? | Lazy-load or schedule refresh; enter a designed degraded mode with metrics and recovery. |

One item can shift groups depending on **deployment role**. An mTLS certificate for server authentication on primary ingress belongs in Group A if the server must serve mTLS immediately upon accepting traffic. A certificate for calling a secondary reporting system can belong in Group B. Likewise, database credentials are mandatory for a CRUD-only service, whereas a service serving an independent cache-lookup API might defer database connections if business specifications allow.

### 2.1. Applying Classification to Spring Vault

| Data / Capability | Example Group | Rationale and Handling |
| --- | --- | --- |
| Vault URI, CA trust, workload identity for mandatory Config Data | A | Without these, the app cannot authenticate or trust Vault to fetch critical config. |
| Secret used to verify request signatures for order writes | A | Missing key must never fall back to "skip verification". |
| Transit role/key metadata for mandatory write encryption | A or B | If every write must encrypt first, block the write path until Transit is ready. |
| Dynamic database credentials for core CRUD service | A when opening traffic; independent lifecycle afterward | When lease expires, rotate/renew or reject transactions; never use expired credentials. |
| Webhook token for non-blocking notifications that do not alter order outcome | C | Hold events in an outbox and send later if business logic permits. |
| KV configuring an optional promotional feature | C | Disable feature or hold approved default state while config is absent. |
| PKI certificate for calling a secondary partner system | B | Block only the partner call flow; other endpoints stay unaffected. |
| Per-request operations such as Transit encrypt/decrypt | Per-request feature requirement | These are **runtime operations**; they cannot be pre-fetched as startup config. |

**Invariant rule:** data protecting **authentication, authorization, integrity, or mandatory encryption** must never be silently downgraded to Group C merely so the application starts cleanly.

## 3. Draft a Data Contract Before Writing Code

For every Vault-sourced input, document at least these attributes:

| Attribute | Question to Answer | Example |
| --- | --- | --- |
| **Name / Purpose** | Which flow uses it? | `orders.auth.hmac-key` for verifying incoming order signatures. |
| **Source / Path** | Which KV context or engine endpoint? | `secret/orders-api/bootstrap`. |
| **Group** | A, B, or C? | A for verification key; C for secondary webhook. |
| **Check Point** | Startup, pre-READY, or first use? | Binding and validation before accepting traffic. |
| **Missing / Failure Behavior** | Stop, refuse traffic, degrade, queue, or retry? | Missing HMAC key → refuse startup. |
| **Vault Permission** | Does workload need `read`, `update`, or other capability? | KV v2: `read` on `secret/data/orders-api/bootstrap`. |
| **TTL / Lifecycle** | Static KV, client token, lease, or cert? | KV updates by version; token has its own session TTL. |
| **Owner / Monitoring** | Who handles incidents and which metric tracks it? | Security team; metric `startup_required_secret_failure`. |

The contract clarifies the difference between **config-loading capability** and **ongoing operational capability**. A KV key loaded long ago does not mean a dynamic lease is still valid, nor that Vault can currently perform encryption on the write path.

### 3.1. Quick Decision Matrix

```mermaid
flowchart TD
    A["A Vault datum or operation"] --> B{"Can its absence cause security flaws, data loss, or core business breaches?"}
    B -->|Yes| C["Group A: mandatory before READY"]
    B -->|No| D{"Needed only by a specific feature?"}
    D -->|Yes| E["Group B: block that feature when missing"]
    D -->|No| F["Group C: deferrable / degradable"]
    C --> G["Verify config + auth + valid data"]
    E --> H["Load on demand, return explicit unavailable/deferred"]
    F --> I["Lazy load, bounded retry, monitor"]
```

**One extra check:** if falling back, would the system use an old revoked key, an expired certificate, or sensitive data no longer permitted for use? If yes, that fallback is unsafe even if the datum originally belonged to Group B or C.

## 4. Startup with Group A Data: Fail Closed

Group A data must be fetched, format-validated, and verified for usability **before the application is considered healthy to serve**. Two common patterns exist:

1. **Fail startup**: refuse to create the Spring context if mandatory data is missing or invalid.
2. **Start process, stay unready (not READY)**: useful when keeping the process alive for inspection/remediation while ingress sends no traffic until safety conditions pass. Define state transitions explicitly; never assume Spring Boot automatically knows every mandatory dependency.

Do not merely check once whether "Vault returns HTTP 200". Verify **the right secret, right environment, right format, and right policy**. For instance, an HMAC key must be non-blank and meet system key-length/quality standards; TLS must verify CA/hostname; Vault roles must grant required permissions.

### 4.1. Separating Mandatory Config Data Paths

With modern Spring Boot and `spring-cloud-starter-vault-config`, Config Data can load mandatory KV values. This example selects a **specific context** to avoid pulling optional data accidentally at startup.

```yaml
spring:
  application:
    name: orders-api

  config:
    import: "vault:///secret/orders-api/bootstrap"

  cloud:
    vault:
      uri: https://vault.example.internal:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: kubernetes
        role: orders-api
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
      kv:
        enabled: true
        backend: secret
        backend-version: 2
      fail-fast: true
```

Here `vault:///secret/orders-api/bootstrap` is a **contextual Config Data location**; adjust the path to match your mount, application name, and Spring Cloud Vault version. When the KV backend is v2, the physical API uses the `data/` segment—do not insert `data/` into the mount name or logical location manually.

If a project uses `spring.config.import: "vault://"` (the default location), Spring Cloud Vault loads enabled secret backends/contexts per its own rules. To keep mandatory and optional separated, avoid dumping every path into the default import assuming a missing secret will not affect startup. **Check context ordering, profiles, and precedence** for your library version.

Setting `fail-fast: true` helps surface connection or retrieval errors via Spring Cloud Vault's mechanism, yet **does not replace content validation**. A missing context or key can still yield empty results or omit required fields; the application must validate required values itself.

### 4.2. Binding Mandatory KV Data to a Validated Bean

Assume Vault KV v2 at `secret/orders-api/bootstrap` stores two properties (the values below are lab placeholders, not real keys):

```properties
orders.auth.hmac-key=LAB_ONLY_NOT_A_REAL_SECRET
orders.auth.issuer=orders-api
```

`spring-boot-starter-validation` is required to use `@NotBlank`. Spring Boot 3 / Java 17+ example:

```java
import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "orders.auth")
public record OrdersAuthProperties(
        @NotBlank String hmacKey,
        @NotBlank String issuer) {

    @Override
    public String toString() {
        return "OrdersAuthProperties[REDACTED]";
    }
}
```

Register via `@ConfigurationPropertiesScan` on `@SpringBootApplication` or `@EnableConfigurationProperties(OrdersAuthProperties.class)`. When a key is missing during binding, validation prevents bean creation at startup. **`@NotBlank` checks only basic presence**; in production, add validation for algorithm, key length, and issuer rules. Never write tests asserting a lab placeholder is strong enough for real HMAC.

Never log `Environment`, all properties, or `hmacKey`. Even with `toString()` redacted, secrets remain in JVM memory and can surface through heap dumps, Actuator, or application errors if those channels are left unprotected.

### 4.3. KV v2 Policies Across Data Categories

Assuming Vault has KV v2 mounted at `secret/`, workload policies can separate startup-context reads from optional-context reads:

```hcl
path "secret/data/orders-api/bootstrap" {
  capabilities = ["read"]
}

path "secret/data/orders-api/integrations/webhook" {
  capabilities = ["read"]
}
```

Each path should be granted only to the matching service account/workload. If Group C data is read by a separate service, isolate its policy/identity. For KV v2, `secret/data/...` is the ACL path for reading secrets, while `secret/metadata/...` serves a different purpose; never grant broad metadata listing permissions unnecessarily.

If Group A data also depends on **Transit** or **PKI**, check reachability of critical endpoints via appropriate non-destructive operations without creating unwanted side effects. For instance, never issue a production certificate or mint a new token every time a liveness probe runs.

## 5. Group B/C Data: Lazy Loading and Controlled Degradation

For secondary notification webhooks, the application can accept orders and store an event for later delivery, while reading `webhook.token` from Vault only when the worker delivers notifications. This differs completely from reading secrets in a constructor or `@PostConstruct` of a mandatory bean, which accidentally turns optional data into a **startup prerequisite**.

A sound pattern:

1. Do not import the webhook context into mandatory Config Data.
2. When the worker needs the webhook, read KV via `VaultOperations`/`VaultKeyValueOperations` or a secret source with its own refresh mechanism.
3. If the token is missing or unusable, record a **deferred state**, keep the unsent event in the outbox, and never pretend it was "sent successfully".
4. After a bounded wait or once Vault capability recovers, reload the secret and resume from the outbox.
5. Enforce retry limits and duplicate protection via idempotency keys if the webhook API supports them.

```mermaid
sequenceDiagram
    participant App as orders-api
    participant Out as Outbox
    participant Worker as Webhook worker
    participant V as Vault KV
    participant Remote as Webhook endpoint

    App->>Out: Save order + outbound event
    App-->>App: Return valid order result
    Worker->>V: Read token when ready to send
    alt Valid token
        V-->>Worker: Scoped token
        Worker->>Remote: Send with idempotency key
        Remote-->>Worker: Success
        Worker->>Out: Mark sent
    else Token missing or Vault transient error
        V-->>Worker: Missing / unreachable
        Worker->>Out: Keep event PENDING, emit metric
    end
```

Never distort business outcomes: if sending the webhook is **mandatory** for a transaction to count as complete, it belongs in Group A/B per the transaction contract and must not be silently demoted to Group C.

### 5.1. Example: Loading KV v2 on Demand via Spring Vault

Example Spring service injected with an auth/TLS-configured `VaultOperations`. `VaultKeyValueOperations` handles KV v2's `data/` layer, avoiding manual unwrapping of nested HTTP JSON:

```java
import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class OptionalWebhookSecretSource {
    private final VaultKeyValueOperations kv;

    public OptionalWebhookSecretSource(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    // Call only from the webhook worker or dedicated feature path.
    public Optional<String> readTokenWhenNeeded() {
        VaultResponse response =
                kv.get("orders-api/integrations/webhook");

        if (response == null || response.getData() == null) {
            return Optional.empty();
        }

        Object token = response.getData().get("webhook.token");
        if (token instanceof String text && !text.isBlank()) {
            return Optional.of(text);
        }
        return Optional.empty();
    }
}
```

This service **must not catch Vault connection errors and return `Optional.empty()` for every exception**, as that mixes missing secrets, missing ACLs, TLS errors, and Vault timeouts. The webhook coordinator must classify `VaultException`/HTTP/TLS/network errors for its client version, log appropriate warnings, enforce timeouts, and return `DEFERRED`. For `403`/auth/role errors, alert on config/permissions and avoid continuous retries; for `429`/timeout/`5xx`, apply bounded retries with backoff.

Secrets may be cached **only if the contract allows**. Caches must have bounded TTLs, invalidation rules on errors/revocations, zero arbitrary logging/disk writes, and account for KV version changes. During a Vault outage, using a "last-known-good secret" indefinitely can defeat revocation. Most importantly, **never keep using expired tokens or certificates**.

### 5.2. Expected Responses per Flow

When Vault is unavailable, distinguish clearly:

| Flow | Safe Outcome | Dangerous Outcome |
| --- | --- | --- |
| Order API requiring HMAC verification | Refuse traffic without key; if runtime verification fails, reject requests. | Skip verification or use a demo key. |
| Secondary notification webhook | Outbox holds event, worker enters `DEFERRED`, retries and alerts. | Return "sent" and drop the event. |
| Secondary reporting read API | Return dedicated error or show cached data timestamped per policy. | Present stale data as live real-time data. |
| Command requiring Transit encrypt before save | Block write path when Transit is unavailable. | Persist plaintext to encrypt later without equivalent protection. |
| Job renewing PKI cert | Controlled retry before expiry; never replace active cert with empty data. | Disable TLS checks or keep using an expired cert. |

## 6. Distinguish Vault Error Types Before Retrying

A sound resilience strategy starts with **error classification**. Using one retry loop for every failure slows startup, overloads Vault, and hides misconfigurations.

| Symptom | Typical Cause | Handling |
| --- | --- | --- |
| `400` / schema error | Invalid path, field, Base64/JSON format, engine config, or input. | Fix request/config contract; usually do not retry unchanged. |
| `401` / authentication failure | Expired client token, wrong AppRole/Kubernetes role/JWT, or broken login session. | Inspect auth lifecycle, re-auth via session manager if eligible; no infinite loops. |
| `403` / permission denied | ACL disallows path, wrong namespace, or role lacks permissions. | Block affected feature; alert config/permission error; never fall back to an uncontrolled secret. |
| `404` / missing context | Missing KV key or backend, or wrong path/version. | Group A → missing mandatory config; Group B/C → `NOT_CONFIGURED` per contract. |
| `429` / rate limited | Vault/gateway throttling requests. | Retry with backoff/jitter, capping total duration and attempts. |
| `5xx` / sealed Vault, unready standby, backend error | Infrastructure/integration temporarily unavailable. | Budgeted retry on eligible routes; monitor Vault health. |
| Timeout / DNS / TLS | Network, truststore, or connectivity failure. | Bounded timeouts; TLS trust mismatches require config fixes, not retries. |
| Expired secret lease, expired cert | Active data exceeded validity. | Rotate/renew/re-issue via proper workflow; never cache indefinitely. |

**Preserve idempotency:** retrying a KV read after timeout is far less risky than retrying dynamic credential generation, token creation, CSR signing, or secret updates. After a timeout on a **side-effecting** call, the server may already have executed even without returning a response. Design retries around endpoint semantics, request IDs, and reconciliation; never blindly repeat every `VaultOperations.write()`.

### 6.1. Retry Budget

Example policy parameters (not a mandatory universal configuration):

- Vault connect timeout of 1–3 seconds and read timeout aligned with endpoint SLO.
- Small retry cap (e.g., 2–3 retries) with exponential backoff and jitter.
- Circuit breaker opening on sustained failures so requests do not flood Vault during an outage.
- Concurrency/bulkhead limits for optional features so webhook workers cannot exhaust the main thread pool.
- For Group A at startup, define a hard max wait; on exhaustion, fail startup or stay `REFUSING_TRAFFIC`.
- For Group C, offload waiting to queues/background schedules; never block primary user requests waiting for Vault recovery.

Strike the right balance: fail-fast can stall rollouts during brief Vault blips, yet running without mandatory security invariants is far worse. Solve Vault availability through HA, readiness gating, and deployment practices rather than stripping secret checks.

## 7. Spring Cloud Vault Config Data: Do Not Confuse `optional:` with Safe Fallback

Spring Cloud Vault supports `vault://` and `optional:vault://` in `spring.config.import`. The word "optional" describes **config-location optionality**, not a promise that `401`, `403`, TLS errors, or Vault unavailability will be ignored. Exact behavior depends on Spring Boot/Spring Cloud Vault version, `spring.cloud.vault.enabled`, `fail-fast`, and error type; always test against your exact dependency versions.

An explicit test configuration without Vault might use:

```yaml
spring:
  config:
    import: "optional:vault://"

  cloud:
    vault:
      enabled: false
```

For **production** with mandatory secrets, use explicit locations, enable appropriate fail-fast policies, and validate property binding. Never use `optional:vault://` to skip mandatory secrets or fall back to demo keys. To support running without Vault in local/test setups, define dedicated profiles with **test-only values** and guarantee production profiles cannot activate that fallback.

**Do not import optional paths into mandatory startup** merely because the word "optional" appears. Read Group B/C paths via runtime APIs when needed or through dedicated workers.

## 8. Readiness, Liveness, and Degradation Capability

Keeping a Java process running is not the whole goal. An application can be **JVM-UP** while unfit to serve traffic. Spring Boot Actuator supports availability/readiness/liveness probes; tie Vault checks accurately to each feature's criticality.

| Check | What It Should Reflect | What It Must Avoid |
| --- | --- | --- |
| **Liveness** | Process is alive and not wedged in an unrecoverable internal failure. | Probing Vault directly on every probe, restarting all pods during a shared Vault outage. |
| **Readiness** | Application can serve **core functionality** under security and data contracts. | Marking every pod `NOT_READY` merely because an optional webhook failed. |
| **Feature health** | Status of webhooks, reports, partner servers, caches, or non-mandatory dependencies. | Treating an optional feature failure as reason to take down the entire service without clear rules. |
| **Vault health** | Vault endpoint/auth reachability, latency, and operational status codes. | Treating Vault health OK as proof that a specific secret exists and is valid. |

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> READY: Required secrets loaded and validated
    STARTING --> STOPPED: Required secret failed, startup aborted
    READY --> DEGRADED: Optional feature lost data
    DEGRADED --> READY: Optional feature recovered
    READY --> NOT_READY: Runtime required dependency became invalid
    DEGRADED --> NOT_READY: Runtime required dependency became invalid
    NOT_READY --> READY: Required capability safely restored
    STOPPED --> [*]
```

You can emit `AvailabilityChangeEvent` to transition `ReadinessState` when mandatory conditions change, taking care to **avoid rapid flapping** on brief dependency blips. Some workloads may return endpoint-specific errors while staying READY if they still meet their core contract; document and test that decision against business SLOs.

Also test **losing Vault after Config Data has loaded**. Static KV values already in `Environment` may keep non-Vault runtime flows working, while mandatory Transit/PKI/dynamic-lease features will stop working. Readiness must reflect **current serving capability**, not merely whether Vault succeeded at boot.

## 9. Tokens, Leases, and Certificates: Never Use Expired Data

Classifying into A/B/C does not remove lifecycle obligations for each credential type.

| Object | Critical Conditions | Proper Recovery |
| --- | --- | --- |
| **Vault client token** | TTL, permissions, auth method, parent/child token relationship. | Session manager renews/re-auths per workload; `403` from bad policy requires config fix. |
| **Dynamic database secret** | Lease ID, TTL, renewable, revocation. | Use proper lease lifecycle/rotation and actually swap datasource/connection pools. |
| **Transit key** | Operation ACLs, key version, engine availability. | Block mandatory cryptographic writes when Vault cannot execute; never leave sensitive plaintext unencrypted. |
| **PKI certificate** | Not Before / Not After, CA chain, SANs, private key, re-issuance flow. | Re-issue on schedule, validate cert before swapping, never use expired certs. |
| **KV secret** | KV version, rotation/revocation policy, read permissions. | Controlled refresh/restart/lazy reload; never use stale values past accepted windows. |

For dynamic credentials, **Spring Vault `SecretLeaseContainer`** tracks leases, renews, or requests rotation; the application must still consume events and update underlying pools/resources. For static KV, **Config Data** does not automatically hot-reload every bean. Never treat Spring Environment refresh as lease renewal.

In particular, a cached secret that was **revoked** is no longer a valid fallback. If the system cannot verify revocation per policy, reject sensitive actions rather than forcing the service to "stay green".

## 10. Designing Tests for Startup and Deferred Loading

Tests must prove the contrast between **Group A and Group C**, not merely assert `VaultTemplate` method calls. Use Vault dev/Testcontainers for KV and baseline APIs; engines requiring special licensing must use matching test environments—never assume Vault Community includes every enterprise feature.

| Test Case | Setup | Verification Target |
| --- | --- | --- |
| A1 — Valid required KV | Vault has `secret/orders-api/bootstrap`, readable by role, valid key. | Spring context starts cleanly and app reaches READY. |
| A2 — Missing required KV | Remove context or `orders.auth.hmac-key` field. | Startup/binding fails or readiness stays blocked; no default secret used. |
| A3 — Wrong-env required KV | Prod identity can read only dev path or vice versa. | ACL/validation prevents accepting wrong-environment config. |
| A4 — Malformed required KV | Blank secret, missing issuer, or key length below rule. | Validator rejects; sanitized errors never print secrets. |
| A5 — Vault unreachable at startup | Block endpoint/induce timeout before loading Config Data. | Follows configured fail-fast/timeout policy; never hangs forever. |
| C1 — Missing optional webhook secret | Webhook context does not exist. | App reaches READY; webhook marks deferred, outbox retains event. |
| C2 — Vault disconnects while webhook runs | Start app first, then block Vault before worker reads. | Core API continues per contract; webhook retries boundedly. |
| C3 — Webhook secret recovers | Create context/re-issue token, restore Vault. | Worker reloads, delivers once per idempotency, updates outbox status. |
| ACL — Insufficient permission | Token lacks `read` on required path. | `403` recorded as permission error; never falls back to admin token or demo key. |
| Lease — Dynamic credential expires | Lease revoked/expired out-of-band. | Connection pool stops assuming old credentials remain valid; rotates/recovers. |
| Readiness — Optional failure | Fail only webhook while core works. | Core readiness stays true; feature-degraded metric increments. |
| Security — Zero secret logging | Trigger errors with stack traces and HTTP responses. | Logs/health/metrics contain no tokens, API keys, or sensitive response bodies. |

### 10.1. Testing a Key Scenario

Suppose `orders-api` must verify HMAC on incoming orders while notification webhooks can wait. Scenario:

1. Create KV `bootstrap` with a valid test verification key; leave KV `integrations/webhook` absent.
2. Start the application. Verify `OrdersAuthProperties` binds and validates; core API is READY.
3. Submit a validly signed test order. Verify the order processes and the webhook event is stored as PENDING.
4. Worker attempts to read the webhook token; finding no secret, worker enters `DEFERRED` without marking sent.
5. Add the test token in Vault. Worker retries on schedule and sends the notification; outbox marks complete.
6. Delete the mandatory HMAC key and start a second instance. The new instance must refuse traffic and never substitute a demo key.
7. In the running instance, simulate HMAC key revocation/rotation via real mechanisms. Observe how the app handles key changes; one-time KV loading at startup does not automatically provide rotation support.

**Expected outcome:** the application neither treats every Vault glitch as a total outage nor silently weakens security checks just to stay READY.

## 11. Monitoring Metrics and Recovery Runbook

Useful metrics and logs:

- `vault_config_load_failures_total` by application, profile, and logical path (without secret values).
- `vault_request_failures_total` by endpoint category, HTTP status, and connection error type.
- `required_dependency_ready` or readiness status for mandatory capabilities.
- `optional_feature_degraded` and age of the oldest event in the webhook outbox.
- Retry counts, backoff durations, latency, and circuit-breaker openings.
- Lease expiry/rotation failures, token re-auth failures, and certificate age relative to `Not After`.

Runbooks should answer: **which service is blocked, which group the data belongs to, who owns the secret/path, whether the failure is 403 or infrastructure, whether retrying is permitted, whether credentials must be rotated/revoked, and when READY returns**. When mandatory data is missing, operators must restore the exact secret/identity/ACL through governed workflows—never patch code to accept empty values.

For cluster-wide Vault outages, inspect health and connectivity without broadening application token privileges. For `403`s, inspect workload role, namespace, secret path, and Vault ACLs. For expired leases or certificates, rotate/re-issue; Vault returning HTTP 200 again **does not automatically revalidate old credentials**.

## 12. Pre-Deployment Design Checklist

- [ ] Every Vault input has an owner, A/B/C group, path, usage purpose, and required timing.
- [ ] Mandatory security data has no default/demo fallback in production.
- [ ] Spring Cloud Vault imports only mandatory startup contexts and validates keys/formats.
- [ ] Vault connection details (URI, CA trust, workload auth) are ready before Config Data loads.
- [ ] Optional data loads through dedicated paths without creating unintended startup bean dependencies.
- [ ] Retries enforce timeouts, backoff, and caps; ACL/schema errors are never masked as "Vault temporarily unavailable".
- [ ] Fallbacks are explicitly defined (`DEFERRED` states, outboxes, TTL caches) without skipping security checks.
- [ ] Readiness reflects core serving capability; optional features have separate health/metrics.
- [ ] Tokens, leases, KV versions, and certificates follow proper lifecycles; revoked/expired data is never reused.
- [ ] Tested against real Vault for startup, missing data, 403, timeouts, delayed secrets, and recovery.
- [ ] Logs, traces, health endpoints, and exceptions never expose secrets or tokens.

**Remember:** **Startup-required** means data or capabilities without which the application cannot deliver core functionality safely. **Deferrable** means the system explicitly designs degradation, deferred states, and recovery without distorting business outcomes. Spring Cloud Vault Config Data fits startup configuration loading, while Spring Vault `VaultOperations` and lease/token lifecycle components fit runtime secret operations. Accurate classification determines whether an application is truly resilient or merely hiding failures.

### References

- Spring Cloud Vault — Config Data API: https://docs.spring.io/spring-cloud-vault/reference/config-data.html
- Spring Vault — Reference Documentation: https://docs.spring.io/spring-vault/reference/
- Spring Boot — Actuator Availability: https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes
- HashiCorp Vault — Dynamic Secrets and Leases: https://developer.hashicorp.com/vault/docs/concepts/lease
