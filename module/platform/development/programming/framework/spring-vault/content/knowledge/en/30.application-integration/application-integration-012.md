# Ensuring Required Secrets Are Available Before Serving Requests

A Spring Boot application can boot successfully, open its HTTP port, and accept requests—only to discover on the very first transaction that **an API key is missing**, **a KV secret is unreadable**, **the Vault token has expired**, or **dynamic database credentials were revoked**. In that state the instance looks healthy to a load balancer yet cannot perform its core function.

In the **Application Integration** chapter of the `SPRING_VAULT` module, this lesson covers defining **readiness** around required secrets and actual Vault accessibility. Spring Vault provides `VaultTemplate`/`VaultOperations` to read KV secrets and other engines; Spring Boot provides lifecycle hooks, `ApplicationRunner`, and Actuator readiness so instances **receive traffic only after critical conditions are verified**.

The goal is not "Vault returns HTTP 200," but rather:

> **An application is considered ready only when it holds valid credentials required for mandatory operations, with an explicit policy for what to do if a secret later becomes invalid.**

This lesson uses a **payment-gateway** application as its running example. It needs `partner_api_key` from KV v2 before calling its partner, uses a workload identity to authenticate to Vault, and may also use Transit, PKI, or dynamic database credentials depending on features.

## 1. "Boots Successfully" Does Not Mean "Ready to Serve"

Distinguish four signals:

| Signal | Question it answers | What does it NOT prove? |
|---|---|---|
| Process running | Is the JVM alive? | Whether all secrets loaded properly |
| Liveness | Is the app wedged badly enough to restart? | Whether Vault is reachable on every request |
| Readiness | Should this instance **accept new requests**? | That every future request will succeed |
| Business secret check | Do the key/path/version and policy satisfy required features? | Does not replace end-user authentication or authorization |

For instance, Vault's `GET /sys/health` reports the Vault server is healthy, yet `payment-gateway`'s token might lack `read` on `secret/data/apps/payments`. Thus checking Vault health **is no substitute** for reading the target secret with **the exact workload identity** the app uses.

Merely finding a secret is not enough either: `partner_api_key` might be blank, malformed, or revoked by the partner. Readiness checks should combine **data present**, **readable under the right policy**, **valid schema**, and—where safely checkable—**business validity**.

### 1.1. Three Dependency Tiers to Decide Upfront

| Dependency tier | Example | Recommended behavior |
|---|---|---|
| **Required for all requests** | Primary API key, auth signing secret | Fail fast at startup or keep readiness DOWN until loaded |
| **Required for a specific feature** | Report-export credentials | Can keep app ready if the feature is explicitly disabled; related endpoints must fail closed |
| **Per-request runtime dependency** | Transit encrypt/decrypt, dynamic PKI issuance | Verify config/permissions before taking traffic while handling runtime errors; initial probes do not guarantee the future |

**Never assume every secret must be loaded onto the heap at startup.** If a secret serves only a rare workflow, eagerly loading everything widens privileges and slows startup. Conversely, if every request needs the same secret, waiting until the first request invites failures and thundering herds.

## 2. Placing the Readiness Gate at the Right Spring Boot Lifecycle Point

Spring Boot and Spring Vault handle configuration across several phases:

```mermaid
flowchart TD
    A["Start SpringApplication.run()"] --> B["Load environment config<br/>and Config Data (if used)"]
    B --> C["Create ApplicationContext, beans,<br/>and ClientAuthentication"]
    C --> D["Run ApplicationRunner<br/>read + validate required secrets"]
    D --> E{"Secrets complete and valid?"}
    E -->|"No, strict mode"| X["Throw startup failure<br/>do not accept traffic"]
    E -->|"Not yet, readiness-only mode"| H["Health readiness = DOWN<br/>router sends no traffic"]
    E -->|"Yes"| F["ApplicationReadyEvent"]
    F --> G["ReadinessState: ACCEPTING_TRAFFIC<br/>and requiredSecrets: UP"]
    G --> I["Load balancer / Kubernetes<br/>routes requests to instance"]
    H --> D2["Bounded retry loader"]
    D2 --> E
```

`ApplicationRunner` executes **before** `ApplicationReadyEvent`. If a runner throws an exception, startup aborts—making it the right place to fail fast for mandatory secrets. A web app may already have bound its listening socket during startup before the ready event, so **never rely solely on an open TCP port**. Combine orchestrator readiness probes with guards on critical endpoints in case clients hit the instance directly.

Two valid strategies exist:

1. **Strict startup:** missing mandatory secrets throw an exception and the process never becomes ready. Fits services that cannot function safely without credentials; design restart policies and Vault dependencies to avoid crash loops.
2. **Readiness-gated startup:** the process stays alive to expose health/diagnostics and retry loading, keeping readiness DOWN until data arrives. Fits avoiding restart storms during brief Vault blips; configure probes and bounded retries carefully.

Do not mix the two accidentally: a runner that throws leaves **no process** for readiness probes to report DOWN and self-heal, whereas a runner that swallows exceptions without updating readiness creates *false ready* instances.

## 3. Two Ways to Integrate Secrets with Spring

### 3.1. Spring Cloud Vault Config Data: Secrets as Startup Configuration

With **Spring Cloud Vault**, secrets can load during the **Config Data** phase into Spring `Environment` and bind via `@ConfigurationProperties`. Illustrative config:

```yaml
spring:
  application:
    name: payment-gateway
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      authentication: KUBERNETES
      kubernetes:
        role: payment-gateway
```

Which KV paths Spring Cloud Vault reads depends on backend config, application name, and active profiles. **Do not assume `spring.config.import: vault://` automatically reads arbitrary keys at `secret/apps/payments`** without matching context configuration.

This style suits secrets consumed as properties (such as `payment.partner.api-key`), while still requiring:

- Distinguishing **mandatory** imports from `optional:vault://`; optional is wrong if missing Vault must block startup.
- Validating required properties after binding, not merely testing Vault connectivity.
- Ensuring the workload holds the right auth role/policy and no tokens sit in source control.
- Checking Spring Boot / Spring Cloud Vault version compatibility before relying on specific properties.

Example Bean Validation on bound properties:

```java
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "payment.partner")
public record PartnerProperties(
    @NotBlank String apiKey
) {}
```

Register `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(PartnerProperties.class)` along with the validation starter. `@NotBlank` blocks missing/empty values at bind time; it **does not prove** the API key hasn't been revoked by the partner.

### 3.2. Spring Vault Core: Controlled Loading with `VaultOperations`

When using **Spring Vault core** directly instead of Spring Cloud Vault Config Data, the application actively reads the KV path during startup:

```text
Workload Vault auth
    -> VaultOperations / VaultTemplate
    -> KV v2: secret/data/apps/payments
    -> Validate schema and state
    -> Store snapshot in internal holder
    -> Readiness UP
    -> Business handlers consume only valid snapshots
```

The advantage is precise control over **when loading happens**, **what counts as mandatory**, and **when to reject requests**. The trade-off is designing your own refresh, rotation, and error handling.

## 4. Spring Boot Example: Validating KV v2 Before Ready

Assume an operator mounted KV v2 at `secret/` and stored key `apps/payments`:

```json
{
  "partner_api_key": "<lab-only-api-key>"
}
```

The workload token holds read access to exact Vault path `secret/data/apps/payments`. Never confuse `apps/payments` (the relative path in Spring Vault KV operations) with KV v2's `data/` HTTP endpoint.

### 4.1. Holder for Validated Data

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Component;

record PaymentSecrets(String partnerApiKey, Instant loadedAt) {
    // Prevent logs from accidentally exposing the API key.
    @Override
    public String toString() {
        return "PaymentSecrets[REDACTED]";
    }
}

@Component
public class PaymentSecretStore {

    private final AtomicReference<PaymentSecrets> current =
            new AtomicReference<>();

    public void install(PaymentSecrets value) {
        current.set(Objects.requireNonNull(value));
    }

    public boolean isFresh(Duration maxAge) {
        PaymentSecrets value = current.get();
        return value != null
                && Instant.now().isBefore(value.loadedAt().plus(maxAge));
    }

    public PaymentSecrets required(Duration maxAge) {
        PaymentSecrets value = current.get();
        if (value == null
                || !Instant.now().isBefore(value.loadedAt().plus(maxAge))) {
            // Avoid embedding raw secrets or Vault responses in exceptions.
            throw new IllegalStateException("Required payment secret unavailable");
        }
        return value;
    }
}
```

`AtomicReference` replaces the entire snapshot atomically within a JVM. `maxAge` here is an **application-chosen internal freshness bound**, **not a Vault KV lease**: static KV v2 has no lease ID merely because a key was read. For secrets with real TTLs/expiries, check the actual deadline rather than assuming static data stays valid forever.

### 4.2. Loader Executing Before `ApplicationReadyEvent`

```java
import java.time.Instant;
import java.util.Map;
import java.util.Objects;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

@Configuration
public class PaymentSecretBootstrap {

    @Bean
    ApplicationRunner requirePaymentSecretOnStartup(
            VaultOperations vault, PaymentSecretStore store) {

        return args -> {
            VaultKeyValueOperations kv =
                    vault.opsForKeyValue("secret", KeyValueBackend.KV_2);

            VaultResponseSupport<Map> result =
                    Objects.requireNonNull(
                        kv.get("apps/payments", Map.class),
                        "Required payment secret not available"
                    );

            Map<?, ?> data = Objects.requireNonNull(
                    result.getData(),
                    "Required payment secret data not available"
            );

            Object candidate = data.get("partner_api_key");
            if (!(candidate instanceof String key) || key.isBlank()) {
                throw new IllegalStateException(
                    "Required payment secret has invalid schema"
                );
            }

            store.install(new PaymentSecrets(key, Instant.now()));
            // Never log key or result.getData().
        };
    }
}
```

If Vault returns `403`, `404`, times out, or returns invalid data, the runner aborts; in **strict startup**, that is intentional. Never catch `Exception` just to log "Vault failed" and proceed as if nothing happened.

This snippet demonstrates a single mandatory key. With multiple keys, fetch and validate **all of them** before publishing a complete snapshot; never publish partial data and mark an instance ready with only half its configuration.

### 4.3. Business Service Refuses Unready Data

```java
import java.time.Duration;
import org.springframework.stereotype.Service;

@Service
public class PartnerPaymentClient {

    private final PaymentSecretStore secrets;

    public PartnerPaymentClient(PaymentSecretStore secrets) {
        this.secrets = secrets;
    }

    public void sendAuthorizedPaymentRequest() {
        // Re-check on the request path, even if readiness hasn't flipped yet.
        PaymentSecrets value = secrets.required(Duration.ofMinutes(15));
        String apiKey = value.partnerApiKey();

        // Use apiKey when calling partner over HTTPS with a proper HTTP client.
        // Never place apiKey in URLs, logs, traces, or user responses.
    }
}
```

Because freshness is 15 minutes in this example, **a refresh mechanism must run before that deadline** if continuous serving is expected. Never copy the `Duration.ofMinutes(15)` check into production without adding refresh/rotation logic.

For REST APIs, rather than letting `IllegalStateException` turn into a stack trace, map a domain exception via `@ControllerAdvice` to HTTP 503 with a **secret-free** message whenever a mandatory dependency is unavailable. User authorization must still run before executing transactions.

## 5. Exposing Readiness with Spring Boot Actuator

A `HealthIndicator` should inspect the **already-verified in-memory snapshot**, never call Vault on every probe. If hundreds of pods hit Vault every few seconds, health checks themselves can trigger an outage.

### 5.1. HealthIndicator for Required Secrets

```java
import java.time.Duration;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("paymentSecretsHealthIndicator")
public class PaymentSecretsHealthIndicator implements HealthIndicator {

    private final PaymentSecretStore store;

    public PaymentSecretsHealthIndicator(PaymentSecretStore store) {
        this.store = store;
    }

    @Override
    public Health health() {
        return store.isFresh(Duration.ofMinutes(15))
                ? Health.up().build()
                : Health.down().build();
    }
}
```

Spring Boot Actuator derives contributor ID `paymentSecrets` from bean `paymentSecretsHealthIndicator`. Configure the readiness group to include both Boot's `readinessState` and `paymentSecrets`:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include:
            - readinessState
            - paymentSecrets
  endpoints:
    web:
      exposure:
        include: health,info
```

Standard endpoints:

- `GET /actuator/health/liveness` — application liveness state.
- `GET /actuator/health/readiness` — combined readiness including `PaymentSecretsHealthIndicator`.

When `paymentSecrets` is DOWN, aggregated readiness reports DOWN—typically HTTP 503. Omitting this health indicator from the readiness group allows a pod to report **ready even with an empty secret store**. When Actuator runs on a separate management port, ensure probes reach the right port and actually reflect serviceability.

Never expose secret values in health details. In production, restrict Actuator access and expose only high-level statuses and non-sensitive error categories.

### 5.2. Wiring Kubernetes Probes

```yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

This is a **Kubernetes container manifest snippet**, not `application.yml`. Adjust ports, paths, timeouts, and thresholds to match your deployment.

**Never tie brief Vault blips to liveness** simply because a secret read failed. Restarting every pod simultaneously when Vault flickers causes restart storms. Readiness is the proper mechanism to pause new traffic while processes recover.

On the other hand, **readiness does not block callers hitting pod IPs or ports directly**. Business handlers still need `PaymentSecretStore.required(...)` or an equivalent guard before running secret-dependent work.

## 6. Keeping Processes Alive While Waiting for Vault Recovery

In **readiness-gated startup**, do not throw from the final runner; leave the indicator DOWN, run bounded retries, and publish the snapshot only once all validation passes. One state-machine approach:

```mermaid
stateDiagram-v2
    [*] --> NO_SECRET
    NO_SECRET --> READY: Loaded and fully validated
    NO_SECRET --> NO_SECRET: Vault error / missing field
    READY --> READY: Refreshed before deadline
    READY --> STALE: Freshness exceeded / revoked
    STALE --> READY: Re-authenticated + refreshed
    STALE --> STALE: Not yet recovered
```

### 6.1. Refreshing Snapshots Without Corrupting Active Data

To refresh safely:

1. Assemble the **new snapshot** in a local variable: read all required secrets and validate every field.
2. If any part fails, **never publish a partial snapshot**.
3. Once everything succeeds, swap the `AtomicReference` once so new requests see a consistent snapshot.
4. If refresh fails, retain the old snapshot **only as long as freshness/expiry policy allows**; past the deadline, flip readiness DOWN and reject dependent requests.
5. Apply exponential backoff, jitter, timeouts, and retry caps. Never hammer Vault in a tight infinite loop.

When two values must change together (such as username/password), keep them inside one immutable record and swap atomically. Putting username and password in two separate `volatile` fields allows a request to see one new field and one old field.

A background refresh task can use `@Scheduled` with `@EnableScheduling`, or be triggered by orchestration/controllers. Note, however, that the **strict `ApplicationRunner`** in Section 4 aborts startup if the initial load fails; to wait for recovery instead, change the bootstrap behavior intentionally rather than merely adding a scheduler alongside a fail-fast runner.

### 6.2. When Vault Is Temporarily Unreachable

**No single stale-cache policy fits all secrets**:

| Secret / Capability | Can an existing snapshot be used during brief Vault outage? | Risks to control |
|---|---|---|
| Static config KV v2 | Yes, within an approved age bound | Secret may have rotated/revoked while cache lags |
| Partner API key | Depends on partner terms and freshness limit | Partner may revoke key while Vault still holds old version |
| Dynamic database credentials | Only within a **still-valid lease** and managed pool | Lease expires/revokes; new connections fail |
| Transit encrypt/decrypt | Cannot replace crypto requests with cached ciphertext | Vault must perform crypto; never export raw keys |
| PKI certificate issuance | Cannot issue new certs while CA/Vault is down | Already-issued certs follow X.509 validity; protect private keys |
| Vault runtime token | Usable while unexpired and policy still permits | Token expired/revoked; never fall back to root token |

The general rule is **fail closed without strong evidence of validity**—never fall back to plaintext or default credentials. Where caching is allowed for a specific feature, explicitly define `maximum staleness`, invalidation rules, rotation paths, and allowed survival duration.

## 7. Token, Lease, and Certificate Lifecycles Affect Readiness

### 7.1. Tokens: Holding a Secret Does Not Guarantee Continued Access

`VaultTemplate` attaches tokens supplied by `ClientAuthentication`/`SessionManager`. A previously read KV snapshot can remain in the heap even after the current Vault token expires. Readiness depends on the business contract:

- If **every request calls Vault** (such as Transit decryption), an invalid token breaks the feature's serviceability.
- If requests use only a static KV snapshot within an approved freshness window, a transient Vault outage does not necessarily force taking the entire service down.
- When tokens need renewal, `LifecycleAwareSessionManager` manages renewals within Vault limits. When renewal or re-login fails, surface auth failures explicitly.

Never treat a successfully constructed `VaultTemplate` bean as proof the token can reach Vault: client initialization does not always issue an immediate server request.

### 7.2. Dynamic Secrets: Track Real Leases

For `database/creds/<role>`, responses carry `username`, `password`, `lease_id`, `lease_duration`, and `renewable`. This data is **lifecycle-bound**, unlike static KV v2.

```text
Vault lease issued
      |
      v
Database credentials --> connection pool
      |
      +-- renewable --> continue within valid lease
      |
      +-- rotate / revoke / expire --> swap credentials, build new pool
                                 --> stop serving new requests if required DB path is lost
```

Spring Vault offers `SecretLeaseContainer` to track leased secrets and handle renewal/rotation through supported mechanisms. When using it, verify new-secret events, failure/revocation handling, and connection-pool switching. **A health indicator reporting that a secret once loaded is insufficient** if the lease expired and the pool can no longer open connections.

For databases, consider verifying **ability to execute a very lightweight query** through the configured connection pool, using strict timeouts, sane frequency, and load caps. Never call Vault's credential-issuance endpoint on every readiness probe.

### 7.3. Transit and PKI Differ from KV

- **Transit:** keys stay inside Vault. Startup can verify mount/role config and run a safe test operation using **the workload's exact permissions**, though that proves validity only at that moment. If a service only holds `encrypt`, never demand `decrypt` just for a health check and end up granting unnecessary privileges.
- **PKI:** for HTTPS/mTLS listeners, certificates may need to be issued and loaded into keystores before opening traffic. Readiness depends on loaded certificates, valid trust chains, and unexpired `notAfter`.
- **KV v2:** verify the version isn't soft-deleted/destroyed and required fields are present. KV v2 does not mint per-key leases like Database dynamic secrets.

## 8. Vault ACLs for Secret Bootstrapping

With KV v2 mounted at `secret/`, the app only needs to read `apps/payments`:

```hcl
# payment-gateway.hcl
path "secret/data/apps/payments" {
  capabilities = ["read"]
}
```

The HTTP path includes `data/` because it is KV v2; `VaultOperations.opsForKeyValue("secret", KV_2).get("apps/payments", ...)` selects the matching endpoint automatically.

The workload token **never needs** `sudo`, `root`, write permissions on `secret/data/*`, or permission to list all secrets just to bootstrap. Attach the policy above to a dedicated workload identity (e.g., Kubernetes ServiceAccount + Vault Kubernetes auth role, or AppRole/JWT), instead of distributing a static root token across instances.

When secrets span multiple namespaces or tenants, **never trust client-supplied tenant/path names** to build Vault paths. Mandatory secret names belong in server config; if genuinely dynamic per tenant, enforce authorization and allowlist namespaces/paths to block cross-tenant access.

### Why Not Grant `list` Instead of `read`?

`list` on `secret/metadata/...` (KV v2) lets callers enumerate key names in scope. It **does not grant read access to `secret/data/apps/payments`**. Bootstrapping values requires `read` on the exact data endpoint; avoid granting `list` unnecessarily because key names themselves can leak operational metadata.

## 9. Failure Modes and Desired Behavior

| Scenario | Impact | Startup / readiness handling |
|---|---|---|
| Vault unreachable / DNS / TLS error | Cannot load new secrets | Fail-fast or readiness DOWN; bounded retries, never log credentials |
| Token unauthenticated or expired | Vault rejects operations | Check workload auth and session manager; never fall back to admin tokens |
| `403 permission denied` | Policy lacks access to required key | Never confuse with missing secret; inspect role and effective policy |
| `404` on KV v2 | Wrong mount/path, unseeded secret, unreadable version | Block readiness; verify exact `secret/data/...` path |
| Secret readable but missing field | Response violates contract | Block readiness; never use empty strings as placeholders |
| Secret rotates between two requests | Old value may stop working | Atomic refresh, invalidation/freshness, and controlled business errors |
| Vault recovers after outage | Can retry reads | Keep readiness DOWN until full validation actually passes |
| Token exists but lost permissions | Secret read or engine op returns `403` | Handle as permission failure; never auto-escalate privileges |
| DB lease expires | Pool cannot open valid connections | Refresh credentials/pool; if DB is mandatory, flip readiness DOWN |
| PKI cert near expiration | TLS risks failing | Rotate early, monitor `notAfter`, alert ahead of deadline |
| Probe calls Vault every 1 second | Amplifies load, risks cascading failure | Probes inspect local state; background worker refreshes at controlled intervals |
| Readiness DOWN yet endpoint called directly | Router isn't the sole barrier | Business guards check secret/expiry and fail closed |

Never throw exceptions containing raw `VaultResponse` payloads into JSON APIs. Request-time failures should return clean HTTP statuses, correlation IDs, and safe messages containing no `apiKey`/`password`/`private_key`.

## 10. Monitoring and Alerting Without Leaking Secrets

Collect:

- **Secret bootstrap success/failure** by instance, mount, and feature group—never attach secret values to labels.
- **Load duration and retry counts**, broken down by `authentication`, `permission`, `not-found`, `schema`, and `timeout`.
- **Snapshot age** and freshness deadline; time elapsed since last successful refresh.
- **Token renewal failures** and remaining TTL buckets (never put client tokens or accessors into public metrics).
- **Dynamic lease expirations** and database credential rotation/reconnect counts.
- **Readiness transitions** (UP → DOWN → UP), traffic impact, and business error rates.

In logs, record only the operation, normalized Vault path (if non-sensitive regarding tenants/customers), HTTP status, Vault request ID, and duration. **Never log** `X-Vault-Token` headers, JSON `data`, Transit plaintext Base64 strings, PKI private keys, or full bound configuration objects.

Separate alerts for **"instance failed to reach ready after startup"** vs. **"serving instance transitioned to not ready"**; causes and operational urgency often differ.

## 11. Integration Testing: Proving Real Readiness

To test Vault behavior, use an isolated test Vault (e.g., container/dev Vault in CI) with scoped roles and policies. Mocking `VaultOperations` is useful for validation unit tests, yet cannot prove ACLs, leases, or real Vault server behavior.

| Scenario | Input setup | Observed outcome |
|---|---|---|
| Complete secrets | KV v2 has valid `partner_api_key`, token has `read` | Runner succeeds; readiness UP; handler receives snapshot |
| Secret not yet provisioned | Key `apps/payments` absent | Strict startup fails or readiness DOWN; serves no requests |
| Blank / malformed field | `partner_api_key` empty, numeric, or missing | Validation fails; never reports ready |
| Token lacks ACL | Role lacks `read secret/data/apps/payments` | Receives `403`, never mistaken for blank value |
| Vault unreachable at boot | Block network or break TLS | Fail-fast or stays DOWN per strategy; no default key |
| Only half of secrets readable | Secret A present, B missing | Never publishes partial snapshot |
| Full refresh succeeds | New secret passes schema | Snapshot swaps atomically; new requests see new value |
| Refresh fails within cache window | Valid old snapshot within `maxAge` | Follows freshness policy without leaking raw error details |
| Refresh fails past deadline | Snapshot exceeds `maxAge` | Readiness DOWN and handler rejects old value |
| Liveness during Vault outage | JVM healthy while required secret unavailable | Liveness UP; readiness DOWN |
| Dynamic credential lease expires | Vault revokes/expires DB credential lease | Lease/pool manager swaps or readiness flips DOWN before new requests |
| Transit token loses permission | Encrypt-only token stripped of rights | Encrypt request fails safely; never stores plaintext instead |
| Secrets leaked in logs? | Enable debug logging in test app | Logs/traces contain zero raw secrets or Vault tokens |

### Suggested Lab

1. Seed KV v2 `secret/apps/payments` with a dummy `partner_api_key` in test Vault. Bind a workload role reading only `secret/data/apps/payments`.
2. Start the app with `PaymentSecretBootstrap` and confirm `GET /actuator/health/readiness` returns UP.
3. Delete the key or use a token lacking the ACL and restart. Under strict startup, verify startup aborts cleanly; do not assume HTTP readiness stays reachable if the process never boots.
4. Switch to readiness-gated mode if the lab requires keeping the process alive; verify readiness returns DOWN while the secret is missing.
5. Restore a schema-valid key and trigger refresh; confirm readiness returns UP once all validation passes.
6. Replace the key with an invalid value or fail refreshes past the freshness deadline; confirm readiness flips DOWN and the business handler rejects requests.
7. Stop Vault after loading a valid snapshot; observe the difference between **a KV cache within its allowed window** and **a Transit operation that must call Vault live**.
8. Verify `liveness` does not flip DOWN solely because Vault is briefly unreachable, and confirm logs contain no API keys.

For `ApplicationRunner`, you can write a `@SpringBootTest` asserting context startup fails when a key is missing, while HTTP-port readiness tests better fit a mode where the process stays alive reporting DOWN. Never merely assert `HealthIndicator.health()` returns UP after mocking fake data; include at least one test running against a **real Vault identity** to prove policies and endpoints match.

## 12. Pre-Deployment Checklist

- [ ] Classified **mandatory secrets**, feature-optional secrets, and per-request secrets.
- [ ] Decided explicitly between **strict startup** and **readiness-gated**; if mixing, conditions are consistent.
- [ ] Workload identity and `read`/`update` policies scoped to exact endpoints; zero Vault root tokens used.
- [ ] Key existence, schema, and non-blank data validated **before declaring ready**.
- [ ] If using Spring Cloud Vault, verified mandatory Config Data imports and property validation.
- [ ] If using Spring Vault core, loaded secrets before `ApplicationReadyEvent` without publishing partial snapshots.
- [ ] Readiness probe includes the secret-health contributor; liveness stays decoupled from transient Vault outages.
- [ ] Every handler guards snapshot usage even if probes lag behind.
- [ ] Defined TTL/freshness and renew/refresh/rotation plans tailored to **each secret type**.
- [ ] Zero tokens or secret payloads in logs, Actuator, exceptions, metrics, or traces.
- [ ] Tested 403/404/timeouts, missing fields, staleness deadlines, re-authentication, leases, and Vault outages.

## 13. Self-Check Questions

1. Why does a successfully created `VaultTemplate` bean still not prove the application holds the secrets needed to serve transactions?
2. Does `ApplicationRunner` execute before or after `ApplicationReadyEvent`? Why does that suit bootstrap validation?
3. If an instance must wait for Vault recovery without restarting repeatedly, should it use strict fail-fast or readiness-gated startup?
4. Why should missing secrets drive readiness DOWN rather than forcing liveness DOWN during brief Vault interruptions?
5. With KV v2 mounted at `secret/`, should the ACL grant `read` on `secret/apps/payments` or `secret/data/apps/payments`?
6. If `partner_api_key` loaded cleanly from Vault but was later revoked by the partner, can readiness guarantee the key still works upstream?
7. Why can updating two credential values in two separate fields expose an inconsistent state to concurrent requests?
8. When can a cached KV snapshot still be used, and when must operations halt immediately due to an expired lease?
9. Why shouldn't `HealthIndicator.health()` call Vault directly on every readiness probe?
10. In a service calling Transit `encrypt` directly, is checking mount health at startup enough to guarantee every future request succeeds?

**Remember:** ensuring secrets are available before serving requests is a **readiness and lifecycle contract**, not simply putting `@Value` on a bean. Fetch the right secrets via a workload identity, validate schemas, publish snapshots atomically, enforce freshness/leases, and use readiness to steer traffic—while always keeping runtime guards active when Vault or secrets change state.

## Official References

- [Spring Boot — Application availability, liveness, and readiness](https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.application-availability)
- [Spring Boot Actuator — Kubernetes probes and health groups](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)
- [Spring Boot — ApplicationRunner and CommandLineRunner](https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.command-line-runner)
- [Spring Vault — VaultTemplate and VaultOperations](https://docs.spring.io/spring-vault/reference/vault/core.html)
- [Spring Vault — KV secrets engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Vault — Authentication and token lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault — Lease management](https://docs.spring.io/spring-vault/reference/vault/lease.html)
- [Spring Cloud Vault — Config Data integration](https://docs.spring.io/spring-cloud-vault/reference/config-data.html)
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — Lease concepts](https://developer.hashicorp.com/vault/docs/concepts/lease)
