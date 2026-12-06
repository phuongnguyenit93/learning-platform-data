# Authentication Methods That Do Not Support Non-Blocking Chains

## 1. The Problem in Reactive Spring Vault Applications

A Java application can use **Spring Vault** to read KV secrets, invoke Transit encryption, or use PKI with `VaultTemplate` (synchronous) or `ReactiveVaultOperations`/`ReactiveVaultTemplate` (reactive). Vault operations are authenticated with a **Vault client token**, typically issued after the application proves its workload identity via Kubernetes, AppRole, cloud IAM, or another mechanism.

In the synchronous model, a component implementing `ClientAuthentication` can perform the login and return a token to the client. In the reactive model, the **token acquisition path** also needs to meet non-blocking requirements. Spring Vault uses the **Authentication Steps** concept to express a login flow as steps that a reactive execution mechanism can orchestrate.

A problem arises when an existing authentication method **only supports synchronous flows**, or its steps cannot be represented by the Authentication Steps mechanism in the Spring Vault version you are using. In that situation, you cannot assume that simply switching `VaultTemplate` to `ReactiveVaultTemplate` makes the entire chain—from fetching identity, to logging in, to reading secrets—non-blocking.

> The goal of this lesson is to recognize the boundaries, choose safe deployment options, and preserve token/lease policies. Exact support for any auth method depends on your **Spring Vault version, Spring Cloud Vault version, and implementation**; do not conclude that a category such as AWS, Kubernetes, or AppRole is always supported or unsupported reactively across every release.

### Realistic Scenario

Suppose `order-service` runs on Spring WebFlux and must read a secret from KV v2 before signing a transaction or calling Transit. A legacy workload authentication library provides the method:

```java
public interface LegacyVaultIdentityProvider {

    // Synchronous method; may call HTTP, a metadata service, or read a file.
    String loginAndGetToken();
}
```

Putting `loginAndGetToken()` directly onto the WebFlux event loop can affect other requests whenever login takes significant time. The issue worsens when the token expires: multiple concurrent requests may simultaneously trigger new login attempts.

Separating **login** from **secret reads** via a session manager reduces repeated logins, but **does not automatically turn a synchronous login method into a non-blocking one**.

## 2. Components to Distinguish

| Component | Responsibility | What to Watch in Reactive Mode |
| --- | --- | --- |
| `ClientAuthentication` | Provides a synchronous login mechanism returning a token per Spring Vault's contract | Not enough to infer the implementation can run directly on an event loop |
| `AuthenticationSteps` | Represents the required steps in the authentication workflow | Requires supported steps executed properly in a reactive runtime |
| `AuthenticationStepsFactory` | Builds the step-chain description for an authentication method | Must have a matching implementation for the auth method and library version |
| Reactive session manager | Supplies tokens to the reactive Vault client and manages lifecycle per config | Login, renewal, or re-auth must also avoid blocking the event loop |
| `ReactiveVaultOperations` | Interface for calling Vault APIs via Publisher/`Mono` | Does not solve an unsupported auth method on its own |
| `VaultOperations` | Interface for calling Vault APIs synchronously | Can be used behind a dedicated blocking boundary as a transitional option |

**Authentication Steps is not a Vault policy**, nor is it a set of "authentication steps" configured directly inside the Vault server. It is a Spring Vault client-side concept for structuring actions like building requests, fetching/transforming responses, and producing a token.

Conceptual example of an authentication chain:

```mermaid
flowchart LR
    A[Workload identity] --> B[Generate login evidence]
    B --> C[Prepare HTTP auth request]
    C --> D[Vault auth endpoint]
    D --> E[Response containing client token]
    E --> F[Reactive session manager]
    F --> G[ReactiveVaultOperations]
    G --> H[KV / Transit / PKI]
```

Every piece of the diagram must have a valid execution path. If step B requires an SDK offering only synchronous HTTP, that step blocks threads if called directly. If a factory cannot express a custom challenge/response step, the flow may be unsupported even though the downstream KV access is reactive.

## 3. What Does "Does Not Support Non-Blocking Chains" Mean?

Separate four distinct cases because each has a different remedy:

| Case | Common Symptom | Meaning |
| --- | --- | --- |
| **No matching Authentication Steps factory** | The library version only exposes synchronous authentication for the chosen mechanism | You cannot enable a reactive implementation with a single property |
| **Factory exists, but a preparation step blocks** | Calling metadata SDKs, sync HTTP, slow file access, or heavy signing in the reactive flow | Risk of blocking the event loop; swap the implementation or isolate the blocking step |
| **Auth step involves an unrepresentable protocol** | Custom mechanism requiring multi-round challenge/response, callbacks, or out-of-band verification | Requires a new adapter or a different authentication architecture |
| **Factory fits, but login fails** | Vault returns 400/403, wrong role/path, expired JWT, or TLS error | Configuration/permission/connectivity error; do not jump to blaming lack of non-blocking support |

Key distinction: **an auth method that does not support Authentication Steps** differs from **an auth method that supports Authentication Steps but is misconfigured**. An exception thrown during setup may indicate an unsupported factory; a `permission denied` response from Vault usually points to mismatched auth role constraints or policies.

### 3.1. Login Includes Pre-Vault Steps

Some auth methods only send a single request to `auth/.../login` with pre-existing evidence. Others must fetch a fresh JWT, call a cloud metadata service, sign requests with AWS Signature V4, call the IAM Credentials API, or contact an internal identity issuer.

All of those actions belong to the **login path**, even if from the business service's viewpoint there is only a single secret-read call. When designing for reactive systems, inspect both platform evidence gathering and the request sent to Vault.

### 3.2. Non-Blocking Does Not Mean "Running on Another Thread"

Code wrapped in `Mono.fromCallable(...)` does not magically become non-blocking. The callable remains synchronous code when executed. Scheduling it on an appropriate executor only prevents blocking the event loop; thread counts and queued requests still require strict bounds.

Similarly, `publishOn(...)` or `subscribeOn(...)` does not turn a synchronous HTTP client into an asynchronous HTTP client. They only shift execution context. Whenever possible, prefer an authentication implementation that genuinely supports reactive flows.

## 4. Workflow for Identifying Constraints Before Picking a Solution

To avoid fixing the wrong layer, work from dependency versions down to Vault permissions:

1. **Identify the stack:** Spring Boot, Spring Vault, Spring Cloud Vault, WebFlux/Reactor, and actual cloud SDKs. Reactive auth support can vary across releases.
2. **Identify the token source:** does the application log in itself via AppRole/Kubernetes/cloud, receive a token from Vault Agent, or use an external static token? Check who handles renewal and revocation.
3. **Check supported APIs:** does the auth method have a factory/implementation supplying Authentication Steps for the reactive client in your version? Does it require extra SDKs or runtime dependencies?
4. **Find which step blocks:** fetching workload identity, reading files, calling metadata/cloud SDKs, signing payloads, talking to the auth endpoint, processing tokens, or renewing.
5. **Verify Vault:** auth mount path, role, principal/JWT bindings, namespace, TLS, and token policies. A login failure with 403 does not prove a reactive bug.
6. **Check lifecycle:** what is the token TTL, is it renewable, how is re-auth triggered, and can fresh evidence be fetched next time?
7. **Choose the right architecture:** native reactive authentication, externalized token issuance, or isolating the entire synchronous client.

Never "fix" this by calling `.block()` directly inside a WebFlux handler, or giving the application a root token to skip login. Both create serious issues: stalling request threads and over-privileging the workload.

## 5. Options When Authentication Does Not Support Reactive

### Option A — Use an Auth Implementation with Suitable Authentication Steps

This is usually the best option when your Spring Vault version directly supports it. Steps:

- Pick an auth method compatible with the **real workload identity**, not merely the easiest to configure.
- Supply the right role, auth mount, namespace, and bootstrap details per your version's properties/APIs.
- Register reactive session/authentication via the framework's mechanism; manage beans with the application lifecycle.
- Verify login, renewal/re-auth, and Vault error paths with integration tests.

For example, if the workload already receives a Kubernetes service account JWT and your Spring Vault version supports the required Authentication Steps flow, you can use Kubernetes auth with minimal Vault policies. Never assume every Kubernetes deployment is identical: current token-file reading and JWT rotation still need testing.

### Option B — Offload Token Provisioning to a Dedicated Component

A **Vault Agent**, sidecar, or identity-issuing service can handle login, refresh/renewal, and secure token delivery to the workload. The Java app consumes that token and uses the Vault client under an explicit contract.

```mermaid
flowchart LR
    A[Cloud / Kubernetes identity] --> B[Vault Agent or issuer]
    B --> C[Vault auth]
    C --> D[Protected token/secret sink]
    D --> E[Java application]
    E --> F[Vault KV/Transit/PKI]
    B -. renew / re-auth per config .-> C
```

Design considerations:

- **Token rotation:** the application must pick up new tokens in a way the client/session manager actually supports; overwriting a sink file does not guarantee a `TokenAuthentication` holding an old string updates automatically.
- **Ownership:** the agent/issuer owns token lifecycle per contract. The application must not revoke a shared or agent-managed token when a single instance shuts down.
- **Token read permissions:** lock down files/sockets/sinks and keep tokens out of logs, source repositories, and images.
- **Availability:** define whether the application rejects requests, performs bounded retries, or requires rollout if the agent fails to issue/renew a token.

This option is especially valuable when an auth method's SDK only supports blocking calls or must talk to an identity issuer outside the Java app's boundary. The trade-off is operating an extra token-provisioning component and testing handoff during rotation.

### Option C — Keep Synchronous Vault and Isolate the Blocking Boundary

When native reactive authentication is not possible, a transitional option is using **synchronous Spring Vault** behind a dedicated infrastructure layer. Reactive handlers call only an adapter, which offloads all synchronous work onto a bounded, dedicated scheduler.

Example of Spring WebFlux calling a synchronous `VaultOperations` service through Reactor:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
public final class BlockingVaultAdapter {

    private final VaultOperations vault;

    public BlockingVaultAdapter(VaultOperations vault) {
        this.vault = vault;
    }

    public Mono<String> loadRegion() {
        return Mono.fromCallable(() -> {
            // Including login/re-auth if the client needs it, everything runs
            // in this blocking context, off the Netty event loop.
            VaultResponse response =
                    vault.read("kv/data/apps/order-service");

            if (response == null || response.getData() == null) {
                throw new IllegalStateException(
                        "Vault configuration is unavailable");
            }

            Object raw = response.getData().get("data");
            if (!(raw instanceof Map<?, ?> secret)) {
                throw new IllegalStateException(
                        "KV v2 data structure is invalid");
            }

            Object region = secret.get("region");
            if (!(region instanceof String value) || value.isBlank()) {
                throw new IllegalStateException(
                        "Required region is missing");
            }

            return value;
        }).subscribeOn(Schedulers.boundedElastic());
    }
}
```

In this example, `kv` is the KV v2 mount, and `apps/order-service` is the logical secret path. When calling the raw HTTP API `VaultOperations.read(...)`, the path must be `kv/data/apps/order-service`; the workload's Vault policy also needs read access there. With `opsForKeyValue("kv", KV_2)`, the `data/` segment is handled by the library and the application passes the logical path.

**Limits of Option C:** it keeps the event loop from being blocked by Vault calls, yet it still consumes blocking threads. You must have HTTP timeouts, concurrency/backpressure limits, retry policies, and load measurements. If thousands of requests wait simultaneously on login or Vault reads, `boundedElastic` is not a magic cure. Consider a dedicated, explicitly bounded scheduler for high-load scenarios.

This approach is also **not a pure reactive session**. Avoid arbitrarily pairing `ReactiveVaultTemplate` with a synchronous provider lacking Authentication Steps, because the components may not share tokens/sessions cleanly across lifecycles.

## 6. Business Code Using `ReactiveVaultOperations` When Auth Is Compatible

Once a properly configured `ReactiveVaultOperations` bean exists, the business service should only handle data and outcomes:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;

import reactor.core.publisher.Mono;

@Service
public final class ReactiveOrderSettings {

    private final ReactiveVaultOperations vault;

    public ReactiveOrderSettings(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    public Mono<String> loadRegion() {
        return vault.read("kv/data/apps/order-service")
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                                "Vault configuration is missing")))
                .map(this::extractRegion);
    }

    private String extractRegion(VaultResponse response) {
        Map<String, Object> envelope = response.getData();
        if (envelope == null) {
            throw new IllegalStateException("Vault response is empty");
        }

        Object nested = envelope.get("data");
        if (!(nested instanceof Map<?, ?> secret)) {
            throw new IllegalStateException("KV v2 payload is invalid");
        }

        Object region = secret.get("region");
        if (!(region instanceof String value) || value.isBlank()) {
            throw new IllegalStateException("Required region is missing");
        }

        return value;
    }
}
```

The service has no direct knowledge of `role_id`/`secret_id`, service account JWTs, AWS credentials, Vault client tokens, or Authentication Steps configuration. Auth paths and roles are determined by infrastructure; Vault policies restrict granted permissions. When the application switches auth methods or delegates token issuance to Vault Agent, secret-reading business code needs no rewrite as long as the Vault interface matches.

One thing to verify independently is **the lifecycle of the reactive auth/session beans**. A `Mono` returning the right data does not prove login is non-blocking; some custom authentication code might still run blocking calls during startup or renewal.

## 7. Traps When Manually "Wrapping" a Synchronous Method with Reactor

### 7.1. Calling `block()` or Sync Login on the Event Loop

Wrong example:

```java
// Do not do this inside a WebFlux handler.
public Mono<String> handler() {
    String token = legacyIdentityProvider.loginAndGetToken();
    return reactiveVault.read("kv/data/apps/order-service")
            .map(response -> token); // Also accidentally leaks the token!
}
```

This snippet has two flaws: invoking synchronous login on the request thread, and accidentally returning the token in the response payload. Wrapping the rest in a `Mono` cannot undo blocking work that already happened before the Publisher was constructed.

If legacy code forces blocking execution, isolate **the entire blocking operation** inside an adapter with a scheduler, timeouts, and concurrency caps; never return the token in responses.

### 7.2. Using `subscribe()` for Ad-Hoc Login Inside a Service

An uncoordinated `subscribe()` call makes completion timing, error propagation, and cancellation hard to control. If KV reads run before login finishes, the application may send requests without a token. If login fails after the surrounding workflow was already marked successful, retries and observability become brittle.

In Reactor, return the Publisher and let the framework manage subscription, or use Spring Vault's built-in session manager. Never store tokens in a global mutable field just to await async login.

### 7.3. Caching Tokens Forever with `Mono.cache()`

Caching a token-emitting Publisher without respecting TTL/renewal/revocation retains stale tokens far too long. When Vault revokes a token, subsequent reads will be rejected even while the cache keeps emitting the stored value.

Token management belongs to the session manager or issuer. If an application implements its own session cache, it must handle expiration, single-flight refresh across concurrent requests, auth-storm prevention, and keeping tokens confined to the infrastructure layer.

### 7.4. Misconfiguring Auth Path/Role and Blaming Reactive

If the auth method is `aws` while the real mount is `aws-production`, login fails because it calls the wrong endpoint. With AppRole, invalid `role_id`/`secret_id` fails even when the reactive implementation is right. With Kubernetes auth, a bad service account JWT or Vault role binding cannot be fixed by swapping schedulers.

Pinpoint whether the failure happens in **implementation selection**, **evidence gathering**, **login request**, **token issuance**, or **secret access**.

## 8. Token Lifecycle, Re-Auth, and Leases in the Reactive Model

Reactive execution does not change Vault token permissions or lifetime rules:

| Concern | Actual Responsibility |
| --- | --- |
| **Token TTL/renewability** | Vault defines lifetimes and renewability by token type, auth role, and policy |
| **Renew/re-auth** | Session manager or issuer must handle extending or obtaining a fresh token when needed |
| **Single-use AppRole SecretID** | Cannot re-log in with a consumed SecretID; requires an issuer supplying new credentials |
| **Cloud/Kubernetes identity rotation** | Authentication must fetch current JWT/credentials rather than holding expired copies |
| **Revocation** | Respect token ownership and token type; never revoke shared tokens indiscriminately |
| **Dynamic secret leases** | Database credential/certificate leases require separate management, not automatic renewal by the token session manager |
| **Transit encryption** | Requires a token with permission on the exact Transit path; key versions and ciphertexts differ from token lifecycle |

For example, an application may log in successfully at 09:00 with a 30-minute token TTL, then need re-auth at 09:30. If the Authentication Steps factory only works for the initial login with stale credentials, the entire flow breaks even though KV reads use `Mono`. Always test across durations exceeding the token TTL in integration tests, not only for a few seconds right after startup.

If a token is revoked early, in-flight requests using that token may fail. Applications must distinguish authentication errors from `403 permission denied` caused by missing policies; do not spin in infinite re-login loops on every `403`.

### Reaction Flow When Renewal Fails

```mermaid
flowchart TD
    A[Reactive KV request] --> B{Token valid?}
    B -->|Yes| C[Call Vault with current token]
    B -->|No / nearing expiry| D{Renewable?}
    D -->|Yes| E[Renew via session manager]
    D -->|No| F{Can fetch fresh identity?}
    F -->|Yes| G[Re-auth via supported auth method]
    F -->|No| H[Return controlled error and alert]
    E --> C
    G --> C
```

This diagram illustrates **an operational policy**. It does not promise that every `ReactiveVaultSessionManager` or specific implementation automatically executes that exact algorithm.

## 9. Error Diagnosis and Observability

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Reactive client fails to initialize authentication | No compatible Authentication Steps implementation | Check version/APIs; choose another native provider or externalize auth |
| `UnsupportedOperationException` or error creating steps | Implementation does not support the mode or is misused | Read stack trace and method contract; confirm lack of support |
| Netty event loop stalls during token refresh | Cloud SDK, custom provider, or metadata request is blocking | Profile blocking calls; switch to a reactive implementation or bounded adapter |
| Login returns `403` | Wrong Vault role/binding/SecretID/JWT | Inspect auth mount, Vault role, policies, identity, and claims |
| Login succeeds, but KV returns `403` | Token policy does not allow the KV v2 path | Check `kv/data/...` path and capabilities; re-logging in will not grant extra permissions |
| Errors right after token TTL expires | Cannot renew/re-auth; stale bootstrap credentials | Inspect session lifecycle and ability to obtain fresh identity |
| Too many simultaneous logins | Minting a token per request, or many subscriptions/instances booting at once | Reuse sessions, throttle concurrency, and stagger rollouts |
| `ClassNotFoundException` in auth layer | Missing runtime SDK/module or version conflict | Check dependency tree, BOM, and matching documentation |
| Fails only in production | Different cloud principal, namespace, auth path, TLS, or network | Diff environment configurations; never hardcode tokens as a "fix" |

Measure **login latency, login/renew/re-auth counts, KV response times, error rates by auth method and Vault endpoint, and active blocking thread usage**. Never put tokens, SecretIDs, JWTs, signed cloud requests, or KV values into logs or metric labels. Fields like auth mounts and roles can reveal architecture, so restrict them to internal observability channels.

## 10. Hands-On Exercise: Comparing Native Reactive vs. Blocking Isolation

Use a test HashiCorp Vault with KV v2 mounted at `kv`, containing secret `apps/order-service` with a `region` field. Create a policy allowing only reads on `kv/data/apps/order-service` and a workload auth role. Never use a root token as the application identity when testing policies.

1. **Survey the implementation:** record the exact Spring Vault/Spring Cloud Vault versions and chosen auth method. Confirm whether that mechanism has a suitable Authentication Steps factory and check SDK requirements.
2. **Try native reactive:** if supported, configure `ReactiveVaultOperations` and call `loadRegion()` on `ReactiveOrderSettings`. Confirm KV data matches and the token holds minimal policies.
3. **Simulate a blocking-only auth provider:** use a synchronous identity provider with controlled latency in the test environment. Measure the impact of calling it directly from request threads to confirm the problem before fixing it.
4. **Isolate blocking:** use `BlockingVaultAdapter` with `boundedElastic` and timeouts. Compare event-loop responsiveness, latency, thread count, and throughput; note the limits of this transitional design.
5. **Test re-auth:** let the token expire or revoke it on the test Vault; verify the recovery path actually fetches fresh evidence. For single-use AppRole SecretIDs, have the issuer supply a new SecretID.
6. **Test wrong role/path:** supply a non-existent auth mount, then a role mismatched to the identity. Record the login errors and distinguish them from reactive-implementation failures.
7. **Test missing permissions:** keep login valid while removing read access on `kv/data/apps/order-service`; confirm KV operations fail due to policy.
8. **Monitor:** verify logs/metrics leak no tokens or secrets, no infinite retry loops occur, and login counts do not scale 1:1 with KV reads.

### Recommended Test Suite

**Unit tests:** use `StepVerifier` to verify the Publisher emits values, errors, or completes empty per contract. Mock KV responses to test missing-data handling without needing real Vault permissions.

**Integration tests:** run an isolated Vault via Testcontainers or equivalent; configure real auth mounts, token TTLs, and policies. Test login, re-auth, policy denials, and post-revocation recovery. If cloud auth requires real AWS/GCP/Azure proofs, unit-test metadata mocks cannot prove Vault verified the real principal.

**Concurrency tests:** send parallel requests both when no token exists and when the token needs refreshing; watch for login storms, event-loop stalls, and blocking-executor saturation.

**Operational tests:** in a production-like environment, verify TLS, timeouts, SDK credential rotation, restarts/scaling, and readiness behavior when the auth backend is down.

## 11. Pre-Production Checklist

- Document the auth method, Vault role, auth mount, workload identity, and Spring Vault/Spring Cloud Vault versions.
- Use native reactive auth only when your library version provides compatible Authentication Steps; verify evidence gathering and signing steps too.
- If using a blocking SDK, isolate it behind a boundary with a scheduler, timeouts, and concurrency caps; treat it as a transitional architecture.
- Never call `.block()` on the Netty event loop and never call ad-hoc `subscribe()` to update a shared mutable token variable.
- Manage Vault client tokens through a properly owned session manager or issuer; never cache tokens forever ignoring TTL.
- Ensure working renewal/re-auth and fresh credential retrieval for AppRole, Kubernetes, or cloud identities.
- Test KV secrets and Transit/PKI permissions under separate policies; manage dynamic secret leases independently from the token session.
- Distinguish missing Authentication Steps support, role/path/permission errors, SDK failures, and network failures.
- Never log tokens, JWTs, SecretIDs, or Vault response bodies containing sensitive data.
- Test against a real Vault in a test environment, including token expiration, revocation, concurrent load, and shutdown.

**Remember:** An authentication method that **does not support non-blocking chains** must be addressed at the **authentication/session** layer where Vault tokens are issued and refreshed. `ReactiveVaultOperations` cannot make a synchronous login implementation non-blocking by itself. Choose a supported Authentication Steps factory, externalize token issuance/management, or isolate the entire synchronous client; at the same time, keep Vault privileges minimal, govern token/lease lifecycles, and test under realistic operational conditions.
