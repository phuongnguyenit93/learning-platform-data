# Separating Data Creation Permissions from Final Data Retrieval Permissions

## 1. The Problem: Data Issuers and Data Consumers Need Different Privileges

Suppose a Java/Spring deployment system needs to issue a `SecretID` so a new container can log into HashiCorp Vault via AppRole. The CI/CD pipeline has permission to **create the SecretID**; the runtime container only needs to **receive the SecretID and use it to log in**. If CI/CD reads the SecretID in plaintext and passes it through several orchestration layers, the secret value could end up in logs, environment variables, command history, API responses, or build artifacts.

In the **Spring Vault** module, `VaultTemplate`/`VaultOperations` serves as the Java gateway to Vault; workload authentication, Vault ACL policies, tokens/leases, KV, Transit encryption, and PKI can all produce sensitive data. Vault's **response wrapping** solves a major part of the distribution problem: the creator requests a **short-lived wrapping token**, while the final recipient uses that token to retrieve the original payload **once**.

Privilege-separation model:

- **Producer / provisioning service:** allowed by Vault ACL to invoke the data-creation endpoint (e.g., generating an AppRole SecretID) with mandatory response wrapping; transfers the wrapping token over a protected channel.
- **Transport / orchestrator:** delivers the wrapping token to the right workload; never needs to read the actual SecretID value.
- **Consumer / Java workload:** receives the token, verifies origin and expiration, unwraps once, and uses the secret for business logic; has no permission to create SecretIDs for itself.
- **Vault:** holds the wrapped payload in a cubbyhole bound to the wrapping token, enforces the TTL, and rejects reuse of a consumed token.

Be precise about what this achieves: it **separates Vault API access privileges and processing responsibilities**, while reducing plaintext exposure along the distribution path. A wrapping token remains a **bearer credential**: anyone holding an unused, unexpired token can unwrap it. Because the producer briefly held the wrapping token, wrapping does not cryptographically prevent a malicious producer from unwrapping if it tries. Preventing producer abuse requires trust boundaries, privilege limits, secure delivery channels, auditing, and monitoring.

## 2. How Does Cubbyhole Differ from Response Wrapping?

`cubbyhole/` is a special secrets engine enabled out of the box in Vault. Each Vault token gets its **own cubbyhole space**; token A cannot read data inside token B's cubbyhole. Data in cubbyhole lives alongside the **token's lifecycle**: when the token expires or is revoked, its cubbyhole is destroyed; individual cubbyhole values have no independent TTL like a dynamic secret lease.

**Response wrapping** is Vault's mechanism using cubbyhole under the hood:

1. A client calls a normal API and requests wrapping, e.g., via header `X-Vault-Wrap-TTL: 90s`.
2. Vault executes the API, creates the original response, and stores it in the cubbyhole of a **new wrapping token**.
3. Vault returns `wrap_info` containing the token, TTL, timestamp, and `creation_path`; it does not return the original secret data/auth to the producer.
4. The recipient uses the wrapping token with `sys/wrapping/lookup` to verify details before opening, then calls `sys/wrapping/unwrap` to fetch the original response.
5. A successful unwrap **consumes the wrapping token**; a second call with that token fails.

| Characteristic | Regular Cubbyhole | Response wrapping |
| --- | --- | --- |
| Where is data stored? | `cubbyhole/<path>` belonging to the active token. | Original response sits inside the cubbyhole of the Vault-issued wrapping token. |
| Who can read it? | The token owning the cubbyhole with matching permissions. | Anyone holding a valid, un-unwrapped wrapping token. |
| Lifetime | Follows the owning token's lifecycle. | Follows the wrapping token's TTL (independent of the original secret's TTL). |
| How many reads? | Readable per policy and token lifecycle. | **Unwrapped once**; metadata lookup does not consume the token. |
| Used for | Temporary data store tied to a token identity. | Handing off sensitive responses between an API caller and final consumer. |
| Common APIs | `cubbyhole/...` | `sys/wrapping/lookup`, `sys/wrapping/unwrap`, `sys/wrapping/rewrap`. |

**Do not simulate response wrapping by writing a secret into the CI/CD token's cubbyhole and handing the CI/CD token to the application.** Doing so transfers CI/CD's entire privilege set to the consumer and breaks privilege boundaries. Use a **dedicated wrapping token** issued by Vault; this token lacks the general permissions of the data-creation token.

## 3. Distribution Architecture and Permission Boundaries

Example distributing an AppRole SecretID to `orders-service`:

~~~mermaid
sequenceDiagram
    autonumber
    participant P as CI/CD (Producer)
    participant V as Vault
    participant O as Orchestrator
    participant C as Java workload (Consumer)
    P->>V: POST auth/approle/role/orders-service/secret-id + Wrap-TTL
    V->>V: Generate SecretID; store response in wrapping token's cubbyhole
    V-->>P: wrap_info: token, TTL, creation_path
    P->>O: Hand off wrapping token over protected channel
    O->>C: Deliver wrapping token to target workload
    C->>V: sys/wrapping/lookup
    V-->>C: creation_path, creation_time, TTL
    C->>C: Verify path, TTL, and expected context
    C->>V: sys/wrapping/unwrap (once)
    V-->>C: Original SecretID; wrapped token consumed
    C->>V: auth/approle/login with RoleID + SecretID
    V-->>C: Least-privilege runtime token
~~~

Here AppRole's `RoleID` and `SecretID` are two distinct pieces: RoleID can be distributed via a separate configuration channel; SecretID must be protected and can carry a TTL and usage limit. If an attacker obtains both RoleID and SecretID, they can attempt to log in unless constrained further by CIDR bindings, TTL, usage count, and authentication policies.

**Recommended privilege separation table:**

| Actor | Permitted to | Does not need permission to |
| --- | --- | --- |
| Vault administrator / IaC | Manage AppRole, attach policies, and set wrapping constraints. | Receive every SecretID in runtime flows. |
| CI/CD producer | Call `auth/approle/role/orders-service/secret-id` **with mandatory wrapping**. | Hold `orders-service` runtime tokens or read business secrets. |
| Orchestrator | Receive and deliver the wrapping token, routing to the exact instance. | Call SecretID-creation APIs. |
| Java consumer | Lookup/unwrap the delivered wrapping token; use SecretID for AppRole login. | Call SecretID-creation endpoints or modify policies/roles. |

An intermediary can still steal a token it sees. The design goal is to keep plaintext out of intermediaries, shrink the exposure window, and **detect** early token consumption; never treat a wrapping token as public data.

## 4. Designing the Producer Policy: Forcing Vault to Return a Wrapped Response

In a test environment, operations first configures AppRole `orders-service` and attaches a token policy scoped strictly to the workload (for instance, reading only required KV paths). The producer uses its own Vault token with ACLs restricted to the SecretID-creation endpoint.

Example **producer** policy:

~~~hcl
# orders-secretid-producer.hcl
path "auth/approle/role/orders-service/secret-id" {
  capabilities = ["create", "update"]

  # Require response wrapping; disallow plaintext responses.
  min_wrapping_ttl = "1s"

  # Cap how long the token may remain deliverable to the consumer.
  max_wrapping_ttl = "120s"
}
~~~

A `min_wrapping_ttl` greater than 0 (such as `1s`) makes response wrapping mandatory on that path; `max_wrapping_ttl` sets the upper bound. Never equate the wrapping token's TTL with `secret_id_ttl`, `secret_id_num_uses`, or the TTL of the token issued after AppRole login.

The policy should pin the exact role name. Use wildcards like `auth/approle/role/+/secret-id` only if the producer truly creates SecretIDs for multiple roles under well-defined delegation boundaries. The producer token itself must be issued through an appropriate workload/CI authentication method. Never embed a Vault root token in a pipeline.

**Separation of privileges combines ACLs and wrapping policies:** if the producer has another API route returning the same data without mandatory wrapping, or simultaneously holds consumer credentials, the policy above is insufficient to enforce separation of duties.

## 5. End-to-End Practice with the Vault CLI

These commands illustrate on a **development/test Vault** that already has AppRole `orders-service`. Administrators create the role, configure policies, and provide RoleID via a separate channel. Never run commands with real credentials in terminals with command history or CI logs.

### 5.1. Producer Requests a Wrapped SecretID

~~~bash
# Current VAULT_TOKEN belongs to the producer.
# -f sends a POST without extra body data.
vault write -wrap-ttl=90s -f \
  auth/approle/role/orders-service/secret-id
~~~

The output displays metadata similar to (values are illustrative, not valid tokens):

~~~text
Key                          Value
---                          -----
wrapping_token               <ONE_TIME_WRAPPING_TOKEN>
wrapping_accessor            <WRAPPING_ACCESSOR>
wrapping_token_ttl           1m30s
wrapping_token_creation_path auth/approle/role/orders-service/secret-id
~~~

The producer delivers **only** `wrapping_token` over a protected channel (such as an access-controlled secret injection mechanism scoped to the exact pod/VM); never send the raw SecretID, and never place the token in URLs, query strings, issue trackers, or long-lived artifacts. Treat the token as a secret and never log its value.

### 5.2. Consumer Verifies and Unwraps

The recipient can use the Vault CLI in a test environment to illustrate:

~~~bash
# Replace below with the token received over the private channel.
WRAPPING_TOKEN="<ONE_TIME_WRAPPING_TOKEN>"

# Lookup reads metadata only; does not return SecretID or consume the token.
vault write sys/wrapping/lookup token="$WRAPPING_TOKEN"

# After verifying creation_path and expiration:
vault unwrap "$WRAPPING_TOKEN"
~~~

The lookup output must show `creation_path` equal to `auth/approle/role/orders-service/secret-id`. When using Vault namespaces, both producer and consumer must operate in the namespace where the wrapping token was issued; verify Vault address/TLS server identity and configured namespace.

In the lab, `vault unwrap` prints the SecretID in plaintext to the terminal, so **production should unwrap directly inside application/agent memory**, never writing it to stdout, temporary files, tracing, or metrics. After a successful unwrap, calling `vault unwrap "$WRAPPING_TOKEN"` again must fail. If it fails because the token was already used or its TTL expired, do not loop indefinitely on the old token; ask the producer for a **new wrapping token** after investigating.

> **HTTP rule to remember:** When calling `POST /v1/sys/wrapping/unwrap`, you can pass the wrapping token in `X-Vault-Token` *or* authenticate with another authorized token and pass the wrapping token in the body. Never pass **the same wrapping token in both the header and the body**, as doing so can consume the token improperly and lose the response.

### 5.3. Consumer Logs In and Obtains a Runtime Token

After unwrapping the SecretID, the consumer combines it with the RoleID received over the separate channel:

~~~bash
# Lab illustration: placeholders loaded safely into test environment.
vault write auth/approle/login \
  role_id="<ROLE_ID_FOR_ORDERS_SERVICE>" \
  secret_id="<UNWRAPPED_SECRET_ID>"
~~~

The token returned from AppRole login is the **runtime Vault client token**, carrying `orders-service`'s business policy—distinct from the single-use wrapping token and the producer token. Spring Vault can manage the runtime token/session and renewal lifecycle via the appropriate authentication/session manager.

In real applications, AppRole login should be handled through Spring Vault's `AppRoleAuthentication` configuration, or `CubbyholeAuthentication`/Vault Agent when appropriate; never hardcode RoleID/SecretID in code. If handling SecretID manually, minimize how long sensitive variables live and guard heap dumps, crash reports, and diagnostics.

## 6. Spring Vault Integration via VaultWrappingOperations

Spring Vault exposes `VaultWrappingOperations` via:

~~~java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;

VaultWrappingOperations wrapping = vaultOperations.opsForWrapping();
~~~

Key methods:

| Spring Vault API | Meaning | Notes |
| --- | --- | --- |
| `lookup(VaultToken)` | Reads wrapping token metadata. | Does not consume the token; may return `null` if expired/missing. |
| `read(VaultToken)` | Unwraps and returns `VaultResponse`. | Single-use; may return `null` or throw an exception if token is invalid. |
| `read(VaultToken, Class<T>)` | Unwraps into a declared target type. | Choose a type matching the original response. |
| `rewrap(VaultToken)` | Swaps the wrapping token without reading plaintext. | Invalidates old token; creation TTL is reused. |
| `wrap(Object, Duration)` | Wraps data sent by the caller to Vault. | Caller already had plaintext before calling; creation path is `sys/wrapping/wrap`. |

### 6.1. Java Consumer: Verifying Origin Before Unwrapping

This service example specifically handles **receiving a SecretID wrapped directly from the AppRole endpoint**. The `VaultOperations` bean must be configured to connect securely to Vault in the right namespace; auth/session wiring follows your project's Spring Vault setup.

~~~java
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.vault.authentication.VaultToken;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultWrappingOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.vault.support.WrappedMetadata;

@Service
public class AppRoleSecretIdReceiver {

    private static final String EXPECTED_CREATION_PATH =
            "auth/approle/role/orders-service/secret-id";

    private final VaultWrappingOperations wrapping;

    public AppRoleSecretIdReceiver(VaultOperations vaultOperations) {
        this.wrapping = vaultOperations.opsForWrapping();
    }

    /** Call once only per wrapping token received over a secure channel. */
    public String receiveSecretId(String deliveredWrappingToken) {
        VaultToken token = VaultToken.of(deliveredWrappingToken);

        WrappedMetadata metadata = wrapping.lookup(token);

        if (metadata == null
                || !EXPECTED_CREATION_PATH.equals(metadata.getPath())) {
            // Never log token/SecretID. Raise a dedicated security alert.
            throw new IllegalStateException(
                    "Invalid wrapping token or unexpected origin");
        }

        VaultResponse response = wrapping.read(token);
        Map<String, Object> data =
                response == null ? null : response.getData();

        if (data == null || !(data.get("secret_id") instanceof String id)
                || id.isBlank()) {
            throw new IllegalStateException(
                    "Unable to retrieve SecretID from wrapped response");
        }

        return id; // Pass straight to AppRole login; never log.
    }
}
~~~

In production code, add metadata validation for `creationTime`, TTL, and operational deadlines; verify Vault TLS endpoint/namespace; and throw categorized exceptions without exposing tokens. `lookup` followed by `read` is not an atomic transaction: the token can expire or be consumed by someone else between the two calls. When `read` fails after `lookup` succeeded, treat it as an anomaly to investigate—never silently fall back to the producer token or plaintext sources.

`VaultWrappingOperations` operations exist since Spring Vault 2.1; the snippet above assumes a compatible Spring Vault dependency version. Avoid storing `deliveredWrappingToken` in a singleton service field or accidentally printing it via `toString()`.

### 6.2. Java Producer: Wrapping Directly at the Source Endpoint

Depending on library version and HTTP client setup, requests can send `X-Vault-Wrap-TTL` on the source endpoint call. With Spring Vault 4.1+, `VaultClient` provides `ResponseSpec.wrap(Duration)`; illustrative example (assuming client is configured with a secure Vault endpoint/TLS and producer token):

~~~java
import java.time.Duration;
import java.util.Map;
import org.springframework.vault.client.VaultClient;
import org.springframework.vault.support.WrappedMetadata;

// vaultClient is configured to reach the Vault endpoint securely.
// producerToken holds a policy to create SecretIDs with min/max wrapping TTL.
WrappedMetadata wrapped = vaultClient.post()
        .path("auth/approle/role/orders-service/secret-id")
        .token(producerToken)
        .body(Map.of())
        .retrieve()
        .wrap(Duration.ofSeconds(90));

// Pass only wrapped.getToken() over a secure delivery channel.
// Never serialize the entire wrapped metadata into logs.
~~~

The benefit of wrapping **on the original request** is that the producer never receives a plaintext SecretID response, and `creation_path` accurately reflects the SecretID issuance endpoint. Calling `VaultWrappingOperations.wrap(body, ttl)` to send a map the producer already holds produces **wrapped arbitrary data** with `creation_path=sys/wrapping/wrap`. While handy for wrapping custom data, it **does not prove** Vault generated the data from the expected business endpoint; consumers should not accept it as proof of SecretID origin.

### 6.3. Do Not Confuse `CubbyholeAuthentication` with the Response Wrapping API

Spring Vault also provides `CubbyholeAuthentication` for bootstrap authentication flows, retrieving a wrapped token/secret at login and working with `AuthenticationSteps`. That class handles the **application login flow**. `VaultWrappingOperations` is the API for **lookup/unwrap/rewrap/wrap**. Both can complement each other, yet not every class named "cubbyhole" reads `cubbyhole/...` directly using a runtime token.

When automated login mechanisms already exist (Spring Cloud Vault, Vault Agent), prefer standard auth configuration rather than re-implementing SecretID issuance and receipt inside custom controllers or startup listeners.

## 7. Validating Wrapping Tokens: Beyond Checking Expiration

Consumer-side verification should proceed in strict order:

1. **Establish expectations before receipt:** exact path, namespace, Vault environment, target workload, maximum TTL, and acceptable delivery window.
2. **Receive token via private channel:** bind to the right workload instance, use TLS and platform secret delivery, and keep out of logs/URLs.
3. **Lookup before unwrap:** call `sys/wrapping/lookup`, confirm the token is unused/unexpired and `creation_path` matches the expected API.
4. **Unwrap once:** call `sys/wrapping/unwrap`, processing only payloads matching the expected schema and identity.
5. **Use and scrub data:** log in with the SecretID without retaining it long; emit success/failure telemetry without logging secret values.
6. **Investigate bad tokens:** expiration, revocation, or early unwrapping by another party can all cause failures. Combine audit logs and delivery-channel records to pinpoint the cause.

For the AppRole example, expected `creation_path` must be:

~~~text
auth/approle/role/orders-service/secret-id
~~~

Do not merely check whether the path starts with `auth/approle/role/`, as the token might come from a different role. If the expected secret lives in KV, match the exact path and API version (KV v1 vs. v2 paths differ). Seeing `sys/wrapping/wrap` or `cubbyhole/...` unexpectedly when an AppRole endpoint was expected should be treated as an origin error; an intermediary may have wrapped another response after reading data earlier.

`creation_path` helps verify the original request source on **your trusted Vault server**, yet it does not authenticate the final recipient and is not a cryptographic signature on the payload. Pair it with Vault TLS verification, exact namespaces, access-controlled delivery, auditing, and single-use enforcement.

### 7.1. TTLs That Must Be Distinguished

| TTL / limit | Where does it come from? | Meaning |
| --- | --- | --- |
| Wrapping token TTL | `-wrap-ttl=90s`, header, or `wrap(Duration)` | Time allowed for the consumer to unwrap. |
| Min/max wrapping TTL | Producer policy | Forces wrapping and caps delivery window. |
| AppRole SecretID TTL | AppRole settings such as `secret_id_ttl` | Time SecretID remains valid for login after unwrapping. |
| SecretID number of uses | `secret_id_num_uses` | Number of logins allowed per SecretID. |
| Runtime Vault token TTL | Token returned by `auth/approle/login` | Time the workload may call Vault APIs under its runtime policy. |

Wrapping TTL does not "extend" SecretID TTL. Once the wrapping token expires, the recipient can no longer retrieve the response, even if the inner SecretID theoretically has time left. After a successful unwrap, the wrapping token cannot be reused; the received SecretID follows its own lifecycle.

### 7.2. Is Rewrap the Same as Unwrap?

`sys/wrapping/rewrap` creates a new wrapping token holding the **same response**, without returning plaintext to the caller. The old token is invalidated and the new token gets an equivalent creation TTL for re-delivery. Use rewrap only for clear operational reasons, such as rotating the token in a delivery system that must never see the secret. If relying on `creation_path` for origin verification, check how your Vault version preserves origin metadata before accepting rewrapped tokens; do not assume identical provenance behavior to wrapping directly at the source API.

Rewrap also does not extend the TTL of the inner SecretID or token. Systems requiring rotation must manage the underlying secret's lifecycle independently.

## 8. Common Design Mistakes

| Symptom / anti-pattern | Problem | Redesign |
| --- | --- | --- |
| Producer calls API unwrapped and sends plaintext itself. | Plaintext passes through producer, CI logs, or orchestrator. | Enforce `min_wrapping_ttl`, attach wrap TTL on source call, and verify response holds only wrap info. |
| Sending the producer token to the consumer to read cubbyhole. | Consumer inherits all of the producer's privileges. | Use a dedicated wrapping token; never share a secret-issuing token. |
| Producer holds both SecretID-creation rights and consumer login rights. | Privilege separation becomes ineffective. | Separate auth roles, ACLs, RoleID/SecretID distribution channels, and least-privilege workload roles. |
| Putting the wrapping token in a URL or log. | It is a bearer credential and can be consumed early. | Use protected delivery channels, scope to target workload, and redact tokens from logs/traces. |
| Skipping `creation_path` lookup before unwrapping. | Unknown which API produced the token. | Match path strictly against the designated endpoint. |
| Using `sys/wrapping/wrap` for SecretIDs while trusting it came from AppRole. | Sender can wrap arbitrary data. | Wrap the SecretID endpoint directly and verify creation path. |
| Wrapping TTL set too long. | Widens the window in which a stolen token can be used. | Pick a short, realistic TTL covering provisioning plus startup. |
| Wrapping TTL set too short. | Slow pod startup causes expiration before unwrap. | Measure real latency, configure orchestration timeouts/retries, and issue fresh tokens carefully. |
| Retrying unwrap with the same token after an unclassified error. | Unwrap is single-use; response may already have been consumed. | Record failure, inspect audit logs, and issue a fresh wrapped response when appropriate. |
| Conflating Vault auth token TTL with wrapping TTL. | Confuses session lifetime with handoff protection window. | Track all three lifecycles: wrapping token, SecretID, and runtime token. |

Another critical pitfall is **letting APIs or middleware auto-log HTTP response bodies/headers**. When debug wire logging is turned on, both `wrap_info.token` and unwrapped `secret_id` must be masked. Check APM, tracing, and exception-handler configurations before deploying.

## 9. Monitoring, Auditing, and Incident Response

Vault audit logs help investigate unexpected token consumption, though you must verify how audit devices and log tools handle tokens/accessors; never copy sensitive values into unprotected observability systems.

Measure:

- Count of wrapped responses created and delivered to consumers, grouped by environment and endpoint type (never use tokens as metric labels).
- Elapsed time from wrapping token creation to workload unwrap; rate of tokens expiring before use.
- Lookup/unwrap failure counts, `creation_path` mismatches, malformed payload schemas, and early-consumed token events.
- Post-unwrap AppRole login success rate, SecretID and runtime token TTLs, clock skew, and Vault/network errors.
- Revoke/rotation events to spot misdelivered tokens or wrong-role issuances.

Typical response playbooks:

**Case A — lookup reports invalid token:** token may have expired, been revoked, or been unwrapped by someone else. Halt bootstrapping, inspect audit logs and delivery timestamps. Do not automatically conclude an attack occurred, yet treat it as an anomaly.

**Case B — lookup valid, unwrap fails:** possible race between two consumers or expiration between calls. Ensure only one workload receives a token; never retry indefinitely and never log tokens. Issue a replacement token only after confirming safe idempotency of the issuance step.

**Case C — unexpected creation path:** reject even while the token is still valid; inspect Vault endpoint, namespace, source API, middleware, and delivery pipeline. Never use plaintext from a wrong-origin payload.

**Case D — unwrap succeeds yet AppRole login fails:** wrapping succeeded; verify RoleID/SecretID belong to the right role, SecretID TTL/uses, CIDR policies, and Vault auth path. Never treat a wrapping token as a runtime token; request a new SecretID per workflow if the secret is no longer usable.

## 10. Meaningful Integration Testing

Test the real flow against a test Vault using separate producer and consumer tokens with distinct permissions. Client mocks alone cannot catch mandatory-wrapping policies, single-use token semantics, or Vault ACL enforcement.

1. **Mandatory wrap policy:** producer calling the SecretID endpoint *without* a wrap TTL must be rejected by Vault; calling with `90s` returns `wrap_info` without plaintext SecretID.
2. **Role and path checks:** lookup must return `creation_path=auth/approle/role/orders-service/secret-id`; tokens from another role or from `sys/wrapping/wrap` must be rejected by the consumer.
3. **Permission isolation:** producer lacks policy to read `orders-service` business KV paths; pre-login consumer cannot call the SecretID-creation endpoint.
4. **Single-use:** after one successful unwrap, repeating lookup/unwrap on the old token must fail.
5. **Expiration:** issue a short-TTL token in a controlled test, wait past expiry, and verify the consumer fails safely; avoid flaky timing-dependent tests.
6. **Target-only delivery:** the same token must never be handed simultaneously to two pods/instances; once one consumer succeeds, any second attempt receives no plaintext.
7. **Runtime login:** unwrapped RoleID and SecretID authenticate to yield a policy-scoped AppRole token; that token has no admin or SecretID-creation rights.
8. **Logging check:** wrapping tokens, SecretIDs, and runtime tokens never appear in pipeline logs, Spring logs, traces, crash reports, or test reports.

Example consumer pseudo-assertion:

~~~java
VaultToken wrappedToken = VaultToken.of(deliveredToken);

WrappedMetadata meta = wrapping.lookup(wrappedToken);
assertNotNull(meta);
assertEquals(
        "auth/approle/role/orders-service/secret-id",
        meta.getPath());

VaultResponse once = wrapping.read(wrappedToken);
assertNotNull(once);
assertNotNull(once.getData().get("secret_id"));

// Token consumed: plaintext must never be returned a second time.
VaultResponse twice = wrapping.read(wrappedToken);
assertNull(twice);
~~~

With API/Vault setups that throw an exception instead of returning `null` on the second unwrap, tests must accept the expected **invalid-token error**; the criterion is never receiving the payload twice. Never rely on mocks to "prove" single-use enforcement.

## 11. When to Use—and When Not to Use—Response Wrapping

**Good fit:** bootstrapping AppRole SecretIDs for VMs/pods, handing dynamic credentials from provisioning systems to runtime, issuing sensitive keys/materials from Vault to one intended consumer in a single pass, and avoiding plaintext exposure across intermediate layers.

**Does not replace:** strong workload authentication; Vault ACLs/RBAC; TLS; CA/hostname verification; Transit encryption keys; KV/dynamic secret lifecycles; token/lease management; or protecting data sources and the consumer itself after unwrapping.

If a workload can **authenticate directly** to Vault using Kubernetes/AWS/IAM/workload identity without receiving a SecretID from CI/CD, doing so often eliminates bootstrap SecretID delivery altogether. Whenever sensitive responses still must cross an intermediary, response wrapping remains a solid mechanism to reduce plaintext exposure and detect early token usage.

## 12. Self-Assessment Questions

1. Why does a producer authorized to create a SecretID not need to see the plaintext SecretID during handoff?
2. Why can you not hand the producer's Vault token to the consumer to read from a regular cubbyhole?
3. How do `min_wrapping_ttl` and `max_wrapping_ttl` enforce separation of privileges? Does wrapping TTL make a SecretID live longer?
4. Why must a wrapping token still be protected like a credential even though it contains no plaintext directly?
5. If `creation_path=sys/wrapping/wrap` while the app expects `auth/approle/role/orders-service/secret-id`, how must it react?
6. Why must `lookup` run before `unwrap`, and why does a successful lookup still not guarantee unwrap will succeed?
7. When a second unwrap attempt fails, what does that prove—and what does it *not* prove?
8. In Spring Vault, how does `opsForWrapping()` differ in responsibility from `CubbyholeAuthentication`?
9. With multiple replicas, how do you ensure each wrapping token is delivered to and processed by only one recipient?
10. When is direct Kubernetes authentication simpler than wrapping an AppRole SecretID?

## References

- [HashiCorp Vault — Response Wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping)
- [HashiCorp Vault — Cubbyhole secrets engine](https://developer.hashicorp.com/vault/docs/secrets/cubbyhole)
- [HashiCorp Vault — Policies and min/max wrapping TTL](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — AppRole best practices, response wrapping](https://developer.hashicorp.com/vault/docs/auth/approle/approle-pattern)
- [HashiCorp Vault — AppRole tutorial: response wrap SecretID](https://developer.hashicorp.com/vault/tutorials/auth-methods/approle)
- [HashiCorp Vault — Wrapping lookup API](https://developer.hashicorp.com/vault/api-docs/system/wrapping-lookup)
- [HashiCorp Vault — Wrapping unwrap API](https://developer.hashicorp.com/vault/api-docs/system/wrapping-unwrap)
- [HashiCorp Vault — Wrapping rewrap API](https://developer.hashicorp.com/vault/api-docs/system/wrapping-rewrap)
- [Spring Vault — VaultWrappingOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultWrappingOperations.html)
- [Spring Vault — VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Vault — VaultClient usage (Spring Vault 4.1+)](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
