# Secret Access Policy: Controlling Shared Secret Usage in HMAC Request Authentication

A **secret access policy** is the set of rules defining **which principal may access or use a shared secret, for what action, and for which environment, client, audience, and key version**. In HTTP request authentication using HMAC, a strong HMAC-SHA256 algorithm is useless if every service, developer, CI job, or gateway can read every client's secrets. A leaked secret lets an attacker **forge valid HMAC signatures**, not merely replay old requests.

This lesson belongs to the **Secret management** chapter of module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**. The module designs HTTP request authentication using shared secrets with canonical requests containing method, URI, and signed headers/body per contract; practices HMAC verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**. The dedicated focus here is **access control over key material and cryptographic operations**, not merely protecting config files or writing a signature comparison function.

> **Core principle:** Default **deny**, grant **least privilege** scoped by workload identity, environment, client/audience, key version, and operation (`SIGN`, `VERIFY`, `ROTATE`, `REVOKE`). Metadata management permissions must not implicitly grant secret-read access; self-asserted HTTP headers like `X-Client-Id` or `X-Key-Id` must never act as the identity authorizing secret store access.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Distinguish **key ID**, **secret material**, **key metadata**, **sign/verify operations**, **secret export**, and **business action permissions**.
2. Design access policies around **authenticated subject + resource scope + action + environment + conditions**, applying deny-by-default and separation of duties.
3. Explain the differences between **client signer**, **API verifier**, **key provisioner**, **rotation controller**, **support engineer**, and **CI/CD runner**.
4. Choose appropriate secret delivery: secret manager/KMS/HSM, workload identity, mTLS, short-lived credentials, and encryption at rest/in transit.
5. Implement properly scoped key lookups, avoiding secrets of other clients/audiences and never falling back to a default key on unknown key IDs or secret-store errors.
6. Manage access during provisioning, overlap rotation, revocation, incident response, and multi-replica cache/invalidation.
7. Write Java 17 code illustrating policy-enforced secret leases, an HMAC-SHA256 signer/verifier, timestamp/nonce checks, and negative tests for unauthorized access.
8. Test for secret leakage via proxy/gateway, CI, logs, exceptions, caches, credential reuse, and post-authentication authorization.

## 2. Which Assets Does a Secret Access Policy Protect?

An HTTP HMAC system typically involves the following data and capabilities:

| Asset / capability | Meaning | Protection level |
| --- | --- | --- |
| `keyId` / `kid` | Key version identifier for lookup. | Metadata that may appear on the wire; still must be validated, anti-enumerated, and scoped. |
| **Shared secret bytes** | Secret used by signer and verifier/KMS to compute or verify MACs. | Strictly confidential; never put in HTTP requests, logs, source control, or responses. |
| Secret reference | Internal name/ARN/path to key record. | Built only by trusted code; never derived directly from client-sent paths. |
| Key status / validity | `activeFrom`, `expiresAt`, `revoked`, allowed audience/operation. | Controlled by trusted registry and governance workflows. |
| `SIGN` capability | Ability to compute HMAC tags for messages. | If abused, produces “authentic” requests; must be restricted to signers. |
| `VERIFY` capability | Ability to verify MACs for message/tag pairs. | For local-secret HMAC, also confers **holding the secret and ability to `SIGN`**. |
| `ROTATE` / `REVOKE` | Changing key version, status, and usage permissions. | Separated duties, audited, with appropriate approvals. |
| Nonce store | Anti-replay data scoped per client/audience. | Atomic claim permissions, sufficient retention, no arbitrary deletion. |
| Business permissions | Permissions to transfer funds / view tenant data. | **Separate authorization**, never inferred from access to a shared secret. |

### 2.1. Critical Boundary of Symmetric HMAC

HMAC uses a **shared secret**. If the verifier loads **raw secret bytes** into RAM, cryptographically it **has the ability to generate HMACs just like the signer**, even if application access policy says “VERIFY.” Separating `SIGN` and `VERIFY` in IAM restricts **API operations**, yet **cannot prevent a holder of the raw key from signing arbitrary messages** under HMAC.

When stronger cryptographic separation is required, consider **non-exportable HMAC keys** in KMS/HSM with `GenerateMac`/`VerifyMac` APIs or equivalent if supported by the provider. Then:

- Signer principals can be granted **MAC generation operations** without exporting the raw key.
- Verifier principals can only **call the MAC verification operation** under a service-specific policy.
- KMS/HSM enforces operation separation; the service never receives the raw key.

**However:** external clients may not share the server's KMS; HMAC still requires both sides to be able to compute tags. If the requirement is that **the server must never know the secret the client signs with**, or the verifier must lack signing capability, evaluate **asymmetric digital signatures** instead of HMAC. Never call a symmetric HMAC shared secret a “public verification key.”

### 2.2. Threat Model: Secret Leakage Differs from Request Replay

~~~mermaid
flowchart LR
    A["Client holding provisioned secret"] --> B["Build canonical HTTP request"]
    B --> C["HMAC tag + timestamp + nonce"]
    C --> D["Gateway / verifier"]
    D --> E["Key manager / KMS"]
    E --> F["Verify exact client, audience, kid"]
    G["Attacker records request"] --> H["Replay identical request"]
    H --> D
    I["Attacker steals shared secret"] --> J["Craft new request + valid tag"]
    J --> D
~~~

A **replay attacker** typically holds only a previously signed request/tag; timestamp freshness and an atomic nonce store can block replays. A **key-compromise attacker** knows the secret and can mint a fresh `timestamp`, fresh `nonce`, and fresh MAC. Replay guards **cannot solve** a compromised secret; you need revocation, rotation, scope limits, auditing, and side-effect investigation.

## 3. Subject, Resource, Action, and Context in an Access Policy

An access decision can be modeled as:

~~~text
Decision = policy(
    authenticatedWorkloadPrincipal,
    action,
    KeyResource(environment, audience, clientId, keyId),
    trustedContext
)

ALLOW only when explicitly granted and all conditions hold.
Default: DENY.
~~~

**Subject** must originate from an appropriate trust boundary:

- Workload identity issued via **cloud IAM/OIDC**, mTLS client certificates, SPIFFE/SPIRE, or equivalent authenticated mechanisms — never a client-sent header.
- CI/CD deploy principals or controllers use **short-lived identities**, never a hardcoded long-lived root token.
- Operators/incident responders use SSO/MFA, roles, and auditing; emergency/break-glass access requires approval per policy.
- External clients have their own **credential provisioning and identity**; never treat `X-Client-Id` in an HTTP request directly as `workloadPrincipal`.

**Resource** must precisely identify the key instance:

~~~text
keyResource = (
    environment,        // prod/staging/dev
    audience,           // payments-api
    clientId,           // partner-42
    keyId               // key-2026-11
)
~~~

**Actions** must be separated:

| Action | Example suitable principal | Warning |
| --- | --- | --- |
| `PROVISION` | Key lifecycle service | May create/register keys, yet does not mean reading every created key. |
| `SIGN` | Provisioned client signer, or signer service | If raw secret is returned, subject can do more than the `SIGN` API. |
| `VERIFY` | HMAC verifier of exact API/audience | Never allow an analytics job to “borrow the secret temporarily.” |
| `READ_METADATA` | Monitoring/key inventory with limited permissions | Returns no secret bytes; restrict enumeration. |
| `ROTATE` | Rotation controller | Issues new keys, controls overlap, without dropping nonce history. |
| `REVOKE` | Security controller/incident role | Can disable keys rapidly; requires auditing/abuse prevention. |
| `EXPORT_SECRET` | Ideally **none**, except dedicated provisioning flows | Exporting expands the trust boundary; needs highest approvals/handling. |

**Context** may include environment, caller workload ID, audience, method/route, key state, server time, organization/tenant, and policy version. Never grant access **just because a client sent `env=prod`**; environment and audience must come from **server configuration and authenticated workload identity**.

### 3.1. Separation of Duties

| Role | Provision | Read raw secret | Sign | Verify | Rotate/Revoke |
| --- | --- | --- | --- | --- | --- |
| External client signer | No | Own provisioned secret only, if export model | Yes | Does not need server verifier API | No |
| Payment API verifier | No | Only keys needing verification, **if raw-key model** | Cryptographically capable when holding raw key | Yes | No |
| KMS-backed verifier | No | **No** if non-exportable MAC verify | Not via API if GenerateMac denied | Yes via VerifyMac | No |
| Rotation controller | May be delegated | Does not need to read old raw keys | Not needed | Not needed | Yes |
| Support engineer | No | No | No | No | Request/approved workflow only |
| Analytics/CI runner | No | No | No | No | No |

This is a **target policy**, not an automatic truth implied by role names. If an IAM credential is granted both `GetSecretValue` and `RotateSecret`, that account holds both capabilities regardless of what a role table claims.

## 4. Policy-as-Code and Deny-by-Default

Rules can be expressed in **illustrative form**, not syntax directly copyable into AWS IAM, Vault ACLs, or a specific product:

~~~yaml
# PSEUDOCODE — lesson-specific policy engine, NOT real provider IAM.
policyVersion: "hmac-secret-access-v1"
default: DENY
grants:
  - principal: "workload:payments-verifier-prod"
    environment: "prod"
    audience: "payments-api"
    clientId: "partner-42"
    keyIds: ["key-2026-11", "key-2026-12"]
    operations: ["VERIFY"]

  - principal: "workload:partner-42-signer"
    environment: "prod"
    audience: "payments-api"
    clientId: "partner-42"
    keyIds: ["key-2026-11", "key-2026-12"]
    operations: ["SIGN"]

  - principal: "workload:key-rotation-controller-prod"
    environment: "prod"
    audience: "payments-api"
    clientId: "partner-42"
    keyIds: ["key-2026-11", "key-2026-12"]
    operations: ["ROTATE", "REVOKE"]
~~~

From this policy:

- Verifier `payments-verifier-prod` **cannot** automatically read keys for `admin-api`, `partner-77`, or `staging`.
- `partner-42`'s signer **cannot** arbitrarily switch to `VERIFY`/`REVOKE` on the secret service.
- The rotation controller can manage lifecycle, yet **cannot** export secrets without an explicit grant.
- Service `analytics-worker-prod` cannot use any key even if it has network reachability to the secret manager.
- Adding a new key ID requires **approval and updating the policy/version** or a tightly scoped template; never grant a wildcard across all customers for convenience.

**Deny-by-default** must be enforced by the provider/store and appropriate network policies. A branch like `if (policy == null) return allow;` defeats the entire grant table.

### 4.1. ABAC and Controlled Wildcards

With thousands of clients, hardcoding individual grants can become unwieldy. You can use attribute-based access control (ABAC) or authenticated scoped workload tokens:

~~~text
principal.service == "payments-verifier"
AND principal.environment == resource.environment
AND principal.audience == resource.audience
AND resource.clientId IN trustedAssignedClientPartitions
AND action == "VERIFY"
~~~

**Important:** `trustedAssignedClientPartitions` must be supplied by the authorization system, never taken from unverified `X-Client-Id`. A wildcard like `clientId="*"` across all of production inflates the blast radius: if a verifier is compromised, the attacker can reach every client's secrets.

### 4.2. Explicit Deny and Policy Precedence

In a real policy engine, explicit denies may override allows. For example:

~~~text
ALLOW   verifier-prod -> VERIFY client=partner-42
DENY    keyId=key-2026-10 when revoked=true
DENY    workload environment=staging -> prod resources
DENY    all principals -> EXPORT_SECRET
~~~

Never evaluate only raw grants: **key status, environment, route/audience, and emergency revocations** still must be checked. Policy/key status snapshots need explicit versioning so one replica does not enforce stale policy while another has already revoked.

## 5. Provisioning and Bootstrapping: Who Hands Over the Initial Secret?

Secret read access is frequently undermined right at the **bootstrap step**:

~~~mermaid
sequenceDiagram
    participant O as Authorized operator
    participant K as Key lifecycle service
    participant M as Secret manager/KMS
    participant C as Authorized client signer
    participant V as Payment verifier
    O->>K: Approve create/rotate key for client+audience
    K->>M: Generate random secret / non-exportable key
    M-->>K: Key record + internal reference
    K->>M: Set policy grants by environment/client/operation
    alt Model exporting secret to client
        K->>C: Provision secret via authenticated secure channel
    else Model where client uses key service
        C->>M: Authorized MAC generation API
    end
    V->>M: VerifyMac or retrieve key under least privilege
    M-->>V: Verification outcome or policy-permitted leased material
~~~

### 5.1. Generating and Delivering Keys

- For **HMAC-SHA256**, use a **CSPRNG** to generate high-entropy keys (e.g., 32 random bytes); **never** use short passwords, timestamps, or ordinary UUIDs as secret material.
- Never share **one secret across all customers**. Scope at least by client and audience, considering environment, sensitivity, and multi-tenant isolation.
- Never send secrets over email, chat, tickets, logs, URL queries, plain HTTP headers, or commit them to repositories.
- If delivering raw secrets directly to clients is required, use an **authenticated, encrypted, time-limited distribution channel**, shown once per policy; clients must store the secret securely.
- Separate public `keyId` from the **internal secret reference** in KMS/secret manager. A `kid` header must never directly become the path to fetch a secret.

### 5.2. Bootstrap Identity: Avoiding Circular Trust

A service cannot “declare I am payments-verifier” via a request parameter to fetch secrets. Bootstrapping should use platform credentials (workload identity/mTLS/service account) with governed lifecycles; the secret manager authenticates **the calling principal** before returning keys or allowing `VerifyMac`.

If both service and secret manager share infrastructure, control impersonation permissions, token exchange, audience restrictions, and credential lifetimes. **Granting host/node-wide read access to all secrets** breaks isolation among workloads co-located on the same node.

## 6. Storing and Using Secrets: Limiting Material Export

### 6.1. Options

| Option | Advantages | Limitations and conditions |
| --- | --- | --- |
| KMS/HSM **non-exportable HMAC key** with MAC API | Service never receives raw secret; per-operation auditing. | Depends on service/cost/latency/availability; client signer needs a compatible way to use the same key. |
| Secret manager returns raw key over authenticated API | Easy integration with `javax.crypto.Mac` in Java. | Service process holds secret and can compute MACs itself; must restrict permissions, RAM/logs/caches. |
| Read-only mounted secret volume/file | Keeps secrets out of source/config directly; easy workload injection. | Must control file permissions, refreshes, backups, process access, and host isolation. |
| Environment variable | Simple configuration on some runtimes. | Exposed via process diagnostics, crash reports, debug/logs, deployment metadata, or operator access; hard to rotate safely. |
| Plain configuration / source code | Easy local testing | **Unsuitable for production**: secret leaks through git, artifacts, CI logs, image layers. |
| Shared cache of all clients' secrets at gateway | Fast lookup | Large blast radius; needs partitioning, cache bounds, revocation propagation, and trust boundaries. |

### 6.2. Least Exposure Time and Java Memory

When handling secret bytes in Java:

- Prefer **short lifetimes**, never copy secrets into immutable `String`s, exception messages, or debug output.
- `byte[]` can be zeroized via `Arrays.fill(bytes, (byte) 0)` in `finally` when done, yet **this cannot guarantee erasing every copy** in heap/GC/JCA providers/native memory.
- `SecretKeySpec` typically retains key bytes in its own array; clearing the original array **does not mean** the secret disappeared from all RAM. Reducing duplicates and restricting process privileges matters more than promising “complete zeroization.”
- `Mac` is **stateful**; never share an unsynchronized instance across concurrent requests.
- Never put secrets into record `toString()`, metrics, trace attributes, or errors like `IllegalArgumentException("key=" + secret)`.

### 6.3. Dedicated Policies for Secret Caching

Short-lived caching reduces secret manager/KMS calls, but must explicitly define:

~~~text
cacheKey = (environment, audience, clientId, keyId, policyVersion)
cacheTTL <= configured maximum staleness for key / revoke policy
~~~

Never cache solely by `keyId`: the same ID might exist for different clients. Never treat a KMS timeout as `NOT_FOUND` and fall back to a **default secret**. If cached entries may serve during an outage, define explicit policies for **staleness, revocation SLA, key expiry, and fail-closed cutoffs**; never turn stale caches into a bypass.

## 7. Lookup, Unknown Key IDs, and Secret Store Errors

An HTTP client may send:

~~~http
X-Client-Id: partner-42
X-Key-Id: key-2026-99
~~~

The verifier cannot yet trust `partner-42` as the true identity; those fields are merely **lookup hints**. Use validated hints to retrieve the **properly scoped** key, compute HMAC, and only then confirm identity.

~~~text
locator = (
    serverConfiguredEnvironment,
    serverConfiguredAudience,
    claimedClientId,
    claimedKeyId
)

lookup(locator):
    ACCESS_DENIED  -> fail closed; do not reveal policy details
    NOT_FOUND      -> authentication failed; do not try other keys
    UNAVAILABLE    -> fail closed; handle infrastructure error separately
    FOUND_INACTIVE -> authentication failed
    FOUND_ACTIVE   -> use exact key for HMAC (no fallback)
~~~

### 7.1. Never Try All Secrets When `kid` Is Not Found

Wrong:

~~~java
// WRONG: if kid is unknown, trying every secret defeats the purpose of key IDs.
// for (byte[] key : allClientSecrets) {
//     if (macMatches(key, request)) return ACCEPT;
// }
~~~

Consequences: defeats rotation/revocation control, scales CPU with key count, risks cross-scope secret misuse, and lets attackers probe keys. Key ID must be **signed in the canonical request**, and the verifier must select **one exact key record** per contract.

### 7.2. Public Responses and Internal Auditing

Requests with revoked secrets, unknown key IDs, or bad HMACs can receive a generic public 401 response to limit enumeration:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-V1 realm="payments-api"
Content-Type: application/json
Cache-Control: no-store

{"error":"INVALID_AUTHENTICATION"}
~~~

`HMAC-V1` is only an **example** auth scheme. Internal logs may classify `ACCESS_DENIED`, `UNKNOWN_KEY_ID`, `KEY_REVOKED`, `BAD_SIGNATURE`, and `KMS_TIMEOUT` under controlled codes, yet **never log raw secrets, raw signatures, signed bodies, or lists of valid keys**. Never put untrusted raw `kid` values into unbounded-cardinality metric labels.

### 7.3. Secret Manager Access Policy Differs from HTTP Client Authentication

~~~text
Secret manager checks:
    "Does workload payments-verifier-prod have VERIFY access to partner-42's key?"

API HMAC verifier checks:
    "Was this HTTP request signed by a party knowing partner-42's key?"

Business authorization checks:
    "Is partner-42 permitted to create this payment in tenant shop-01?"
~~~

**Three distinct decisions.** A verifier authorized to call KMS `VerifyMac` does not mean an HTTP client is authenticated. An HTTP client authenticated via HMAC still has no default access to all tenants/resources.

## 8. Rotation, Revocation, and Shrinking the Blast Radius

### 8.1. Lifecycle of a Key Version

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> STAGED: Provisioning and policy grants completed
    STAGED --> ACTIVE: activeFrom per policy
    ACTIVE --> OVERLAP: New key for same client activated
    OVERLAP --> RETIRED: Client fully migrated to new key
    ACTIVE --> REVOKED: Security incident
    OVERLAP --> REVOKED: Security incident
    RETIRED --> REVOKED: Emergency revocation
    REVOKED --> [*]: Retention / deletion per policy
    RETIRED --> [*]: Deletion after retention
~~~

Policies and key metadata must be deployed **before** the client uses the new ID; otherwise one replica finds the key while another reports unknown. During overlap, the verifier may allow **two active key versions**, selecting the exact **ID declared by the request and signed by HMAC** without fallback attempts.

**Revocation** must propagate faster than cache TTL if the threat model requires it. Use key registry versioning, push invalidation, short cache TTLs, or gateway health/routing gates. If a key is compromised, stopping acceptance across **every verifier** is required before revocation coverage is assured.

### 8.2. Rotation Permission Does Not Equal Signing Permission

The rotation controller needs to **create new keys, update policies/metadata, and revoke old keys**, without necessarily reading old raw secrets. For raw-key HMAC provisioning to external clients, export/delivery needs **dedicated** permissions/channels; never let one admin account create, export, approve, audit, and delete every secret without oversight.

### 8.3. Secret Compromise: Incident Response

A typical incident response:

1. Immediately restrict privileges of the suspected compromised principal and **revoke the exposed key ID** in registry/KMS within SLA.
2. Identify the **client + audience + environment + route** scope that the key could sign; shared keys inflate blast radius.
3. Provision a new key via a secure channel, force signer version cutover, and revalidate access grants and all caches/verifiers.
4. Inspect **data-minimized** logs for validly signed requests, nonce/time anomalies, and business operations during the exposure window.
5. Combine business idempotency, transaction logs, and authorization audits to identify and remediate unintended side effects.
6. Check exposure paths across CI, container images, logs, backups, heap dumps, and support tools; revoke controllable copies.
7. Review root cause, tighten least privilege, isolate tenants, and configure monitoring/recurrence alerts.

**Timestamp/nonce cannot compensate for a leaked key.** An attacker knowing the secret can sign fresh timestamps and nonces; the remedy is **revoking signing capability and rotating the secret**, alongside business permission limits.

## 9. Illustrative Contract HMAC-SECRET-ACCESS-V1

To test access policy together with verification, this lesson uses an illustrative contract:

| Component | Specification |
| --- | --- |
| Environment | `prod` selected by server/workload config |
| Audience | `payments-api` selected by server route policy |
| Method and raw target | `POST /v1/payments?currency=VND` |
| Client / key ID | `partner-42` / `key-2026-11` or `key-2026-12` |
| Signed headers | Client ID, key ID, timestamp, nonce, content type, and body SHA-256 |
| Timestamp | Canonical Unix epoch seconds, `[1-9][0-9]{0,18}` |
| Freshness | `now-300 <= ts <= now+60`, inclusive |
| Nonce | 16 random bytes, 32 lowercase hex chars |
| HMAC | Full 32-byte HMAC-SHA256, standard padded Base64 (44 chars) |
| Secret access | Explicit grant `(workload,env,audience,client,kid,action)` |
| Key lookup | Exact `(env,audience,client,kid)`, key active/not revoked |
| Replay store | Atomic claim per `(audience, authenticatedClient, nonce)` |

Canonical request:

~~~text
HMAC-SECRET-ACCESS-V1
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:1795831200
x-nonce:00112233445566778899aabbccddeeff
content-type:application/json
x-content-sha256:<lowercase-hex-sha256-body>
~~~

Lines joined by **LF**, UTF-8, **no trailing newline**. `<lowercase-hex-sha256-body>` is a placeholder. The client signs those exact bytes; the server recomputes them from **method, target, signed headers, and actual received body bytes**. Header `X-Signature` carries the encoded tag and is **not** itself inside the canonical string.

## 10. Java 17: Policy-Enforced Secret Lease and HMAC Verifier

The self-contained program `SecretAccessPolicyExample.java` below illustrates **secret access authorization before HMAC usage**. The example uses a simulated `Vault` with exact grants; signer and verifier are two distinct workload principals. `Vault.lease` **copies the test secret** into a short-lived `SecretLease`, whose `close()` attempts to zeroize the copy.

**Important limitations:** This is a **unit-test model**, not real IAM/KMS, with no distributed persistence or cloud platform workload attestation; `Principal` instances created in `main` merely simulate trusted identities. Once a provider returns a raw key to a Java process, policy only controls **retrieval**, and **cannot** stop a compromised process from computing HMACs with that key. The nonce store is just a single-JVM `ConcurrentHashMap` without TTL or replication.

### 10.1. Full Java 17 Example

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
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SecretAccessPolicyExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String ENV = "prod";
    private static final String AUDIENCE = "payments-api";
    private static final String CLIENT = "partner-42";
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/payments?currency=VND";
    private static final String TYPE = "application/json";
    private static final String KID_OLD = "key-2026-11";
    private static final String KID_NEW = "key-2026-12";
    private static final String KID_UNKNOWN = "key-2026-99";
    private static final long PAST = 300;
    private static final long FUTURE = 60;

    enum Operation { SIGN, VERIFY, ROTATE, REVOKE }

    enum VerificationResult {
        AUTHENTICATED, MALFORMED, UNKNOWN_KEY, ACCESS_DENIED, INACTIVE_KEY,
        STALE_TIMESTAMP, BAD_SIGNATURE, REPLAY, STORE_UNAVAILABLE
    }

    // WorkloadPrincipal comes from TRUSTED platform identity in production.
    record Principal(String name, String environment) {}
    record Locator(
        String environment, String audience,
        String clientId, String keyId
    ) {}
    record Grant(String principalName, Locator locator,
                 Operation operation) {}
    record KeyRecord(
        Locator locator, byte[] secret,
        Instant activeFrom, Instant expiresAt, boolean revoked
    ) {}
    record Request(
        String method, String target, String clientId, String keyId,
        String timestamp, String nonce, String contentType,
        String bodyDigest, String signature, byte[] body
    ) {}

    static final class AccessFailure extends RuntimeException {
        final VerificationResult reason;
        AccessFailure(VerificationResult reason) {
            super(reason.name()); // Never include secret in exception.
            this.reason = reason;
        }
    }

    static final class SecretLease implements AutoCloseable {
        private byte[] bytes;
        SecretLease(byte[] copied) { this.bytes = copied; }
        byte[] material() {
            if (bytes == null) {
                throw new IllegalStateException("Lease closed");
            }
            return bytes;
        }
        @Override public void close() {
            if (bytes != null) {
                Arrays.fill(bytes, (byte) 0);
                bytes = null;
            }
        }
    }

    // Simulates access checks on a local map only. NOT a real Vault.
    static final class Vault {
        private final Map<Locator, KeyRecord> keys = new HashMap<>();
        private final Set<Grant> grants = new HashSet<>();
        private boolean available = true;

        void putTestRecord(KeyRecord record) {
            keys.put(record.locator(), record);
        }
        void allow(Principal principal, Locator loc, Operation op) {
            grants.add(new Grant(principal.name(), loc, op));
        }
        void setAvailable(boolean value) { available = value; }

        boolean may(Principal principal, Locator loc, Operation op) {
            return principal != null && loc != null &&
                principal.environment().equals(loc.environment()) &&
                grants.contains(new Grant(principal.name(), loc, op));
        }

        SecretLease lease(Principal principal, Locator loc,
                Operation purpose, Instant serverNow) {
            if (!available) {
                throw new AccessFailure(VerificationResult.STORE_UNAVAILABLE);
            }
            if (purpose != Operation.SIGN &&
                purpose != Operation.VERIFY) {
                throw new AccessFailure(VerificationResult.ACCESS_DENIED);
            }
            if (!may(principal, loc, purpose)) {
                throw new AccessFailure(VerificationResult.ACCESS_DENIED);
            }
            KeyRecord r = keys.get(loc);
            if (r == null) {
                throw new AccessFailure(VerificationResult.UNKNOWN_KEY);
            }
            if (!loc.equals(r.locator()) || r.revoked() ||
                r.secret() == null || r.secret().length < 32 ||
                r.activeFrom() == null || r.expiresAt() == null ||
                serverNow.isBefore(r.activeFrom()) ||
                !serverNow.isBefore(r.expiresAt())) {
                throw new AccessFailure(VerificationResult.INACTIVE_KEY);
            }
            // Production should use non-exportable KMS VerifyMac API.
            // Copying raw secret here ONLY to demonstrate javax.crypto.Mac.
            return new SecretLease(r.secret().clone());
        }

        void revoke(Principal principal, Locator loc) {
            if (!available) {
                throw new AccessFailure(VerificationResult.STORE_UNAVAILABLE);
            }
            if (!may(principal, loc, Operation.REVOKE)) {
                throw new AccessFailure(VerificationResult.ACCESS_DENIED);
            }
            KeyRecord r = keys.get(loc);
            if (r == null) {
                throw new AccessFailure(VerificationResult.UNKNOWN_KEY);
            }
            keys.put(loc, new KeyRecord(r.locator(), r.secret(),
                r.activeFrom(), r.expiresAt(), true));
        }
    }

    // Single-JVM demo: no TTL, no cluster protection.
    static final class Nonces {
        private final Set<String> claimed =
            ConcurrentHashMap.newKeySet();
        boolean claim(String audience, String clientId, String nonce) {
            String k = audience.length() + ":" + audience
                + clientId.length() + ":" + clientId
                + nonce.length() + ":" + nonce;
            return claimed.add(k);
        }
    }

    static byte[] randomSecret() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return bytes;
    }

    static String randomNonce() {
        byte[] bytes = new byte[16];
        RANDOM.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes);
    }

    static boolean validId(String text) {
        return text != null &&
            text.matches("[a-z0-9][a-z0-9-]{0,39}");
    }

    static String sha256Hex(byte[] input)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(input));
    }

    static byte[] hmac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8));
    }

    static Long parseTs(String text) {
        if (text == null || !text.matches("[1-9][0-9]{0,18}")) {
            return null;
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException overflow) {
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

    static String canonical(String audience, Request r, String hash) {
        if (r == null || !METHOD.equals(r.method()) ||
            !TARGET.equals(r.target()) ||
            !TYPE.equals(r.contentType()) ||
            !validId(r.clientId()) || !validId(r.keyId()) ||
            parseTs(r.timestamp()) == null ||
            r.nonce() == null || !r.nonce().matches("[0-9a-f]{32}") ||
            hash == null || !hash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Signing contract invalid");
        }
        return String.join("\n",
            "HMAC-SECRET-ACCESS-V1",
            r.method(), r.target(),
            "audience:" + audience,
            "x-client-id:" + r.clientId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestamp(),
            "x-nonce:" + r.nonce(),
            "content-type:" + r.contentType(),
            "x-content-sha256:" + hash);
    }

    static byte[] strictDecodeTag(String value) {
        if (value == null ||
            !value.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] bytes = Base64.getDecoder().decode(value);
            if (bytes.length != 32 ||
                !Base64.getEncoder().encodeToString(bytes)
                    .equals(value)) {
                return null;
            }
            return bytes;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
    }

    static Request sign(Principal signer, Vault vault,
            String kid, Clock clock, String nonce, byte[] body)
            throws GeneralSecurityException {
        String ts = Long.toString(clock.instant().getEpochSecond());
        String hash = sha256Hex(body);
        Request unsigned = new Request(
            METHOD, TARGET, CLIENT, kid, ts, nonce,
            TYPE, hash, "", body.clone());
        String text = canonical(AUDIENCE, unsigned, hash);
        Locator loc = new Locator(ENV, AUDIENCE, CLIENT, kid);
        String signature;
        try (SecretLease lease = vault.lease(
                signer, loc, Operation.SIGN, clock.instant())) {
            signature = Base64.getEncoder().encodeToString(
                hmac(lease.material(), text));
        }
        return new Request(
            METHOD, TARGET, CLIENT, kid, ts, nonce,
            TYPE, hash, signature, body.clone());
    }

    // Returns internal codes; public HTTP mapping needs generic/non-leaking responses.
    static VerificationResult verify(Principal verifier, Vault vault,
            Request r, Clock clock, Nonces nonces)
            throws GeneralSecurityException {
        if (r == null || r.body() == null ||
            r.body().length > 65536 ||
            !validId(r.clientId()) || !validId(r.keyId())) {
            return VerificationResult.MALFORMED;
        }
        byte[] supplied = strictDecodeTag(r.signature());
        Long ts = parseTs(r.timestamp());
        if (supplied == null || ts == null) {
            return VerificationResult.MALFORMED;
        }
        Instant nowInstant = clock.instant();
        if (!fresh(ts, nowInstant.getEpochSecond())) {
            return VerificationResult.STALE_TIMESTAMP;
        }

        final String text;
        try {
            String actualHash = sha256Hex(r.body());
            if (!actualHash.equals(r.bodyDigest())) {
                return VerificationResult.BAD_SIGNATURE;
            }
            text = canonical(AUDIENCE, r, actualHash);
        } catch (IllegalArgumentException malformed) {
            return VerificationResult.MALFORMED;
        }

        Locator loc =
            new Locator(ENV, AUDIENCE, r.clientId(), r.keyId());
        byte[] expected;
        try (SecretLease lease = vault.lease(
                verifier, loc, Operation.VERIFY, nowInstant)) {
            expected = hmac(lease.material(), text);
        } catch (AccessFailure denied) {
            return denied.reason; // Do not claim nonce.
        }
        if (expected.length != 32 ||
            !MessageDigest.isEqual(expected, supplied)) {
            return VerificationResult.BAD_SIGNATURE;
        }
        // Only claim nonce after HMAC and policy PASS.
        return nonces.claim(AUDIENCE, r.clientId(), r.nonce())
            ? VerificationResult.AUTHENTICATED
            : VerificationResult.REPLAY;
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void rfc4231Vector() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        String actual =
            HexFormat.of().formatHex(hmac(key, "Hi There"));
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        check(expected.equals(actual),
            "RFC 4231 HMAC-SHA256 known-answer test");
    }

    public static void main(String[] args) throws Exception {
        rfc4231Vector();
        Principal signer =
            new Principal("workload:partner-42-signer", ENV);
        Principal verifier =
            new Principal("workload:payments-verifier-prod", ENV);
        Principal rotation =
            new Principal("workload:key-rotation-controller-prod", ENV);
        Principal analytics =
            new Principal("workload:analytics-worker-prod", ENV);
        Principal stagingVerifier =
            new Principal("workload:payments-verifier-prod", "staging");

        Locator oldLoc = new Locator(
            ENV, AUDIENCE, CLIENT, KID_OLD);
        Locator newLoc = new Locator(
            ENV, AUDIENCE, CLIENT, KID_NEW);
        Locator unknownLoc = new Locator(
            ENV, AUDIENCE, CLIENT, KID_UNKNOWN);
        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant until = Instant.parse("2027-01-01T00:00:00Z");
        Vault vault = new Vault();
        vault.putTestRecord(
            new KeyRecord(oldLoc, randomSecret(), from, until, false));
        vault.putTestRecord(
            new KeyRecord(newLoc, randomSecret(), from, until, false));
        vault.allow(signer, oldLoc, Operation.SIGN);
        vault.allow(signer, newLoc, Operation.SIGN);
        vault.allow(verifier, oldLoc, Operation.VERIFY);
        vault.allow(verifier, newLoc, Operation.VERIFY);
        vault.allow(verifier, unknownLoc, Operation.VERIFY);
        vault.allow(rotation, oldLoc, Operation.REVOKE);
        vault.allow(rotation, newLoc, Operation.REVOKE);

        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"),
            ZoneOffset.UTC);
        byte[] body =
            "{\"orderId\":\"ord-123\",\"amount\":50000}"
                .getBytes(StandardCharsets.UTF_8);
        Request signed = sign(
            signer, vault, KID_OLD, fixed, randomNonce(), body);
        HttpRequest sample = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + TARGET))
            .header("Content-Type", signed.contentType())
            .header("X-Client-Id", signed.clientId())
            .header("X-Key-Id", signed.keyId())
            .header("X-Timestamp", signed.timestamp())
            .header("X-Nonce", signed.nonce())
            .header("X-Content-SHA256", signed.bodyDigest())
            .header("X-Signature", signed.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(signed.body()))
            .build(); // Does not send HTTP over network.
        check(METHOD.equals(sample.method()), "HTTP method");
        check(verify(verifier, vault, signed, fixed, new Nonces())
                == VerificationResult.AUTHENTICATED, "Verifier explicitly granted should pass");

        // Default DENY: workload without grant cannot retrieve secret.
        check(verify(analytics, vault, signed, fixed, new Nonces())
                == VerificationResult.ACCESS_DENIED,
            "Analytics worker must not use HMAC key");
        check(verify(stagingVerifier, vault, signed, fixed, new Nonces())
                == VerificationResult.ACCESS_DENIED,
            "Staging workload cannot access prod secret");
        check(verify(signer, vault, signed, fixed, new Nonces())
                == VerificationResult.ACCESS_DENIED,
            "SIGN grant does not authorize VERIFY API");

        // Management/revoke permission is not export/use key permission.
        check(verify(rotation, vault, signed, fixed, new Nonces())
                == VerificationResult.ACCESS_DENIED,
            "Rotation controller cannot use verifier secret");

        // Well-formed client/key ID, but key does not exist.
        Request unknown = new Request(
            signed.method(), signed.target(), signed.clientId(),
            KID_UNKNOWN, signed.timestamp(), signed.nonce(),
            signed.contentType(), signed.bodyDigest(),
            signed.signature(), signed.body());
        check(verify(verifier, vault, unknown, fixed, new Nonces())
                == VerificationResult.UNKNOWN_KEY,
            "Permitted lookup, missing key must fail closed");

        // Changing client ID switches to an ungranted locator.
        Request otherClient = new Request(
            signed.method(), signed.target(), "partner-77",
            signed.keyId(), signed.timestamp(), signed.nonce(),
            signed.contentType(), signed.bodyDigest(),
            signed.signature(), signed.body());
        check(verify(verifier, vault, otherClient, fixed, new Nonces())
                == VerificationResult.ACCESS_DENIED,
            "No access to another client secret");

        // New key granted to both principals; new HMAC passes.
        Request newRequest = sign(
            signer, vault, KID_NEW, fixed, randomNonce(), body);
        check(verify(verifier, vault, newRequest, fixed, new Nonces())
                == VerificationResult.AUTHENTICATED, "Rotation overlap new key must pass");

        // Tamper signature while keeping key => BAD_SIGNATURE, no fallback.
        byte[] changedTag =
            strictDecodeTag(signed.signature());
        check(changedTag != null, "full tag");
        changedTag[0] ^= 1;
        Request tampered = new Request(
            signed.method(), signed.target(), signed.clientId(),
            signed.keyId(), signed.timestamp(), signed.nonce(),
            signed.contentType(), signed.bodyDigest(),
            Base64.getEncoder().encodeToString(changedTag),
            signed.body());
        Nonces nonceGuard = new Nonces();
        check(verify(verifier, vault, tampered, fixed, nonceGuard)
                == VerificationResult.BAD_SIGNATURE,
            "Invalid HMAC must not be accepted");
        check(verify(verifier, vault, signed, fixed, nonceGuard)
                == VerificationResult.AUTHENTICATED, "Bad HMAC must not burn nonce");
        check(verify(verifier, vault, signed, fixed, nonceGuard)
                == VerificationResult.REPLAY, "Same nonce must not be accepted twice");

        // Stale timestamp even though key is active and HMAC valid.
        Request stale = sign(signer, vault, KID_OLD,
            Clock.offset(fixed, Duration.ofSeconds(-301)),
            randomNonce(), body);
        check(verify(verifier, vault, stale, fixed, new Nonces())
                == VerificationResult.STALE_TIMESTAMP,
            "Stale timestamp must be rejected");

        // Key revoked by authorized controller; verifier rejects.
        vault.revoke(rotation, oldLoc);
        check(verify(verifier, vault, signed, fixed, new Nonces())
                == VerificationResult.INACTIVE_KEY,
            "Revoked old key must be denied");
        check(verify(verifier, vault, newRequest, fixed, new Nonces())
                == VerificationResult.AUTHENTICATED, "New key still active after old key revoked");

        // KMS/Vault outage is not unknown key; must fail closed.
        vault.setAvailable(false);
        check(verify(verifier, vault, newRequest, fixed, new Nonces())
                == VerificationResult.STORE_UNAVAILABLE,
            "Secret store outage cannot bypass access policy");
        System.out.println(
            "PASS: secret grants, scoped HMAC, revoke, replay, outage");
    }
}
~~~

### 10.2. Reading the Verification Flow

The program calls `vault.lease(verifier, locator, Operation.VERIFY, serverNow)` **after determining the locator from the request and before computing HMAC**. Policy in `Vault` allows only the right workload, environment, audience, client ID, key ID, and operation; **unknown/denied/inactive** outcomes create no nonce claim. Public HTTP statuses must map `Failure` to safe errors without leaking key registry details.

~~~mermaid
flowchart TD
    R["Request with client ID, key ID, ts, nonce, body, and signature"] --> C["Strict parse + server-fixed environment/audience"]
    C --> P["Policy check: workload principal + resource + VERIFY"]
    P -->|DENY| X["Fail closed"]
    P -->|ALLOW| K["Get scoped key / call KMS VerifyMac"]
    K -->|Unknown / inactive / unavailable| X
    K -->|Active| M["Canonical + expected HMAC tag"]
    M --> E{"Full tag matches?"}
    E -->|No| X
    E -->|Yes| T["Freshness and atomic nonce claim"]
    T -->|Pass| A["Business authorization and idempotency"]
~~~

### 10.3. Distinguishing Operation-Level and Material-Level Security

The mock `Vault` checks `SIGN` or `VERIFY` **before issuing a secret copy**, so unit tests can confirm the signer cannot **call the VERIFY API**. Yet once the signer has received a copy of the raw key to sign, **compromised code can compute HMACs for any message**. The demo intentionally highlights the limits of application-layer access control once secrets are exported.

To enforce separation-of-operations more reliably, use KMS/HSM non-exportable keys and independently authorized MAC APIs, or consider asymmetric signatures if required by the architecture.

### 10.4. Why `SecretLease.close()` Is Not Enough to “Erase the Secret”

~~~java
try (SecretLease lease = vault.lease(
        verifier, loc, Operation.VERIFY, now)) {
    byte[] tag = hmac(lease.material(), canonicalText);
    // Do not log lease.material(), do not retain long-lived references.
}
~~~

`close()` zeroizes **the copy inside the lease**, but `SecretKeySpec`, the JCA provider, or the runtime may have created extra copies. Never promise absolute zeroization in managed memory. Hardening the process, restricting debug/heap-dump access, using suitable providers/HSMs, and avoiding logs reduce real-world risk more effectively.

### 10.5. The Demo Nonce Store Is Not Production-Ready

`Nonces` uses only a single-JVM atomic `Set` with **no TTL**. Production needs a cross-replica shared store providing **atomic claim-if-absent** with retention until past `signedTimestamp + pastWindow + safetyMargin` or a relative TTL covering `P+F+margin`. With `P=300, F=60, M=10`, a conservative TTL can be **370 seconds**, not 60 or 300 seconds from the earliest claim.

## 11. Proxies/Gateways and the Secret Manager Access Path

~~~mermaid
sequenceDiagram
    participant C as External client
    participant G as Trusted gateway
    participant V as Verifier workload
    participant K as KMS/secret manager
    participant N as Shared nonce store
    participant B as Backend
    C->>G: HTTP HMAC (client ID, key ID, ts, nonce, sig)
    G->>G: Reject duplicate/ambiguous security headers
    G->>V: Verified ingress path + actual canonical input bytes
    V->>K: Workload identity + VERIFY scoped key request
    alt Principal not granted or key invalid
        K-->>V: DENY / NOT_FOUND / UNAVAILABLE
        V-->>C: Fail closed
    else Valid scoped key/capability
        K-->>V: MAC verify outcome or scoped key lease
        V->>V: HMAC + freshness policy
        V->>N: Atomic nonce claim after HMAC
        N-->>V: Created / Replay
        V->>B: Verified client identity, method, route, body
        B->>B: Authorization + idempotency
    end
~~~

### 11.1. Common Bypass Points

| Scenario | Risk | Countermeasure |
| --- | --- | --- |
| Gateway has read access to **every client's** secrets | Compromising one gateway leaks all customers | Partition by audience/client/shard, workload policy, and KMS boundary. |
| Backend trusts `X-Verified: true` from the Internet | Bypasses HMAC, secret policy meaningless | Strip incoming identity headers, authenticate gateway→backend, block direct access. |
| Duplicate `X-Key-Id` headers | Gateway and backend pick different key IDs | Reject duplicate security headers at ingress, case-insensitively. |
| Proxy alters raw path/query or body after verification | MAC protects one action, backend executes another | Verify signed method/target/body at a consistent boundary. |
| Secret manager path taken directly from `kid` | Path traversal, privilege crossover | Validate kid, map to internal reference via trusted registry. |
| Service account shared between staging and prod | Staging compromise accesses prod secrets | Separate IAM principals and resource environments. |
| CI job holds root secrets | Build logs/images/developer access leak keys | Use workload identity/ephemeral credentials, never inject prod secrets into builds. |
| KMS outage caught and verification skipped | Authentication bypass during outage | Fail closed and return service error, never “allow by default.” |
| CDN/cache stores sensitive response by URL | Another client sees authenticated data | `Cache-Control: no-store` per policy, business authz per request. |

### 11.2. HTTP/1.1, HTTP/2, and the Signing Contract

HTTP header names are generally case-insensitive, while `X-Key-Id` **values** follow the contract's format. HTTP/2 uses pseudo-headers like `:method` and `:path`; gateways may rewrite paths/queries, hosts, or content encodings. **Access policies cannot fix broken canonicalization**: the verifier must use the exact signed method/raw target/headers/body representation processed by the backend, reject ambiguity, and preserve integrity across hops.

## 12. Auditing, Monitoring, and Human Permissions

A secret access audit record should describe **the access event** without disclosing the secret itself:

~~~json
{
  "event": "secret_use",
  "principal": "workload:payments-verifier-prod",
  "operation": "VERIFY",
  "resourceScope": "prod/payments-api/partner-42",
  "keyId": "key-2026-11",
  "policyVersion": "v17",
  "decision": "ALLOW",
  "requestId": "req-opaque-123"
}
~~~

This JSON is hypothetical telemetry; never record full signatures, sensitive MAC inputs, or raw secrets. Even though key ID is not a secret, it can still be sensitive metadata; limit retention/access per policy. In particular, request IDs must be safe identifiers containing no credentials.

**Monitor:**

- `ALLOW`/`DENY` access by principal, environment, audience, and **bounded-cardinality labels**.
- Grant/revocation edits, secret exports, break-glass usage, key creation/rotation, policy version drift.
- Unknown key ID spikes, wrong audiences, inactive/revoked key attempts, invalid MACs, clock skew, nonce replays.
- KMS/Vault p95/p99 latency, timeouts, throttling, quotas, cache TTLs, key propagation lag.
- Secret scanning events, debug/heap dump permissions, CI pipeline exposure, and image registry access.

### 12.1. Break-Glass Is Not a Permanent Wildcard

Occasionally incident responders need emergency access. The workflow should enforce **MFA, explicit purpose, approval or just-in-time elevation, short duration, session recording/auditing, and automatic revocation**. Never keep a “permanent-admin” credential in code, shared chat, or developer laptops to handle outages.

### 12.2. Never Use Untrusted Input as Metric Labels

An attacker can send a million distinct `X-Key-Id` values. If metrics emit a label `kid=<raw value>`, the system can suffer cardinality/memory explosion and leak metadata. Label by **error category** with bounded cardinality; store detailed trails in secure audit logs when needed.

## 13. Secret Access Policy Test Matrix

The cases in the table are unit/integration requirements. `SecretAccessPolicyExample` tests policy only within a single JVM; real KMS/mTLS/CI/multi-replica behavior must be tested in corresponding environments.

| Case | Setup / action | Expected outcome |
| --- | --- | --- |
| Verifier granted `VERIFY` | Matching workload/environment/audience/client/kid | Can invoke VerifyMac/appropriate lease and verify tags. |
| Signer granted `SIGN` | Creates request using provisioned key | Valid MAC if contract and key are active. |
| Signer calls `VERIFY` API | Holds only SIGN grant | **ACCESS_DENIED** at service policy; note raw-key caveat. |
| Verifier calls `SIGN` | Holds only VERIFY grant | API policy denies; raw key in RAM remains cryptographically able to sign. |
| Analytics job without grant | Self-claims “payments-verifier” over HTTP | No trusted workload identity → **DENY**. |
| Staging calls prod secret | Principal `environment=staging` | **DENY** even if key ID matches. |
| Cross-client | Verifier granted for `partner-42`, request uses `partner-77` | Lookup/permission denies; cannot borrow another client's secret. |
| Cross-audience | Payments key used on admin API | **DENY**, server-controlled audience. |
| Unknown key ID | Valid syntax, but no key record | Reject, no fallback, do not claim nonce. |
| Malformed key ID | `../prod/secret` or CR/LF, oversized | Reject before key store. |
| Key revoked | Record revoked | Reject even if old MAC matches. |
| Key expired/not yet active | Server verify time outside validity window | Reject per key policy. |
| Rotation overlap | Old/new keys active, valid grants | Selects exact signed kid, never tries other keys. |
| Revoke while cache stale | One replica hasn't received new policy | Test catches propagation gap; never promise instant revoke unless architecture guarantees it. |
| Missing secret manager | KMS/Vault timeout | **Fail closed**, never use default key. |
| Key lookup permission denied | Key exists in registry, but workload lacks grant | Returns no key/no verify; generic public error. |
| Provider VerifyMac denied | KMS denies permission despite key existing | Fail closed; no local fallback. |
| Secret export attempt | Support/CI invokes export | Deny and audit. |
| Break-glass expired | Operator uses expired JIT privilege | Deny, session audited. |
| CI logs | Build accidentally prints config/environment | Secret redaction/scan test catches failure; block artifact publish. |
| Heap dump access | Untrusted operator reads verifier heap | Restrict process/OS debug; evaluate raw-key blast radius. |
| Nonce replay | Resends full signed request | HMAC still valid, nonce store rejects. |
| Bad timestamp | Request signed `now-301` with `P=300` | Reject stale even when secret access succeeds. |
| Tampered body/key ID | Modified on the wire after signing | MAC mismatch or lookup failure, no side effects. |
| Gateway header spoofing | Client sends `X-Verified: true` | Header stripped, no permissions granted. |
| Business tenant denied | HMAC/secret policy passes, wrong tenant | **Authorization DENY**; action blocked. |
| Retry new nonce, same business ID | Valid signature and new nonce | HMAC may pass, **idempotency** prevents duplicate side effects. |
| Multi-region policy drift | Key revoked in A, still active in B | Detect, enforce required revoke SLA/consistency. |

### Self-Assessment Questions

1. Why must `X-Key-Id` and `X-Client-Id` never become the workload identity for the secret manager before HMAC verification?
2. Is a service granted `VERIFY` that has loaded a **raw HMAC secret** into RAM genuinely incapable of signing another request?
3. State the difference between `NOT_FOUND`, `ACCESS_DENIED`, and `UNAVAILABLE` during key lookup. Why must none of them lead to “allow”?
4. Why shouldn't `partner-42`'s secret for `prod/payments-api` be shared with `staging/admin-api`?
5. Does a rotation controller necessarily need to read the old secret in order to revoke it or create a new key?
6. If a verifier caches secrets for 24 hours while revocation must take effect within minutes, what conflict arises?
7. What happens if a proxy alters `X-Key-Id` after the client signed the canonical request? Why must key ID be covered by the signature?
8. Do a valid HMAC request, fresh timestamp, and unused nonce guarantee the client may transfer funds from any tenant? Why?
9. When a secret leaks, why are a nonce store and freshness window insufficient?
10. Which data must never appear in secret access audit logs or tracing spans?

## 14. Production Deployment Checklist

- [ ] Establish **trusted workload identities** for client signers, verifiers, gateways, key controllers, CI, and operators; never use HTTP-client-supplied headers as IAM principals.
- [ ] Design **resource scopes** by environment, audience, client ID, key ID, and operation; default **DENY**, explicit grants, no unnecessary wildcards.
- [ ] Separate `SIGN`, `VERIFY`, `PROVISION`, `ROTATE`, `REVOKE`, `READ_METADATA`, and `EXPORT_SECRET` under separation of duties.
- [ ] If separating `SIGN` from the verifier is mandatory, evaluate non-exportable KMS/HSM `VerifyMac` or asymmetric signatures; do not assume raw-key HMAC locks out signing via IAM metadata.
- [ ] Generate HMAC secrets using a CSPRNG with sufficient entropy, scoped per client/audience/environment; never store in source, CI logs, images, URLs, or chat.
- [ ] Provision to clients via authenticated/encrypted channels or an authorized MAC service; never derive internal secret paths directly from client-supplied `kid`.
- [ ] Secret manager authenticates workloads via appropriate IAM/mTLS/OIDC with short-lived credentials; block impersonation and cross-environment access.
- [ ] Look up keys via exact locator **(environment, audience, claimedClientId, keyId)**; check `activeFrom`/`expiresAt`/`revoked`, algorithm, and route policy.
- [ ] Distinguish `NOT_FOUND`, `ACCESS_DENIED`, and `UNAVAILABLE`; **fail closed**, no default keys, no auto-creation, no fallback or scanning all secrets.
- [ ] Bind client ID, key ID, timestamp/nonce, method, raw URI/query, signed headers, and body digest in the canonical request per contract.
- [ ] Full HMAC-SHA-256 tag, strict Base64 decode, `MessageDigest.isEqual`; never share unsynchronized `Mac` instances across requests.
- [ ] Only after HMAC and freshness PASS, atomically claim nonce in a shared store with TTL >= `signedTs+P+margin` or `P+F+margin`, namespace stable across key rotation.
- [ ] Key rotation enforces provision-before-use, overlap, revocation, and rollout consistency; secret/policy caches have TTL/invalidation meeting revoke SLA.
- [ ] Never log/trace raw secrets, raw signatures, sensitive tokens, or sensitive bodies; restrict heap dumps, debuggers, backups, and operational tooling.
- [ ] Monitor IAM DENYs, unexpected secret usage, KMS errors, key lifecycle, permission changes, negative caches, clock drift, and replay metrics without exposing high-cardinality raw IDs.
- [ ] Gateway/backend enforce clear trust boundaries, reject duplicate security headers, strip spoofed identity headers, preserve signed method/target/body, and block direct bypass.
- [ ] After valid authentication, enforce **authorization by tenant/action/resource**, rate limits, and **idempotency for side effects**; secret access never replaces business policy.
- [ ] Maintain IAM/integration tests for signer/verifier/rotation roles, wrong client/audience/environment, unknown/revoked keys, outages, cache/revoke propagation, proxies, replays, and CI/log leaks.

**Conclusion:** **Secret access policy** defines **who can use or manage which shared secret, for what purpose, and within what scope**. HMAC-SHA256, canonical requests, timestamps, and nonces are only trustworthy when key material is provisioned, used, rotated, and revoked under a **least-privilege, deny-by-default, audited, fail-closed** policy. For symmetric HMAC, it is essential to understand that **giving raw secrets to a verifier cryptographically grants MAC generation capability**; non-exportable KMS/HSM or asymmetric signature designs may be required when stricter role separation is needed. Ultimately, **secret access policy** protects key usage permissions, **HMAC authentication** verifies request origin and integrity, and **business authorization** still decides which actions are allowed.
