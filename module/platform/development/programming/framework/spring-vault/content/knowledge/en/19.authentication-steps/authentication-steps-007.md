# Fetching Fresh Credentials via Supplier on Re-login

## 1. The Problem in Authentication Steps

A Java application using **Spring Vault** to call HashiCorp Vault via `VaultTemplate` typically does not hold a Vault token forever. The application logs in using a workload identity (AppRole, Kubernetes JWT, certificate, or another method), receives a time-limited token, and uses that token to read KV secrets, call Transit encryption, or request PKI certificates under ACLs.

Suppose `order-service` uses AppRole. At startup, the application has `role_id=A` and `secret_id=A1`. Hours later, the credential distribution system rotates the SecretID to `A2`. When the old Vault token is no longer usable and Spring Vault needs to **re-log in**, the request must carry the **new SecretID**, not the `A1` value retained in memory since bean construction.

That is the purpose of **`AuthenticationSteps.fromSupplier(...)`**: describing an input-producing source so that every time the *login flow is re-executed*, Spring Vault can fetch the current authentication state.

After this lesson, you will know how to:

- Distinguish **reading credentials once at startup**, **reading fresh credentials via a `Supplier` at login time**, **renewing a token**, and **re-logging in**.
- Use `AuthenticationSteps`, `AuthenticationStepsExecutor`, `ClientAuthentication`, and `SessionManager` in their proper roles.
- Implement a supplier fetching a **consistent pair** of `role_id`/`secret_id` suited to workload rotation.
- Design a least-privilege AppRole login, test login A → rotation → login B, and handle potential failures.
- Observe the re-login process without logging SecretIDs, tokens, or KV data.

**Java Code Scope:** examples use **Spring Vault 4.1.x** APIs, specifically `AuthenticationSteps.Node.loginAt(...)` and `AuthenticationStepsExecutor(..., VaultClient, RestClient)`. On older versions, verify API signatures; for example, `.login("auth/{mount}/login", "approle")` can replace `.loginAt("approle")` where the newer method does not exist.

## 2. Distinguishing Four Points in the Authentication Lifecycle

| Event | What Does Spring Vault Do? | Is the Credential Supplier Called? |
|---|---|---|
| **Bean construction** | Creates configuration, `AuthenticationSteps`, executor, and session | Not necessarily. Merely creating the `Supplier` object does not force reading credentials |
| **Initial login** | `ClientAuthentication.login()` executes the flow, sends data to Vault, receives token | **Yes**, when the `fromSupplier` flow is run by the executor |
| **Token renewal** | Session attempts to extend the current token itself if renewable | **No**, because no new login is performed |
| **Re-login** | Session or operational flow requests a fresh `login()` to obtain another token | **Yes**, the supplier is re-evaluated in the new flow execution |

Three important conclusions follow from this.

First, **changing a file's contents or secret provider does not automatically trigger a re-login**. If the old token is still valid, `VaultTemplate` can continue using it. Second, a supplier allows fresh reads **when a new login occurs**, not on every KV/Transit/PKI request by default. Third, **renewal** and **re-login** differ: renewal keeps using the old token, whereas re-login issues a new token reflecting the current identity's permissions.

If a program initializes with:

```java
String secretId = credentialProvider.readSecretId(); // Read only once.
Supplier<String> frozen = () -> secretId;            // Still returns the old value.
```

then using a `Supplier` does not solve rotation. You must read the source **inside the supplier invocation**:

```java
Supplier<String> dynamic = credentialProvider::readSecretId;
```

However, for AppRole, the supplier should ideally read **both RoleID and SecretID as a consistent snapshot**; do not read two independent files/sources at potentially different moments.

## 3. How Authentication Steps, Executor, and Session Connect

```mermaid
sequenceDiagram
    participant C as Credential provider
    participant A as AuthenticationStepsExecutor
    participant M as SessionManager
    participant V as Vault auth/approle/login
    participant T as VaultTemplate
    Note over M,V: First time a token is needed
    T->>M: getSessionToken()
    M->>A: ClientAuthentication.login()
    A->>C: Supplier.get() -> A1
    C-->>A: role_id A / secret_id A1
    A->>V: POST login with A1
    V-->>A: Vault token T1
    A-->>M: T1
    M-->>T: T1
    Note over C,V: Credential provider rotates A1 -> A2
    Note over M,V: T1 still valid / being renewed: no re-login yet
    T->>M: Need new token when session rolls over
    M->>A: ClientAuthentication.login()
    A->>C: Supplier.get() -> A2
    C-->>A: role_id A / secret_id A2
    A->>V: POST login with A2
    V-->>A: Vault token T2
    A-->>M: T2
```

**`AuthenticationSteps`** describes the steps to gather inputs, transform data, and perform login. **`AuthenticationStepsExecutor`** executes them synchronously and acts as a `ClientAuthentication`. **`SessionManager`** decides when to call `login()`, caches the token, and handles renewal or re-authentication. **`VaultTemplate`** retrieves the token from the session and performs data API calls.

In Spring Vault, `LifecycleAwareSessionManager` tracks TTL, renews eligible tokens, and re-logs in when needed; `SimpleSessionManager` is a simpler option that does not manage full renewal/revocation lifecycles. Your project's wiring should use **one consistent session manager** owning the token used by `VaultTemplate`.

| Component | Question to Answer |
|---|---|
| `Supplier<AppRoleCredentials>` | Where does the fresh credential pair come from? Does it return a same-version snapshot? |
| `AuthenticationSteps.fromSupplier` | When running this login, what becomes the body? |
| `.loginAt("approle")` | Which `auth/approle/login` endpoint receives the body? |
| `AuthenticationStepsExecutor` | Who executes the flow and returns the Vault token? |
| `LifecycleAwareSessionManager` | When is a token used, renewed, discarded, and replaced? |
| `VaultTemplate` | Which KV/Transit/PKI policies does the active token carry? |

## 4. Designing a Safe Credential Supplier

### 4.1. Reading the Credential Pair as a Snapshot

A credential source may be an atomically updated secret volume, a platform credential distributor, or a sufficiently trusted internal service. Output values must be validated before sending to Vault.

```java
public record AppRoleCredentials(String roleId, String secretId) {

    public AppRoleCredentials {
        if (roleId == null || roleId.isBlank()) {
            throw new IllegalArgumentException("Missing AppRole role_id");
        }
        if (secretId == null || secretId.isBlank()) {
            throw new IllegalArgumentException("Missing AppRole secret_id");
        }
    }
}
```

Example store swapping snapshots atomically via `AtomicReference`, suitable for **testing rotation** and illustrating consistency:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;

public final class RotatingCredentials implements Supplier<AppRoleCredentials> {

    private final AtomicReference<AppRoleCredentials> active;

    public RotatingCredentials(AppRoleCredentials initial) {
        active = new AtomicReference<>(Objects.requireNonNull(initial));
    }

    @Override
    public AppRoleCredentials get() {
        // Each login fetches a snapshot of both role_id/secret_id.
        return active.get();
    }

    public void replace(AppRoleCredentials next) {
        active.set(Objects.requireNonNull(next));
    }
}
```

In a real system, the **credential distribution component** is responsible for calling `replace(...)` after verifying the new pair is ready. If reading directly from a mounted secret, the provider must guarantee both values come from the same version. Using two independent `Supplier<String>` instances risks a login pairing a new `role_id` with an old `secret_id` mid-rotation.

**Security:** `role_id` is not a password, yet it may still be sensitive identifying metadata under organizational policy. `secret_id` is a confidential credential; never print the record with `toString()`, and never expose it in exceptions, traces, HTTP logs, or config dumps. In production, use a credential type that does not leak data via `toString()`; a record is used here only for clarity in the lesson.

### 4.2. Avoiding Initialization Circular Dependencies

If the supplier needs to read new credentials from **another secret engine in Vault** while using **the very `VaultTemplate` waiting for a token** to read it, the application can create a circular dependency: needing a token to fetch the SecretID, yet needing the SecretID to get a token. Solve this via an independent distribution channel, a secure introduction mechanism (response wrapping, a dedicated bootstrap token, Kubernetes identity), or a workload-appropriate auth method.

Do not automatically pull SecretIDs with Vault administrative privileges from a normal application. The role responsible for issuing SecretIDs must be separately scoped and monitored.

## 5. Building `AuthenticationSteps.fromSupplier` for AppRole

The example below uses the default AppRole mount endpoint `approle`. If your system mounts AppRole under another name, update both the mount configuration and policies accordingly.

```java
import java.util.Map;
import java.util.Objects;
import java.util.function.Supplier;

import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultClient;
import org.springframework.web.client.RestClient;

public final class SupplierAppRoleAuth {

    private SupplierAppRoleAuth() {
    }

    public static ClientAuthentication create(
            Supplier<AppRoleCredentials> credentials,
            VaultClient vaultClient,
            RestClient restClient) {

        Objects.requireNonNull(credentials);
        Objects.requireNonNull(vaultClient);
        Objects.requireNonNull(restClient);

        AuthenticationSteps steps = AuthenticationSteps
                .fromSupplier(() -> {
                    AppRoleCredentials latest =
                            Objects.requireNonNull(credentials.get(),
                                    "AppRole credential snapshot unavailable");

                    // Return a consistent body for each login.
                    return Map.of(
                            "role_id", latest.roleId(),
                            "secret_id", latest.secretId());
                })
                .loginAt("approle");

        return new AuthenticationStepsExecutor(
                steps, vaultClient, restClient);
    }
}
```

`VaultClient` and `RestClient` here are **clients already configured** with the right Vault endpoint, TLS trust, timeouts, and security settings. In particular, a `RestClient` used for other HTTP steps in the flow needs an appropriate base URL; do not create a bare default `RestClient` and expect it to know the Vault address. Client configuration depends on your Spring Vault version and application setup.

When the executor runs, it evaluates `fromSupplier(...)`, sends a body like the following to `POST /v1/auth/approle/login`, receives the token, and hands it to the session manager:

```json
{
  "role_id": "<CURRENT_ROLE_ID>",
  "secret_id": "<CURRENT_SECRET_ID>"
}
```

This body is **built at login time**. Do not pre-build the body as an immutable `Map` stored inside a bean if rotation is required. Likewise, `AuthenticationSteps.fromValue(Map.of(...))` uses a pre-existing value, so it cannot fulfill the intent of "fetching fresh values on each login."

### 5.1. Difference Between `fromSupplier` and `fromValue`

```java
// Snapshot created at flow initialization: does not update after rotation.
AuthenticationSteps oldSteps =
        AuthenticationSteps.fromValue(
                Map.of("role_id", "example-old-role",
                       "secret_id", "example-old-secret"))
                .loginAt("approle");

// Supplier will be called when the executor runs the login flow.
AuthenticationSteps newSteps =
        AuthenticationSteps.fromSupplier(() -> {
                    AppRoleCredentials current = rotatingCredentials.get();
                    return Map.of(
                            "role_id", current.roleId(),
                            "secret_id", current.secretId());
                })
                .loginAt("approle");
```

The `example-old-*` values are only **placeholders** to show the difference; never put real credentials in source code. In `newSteps`, `rotatingCredentials` is an instance of the class from section 4. `fromSupplier` itself does not run in the background, watch files, listen for events, or mint new tokens automatically.

### 5.2. Logging In Twice to Prove the Supplier Fetches New Data

In an **isolated test environment**, you can invoke the same `ClientAuthentication` object directly twice (each `login()` call is a separate authentication):

```java
// Clients pre-configured for the test Vault.
RotatingCredentials rotating = new RotatingCredentials(credentialsA);
ClientAuthentication authentication =
        SupplierAppRoleAuth.create(rotating, vaultClient, restClient);

authentication.login(); // Uses role_id/secret_id from credentialsA.
rotating.replace(credentialsB);
authentication.login(); // Uses role_id/secret_id from credentialsB.
```

This is a way to **verify the behavior of the supplier and auth executor**. The two `login()` calls may produce two different tokens; the example does not print them. In a running application, do not invoke extra logins outside `SessionManager` and expect `VaultTemplate` to switch automatically to that new token. Let the session manage token acquisition or swap the session deliberately and safely.

## 6. Configuring a Test Vault with AppRole and KV v2

To test, you need an **isolated dev/test** Vault with the `approle` auth method, KV v2 `kv-e2e`, and a policy for a single secret. Only run mount enable commands **if the mount does not already exist**.

```bash
vault auth enable approle
vault secrets enable -path=kv-e2e -version=2 kv

vault kv put -mount=kv-e2e app/config feature=on
```

Contents of policy `e2e-kv-read.hcl`:

```hcl
path "kv-e2e/data/app/config" {
  capabilities = ["read"]
}
```

```bash
vault policy write e2e-kv-read e2e-kv-read.hcl
```

Create a lab-only role issuing service tokens with a finite TTL:

```bash
vault write auth/approle/role/e2e-supplier \
  token_policies=e2e-kv-read \
  bind_secret_id=true \
  secret_id_num_uses=1 \
  secret_id_ttl=30m \
  token_type=service \
  token_ttl=2m \
  token_max_ttl=10m
```

Fetch the RoleID and issue **two distinct SecretIDs** for two test login runs (output must be protected):

```bash
vault read -field=role_id auth/approle/role/e2e-supplier/role-id

# Run the SecretID issuance command twice; distribute results separately for A and B.
vault write -f -field=secret_id auth/approle/role/e2e-supplier/secret-id
vault write -f -field=secret_id auth/approle/role/e2e-supplier/secret-id
```

With `secret_id_num_uses=1`, each SecretID can be used for only **one successful login**. If the application attempts to log in again with A after A has been spent, Vault will return an authentication error. This is a useful check proving B was genuinely supplied for the second login.

The path `kv-e2e/data/app/config` belongs to the KV v2 API. The issued token must have `read` on this path; successful authentication **does not automatically grant** Transit, PKI, or blanket KV read permissions.

**Separation of responsibilities:** lab admin automation may create roles and issue SecretIDs; the Java workload receives only the issued credentials. Do not grant `auth/approle/role/*/secret-id` access to workloads by default.

## 7. Token Renewal, Sessions, and When Re-login Actually Happens

Spring Vault's `LifecycleAwareSessionManager` monitors token status and can automatically renew service tokens when `renewable=true` and within limits. When a token is no longer usable or cannot be renewed further, a fresh authentication occurs; at that moment, the executor runs the supplier.

Illustrative timeline:

| Time | Credential Source | Current Vault Token | Behavior |
|---|---|---|---|
| 09:00 | SecretID A | None | `login()` reads A, issues token T1 |
| 09:05 | SecretID A | T1 still valid | KV requests use T1; no need to read A again |
| 09:10 | SecretID B | T1 still valid | Token may still be used/renewed; B may not have been read yet |
| 09:20 | SecretID B | T1 no longer usable | Re-login reads B and obtains token T2 |
| 09:21 | SecretID B | T2 valid | KV requests proceed under T2's policies |

These timestamps are only illustrative and do not assert that Spring Vault's scheduler runs at exact minutes. Re-login timing depends on session configuration, token state, and `SessionManager` error handling.

### 7.1. If You Need to Switch to New Credentials Immediately

There are two implementation strategies to define clearly:

1. **Let the session re-login naturally when needed:** fits rotation with an **overlap window** between A and B; credential source B is ready before the current token expires. Test TTL, renewal, and login timing against actual config.
2. **Controlled session swap:** construct a new authentication/session from the current provider, verify the new session can access KV, then route new requests to the new client; discard/revoke the old session per policy. Client replacement must be synchronized so tokens are not revoked while in-flight requests still need them.

Never **delete tokens or force indiscriminate revocations** in production Vault just to test a supplier. When testing forced re-login, use isolated tokens and roles in a test Vault.

### 7.2. Batch Tokens and Static Tokens Behave Differently

Batch tokens cannot be renewed; the session needs a way to acquire a fresh token before/after expiration. `TokenAuthentication` only provides an existing token, **not a login flow fetching new AppRole credentials**. If an application only holds a static token without a re-issuing auth method, adding an AppRole supplier to a layer unused by the session will not restore authentication.

If a workload uses a Kubernetes JWT or cert auth, the same principle applies: the credential source must read the current value **when a fresh login happens**, and the corresponding transport/auth method must load the updated credentials. For TLS client certificates, swapping a keystore file may also require rebuilding the SSL context and HTTP client if the client caches the old certificate.

## 8. Handling Errors in the Supplier and Login Flow

| Symptom | Common Causes | Resolution |
|---|---|---|
| Supplier returns `null`, empty RoleID/SecretID | Provider not updated yet, file read error, or deleted file | Fail login early with redacted error; check credential distribution |
| New RoleID paired with old SecretID | Inconsistent reads across multiple sources during rotation | Use an atomic snapshot or single credential version |
| First login succeeds, subsequent login returns 403 | SecretID exceeded TTL/uses, revoked, or mismatched role | Check SecretID lifecycle and `get()` timing; issue fresh one in test |
| Swapped SecretID, but only seeing T1 renewals | No re-login yet; old token is still renewable | Check fresh login events rather than inferring from KV requests |
| Login with B succeeds, but KV returns 403 | B belongs to a role/policy lacking `read` for the key | Check ACL `kv-e2e/data/app/config` and namespace/mount |
| Supplier needs a Vault token while session is requesting one | Credential initialization circular dependency | Design an independent secure introduction channel |
| Provider returns 5xx, timeout, TLS error | Credential distribution outage | Bounded retry/backoff; keep error clear without logging secrets |
| Concurrent logins across threads | Multiple requests need a token right at expiry | Let session synchronize logins; provider must be thread-safe |
| Single-use SecretID (`num_uses=1`) spent, but login response lost | Retrying login with same SecretID may fail | Process to issue a new SecretID after failure; never retry infinitely with old value |

Suppliers must never swallow errors and **indefinitely fall back to an old SecretID**. If the current source is unavailable, classify transient vs. unrecoverable failures and apply a bounded retry policy. If caching credentials for availability, define explicit TTL, provenance, and invalidation rules.

### 8.1. Never Log Sensitive Data

A Java `record` has a default `toString()` that prints all fields; therefore **never log `AppRoleCredentials`**, the login `Map`, or exceptions carrying the request body. `role_id` and especially `secret_id` must travel over secure channels with restricted file/token read permissions. The Vault token from `auth/approle/login` is also a bearer secret.

Observability should record `login_attempt`, `login_success`, duration, error category, auth method name, **non-sensitive** rollout version of the credential source, and high-level token status. Never record SecretID values, RoleIDs, tokens, accessors, or KV payloads in logs, metrics, or traces.

## 9. Integration Testing: Proving the Supplier Actually Picks Up B

Design tests against a test Vault with two separately issued SecretIDs A and B and a KV v2 read policy. To reduce noise, separate testing the supplier **directly via the executor** from testing **session lifecycle**.

### 9.1. Testing the Executor Across Two Logins

1. Provision RoleID and SecretID A, SecretID B (each single-use); store snapshot A in `RotatingCredentials`.
2. Build `AuthenticationSteps` with `fromSupplier(rotating::get)` and the executor **only once**.
3. Call `authentication.login()` the first time; verify Vault issues a token and that token can read `kv-e2e/data/app/config`.
4. Replace snapshot A with B while keeping **the exact same executor/AuthenticationSteps**.
5. Call `authentication.login()` the second time; verify Vault issues a different valid token with KV read access. Do not print tokens.
6. In a separate fixture, attempt to log in again with the already spent A; Vault must reject it. This proves the supplier did not stay stuck on A.
7. Inspect test Vault audit events (sanitized) or provider invocation counters to verify **each login** fetched the current credential once.

Do not create a new executor from B in place of steps 4–5 if your goal is to prove **the existing executor's supplier** read the new value; creating a new executor cannot distinguish a dynamic supplier from a value frozen at initialization.

### 9.2. Testing `VaultTemplate` and Sessions

With a session backed by `LifecycleAwareSessionManager`, additionally verify:

- After initial login, multiple `VaultTemplate.read(...)` calls can reuse token T1: the supplier **need not be called on every request**.
- If T1 is renewed, the supplier does not need to re-read SecretID; this is expected behavior.
- When the session actually creates a new token, a new login event must occur; the supplier returns the new SecretID and token T2 reads KV.
- If SecretID B is revoked/expired, the new login fails; the application classifies the auth error instead of returning stale data as if the request succeeded.
- If role B's ACLs are narrowed, login may still succeed while `VaultTemplate.read` is denied; auth failure differs from authorization failure.
- When Vault loses connectivity, the session must not spin in an infinite login loop or expose credentials in retry logs.

### 9.3. Concise Test Matrix

| Case | State | Expectation |
|---|---|---|
| S1 | Supplier A, first login | Token T1 accesses KV successfully |
| S2 | Supplier B, run **same executor** again | Token T2 accesses KV successfully; B was read |
| S3 | Supplier still holds A after `num_uses=1` spent | New login fails |
| S4 | Supplier returns empty snapshot | Fails before calling login endpoint |
| S5 | Token T1 still valid even though provider has B | Requests with T1 succeed, **not yet proving** re-login |
| S6 | T1 is renewed | No fresh credential read requested |
| S7 | Session actually re-logs in after rotation | Supplier provides B; new token is used |
| S8 | B is valid, but policy lacks KV read | Login succeeds, KV returns 403 |
| S9 | Supplier/Vault timeout | Bounded retry/backoff, no secrets logged |

Do not write tests requiring huge `sleep` calls just to wait out a TTL if the test harness can cleanly initiate a new session in an isolated environment. True **lifecycle acceptance** should still have a dedicated test with a short TTL and verified scheduler conditions.

## 10. Operational Design for Rotating Credentials

A stable rotation workflow can follow this sequence:

1. **Issue new credential B** from an authorized source and verify B works in the intended environment/role.
2. **Distribute B atomically** to the workload or publish B to a versioned credential store; only publish the new version once both RoleID and SecretID are ready.
3. **Ensure the executor reads fresh data on the next login**: supplier points to the live provider rather than freezing A at startup.
4. **Allow an overlap window** between B and A long enough for requests using token T1 to finish; time session rollover per business requirements.
5. **Observe login with B** and run a least-privilege check request; inspect both Vault auth events and KV behavior.
6. **Revoke SecretID A when appropriate**; understand that revoking a SecretID does not necessarily revoke Vault tokens already issued earlier. Old tokens follow their own revocation/TTL lifecycle.
7. **Clean up temporary data** and confirm logs/metrics contain no SecretIDs or tokens. Update runbooks for handling invalid new credentials.

For Kubernetes JWTs, certificates, or IAM credentials, the credential provider channel differs from AppRole; the **read-current-at-login** principle still holds, though payload construction and login APIs must match the specific auth method. Only choose an AppRole-style supplier when the workload actually uses AppRole.

**When should you NOT hand-write Authentication Steps?** If built-in `AppRoleAuthentication` push/pull/wrapped configurations already satisfy your provisioning and rotation workflow, use that implementation. `AuthenticationSteps.fromSupplier` is valuable when you need an **explicitly customized flow** to fetch current data, combine multiple sources, or test the exact timing of credential reads.

## 11. Self-Check Questions

**Q1.** A bean captures `String secretId` at startup. The code changes to `Supplier<String> supplier = () -> secretId`. Will it read the new SecretID on re-login?

**Answer:** No. The lambda still returns the previously captured `secretId`. You must re-invoke the credential provider inside the supplier, or have the supplier read an atomically updated snapshot.

**Q2.** SecretID B has replaced A in the provider, yet `VaultTemplate.read` still uses T1. Is that a bug in `fromSupplier`?

**Answer:** Not necessarily. The session may be keeping/renewing T1 because a new login is not needed yet. `fromSupplier` only runs when the executor re-executes the login flow.

**Q3.** Why fetch `role_id` and `secret_id` together as a single record/snapshot?

**Answer:** To avoid reading one value before rotation and the other after rotation, producing a mismatched credential pair.

**Q4.** If the second login with B succeeds, but reading KV returns 403, where should you investigate?

**Answer:** Inspect the Vault token policy and the KV v2 ACL path `kv-e2e/data/app/config`. A valid AppRole login does not imply permission to read the secret.

**Q5.** Can `fromSupplier` be used to automatically renew a token or refresh a TLS certificate already cached by the HTTP client?

**Answer:** No. Token renewal is handled by session/token lifecycle management; changing a TLS certificate may require rebuilding the SSL context and HTTP client. The supplier only supplies input data when the authentication flow step executes.

## 12. References

- [Spring Vault Reference – Authentication Methods and Authentication Steps](https://docs.spring.io/spring-vault/reference/vault/authentication.html)
- [Spring Vault API – AuthenticationSteps](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.html)
- [Spring Vault API – AuthenticationSteps.Node](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.Node.html)
- [Spring Vault API – AuthenticationStepsExecutor](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsExecutor.html)
- [Spring Vault API – LifecycleAwareSessionManager](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html)
- [HashiCorp Vault – AppRole auth method](https://developer.hashicorp.com/vault/docs/auth/approle)

**Remember:** `AuthenticationSteps.fromSupplier` lets you **fetch current credentials at the time a login executes**. It does not decide **when** to re-login. For rotation to work safely in Spring Vault, coordinate a supplier reading fresh snapshots, an executor minting Vault tokens, a session managing token lifecycle, and real request tests via `VaultTemplate`.
