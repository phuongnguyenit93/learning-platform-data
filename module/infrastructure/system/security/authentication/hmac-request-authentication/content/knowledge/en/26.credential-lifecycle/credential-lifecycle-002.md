# Credential Activation: Safely Transitioning an HMAC Shared Secret from STAGED to ACTIVE

**Credential activation** is the step that allows a **client identity + key ID + shared secret** tuple to begin being used to **sign or verify** HTTP requests within a defined scope. A credential does not become valid merely because a secret was generated, the client received it, or the key ID appeared in the registry. To become **`ACTIVE`**, there must be an authorized lifecycle decision, proper scope/algorithm configuration, readiness across required verifiers, an appropriate validity window, and revocation/monitoring capability.

This lesson belongs to the **Credential lifecycle** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. In this module, learners design HTTP request authentication using **HMAC with a shared secret**, signing canonical requests containing method, URI, and signed headers/body; practice signature verification, timestamp/nonce replay protection, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**. This lesson focuses on **the workflow to transition a credential state to `ACTIVE`** without introducing vulnerabilities from premature activation, misconfiguration, or equating key existence with key validity.

> **Invariant:** Requests using a credential that is `STAGED`, `REVOKED`, before `activeFrom`, past `expiresAt`, or belonging to the wrong client/audience **must be rejected**, even if the sender genuinely knows the secret and produces a valid HMAC tag. The mere existence of a secret does not replace lifecycle policy.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **provision**, **stage**, **activate**, **retire**, **revoke**, and **expire** in an HMAC credential lifecycle.
2. Design activation criteria including **key material**, authorized principal, client/audience/route scope, algorithm, key validity, and readiness of the signer and each verifier.
3. Understand why **activate** must be conditional and use **atomic compare-and-set**, preventing two controllers from overwriting state or accidentally reactivating a revoked key.
4. Distinguish **server-determined activation time** from **client-signed timestamps**, handle clock skew, and enforce `activeFrom <= serverNow < expiresAt`.
5. Build a **provision-before-use** rollout, overlapping key rotation, replica sync failure handling, and safe rollback decisions.
6. Implement a Java 17 simulation of a registry, readiness tracking, activation authorization checks, an HMAC-SHA256 request signer/verifier, a replay guard, and concurrency/negative test cases.
7. Apply auditing, monitoring, gateway trust boundaries, idempotency, and authorization once a credential is `ACTIVE`.

## 2. How Does Credential Activation Differ from Secret Creation?

Suppose the system issues `key-2026-12` for `partner-42` to replace `key-2026-11`:

~~~text
1) Generate       create shared secret B using a CSPRNG.
2) Provision      store key B in trusted key manager, securely deliver to client.
3) Stage          register metadata: key ID, client, audience, algorithm, validity.
4) Distribute     deploy exact key record/policy to verifiers.
5) Readiness      verify signer received key, verifiers can look it up, and
                  policy/route/clock/nonce store are ready.
6) Activate       allow VERIFY (and SIGN per contract) within the valid window.
7) Observe        monitor traffic, HMAC errors, unknown IDs, replay, and clock.
8) Retire/revoke  decommission old key after overlap or revoke in emergencies.
~~~

| Concept | Meaning | Allowed to verify HMAC by default? |
| --- | --- | --- |
| `GENERATED` | Secret was created, may not have a record yet. | **No**. |
| `PROVISIONED` | Secret stored/delivered via secure channel. | **No**. |
| `STAGED` | Key record and policy ready for testing/readiness checks. | **No** on the production verification path. |
| **`ACTIVE`** | Activation decision committed and server clock is within the validity window. | **Yes**, if scope, HMAC, and replay all pass. |
| `RETIRING` | Phasing out old key usage during overlap. | May verify while still valid, per contract; do not issue new signing requests with the old key. |
| `REVOKED` | Revoked by security policy. | **No**, regardless of timestamp/HMAC. |
| `EXPIRED` | Past `expiresAt`. This can be a **time-derived** state, not necessarily requiring a lifecycle write. | **No**. |

**Secret exists ≠ credential active ≠ HTTP request authenticated ≠ business action authorized.** An HTTP request is authenticated only when the verifier uses the **right active key** to verify the **canonical HMAC** and checks timestamp/nonce; afterward, it must still verify the client's permissions for the action/resource.

### 2.1. Why Not Enable the Key Immediately Upon Creation?

If the client uses the new secret before gateway B is deployed, the same request can experience:

~~~text
Gateway A: key-2026-12 FOUND, ACTIVE, HMAC PASS  -> 200/2xx
Gateway B: key-2026-12 NOT_FOUND or STAGED        -> 401
Gateway C: key-2026-12 wrong audience             -> 401
~~~

This creates **route-dependent failures**; worse, some teams might patch around it by adding a `defaultSecret` or trying all old/new keys when lookup fails, opening a broken authentication path. The proper rollout is **staging and propagation first, activation second**.

### 2.2. Activation Is Not Auto-Enrollment

The server must not create or activate a key merely because a client sends:

~~~http
X-Client-Id: partner-42
X-Key-Id: key-2026-12
~~~

These are merely **untrusted lookup hints**. An independent admin API or lifecycle controller must use **authenticated workload identity and administrative permissions** to create or activate keys. External HTTP requests must **never** self-select `state=ACTIVE`, secret, algorithm, environment, or audience.

## 3. State Machine and Lifecycle Monotonicity

A clear model:

~~~mermaid
stateDiagram-v2
    [*] --> GENERATED: CSPRNG / generate key material
    GENERATED --> STAGED: Provision + metadata + policy
    STAGED --> ACTIVE: Authorized activation + readiness + valid time
    ACTIVE --> RETIRING: Begin migrating client to new key
    RETIRING --> REVOKED: Emergency revocation
    ACTIVE --> REVOKED: Emergency revocation
    STAGED --> REVOKED: Cancel before activation
    RETIRING --> EXPIRED: now >= expiresAt
    ACTIVE --> EXPIRED: now >= expiresAt
    STAGED --> EXPIRED: now >= expiresAt
    REVOKED --> [*]: Retain audit/metadata per retention
    EXPIRED --> [*]: Retain audit/metadata per retention
~~~

This is a **business state diagram**, not a mandate to write an `EXPIRED` record at the exact millisecond of expiration. The verifier must **evaluate time conditions on every request**, rather than waiting on a background job to mark records expired.

### 3.1. Conditions Permitting Verification

~~~text
keyCanVerify(key, verificationContext) =
    key.state IN {ACTIVE, RETIRING}
    AND key.environment == server.environment
    AND key.audience == server.audience
    AND key.clientId == claimedClientId
    AND key.keyId == claimedKeyId
    AND key.algorithm == HmacSHA256
    AND key.activeFrom <= serverVerificationTime
    AND serverVerificationTime < key.expiresAt
    AND key.revoked == false
    AND key.allowedOperation/route matches
~~~

In this lesson's contract, `RETIRING` is still allowed to **verify requests already signed by the client with the old key** during overlap. This does **not** recommend that the signer keep generating new requests with the old key.

### 3.2. Never Resurrect a Revoked Credential

An admin must not call `activate` to transition:

~~~text
REVOKED -> ACTIVE
EXPIRED -> ACTIVE
~~~

without a controlled re-issuance/key-replacement workflow. Reusing the `keyId` of a revoked secret complicates auditing, caching, and incident response. The safe approach is creating a **new key version with a new ID**, preserving the old key's history.

### 3.3. Atomic State Transitions

Suppose two deployment controllers try to activate the key concurrently:

~~~text
Controller A: reads state STAGED, version=7
Controller B: reads state STAGED, version=7
Controller A: CAS(STAGED, version=7 -> ACTIVE, version=8) -> SUCCESS
Controller B: CAS(STAGED, version=7 -> ACTIVE, version=8) -> ALREADY_ACTIVE
~~~

A conditional write / database transaction / CAS must decide **a single state transition**; repeated calls are **idempotent**. If controller B attempts to activate a different key when the record version has changed or been revoked, it must receive **`CONFLICT`/`REJECT`** and never overwrite newer data.

**Note:** atomicity in the **registry control plane** does not automatically make all verifiers across regions see the `ACTIVE` state simultaneously. That is a separate **data-plane consistency** problem requiring an activation contract and corresponding readiness/routing.

## 4. Metadata, Scope Constraints, and Cryptographic Policy

An illustrative record:

~~~yaml
# PSEUDOCODE — system-managed metadata, not an actual deployment file.
credentialVersion: 1
environment: prod
audience: payments-api
clientId: partner-42
keyId: key-2026-12
secretRef: kms://internal/prod/payments-api/partner-42/key-2026-12
algorithm: HmacSHA256
state: STAGED
activeFrom: "2026-11-28T02:01:00Z"
expiresAt: "2027-01-01T00:00:00Z"
allowedOperations:
  - "POST:/v1/payments"
signerProvisioned: true
requiredVerifierIds:
  - "gateway-a"
  - "gateway-b"
readyVerifierIds: []
~~~

`secretRef` in the example is an **internal reference** only, not a header allowing the client to dictate a KMS path. The `state` and readiness fields belong to the **protected control plane**, not values a user can request over HTTP.

| Field | Locked at stage/activate | Failure if omitted |
| --- | --- | --- |
| Environment `prod` | Key cannot be used in dev/staging. | Compromise in one environment can affect another. |
| Audience `payments-api` | Prevents cross-service use. | Another API misuses the secret or policy. |
| Client ID | Binds the key to a specific principal. | Client A impersonates B using B's ID. |
| Key ID | Selects the **right** secret and version. | Fallback/mixed keys make rotation hard to control. |
| Algorithm `HmacSHA256` | Server-fixed policy, full 32-byte tag. | Downgrade/algorithm confusion. |
| Allowed operation | Key usable only for granted routes/methods. | Secret abused against other sensitive APIs. |
| `activeFrom` / `expiresAt` | Standard UTC `Instant` and inclusive/exclusive rules. | Accepting requests before or after validity. |
| State + revision | CAS transitions; prevents races. | Reactivating revoked keys / overlapping updates. |
| Signer provisioned | Client is ready to use the key safely. | Key becomes active while client cannot sign. |
| Verifier readiness | Required trusted ingress nodes have key/policy. | Random routing causes 401s, prompting ops to enable fallback. |

**Secret entropy:** for HMAC-SHA256, generate secrets via a CSPRNG, such as 32 random bytes. Never use key IDs, public UUIDs, guessable passphrases, or timestamps as secrets. Only workloads needing `SIGN`/`VERIFY` should access the key/capability, per access policy.

## 5. Two-Phase Activation Workflow: Prepare and Commit

### 5.1. Phase A — Prepare (`STAGED`)

1. The controller holds a valid workload identity (IAM/OIDC/mTLS/SSO+MFA depending on context), **not** an HTTP client self-declaring `X-Client-Id`.
2. Read/reconcile metadata against the approved key issuance request, checking client limits, audience, environment, route, and HMAC algorithm.
3. Generate/register the secret in the secret manager or KMS/HSM with least-privilege policy; the client receives the secret over an authenticated/encrypted provisioning channel if using raw-key HMAC.
4. Create a **`STAGED`** key version record with published `activeFrom` and `expiresAt`, **without automatically enabling verification**.
5. Deploy the registry snapshot/key reference and policy to all verifiers that will receive traffic: gateways, pods, shards, or regions.
6. Each verifier **independently attests readiness** over a trusted control-plane channel: looking up the exact scoped key, algorithm/route/policy, secret manager connectivity, time-sync, and nonce store readiness. Never rely on a self-reported `ready=true` HTTP call.
7. Verify the client signer is provisioned, API contract/canonical test vectors agree, and monitoring plus rollback/revocation plans are ready.

### 5.2. Phase B — Commit `ACTIVE`

The controller activates via a versioned **conditional operation**:

~~~text
activate(locator, expectedVersion, actor, now):
    authenticate and authorize actor for ACTIVATE on locator
    load key record at expectedVersion
    require current state == STAGED
    require signerProvisioned
    require all REQUIRED live verifier readiness attested
    require algorithm/audience/route/expiry/clock policy valid
    require now >= activeFrom and now < expiresAt
    COMMIT state = ACTIVE, version = expectedVersion+1 atomically
    audit transition and publish config/version update
~~~

Repeated calls on an already `ACTIVE` record should return **`ALREADY_ACTIVE`** without resetting `activeFrom` or changing the secret. If the state is `REVOKED`, `EXPIRED`, or the revision does not match expectations, return an appropriate error — **never** auto-"fix" it based on client requests.

### 5.3. Post-Commit: Data-Plane Verification

- Send a **canary signed request** to verifiers in the traffic set, checking HMAC/freshness/nonce/authorization and HTTP responses.
- Monitor unknown key IDs, key-not-active errors, signature mismatches, clock skew, KMS latency, nonce claim failures, and request rates per gateway/region.
- Do not broadly announce the active key to clients until all receiving routes are ready per SLA.
- If a gateway is found unready, take it out of traffic **per routing policy** or temporarily **pause client cutover**; never disable authentication.

### 5.4. Readiness Does Not Mean Strong Consistency

Receiving ACKs from `gateway-a` and `gateway-b` at `T0` does not guarantee a newly spun-up pod won't load stale config or that a region won't disconnect during commit. A real system must track **which replicas are actively serving**, the minimum acceptable registry version, control/data plane health, and fail-safe routing.

If the specification demands **globally uniform** activation, use an authoritative strongly consistent key-state check or an appropriate deployment/routing barrier; relying solely on eventual caches with long TTLs while claiming "instant synchronization" is inaccurate.

## 6. Activation Time and Signed Timestamps

A credential has two distinct time axes:

~~~text
Credential lifecycle:
    activeFrom <= serverVerificationInstant < expiresAt

Signed request freshness:
    serverNow - P <= signedTimestamp <= serverNow + F
~~~

Example:

~~~text
activeFrom     = 2026-11-28T02:01:00Z
expiresAt      = 2027-01-01T00:00:00Z
serverNow      = 2026-11-28T02:00:00Z
signedTs       = 2026-11-28T02:00:00Z
HMAC           = VALID

Result         = REJECT (key not yet active even though timestamp is fresh)
~~~

**Never use a client-chosen `signedTimestamp` to decide whether the key is active.** A request carrying a future timestamp of `02:10` does not make the key valid before `activeFrom` when the server is at `02:00`. Conversely, a server at `02:20` must not accept a revoked key simply because the request carries a `01:00` timestamp from before the revocation.

### 6.1. Should Signed Timestamps Also Be Required After `activeFrom`?

In addition to checking state at **server verification time**, a contract may add:

~~~text
signedTimestamp >= activeFrom.epochSecond
~~~

to **reject requests signed with a timestamp prior to activation**, even if delivered after the key became active and freshness passes. This lab **chooses to add this check** to make the activation boundary explicit. If a system involves offline signing or special clock skew, this policy must be designed deliberately rather than silently omitted.

**Never** use signed timestamp as a **replacement** for `serverNow >= activeFrom`: an attacker holding an unactivated secret can still sign a future timestamp within the tolerance window.

### 6.2. Clock Skew and Rollback

If `gateway-a` is 45 seconds fast and `gateway-b` is 45 seconds slow, they may disagree on `activeFrom` near the boundary. You need NTP/clock monitoring, drift thresholds, and a staged rollout plan; waiting a **buffer** before announcing cutover helps reduce discrepancy. When clock drift exceeds the trust threshold, **fail closed / drain the gateway from traffic** per policy instead of infinitely widening the freshness window.

Time calculations must use `Instant` or overflow-checked epoch seconds. Never use local timezones or `System.nanoTime()` in place of epoch seconds.

### 6.3. Inclusive/Exclusive Boundaries

| Condition | Boundary | Outcome |
| --- | --- | --- |
| `now == activeFrom` | Start boundary **inclusive** | Key can be verified if `ACTIVE`. |
| `now < activeFrom` | Not yet valid | Deny. |
| `now == expiresAt` | End boundary **exclusive** | Deny. |
| `now > expiresAt` | Already expired | Deny. |
| `ts == now-300` | Past freshness bound **inclusive** | May pass if key is also active. |
| `ts == now+60` | Future freshness bound **inclusive** | May pass if key is also active. |
| `ts < activeFrom` in lesson contract | Timestamp signed before activation | Deny even if server is already active. |

## 7. HMAC Signing Contract During State Transitions

An illustrative request:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-12
X-Timestamp: 1795831260
X-Nonce: 00112233445566778899aabbccddeeff
X-Content-SHA256: <64-lowercase-hex-body-digest>
X-Signature: <base64-full-hmac-sha256-tag>

{"orderId":"ord-123","amount":50000}
~~~

`<...>` are placeholders; an actual `X-Signature` is padded Base64 of **32-byte HMAC-SHA256**, consisting of 44 characters. Canonical request **HMAC-CREDENTIAL-ACTIVATION-V1**:

~~~text
HMAC-CREDENTIAL-ACTIVATION-V1
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-key-id:key-2026-12
x-timestamp:1795831260
x-nonce:00112233445566778899aabbccddeeff
content-type:application/json
x-content-sha256:<sha256-body-hex>
~~~

Lines are joined by **LF (0x0A)**, UTF-8, with **no trailing LF**. Every client/verifier must use the exact same byte representation:

- Method `POST`, **raw URI/query**, and exact HTTP body bytes received at the trusted ingress.
- Audience is chosen by **server policy**, not taken from a self-declared client header.
- Client ID and key ID must be **signed fields**; key ID must not serve as an uncontrolled algorithm or secret selector.
- Timestamp and nonce are signed in the same transcript; the nonce needs CSPRNG entropy and must not repeat across new requests.
- `Content-Type` and the SHA-256 of the received raw body bytes are signed; never arbitrarily re-serialize JSON after verification.
- The signature field is **not** inside the canonical message itself (no self-reference).

### 7.1. Sender Knows the Secret While Credential Is `STAGED`

A client provisioned with a new secret during the provisioning phase may attempt to sign a request **before activation**. The verifier can still compute a mathematically valid HMAC, yet it must **deny based on state**. That is a security goal, not an algorithm bug.

### 7.2. Key Rotation Overlap

During cutover, old key `key-2026-11` may be `ACTIVE`/`RETIRING` and new key `key-2026-12` `ACTIVE`. The verifier selects the **exact key ID the request signed with**; never try both secrets sequentially to rescue a request using an inactive ID. The nonce store should namespace by **(audience, authenticated clientId, nonce)**, rather than splitting by key ID, preventing nonce replay across rotation.

## 8. Activation Authority, Secret Policy, and KMS Operations

**Activation is an administrative operation** that can enable side effects with a new secret. Separate permissions:

| Role | Responsibility | Must Not Assume |
| --- | --- | --- |
| `credential-provisioner` | Generates/provisions key material, registers `STAGED`. | Cannot activate in production without approval. |
| `credential-activator` | Verifies readiness/policy and commits `ACTIVE`. | Does not need raw secret export access. |
| `client-signer` | Uses provisioned valid key to sign requests. | Cannot alter server-side activation state. |
| `hmac-verifier` | Selects the right active key to verify. | Cannot accept arbitrary keys or skip readiness. |
| `rotation-controller` | Rotates keys and retires/revokes per policy. | Cannot reopen revoked keys via default fallback. |
| `security-responder` | Emergency revocation, investigation, and audit. | Cannot turn emergency privileges into permanent wildcard credentials. |

### 8.1. Secrets Must Not Leak During Activation

The activation API accepts **key locator + expected version + policy context**; **never** send raw shared secrets again in the URL/headers/logs of admin requests. If secrets must be delivered to a client, use a **separate authenticated/encrypted channel**. The key manager verifies principal and scope, never accepting HTTP `kid` as an arbitrary file/KMS path.

If a key resides in a **non-exportable** KMS/HSM, the verifier can call `VerifyMac` instead of loading the raw key. If a verifier already holds the raw HMAC secret, it is **cryptographically capable of generating MACs** even if IAM labels the operation `VERIFY`; keep this limitation in mind when designing separation of duties.

### 8.2. Lookup Errors Must Be Categorized

~~~text
NOT_FOUND      -> unknown key ID; reject authentication
FOUND_STAGED   -> known key but not active; reject
FOUND_ACTIVE   -> check validity/scope; HMAC verify
FOUND_REVOKED  -> reject, never fallback
ACCESS_DENIED  -> verifier workload lacks permission for key; fail closed
UNAVAILABLE    -> KMS/registry outage; fail closed, operational error
~~~

Never convert `UNAVAILABLE` into "unknown" and fall back to a default key. If proxies/backends cache keys or policies, they must enforce **TTLs/invalidations meeting the revocation SLA**; a replica retaining `ACTIVE` after control-plane revocation is a risk that must be tested.

## 9. Java 17: Managing STAGED → ACTIVE and Verifying HMAC by Key State

The **`CredentialActivationExample.java`** program illustrates:

- A controller with a **trusted principal** permitted to activate; the client signer cannot self-activate.
- The registry stages the key record and receives readiness attestations from two verifiers plus confirmation that the signer was provisioned.
- `activate` uses `ConcurrentHashMap.computeIfPresent` to check and transition **STAGED → ACTIVE** atomically within **one JVM**, with versioning and idempotent results.
- The verifier accepts requests only if `state` and `activeFrom`/`expiresAt` satisfy the **server clock**; checks canonical HMAC, timestamp, nonce, and key ID.
- Tests two concurrent controllers, pre-activation, future activation, wrong scope, replay, rotation, revoked/expired keys, invalid signatures, and store outages.

**Limitations:** This is a **single-JVM unit-test model**, **without** a shared persistent registry, distributed CAS, KMS, NTP monitoring, or durable nonce store. `readyReplicas` merely simulates assertions from a trusted control plane and is not strong cluster proof. Do not use directly as a production gateway.

### 9.1. Full Source Code

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CredentialActivationExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String ENV = "prod";
    private static final String AUD = "payments-api";
    private static final String CLIENT = "partner-42";
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/payments?currency=VND";
    private static final String TYPE = "application/json";
    private static final String OLD = "key-2026-11";
    private static final String NEW = "key-2026-12";
    private static final String ADMIN =
        "workload:credential-activator-prod";
    private static final Set<String> REQUIRED =
        Set.of("gateway-a", "gateway-b");
    private static final long PAST = 300L;
    private static final long FUTURE = 60L;
    private static final long MARGIN = 10L;

    enum State { STAGED, ACTIVE, RETIRING, REVOKED }
    enum ActivationResult {
        ACTIVATED, ALREADY_ACTIVE, NOT_READY, NOT_YET_TIME,
        EXPIRED, REVOCATION_BLOCKED, VERSION_CONFLICT,
        NOT_FOUND, ACCESS_DENIED, STORE_UNAVAILABLE
    }
    enum VerifyResult {
        ACCEPTED, MALFORMED, OUTSIDE_TIME_WINDOW, UNKNOWN_KEY,
        INACTIVE_KEY, BAD_SIGNATURE, REPLAY, STORE_UNAVAILABLE
    }

    record Locator(String env, String audience,
                   String clientId, String keyId) {}
    record Credential(
        Locator locator, byte[] secret, State state,
        Instant activeFrom, Instant expiresAt,
        boolean signerReady, Set<String> readyReplicas, long version
    ) {}
    record Request(
        String method, String target, String clientId,
        String keyId, String timestamp, String nonce,
        String contentType, String bodyHash,
        String signature, byte[] body
    ) {}

    // IAM simulation only: principal must be a platform-authenticated identity.
    static boolean authorizedActivator(String actor) {
        return ADMIN.equals(actor);
    }

    // Guarantees atomicity only within a single JVM.
    static final class Registry {
        private final ConcurrentHashMap<Locator, Credential> map =
            new ConcurrentHashMap<>();
        private volatile boolean available = true;

        void setAvailable(boolean value) {
            available = value;
        }

        void stage(Locator loc, byte[] secret,
                Instant from, Instant until) {
            if (!ENV.equals(loc.env()) || !AUD.equals(loc.audience())
                || !CLIENT.equals(loc.clientId())
                || !validId(loc.keyId()) || secret == null
                || secret.length < 32 || from == null || until == null
                || !from.isBefore(until)) {
                throw new IllegalArgumentException("Invalid staged key");
            }
            Credential staged = new Credential(
                loc, secret.clone(), State.STAGED, from, until,
                false, Set.of(), 1L);
            if (map.putIfAbsent(loc, staged) != null) {
                throw new IllegalStateException(
                    "Key ID already registered; never reuse");
            }
        }

        // Trusted provisioning controller; caller from control plane.
        void signerProvisioned(Locator loc) {
            map.computeIfPresent(loc, (key, old) ->
                old.state() == State.STAGED
                    ? new Credential(old.locator(), old.secret(),
                        old.state(), old.activeFrom(), old.expiresAt(),
                        true, old.readyReplicas(), old.version())
                    : old);
        }

        void verifierReady(Locator loc, String replica) {
            if (!REQUIRED.contains(replica)) {
                throw new IllegalArgumentException(
                    "Unexpected replica readiness");
            }
            map.computeIfPresent(loc, (key, old) -> {
                if (old.state() != State.STAGED) {
                    return old;
                }
                Set<String> updated = new HashSet<>(
                    old.readyReplicas());
                updated.add(replica);
                return new Credential(
                    old.locator(), old.secret(), old.state(),
                    old.activeFrom(), old.expiresAt(),
                    old.signerReady(), Set.copyOf(updated), old.version());
            });
        }

        ActivationResult activate(String actor, Locator loc,
                long expectedVersion, Instant now) {
            if (!authorizedActivator(actor)) {
                return ActivationResult.ACCESS_DENIED;
            }
            if (!available) {
                return ActivationResult.STORE_UNAVAILABLE;
            }
            AtomicReference<ActivationResult> decision =
                new AtomicReference<>(ActivationResult.NOT_FOUND);
            map.computeIfPresent(loc, (key, old) -> {
                if (old.state() == State.ACTIVE) {
                    decision.set(ActivationResult.ALREADY_ACTIVE);
                    return old;
                }
                if (old.state() == State.REVOKED ||
                    old.state() == State.RETIRING) {
                    decision.set(ActivationResult.REVOCATION_BLOCKED);
                    return old;
                }
                if (old.version() != expectedVersion) {
                    decision.set(ActivationResult.VERSION_CONFLICT);
                    return old;
                }
                if (!old.signerReady() ||
                    !old.readyReplicas().containsAll(REQUIRED)) {
                    decision.set(ActivationResult.NOT_READY);
                    return old;
                }
                if (now.isBefore(old.activeFrom())) {
                    decision.set(ActivationResult.NOT_YET_TIME);
                    return old;
                }
                if (!now.isBefore(old.expiresAt())) {
                    decision.set(ActivationResult.EXPIRED);
                    return old;
                }
                decision.set(ActivationResult.ACTIVATED);
                return new Credential(old.locator(), old.secret(),
                    State.ACTIVE, old.activeFrom(), old.expiresAt(),
                    old.signerReady(), old.readyReplicas(),
                    old.version() + 1);
            });
            return decision.get();
        }

        // Controller owns revoke; demo does not implement separate IAM.
        void revoke(Locator loc) {
            map.computeIfPresent(loc, (key, old) ->
                new Credential(old.locator(), old.secret(),
                    State.REVOKED, old.activeFrom(), old.expiresAt(),
                    old.signerReady(), old.readyReplicas(),
                    old.version() + 1));
        }

        void retire(Locator loc) {
            map.computeIfPresent(loc, (key, old) ->
                old.state() == State.ACTIVE
                    ? new Credential(old.locator(), old.secret(),
                        State.RETIRING, old.activeFrom(), old.expiresAt(),
                        old.signerReady(), old.readyReplicas(),
                        old.version() + 1)
                    : old);
        }

        Credential lookup(Locator loc) {
            if (!available) {
                throw new IllegalStateException("Registry unavailable");
            }
            return map.get(loc);
        }
    }

    // Test-only local store. Production: distributed atomic claim + TTL.
    static final class Nonces {
        private final ConcurrentHashMap<String, Long> expiries =
            new ConcurrentHashMap<>();
        boolean claim(String audience, String clientId, String nonce,
                long now, long expiresAt) {
            if (expiresAt <= now) {
                return false;
            }
            String scope =
                audience.length() + ":" + audience +
                clientId.length() + ":" + clientId +
                nonce.length() + ":" + nonce;
            AtomicBoolean created = new AtomicBoolean(false);
            expiries.compute(scope, (key, old) -> {
                if (old != null && old > now) {
                    return old;
                }
                created.set(true);
                return expiresAt;
            });
            return created.get();
        }
    }

    static boolean validId(String value) {
        return value != null &&
            value.matches("[a-z0-9][a-z0-9-]{0,39}");
    }

    static byte[] secret() {
        byte[] bytes = new byte[32];
        RNG.nextBytes(bytes);
        return bytes;
    }

    static String nonce() {
        byte[] bytes = new byte[16];
        RNG.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes);
    }

    static String sha256Hex(byte[] bytes)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    static byte[] mac(byte[] key, String message)
            throws GeneralSecurityException {
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(key, "HmacSHA256"));
        return hmac.doFinal(
            message.getBytes(StandardCharsets.UTF_8));
    }

    static Long parseTs(String text) {
        if (text == null || !text.matches("[1-9][0-9]{0,18}")) {
            return null;
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException bad) {
            return null;
        }
    }

    static boolean fresh(long ts, long now) {
        try {
            return ts >= Math.subtractExact(now, PAST)
                && ts <= Math.addExact(now, FUTURE);
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    static String canonical(Request r, String bodyHash) {
        if (r == null || !METHOD.equals(r.method())
            || !TARGET.equals(r.target())
            || !TYPE.equals(r.contentType())
            || !CLIENT.equals(r.clientId())
            || !validId(r.keyId())
            || parseTs(r.timestamp()) == null
            || r.nonce() == null
            || !r.nonce().matches("[0-9a-f]{32}")
            || bodyHash == null
            || !bodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid canonical");
        }
        return String.join("\n",
            "HMAC-CREDENTIAL-ACTIVATION-V1",
            r.method(), r.target(),
            "audience:" + AUD,
            "x-client-id:" + r.clientId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestamp(),
            "x-nonce:" + r.nonce(),
            "content-type:" + r.contentType(),
            "x-content-sha256:" + bodyHash);
    }

    static byte[] decodeTag(String encoded) {
        if (encoded == null ||
            !encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] bytes = Base64.getDecoder().decode(encoded);
            if (bytes.length != 32 ||
                !Base64.getEncoder().encodeToString(bytes)
                    .equals(encoded)) {
                return null;
            }
            return bytes;
        } catch (IllegalArgumentException bad) {
            return null;
        }
    }

    // Demo client holds a provisioned secret and signs only when instructed.
    // Client may try to sign before activation; server MUST still reject.
    static Request sign(byte[] key, String kid, Clock clock,
            String nonce, byte[] body)
            throws GeneralSecurityException {
        String ts = Long.toString(clock.instant().getEpochSecond());
        String hash = sha256Hex(body);
        Request unsigned = new Request(
            METHOD, TARGET, CLIENT, kid, ts, nonce,
            TYPE, hash, "", body.clone());
        String tag = Base64.getEncoder().encodeToString(
            mac(key, canonical(unsigned, hash)));
        return new Request(
            METHOD, TARGET, CLIENT, kid, ts, nonce,
            TYPE, hash, tag, body.clone());
    }

    static VerifyResult verify(Request r, Registry registry,
            Clock serverClock, Nonces nonces)
            throws GeneralSecurityException {
        if (r == null || r.body() == null ||
            r.body().length > 65536 || !CLIENT.equals(r.clientId()) ||
            !validId(r.keyId())) {
            return VerifyResult.MALFORMED;
        }
        Long ts = parseTs(r.timestamp());
        byte[] supplied = decodeTag(r.signature());
        if (ts == null || supplied == null) {
            return VerifyResult.MALFORMED;
        }
        Instant nowInstant = serverClock.instant();
        long now = nowInstant.getEpochSecond();
        if (!fresh(ts, now)) {
            return VerifyResult.OUTSIDE_TIME_WINDOW;
        }

        final String message;
        try {
            String actualBodyHash = sha256Hex(r.body());
            if (!actualBodyHash.equals(r.bodyHash())) {
                return VerifyResult.BAD_SIGNATURE;
            }
            message = canonical(r, actualBodyHash);
        } catch (IllegalArgumentException bad) {
            return VerifyResult.MALFORMED;
        }
        Locator loc = new Locator(ENV, AUD, r.clientId(), r.keyId());
        final Credential key;
        try {
            key = registry.lookup(loc);
        } catch (IllegalStateException outage) {
            return VerifyResult.STORE_UNAVAILABLE;
        }
        if (key == null) {
            return VerifyResult.UNKNOWN_KEY;
        }
        if (!(key.state() == State.ACTIVE
                || key.state() == State.RETIRING)
            || nowInstant.isBefore(key.activeFrom())
            || !nowInstant.isBefore(key.expiresAt())
            || Instant.ofEpochSecond(ts).isBefore(key.activeFrom())
            || !loc.equals(key.locator())) {
            return VerifyResult.INACTIVE_KEY;
        }
        byte[] expected = mac(key.secret(), message);
        if (expected.length != 32 ||
            !MessageDigest.isEqual(expected, supplied)) {
            return VerifyResult.BAD_SIGNATURE;
        }
        final long nonceExpiry;
        try {
            nonceExpiry = Math.addExact(ts,
                Math.addExact(PAST, MARGIN));
        } catch (ArithmeticException overflow) {
            return VerifyResult.OUTSIDE_TIME_WINDOW;
        }
        return nonces.claim(AUD, r.clientId(), r.nonce(),
                now, nonceExpiry)
            ? VerifyResult.ACCEPTED : VerifyResult.REPLAY;
    }

    static Request tamperBody(Request r, byte[] changed) {
        return new Request(r.method(), r.target(), r.clientId(),
            r.keyId(), r.timestamp(), r.nonce(), r.contentType(),
            r.bodyHash(), r.signature(), changed);
    }

    static Request tamperClient(Request r, String client) {
        return new Request(r.method(), r.target(), client,
            r.keyId(), r.timestamp(), r.nonce(), r.contentType(),
            r.bodyHash(), r.signature(), r.body());
    }

    static void check(boolean predicate, String description) {
        if (!predicate) {
            throw new AssertionError(description);
        }
    }

    static void knownAnswerRfc4231() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        String actual = HexFormat.of().formatHex(mac(key, "Hi There"));
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        check(actual.equals(expected),
            "RFC 4231 HMAC-SHA256 known-answer");
    }

    public static void main(String[] args) throws Exception {
        knownAnswerRfc4231();
        Clock base = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC);
        Instant t0 = base.instant();
        byte[] oldSecret = secret();
        byte[] newSecret = secret();
        byte[] body =
            "{\"orderId\":\"ord-123\",\"amount\":50000}"
                .getBytes(StandardCharsets.UTF_8);
        Locator oldLoc = new Locator(ENV, AUD, CLIENT, OLD);
        Locator newLoc = new Locator(ENV, AUD, CLIENT, NEW);
        Registry registry = new Registry();

        registry.stage(oldLoc, oldSecret, t0.minusSeconds(1800),
            t0.plusSeconds(86400));
        // Even if the old key was provisioned, STAGED still rejects a valid tag.
        Request stagedOld = sign(oldSecret, OLD, base, nonce(), body);
        check(verify(stagedOld, registry, base, new Nonces())
                == VerifyResult.INACTIVE_KEY,
            "STAGED must not accept valid HMAC");

        // Unauthorized actor cannot activate.
        check(registry.activate("workload:external-client", oldLoc,
                1, t0) == ActivationResult.ACCESS_DENIED,
            "Client cannot self-activate credential");
        check(registry.activate(ADMIN, oldLoc, 1, t0)
                == ActivationResult.NOT_READY,
            "Activation must require readiness");
        registry.signerProvisioned(oldLoc);
        registry.verifierReady(oldLoc, "gateway-a");
        check(registry.activate(ADMIN, oldLoc, 1, t0)
                == ActivationResult.NOT_READY,
            "Every required verifier must be ready");
        registry.verifierReady(oldLoc, "gateway-b");
        check(registry.activate(ADMIN, oldLoc, 2, t0)
                == ActivationResult.VERSION_CONFLICT,
            "Stale CAS version must not overwrite metadata");
        check(registry.activate(ADMIN, oldLoc, 1, t0)
                == ActivationResult.ACTIVATED,
            "Readiness + valid time must activate key");
        check(registry.activate(ADMIN, oldLoc, 1, t0)
                == ActivationResult.ALREADY_ACTIVE,
            "Repeated activation must be idempotent");
        check(verify(stagedOld, registry, base, new Nonces())
                == VerifyResult.ACCEPTED,
            "Same valid HMAC may pass after activation");

        HttpRequest http = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + TARGET))
            .header("Content-Type", stagedOld.contentType())
            .header("X-Client-Id", stagedOld.clientId())
            .header("X-Key-Id", stagedOld.keyId())
            .header("X-Timestamp", stagedOld.timestamp())
            .header("X-Nonce", stagedOld.nonce())
            .header("X-Content-SHA256", stagedOld.bodyHash())
            .header("X-Signature", stagedOld.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(stagedOld.body()))
            .build(); // Does not send a network request.
        check(METHOD.equals(http.method()), "HTTP method");

        // Replay: active key does not mean nonce can be reused.
        Nonces shared = new Nonces();
        check(verify(stagedOld, registry, base, shared)
                == VerifyResult.ACCEPTED, "First nonce claim");
        check(verify(stagedOld, registry, base, shared)
                == VerifyResult.REPLAY, "Duplicate nonce rejected");

        // Body tampering must not pre-claim the nonce.
        Nonces tamperGuard = new Nonces();
        byte[] changedBody = stagedOld.body().clone();
        changedBody[0] ^= 1;
        check(verify(tamperBody(stagedOld, changedBody), registry,
                base, tamperGuard) == VerifyResult.BAD_SIGNATURE,
            "Tampered body must fail");
        check(verify(stagedOld, registry, base, tamperGuard)
                == VerifyResult.ACCEPTED,
            "Invalid HMAC cannot burn genuine nonce");
        check(verify(tamperClient(stagedOld, "partner-77"), registry,
                base, new Nonces()) == VerifyResult.MALFORMED,
            "Wrong identity must not borrow another client's key");

        // New key: client provisioned but still STAGED, not yet activeFrom.
        registry.stage(newLoc, newSecret, t0.plusSeconds(60),
            t0.plusSeconds(86400 * 7L));
        registry.signerProvisioned(newLoc);
        registry.verifierReady(newLoc, "gateway-a");
        registry.verifierReady(newLoc, "gateway-b");
        check(registry.activate(ADMIN, newLoc, 1, t0)
                == ActivationResult.NOT_YET_TIME,
            "Cannot activate before activeFrom");
        Request earlyNew = sign(newSecret, NEW, base, nonce(), body);
        check(verify(earlyNew, registry, base, new Nonces())
                == VerifyResult.INACTIVE_KEY,
            "Valid HMAC from future key cannot activate itself");
        Clock atActivation = Clock.offset(base,
            Duration.ofSeconds(60));
        check(registry.activate(ADMIN, newLoc, 1,
                atActivation.instant()) == ActivationResult.ACTIVATED,
            "New key activation at inclusive activeFrom");
        check(verify(earlyNew, registry, atActivation, new Nonces())
                == VerifyResult.INACTIVE_KEY,
            "Signed timestamp before activeFrom rejected by contract");
        Request activeNew = sign(newSecret, NEW, atActivation,
            nonce(), body);
        check(verify(activeNew, registry, atActivation, new Nonces())
                == VerifyResult.ACCEPTED,
            "New key active; full MAC and fresh nonce pass");

        // Old key can be RETIRING during overlap and still verify.
        registry.retire(oldLoc);
        Request overlapOld = sign(oldSecret, OLD, atActivation,
            nonce(), body);
        check(verify(overlapOld, registry, atActivation, new Nonces())
                == VerifyResult.ACCEPTED,
            "Retiring old key may verify during overlap");
        registry.revoke(oldLoc);
        check(verify(overlapOld, registry, atActivation, new Nonces())
                == VerifyResult.INACTIVE_KEY,
            "Revocation must override valid signature");
        check(registry.activate(ADMIN, oldLoc, 3,
                atActivation.instant())
                == ActivationResult.REVOCATION_BLOCKED,
            "Revoked key must not be resurrected");

        // Expiration is checked on every verify, not via background job.
        Clock afterNewExpiry = Clock.fixed(
            t0.plusSeconds(86400 * 7L), ZoneOffset.UTC);
        Request expiredKeyRequest = sign(newSecret, NEW,
            afterNewExpiry, nonce(), body);
        check(verify(expiredKeyRequest, registry,
                afterNewExpiry, new Nonces())
                == VerifyResult.INACTIVE_KEY,
            "expiresAt is exclusive");

        // Key registry outage is NOT a fallback to old/default secret.
        registry.setAvailable(false);
        check(verify(activeNew, registry, atActivation,
                new Nonces()) == VerifyResult.STORE_UNAVAILABLE,
            "Registry outage must fail closed");
        registry.setAvailable(true);

        // Race: 8 activation controllers contend for a separate key.
        Locator raceLoc = new Locator(
            ENV, AUD, CLIENT, "key-2027-01");
        registry.stage(raceLoc, secret(), t0.minusSeconds(1),
            t0.plusSeconds(7200));
        registry.signerProvisioned(raceLoc);
        registry.verifierReady(raceLoc, "gateway-a");
        registry.verifierReady(raceLoc, "gateway-b");
        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch ready = new CountDownLatch(8);
        CountDownLatch go = new CountDownLatch(1);
        List<Future<ActivationResult>> outcomes = new ArrayList<>();
        try {
            for (int i = 0; i < 8; i++) {
                outcomes.add(pool.submit(
                    (Callable<ActivationResult>) () -> {
                        ready.countDown();
                        go.await();
                        return registry.activate(
                            ADMIN, raceLoc, 1, t0);
                    }));
            }
            ready.await();
            go.countDown();
            int activated = 0;
            int alreadyActive = 0;
            for (Future<ActivationResult> outcome : outcomes) {
                switch (outcome.get()) {
                    case ACTIVATED -> activated++;
                    case ALREADY_ACTIVE -> alreadyActive++;
                    default -> throw new AssertionError(
                        "Unexpected concurrent activation outcome");
                }
            }
            check(activated == 1 && alreadyActive == 7,
                "Atomic CAS must commit one activation");
        } finally {
            go.countDown();
            pool.shutdownNow();
        }
        System.out.println(
            "PASS: STAGED/ACTIVE, readiness, CAS, HMAC, replay, rotation");
    }
}
~~~

### 9.2. Key Takeaways from the Code

**First**, the client may already know the raw secret while the new key is still `STAGED`:

~~~java
Request earlyNew = sign(newSecret, NEW, base, nonce(), body);
check(verify(earlyNew, registry, base, new Nonces())
        == VerifyResult.INACTIVE_KEY,
    "Valid HMAC from future key cannot activate itself");
~~~

This demonstrates that **lifecycle policy cannot be bypassed** merely because the HMAC is valid. Checking `state`, `activeFrom`, and `expiresAt` is an **independent** condition of authentication.

**Next**, `activate` decides state and revision **inside `ConcurrentHashMap.computeIfPresent`**. When eight controllers call concurrently, only **one** transitions `STAGED→ACTIVE`; the remaining calls receive `ALREADY_ACTIVE`. A local map does not replace a real DB transaction/CAS across replicas.

**Finally**, `verify` retrieves the key by `Locator(env,audience,clientId,keyId)`, never trying other secrets if the key is not found; the nonce is claimed **only after the MAC matches**. Revoked keys are rejected before the request can trigger business effects.

### 9.3. Production Limitations and Extensions

- `Registry` runs in a single JVM without a persistent store, quorum, leader election, or shared consistency; production needs atomic conditionals in an appropriate DB/etcd/conditional key-value store.
- `verifierReady` and `signerProvisioned` are simulated calls; real APIs must **authenticate the controller/replica** and verify readiness based on actual version/policy.
- `Credential.secret` in the demo is a `byte[]`; this is sensitive data and Java records do not auto-zeroize. Production should consider KMS/HSM `VerifyMac`, secret leases, no logging, and restricted heap dumps.
- The program makes no HTTP network calls. Integration tests with proxies, HTTP/1.1/2, KMS, registry, and nonce store in an appropriate environment are required.
- `Nonces` is atomic only within one process; it lacks background eviction and durability. Production uses a shared atomic claim-if-absent store with retention matching the freshness window.
- In production, `revoke`/`retire` permissions require their own policy; the demo methods are intentionally not exposed as real admin APIs.
- The code fixes scope to a single client/route to illustrate policy. Multi-tenant production must validate signed method, raw target/query, headers/body, and actual scopes.

## 10. When Activation Fails: Fail Closed, Rollback, or Revoke?

### 10.1. Activated, Yet Gateway B Still Does Not See `ACTIVE`

Never replace key lookup with a **fallback secret** or let requests pass "temporarily." You can **pause client cutover**, route traffic to ready gateways if safe, or fix propagation/versioning; specific actions depend on consistency SLAs.

### 10.2. KMS/Secret Manager Fails to Return the Key

If the registry returns `UNAVAILABLE`, the verifier **cannot prove authentication**. Fail closed (generic HTTP 503 if appropriate for the operation) and alert. Never use a test/default key, never trust `X-Key-Id`, and never auto-promote a `STAGED` key to `ACTIVE`.

### 10.3. Credential Activated with the Wrong Scope

For example, a key intended for `partner-42/payments-api` was provisioned with audience `admin-api`. **Stop using it**, review ACL/policy/incident scope, and issue a new version if needed; do not simply mutate the audience string on a live record while ignoring already-signed requests or verifier caches.

### 10.4. Activation Fails After the Client Has Started Signing

If the key is not compromised but a deployment bug occurred, you can **halt signer cutover** and fix readiness; the old `ACTIVE`/`RETIRING` key remains valid during overlap if policy allows. If the key **was leaked or activated without authorization**, **REVOKE** the key/version rather than downgrading its state and reusing the old secret.

### 10.5. Revocation Must Not Automatically Roll Back to `ACTIVE`

Never let a "deployment rollback" load an old snapshot and **resurrect a revoked key**. The lifecycle controller must enforce revisions and explicit deny/revoke tombstones per required consistency guarantees.

### 10.6. Ambiguous Activation Commit

The controller sends `activate`, the control plane commits, yet the network response is lost. **Do not** immediately generate a second key or reissue a secret. Read state/version from the authoritative source, use operation idempotency, and audit transitions; if the state is already `ACTIVE` with the matching record/conditions, return `ALREADY_ACTIVE`. If state is unknown due to an outage, pause cutover and reconcile rather than falsely claiming success.

## 11. Gateway/Proxy and Trust Boundaries During Activation

~~~mermaid
sequenceDiagram
    participant C as Client signer
    participant P as Untrusted proxy
    participant G as Trusted gateway
    participant R as Credential registry
    participant N as Shared nonce store
    participant B as Backend
    C->>P: HMAC signed request (client, kid, ts, nonce)
    P->>G: Forward/retry/possible rewrite
    G->>G: Strict parse, reject duplicate security headers
    G->>R: Scoped lookup(client,kid,audience)
    alt Key STAGED / REVOKED / expired
        R-->>G: Deny according to lifecycle
        G-->>C: Generic authentication failure
    else Key ACTIVE + valid clock/scope
        R-->>G: Authorized verify capability
        G->>G: Canonical HMAC + timestamp freshness
        G->>N: Atomic nonce claim after valid HMAC
        alt New nonce
            N-->>G: CREATED
            G->>B: Trusted verified identity and signed request semantics
            B->>B: Authorization + business idempotency
        else Duplicate
            N-->>G: REPLAY
            G-->>C: Reject
        end
    end
~~~

**Issues to test:**

- A proxy may alter path/query or `Content-Encoding`, causing the gateway to verify a different canonical request than the action the backend executes.
- Two `X-Key-Id` field lines (with different casing) cause two parsers to pick different keys; ingress must **reject duplicate security headers**.
- A client-injected `X-Verified: true` header cannot replace HMAC results; the gateway strips identity headers and authenticates the gateway→backend hop.
- Never allow public clients to call the backend directly bypassing gateway verification, or activate keys via an unprotected admin endpoint.
- With HTTP/2, `:method` and `:path` must map accurately to signed target/method without reordering query parameters if the contract demands raw representation.
- If key activation state is cached at the gateway, it must verify **version/policy freshness** and revocation propagation; stale `ACTIVE` entries must not persist beyond the accepted SLA.

## 12. Auditing, Observability, and Client Notifications

An activation audit event must not contain the shared secret:

~~~json
{
  "event": "credential_activated",
  "environment": "prod",
  "audience": "payments-api",
  "clientScope": "partner-42",
  "keyId": "key-2026-12",
  "oldState": "STAGED",
  "newState": "ACTIVE",
  "fromVersion": 7,
  "toVersion": 8,
  "actor": "workload:credential-activator-prod",
  "reason": "approved_rotation",
  "readyVerifiers": ["gateway-a", "gateway-b"],
  "requestId": "req-opaque-123"
}
~~~

**Never** place raw secrets, full signatures, Authorization headers, full bodies, KMS access tokens, or sensitive private key references into audit logs. Every `STAGE`, `ACTIVATE`, `RETIRE`, and `REVOKE` action needs a timestamp, authenticated actor, scope, version, and outcome. Audit logs must be protected against unauthorized tampering per policy.

### 12.1. Key Monitoring Signals

| Metric/event | Signal |
| --- | --- |
| Unknown/staged key ID requests | Client switched keys too early or enumeration attack is underway. |
| `ACTIVE` propagation lag per replica | Which gateway has not yet received the new policy. |
| Rotation key usage % | Share of traffic using old vs. new key. |
| HMAC mismatch after activation | Mis-distributed secret, canonical drift, proxy rewrite, or client bug. |
| Key access `DENY`/KMS timeout | Workload policy drift or outage. |
| Timestamp skew/outside window | NTP/drift or wrong timestamp unit. |
| Nonce conflict/retention errors | Replay, race, or nonce store failure. |
| Activation CAS conflicts / retries | Multiple controllers contending or stale metadata. |
| Revoke propagation lag | Risk of accepting revoked keys. |
| Unauthorized activate attempts | Unauthorized control-plane access attempt. |

Metric labels must have bounded cardinality; never create a label directly for every raw key ID sent by attackers. For client-facing errors, return a **generic authentication error** unless leaking key existence/`STAGED` status is warranted; assist customers via an authenticated channel to verify rollout status.

### 12.2. Publishing the Activation Window to Signers

Clients need to know **when the new key ID is permitted**, which endpoints/audiences are accepted, **the old key retirement deadline**, how to generate timestamp/nonce/signature, and how to handle 401s and retry idempotency. Communicate via an authenticated administrative channel, never via unauthenticated HTTP responses exposing secret registry metadata.

## 13. Credential Activation Test Matrix

The following tests verify the state machine and data plane. Distributed-readiness/registry failover cases require **real integration tests**; the Java example illustrates single-process logic only.

| Test case | Setup/action | Expected |
| --- | --- | --- |
| New key only `GENERATED` | Secret exists, no registry record yet | Cannot verify; reject unknown. |
| Key `STAGED`, valid MAC | Client holds secret, server not activated | **Reject** per lifecycle. |
| Unauthorized activation | Client attempts to call activate | `ACCESS_DENIED`; state remains `STAGED`. |
| Missing signer readiness | Verifiers ready, signer not provisioned | `NOT_READY`. |
| One gateway missing | Signer ready, `gateway-a` ready, `gateway-b` not | `NOT_READY`. |
| Ready and within time | Authorized controller, matching version | One `ACTIVATED`; state becomes `ACTIVE`. |
| Stale version | Activate with stale expected revision | `VERSION_CONFLICT`. |
| Repeated activate call | State already `ACTIVE` | `ALREADY_ACTIVE`, no new key generated. |
| Eight concurrent controllers | Same key, expected version | One commit, seven `ALREADY_ACTIVE` in local test. |
| Activate before `activeFrom` | Ready, but `serverNow` is early | `NOT_YET_TIME`; no bypass. |
| Verify before `activeFrom` | Valid HMAC with staged secret | Reject `INACTIVE`. |
| Verify at exact `activeFrom` | State `ACTIVE`, valid timestamp | Allowed to pass. |
| Signed timestamp before `activeFrom` | Request signed before activation, sent after | Reject per the lesson's **extra contract**. |
| Verify at exact `expiresAt` | Using active key at expiration instant | **Reject**, end exclusive. |
| Key `RETIRING` | Old key within overlap before deadline | Allowed to verify per contract. |
| Key `REVOKED` | Valid HMAC and timestamp | **Reject**, do not claim nonce. |
| Reactivate `REVOKED` key | Controller tries to reactivate old ID | `REVOCATION_BLOCKED`, no resurrection. |
| One verifier missing new key | Gateway lacks record/policy | Fail closed; remediate rollout, no fallback. |
| Registry/KMS outage | Key lookup timeout | Fail closed, no default secret. |
| HMAC body tamper | Proxy modifies body after signing | Full MAC mismatch, no nonce claim. |
| Duplicate key ID header | Two `X-Key-Id` differing in case | Reject at ingress. |
| Client wrong scope | Payments key used for admin/cross-client | Reject via scoped lookup/policy. |
| Exact request replay | Key `ACTIVE`, nonce already claimed | Nonce store rejects. |
| Replay across key rotation | Same client/nonce but new key ID | Reject within shared nonce namespace. |
| Retry with fresh nonce | Same business request but fresh timestamp/nonce | Authn may pass; **idempotency** prevents duplicate side effects. |
| Clock drift across gateways | One node before activation, another after | Detection, time-sync, and traffic policy per SLA. |
| Active key lacking tenant permission | HMAC and nonce PASS | **Authorization DENY**. |
| Activation committed, ACK lost | Controller retries same activation | Reconcile state/version; idempotent `ALREADY_ACTIVE`. |
| Rollback old snapshot after revoke | Deploy old registry image | Must not resurrect revoked credential. |

### Self-Assessment Questions

1. Why should a provisioned credential with a valid HMAC tag still not verify if its state is `STAGED`?
2. Why is it necessary to attest readiness across **every verifier that can receive traffic** before activation? Does readiness ACK guarantee newly spawned pods afterward are also ready?
3. What is the difference between a key's **`activeFrom`** and the **signed timestamp in an HTTP request**? Why shouldn't the signed timestamp serve as the activation clock?
4. Is activating a key with an atomic registry operation sufficient to guarantee all regions see `ACTIVE` simultaneously?
5. When a key is revoked, what vulnerability can deploying an old registry snapshot introduce?
6. A client re-signs a request with a new key ID using an already-claimed old nonce. Should it pass because the HMAC tag changed? Why?
7. Why might a 401 from an inactive key and a 401 from a bad HMAC need the same public error, while internal audit logs must still distinguish them?
8. How do you coordinate activation with overlap rotation and business idempotency to avoid downtime or duplicate side effects?
9. With key `activeFrom=02:01:00Z`, a request with `ts=02:00:59Z`, and server verification at `02:01:01Z`, does the lesson's additional contract allow or reject it?
10. A controller receives a timeout after an `activate` call. Why should it not immediately provision a new secret or overwrite state?

## 14. Production Deployment Checklist

- [ ] Define the state machine and rules for `GENERATED`/`PROVISIONED`/`STAGED`/`ACTIVE`/`RETIRING`/`REVOKED`/`EXPIRED`; never accept `STAGED` or `REVOKED` keys.
- [ ] Enforce IAM/workload identity for `PROVISION`, `ACTIVATE`, `ROTATE`, and `REVOKE`; HTTP clients cannot manage their own lifecycle.
- [ ] Generate high-entropy secrets via CSPRNG; issue per client/audience/env; store in KMS/secret manager, never in source or logs.
- [ ] Lock down key metadata and signing contract including **client ID, key ID, audience, environment, `HmacSHA256`, route/method, and validity window**.
- [ ] Provision keys before allowing clients to use them; distribute secret/ID over a secure channel and confirm client readiness.
- [ ] Verify all gateways/verifiers capable of receiving traffic have loaded the correct version/policy; verify nonce store, KMS, and NTP health.
- [ ] Controller activates via conditional atomic transition **STAGED → ACTIVE** with expected revision and idempotent retries; never overwrite `REVOKED`/`EXPIRED`.
- [ ] Time policy: `activeFrom <= serverNow < expiresAt`, with explicit inclusive/exclusive bounds; checked on every request, not only at activation.
- [ ] Timestamp and nonce are signed in canonical bytes; freshness checks `serverNow-P <= signedTs <= serverNow+F`, never using `signedTs` as server verification clock.
- [ ] Decide whether to enforce `signedTs >= activeFrom`, document it in the API contract, and test boundary cases.
- [ ] Sign method, raw URI/query, signed headers, and content-type/body digest; reject duplicate security headers, parser ambiguity, and proxy rewrites.
- [ ] Scoped lookup `(environment,audience,clientId,keyId)`, **never** falling back to a default secret or trying all keys on unknown, staged, or registry errors.
- [ ] Strict Base64 full 32-byte HMAC-SHA256 tag compared via `MessageDigest.isEqual`; recognize client identity only after the tag matches.
- [ ] Shared atomic nonce store across replicas, namespaced by `audience+authenticatedClient+nonce`, with TTL covering `signedTs+P+margin` or `P+F+margin`.
- [ ] Rotation includes old/new key overlap and a retire deadline, while revoked keys cannot be resurrected by config/version rollbacks.
- [ ] Control/data-plane consistency is clearly specified: readiness, version barriers, cache invalidation, and routing per SLA, without claiming instant global consistency if no mechanism provides it.
- [ ] When registry/KMS/nonce store is unavailable, **fail closed**; never auto-activate or disable authn to suppress 401 errors.
- [ ] Record `ACTIVATED`/`REVOKED` audit events with actor, scope, revision, timestamps, approval, and outcome, **never logging raw secrets/signatures**.
- [ ] Monitor unknown/staged key IDs, HMAC mismatches, clock drift, key usage during rotation, KMS errors, revocation propagation, and unauthorized lifecycle attempts.
- [ ] After authentication/replay pass, the backend still enforces **authorization by tenant/action/resource** and idempotency for operations with side effects.
- [ ] Maintain unit/integration tests for unauthorized controllers, missing readiness, concurrent activation, before/after `activeFrom`, expiry, revoke/rollback, multi-region propagation, HTTP proxies, and replay.

**Conclusion:** **Credential activation** is a **controlled lifecycle decision**, not the event "a secret now exists." Only when **the right administrative actor, exact scope, full readiness, valid time, and an atomic transition** align does a credential become `ACTIVE`; from there, every request must still pass **HMAC over canonical request, timestamp freshness, atomic nonce claim, and key policy**. After authentication, **authorization and business idempotency** remain mandatory. Safe activation design enables zero-downtime rotation, prevents unready or revoked keys from being used, and limits blast radius during incidents.
