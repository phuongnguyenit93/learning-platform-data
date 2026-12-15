# Replay Attacker

## 1. Scenario: Valid Signature, Repeated Transaction

A payment service lets partners call an API:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-2026-11
X-Timestamp: <unix-seconds>
X-Nonce: <random-value>
X-Signature: <base64-hmac>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The system uses **HMAC with a shared secret**: the client signs a *canonical request* comprising the HTTP method, URI, headers per the signing contract, and a hash of the body. The server reconstructs the canonical request, looks up the secret matching the client/key, recomputes the HMAC, and verifies the signature.

Suppose the first request was validly signed, processed successfully, and created a payment. If another party obtains an **intact copy** of the request and resends it, the HMAC computation yields the exact same result. When an endpoint performs a side-effecting operation, the repeated request can create duplicate transactions, issue a payout twice, or grant access twice.

This is a **replay attack**: an attacker reuses a previously valid authenticated message to make the system accept it again. The attacker **does not need to know the shared secret** and does not need to break the HMAC algorithm, provided the server checks only the signature without checking request freshness.

Within module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**, this lesson focuses on the replay adversary, threat model assumptions, anti-replay defenses using timestamps/nonces, effects of key rotation and proxies/gateways, and the boundaries between authentication, anti-replay, idempotency, and authorization.

## 2. Defining Scope and Threat Assumptions

### 2.1. Assets to Protect

| Asset / Property | Consequence if Replay Succeeds |
| --- | --- |
| Balances and payment transactions | Duplicate transactions, double payouts |
| Orders, webhooks, event queues | Processing the same business action multiple times |
| User or account state | Repeating order placement, configuration changes, or privilege grants |
| Usage limits and quotas | Misaccounting, excessive resource consumption |
| Audit logs | Difficulty distinguishing the original valid request from replayed copies |
| Service availability | Flooding with captured valid requests |

### 2.2. What Can and Cannot the Attacker Do?

**Assumed capabilities:** the attacker holds one or more complete signed requests, including method, URI, signed headers, body, and signature; they can resend the request to the endpoint over the network. The copy may leak via overly verbose logs, a compromised client machine, an unprotected monitoring system, or an intermediate component with access to request contents. With properly functioning TLS, an ordinary passive network eavesdropper **cannot read intact** HTTPS contents merely by sniffing packets.

**Assumed limitations:** the attacker does not know the shared secret, cannot forge new signatures for altered content, and cannot break HMAC-SHA-256. Modifying *signed* fields invalidates the signature. However, if the signing contract omits a field with business impact, the attacker can combine replay with modifying that field; in that case, the issue also involves **missing integrity binding**.

**Defender's objective:** the server accepts only requests signed by a trusted client, still valid under the time policy, and never used previously within the protected scope. Even if a request passes these checks, the server must still verify whether the client is **authorized to perform the action**.

### 2.3. Trust Boundaries

| Boundary | What the Server May Trust | What the Server Must Verify Itself |
| --- | --- | --- |
| Internet → gateway | Do not trust self-asserted external identity headers | Signature, timestamp, nonce, request size limits |
| Gateway → backend | Trust only information protected and authenticated on the internal channel | Authentication headers set by the gateway; whether the request was altered |
| API instance → nonce store | Consistency required across all instances serving the same principal | Nonce insertion must be atomic with sufficient retention |
| API → business system | Authenticated principal and accepted request | Merchant/resource permissions, idempotency, business rules |

## 3. Anatomy of a Replay Attack

Suppose the system verifies only HMAC. A valid request can be replayed repeatedly without the server noticing.

```mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate Client
    participant A as Attacker
    participant S as API Server
    participant P as Payments
    C->>S: POST /payments + valid HMAC (R1)
    Note over A: Obtains copy of R1 via exposed source
    S->>S: HMAC valid
    S->>P: Create transaction O-42
    P-->>S: Success
    S-->>C: 201 Created
    A->>S: Replay exact R1
    S->>S: HMAC still valid
    S->>P: Create transaction O-42 again
    Note over P: Impact if business layer lacks deduplication
```

**Key point:** the HMAC output does not change when the message and secret are unchanged. HMAC proves *the message was once signed by a holder of the secret*; by itself it does not prove this is the first time the message reached the server. Timestamps and nonces likewise only work when **signed with the request and properly verified by the server**.

### 3.1. Four Variants to Distinguish

1. **Sequential replay:** sending a copy of R1 after R1 has already succeeded. If the server retains no record, it accepts both.
2. **Concurrent replay:** sending R1 to two API instances at the same time. If each instance checks “is nonce absent?” before writing, both may accept due to a *race condition*.
3. **Cross-entry-point replay:** forwarding the copy through a different gateway, region, or endpoint sharing the same key domain. An unsynchronized local nonce store can allow the same request to be processed in multiple places.
4. **Long-lived stored copy replay:** reusing an old request after a long delay. If the server does not check timestamps, or allows a nonce's TTL to expire while the signature is still accepted, old requests can be reused.

A **compromised client shared secret** is a different, more severe threat: the adversary can sign *new* requests with fresh timestamps and nonces. Anti-replay cannot stop an adversary holding the secret; you must revoke and rotate the key, investigate the leak, and restrict client permissions.

## 4. Timestamp Only Bounds Time, Not Single Use

Suppose each request carries `X-Timestamp` as Unix time in **seconds**, and this field is included in the signed data. The server allows a skew of `W = 300` seconds:

```text
acceptTimestamp =
    abs(serverTimeSeconds - signedRequestTimestampSeconds) <= 300
```

When a client signs a request at 10:00:00 UTC, a server with an accurate clock can accept that timestamp from **09:55:00 to 10:05:00 UTC**. A copied request sent at 10:02 still falls within the 5-minute window, even though the original request was processed at 10:00. Therefore:

- **No timestamp:** a signed request can be replayed indefinitely as long as the key remains active and the contract lacks other constraints.
- **Signed timestamp without nonce:** an adversary can still replay repeatedly **within the time window**.
- **Timestamp omitted from the canonical request:** an adversary can alter the timestamp in transit to extend the copy's validity if the server checks only the header value without cryptographic binding.
- **Signed timestamp and signed nonce:** the system now has enough information to detect copies, provided it also uses a **shared nonce store and atomic operations**.

The server must reject timestamps that are both too old **and too far in the future**, use the exact agreed unit (seconds/milliseconds), synchronize clocks against a trusted source, enforce length/type bounds, and prevent integer overflow. Unstable clocks risk both accepting stale requests and rejecting legitimate clients.

## 5. Nonce: Detecting Whether a Request Has Already Been Used

A **nonce** is a value generated fresh for each request signature and never reused within the authenticated client's scope. Use a cryptographically secure random number generator (*CSPRNG*) with sufficient entropy, such as 128 bits:

```java
import java.security.SecureRandom;
import java.util.Base64;

public class NonceFactory {
    private static final SecureRandom RNG = new SecureRandom();

    public static String newNonce() {
        byte[] random = new byte[16]; // 128 bits
        RNG.nextBytes(random);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(random);
    }
}
```

`newNonce()` is called when **signing a new request**. Never reuse a previous request's nonce even if that request timed out. For anti-replay purposes, a nonce does not need to be encrypted or hidden from an adversary; it must be unpredictable, collision-resistant, and **bound by HMAC** so it cannot be altered in transit.

The server records usage under a key such as:

```text
replayKey = "hmac:nonce:" + authenticatedClientId + ":" + signedNonce
```

`authenticatedClientId` must be the identity authenticated via HMAC, not an unverified header value. The design should use a unified nonce namespace per client even across key rotations, unless the contract strictly specifies otherwise. You may hash the nonce before storing it to reduce exposure in logs/datastores.

### 5.1. Why “Check Then Insert” Is Insufficient

Incorrect flow when two API instances run concurrently:

```text
Instance A: does nonce exist? → no
Instance B: does nonce exist? → no
Instance A: write nonce → success
Instance B: write nonce → success
=> Both A and B process the request
```

The server needs a single operation meaning **“insert nonce only if absent”** (*atomic insert-if-absent*), such as the Redis command:

```redis
SET hmac:nonce:client-42:abc123 1 NX EX 600
```

This is an illustrative command: `NX` writes only when the key does not exist; `EX` sets the TTL in seconds. In production, compute the TTL from the timestamp acceptance window and ensure all nodes/regions perform nonce writes against a store providing the **required consistency guarantees**. Redis deployed across regions with asynchronous replication may not suffice to block concurrent requests sent simultaneously to different regions.

If the nonce write reports “already exists”, the system rejects the request even though the HMAC signature is valid.

### 5.2. Computing TTL from the Latest Acceptable Time

A common mistake is defaulting nonce retention to exactly 300 seconds because the timestamp window is ±300 seconds. Suppose a request carries timestamp **10:00**, is accepted early by a server whose clock reads 09:55, and the nonce is stored until 10:00. By 10:02, the timestamp is still valid yet the nonce has vanished: a copy can slip through.

Under the rule `abs(now - timestamp) <= W`, at acceptance time `now`, the latest time the timestamp can still be accepted is:

```text
expiresAt = signedTimestamp + W
requiredRetention = max(0, expiresAt - now) + safetyMargin
```

For example, at the earliest acceptance (`now = 09:55`, `timestamp = 10:00`, `W = 300 s`), the nonce must be retained at least until around **10:05**, which is nearly **600 seconds** from write time, plus a safety margin for clock drift and expiration granularity. You may pick a suitably conservative TTL to reduce complexity, but **a nonce must never expire while its timestamp is still acceptable**.

Do not use an infinite TTL: the nonce store will grow unboundedly with traffic. Selecting `W`, TTL, request rate, record size, and quota limits is part of operational design. If multiple clocks may drift relative to one another, add a safety margin and monitor clock synchronization.

## 6. Binding Timestamp and Nonce into the Exact Canonical Request

Both sides must share a **deterministic signing contract specifying the exact bytes** fed into the HMAC. An illustrative example includes:

```text
HMAC-SHA256-V1
POST
/v1/payments
merchantId=m-42
client-42
key-2026-11
1795856400
K8nkZ3yHdRfANbgpAqv3AA
<sha256-hex-of-body>
```

This example contract covers version, method, public path, normalized query, client ID, key ID, Unix timestamp (seconds), nonce, and SHA-256 of the **body bytes**. Values shown are illustrative; production implementations must specify the path/query canonicalization algorithm, ordering and encoding, and body handling. If `Content-Type` affects body parsing or business routing, protect it under the contract as well.

```text
signature = Base64(HMAC-SHA256(sharedSecret, UTF8(canonicalRequest)))
```

Suppose an attacker swaps an old nonce for a new one or replaces an expired timestamp with the current time. Because timestamp and nonce are **signed components**, the server builds a different canonical request and the old signature no longer matches. If method, endpoint, merchant ID, or body changes and they are bound into the HMAC, the old signature also becomes invalid.

This leads to two additional requirements:

- Do not omit any field that can alter the **meaning of the action**; an unsigned query parameter or header can be modified even if the server checks replays properly.
- Do not verify the signature on one representation while executing business logic on another. Gateway path rewrites, query normalization, body decompression, or JSON parse/re-serialization can introduce divergence; fix the verification boundary and canonical byte extraction on both client and server.

## 7. Server-Side Verification Flow Against Replay

A safe flow for requests with side effects:

1. **Validate structure and input bounds:** valid method/route, body and header sizes within limits, Base64-formatted signature, numeric timestamp, nonce matching allowed character set and length.
2. **Identify candidate client/key:** use `clientId` and `keyId` to look up configuration. Use only keys belonging to that client and currently active; at this stage the identity is still **unauthenticated**.
3. **Check time:** reject timestamps too old or too far in the future; interpret using the same unit, timezone, and policy.
4. **Reconstruct canonical request:** extract the actual received method, URI, headers, and body per the contract. Never trust a body hash merely because the client sent one.
5. **Verify HMAC signature:** compute the HMAC with the candidate secret and compare byte values in a way that mitigates timing leaks. If invalid, do not record the nonce.
6. **Claim nonce atomically:** record only if absent within the client scope; TTL persists at least until the timestamp is no longer acceptable.
7. **Authorize and execute business logic:** verify the client is permitted to act on the merchant/resource; apply idempotency and business-specific checks.

```mermaid
flowchart TD
    A[Receive HTTP request] --> B{Input and client/key valid?}
    B -- No --> X[Reject]
    B -- Yes --> C{Timestamp within window?}
    C -- No --> X
    C -- Yes --> D[Reconstruct canonical request]
    D --> E{HMAC matches?}
    E -- No --> X
    E -- Yes --> F{Atomic nonce write succeeds?}
    F -- No, nonce already exists --> Y[Reject replay]
    F -- Nonce store error --> Z[Fail closed / pause processing]
    F -- Yes --> G{Client authorized?}
    G -- No --> X
    G -- Yes --> H[Check idempotency and business logic]
    H --> I[Execute or return corresponding result]
```

**Never record or reserve a nonce before verifying the HMAC:** an actor without the secret could send forged requests with predictable or observed nonces to occupy the real client's nonces (*nonce poisoning*). If the nonce store goes down, never silently skip anti-replay for sensitive transactions. Return a temporary error, log the incident, and restore service per operational policy.

In code, the nonce storage interface can explicitly express atomicity:

```java
interface ReplayStore {
    /**
     * Returns true when the nonce is recorded for the first time; false when it already exists.
     * Throws an error if the nonce store cannot guarantee the operation.
     */
    boolean insertIfAbsent(String clientId, String nonce,
                           long retentionSeconds);
}
```

Implementations of this interface must use genuinely atomic operations and guarantee consistency across nodes serving the same protection domain. This is a design contract, not yet a complete anti-replay system.

## 8. How Replay Differs from Retries and Idempotency

A legitimate client may hit a timeout after sending a payment command: it does not know whether the server created the transaction. The system must allow the client to **retry safely**, without treating a copied old request as a new one.

| Mechanism | Question Solved | Typical Key Used |
| --- | --- | --- |
| HMAC authentication | Who knows the secret, and was signed content altered? | Client/key + canonical request |
| Timestamp | Is the request still within the time window? | Signed timestamp |
| Nonce / anti-replay | Has this signed request already been accepted? | Authenticated client + nonce |
| Idempotency | Should one business intent produce side effects a second time? | Client + idempotency key or business ID |
| Authorization | Is the client allowed to perform this action? | Principal + permissions + resource |

Example of a payment with `Idempotency-Key: payment-O-42` protected by HMAC:

1. Client signs the first request with `nonce=N1`, timestamp `T1`, and idempotency key `payment-O-42`.
2. Server verifies, records `N1`, executes the transaction; the response may be lost.
3. Client retries with a new timestamp `T2`, a **new nonce `N2`**, a new HMAC signature, while **keeping the same idempotency key** and payload per the contract.
4. The anti-replay layer accepts that `N2` has not been used; the idempotency layer returns the original transaction result or handles the in-progress state, instead of creating a second transaction.

If a retry reuses the **exact N1 request**, the anti-replay layer rightly rejects it. If a retry is freshly signed with N2 yet the system **lacks idempotency**, the payment can be created twice even though anti-replay worked perfectly. For webhooks, also use an event identifier key (such as an authenticated event ID) to handle legitimate redeliveries of the same event.

Idempotency enforcement must also be atomic at the business boundary; checking “does ID exist?” and writing later suffers from the same race condition as a nonce store. The TTL of idempotency records follows business rules and may be much longer than the anti-replay window.

## 9. Specific Risks with Gateways, Multiple Instances, and Key Rotation

### 9.1. Multiple API Instances or Regions

A nonce store kept only in each instance's RAM cannot stop the same request from hitting two different instances concurrently. If the system serves multiple independent regions, determine which data domain requires global anti-replay and choose a store offering the necessary guarantees. Asynchronous cross-region replication can allow two regions to both “insert for the first time” during a brief window.

The design must also survive instance restarts, autoscaling, and failovers. Losing accepted nonces while their timestamps remain valid allows old requests to be replayed.

### 9.2. Proxies and Gateways Modifying Requests

If the client signs `POST /api/payments` while the gateway rewrites it to `POST /internal/payments`, the backend cannot arbitrarily compute HMAC over the rewritten path. Agree on the **original canonical URI** or verify HMAC at the gateway and forward the authenticated identity over a trusted internal channel. Headers such as `X-Authenticated-Client` supplied directly by external internet clients must be stripped/overwritten at the trust boundary.

Test trailing `/` slashes, percent-encoding, query ordering and duplicate parameters, duplicate/case-varied headers, transfer-encoding conversions, compressed/decompressed bodies, and JSON parse/re-serialization. If gateway routing puts requests into different nonce scopes by path, a re-routed request could evade replay checks; deduplication scope must be clearly defined in the design.

### 9.3. Shared Secret Lifecycle

`keyId` allows the server to select the currently active secret version. During key rotation, both old and new keys may be temporarily accepted, yet all key versions for the **same client** should follow a compatible anti-replay policy. Do not wipe the nonce store on key rotation by default; as long as an old key is accepted, copies signed with it remain valid within the time window.

When a secret is compromised, an attacker can generate requests with fresh nonces and timestamps: **revoke the key promptly as warranted by incident severity**, issue a replacement key, and audit permission scope. Anti-replay only blocks reuse of old requests; it cannot stop someone who holds signing authority from creating new ones.

## 10. Scenario-Based Risk Assessment

When analyzing an endpoint, ask: *Where could an adversary obtain a signed copy? What data must they retain to replay it? How long does the time window remain open? When repeated, how does business state change? Which system decides whether the request is seen for the first time?*

| Scenario | Weakness | Consequence | Control Direction |
| --- | --- | --- | --- |
| HMAC-signed payment POST without nonce | Signature can be reused multiple times | Duplicate transactions | Timestamp + nonce + shared store + idempotency |
| ±5 min timestamp without nonce storage | Multiple copies accepted within 5 minutes | Rapid repeated actions | Atomic nonce recording |
| Nonce stored for 5 min while request remains valid up to 10 min after early receipt | TTL too short | Replay after nonce key expires | Retain through full timestamp lifetime |
| Two independent backends read then write nonce | Race condition | Both process request | Atomic insert-if-absent |
| Nonce stored in per-backend memory | No shared scope | Replay across another node | Shared store with sufficient consistency |
| Gateway authenticates and forwards unprotected identity header | Trust boundary bypassed | Principal spoofing | Strip/overwrite header, secure internal channel |
| Payment retry with new nonce without idempotency | Confusing anti-replay with business deduplication | Two valid payments created | Business idempotency key |
| Shared secret exposed | Adversary can sign new requests | Continuous spoofing | Revoke and rotate key, restrict permissions |

No single severity score fits every API. Replay on a read-only endpoint typically carries a different impact than on money transfers, device activation, or permission updates. Prioritize controls based on side effects, likelihood of an adversary obtaining copies, validity duration, and infrastructure distribution.

## 11. Essential Replay Test Suite

Prepare a test client with its own secret and a sandbox endpoint that records how many times business logic executes. Before testing, agree on the signing contract covering method, URI, signed headers, body/hash, client ID, key ID, timestamp, and nonce. Run tests only in authorized environments.

| Scenario | Execution | Expected Result |
| --- | --- | --- |
| First valid request | Sign and send request with current timestamp, fresh nonce | Passes authentication and anti-replay, proceeds to authorization |
| Sequential replay | Resend identical method, URI, headers, body, signature after success | Second attempt detected as replay, no further execution |
| Concurrent replay | Send same request to two instances simultaneously | At most one accepted via atomic nonce mechanism |
| Cross-gateway/region replay | Resend copy through two entry points in the same protection domain | No double processing |
| Expired timestamp | Sign request with timestamp older than allowed window | Rejected even with valid HMAC |
| Far-future timestamp | Sign request beyond future skew limit | Rejected |
| Nonce tampered in transit | Keep signature, alter nonce | HMAC mismatch |
| Timestamp tampered in transit | Keep signature, alter timestamp | HMAC mismatch |
| Tampered body, method, URI, or signed header | Keep old signature | HMAC mismatch |
| Request signed with revoked key | Reuse request with still-valid timestamp | Rejected because key is no longer active |
| Nonce store failure | Simulate store timeout/disconnect | Sensitive business logic does not execute when anti-replay is unverified |
| Valid client retry | Sign new request, new nonce, same idempotency key | Does not produce a second side effect |
| Unauthorized client | Valid HMAC and nonce, accessing another merchant | Authentication may pass, authorization denies |
| Same JSON, different bytes | Sign body A, substitute serialization B | Rejected if contract signs raw body/byte hash |
| Early nonce TTL expiration | Simulate future timestamp still valid past default TTL | Misconfiguration detected and retention duration fixed |

When monitoring the system, categorize metrics: `invalid_signature`, `stale_timestamp`, `future_timestamp`, `duplicate_nonce`, `key_revoked`, `replay_store_error`. Logs should include request ID, authenticated client ID, and error code while **never logging secrets, verbatim signatures, or sensitive bodies**. Spikes in `duplicate_nonce` may indicate an attack, broken SDK retry logic, or network issues; combine context before drawing conclusions.

## 12. Analytical Exercise

Suppose a system accepts timestamps skewed by at most 5 minutes and retains nonces for exactly 5 minutes from first acceptance. The client uses timestamp `10:00:00`; server 1 receives the request at `09:55:00`, and server 2 receives a copy at `10:02:00`.

1. Is the timestamp valid on both receipts? Why?
2. If the nonce store deletes the record at exactly `10:00:00`, can the copy at `10:02:00` be accepted?
3. To block copies throughout the entire valid timestamp window, at least until when must the nonce persist?
4. If both servers receive the copy simultaneously at `09:55:00`, does a separate `check` then `insert` guarantee only one request is processed?
5. If the client sends a completely new request with a fresh nonce and valid HMAC yet reuses `orderId`, which layer must decide whether to create another transaction?

**Answer hints:** (1) Yes, both fall within 09:55–10:05; (2) Yes, if the nonce is gone and no other constraint exists; (3) At least past 10:05 with a suitable safety margin; (4) No, atomic writes and a shared store are required; (5) Idempotency/business rules, after authentication and authorization.

## 13. Threat Model Conclusion

A **valid HMAC signature does not mean a request is fresh**. When an attacker possesses a copy of a signed HTTP request, they can replay it without knowing the shared secret. A signed timestamp shortens the replay window; a signed nonce paired with a **consistent, atomic-write nonce store and sufficient TTL** is what detects duplicates within that window. Alongside this, idempotency protects business effects during legitimate client retries, key rotation limits exposure when keys leak, proxies/gateways must preserve a consistent canonical request contract, and authorization still runs after authentication.
