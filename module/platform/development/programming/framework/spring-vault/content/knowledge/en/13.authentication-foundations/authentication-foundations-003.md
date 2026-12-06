# `VaultToken`, `LoginToken`, and Associated Lifecycle Data

In a Java application using **Spring Vault** to access HashiCorp Vault via `VaultTemplate`, a valid token value lets the client send authenticated requests. However, a long-running service must also answer other questions: how long does the token remain valid, can it be renewed, what type of token is it, who is allowed to revoke it, and when must the application re-authenticate?

Spring Vault distinguishes **`VaultToken`** (the basic token value) from **`LoginToken`** (a token carrying lifecycle metadata). These two types help `SessionManager` choose how to manage the session when the application reads KV secrets, calls Transit encryption, requests PKI certificates, or handles dynamic credentials. They do not replace Vault policies, do not represent every field in a login response, and do not govern the lifetime of secrets already read.

> **Scope:** This lesson belongs to the **Authentication Foundations** chapter. The focus is the token data model and its operational implications. Detailed configuration of AppRole, Kubernetes, JWT/cloud auth, dynamic leases, or authorization policies builds on these concepts in related lessons.

## 1. Three Distinct Questions: What Is the Token, How Long Does It Live, and What Can It Do?

Consider the `orders-api` service issued a token by Vault after authenticating with a Kubernetes ServiceAccount. It needs to call `VaultTemplate` to read a secret at `kv/data/orders-api/database`.

1. **Which token is sent to Vault?** This is the sensitive value, wrapped by Spring Vault as a `VaultToken`.
2. **Is the token still alive and renewable?** Data such as TTL and `renewable` can be wrapped inside a `LoginToken`.
3. **Which paths may the token read?** Determined by the auth role and **Vault policy**, enforced by Vault on every call; these are not guarantees carried by either Java class above.

```mermaid
flowchart LR
    I[Workload identity] --> A[ClientAuthentication.login]
    A --> T[VaultToken]
    A --> L[LoginToken: token + lifecycle metadata]
    T --> S[SessionManager]
    L --> S
    S --> V[VaultTemplate]
    V --> P[Vault API checks policy]
    P --> K[KV / Transit / PKI]
```

`LoginToken` is a **subclass** of `VaultToken`, not a separate credential. The diagram uses two branches to contrast the result types, not to imply that a single login returns both objects.

## 2. The `VaultToken` API: Carrying the Token Value

`VaultToken` lives in `org.springframework.vault.support`. It is a *value object* holding the token used for subsequent Vault calls. Key methods include:

| API | Meaning | Notes |
|---|---|---|
| `VaultToken.of(String)` | Creates an object from a non-empty token string | The string is a secret; avoid hardcoding and committing it |
| `VaultToken.of(char[])` | Creates an object from a non-empty character array | Reduces extra strings retained by the caller, though it does not guarantee wiping all copies |
| `getToken()` | Retrieves the value as a `String` | Pass only to trusted request-sending components |
| `toCharArray()` | Retrieves the value as a `char[]` | Caller-managed copies can be cleared; data may still exist elsewhere |
| `equals()` and `hashCode()` | Compares by value | Never use the token as a key in public caches, logs, or metrics |
| `toString()` | Object string representation | Never rely on any string representation as a log-safety guarantee |

Example with a dummy token in a test environment:

```java
import org.springframework.vault.support.VaultToken;

public class BasicTokenDemo {
    public static void main(String[] args) {
        VaultToken token = VaultToken.of("example-token-only-for-demo");

        // Only check that the wrapper object was created; do not output the sensitive value.
        System.out.println("Token wrapper created: " + (token != null));

        // Never do this in a real application:
        // System.out.println(token.getToken());
    }
}
```

A plain `VaultToken` **does not have `getLeaseDuration()`, `isRenewable()`, `getAccessor()`, or `getType()`**. Consequently, having a `VaultToken` on the Java client is insufficient to conclude that the token never expires, how much time remains, or whether it can be renewed.

### Static Tokens vs. Login-Issued Tokens

`TokenAuthentication` takes a pre-supplied token, for example from an external token provisioning mechanism. It can return a `VaultToken` **without calling a login endpoint** to fetch TTL. By contrast, Vault login methods such as Kubernetes, AppRole, or JWT typically receive an `auth` section in the response carrying lifecycle details to construct a `LoginToken`.

This difference in data origin explains why both object types exist side by side. `VaultToken` fits when only the **token value** is known; `LoginToken` fits when **authentication and lifetime metadata** are also known.

## 3. The `LoginToken` API: Extending a Token with Metadata

`LoginToken` lives in `org.springframework.vault.authentication` and extends `VaultToken`:

```java
// Type relationship illustration (do not redeclare library types):
// package org.springframework.vault.authentication;
// public class LoginToken extends VaultToken { ... }

import java.time.Duration;
import org.springframework.vault.authentication.LoginToken;
import org.springframework.vault.support.VaultToken;

class TokenKinds {
    static VaultToken basic() {
        return VaultToken.of("example-basic-token");
    }

    static VaultToken loginWithTtl() {
        // LoginToken can be assigned to a VaultToken variable.
        return LoginToken.renewable(
                VaultToken.of("example-login-token"),
                Duration.ofMinutes(15));
    }
}
```

The values in this snippet only illustrate the Java structure; setting `renewable=true` in the object does not grant renewal permission on Vault. Authoritative information must come from Vault's response or the corresponding lookup API.

| Metadata component | Method on `LoginToken` | Correct interpretation |
|---|---|---|
| Token value | Inherited `getToken()` | Sensitive credential sent via `X-Vault-Token` |
| Lifetime duration | `getLeaseDuration(): Duration` | TTL returned by Vault at auth/lookup time; may be `Duration.ZERO` when no specific duration is present |
| Renewable flag | `isRenewable(): boolean` | State when metadata was retrieved; **does not guarantee** every future renewal will succeed |
| Token accessor | `getAccessor(): String` (nullable) | Reference identifier for certain token admin operations; **never use** in place of the raw token for business APIs |
| Token type | `getType(): String` (nullable) | Typically `service` or `batch` when Vault supplies this info |
| Type checks | `isServiceToken()`, `isBatchToken()` | Helps distinguish different lifecycle capabilities |

`getAccessor()`, `getType()`, `isServiceToken()`, and `isBatchToken()` are APIs introduced in newer Spring Vault lines (available from 3.0.2 in Javadoc). If a project is pinned to an older version, check the Javadoc for that exact version before using them; code examples in this lesson target versions that include these APIs.

### Creating `LoginToken` Instances for Testing

Spring Vault provides standard factory methods:

```java
import java.time.Duration;
import org.springframework.vault.authentication.LoginToken;
import org.springframework.vault.support.VaultToken;

public class LoginTokenFactoryDemo {
    static void demonstrateFactories() {
        // Does not indicate renewability in the object:
        LoginToken nonRenewable = LoginToken.of(
                "test-only-token".toCharArray(),
                Duration.ofMinutes(10));

        // Object with renewable=true, for unit test simulation:
        LoginToken renewable = LoginToken.renewable(
                VaultToken.of("test-only-renewable-token"),
                Duration.ofMinutes(15));

        System.out.println("Non-renewable: " + nonRenewable.isRenewable());
        System.out.println("Renewable: " + renewable.isRenewable());
        System.out.println("Initial duration: " + renewable.getLeaseDuration());
    }
}
```

In production, **never construct a `LoginToken` with a hoped-for TTL** instead of calling Vault. Fabricated or inaccurate metadata can cause the client to schedule renewals too late, mistakenly treat an expired token as valid, or expect renewal on a non-renewable token. Factories and builders merely reflect data passed to the Java object; they do not update configuration on the Vault server.

## 4. Mapping Vault's Login Response

Suppose a valid auth method returns JSON with token/accessor replaced by placeholder values:

```json
{
  "request_id": "example-request-id",
  "auth": {
    "client_token": "REDACTED",
    "accessor": "REDACTED",
    "policies": ["default", "orders-read"],
    "token_policies": ["default", "orders-read"],
    "lease_duration": 900,
    "renewable": true,
    "token_type": "service",
    "entity_id": "example-entity-id",
    "metadata": {
      "service": "orders-api"
    }
  }
}
```

This is an **illustrative** response, not a schema guaranteed for every auth method. In particular, some auth methods or Vault versions may omit fields or return different metadata. Data flow:

```mermaid
flowchart TB
    R[Vault login response / auth] --> A[client_token]
    R --> B[lease_duration]
    R --> C[renewable]
    R --> D[accessor / token_type]
    R --> E[policies / entity_id / metadata]
    A --> T[VaultToken.getToken]
    B --> LT[LoginToken.getLeaseDuration]
    C --> LT2[LoginToken.isRenewable]
    D --> LT3[LoginToken.getAccessor / getType]
    E --> O[Vault records/enforces authorization; not default getters on LoginToken]
```

| Response field | Field on `LoginToken`? | Meaning |
|---|---|---|
| `auth.client_token` | Yes: `getToken()` | Credential for subsequent Vault requests |
| `auth.lease_duration` | Yes: `getLeaseDuration()` | TTL duration in the response, in **seconds** in JSON |
| `auth.renewable` | Yes: `isRenewable()` | Whether the token is allowed to request renewal |
| `auth.accessor` | Yes: `getAccessor()` | Token accessor, carrying separate administrative significance |
| `auth.token_type` | Yes: `getType()` | Token type; do not infer solely from the token string prefix |
| `auth.policies`, `auth.token_policies` | No | Policies attached by Vault; verify permissions on Vault |
| `auth.entity_id`, `auth.metadata` | No | Identity and audit/mapping data; not exposed by default on `LoginToken` |
| `request_id` | No | Request tracking ID on Vault |

Do not confuse `lease_duration` in the **`auth` block** with `lease_duration` in a **dynamic secret** response. They share the same name but govern different objects: the login token and the secret lease.

## 5. TTL Is a Relative Duration, Not an Absolute Expiration Timestamp

TTL (*time-to-live*) represents how long a token can continue to be accepted starting from the issuance or renewal confirmed by Vault. A `Duration` stored inside `LoginToken` is **not** a fixed `expiresAt` timestamp and does not count down automatically inside the object.

Suppose a response arrives at 10:00:00 with `lease_duration=900` seconds (15 minutes):

```text
10:00:00   Vault issues token: 900 s TTL
10:05:00   Roughly 300 s have elapsed
           Do not treat the initial 900 s metadata as remaining seconds
10:12:00   Session manager may decide to renew early
10:12:01   Vault returns new TTL: must use the new response value
10:15:00   The original expiration time is no longer authoritative after renewal
```

To **estimate** expiration on the client, pair the metadata with the actual receipt timestamp and leave a safety margin for network latency and clock skew. Still, final authority rests with Vault: a token can be revoked early, blocked due to policy changes, or invalidated by server rules.

### Three Time Limits to Distinguish

| Vault concept | Question answered | Consequence |
|---|---|---|
| **Current TTL** (`ttl`/`lease_duration`) | How long is the token valid according to the current response? | Must renew or re-login before it runs out |
| **Max TTL** | What is the normal maximum total lifetime of the token? | Can be renewed several times, but cannot extend past the applicable limit |
| **Explicit max TTL** | Is there a fixed hard cap regardless of other settings? | Token cannot outlive this hard cap, even if renewable |

A **periodic token** is a special case: when configured with a period, each successful renewal can reset the TTL to the period. However, if the token also carries an `explicit_max_ttl`, it is still capped at that hard limit. `LoginToken` **has no dedicated getter for max TTL or period**; code cannot accurately deduce those two values from `getLeaseDuration()` and `isRenewable()` alone.

`Duration.ZERO` must be interpreted in context. Javadoc notes that `getLeaseDuration()` can return 0 when no duration value is available. This **does not justify** arbitrarily concluding "the token lives forever" or "the token expires immediately"; inspect the auth method, token type, and Vault lookup results. Never use a non-expiring root token for application authentication.

## 6. `renewable=true` Does Not Mean Forever Renewable

In operations, distinguish three actions:

| Action | Meaning | Token after the action |
|---|---|---|
| **Login** | Application proves identity to an auth method | Receives a newly issued Vault token |
| **Renew** | Asks Vault to extend the current token's TTL | Typically keeps the same token value; TTL is updated per the response |
| **Re-login / re-authentication** | Authenticates again after the current token can no longer continue | Receives a different token; permissions reflect roles/policies at the new login time |

For example, `orders-api` receives a service token with a 15-minute TTL and renewability. While running, the session manager can renew before expiration. Yet if the token hits max TTL, is revoked, or loses permission to renew, a renewal attempt can fail even though `isRenewable()` was **previously** `true`.

```mermaid
flowchart TD
    A[Login receives token and metadata] --> B[Application calls Vault with token]
    B --> C{Token near TTL?}
    C -->|No| B
    C -->|Yes| D{Renewable and renewal still feasible?}
    D -->|Yes| E[Vault renews, returns new TTL]
    E --> B
    D -->|No / eligible failure| F[Re-authenticate using workload credential]
    F --> G{Login succeeded?}
    G -->|Yes| A
    G -->|No| H[Report session error; controlled retry]
```

The diagram shows a conceptual strategy; how the client classifies errors and decides when to re-login depends on the `SessionManager` implementation. For instance, during transient Vault unavailability, the application must distinguish connection errors from revoked credentials to choose retries, avoid thundering herds, or report degraded status. Never mint unbounded new tokens per HTTP request.

## 7. `service` and `batch` Tokens Have Different Lifecycle Capabilities

Vault distinguishes two common token types. Java's `LoginToken` offers `getType()` and type-checking methods, but **token type is decided by Vault**, not by a Java variable name.

| Capability | Service token | Batch token |
|---|---|---|
| Persisted in Vault's token tracking backend | Yes | Not tracked the same way as service tokens |
| Token renewal | Possible, per policy/TTL | No |
| Individual token revocation via admin API | Possible, when authorized | Does not support the same per-token revocation mechanism as service tokens |
| Token accessor | Yes | No |
| Child token creation | Possible, when authorized | No |
| Periodic token | Possible | No |
| Operational cost | Higher state-management overhead | Lighter when large volumes are needed |

Batch tokens still have finite lifetimes and scoped permissions; they must not be treated as "tokens that bypass controls". A batch token can become invalid when parent or TTL conditions cease to hold. For applications needing long-lived renewable sessions, service tokens are usually more convenient; for very short-lived workloads, batch tokens can fit if their limitations meet requirements.

Do not rely solely on prefixes like `hvs.` or `hvb.` to determine token type. Prefixes can change across Vault versions; Vault-provided metadata is the more reliable source.

### Code That Reads Properties Without Printing Credentials

```java
import java.time.Duration;
import java.util.Optional;
import org.springframework.vault.authentication.LoginToken;
import org.springframework.vault.support.VaultToken;

public final class TokenLifecycleView {

    public record Status(boolean metadataPresent,
                         Optional<Duration> ttl,
                         boolean renewable,
                         Optional<String> tokenType) {}

    public static Status inspect(VaultToken token) {
        if (token instanceof LoginToken login) {
            return new Status(
                    true,
                    Optional.of(login.getLeaseDuration()),
                    login.isRenewable(),
                    Optional.ofNullable(login.getType()));
        }

        // Unknown metadata is different from knowing TTL is 0 or renewable=false.
        return new Status(false, Optional.empty(), false, Optional.empty());
    }
}
```

`metadataPresent=false` expresses "the object is only a `VaultToken`", and `renewable=false` in that branch **must not be interpreted as the token's true server-side property**. When making renewal decisions, use a session manager capable of querying Vault state. The example uses Java 17+ (`record`, pattern-matching `instanceof`).

## 8. Accessor Is an Administrative Reference, Not a Login Token

A **token accessor** enables specific administrative operations, such as looking up, renewing, or revoking a token via the appropriate API, and **the calling token must hold permission**. It cannot be sent in place of `client_token` in the `X-Vault-Token` header to read KV secrets.

```text
client_token (secret): used as the credential for Vault requests
accessor (reference): used in permission-controlled token admin APIs
```

Because an accessor can become a target for administrative actions that disrupt service, restrict logging it, placing it in metric labels, exposing it on debug endpoints, or publishing it openly. An accessor is not a password in the same sense as `client_token`, yet it **should not be treated as harmless data**.

Batch tokens typically do not have an accessor under Vault's model. Therefore, `LoginToken.getAccessor()` can return `null`; code must handle that case. Every system should define who owns token revocation authority, under what conditions, and audit administrative API usage.

## 9. When Using `SessionManager`, What Does Metadata Affect?

`ClientAuthentication.login()` has return type `VaultToken`. An implementation can return a `LoginToken` directly and still satisfy the interface contract. `SessionManager` uses the token for subsequent `VaultTemplate` calls; for lifecycle-aware managers, metadata serves as input to schedule renewals and re-logins.

```mermaid
sequenceDiagram
    participant App as Java application
    participant M as LifecycleAwareSessionManager
    participant A as ClientAuthentication
    participant V as Vault server

    App->>M: getSessionToken()
    M->>A: login()
    A->>V: Send authentication proof (if needed)
    V-->>A: Token + auth metadata
    A-->>M: LoginToken / VaultToken
    opt Result is only VaultToken and self-lookup is enabled
        M->>V: auth/token/lookup-self
        V-->>M: TTL, renewable, type, accessor...
    end
    M-->>App: VaultToken used for request
    M->>V: auth/token/renew-self when eligible
    V-->>M: Post-renewal TTL or error
    opt Cannot continue with old token
        M->>A: login() again when appropriate
    end
```

### The `TokenAuthentication` Case

A configuration providing a fixed token can yield a plain `VaultToken` without TTL. By default, `LifecycleAwareSessionManager` can call `auth/token/lookup-self` to fetch TTL, renewable flag, accessor, and token type for management. This requires Vault reachability and proper permissions, as well as handling errors if the token cannot be looked up. If **self-lookup is disabled**, the manager cannot infer TTL from the token string alone.

### Login-Based Methods Such as Kubernetes or AppRole

Auth methods that perform an actual login typically return a `LoginToken` carrying metadata from the response. The manager has the data needed to schedule renewals. When the token reaches its lifecycle limit, the manager can obtain a new token by calling `ClientAuthentication.login()` again, though this succeeds only if the **bootstrap credential** (JWT, SecretID, certificate, or cloud proof) remains valid.

### What to Watch Out For on Shutdown

`LifecycleAwareSessionManager` supports revoking the session token it manages when the application shuts down, though rules differ by token type and origin. According to Spring Vault documentation, **a login-issued token of type service** can be revoked when the manager shuts down. A pre-supplied `VaultToken` (for example from `TokenAuthentication`) is not automatically revoked by the manager merely because the application stops. This avoids accidentally invalidating a token that may still be managed or shared externally.

Do not assume every token is reliably revoked when the application receives a stop signal: the process can be killed abruptly or Vault can be temporarily unavailable. Short TTLs, least-privilege policies, and proactive incident revocation procedures remain essential.

## 10. Vault Token Lifecycle Differs from Secret Lease Lifecycle

In Vault's model, distinguish at least three lifetime groups:

1. **Workload bootstrap credential** (such as a ServiceAccount JWT): lifetime managed by the identity-issuing platform.
2. **Vault token**: issued after auth with its own TTL/renewability, used to call Vault APIs.
3. **Secret lease**: such as dynamic database credentials or time-bounded certificates; managed by the secrets engine and Vault lease manager per policy/engine configuration.

```mermaid
flowchart LR
    A[Kubernetes JWT TTL] --> B[Vault auth]
    B --> C[Vault token TTL]
    C --> D[Read KV v2]
    C --> E[Issue dynamic DB credential]
    C --> F[Request PKI certificate]
    E --> G[Dynamic secret lease TTL]
    F --> H[Certificate validity]
```

For example, `orders-api` acquires dynamic database credentials with a 1-hour TTL using a Vault token with a 15-minute TTL. The result is **two separate clocks**: the Vault token needs renewal or re-login for future API calls; the DB credentials have their own lifecycle and can be revoked by Vault or expire with their lease. If the Vault token is revoked, depending on the token/lease relationship, associated leases may also be revoked; never assume a dynamic credential survives the full hour if its parent token is revoked.

With KV v2, secrets are typically static/versioned data and do not carry a dynamic lease TTL like database credentials. Transit encryption requires a valid token to call the API, yet encrypting into ciphertext does not create a *token lease* on the ciphertext. PKI certificates have their own `notBefore`/`notAfter` validity window; certificate expiration does not automatically shift when the Vault token is renewed.

| Question | Where to check? |
|---|---|
| Can the token be renewed? | `LoginToken` metadata + Vault token lookup/renew response |
| Does the token have permission to read a KV path? | Vault policies and capabilities for the API path |
| When do dynamic DB credentials expire? | Lease metadata and the secrets engine managing the lease |
| Is the PKI certificate still valid? | Certificate validity and PKI revocation status |
| Has the Pod's JWT expired? | Workload identity provider and JWT claims |

## 11. Metadata Misinterpretations That Cause Incidents

| Misconception | Why it is wrong | Proper approach |
|---|---|---|
| "The object is a `VaultToken`, so the token has no TTL." | The class lacks metadata; it does not prove the token on Vault lacks a TTL | Look up the token via API/session manager if needed |
| "`getLeaseDuration()` = 900 means 900 seconds always remain." | That is a duration captured at a specific point, not a live countdown | Read values after renew/lookup, track receipt time, and keep a safety margin |
| "`isRenewable()` true guarantees infinite renewal." | Max TTL, explicit max TTL, revocation, permissions, and server errors can still block it | Monitor renewal responses and support re-login |
| "`getAccessor()` can be sent in `X-Vault-Token`." | Accessors are only for permission-controlled admin operations | Use `getToken()` over a secure HTTP client |
| "`LoginToken` contains the policy list." | This Spring Vault class has no default policy getter | Inspect policies attached in Vault and actual permissions |
| "Batch tokens can be renewed just like service tokens." | Batch tokens do not support service-token renewal | Pick the right token type; prepare to re-login when batch tokens expire |
| "Renewing the token automatically renews database leases." | Token sessions and secret leases are separate lifecycles | Manage leases explicitly when using dynamic secrets |
| "Shutdown guarantees every token is revoked." | Applies only to certain tokens under ownership/type rules and graceful shutdown | Use short TTLs and proper revocation workflows; never rely solely on shutdown |

### Real-World Failure Analysis Example

**Symptom:** `orders-api` runs smoothly for 15 minutes, then KV reads start failing with `403`.

**Ordered diagnostic workflow:**

1. Determine whether the error comes from the **login** request or the post-login **KV read** API. Do not conflate them.
2. Inspect token type, TTL, renewability, and last renewal time using secret-redacted diagnostics.
3. Confirm whether the session manager actually manages token lifecycle or only uses a fixed token via `SimpleSessionManager`.
4. If refresh failed, distinguish Vault unavailability, token revocation, reaching max TTL, or an expired bootstrap credential.
5. If the token is still valid, inspect the policy and KV v2 path (`kv/data/...`) to rule out an authorization error.
6. Re-verify using a known-good case with the same role/policy; do not widen production policies just to "test".

**Recommended observability:** successful login/renewal counts, categorized auth and renewal errors, request latency, and remaining TTL when safely surfaced. **Do not observe by** printing raw tokens, token accessors, JWTs, or full login responses into logs, metrics, traces, or alerting systems.

## 12. Java Practice Example: Reading Metadata Safely

The goal is to distinguish **known** lifecycle information from **unknown**, avoiding turning missing metadata into a false assumption. The following Java 17+ example makes no Vault calls and fits unit-level practice:

```java
import java.time.Duration;
import java.util.Optional;

import org.springframework.vault.authentication.LoginToken;
import org.springframework.vault.support.VaultToken;

public final class SessionTokenDescription {

    public record Snapshot(
            boolean lifecycleMetadataAvailable,
            Optional<Duration> ttl,
            Optional<Boolean> renewable,
            Optional<String> tokenType) {}

    public static Snapshot from(VaultToken token) {
        if (token instanceof LoginToken login) {
            return new Snapshot(
                    true,
                    Optional.of(login.getLeaseDuration()),
                    Optional.of(login.isRenewable()),
                    Optional.ofNullable(login.getType()));
        }

        return new Snapshot(false, Optional.empty(),
                Optional.empty(), Optional.empty());
    }

    public static void main(String[] args) {
        VaultToken supplied = VaultToken.of("example-supplied-token");
        VaultToken loggedIn = LoginToken.renewable(
                VaultToken.of("example-login-token"),
                Duration.ofMinutes(15));

        Snapshot unknown = from(supplied);
        Snapshot known = from(loggedIn);

        System.out.println("Supplied has metadata: "
                + unknown.lifecycleMetadataAvailable());
        System.out.println("Login TTL: " + known.ttl().orElse(Duration.ZERO));
        System.out.println("Login renewable: " + known.renewable().orElse(false));
    }
}
```

`LoginToken.renewable(...)` in this example merely simulates a return value for testing purposes. It does not contact Vault or guarantee the server will allow renewal. Real applications should let `ClientAuthentication` receive the real response and let `LifecycleAwareSessionManager` handle the lifecycle.

## 13. Scenario Lab

**Context:** `catalog-api` logs in using Kubernetes auth. Initially Vault returns `client_token`, `lease_duration=1200`, `renewable=true`, `token_type="service"`, and an `accessor`. The application needs to read KV v2, use Transit to encrypt sensitive data, and run continuously for days. Another flow fetches dynamic database credentials with a 30-minute lease.

**Requirements:**

1. State the difference between storing this token as a `VaultToken` versus a `LoginToken` in Spring Vault.
2. Identify which data can be read from `LoginToken` and which data only the Vault server or a lookup API can fully confirm.
3. Outline the handling sequence when 2 minutes of TTL remain, renewal fails because max TTL is reached, yet the Kubernetes JWT is still valid.
4. Explain whether obtaining a 30-minute dynamic credential lease automatically extends the Vault token by 30 minutes.
5. Propose three checks to prove the application respects token TTL, policy permissions, and separate leases.

**Suggested solution:**

- `VaultToken` only enables sending `X-Vault-Token`. `LoginToken` inherits the token value and carries TTL/renewability/accessor/type, making it useful for session management.
- TTL, renewability, accessor, and type can be read via `LoginToken` getters; max TTL, explicit max TTL, policies, use limits, and actual revocation status must be determined from Vault configuration, responses, or appropriate lookups.
- `LifecycleAwareSessionManager` will attempt renewal when eligible, then re-login once the old token can no longer be used. Since the Pod's JWT is still valid, the auth method can issue a new token; however, changed roles or policies can still cause login rejection.
- A dynamic secret lease has its own clock. Renewing the token does not renew the lease, and vice versa; parent token permissions/revocation can still affect lease revocation.
- Checks: (i) token login and renew/re-login with a short TTL, (ii) policy allowing the exact API path while denying another path, (iii) dynamic lease expiration/revocation occurring independently in a Vault test instance environment.

### Evaluation Rubric

| Criterion | Passing standard |
|---|---|
| Distinguishes Java objects from Vault state | Never infers TTL/policies merely from having a `VaultToken` |
| Understands the relative nature of TTL | Never treats an old `Duration` as a real-time clock |
| Distinguishes `renew` and `re-login` | Correctly identifies the credential source needed to re-login |
| Recognizes token types | Knows how service and batch tokens differ in renewal and revocation |
| Keeps credentials safe | Never outputs tokens, accessors, or sensitive responses into logs or metrics |
| Understands secret leases | Never conflates secret TTL with Vault login token TTL |

## 14. Self-Check Questions

1. Why can `ClientAuthentication.login()` declare a return type of `VaultToken` while returning a `LoginToken` at runtime?
2. Does `VaultToken.of(...)` contact Vault or validate the token's permissions?
3. What Java type does `LoginToken.getLeaseDuration()` return? Does that value count down automatically with wall-clock time?
4. Why does `isRenewable()` returning true not guarantee a token can still be renewed the next day?
5. How do `service` and `batch` tokens differ in renewal, accessor, and revocation?
6. Can `LoginToken.getAccessor()` be used to read KV instead of `getToken()`? Why must the accessor still be protected?
7. What does `LifecycleAwareSessionManager` do when `ClientAuthentication` returns only a `VaultToken` and self-lookup is enabled?
8. Does `orders-api` holding a `LoginToken` with a 15-minute TTL tell you anything definitive about a dynamic DB credential with a 1-hour lease?
9. Why can't `getType()==null` be treated as proof that a token is not a service token?

**Principle to remember:** `VaultToken` is **the value used to authenticate requests**; `LoginToken` is **that value plus lifecycle metadata**; `SessionManager` uses the metadata to manage the session; **the Vault server** is the source of truth for TTL, renewal, revocation, and policies. Token lifecycles and secret lease lifecycles are related, but they are not the same thing.

## References

- [Spring Vault — Authentication Methods, Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `VaultToken`/`LoginToken` distinction, self-lookup, renewal, and re-login.
- [Spring Vault API — `VaultToken`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultToken.html): factories, `getToken()`, `toCharArray()`.
- [Spring Vault API — `LoginToken`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LoginToken.html): TTL, renewable, accessor, token type, and factories.
- [Spring Vault API — `LifecycleAwareSessionManager`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/LifecycleAwareSessionManager.html): renewal, lookup, and session-close revocation.
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): service/batch tokens, accessor, TTL, periodic, and explicit max TTL.
- [HashiCorp Vault — Token Auth Method API](https://developer.hashicorp.com/vault/api-docs/auth/token): lookup, renew, revoke APIs, token roles, and lifetime parameters.
