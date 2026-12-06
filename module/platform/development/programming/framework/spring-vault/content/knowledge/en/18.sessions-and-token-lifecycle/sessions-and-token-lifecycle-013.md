# Testing Renewal Failures, Expiration, and Closing ApplicationContext in Spring Vault

Java applications using **Spring Vault** typically authenticate with **HashiCorp Vault** via `ClientAuthentication`, obtain a Vault token through `SessionManager`, and send requests via `VaultTemplate`. When a token or secret lease expires, the application can start returning `403 permission denied`, failing secret reads, failing to create database credentials, or failing to request PKI certificates. A subtler bug is **closing Spring's `ApplicationContext` while renewal tasks keep running or the session is not cleaned up according to its lifecycle**.

This lesson belongs to the **Sessions and Token Lifecycle** chapter and focuses on how to **test renewal failures, expiration, and closing `ApplicationContext` (shutdown/cleanup)**. Examples use short-TTL Vault tokens in a test environment, JUnit 5, Spring `VaultTemplate`, and Vault API inspection. The goal is to pinpoint failures accurately across the **authentication, session, lease, and lifecycle** layers while keeping applications compliant with least-privilege policies across KV secrets, Transit, or PKI.

## 1. Distinguishing token, session, and secret lease lifecycles

| Object | What does it represent? | Who manages it? | Common expiration failure |
| --- | --- | --- | --- |
| **Login credential** | Kubernetes JWT, AppRole `role_id/secret_id`, GCP identity, client cert, or pre-supplied token. | Workload platform and `ClientAuthentication` layer. | Cannot re-login even though Vault is healthy. |
| **Vault client token** | Permission to call Vault APIs per policy and TTL; may be renewable. | Vault, `SessionManager`, and auth config. | HTTP `403` when requesting with an expired or revoked token. |
| **Spring Vault session** | How Vault tokens are acquired, cached, used, renewed, or re-created for HTTP requests. | `SessionManager` and Spring lifecycle. | Requests use an invalid token; renewal tasks fail or fail to stop on shutdown. |
| **Dynamic secret lease** | Survival grant of a dynamic credential issued by engines like Database/PKI; has `lease_id` and TTL when applicable. | Vault secret engine; application or `SecretLeaseContainer` if configured. | DB password is revoked even while the client's Vault token remains valid. |
| **PKI certificate** | TLS identity with `notBefore/notAfter`, certificate chain, and matching private key. | PKI and TLS consumer. | TLS handshake fails due to expired cert even while Vault token stays valid. |

**Never infer one TTL from another.** For example, 20 minutes remaining on a Vault token does not guarantee a dynamic database password stays valid for 20 minutes. Renewing the Vault token also does not automatically renew an already issued dynamic secret lease or TLS certificate.

### Key classes in Spring Vault

- `ClientAuthentication` represents how login or token retrieval works. A fixed token source such as `TokenAuthentication` has a different lifecycle than mechanisms capable of re-logging in via AppRole/Kubernetes.
- `SessionManager` supplies tokens to clients. `SimpleSessionManager` provides simple management; `LifecycleAwareSessionManager` supports token lifecycle management and background operations depending on config and token type.
- `VaultTemplate` is the client sending requests to KV, Transit, PKI, auth, etc. It uses the session's token, yet a single `read()` call does not automatically manage every lease returned by an engine.
- `SecretLeaseContainer` helps manage certain secret leases and secret lifecycle events if explicitly configured by the application. It has its own lifecycle and is not just another name for the token session.
- Spring `ApplicationContext` manages bean creation/destruction. Lifecycle beans must be registered properly so cleanup callbacks run on **orderly** context shutdown.

APIs, constructors, and renewal defaults can vary across Spring Vault / Spring Cloud Vault versions. In tests, document the version in use and inspect which beans/session managers are *actually instantiated*, especially if the application constructs `VaultTemplate` manually instead of using auto-configuration.

## 2. Lifecycle states that must be proven

~~~mermaid
stateDiagram-v2
    [*] --> Login: ClientAuthentication
    Login --> Active: Vault issues token + TTL
    Login --> LoginFailed: Cannot prove identity
    LoginFailed --> [*]: Controlled error report
    Active --> Renewal: Renewal time reached
    Renewal --> Active: Renewal succeeds
    Renewal --> RenewalFailed: 403 / 5xx / timeout
    RenewalFailed --> Active: Valid retry or re-authentication succeeds
    RenewalFailed --> Expired: TTL elapsed / permission lost
    Active --> Expired: TTL elapsed / token revoked
    Expired --> Login: Mechanism supports re-login
    Expired --> RequestFailed: Cannot obtain valid token
    Active --> Shutdown: ApplicationContext.close()
    RenewalFailed --> Shutdown: ApplicationContext.close()
    Expired --> Shutdown: ApplicationContext.close()
    Shutdown --> Stopped: Stop scheduler / cleanup per token ownership
    Stopped --> [*]
~~~

Three main paths must be tested:

1. **Renewable:** an eligible token remains valid past its initial TTL milestone, business requests keep succeeding, and logins do not spike unnecessarily.
2. **Unrenewable or expired token:** the application distinguishes transient disconnects, non-renewable tokens, max TTL exhaustion, revocation, or invalidated re-login credentials. Outcomes must be observable without infinite retries.
3. **Context shutdown:** related renewal/lease tasks stop, resources are released, and tokens/leases are revoked if ownership and configuration call for it. Never assume shutdown callbacks run when a process hits `SIGKILL` or host power loss.

### Two questions to ask before every assertion

- **Was this token created by the application or pre-issued by another party?** An application should never default to revoking a shared token it does not own.
- **Which guarantees come from the framework, and which come from system configuration?** Calling `ApplicationContext.close()` does not itself prove Vault received and processed an HTTP revoke; it only triggers bean callbacks and must be observed independently.

## 3. Mandatory test matrix

| ID | Scenario | Condition actively induced | Outcome to verify |
| --- | --- | --- | --- |
| R1 | Successful renewal | Renewable service token, short TTL, auth/session supports renewal. | Token stays valid past initial TTL; evidence of renewal in Vault/audit or lookup. |
| R2 | Non-renewable token | Issue token with `renewable=false` or non-renewable type. | Does not loop pointless renewals; requests get clear failure or valid re-auth if supported. |
| R3 | Hit lifetime ceiling | Token with short `max_ttl`/explicit maximum TTL. | Renewal does not extend indefinitely past limit; handles expiration/re-auth properly. |
| R4 | Renew API returns error | Fault injection returning HTTP `403` or `5xx` at renew endpoint. | Reports error and applies bounded retry/backoff without leaking token; never fakes renewal success. |
| R5 | Network interruption | Sever path to Vault briefly. | Bounded timeouts; recovers once network returns if token/credentials stay valid. |
| R6 | Token revoked externally | Admin/test harness revokes active token. | Next call lacks permission; session re-authenticates if supported, or fails accurately. |
| E1 | True token expiration | Short TTL without renewal, observe past `expire_time`. | Requests with old token are rejected; not confused with DNS/TLS or policy errors. |
| E2 | Re-login credential invalidated | Revoke/lose AppRole secret ID or workload identity. | No new token issued; system never falls back to a root token. |
| L1 | Dynamic lease expires | Short-TTL database credential without renewal. | Old DB credential stops working on backend; app rotates connections if designed to do so. |
| C1 | Normal context close | Call `ApplicationContext.close()`. | Bean lifecycles are destroyed; no remaining renew/lease tasks for the context. |
| C2 | Concurrent/repeated close | Trigger close/stop while a renewal is in flight. | No infinite retries, no deadlocks, and no new resources created after stop. |
| C3 | Pre-issued/shared token | Configure `TokenAuthentication` with external token. | Never assume token is revoked on context close; verify exact ownership contract. |

Split the matrix into **unit tests**, **integration tests against a real Vault**, and **context lifecycle tests**. Unit tests catch retry/callback logic bugs, whereas only a real Vault proves server TTL, renewal, revocation, and policies.

## 4. Setting up a test Vault with short TTLs

Run Vault **solely for testing**, using an isolated instance or Testcontainers with a project-controlled image/tag. Never shorten TTLs or disable TLS on production Vault to test failures.

A simple learning option is a Vault dev server on a development workstation:

~~~bash
# Separate terminal. Local testing only; never deploy to production.
vault server -dev \
  -dev-root-token-id=dev-root \
  -dev-listen-address=127.0.0.1:8200
~~~

In another terminal:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="dev-root"

vault status
vault auth enable approle
vault secrets enable -path=secret -version=2 kv
~~~

If the dev server already has a KV mount at `secret/`, do not enable a duplicate; inspect `vault secrets list -detailed` and use the existing mount. The root token `dev-root` is a dummy/dedicated value for the test server and must never be used in applications or production pipelines.

### Creating a policy and AppRole for testing

~~~bash
cat > test-read.hcl <<'POLICY'
path "secret/data/orders/config" {
  capabilities = ["read"]
}
POLICY

vault policy write test-read test-read.hcl
vault kv put secret/orders/config mode=integration-test

vault write auth/approle/role/short-lived \
  bind_secret_id=true \
  token_type=service \
  token_policies=test-read \
  token_ttl=15s \
  token_max_ttl=45s \
  token_num_uses=0 \
  secret_id_ttl=10m \
  secret_id_num_uses=0
~~~

**Explanation:** the role issues `service` tokens with a 15-second initial TTL and a 45-second max TTL in this example; `token_num_uses=0` prevents the token from expiring merely from call count during tests. Actual TTLs remain bound by auth mount/system limits and active Vault policies. Read `ttl`, `renewable`, and `explicit_max_ttl` from the server response to verify test conditions before asserting.

Retrieve `role_id` and `secret_id` to test AppRole login:

~~~bash
vault read -field=role_id auth/approle/role/short-lived/role-id
vault write -f -field=secret_id auth/approle/role/short-lived/secret-id
~~~

These two values are test credentials; never commit them or print them to CI logs. In automated test suites, use protected secret injection and clean up resources afterward.

### Logging in and inspecting the token from CLI

~~~bash
# Example login request; never print full response on shared systems.
vault write -format=json auth/approle/login \
  role_id="<role-id-test>" \
  secret_id="<secret-id-test>" |
jq '{token_received: (.auth.client_token != null),
     ttl: .auth.lease_duration,
     renewable: .auth.renewable,
     policies: .auth.policies}'
~~~

When a specific token must be inspected, the test harness can hold it in memory and call `auth/token/lookup-self` using that exact token. Never print tokens to console or log files. When using the CLI to test renewal, you can run `vault token renew -increment=20s` **after confirming the CLI session uses that exact test token**; by default this renews the CLI's token, not another Java app's token. Avoid accidentally renewing the `dev-root` token sitting in environment variables. Compare TTL before/after; Vault may cap TTL by policy and max TTL, so not every renewal request grants the full requested increment.

## 5. Testing successful renewal: measuring real state

### Arrange

- Auth-method-issued token has `renewable=true` and renewal permissions matching the contract.
- Use `LifecycleAwareSessionManager` or whichever session component the framework actually configures for login/renewal.
- Pick a short lifetime for testing with enough headroom for CI latency; e.g., 15–30 s TTL and a longer max TTL.
- Attach appropriate listeners/telemetry if your Spring Vault version emits renewal events; use Vault audit/lookup to cross-check behavior.

### Act

1. Acquire a token via `SessionManager` and run a policy-permitted `VaultTemplate` read.
2. Record **issuance timestamp, server-returned TTL, non-sensitive lease/token metadata, and expected renewal milestone**.
3. Poll with a deadline past the initial TTL but before total max TTL ends while letting the app scheduler run.
4. Repeat the same KV request and inspect token/renewal status from Vault.

### Assert

- Requests before and after the initial TTL milestone succeed, **provided** renewal fired properly.
- There is evidence the server approved renewal, not just a cached HTTP 200.
- The scheduler did not mint endless new tokens or hammer renew in a tight loop.
- After closing the context, renewal activity stops per contract.

**Important proof note:** if the session automatically **re-logged in** to get a new token, requests after TTL still succeed, yet that **does not** prove renewing the old token succeeded. To test renewal specifically, track the token accessor (or an authorized observable identifier) and renewal events without logging secret token values.

## 6. Testing renewal failures and exceeding TTL

### 6.1. Renewal rejected by Vault

Errors may stem from a revoked token, non-renewable token, reaching max TTL, or policy/route changes. With a mock HTTP server or fault proxy in tests, return error responses specifically for the renew endpoint without breaking remaining endpoints.

**Required assertions:**

- Renewal failure is caught and reported via your framework version's callback/error/metric mechanism.
- Any retries are bounded or backed off, never hammering `/auth/token/renew-self` every few milliseconds.
- Bearer tokens never appear in exceptions, HTTP traces, or request bodies.
- If valid login credentials remain and the session manager is designed to re-auth, verify new session creation independently.
- When recovery is impossible, business requests fail cleanly without broadening policies or silently falling back to privileged credentials.

Receiving a single `403` is not enough to conclude renewal failed: check whether the `403` came from `renew-self`, `login`, or a KV/Transit/PKI endpoint.

### 6.2. Renewal hits timeout / HTTP 5xx

In staging/test environments, use a conditional fault proxy:

~~~text
Java + Spring Vault
  → fault proxy (only renew-self gets delayed / 503)
  → Vault test instance
~~~

Keep login and secret-read endpoints healthy to isolate the renewal failure. Once the fault is active, verify request deadlines, retry counts, and alerts. Remove the fault before TTL expires and verify the client recovers if the token remains valid; run a second scenario extending the fault past TTL to confirm the app reports expiry and re-authenticates per contract.

If you cut the **entire** network between Java and Vault, both reads and renewals fail. That tests general network fault tolerance rather than isolating renewal logic.

### 6.3. Non-renewable or max TTL reached

There is no rule that "calling renew always extends forever." Vault may cap lifetimes via TTL/token type/max TTL/explicit max TTL or auth method configuration. Inspect the token's metadata response:

~~~json
{
  "renewable": true,
  "ttl": 15,
  "creation_ttl": 15,
  "explicit_max_ttl": 0
}
~~~

This JSON object only **illustrates a subset of fields visible via token lookup**, not values guaranteed in every response. `explicit_max_ttl: 0` does not mean the token lives forever; other limits may still apply. Tests should base deadlines on actual Vault-returned metadata rather than assumed role expectations alone.

## 7. Testing expired or revoked tokens

Both `expired` and `revoked` tokens can cause API rejections, yet their failure paths and recovery behavior differ.

### Natural expiration

1. In an isolated test, create a very short-lived token with no auto-renew component.
2. Use that token to read an authorized KV secret; confirm success.
3. Poll until the server reports the token is no longer valid.
4. Call the same KV endpoint with the old token; confirm rejection without misinterpreting `403` as "secret does not exist."
5. If testing a session with re-auth capability, trigger a request through the session and verify whether the client issues a valid new token or returns the designed error.

Never rely on `Thread.sleep(15000)` as your sole assertion: CI can lag, actual TTL may differ from requested TTL, schedulers add jitter, and the token might have renewed. Deadline-driven polling and server-side evidence are far more reliable.

### Active revocation

Use a *test-only* admin token to revoke the token held by the test app. Before revoking, verify the token was **created by the test** and is not shared with anything else. After revocation, `auth/token/lookup-self` or KV reads with the old token must fail. Observe how `SessionManager` reacts afterward.

**Testing warning:** never use a root token or shared service token for revocation tests. Revoking a token can cascade to leases/child tokens depending on lineage and Vault rules; run only in an isolated environment.

### Distinguishing revocation from permission denied

| Outcome | Possibility | Follow-up test |
| --- | --- | --- |
| `auth/token/lookup-self` rejects token | Token expired, revoked, or invalid. | Check timestamps, audit events, and revoke/expiry actions. |
| `lookup-self` succeeds, KV read returns `403` | Valid token lacking capability on that path. | Check policies, KV v1/v2, paths, and `capabilities-self` if permitted. |
| Login returns `403` | Auth credentials/role rejected. | Check auth mount, identity, bind constraints, and credentials. |
| TCP/TLS failure before HTTP | Network or truststore not working. | Check DNS, port, CA, SAN, and timeouts before checking tokens. |

## 8. Testing dynamic secret lease lifecycles separately

A common mistake is testing only that `VaultTemplate` reads credentials from `database/creds/orders-reader` and concluding lifecycle handling works. In reality Vault may attach a `lease_id` and `lease_duration` to fresh credentials. Simply calling `VaultTemplate.read(...)` **does not automatically** register that lease with `SecretLeaseContainer`.

Matrix for dynamic secrets:

| Scenario | Test to implement |
| --- | --- |
| Initial credential fetch | Verify schema, `lease_id`, and TTL if the engine returns a lease. |
| Lease nearing expiration | If using `SecretLeaseContainer`, observe renewal/rotation events per config. |
| Non-renewable lease | Verify fresh credential issuance or controlled failure handling. |
| Revoked lease | Old credential loses access on target system, not just Vault API returning an error code. |
| Connection pool holding stale credential | Verify new connections genuinely use the new credential and the pool refreshed/recreated cleanly. |
| Context close | Close lease container, stop jobs, and clean up/revoke per ownership and config. |

When using Transit encryption, test token permissions and token expiration errors using an appropriate `transit/encrypt/<key>` call. For PKI, distinguish Vault-managed **lease/revocation** from **certificate `notAfter`**: a cert can expire independently of the Vault token, and rotating the token does not automatically reload a TLS keystore.

## 9. Closing ApplicationContext: what must be checked?

Spring Boot closes `ApplicationContext` on orderly application exit, such as `SpringApplication.exit(...)` or shutdown signals triggering the shutdown hook. Spring then invokes lifecycle callbacks on managed beans. Closing the context is not equivalent to a forced JVM kill.

### Scenario C1: Normal shutdown

Prepare a test app with:

- `ClientAuthentication` and `SessionManager` registered inside the context, not temporary instances created outside Spring and forgotten.
- Running renewal/lease components with telemetry counting actions.
- Any test-issued token (if testing revocation) isolated from other environments.
- `ApplicationContext` closed via `close()` inside `try/finally`.

After calling `close()`, verify:

1. `destroy`/`close` callbacks execute on lifecycle beans per contract.
2. Context renewal/lease tasks **emit zero new requests after the context stops** (allowing for races on calls started before `close()`).
3. Resources like schedulers, executors, HTTP connection pools, and listeners are released per ownership.
4. If the session manager is designed to revoke its own managed token, inspect **Vault audit/lookup** to prove revocation truly succeeded rather than inferring from callbacks alone.
5. If credentials are pre-supplied via `TokenAuthentication` and shared, never expect or force the app to revoke them on shutdown.

### Scenario C2: Renewal and close racing

Set a synchronization barrier in a mock HTTP server/fault proxy so a renewal request is in flight, then call `context.close()` from the test thread. Release the barrier and verify:

- No deadlock or infinite wait.
- No new renewal requests after the scheduler stops.
- If renew and revoke happen concurrently, the outcome never resurrects a token or starts a new session after `close()`.
- Any cleanup exceptions are logged per policy rather than reporting "shutdown succeeded" while resources leak.

Depending on framework version, an in-flight request may finish or abort when the context closes. Stable assertions focus on **final state and absence of new tasks**, rather than demanding an ungrounded callback sequence.

### Scenario C3: Container killed

`SIGKILL`, OOM kill, or power loss prevents Java from running shutdown hooks. Never stake system safety solely on `destroy()` callbacks. Layer bounded TTLs, operator/orchestrator revocation when needed, Vault-side lease expiration, and tight policy limits. In Kubernetes, check `terminationGracePeriodSeconds` and time needed for orderly drain, while always planning for missed shutdown hooks.

## 10. JUnit 5 pattern: verifying Spring context calls destroy callbacks

The example below is a **unit test of Spring's lifecycle registration mechanism**. It needs no real Vault and **does not assert a token was revoked**, yet catches cases where a resource sits outside `ApplicationContext` and never gets destroyed.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.DisposableBean;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

class ContextShutdownTest {

    static class TrackedResource implements DisposableBean {
        final AtomicInteger destroyCalls = new AtomicInteger();

        @Override
        public void destroy() {
            destroyCalls.incrementAndGet();
        }
    }

    @Test
    void closeInvokesDestroyExactlyOnce() {
        TrackedResource resource = new TrackedResource();

        try (AnnotationConfigApplicationContext context =
                new AnnotationConfigApplicationContext()) {

            context.registerBean(TrackedResource.class, () -> resource);
            context.refresh();

            assertSame(resource, context.getBean(TrackedResource.class));
            assertEquals(0, resource.destroyCalls.get());
        }

        assertEquals(1, resource.destroyCalls.get());
    }
}
~~~

When adapting this to a real Spring Vault app, verify whether the actual **`LifecycleAwareSessionManager`/`SecretLeaseContainer` beans and HTTP client** are managed by the context. Never substitute checking `TrackedResource` for an integration test. If code instantiates a session manager outside Spring, register and close it explicitly rather than expecting `ApplicationContext.close()` to discover non-bean objects.

### JUnit 5 pattern verifying invalid tokens are rejected (requires a test Vault instance)

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

class InvalidTokenIntegrationTest {

    @Test
    void vaultRejectsUnknownClientToken() {
        // Run only when a local HTTP Vault test instance is running.
        VaultEndpoint endpoint = VaultEndpoint.create("127.0.0.1", 8200);
        endpoint.setScheme("http");

        VaultTemplate vault = new VaultTemplate(
                endpoint, new TokenAuthentication("invalid-integration-token"));

        assertThrows(RuntimeException.class,
                () -> vault.read("secret/data/orders/config"));
    }
}
~~~

This example verifies an invalid token is rejected by the server/test client. In a real suite, add setup checks confirming Vault is running and assert **the specific HTTP status or version-appropriate exception type** so tests do not accidentally pass due to random socket/DNS failures. You can use Testcontainers to start Vault with a pinned image and provision auth roles, secrets, and policies in setup. The token in this example is a dummy string, not a real credential.

## 11. Deadline-based polling instead of fixed sleeps

TTL and scheduler tests should avoid assertions brittlely tied to CI machine speed. In Java/JUnit 5, use a small polling helper:

~~~java
import static org.junit.jupiter.api.Assertions.fail;

import java.time.Duration;
import java.util.function.BooleanSupplier;

final class Eventually {
    private Eventually() {}

    static void until(Duration timeout, BooleanSupplier condition)
            throws InterruptedException {
        long deadline = System.nanoTime() + timeout.toNanos();
        do {
            if (condition.getAsBoolean()) {
                return;
            }
            Thread.sleep(200);
        } while (System.nanoTime() < deadline);

        fail("Expected condition not reached before deadline");
    }
}
~~~

Example waiting until a test token can no longer be looked up or a listener receives a renewal event:

~~~java
Eventually.until(Duration.ofSeconds(30),
        () -> renewalEvents.get() >= 1);
~~~

`renewalEvents` is just a counter in the test fixture (such as an `AtomicInteger`), **not a built-in Spring Vault API**. Where Awaitility is available, prefer it over this helper. When the condition can throw transient exceptions, wrap only expected errors rather than swallowing every exception and turning config bugs into opaque timeouts.

Do not set polling deadlines beyond reasonable suite budgets. A 5-second TTL may be too tight for JVM startup and CI networking; pick values short enough to keep tests snappy yet wide enough to prevent flakiness.

## 12. Testing simultaneous errors and recovery

Not every token failure has the same fix. Test systematically:

~~~mermaid
flowchart TD
    A["VaultTemplate request failed"] --> B{"HTTP response from Vault?"}
    B -- "No" --> C["DNS / TCP / TLS / timeout"]
    B -- "Yes" --> D{"Which endpoint failed?"}
    D -- "/auth/token/renew-self" --> E["Check TTL, renewable, revoke, max TTL"]
    D -- "/auth/.../login" --> F["Check workload identity, role, auth mount"]
    D -- "/secret/... or /transit/... or /pki/..." --> G["Check token validity, policy, engine path"]
    E --> H{"Can re-authenticate?"}
    H -- "Yes, by design" --> I["Acquire new token with valid credentials"]
    H -- "No" --> J["Report error / degrade availability cleanly"]
    C --> K["Bounded retry/backoff if transient"]
~~~

### Practical scenario 1: Token renewal fails, yet requests keep working

Before a token expires, a renewal attempt fails with Vault returning `503`, while the next KV read still succeeds because the token still has TTL left. Tests must detect the renewal failure via callbacks/metrics/audit logs instead of waiting until business requests break. Once Vault recovers, verify renewal or re-auth runs per the configured session mechanism.

### Practical scenario 2: KV read returns 403 immediately after a policy change

The token has not expired, yet lost permission on the secret path. If `lookup-self` still succeeds while KV read gets `403`, renewing the token does not fix policies. Inspect identity, token policies, Vault namespace (if Enterprise), mount, and KV v2 `data` path. Tests should never treat every `403` as "session expired."

### Practical scenario 3: Agent issues token, app keeps stale copy

A Vault Agent may write a new token to a sink file, yet if the app only reads the token once at startup, the session manager keeps using the old fixed token after rotation. Tests must simulate file updates and verify the app **has a reload mechanism** or planned restart. If merely configuring `TokenAuthentication` with a fixed string, never assume Spring Vault watches external file changes on its own.

### Practical scenario 4: Context closes while renewal waits on timeout

Tests should set finite network timeouts, close the context while renewal is in flight, and verify no new jobs spawn, pools release cleanly, and shutdown does not hang forever. If cleanup HTTP cannot reach Vault, log that revocation is unverified; server TTL remains the fallback safeguard.

## 13. Monitoring and logging for lifecycle testing

| Metric / event | Meaning | Avoid logging |
| --- | --- | --- |
| `vault_auth_login_success/failure` | How often the app logs in/re-auths and failure causes. | JWT, AppRole secret ID, Vault token. |
| `vault_token_renew_success`, `vault_token_renew_failure` | Whether renewals run and why they fail. | Token string, full HTTP request/response. |
| `vault_token_ttl_remaining` | Remaining TTL from permitted metadata lookups. | Secret contents, high-cardinality accessors in metric labels. |
| `vault_secret_lease_renew_failure` | Dynamic secret lease renewal failures. | Username/password, sensitive lease data. |
| `vault_context_shutdown_duration` | Time spent running cleanup and closing the context. | Payloads containing tokens or private keys. |
| `vault_post_shutdown_renew_requests` | Whether renewal requests fire after context stop (target: 0). | `X-Vault-Token` header. |

These names are **suggested system metric names**, not default metrics guaranteed by Spring Vault. Depending on version, gather signals from listeners, sanitized logs, the Vault audit device, or HTTP client instrumentation.

Logs should include **logical service name**, auth method, HTTP status, operation (`login`/`renew`/`lookup`/`read`), timestamp, and exception type. When debugging TLS or policy errors, avoid enabling full HTTP wire logs because login bodies and headers can carry bearer credentials. Distinguish token values from token accessors: accessors are less sensitive than tokens yet still require protection under internal policy and must never appear in public labels.

## 14. Test completion criteria

A trustworthy lifecycle test suite must answer:

1. **Token source:** which `SessionManager` and auth method do requests use, and is the token app-owned or pre-supplied?
2. **Login:** succeeds for valid identities; rejected when auth role/identity is wrong.
3. **Renewal:** renewable tokens extend over time with API/lookup or event evidence, not confused with re-login.
4. **Expiration/revocation:** old tokens stop working; the designed recovery path is verified.
5. **Secret leases:** dynamic credentials/PKI are managed under their own TTLs, separate from Vault tokens.
6. **Application shutdown:** `ApplicationContext.close()` runs managed bean lifecycles and stops scheduler/lease listeners; revocation is verified separately when required.
7. **Concurrent errors:** renew vs. close, revoke vs. request, and network loss vs. re-auth cause no loops or thread leaks.
8. **Permissions:** tests use least-privilege policies, never falling back to root tokens or loosening wildcards on `403`.
9. **Observability:** errors are measured at the right layer without leaking tokens, secrets, or private keys.
10. **Repeatability:** test Vault environment is isolated, setup/cleanup are explicit, and TTLs/polling avoid false positives.

**Conclusion:** lifecycle testing in Spring Vault must prove the **normal operating path**, the **failure path when tokens or leases become invalid**, and the **resource cleanup path of `ApplicationContext`**. Deliberately testing every hop from `ClientAuthentication` → `SessionManager` → `VaultTemplate` → secret engine prevents silent session expiration, infinite retries, scheduler leaks, and using credentials beyond the permissions or lifetimes granted by Vault.
