# Timestamp, Clock Skew, Nonces, and Replay Detection

## 1. A Valid SOAP Request Can Still Be a Replayed Request

Suppose a **Spring Web Services (Spring-WS)** application receives a payment request `SubmitPaymentRequest`. The sender is authenticated, the XML passes XSD, the SOAP Body carries a valid digital signature, and the connection uses HTTPS. An attacker or a compromised intermediary captures the valid message and resends it verbatim shortly afterward.

If the server verifies only the signature and payload, it may execute **the exact same payment twice**. A digital signature proves the data was not altered and belongs to an accepted signing key; **it does not prove this is the first time the message has been processed**.

WS-Security partially solves this problem with the following mechanisms:

- **`wsu:Timestamp`**: defines the time interval during which a message is considered fresh.
- **`wsse:Nonce`**: a single-use random value, commonly placed inside `wsse:UsernameToken`.
- **`wsu:Created` of UsernameToken**: binds timing metadata to the token and, with `PasswordDigest`, participates in digest calculation.
- **Replay cache**: records identifiers of seen tokens/messages and rejects repeats within the protected window.
- **Time and clock-synchronization policies**: bound clock skew across clients, servers, and cluster nodes.

These mechanisms **do not replace** identity authentication, authorization, signature protection, TLS/mTLS, or **business-layer idempotency**.

Within the **WS-Security** chapter of the `SPRING_WEB_SERVICES` module, this lesson focuses on applying timestamps, clock skew, nonces, and replay detection when building **contract-first** SOAP services and clients with XSD/WSDL, JAXB, endpoints, interceptors, SOAP Faults, certificates, and enterprise interoperability testing.

### 1.1. Learning Objectives

After this lesson, you should be able to:

1. Read `wsu:Timestamp` with `Created` and `Expires` inside a SOAP Security Header.
2. Distinguish **validity lifetime**, **clock skew**, and **replay cache retention windows**.
3. Understand nonces and `PasswordDigest` in `UsernameToken`; avoid confusing nonces with passwords, signatures, or business transaction IDs.
4. Configure WS-Security checks via `Wss4jSecurityInterceptor` while recognizing API/version constraints.
5. Design a replay cache with **atomic insert-if-absent** semantics that works across multiple instances.
6. Diagnose SOAP Faults caused by expired timestamps, duplicate nonces, or clock drift.
7. Test time boundaries, concurrency, retries, failovers, and interoperability across two SOAP stacks.

**Core message:** verifying "the message is fresh" and verifying "the message has never been seen before" are **two different problems**; preventing replay requires solving both.

## 2. Threat Model: Where Can an Attacker Replay?

~~~mermaid
sequenceDiagram
    participant C as SOAP Client
    participant G as Gateway
    participant S as Spring-WS Server
    participant A as Attacker / compromised component
    C->>G: Request R (Timestamp, Nonce, Signature)
    G->>S: R
    S-->>C: Success response
    A->>S: Replays exact request R
    Note over S: Signature may still be valid
    S-->>A: Must reject if token/message already used
~~~

A valid message can be replayed by any component that observes it, unprotected log systems, a compromised client, or even the legitimate client retrying after a timeout. Thus, **replay** does not necessarily mean the attacker knows the password or private key.

| Threat | How does a signature help? | How does a Timestamp help? | How does a replay cache help? |
| --- | --- | --- | --- |
| Modifying `amount` in SOAP Body | Detects change **if Body is signed** | Not directly | Not directly |
| Resending exact request within 20 seconds | Signature remains valid | Request is still fresh | **Detects duplicate** if key is stored |
| Replaying message hours later | Signature may still be valid | **Rejects as expired** | Key retention may have already expired |
| Setting `Created` far in the future | Does not help unless timestamp is signed/protected | **Limits future skew** | Does not replace time checks |
| Dropping response so client retries | Signature cannot tell if already committed | Both attempts may still be fresh | May reject duplicate request; business still needs reconciliation |
| Client generates a new nonce to resend same command | Signature remains valid | Times are both valid | **Nonce cache does not recognize duplicate business command** |

### 2.1. Two Deduplication Layers Must Coexist

~~~text
Message security layer:
  username + nonce / signature value / message ID per profile
  -> Detects token/message reuse within the time window

Business layer:
  tenant + paymentRequestId (idempotency key)
  -> Prevents the same business intent from committing twice
~~~

**The replay cache** protects the security exchange. **The idempotency key** protects business semantics. If a client retries the same operation with a **fresh** valid nonce, the replay cache allows it through, and the payment service must recognize that `paymentRequestId` was already processed.

## 3. WS-Security Header: Where Do Timestamp and UsernameToken Live?

WS-Security places security structures inside the **SOAP Header**, never inside the business XSD payload. The example below uses SOAP 1.1 and the WS-Security UsernameToken Profile:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:p="urn:example:payments:v1">

    <soap:Header>
        <wsse:Security soap:mustUnderstand="1">
            <wsu:Timestamp wsu:Id="TS-1001">
                <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
                <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
            </wsu:Timestamp>

            <wsse:UsernameToken wsu:Id="UT-1001">
                <wsse:Username>integration-client</wsse:Username>
                <wsse:Password
                    Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">BASE64_DIGEST_EXAMPLE</wsse:Password>
                <wsse:Nonce
                    EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">BASE64_NONCE_EXAMPLE</wsse:Nonce>
                <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
            </wsse:UsernameToken>
        </wsse:Security>
    </soap:Header>

    <soap:Body>
        <p:SubmitPaymentRequest>
            <p:paymentRequestId>PAY-1001</p:paymentRequestId>
            <p:amount>250000</p:amount>
            <p:currency>VND</p:currency>
        </p:SubmitPaymentRequest>
    </soap:Body>
</soap:Envelope>
~~~

**Warning:** `BASE64_DIGEST_EXAMPLE` and `BASE64_NONCE_EXAMPLE` are placeholders, **not real Base64**; this XML illustrates structural placement, **not a sendable secure request**. The example also intentionally omits `ds:Signature`; if policy requires protecting Body/Timestamp, the client must sign those parts.

### 3.1. Two `Created` Elements Can Coexist

The example shows:

- `wsu:Timestamp/wsu:Created`: start time for **message timestamp** age calculation.
- `wsse:UsernameToken/wsu:Created`: creation time of the **UsernameToken**; participates in `PasswordDigest` when using digest mode.

They may carry the same value, yet **are not the same element**. Validator configuration must explicitly govern both standalone timestamp checks and UsernameToken checks per policy. Never delete one `Created` merely because "there is already a Created in the Header."

### 3.2. Namespaces Determine Meaning

WS-Security uses standard OASIS namespaces:

| Example prefix | Namespace | Role |
| --- | --- | --- |
| `soap` | `http://schemas.xmlsoap.org/soap/envelope/` | SOAP 1.1 Envelope |
| `wsse` | `.../oasis-200401-wss-wssecurity-secext-1.0.xsd` | Security, UsernameToken, Nonce |
| `wsu` | `.../oasis-200401-wss-wssecurity-utility-1.0.xsd` | Timestamp, Created, Expires, and ID |
| `p` | `urn:example:payments:v1` | Business payload from XSD |

`wsse`/`wsu` prefixes are just XML aliases. When testing, compare **namespace URI + local name** instead of requiring a fixed prefix.

## 4. `wsu:Timestamp`: Definition and Role

A message may carry:

~~~xml
<wsu:Timestamp
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    wsu:Id="TS-1001">
    <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
    <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
</wsu:Timestamp>
~~~

Meanings:

- **`Created`**: message creation time according to the sender's clock.
- **`Expires`**: message expiration time per declared timing metadata.
- **`wsu:Id`**: XML ID for referencing the Timestamp, commonly needed when signing this element.

Upon receiving the message at `2026-11-27T02:01:30Z`, a policy with an appropriate lifetime can pass the freshness check—**provided the timestamp is verified as required and all other policy checks pass**.

### 4.1. Timestamp Is Not a Signature

A timestamp alone is merely **declared timing metadata**. If anyone can alter `Created` or `Expires` and the server still trusts it, a replayer can simply **push the timestamps forward**.

For exchanges requiring message integrity, configure a WS-Security signature covering `wsu:Timestamp` and all SOAP parts needing protection, or use a mutually agreed protection/trust mechanism per profile. **Never check timestamp strings alone and assume security.**

TLS provides channel confidentiality and peer authentication per connection, yet does not replace end-to-end signatures when messages cross intermediaries or store-and-forward queues.

### 4.2. Why `Expires` Cannot Be Trusted Unconditionally

A client must not be allowed to declare itself valid until tomorrow simply via:

~~~xml
<wsu:Expires>2026-11-28T02:00:00Z</wsu:Expires>
~~~

The server must also enforce **a server-configured maximum age limit**. `Expires` may need to stay within contract bounds and must follow `Created` chronologically; some profiles also cap maximum duration. Never write just `now.isBefore(expires)` and accept.

### 4.3. Freshness Differs from Replay Detection

Two identical requests can both carry:

~~~text
Created = 02:00:00
Expires = 02:05:00
Now     = 02:01:00
~~~

**Both are fresh** by timestamp, yet the second is a replay that must be caught by an independent cache/ID/signature-replay policy. That is why timestamps cannot stop replays inside the permitted window.

## 5. Clock Skew and Future Time Limits

Servers are never perfectly synchronized. For example:

~~~text
Client clock:  02:00:45 UTC
Server clock:  02:00:10 UTC
Difference:    client is 35 seconds ahead of server
~~~

If the server rejects every `Created > now`, legitimate clients will be blocked by minor clock drift. Therefore, WS-Security validators commonly allow a **future tolerance** for Created timestamps.

Definitions:

- `t_server`: UTC clock at the receiver.
- `t_created`: `Created` in the message.
- `t_expires`: `Expires` if present.
- `TTL`: maximum age from `Created` allowed by the server.
- `FUTURE_SKEW`: how far ahead of the server clock `Created` may be.

An **illustrative validation model**:

~~~text
created <= server_now + FUTURE_SKEW
server_now - created <= TTL
expires > server_now                 (when Expires is required)
expires > created                    (when both are present)
duration from Created to Expires does not exceed server policy
~~~

**This is policy pseudocode**, not a verbatim copy of WSS4J's internal algorithm. WSS4J exposes version-specific options for `Timestamp` and `UsernameToken`; verify exact inclusive/exclusive boundaries, Expires enforcement, and mandatory timestamp behavior through tests.

### 5.1. Example Time Window Selection

Suppose a system chooses:

~~~text
TTL                   = 300 seconds
FUTURE_SKEW           = 60 seconds
Timestamp Created     = 2026-11-27T02:00:00Z
Timestamp Expires     = 2026-11-27T02:05:00Z
Arrival time          = 2026-11-27T02:01:30Z
~~~

Here message age is 90 seconds—**within the 300-second limit**. Since `Expires` is after arrival time, time validation passes if all other policy rules succeed.

The values **300 and 60 seconds are illustrative only**, not mandatory Spring-WS settings or universal defaults.

### 5.2. Four Distinct Scenarios

| Server arrival time | `Created` | `Expires` | Illustrative classification |
| --- | --- | --- | --- |
| 02:01:30 | 02:00:00 | 02:05:00 | Freshness potentially valid |
| 02:06:00 | 02:00:00 | 02:05:00 | Expired |
| 02:08:00 | 02:00:00 | 02:30:00 | Exceeds `TTL=300s` even though Expires is far ahead |
| 02:00:00 | 02:01:30 | 02:06:30 | Created 90s in the future, exceeding `FUTURE_SKEW=60s` |

The table assumes all times share the same UTC date and excludes signature/nonce checks. Specific policies may also cap `Expires - Created` and impose custom rules.

### 5.3. Why Not Set a Huge Clock Skew?

Allowing `Created` 30 minutes in the future just to "silence staging errors" widens the acceptance window for anomalous messages. That forces longer retention of replay identifiers and increases risk exposure.

Better approach:

1. Synchronize clocks across all nodes using a managed time service (e.g., secured NTP).
2. Monitor clock offset and alert on threshold breaches.
3. Choose skew based on **measured drift and controlled latency**, not an arbitrary huge constant.
4. Standardize UTC/time-zone handling for XML timestamps.
5. Test exact boundary instants, not just happy paths.

Recurring clock-skew failures must never be hidden by **disabling timestamp validation**.

## 6. `UsernameToken`, Nonces, and `PasswordDigest`

A `UsernameToken` typically contains:

~~~xml
<wsse:UsernameToken
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
    <wsse:Username>integration-client</wsse:Username>
    <wsse:Password
        Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">DIGEST_BASE64</wsse:Password>
    <wsse:Nonce
        EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">NONCE_BASE64</wsse:Nonce>
    <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
</wsse:UsernameToken>
~~~

`Username` identifies the account, `Nonce` is a Base64-encoded random byte sequence, `Created` records token creation time, and `PasswordDigest` combines nonce and timestamp to reduce the risk of transmitting readable passwords.

### 6.1. Nonce Is a Single-Use Value

A nonce should be:

- Generated via a cryptographic random number generator (**CSPRNG**).
- High enough in entropy, such as **16 or 32 random bytes** per security profile.
- Never reused within a protected replay window.
- Compared as **decoded bytes or a properly canonicalized representation**, avoiding treating two Base64 encodings differently.
- Never logged arbitrarily alongside UsernameTokens, password digests, or sensitive payloads.

**A nonce does not have to be secret to be useful**, yet it must be unpredictable and verified by the server as **unseen**. A random nonce without a replay cache only makes messages look different—it does not stop exact replays.

### 6.2. `PasswordDigest` Formula in the UsernameToken Profile

For the UsernameToken Profile using `PasswordDigest`, the conceptual formula is:

\[
\text{PasswordDigest} =
\operatorname{Base64}\left(
\operatorname{SHA1}(
\text{NonceBytes}\,\|\,\text{CreatedUTF8}\,\|\,\text{PasswordBytes}
)\right)
\]

Where `NonceBytes` is the **Base64-decoded bytes**, `CreatedUTF8` is the bytes of the exact timestamp text sent, and `PasswordBytes` follows profile/implementation rules. `||` means byte concatenation, not logical OR.

**Security note:** SHA-1 appears because of **legacy interoperability rules in UsernameToken PasswordDigest**, not as a recommendation to hash DB passwords or create new digital signatures with SHA-1. Adopting UsernameToken requires evaluating interoperability needs, TLS, shared secrets, and modern auth policies.

### 6.3. `PasswordDigest` Does Not Sign the SOAP Body

An attacker lacking the password cannot easily forge a fresh valid digest token; nevertheless, the digest **does not bind SOAP Body content**. If your threat model requires protecting `amount`, `accountId`, or `paymentRequestId`, enforce a WS-Security digital signature over the right signed parts or an equivalent policy control.

Some systems use X.509 certificates and XML Signatures instead of or alongside UsernameToken. Even then, replay detection remains essential: **a valid signature on an old request can still be replayed**.

### 6.4. Nonces and `wsu:Id` Are Not the Same

| Value | Role |
| --- | --- |
| `wsse:Nonce` | Random token bytes; usable as a replay key |
| `wsu:Id` of `UsernameToken` or `Timestamp` | XML ID to reference an element, typically for signing |
| `wsa:MessageID` | WS-Addressing correlation/relationship |
| `paymentRequestId` | Business identifier key to prevent duplicate processing |

Never use `wsu:Id="UT-1"` in place of a random nonce. `wsa:MessageID` only serves anti-replay if it is **authenticated, stored/queried, and governed by an explicit policy**; merely having a MessageID header is insufficient.

## 7. Generating Nonces Properly on the Client

When using a WS-Security library like WSS4J, let **the security library generate UsernameToken/Nonce**, set Created, and compute PasswordDigest per profile. Avoid hand-computing digests or manipulating XML Headers unnecessarily.

To understand how a nonce is generated, here is a standalone Java example:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class NonceExample {
    private static final SecureRandom RANDOM =
            new SecureRandom();

    public static String newNonceBase64() {
        byte[] bytes = new byte[16]; // 128 bits
        RANDOM.nextBytes(bytes);
        return Base64.getEncoder().encodeToString(bytes);
    }
}
~~~

**Scope limit:** this function only illustrates nonce generation. It does not build `UsernameToken`, `PasswordDigest`, Timestamp, signatures, or replay caches and is not a complete SOAP security implementation. Never inject values from this snippet manually into signed XML outside WSS4J's ordering pipeline.

### 7.1. Nonce Generation Mistakes

| Practice | Why it fails |
| --- | --- |
| `nonce = "123456"` | Predictable and reused |
| `nonce = System.currentTimeMillis()` | Predictable and collides under concurrency |
| `new Random().nextBytes(...)` | Not designed for cryptographic security |
| `nonce = username + date` | Deterministic, lacks required entropy |
| Generating one nonce at app startup | Every request reuses the same nonce |
| Generating a new nonce on **business retries** | Security-valid, yet does not replace business idempotency |
| Allowing arbitrary huge nonce byte lengths | Can cause memory/cache and parser DoS |

When a client generates a fresh nonce on a retry after a timeout, the server's security layer will accept it as a fresh UsernameToken. **Never rely on the nonce cache as your sole defense against double payments.**

### 7.2. Base64 Is Encoding, Not Encryption

`wsse:Nonce` is typically Base64-encoded to represent bytes in XML; anyone reading the Header can decode it. Therefore:

- Never use a nonce as a password or access token.
- Never embed sensitive data inside a nonce.
- Enforce length and format limits when parsing Base64.
- Compare **nonce bytes or a canonical representation** when building replay keys.
- Avoid comparing uncanonicalized Base64 literals if profiles allow equivalent encodings.

## 8. Replay Cache: Detecting Previously Used Nonces

A replay cache stores **verified and accepted token or message identifiers** for a retention period. When a new request carries a nonce already seen under the same principal/policy scope, the server rejects it as a replay.

~~~mermaid
flowchart TD
    A["SOAP request"] --> B["Check XML/WS-Security actions"]
    B --> C["Authenticate credentials, signatures"]
    C --> D["Check Timestamp/Created freshness"]
    D --> E["Normalize principal + nonce"]
    E --> F{"Atomic reserve replay key"}
    F -- "Unseen" --> G["Store key with safe TTL"]
    G --> H["Proceed to authorization/endpoint"]
    F -- "Already seen" --> I["Reject replayed request"]
~~~

This is a **security model**, not a fixed callback diagram for every WSS4J release. Actual validation and replay caching may happen inside the security interceptor. Crucially, **trust principal/nonce only after authentication** and enforce **zero race conditions** between check and insert.

### 8.1. What Should a Replay Key Contain?

A UsernameToken policy can use a conceptual key:

~~~text
replay-key = hash("wsse-username-token" || authenticated-principal || nonce-bytes)
~~~

Design notes:

- **Authenticated principal**, not an unverified `Username` string.
- Properly parsed/canonicalized **nonce bytes**.
- **Key namespace**, preventing collisions with signature or WS-Addressing caches.
- **Bounded key size** and cardinality limits.
- **Never store raw UsernameTokens/passwords** in visible keys or logs.

Some profiles also require token type, key identifier, issuer, or extra attributes. However, **never arbitrarily add `Created` into the key**: if the same nonce is replayed with a different `Created`, policy may still need to treat it as nonce reuse and reject it.

### 8.2. Key Reservation Must Be Atomic

Wrong:

~~~java
if (!cache.contains(key)) {
    cache.put(key, expiresAt);
    processPayment();
}
~~~

Two concurrent requests on the same node can both observe the key absent before either writes it. Across multiple nodes, the window is even wider.

Require an **atomic test-and-insert** operation:

~~~text
tryReserve(key, expiresAt):
  atomically insert key IF ABSENT
  return true  -> first request
  return false -> duplicate, reject
~~~

With Redis, the common primitive is `SET key value NX EX seconds` (or an equivalent atomic-with-expiry command). **Never split GET and SET into two commands.** The Redis command alone is only part of the solution: manage replication/failover, partitioning, connection security, and unavailable-cache policies too.

### 8.3. Cache TTL Must Cover the Entire Acceptance Window

A subtle bug occurs when a message is accepted near the **early future-skew boundary**, while its replay key is retained only for `TTL` starting from arrival time.

Suppose:

~~~text
Created = 02:00:00
FUTURE_SKEW = 60s
TTL = 300s
Earliest acceptable send time: 01:59:00
Latest acceptable send time: around 02:05:00
~~~

The validity window spans **360 seconds**. If the cache keeps the key for 300 seconds starting at 01:59:00, it expires at 02:04:00; a replay at 02:04:30 **is still fresh** yet the cache has already forgotten it.

Therefore:

- If using relative TTL from arrival time, cover **timestamp TTL + future tolerance** plus a safety margin for component delays/skew.
- Better yet, when supported by profile, compute the **absolute expiration instant** from the token and server policy, and retain the key until that instant passes.
- Keeping keys slightly **longer than the validity window** improves safety at the cost of extra memory.
- Never allow a key to expire **before** the validator would stop accepting the old request.

**Warning:** this is a retention design principle, not the internal formula of every WSS4J `ReplayCache`. Policy must account for UsernameToken lifetime, Timestamp lifetime, skew, and retry paths.

### 8.4. Sizing Resources for the Replay Cache

Suppose a server receives 2,000 requests/second and retains nonces for 7 minutes:

\[
N_{\text{keys}} \approx 2000 \times 420 = 840{,}000
\]

Account for metadata, memory, and replication overhead—do not just multiply 16 nonce bytes by key count. Provide:

- Per-principal request/token rate limits.
- Nonce length and header element caps.
- TTL and eviction policies that do not violate the security window.
- Metrics for hits/misses, duplicates, evictions, and cache errors.
- Partitioning/replication and peak-traffic load testing.

If memory pressure triggers early eviction, the system may **inadvertently accept an old nonce** still within its validity window.

## 9. Single Instance vs. Multi-Instance Clusters

### 9.1. Why In-JVM Caching Fails When Scaling Out

~~~mermaid
flowchart LR
    C["SOAP client"] --> LB["Load balancer"]
    LB --> A["Node A / nonce cache A"]
    LB --> B["Node B / nonce cache B"]
    A --> X["Payment service"]
    B --> X
~~~

The first call lands on Node A, storing the nonce in cache A. The second call is routed by the load balancer to Node B, whose cache B has never seen the nonce. Without shared state or another safeguard, Node B lets the duplicate through.

**Sticky sessions are not a reliable security control:** failovers, autoscaling, or retries over separate connections can still switch nodes.

### 9.2. Options

| Strategy | Pros | Risks / requirements |
| --- | --- | --- |
| In-JVM cache | Simple, low latency | Not shared across replicas |
| Shared Redis-like atomic cache | Shared keys, atomic reserve | Needs HA, TLS/auth, failover, and error handling |
| DB unique constraint on replay key | Durable and transactional | High write overhead; cleanup must be managed |
| Central security gateway | Single token/replay checkpoint | Must ensure all ingress crosses gateway; handle trust chain |
| Framework cluster-aware token/signature cache | Library-integrated | Verify genuine distribution, not just config names |

No single design fits every scale. When multiple instances serve SOAP traffic, **test the same nonce across two different nodes**, not just twice against one instance.

### 9.3. On Cache Failure: Fail Open or Fail Closed?

When the replay cache is unreachable:

~~~text
Option A: fail-open   -> process requests without duplicate checks
Option B: fail-closed -> reject or return a temporary error
~~~

For sensitive operations such as payments, balance mutations, or legal records, **fail-open breaks anti-replay guarantees**. Prefer fail-closed or a formally reviewed, bounded, observable fallback strategy.

Even if business logic has DB idempotency, that lowers double-commit risk **without excusing the security layer from enforcing the profile's replay policy**. Document fail-open/fail-closed decisions in the threat model and operations contract.

## 10. Time in Java and System Synchronization

### 10.1. Use UTC and Proper Time APIs

Useful Java APIs:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class TimestampWindow {
    private final Clock clock;
    private final Duration ttl;
    private final Duration futureTolerance;

    public TimestampWindow(
            Clock clock, Duration ttl, Duration futureTolerance) {
        if (ttl.isNegative() || ttl.isZero()
                || futureTolerance.isNegative()) {
            throw new IllegalArgumentException("Invalid policy");
        }
        this.clock = clock;
        this.ttl = ttl;
        this.futureTolerance = futureTolerance;
    }

    public boolean isFresh(
            Instant created, Instant expires) {
        Instant now = clock.instant();

        if (created.isAfter(now.plus(futureTolerance))) {
            return false;
        }
        if (created.isBefore(now.minus(ttl))) {
            return false;
        }
        if (expires != null) {
            if (!expires.isAfter(created)
                    || !expires.isAfter(now)) {
                return false;
            }
            if (expires.isAfter(created.plus(ttl))) {
                return false;
            }
        }
        return true;
    }
}
~~~

**This is a standalone teaching model**, **not a replacement for WSS4J's Timestamp validator**. It omits null Created handling, XML parsing errors, profiles without Expires, Unicode/duplicate XML elements, XML signatures, replay caching, and other framework-enforced conditions. Never wire it into production to replace WS-Security.

Using `Clock` lets tests control time **deterministically** without flaky `Thread.sleep(...)` calls.

### 10.2. UTC Does Not Mean Timezones Can Be Ignored

XML Schema `xs:dateTime` permits multiple valid formats, yet WS-Security profiles/implementations impose stricter timing rules. When exchanging SOAP messages:

- Prefer explicit timezone timestamps, normally `Z` for UTC.
- Never parse by slicing strings or stripping offsets.
- Never compare two date-time strings lexicographically.
- Never take `LocalDateTime.now()` and silently label it UTC.
- Test timestamps with offsets and fractional seconds per policy.
- Synchronize clocks across all nodes, including security-enforcing gateways.

A client placing local wall-clock time with a `Z` suffix causes the server to misinterpret the instant, yielding seemingly "random" timezone-dependent failures.

### 10.3. Distinguish Wall-Clock Time from Monotonic Clocks

- `Instant.now()`/`Clock` reads **wall-clock time**, needed to compare remote Timestamps.
- `System.nanoTime()` measures elapsed durations within one process, suited for latency metrics but not UTC wall time.

Never compare `System.nanoTime()` to `wsu:Created`. Account for clock jumps and NTP adjustments at edge boundaries, and rely on tested library validators for time policies.

## 11. Spring-WS and WSS4J: Put Logic in the Right Security Interceptor

Spring-WS typically integrates **Apache WSS4J** via:

~~~java
org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor
~~~

On the **SOAP server**, the interceptor handles:

- Verifying required security actions (such as `Timestamp`, `UsernameToken`, `Signature`).
- Checking tokens/timestamps and invoking callbacks to retrieve secrets or credentials.
- Coordinating with WSS4J's configured nonce/signature replay protection.
- Rejecting non-compliant messages before endpoints execute.

On the **SOAP client**, the same interceptor class secures outgoing requests with timestamps, UsernameTokens, and signatures per policy.

**Crucial point:** WSS4J cannot guess your enterprise policy. You must specify security actions, credential sources, clock skew/freshness, replay caches, keys/keystores, and interceptor ordering aligned with your deployed version.

### 11.1. Server Setup via `@EnableWs` and `WsConfigurer`

Spring configuration example:

~~~java
package example.payments.ws;

import javax.security.auth.callback.CallbackHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class WsSecurityBeans {

    @Bean("inboundWsSecurity")
    public Wss4jSecurityInterceptor inboundWsSecurity(
            CallbackHandler credentialLookupCallback) {

        Wss4jSecurityInterceptor security =
                new Wss4jSecurityInterceptor();

        security.setValidationActions(
                "Timestamp UsernameToken");
        security.setValidationCallbackHandler(
                credentialLookupCallback);

        return security;
    }
}
~~~

And register it in the **Spring-WS `EndpointInterceptor` chain**:

~~~java
package example.payments.ws;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class WsSecurityRegistration implements WsConfigurer {

    private final Wss4jSecurityInterceptor security;

    public WsSecurityRegistration(
            @Qualifier("inboundWsSecurity")
            Wss4jSecurityInterceptor security) {
        this.security = security;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(security);
    }
}
~~~

**Key caveats to understand:**

1. The `Wss4jSecurityInterceptor` bean must be registered in the chain serving the SOAP endpoints. Defining the bean without adding it to `WsConfigurer` **does not prove** the validator runs.
2. `setValidationActions("Timestamp UsernameToken")` sets expected WSS4J actions; it **does not automatically supply** an auth DB, signatures, or a distributed replay store.
3. If the contract requires **signed SOAP Body/Timestamp**, the snippet above is **insufficient**; add `Signature` validation, keystores/truststores, and signed-parts policies.
4. Configure `@EnableWs` with one clear infrastructure strategy; avoid duplicate mappings alongside XML `<sws:annotation-driven/>`.
5. Timestamp headers can fail **before any endpoint method executes**. SOAP Faults from the security interceptor do not necessarily pass through a domain `SoapFaultMappingExceptionResolver`.

### 11.2. What Is the Secret-Lookup Callback Responsible For?

WSS4J uses `CallbackHandler` to obtain a user's secret when verifying UsernameToken digests. Callback idea:

~~~java
import java.io.IOException;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;
import org.apache.wss4j.common.ext.WSPasswordCallback;

public final class CredentialLookupCallback
        implements CallbackHandler {

    private final CredentialStore credentials;

    public CredentialLookupCallback(CredentialStore credentials) {
        this.credentials = credentials;
    }

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {
        for (Callback callback : callbacks) {
            if (!(callback instanceof WSPasswordCallback password)) {
                throw new UnsupportedCallbackException(callback);
            }

            String secret = credentials.findSharedSecret(
                    password.getIdentifier());
            if (secret == null) {
                throw new IOException("Credentials unavailable");
            }
            password.setPassword(secret);
        }
    }
}
~~~

`CredentialStore` is an **application-defined interface/bean**, not a Spring-WS class. This pattern assumes a shared-secret UsernameToken profile; expose an appropriate `CallbackHandler` bean in the Spring context, e.g.:

~~~java
@Bean
CallbackHandler credentialLookupCallback(
        CredentialStore credentialStore) {
    return new CredentialLookupCallback(credentialStore);
}
~~~

When using password digests, WSS4J needs the right kind of credential to check the digest. If the backend stores only non-recoverable one-way password hashes, **never assume** that hash can stand in for the shared secret in the UsernameToken Profile formula. Choose an authentication/certificate/token approach suited to your security requirements.

For production:

- Never hard-code secrets or print secrets/digests to logs.
- Use a secret manager/vault, rotation, and access control.
- Rate-limit/throttle failed authentications to mitigate brute force and DoS.
- Never reveal account existence in overly detailed Faults.
- Track credential validity and sync configurations across replicas.
- Inspect the exact callback usage codes WSS4J sends in your version rather than treating every callback as password validation.

### 11.3. Where Do Freshness and Replay Cache Settings Live?

WSS4J generations expose related options:

| Configuration group | Common WSS4J conceptual name | Purpose |
| --- | --- | --- |
| Timestamp lifetime | `timeStampTTL` / validation TTL | Caps maximum Timestamp age |
| Future tolerance | `timeStampFutureTTL` | Caps future `Created` offset |
| Timestamp strictness | `timeStampStrict` | Enables/disables strict time enforcement |
| Nonce replay protection | `enableNonceCache` and `ReplayCache` | Tracks processed nonces |
| Signature replay protection | Signature replay cache/policy | Tracks replayed signatures |
| UsernameToken controls | Password type, nonce, and Created requirements | Restricts accepted token profiles |

**This table describes WSS4J concepts/options, not a guarantee that every item maps to an identically named setter on `Wss4jSecurityInterceptor` across all Spring-WS releases.** Configuration may route through WSS4J handler properties, `RequestData`, callbacks/custom validators, or other extension points depending on version.

Standard configuration procedure:

1. Pin exact Spring-WS, WSS4J, and SOAP message factory artifacts.
2. Read the API/settings **of the running version**; never copy non-existent setters.
3. Choose TTL, future skew, strictness, and token rules per contract.
4. Configure a replay cache matching your topology (local JVM vs. shared store).
5. Run tests for **same nonce twice**, **same nonce across replicas**, and **timestamp boundaries**.
6. Verify WSS4J actually **rejects**, not merely logs a warning.

**Never treat "the library has a default nonce cache" as proof that replay protection is active and cluster-safe.** Test actual runtime behavior.

## 12. Replay Protection Also Depends on Signature Policy

Many SOAP services use `Signature` with X.509 certificates:

~~~text
SOAP Body (amount, paymentRequestId)
WS-Security Timestamp
Critical WS-Addressing headers (if required by policy)
          ↓
XML Signature per signed-parts policy
          ↓
Server verifies cert/trust + signature + freshness + replay
~~~

If the signature **does not cover Timestamp**, an attacker can change Created/Expires without breaking the Body signature. If the signature does not cover the Body, an attacker can change `amount`. Enabling the "Signature action" alone is insufficient without enforcing **exact signed parts**.

### 12.1. Signature Replay Cache

A digitally signed message can be replayed with its signature still valid. WSS4J offers replay cache mechanisms for certain tokens/signatures depending on profile and version. With X.509:

- Verify certificates and trust anchors.
- Enforce validity dates, key usage, and revocation policies.
- Verify the timestamp is signed and fresh.
- Enable/configure replay detection appropriate for signed message types.
- Ensure the replay cache spans nodes when running clustered.
- Never treat certificate serial numbers as nonces; many legitimate requests share the same certificate.

### 12.2. TLS/mTLS Does Not Solve Message Replay for You

HTTPS/mTLS protects requests on one network channel and authenticates peers, yet when a legitimate proxy or client resends **an old SOAP Envelope**, the SOAP layer still needs freshness/replay policies. TLS reduces eavesdropping risk depending on your threat model, but it does not replace business idempotency.

### 12.3. UsernameToken and Digital Signatures Are Not the Same Mechanism

| Mechanism | Primary proof/check | Does NOT automatically solve |
| --- | --- | --- |
| UsernameToken password digest | Principal's knowledge of shared secret per profile | SOAP Body integrity, business idempotency |
| XML Signature | Integrity/authenticity of signed parts | Message uniqueness |
| `wsu:Timestamp` | Freshness within a window | Repeats within the window |
| Nonce replay cache | Rejects duplicate nonces per policy | Business retries using fresh nonces |
| TLS/mTLS | Channel security and peer identity | End-to-end message replay across hops |
| Business idempotency key | Prevents duplicate commits per operation ID | WS-Security token verification |

## 13. SOAP Contract: Header Security and Body Semantics Are Two Layers

In **contract-first** development, the XSD schema defines the payload:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:p="urn:example:payments:v1"
    targetNamespace="urn:example:payments:v1"
    elementFormDefault="qualified">

    <xs:element name="SubmitPaymentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="paymentRequestId">
                    <xs:simpleType>
                        <xs:restriction base="xs:string">
                            <xs:pattern value="PAY-[0-9]{4,12}"/>
                        </xs:restriction>
                    </xs:simpleType>
                </xs:element>
                <xs:element name="amount" type="xs:decimal"/>
                <xs:element name="currency" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="SubmitPaymentResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="receiptId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

XSD describes **business content**. It does not automatically mandate:

- `wsu:Timestamp` in the SOAP Header.
- `wsse:UsernameToken`, Nonce, or PasswordDigest.
- Signing of `Timestamp`/Body.
- Clock skew/replay-cache policies.
- Trusted partner certificates.
- HTTP TLS/mTLS.

Those requirements belong in **WS-SecurityPolicy**, integration agreements, SOAP stack configuration, and security tests. WSDL may embed or reference policies depending on profile, yet **merely publishing a WSDL never activates a replay cache** on the server.

### 13.1. `@Endpoint` Should Never Trust Unverified Headers

~~~java
package example.payments.ws;

import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.xml.transform.StringSource;

@Endpoint
public class PaymentEndpoint {
    private static final String NS =
            "urn:example:payments:v1";

    @PayloadRoot(
            namespace = NS,
            localPart = "SubmitPaymentRequest")
    @ResponsePayload
    public Source submit(@RequestPayload Source request) {
        // Minimal example; does NOT implement real payments.
        // Production: verify principal, permissions, idempotency,
        // and transaction boundaries before recording payment.
        return new StringSource(
                "<p:SubmitPaymentResponse " +
                "xmlns:p=\"urn:example:payments:v1\">" +
                "<p:receiptId>R-1001</p:receiptId>" +
                "<p:status>ACCEPTED</p:status>" +
                "</p:SubmitPaymentResponse>");
    }
}
~~~

This example only shows endpoint selection by root QName. It **cannot safely process real payments**: it lacks full JAXB mapping, runtime XSD validation, credential-derived principals, permission checks, and duplicate prevention.

For a replayed request, **if the WS-Security interceptor rejects before the endpoint**, `submit` will not create a duplicate record. That depends on the interceptor actually being wired into the active chain and requests matching the mapping; security tests must verify rejection directly.

### 13.2. Multiple `EndpointMapping` Beans Can Skew Security Expectations

In Spring-WS, `EndpointInterceptor` instances typically bind to endpoint-mapping infrastructure. If an application:

- Runs multiple SOAP servlets or application contexts,
- Defines custom mappings lacking the same interceptor list,
- Secures one operation while another endpoint exposes an equivalent path, or
- Leaves an HTTP route bypassing the security-enforcing gateway,

then requests may traverse a **path lacking WS-Security enforcement**.

Do not merely assert the Spring bean `Wss4jSecurityInterceptor` exists; send requests **without UsernameToken/Timestamp** and verify **every protected operation** rejects over real HTTP.

## 14. SOAP Client Side: Generating Consistent Timestamps and UsernameTokens

A Spring-WS service can act as both a **server** and a **SOAP client** using `WebServiceTemplate` to call partners. The client must emit messages conforming to the security profile:

~~~text
1. Build JAXB request / schema-valid XML payload.
2. Attach required SOAP/WS-Addressing Headers.
3. Add UsernameToken, nonce, Created, and Timestamp.
4. Sign required parts with WS-Security when contracted.
5. Send over HTTPS/mTLS with properly configured timeouts.
6. Verify response/Fault and response WS-Security when policy specifies.
~~~

This sequence **describes security intent**, not manual step-by-step XML assembly; let WSS4J/Spring-WS manage action ordering, canonicalization, and signatures per configuration.

### 14.1. Outgoing Security Configuration Example

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class OutboundSecurityConfig {

    @Bean("outboundWsSecurity")
    public Wss4jSecurityInterceptor outboundWsSecurity() {
        Wss4jSecurityInterceptor security =
                new Wss4jSecurityInterceptor();
        security.setSecurementActions(
                "Timestamp UsernameToken");
        security.setSecurementUsername(
                "integration-client");
        security.setSecurementPassword(
                "REPLACE_WITH_SECRET_FROM_VAULT");
        security.setSecurementPasswordType(
                "PasswordDigest");
        return security;
    }
}
~~~

**This is an API configuration sample for learning**, not a production secret-management template. `REPLACE_WITH_SECRET_FROM_VAULT` is a placeholder; **never commit real passwords to source code, Git properties, or logs**. In production, pull credentials from a rotating least-privilege secret manager and manage client lifecycles properly.

To ensure the interceptor actually secures requests, attach it to **`WebServiceTemplate`**:

~~~java
WebServiceTemplate template = new WebServiceTemplate();
template.setMarshaller(jaxbMarshaller);
template.setUnmarshaller(jaxbMarshaller);
template.setInterceptors(new ClientInterceptor[] {
        outboundWsSecurity
});
~~~

`jaxbMarshaller` and `outboundWsSecurity` are pre-configured beans/variables; include corresponding `WebServiceTemplate` and `ClientInterceptor` imports in your project. **Server-side `WsConfigurer.addInterceptors(...)` never applies automatically to client-side `WebServiceTemplate`.**

### 14.2. Verify Automatic Nonce Generation on the Wire

For `PasswordDigest` UsernameTokens, WSS4J normally generates nonces/Created per profile. Still, never assume every configuration with `UsernameToken` generates nonces and enables replay detection:

1. Send two consecutive valid SOAP requests from the client.
2. Verify **distinct nonces** and sensible timestamps.
3. Verify the server rejects **replaying the exact XML from the first call**.
4. Verify a new request with a fresh nonce and the same `paymentRequestId` is handled by **business idempotency**, never creating a second transaction.

If a partner profile specifies UsernameToken `PasswordText`, nonce/Created behavior may differ. Never generalize defaults from one profile onto another.

### 14.3. Retrying After a Timeout

Suppose a client sends request R, receives no response, and retries:

~~~text
Attempt 1:
  paymentRequestId = PAY-1001
  nonce = N1
  Created = T1

Attempt 2:
  paymentRequestId = PAY-1001
  nonce = N2
  Created = T2
~~~

This **differs from replaying the exact security token** because N2/T2 are fresh; the security layer accepts Attempt 2. The server must still recognize the shared business key `PAY-1001` and **return an idempotent result** or recorded status per contract.

Never retry using the old expired signed UsernameToken: freshness/replay caches will reject it. Equally, never generate a new `paymentRequestId` just to bypass duplicate detection, as that can cause **two real payments**.

## 15. Replay Caches and Protecting Business Consistency

### 15.1. Two Concurrent Requests Using the Same Nonce

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Shared Replay Store
    participant P as Business Service
    A->>R: tryReserve(user, nonce)
    B->>R: tryReserve(user, nonce)
    R-->>A: true (first reservation)
    R-->>B: false (duplicate)
    A->>P: Process business logic per authz/idempotency
    Note over B: Rejected before business logic
~~~

Without atomic reservation in the store, A and B can both pass an "unseen" check. This **cannot be fixed** by keeping nonces in an unsynchronized per-node `ConcurrentHashMap`.

### 15.2. A Fresh Nonce with the Same Payment ID

~~~mermaid
sequenceDiagram
    participant C as SOAP Client
    participant S as Security Layer
    participant D as Business Database
    C->>S: PAY-1001, nonce N1
    S->>D: Write transaction with unique paymentRequestId
    D-->>S: Commit PAY-1001
    S-->>C: Response lost on network
    C->>S: Retry PAY-1001, nonce N2
    Note over S: N2 is fresh so WS-Security passes
    S->>D: Check/insert same paymentRequestId
    D-->>S: Already exists; return idempotent state
    S-->>C: Result per contract
~~~

For operations with side effects, enforce **atomic DB unique constraints or transactional idempotency records**. Never split "check if paymentId exists" and "insert" into separate queries, or concurrent calls will race past the check.

### 15.3. Does "Nonce Seen" Mean "Payment Committed"?

**No.** The security layer may reserve the nonce before the endpoint executes. If the server crashes after reserving but before committing the DB transaction, retrying the **exact same token** will be rejected even though business work never completed. Thus, provide:

- Idempotency records keyed by business ID.
- Queryable transaction status.
- A retry policy using a fresh token with the original business key.
- Reconciliation when SOAP responses are lost.

Never delete the replay cache key when an endpoint throws an exception so the client can replay the **exact same token** indefinitely. Security lifetimes and business lifetimes must stay independent.

## 16. SOAP Faults When Timestamps or Nonces Are Invalid

WS-Security has failure modes including:

~~~text
Timestamp expired
Created too far in the future
UsernameToken missing nonce (when required by policy)
Nonce duplicated / replay detected
UsernameToken password digest invalid
XML signature invalid
Certificate not trusted
Required signed part missing
~~~

Spring-WS and WSS4J may produce different security exceptions/Faults across versions and handlers. **Never assume** every error above flows through a domain `SoapFaultMappingExceptionResolver`; many failures occur inside the security interceptor **before `@Endpoint` is ever reached**.

### 16.1. Example of a Security SOAP Fault

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Security validation failed</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

This is **a safe SOAP 1.1 Fault example**, not byte-for-byte default WSS4J output. Some WS-Security profiles emit dedicated fault codes/namespaces like `wsse:FailedAuthentication` or `wsu:MessageExpired`; SOAP 1.2 uses `Code/Reason/Detail` rather than SOAP 1.1 elements.

Ensure:

- Callers receive contract-classified errors without stack traces, passwords, raw nonces, or server config details.
- Faults leak nothing enabling account enumeration or exact clock-window probing beyond published policy.
- HTTP/SOAP status codes match the binding.
- Security failures log internal metrics/correlation IDs.
- Clients separate security Faults from HTTP/TLS errors lacking a SOAP Envelope.

### 16.2. Never Map Every Security Exception to a Business Error

Do not do this:

~~~java
catch (Exception ex) {
    throw new InvalidPaymentRequestException("Bad amount");
}
~~~

If the root cause is a replayed UsernameToken, the server must not report an invalid `amount`. Security errors, XSD errors, and business errors have distinct policies and observability. Collapsing them into one exception sends clients fixing the wrong layer and hides attack signals.

### 16.3. Clients Receiving SOAP Faults and Retrying

A Spring-WS client receives `SoapFaultClientException` on Faults. Yet a Fault potentially caused by replay **does not mean** the client should blindly retry with a fresh nonce and new command:

- **Security Fault:** inspect clocks, credentials, policy, signatures, or idempotency.
- **HTTP timeout:** business outcome may be indeterminate.
- **HTTP 502 HTML:** gateway error, not a SOAP Fault.
- **XSD validation Fault:** fix payload against contract.
- **Business Fault:** handle per business error code, not solely `faultstring`.

Automated retries on payments must run only with deduplication/reconciliation and explicit time, attempt, and backoff caps.

## 17. Security Policy Control Matrix per Operation

| SOAP Operation | Timestamp | Nonce/replay cache | Signature | Business idempotency |
| --- | --- | --- | --- | --- |
| `GetPaymentStatus` | Per general policy | Yes if UsernameToken used and policy requires | Per data threat model | Usually low side-effect risk |
| `SubmitPayment` | **Mandatory under sensitive policy** | **Mandatory if profile uses nonces** | Protects amount, account, and timestamp | **Mandatory** |
| `CancelPayment` | Per policy | Per profile | Protects resource/action | **Mandatory** |
| `UploadDocument` | Per policy | Per profile | Covers metadata/attachments when needed | Per document/request ID |
| `GetOrder` | Per policy | Per profile | When data is sensitive | Contract-dependent |

This is an **illustrative design table**, not a universal rule forcing identical settings on every operation. Organizations may choose X.509 signatures over UsernameToken, or mTLS plus custom authorization. **Each operation needs a published and tested policy**, never inferred from Java method names.

## 18. Testing Strategy for Timestamps and Clock Skew

Security testing cannot stop at "the SOAP client sent a request successfully." You must send **valid, stale, future, duplicate-nonce, bad-signature, and missing-header** messages, verifying the server **rejects before business logic executes** for disallowed cases.

### 18.1. Unit Tests for the Time Model

Using `TimestampWindow` from Section 10, test boundaries with `Clock.fixed(...)`:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TimestampWindowTest {
    private static final Instant NOW =
            Instant.parse("2026-11-27T02:00:00Z");

    private final TimestampWindow window =
            new TimestampWindow(
                    Clock.fixed(NOW, ZoneOffset.UTC),
                    Duration.ofMinutes(5),
                    Duration.ofSeconds(60));

    @Test
    void acceptsRecentMessage() {
        assertTrue(window.isFresh(
                NOW.minusSeconds(30),
                NOW.plusSeconds(120)));
    }

    @Test
    void rejectsExpiredMessage() {
        assertFalse(window.isFresh(
                NOW.minusSeconds(180),
                NOW.minusSeconds(1)));
    }

    @Test
    void rejectsCreatedTooFarInFuture() {
        assertFalse(window.isFresh(
                NOW.plusSeconds(61),
                NOW.plusSeconds(300)));
    }

    @Test
    void rejectsCreatedTooOldEvenWithLongExpires() {
        assertFalse(window.isFresh(
                NOW.minusSeconds(301),
                NOW.plusSeconds(120)));
    }

    @Test
    void rejectsExpiresBeforeCreated() {
        assertFalse(window.isFresh(
                NOW.minusSeconds(10),
                NOW.minusSeconds(20)));
    }
}
~~~

This is a **standalone time-logic unit test example**, not proof that WSS4J is configured properly. It checks that `Expires` cannot "extend" a message already past its TTL.

### 18.2. Additional Boundaries to Test

A thorough timestamp test suite covers:

- `Created == now - TTL`: accepted or rejected per published boundary rules.
- `Created == now + futureSkew`.
- `Expires == now`.
- `Expires == Created` or `Expires < Created`.
- `Expires` exceeding the server's maximum lifetime limit.
- Missing, malformed, wrong-timezone, or anomalous `Created`.
- SOAP Header containing **two Timestamps** or duplicate XML IDs.
- Unsigned Timestamp when signing is required by policy.
- Signed Timestamp with altered Body.
- Client/server clock drift in both directions: **client ahead** and **client behind**.
- Requests created just before midnight, crossing date boundaries, or crossing DST transitions (UTC comparison must stay invariant).
- Processing/queue delays exceeding TTL.

When testing live WSS4J, never mutate the system clock on a shared server. Use fixtures signed for the test window, version-supported test clocks/time sources, or isolated controllable environments.

## 19. Testing Nonce Replay and Concurrency

### 19.1. Minimum Test: Sending the Exact Same Request Twice

Procedure:

1. Use a **WSS4J-configured SOAP client** to produce a request with UsernameToken, nonce, Created, Timestamp, and signature if required by policy.
2. **Preserve the signed bytes/message** for replay; do not let the client generate a fresh token on the second send.
3. Send the first request to the server and confirm acceptance or expected business path.
4. Resend **the exact same SOAP Envelope** while the Timestamp is still fresh.
5. Verify the second attempt is rejected by replay policy, with **zero** repeat business execution.
6. Record the Fault category without printing raw password digests/nonces in public test logs.

**You must reuse the original request's exact nonce/digest.** Calling `marshalSendAndReceive(...)` again so the security interceptor mints a new nonce tests two distinct fresh requests—**not replay detection**.

### 19.2. Cross-Node Test

~~~text
Node A: request nonce N1 -> accepted, reserve N1
Node B: replay nonce N1  -> must be rejected
~~~

Route through a shared replay cache or centralized verification tier. If Node A and Node B keep independent caches, this test catches gaps that single-node tests miss.

### 19.3. Race Condition Test

Have two or more clients submit **the exact same valid message** nearly simultaneously. Only one request may successfully reserve the replay key. Verify:

- The atomic store has no "GET then SET" gap.
- Two operations never succeed via race.
- Cache outages never silently fall back to accepting.
- Duplicate metrics increment accurately.
- No data races occur in singleton interceptors.

With the business service, also write a concurrency test for **idempotency keys**, since two requests with distinct nonces can still target the same payment.

### 19.4. Cache Expiration Test

Configure an acceptance window in the test environment:

~~~text
Timestamp TTL    = 300s
Future tolerance = 60s
Replay retention = 420s (example)
~~~

Verify:

1. A reserved nonce stays flagged as duplicate at every instant the original request **could still be accepted**.
2. Once the replay key expires, **the old timestamp is already rejected**, leaving zero gap from early forgetting.
3. Replay cache eviction/cleanup does not undermine policy.
4. Replay store time does not drift materially relative to WSS4J's clock evaluation.

Do not just test "after 420 seconds the key is gone" and call it done. The security goal is **zero overlap where a request is time-valid yet its nonce has been forgotten**.

## 20. End-to-End SOAP/WS-Security Test Matrix

| Scenario | Expected outcome | Notes |
| --- | --- | --- |
| Valid timestamp, fresh nonce, valid credentials | Passes WS-Security | Endpoint still enforces authz/idempotency |
| XSD-invalid SOAP Body with valid security | Rejected at validation | Do not misclassify as nonce replay |
| Missing `wsse:Security` | Rejected if operation requires security | Confirm path is genuinely protected |
| UsernameToken present yet mandatory Timestamp missing | Rejected | Never fall back to unauthenticated |
| UsernameToken missing nonce when required by profile | Rejected | Matches configured nonce rule |
| Fresh random nonce with wrong password | Authentication failure | Cache does not replace authentication |
| Reused nonce with still-fresh timestamp | **Replay rejected** | Business logic does not run twice |
| Reused nonce sent to a different node | **Replay rejected** | Shared cache / central verification |
| Two concurrent requests with identical nonce | Exactly one reservation succeeds | Atomic store |
| Fresh nonce with old business `paymentRequestId` | Security passes; business idempotency blocks duplicate | Two distinct layers |
| Timestamp past TTL | Rejected | Do not rely solely on `Expires` |
| Past `Expires` | Rejected | Expiration failure path |
| `Created` beyond future skew | Rejected | Synchronize clocks |
| Client ahead of server within allowed skew | Potentially accepted | Subject to remaining policies |
| Client behind server, request exceeds TTL | Rejected | Never raise TTL indefinitely |
| Abnormally distant `Expires` | Rejected per server lifetime policy | Never trust client-supplied Expires |
| Tampered signed Timestamp | Signature/validation failure | When proper part was signed |
| Tampered Body with valid Timestamp | Body signature fails | Check signed parts |
| SOAP Header with duplicate XML ID | Safely rejected | Defends against signature wrapping/misreference |
| WSS4J nonce cache disabled | Replay test exposes gap | Never infer from bean names |
| Replay store temporarily unreachable | Enforces fail-closed / approved policy | Never silently ignore |
| Gateway route bypasses security | Request never reaches business processing | Audit every entrypoint |
| SOAP 1.1 vs. SOAP 1.2 | Security/Envelope/Fault match binding | Never mix namespaces |
| HTTP 502 HTML | Client raises transport error, not SOAP Fault | Inspect Content-Type |
| Invalid TLS/mTLS certificate | Fails at TLS before SOAP | Do not confuse with timestamp expiration |
| Read timeout after sending request | Outcome indeterminate | Use business idempotency |

### 20.1. Mocks Do Not Replace Transport/Cluster Tests

- `MockWebServiceClient` tests Spring-WS server endpoints, mappings, and interceptors in the application context.
- `MockWebServiceServer` tests the `WebServiceTemplate` SOAP client.
- HTTP integration tests verify Servlet mappings, SOAP version/Content-Type, and TLS.
- Multi-instance tests verify distributed replay caches and HA/failover.
- Security adversarial tests verify header tampering, duplicate IDs, replay concurrency, and parser hardening.

Never assume a passing mock test means Node B will reject a nonce seen by Node A. **Run cross-node tests.**

## 21. Diagnosing Timestamp, Nonce, and Replay Failures

| Symptom | Likely cause | Layer to inspect |
| --- | --- | --- |
| Every request fails as "expired" | Wrong client clock, too-short TTL, or server clock drift | UTC, NTP, TTL, DateTime parser |
| Fails on only one node | Node clock/cache/config divergence | Compare NTP, WSS4J profile, replay store |
| Valid request fails as "future created" | Client ahead of server beyond future skew | Fix clocks before widening skew |
| Replayed requests accepted | Nonce cache disabled/unshared, or timestamp not enforced | Replay test with identical raw message |
| Duplicate blocked on Node A but not B | Per-JVM local cache | Shared atomic replay store |
| Request executed twice despite different nonces | Business retry minted a fresh token | Business idempotency key |
| Errors when cache fills up | Premature eviction or low quota | Capacity/TTL, failure policy, metrics |
| UsernameToken always fails | Wrong credential lookup or mismatched PasswordDigest profile | Callback handler, user, nonce/Created format |
| Altered SOAP Body still accepted | Signature does not cover Body | Signed parts and signature verification |
| Signature fails when timestamp changes | Signed timestamp was altered afterward | Client securement ordering |
| Unexpected SOAP Fault | Different version/profile/resolver | Inspect wire Envelope/Fault |
| HTTP 404/415 | Wrong route/Content-Type | Servlet/gateway/SOAP binding before security |
| TLS handshake failed | Truststore/cert/hostname | Unrelated to nonces directly |
| Client retries continuously on security Fault | Wrong clock/credentials/policy | Never retry unbounded |

### 21.1. Outside-In Debugging Workflow

1. **HTTP/TLS:** did the request reach the right `MessageDispatcherServlet`, or fail at gateway/certificates?
2. **SOAP version:** is the Envelope SOAP 1.1 or 1.2? Were `mustUnderstand` Headers handled?
3. **Security Header:** are `Timestamp`, `UsernameToken`/Nonce, and Signature present with valid namespaces/profiles?
4. **Time parsing:** do Created/Expires have explicit timezones? What is the UTC offset?
5. **Validation actions:** which actions is WSS4J configured to enforce?
6. **Credential callback:** did shared-secret lookup match the right user and profile?
7. **Signature coverage:** were Body, Timestamp, and critical headers signed?
8. **Replay cache:** which store does this instance use, is reservation atomic, and what is the remaining TTL?
9. **Routing:** does any alternate endpoint mapping or HTTP route bypass the security chain?
10. **Business idempotency:** was `paymentRequestId` processed twice under different security tokens?
11. **Fault:** did the client receive a SOAP Fault or a transport/timeout error?
12. **Observability:** do internal logs carry correlation IDs for tracing without leaking secrets?

### 21.2. Secure Yet Actionable Logging

Log fields to include:

~~~text
timestampValidationResult = accepted | expired | future | malformed
replayDecision           = new | duplicate | store_unavailable
principalIdHash          = <non-reversible internal representation>
operationQName           = {urn:example:payments:v1}SubmitPaymentRequest
soapVersion              = SOAP_1_1
securityPolicyId         = ws-policy-v1
nodeId                   = node-b
clockOffsetMs            = <observed/monitored>
correlationId            = REQ-1001
latencyMs                = <duration>
~~~

Never log **passwords**, UsernameToken digests, private keys, raw Nonces, full SOAP Headers, or sensitive Bodies. Also avoid putting raw nonces or unverified usernames directly into metric labels to prevent cardinality explosion and data leaks.

### 21.3. Metrics and Alerts

| Metric | Meaning |
| --- | --- |
| `ws_security_timestamp_expired_total` | Expired messages |
| `ws_security_timestamp_future_total` | Created beyond future skew |
| `ws_security_nonce_replay_total` | Reused nonces |
| `ws_security_signature_invalid_total` | Invalid signatures |
| `ws_security_auth_failed_total` | Credential/identity failures |
| `replay_store_unavailable_total` | Unreachable replay store |
| `replay_store_memory_usage` | Risk of premature eviction |
| `system_clock_offset_seconds` | Clock synchronization issues |
| `payment_duplicate_rejected_total` | Business idempotency blocking duplicates |

Metric names are **suggestions**, not built-in Spring-WS or WSS4J defaults. When alerts fire, break down by operation/node/policy without logging unbounded-cardinality fields or secrets.

## 22. Case Study: Payment Cluster Still Accepting Replays

A payment system runs Spring-WS across three instances behind a load balancer. The team reports:

~~~text
WS-Security:
  validationActions = Timestamp UsernameToken Signature
  timestampTTL       = 300 seconds
  futureSkew         = 60 seconds

Deployment:
  node A, node B, node C
  each node has its own in-JVM nonce cache
  cache TTL = 120 seconds

Business:
  SubmitPaymentRequest(paymentRequestId, amount)
  no unique constraint / idempotency record yet
~~~

A client sends a request with:

~~~text
paymentRequestId = PAY-9001
Created = 02:00:00 UTC
Expires = 02:05:00 UTC
Nonce   = N-9001  (illustrative label, not a real nonce)
Signature = valid
~~~

The first request hits Node A at **02:01:00 UTC** and is processed. Next, the identical message is replayed verbatim to Node B at **02:01:20 UTC**; Node B has never seen the nonce. Finally, the client retries the same command with a fresh nonce `N-9002` after losing the response.

### 22.1. Questions

1. Why did `Signature=valid` not stop Node B from processing a second time?
2. Is the Timestamp still fresh at 02:01:20?
3. Why is a per-JVM cache a vulnerability?
4. Even on a single node, is a 120-second nonce cache TTL sufficient when Timestamp TTL is 300 seconds and future skew is 60 seconds?
5. If switching to a shared Redis cache, which operation must be atomic?
6. Should we choose fail-open when Redis temporarily disconnects "to avoid interrupting payments"?
7. How must the retry with fresh nonce `N-9002` be handled when `paymentRequestId` is unchanged?
8. If one node sees frequent `Created in the future` errors, should future skew be raised to 30 minutes?
9. How do you verify the `Timestamp` element is genuinely protected by the signature?
10. When a security interceptor rejects a request, should `@Endpoint` be expected to throw `InvalidPaymentException`?

### 22.2. Answers and Explanations

1. A signature proves signed content was not altered; **an old request preserving the signature still verifies**.
2. **Yes**, 80 seconds after Created is within the 300-second TTL and Expires has not passed, considering only the example's timing checks.
3. Node B knows nothing about Node A's nonce history. Load balancing or failover can route requests to a different cache.
4. **Insufficient.** Even on one node, the key can expire while the Timestamp is still accepted. Size retention to cover the full TTL + skew window plus safety margins.
5. **Insert-if-absent with expiration** must be atomic—never check existence and write in two separate steps.
6. For sensitive transactions, fail-open breaks anti-replay guarantees. Prefer fail-closed or a reviewed, tested, monitored fallback.
7. Nonce `N-9002` passes security, yet **business idempotency** must recognize `PAY-9001` and avoid committing twice—reconciling or returning the stored state.
8. **Not by default.** Check clocks, UTC/timezones, and NTP first; large future skew increases risk.
9. Inspect actual XML Signature references/signed parts and test modifying `Created` without re-signing; validation must fail per policy.
10. **No.** Security validation typically runs before the endpoint with its own error/Fault path; check the interceptor/framework's Fault behavior.

### 22.3. Guided Hands-On Exercise

Build a sample SOAP service (without processing real payments):

1. Define `SubmitPaymentRequest` in XSD with `paymentRequestId` and `amount`; generate JAXB classes.
2. `@Endpoint` writes requests to a mock repository enforcing unique `paymentRequestId`.
3. Configure Spring-WS `Wss4jSecurityInterceptor` requiring Timestamp and UsernameToken, plus Signature if required by contract.
4. Have a `WebServiceTemplate` client send a secured request and save an XML fixture for byte-for-byte replay.
5. Single server instance: sending the same nonce twice within the window must be rejected.
6. Two instances sharing a replay store: Node B must block a nonce already reserved by Node A.
7. Send the same `paymentRequestId` with a new nonce: must not create a second business record.
8. Test expired, future, and invalid-Expires timestamps to observe Faults.
9. Simulate a replay-store outage and verify fail-closed policy.
10. Test SOAP 1.1/1.2 and an alternate client implementation when required by partners.

**Success criteria:** combines **freshness validation + replay detection + business idempotency**, with zero security-bypass paths and zero duplicate processing during retries or load balancing.

## 23. Production Checklist for Timestamps, Nonces, and Replay

1. **Contract/security policy:** specify SOAP version, WS-Security actions, and mandatory signed parts.
2. **Timestamp required:** verify `wsu:Timestamp` carries Created/Expires per profile and has integrity protection.
3. **TTL:** bound message age from Created rather than checking only client-supplied `Expires`.
4. **Clock skew:** apply a small future tolerance based on measured drift; never widen arbitrarily.
5. **Time synchronization:** NTP/time monitoring across all nodes, verifying UTC.
6. **UsernameToken:** explicitly publish PasswordText/PasswordDigest; require nonce/Created when mandated by policy.
7. **Nonce entropy:** use CSPRNG; never reuse or derive from simple timestamps.
8. **Credential management:** passwords/shared secrets in a vault or protected store, never logged.
9. **Replay cache enabled:** verified by replaying **exact messages**, not merely checking property names.
10. **Replay key:** authenticated principal plus profile-normalized nonce/token identifier with key namespacing.
11. **Atomicity:** atomic insert-if-absent with zero race between check and write.
12. **Retention:** cache TTL covers the full acceptance window including future skew.
13. **Cluster:** shared replay store or centralized verification across all instances/routes.
14. **Failure mode:** cache outages, failovers, and evictions have safe policies, metrics, and alerts.
15. **Signed parts:** SOAP Body, Timestamp, and critical headers signed per contract; defend against XML signature wrapping.
16. **TLS/mTLS:** proper channel security and certificate validation; never confuse with a replay cache.
17. **Authorization:** principal authorized for the operation and target resource.
18. **Idempotency:** business keys/unique constraints prevent duplicate commits even with fresh nonces.
19. **SOAP Faults:** separate security validation, XML schema, domain errors, and HTTP/TLS failures.
20. **Logging:** never leak passwords, digests, raw nonces, private keys, or sensitive XML payloads.
21. **Tests:** cover TTL/skew boundaries, duplicate nonces, cross-node replays, concurrency, cache outages, and retries.
22. **Interoperability:** test with partner WSS4J/versions, XSD/WSDL, SOAPAction, and WS-Addressing if applicable.
23. **Upgrades:** on every Spring-WS/WSS4J upgrade, re-verify default replay caches, timestamp validation, and signed-part policies.
24. **Operations:** maintain runbooks for clock drift, credential rotation, replay spikes, and cache degradation.

## 24. Key Takeaways

- **`wsu:Timestamp`** carries `Created`/`Expires` timing metadata; enforce **message age against server policy**, never trusting client `Expires` unconditionally.
- **Clock skew** is a small tolerance for clock drift, **not** an excuse to skip time checks. UTC synchronization and NTP monitoring prevent spurious errors.
- **`wsse:Nonce`** is a single-use random value in UsernameToken. It requires a CSPRNG and a replay cache; Base64 is only a byte encoding.
- **`PasswordDigest`** in the UsernameToken Profile binds nonce and Created with a shared secret yet **does not sign the SOAP Body**.
- **A valid digital signature does not prove a message has never been sent before**; old requests can still be replayed verbatim.
- **Replay detection** needs a well-scoped key, **atomic insert-if-absent**, TTL covering the entire freshness window, and a shared store across clustered instances.
- **Timestamp validation and replay caches are distinct**: a fresh message can still be a duplicate, and a stale message must fail even after the cache evicts its key.
- **`Wss4jSecurityInterceptor`** must be registered properly in the Spring-WS chain; verify nonce/timestamp/cache/signature settings against your version and **test with real requests**.
- **WS-Security replay protection does not replace business idempotency.** Retrying the same operation with a fresh nonce still causes double execution without a unique business key.
- **Security SOAP Faults can occur before `@Endpoint`** and differ from transport errors; clients must classify them accurately rather than retrying blindly.
- In **contract-first** enterprise integrations, thoroughly test **XSD/WSDL, JAXB, interceptors, SOAP Faults, WS-Security, TLS/mTLS certificates, clock skew, nonce replay, failover, and idempotency**.
