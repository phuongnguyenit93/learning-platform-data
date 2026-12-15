# Server capability: server algorithm capability in HMAC authentication

## 1. The problem: which algorithms does the server support, and which may a client use?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, HTTP clients sign requests with HMAC using a shared secret. The canonical request may include method, URI, signed headers, timestamp, nonce, and body digest per contract. The verifier selects the right credential/key ID, verifies the signature, prevents replay via timestamp/nonce, and creates an authenticated principal; authorization on tenant/action/resource is a separate step.

Over long-term operations, a system needs **algorithm agility**: deploying new suites, upgrading client SDKs, changing canonicalization or key-management policies without opening **downgrade** paths. For example, a server running HMAC-SHA256 wants to add HMAC-SHA512. Having the `HmacSHA512` primitive available in the JVM does **not** mean any request declaring HmacSHA512 is permitted to authenticate.

**Server capability** describes the technical ability and acceptance policy of the *signing suites* a verifier can process. It answers:

- Has the server fully implemented the parser, canonicalizer, MAC, body digest, and replay policy for this suite?
- Can the JVM/provider/HSM execute the corresponding primitives?
- Is the route or gateway permitted to accept that suite?
- Does the specific credential have key material/version and a grant to use the suite?
- How can clients learn about support via metadata or provisioning?
- Once V1 is removed, how do we ensure no node continues accepting V1?

A client sending:

~~~http
POST /api/hmac/orders HTTP/1.1
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-k4
X-Signing-Suite: hmac-v2-sha512
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 665d2d76-baf9-4208-b2fa-5cb4aac118d1
X-Signature: <base64-mac>

{"orderId":"order-102","amount":250000}
~~~

must not be accepted merely because the client proposed V2. The server must verify **the declared suite ID is the single allowed choice**, then use the exact secret and signing contract for that suite.

**Lesson goal:** design a versioned, downgrade-resistant capability contract suited for Spring Security 6 / Java 17, complete with rollout mechanics and client–gateway–backend testing.

## 2. Distinguishing algorithm, signing suite, and server capability

| Component | Example | Definition |
| --- | --- | --- |
| Primitive | `HmacSHA256`, `HmacSHA512` | MAC algorithm in JCA/JCE |
| Body digest | `SHA-256`, `SHA-512` | Hashing raw body bytes per contract |
| Canonical contract | `HMAC-REQUEST-V1` | Byte format containing method/URI/headers/body hash |
| Signing suite | `hmac-v1-sha256` | Bundle of algorithms, canonicalization, encoding, and replay |
| Runtime support | JVM has HmacSHA512 | Technical capability, not policy |
| Server enabled | Policy allows V2 | High-level environment condition |
| Route allowed | Orders may use V2 | Endpoint-level condition |
| Credential allowed | K4 has a V2 secret and grant | Identity-bound condition |
| Actually accepted | A request passing MAC, timestamp, nonce | Actual authentication outcome |

A suite should have a **fixed ID** specifying the entire contract, for example:

~~~yaml
id: hmac-v2-sha512
macAlgorithm: HmacSHA512
bodyDigestAlgorithm: SHA-512
canonicalContract: HMAC-REQUEST-V2
signatureEncoding: BASE64_RFC4648_PADDED
expectedMacBytes: 64
noncePolicy: TIMESTAMP_AND_ATOMIC_CLAIM
~~~

This is an **illustrative protocol proposal**, not a universal HMAC-HTTP standard. HMAC-SHA512 is not required to use SHA-512 for body digest: pairing the two algorithms is a suite choice that must be published and tested accurately.

**Never** treat all algorithm names returned by `Mac.getAlgorithms()` in a provider as an Internet-facing allowlist. A primitive present at runtime may be prohibited by security policy or incompatible with the application contract.

## 3. Effective capabilities model

An auditable approach is to take the intersection of sets:

\[
S_{\mathrm{effective}}(route, credential)
= S_{\mathrm{runtime}}
\cap S_{\mathrm{deployed}}
\cap S_{\mathrm{global}}
\cap S_{\mathrm{route}}
\cap S_{\mathrm{credential}}
\]

Where:

- `S_runtime`: primitives runnable on the selected provider that have passed self-tests.
- `S_deployed`: suite code deployed across every verifier that might receive requests.
- `S_global`: allowlist permitted by active security policy.
- `S_route`: suites supported by this route/endpoint.
- `S_credential`: credential possesses the grant and matching version/suite key material.

A request may proceed only if the declared suite **belongs to this intersection**; afterward, MAC, timestamp, nonce, and principal still must be verified. Client-proposed sets **never expand** any of the sets above.

| Source | V1 SHA256 | V2 SHA512 |
| --- | --- | --- |
| JCA runtime | Yes | Yes |
| Deployed code | Yes | Yes |
| Global server policy | Yes | Yes |
| Route payments | Yes | Yes |
| Credential partner-a-k4 | Yes | **Not yet provisioned** |
| **Accepted for K4** | Yes | **No** |

Advertising `V2 supported` means general capability is ready—**not** that every credential has permission to use V2.

### Distinguish six states

- `implemented`: canonicalizer/verifier code exists.
- `installed`: image/container contains the required provider.
- `enabled`: environment policy permits it.
- `advertised`: metadata exposes capability to clients.
- `provisioned`: credential holds the appropriate key/grant.
- `accepted`: a specific request passes authentication.

Measuring `accepted` cannot be inferred from `advertised`; to prove a suite has been retired, actively send a request validly signed under that suite and verify it is rejected.

## 4. Capability discovery is not an authorization mechanism

Clients can learn server-supported suites through:

1. **Out-of-band onboarding/provisioning:** communicating suite, key ID/secret, and cutover schedule when issuing credentials.
2. **Capabilities endpoint:** exposing general metadata or credential-specific metadata over an authenticated management channel.
3. **Versioned SDK/API documentation:** documenting mandatory suites per API version and deprecation timelines.

Example product-specific endpoint:

~~~http
GET /.well-known/example-hmac-capabilities HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

~~~json
{
  "schemaVersion": 1,
  "revision": "r17",
  "issuedAt": "2026-11-28T04:00:00Z",
  "expiresAt": "2026-11-28T04:05:00Z",
  "suites": [
    {
      "id": "hmac-v1-sha256",
      "canonicalContract": "HMAC-REQUEST-V1",
      "status": "deprecated",
      "verificationEndsAt": "2027-03-31T00:00:00Z"
    },
    {
      "id": "hmac-v2-sha512",
      "canonicalContract": "HMAC-REQUEST-V2",
      "status": "preferred"
    }
  ]
}
~~~

This is an **illustrative path/schema**, not a mandatory standard well-known endpoint for all HMAC apps. Responses may include `ETag` and `Cache-Control: public, max-age=300` if policy allows.

**Discovery only hints at compatibility**; it never returns secrets, confirms whether a stranger's key ID exists, or claims an arbitrary client has been provisioned V2. Per-credential grants should only be returned via an authenticated/authorized management channel or dedicated provisioning docs.

### Protecting metadata authenticity

Metadata requires HTTPS with proper certificate verification. If distributed offline, via files/CDNs outside the trust boundary, or used as a long-lived minimum suite directive, a **metadata signature** and server-defined expiry may be needed.

`ETag` is a cache validator, **not a cryptographic signature**. `max-age` only controls HTTP caching; it does not prove a key is ACTIVE or that a registry has processed a revocation. If a client already holds a trusted V2 minimum suite, never drop down to V1 because of stale/forged metadata or a 401/503 on a V2 request.

## 5. Anti-downgrade rules in HMAC algorithms

**Downgrade** occurs when a request is verified under a weaker suite than policy intends, typically due to fallback, stale metadata, unsigned version headers, or verifiers trying multiple algorithms.

Security requirements:

- The client declares **one** exact suite ID; the verifier never passes arbitrary algorithm names directly to `Mac.getInstance`.
- `X-Signing-Suite` must appear exactly once, rejecting duplicates, case ambiguity, or comma lists.
- The suite ID must be **signed in the canonical request**.
- Pick one canonicalizer and one mapped secret/key ID; never `try all supported algorithms`.
- If a V1 key is REVOKED or V1 policy is disabled, even a cryptographically valid V1 MAC must be rejected.
- Clients must not automatically fall back V2→V1 after 401/503/timeout.
- If the server still accepts V1 during an intentional overlap, document the deadline and exactly which credentials are permitted.
- Secret material for V1/V2 should be independent or derived using a reviewed KDF with domain separation.

Anti-pattern example:

~~~java
// WRONG: client controls the primitive name without an allowlist.
Mac mac = Mac.getInstance(request.getHeader("X-Mac-Algorithm"));

// WRONG: one request tries multiple suites until one matches.
for (String algorithm : installedAlgorithms) {
    if (verifyWith(algorithm, request)) {
        return authenticatedPrincipal;
    }
}
~~~

Even when both V1 and V2 use strong cryptographic primitives, fallback can create **algorithm confusion**: signatures get interpreted under a different signing contract, omitting required signed fields.

### When is V1 valid during migration?

If policy and credential genuinely permit both V1 and V2, a client using V1 can still be accepted. `preferred=V2` in discovery does **not** mean `V1 disabled`. To enforce V2, update **effective server policy** and credential grants, and ensure every gateway/verifier blocks V1.

## 6. Putting suite ID into canonical bytes

An illustrative V2 contract:

~~~text
REQUEST-SIGNATURE
hmac-v2-sha512
POST
/api/hmac/orders?currency=VND
application/json
partner-a
partner-a-k4
tenant-a
2026-11-28T04:00:00Z
665d2d76-baf9-4208-b2fa-5cb4aac118d1
<lowercase-sha512-hex-of-raw-body>
~~~

Example rules: UTF-8 lines separated by `LF (0x0A)`, no trailing LF, `X-Signing-Suite` included in the signature via the second line. `REQUEST-SIGNATURE` acts as a domain separator. Body hash is computed over **raw body bytes after HTTP transfer decoding at the published trust boundary**, not a parsed and re-serialized body.

Two properties must be versioned independently in implementation:

- **Primitive algorithm:** `HmacSHA256` ↔ `HmacSHA512` changes the MAC algorithm/length.
- **Canonicalization contract:** V1 ↔ V2 may change ordering/formatting of signed headers, URI, or body digest.

Use suite IDs to tie together **a single tested combination**. Never let clients freely mix and match `X-Mac-Algorithm`, `X-Canonical-Algorithm`, and `X-Body-Digest` headers unless the server enforces an explicit validity matrix.

### Why sign timestamp/nonce/key ID?

- If the timestamp is unsigned, an attacker can alter it to extend the request's validity window.
- If the nonce is unsigned, an attacker can swap the nonce to evade the replay store.
- If the key ID is unbound, identity/key version confusion can occur.
- If the body digest header is trusted without checking actual body bytes, an attacker can alter the body while keeping the signature header valid.
- If the suite ID is unsigned, an attacker can tamper with the selector and exploit ambiguities between two verifiers.

Having a digest inside canonical bytes **does not by itself prove tenant authorization**: authorization is an independent step after authentication.

## 7. Runtime crypto support and startup readiness

Java 17 JCA/JCE can probe primitive availability:

~~~java
import javax.crypto.Mac;
import java.security.GeneralSecurityException;

final class CryptoCapabilityProbe {
    static boolean available(String jcaName) {
        try {
            return Mac.getInstance(jcaName)
                .getMacLength() > 0;
        } catch (GeneralSecurityException ex) {
            return false;
        }
    }
}
~~~

However, `getInstance` is **not enough** to consider a suite production-ready. Startup/readiness checks must confirm:

- `HmacSHA256`/`HmacSHA512` have an appropriate provider.
- `Mac.init` with a test key succeeds and known-answer vectors match.
- Body digest providers `SHA-256`/`SHA-512` work properly.
- JCA provider/HSM/FIPS deployment policies allow those operations.
- Matching versions of suite canonicalizers/HTTP adapters are deployed.
- The credential store holds the right key material or HSM handles.
- Every pod/gateway serving V2 routes has V2 capability, not just a single pod.
- Fail readiness or restrict routes if a **mandatory** suite cannot execute.

Do not enable `HmacSHA1` or `HmacMD5` merely because the provider includes them; a new application should select security-reviewed, policy-approved suites. HMAC-SHA256/SHA512 are reasonable examples, though evaluation depends on threat models and compliance needs.

## 8. Java 17: suite registry with a finite enum

To avoid accepting arbitrary algorithm names over HTTP, design a closed allowlist:

~~~java
import java.util.Arrays;

enum SigningSuite {
    V1_SHA256("hmac-v1-sha256",
        "HmacSHA256", "SHA-256", 32, "HMAC-REQUEST-V1"),
    V2_SHA512("hmac-v2-sha512",
        "HmacSHA512", "SHA-512", 64, "HMAC-REQUEST-V2");

    private final String wireId;
    private final String jcaMac;
    private final String bodyDigest;
    private final int macLength;
    private final String canonicalContract;

    SigningSuite(
            String wireId,
            String jcaMac,
            String bodyDigest,
            int macLength,
            String canonicalContract) {
        this.wireId = wireId;
        this.jcaMac = jcaMac;
        this.bodyDigest = bodyDigest;
        this.macLength = macLength;
        this.canonicalContract = canonicalContract;
    }

    String wireId() { return wireId; }
    String jcaMac() { return jcaMac; }
    String bodyDigest() { return bodyDigest; }
    int macLength() { return macLength; }

    static SigningSuite parseExactly(String input) {
        return Arrays.stream(values())
            .filter(s -> s.wireId.equals(input))
            .findFirst()
            .orElse(null);
    }
}
~~~

For V1 HMAC-SHA256, MAC length = 32 bytes, padded standard Base64 is typically 44 characters. V2 HMAC-SHA512 is 64 bytes, padded Base64 is 88 characters. Check **decoded length** and canonical encoding, rejecting truncated signatures.

Using an `enum` prevents clients from selecting `hmac-none`, miscased `HMAC-V2-SHA512`, or unexpected algorithms. The API must enforce exact matching rather than silently trimming or case-folding selectors unless permitted by contract.

## 9. Credential policy: runtime support is not a grant

~~~java
import java.util.Set;

record CredentialPolicy(
    String credentialId,
    String ownerClientId,
    boolean active,
    Set<SigningSuite> allowedSuites
) {}

final class EffectiveSuitePolicy {
    private final Set<SigningSuite> deployed;
    private final Set<SigningSuite> globallyAllowed;

    EffectiveSuitePolicy(
            Set<SigningSuite> deployed,
            Set<SigningSuite> globallyAllowed) {
        this.deployed = Set.copyOf(deployed);
        this.globallyAllowed = Set.copyOf(globallyAllowed);
    }

    boolean permits(
            SigningSuite candidate,
            Set<SigningSuite> routeAllowed,
            CredentialPolicy credential) {
        return candidate != null
            && credential != null
            && credential.active()
            && deployed.contains(candidate)
            && globallyAllowed.contains(candidate)
            && routeAllowed.contains(candidate)
            && credential.allowedSuites().contains(candidate);
    }
}
~~~

These `Set`s must come from **trusted server configuration and credential registries**, not client headers or bodies. Also check client/tenant enablement, key status/expiry, exact key material, and registry freshness per revocation requirements.

Key rotation moves `K3→K4` while potentially retaining suite V1; algorithm migration changes the primitive/canonical suite while possibly provisioning K4 concurrently. These are **two distinct axes**: never confuse key version with signing suite.

## 10. Capability endpoint and caching policy

A metadata document should contain:

| Field | Meaning | Control |
| --- | --- | --- |
| `schemaVersion` | Discovery format version | Allowlist parser |
| `revision` | Server policy/rollout revision | Not treated as a MAC/signature |
| `suites[]` | Advertised suite IDs | Server-defined constants |
| `status` | supported/preferred/deprecated | Clear semantics, grants no keys |
| `issuedAt/expiresAt` | Metadata freshness | TLS/signed distribution if needed |
| `verificationEndsAt` | Deadline to stop verifying old suite | Policy must enforce, not just display |
| `ETag` | HTTP caching | Not a security credential |
| `documentation` | Reference to canonical contract | Versioned documentation |

**Rollout ordering note:** only advertise V2 once all verifiers support V2, or accurately scope the supported route/cohort/region. If Gateway A supports V2, B only V1, and a load balancer distributes randomly, a global `V2 supported` response breaks clients.

Caching:

- A 5-minute metadata cache reduces discovery load.
- Key revocation or emergency disable may need to take effect **faster** than 5 minutes.
- Therefore, verifiers never make decisions from a client's metadata cache.
- When policy changes, invalidate server-side policy caches and monitor convergence.
- Clients already holding a V2 minimum suite do not fall back to V1 simply on discovery failure.

A public endpoint must never reveal which specific key IDs/tenants/clients have been provisioned which suite. When private capability details are needed, expose an **authenticated/authorized** management endpoint.

## 11. Failure cases and HTTP responses

| Scenario | Internal conclusion | Reference public status |
| --- | --- | --- |
| Unrecognized suite ID | `UNSUPPORTED_SUITE` | 400/401 per contract |
| Route disallows suite | `ROUTE_SUITE_DENIED` | 400/401 per contract |
| Credential not provisioned for suite | `SUITE_NOT_PROVISIONED` | Generic 401 |
| Bad MAC under allowed suite | `SIGNATURE_MISMATCH` | Generic 401 |
| V1 suite disabled for credential | `SUITE_POLICY_DENIED` | Generic 401 |
| Key revoked/expired | `CREDENTIAL_INACTIVE` | Generic 401 |
| Timestamp outside window | `TIMESTAMP_REJECTED` | Generic 401 |
| Nonce already claimed | `REPLAY_DETECTED` | Generic 401 |
| Secret/registry/nonce store unavailable | `AUTH_DEPENDENCY_UNAVAILABLE` | 503, fail closed |
| Runtime/HSM cannot execute required suite | `CRYPTO_RUNTIME_UNAVAILABLE` | 503 and fail readiness |
| Valid HMAC but lacking tenant permission | `ACCESS_DENIED` | 403/404 per policy |

An API can return a generic public response:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="api"

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED"
}
~~~

`WWW-Authenticate: HMAC realm="api"` is appropriate only when the application **has published that HMAC scheme**, not as a built-in Spring Security challenge. Public responses can group failure reasons to mitigate key/credential enumeration oracles; internal audits retain a controlled reason enum.

**Do not misuse HTTP 426 to demand switching to HMAC-SHA512**: 426 pertains to HTTP protocol upgrades, not application-specific signing algorithm changes.

## 12. Server pipeline: suite candidate → MAC → nonce → authorization

~~~mermaid
flowchart TD
    A["HTTP request + suite/key headers"] --> B["Bounded parse + reject duplicate"]
    B --> C{"Suite in allowlist?"}
    C -->|No| X["Reject, no default"]
    C -->|Yes| D["Lookup exact credential key ID"]
    D --> E{"Global/route/credential policy allows?"}
    E -->|No| X
    E -->|Yes| F["Build canonical bytes using ONLY this suite"]
    F --> G{"HMAC valid with exact suite secret?"}
    G -->|No| X
    G -->|Yes| H["Timestamp window and atomic nonce claim"]
    H -->|REPLAY| R["Reject replay"]
    H -->|UNKNOWN| U["Fail closed"]
    H -->|FIRST_USE| I["Build principal from registry"]
    I --> J{"Authorization tenant/action/resource?"}
    J -->|Deny| K["403/404"]
    J -->|Allow| L["Controller + business"]
~~~

**Never claim the nonce before the MAC is valid**, because someone without the shared secret could guess/observe nonces and pre-occupy slots (**nonce poisoning**). **Never** execute business logic before the nonce claim succeeds.

Using `(credentialId, nonce)` as the replay key protects the same nonce **across suites** for that credential. Using `(credentialId, suiteId, nonce)` requires a specific threat model because it creates distinct replay namespaces. If key rotation generates a new credential ID while the product requires anti-reuse across keys per client, pick the proper scope from the **trusted principal/registry**, not a client-declared tenant.

Before MAC verification, the suite is **untrusted input**, used only for candidate selection via the enum allowlist. It becomes part of authenticated evidence only once the MAC has verified the suite ID and relevant bytes.

## 13. Java 17: selecting one suite and one secret to verify

The snippet below illustrates the **MAC-only path**. An adapter must receive the real HTTP request, block duplicate headers, enforce body limits, normalize raw URI per contract, and extract signed values before instantiating `HmacProof`.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record HmacProof(
    String suiteId, String keyId,
    String method, String rawTarget,
    String contentType,
    String clientId, String targetTenant,
    String timestamp, String nonce,
    byte[] rawBody, String signatureBase64
) {}

interface CredentialDirectory {
    CredentialPolicy findExact(String keyId);
    byte[] secretFor(String credentialId, SigningSuite suite);
}

final class StrictSuiteMacVerifier {
    private final CredentialDirectory directory;
    private final EffectiveSuitePolicy suitePolicy;
    private final Set<SigningSuite> routeSuites;

    StrictSuiteMacVerifier(
            CredentialDirectory directory,
            EffectiveSuitePolicy suitePolicy,
            Set<SigningSuite> routeSuites) {
        this.directory = directory;
        this.suitePolicy = suitePolicy;
        this.routeSuites = Set.copyOf(routeSuites);
    }

    boolean verifyMac(HmacProof proof) {
        // Required fields are format-checked by the adapter,
        // non-null, and sourced from the actual HTTP request.
        SigningSuite suite =
            SigningSuite.parseExactly(proof.suiteId());
        if (suite == null) return false;

        CredentialPolicy c =
            directory.findExact(proof.keyId());
        if (!suitePolicy.permits(suite, routeSuites, c)) {
            return false;
        }
        if (!c.ownerClientId().equals(proof.clientId())) {
            return false;
        }

        // Must fetch the exact key material provisioned for the suite.
        byte[] key = directory.secretFor(
            c.credentialId(), suite);
        if (key == null || key.length == 0) {
            return false;
        }

        byte[] canonical = canonical(proof, suite);
        byte[] expected;
        try {
            Mac mac = Mac.getInstance(suite.jcaMac());
            mac.init(new SecretKeySpec(
                key, suite.jcaMac()));
            expected = mac.doFinal(canonical);
        } catch (GeneralSecurityException ex) {
            // Runtime error, not a wrong secret.
            throw new IllegalStateException(
                "crypto_runtime_unavailable", ex);
        }

        // Reject bad signature format, wrong length, and non-canonical
        // Base64; never fall back to hex/Base64url.
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(
                proof.signatureBase64());
        } catch (IllegalArgumentException ex) {
            return false;
        }

        if (supplied.length != suite.macLength()) {
            return false;
        }
        if (!Base64.getEncoder().encodeToString(supplied)
                .equals(proof.signatureBase64())) {
            return false;
        }

        return MessageDigest.isEqual(expected, supplied);
    }

    private static byte[] canonical(
            HmacProof p, SigningSuite suite) {
        try {
            byte[] digest = MessageDigest.getInstance(
                suite.bodyDigest()).digest(p.rawBody());

            String canonicalText = String.join("\n",
                "REQUEST-SIGNATURE",
                suite.wireId(),
                p.method(),
                p.rawTarget(),
                p.contentType(),
                p.clientId(),
                p.keyId(),
                p.targetTenant(),
                p.timestamp(),
                p.nonce(),
                HexFormat.of().formatHex(digest));
            return canonicalText.getBytes(
                StandardCharsets.UTF_8);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "digest_runtime_unavailable", ex);
        }
    }
}
~~~

This sample receives adapter-validated strings and only builds an **illustrative canonical profile**. It does **not itself verify** key ACTIVE freshness, tenant status, timestamp window, atomic nonce, proxy trust boundary, or body-size limits; `CredentialPolicy.active` is only part of the check. To be production-safe, add:

1. Parse exactly one `X-Signing-Suite` and one `X-Key-Id`, rejecting duplicate/case-ambiguous headers.
2. Bind method/URI/Content-Type/tenant, timestamp/nonce to **signed raw HTTP bytes** with a strict grammar.
3. Enforce body-size limits **before** array allocation; do not rely solely on `Content-Length`.
4. Look up the exact key ID with appropriate key/client/tenant status freshness.
5. Compute the MAC with **one** suite/key; no fallback on failure.
6. Only after a valid MAC, check timestamp, atomic nonce claim, and create the principal.
7. After authentication, enforce tenant/action/resource authorization.
8. With HSMs, replace `byte[]` with appropriate key handles/provider APIs without requiring secret export.

**Do not treat `boolean verifyMac` as complete authentication.** It is the core verifying signature suite selection; the system needs the full pipeline from section 12.

## 14. Spring Security 6: where does server capability live?

In Spring MVC/Servlet, implement via `SecurityFilterChain`, `OncePerRequestFilter`, and `AuthenticationManager`/`AuthenticationProvider`:

~~~text
HTTP request
  -> HMAC route matcher
  -> bounded raw body capture
  -> parse suite/key ID, strict signed-header validation
  -> AuthenticationManager
       -> provider checks server/route/credential suite policy
       -> one canonicalizer + one HMAC verifier
       -> timestamp + atomic nonce claim
       -> trusted authenticated principal
  -> AuthorizationManager (tenant/action/resource)
  -> Controller / business
~~~

Provider pseudocode:

~~~java
Authentication authenticateHmac(HmacAttempt attempt) {
    SigningSuite suite =
        SigningSuite.parseExactly(attempt.suiteId());
    CredentialPolicy credential =
        registry.findExact(attempt.keyId());

    if (!policy.permits(
            suite, allowedForRoute, credential)) {
        throw new BadCredentialsException(
            "authentication_failed");
    }

    verifyOneSuiteOrThrow(attempt, credential, suite);
    validateTimestamp(attempt.signedTimestamp(), clock);

    // Record nonce ONLY AFTER valid MAC.
    nonceStore.claimOrReject(
        credential.credentialId(), attempt.nonce());

    return trustedAuthenticationFromRegistry(credential);
}
~~~

This is **pseudocode**: `HmacAttempt`, registry, policy, nonce store, error handler, and the `AuthenticationProvider` interface are project-implemented. If the filter runs before `ExceptionTranslationFilter`, an `AuthenticationEntryPoint` is needed to map `AuthenticationException` to the response. `@RestControllerAdvice` does not automatically catch errors thrown before `DispatcherServlet`.

**Never log "HMAC valid" when only the MAC matched before the nonce was claimed.** When the replay store is unavailable, you must fail closed and create no principal.

### Spring WebFlux

WebFlux uses `SecurityWebFilterChain`, `ReactiveAuthenticationManager`, and `ReactiveSecurityContextHolder`. Body is a `Flux<DataBuffer>`: capture with size bounds, hash raw bytes per suite, release pooled buffers on complete/error/cancel, and replay for downstream. Never perform blocking Redis/vault calls on the event loop or add `onErrorResume` fallback from V2 to V1.

## 15. Phased V1→V2 rollout safely

Server capability migration must coordinate **server code, runtime providers, route policies, key provisioning, SDKs, and gateways**.

| Phase | Infrastructure | Credential/client | Exit criteria |
| --- | --- | --- | --- |
| 0: baseline | V1 enabled | K3/V1 ACTIVE | Golden V1 + replay regressions PASS |
| 1: deploy V2 code | V2 implemented, not yet advertised | Clients still use V1 | Provider self-tests, canonical V2 vectors PASS |
| 2: canary | V2 enabled on controlled route/cohort | K4/V2 provisioned for canary | V2 positive, negative downgrade, authz PASS |
| 3: dual support | V1 + V2 with deadline | Migrating clients hold two time-bounded key grants | All gateways/cohorts behave consistently |
| 4: prefer V2 | Advertise V2 preferred, V1 deprecated | New client SDKs pick V2 | V1 telemetry declines |
| 5: enforce V2 | V1 denied for migrated credentials | K3 V1 revoked/disabled | Even valid V1 MACs are rejected |
| 6: retire V1 | Remove from verifiers once overlap ends | Clients use only V2 | Zero V1 accepted in any region |

Order to preserve:

1. Deploy verifiers/proxies **before** advertising V2.
2. Provision V2 keys/suite grants **before** asking clients to sign V2.
3. Test V2 with an independent signer, real nonce store, and real authorization.
4. Use policy allowlists for conditional enablement—never enable for all clients simply because the runtime has the provider.
5. Communicate deprecation deadlines and migration notices.
6. Transition from **preferred** to **required** via verifier policy changes, not metadata alone.
7. Ensure code rollbacks never **silently resurrect** revoked suites/keys.

### Rollback policy is a security decision

Once V1 is disabled due to a vulnerability, rolling back a release must not re-enable V1 via old configs. Restoring V1 requires explicit approval, threat assessment, and a time limit; if minimum security requirements are unmet, keep denying even if legacy clients break.

## 16. Capability consistency across gateways, regions, and load balancers

~~~mermaid
flowchart LR
    C["Clients V1/V2"] --> L["Load balancer"]
    L --> G1["Gateway A"]
    L --> G2["Gateway B"]
    G1 --> V1["Verifier A"]
    G2 --> V2["Verifier B"]
    V1 --> R[("Shared nonce store")]
    V2 --> R
    V1 --> P["Backend + authorization"]
    V2 --> P
    M["Capabilities metadata"] -. "Advertises scoped support" .-> C
~~~

If Gateway A supports V2 while Gateway B does not, advertising "V2 supported globally" is **false** when clients can hit B randomly.

Controls:

- Roll out V2 code to every verifier before advertising.
- Route V2 only to capable cohorts/regions and document the scope explicitly.
- Fail readiness on pods lacking required providers/canonicalizers.
- Never auto-fallback on the server when a pod lacks suite support.
- Test failover and retries across different gateways.
- Track per-region suite policy revisions and accepted requests.

If the gateway verifies HMAC and the backend receives a principal, the backend must verify mTLS/peer identity or a signed internal assertion binding issuer, audience, expiry, method/URI, and body digest. Never trust `X-Authenticated-Client` from the Internet. If the gateway claims the client nonce, the backend **must not re-claim that exact nonce on the same key**; use an assertion `jti` or separate internal replay namespace if needed.

### Canonicalization across proxies

V1 and V2 may differ in handling queries, signed Host, or body digests. When a proxy rewrites `/public/orders` → `/internal/orders`, the contract must specify the raw target at the **verification point**. A backend endpoint reading `getRequestURI()` after rewrite does not automatically know the original raw target signed by the client; original metadata may only be trusted from an authenticated gateway, never a client-supplied `X-Original-URI`.

Test each suite for duplicate queries, `%2F`/`%2f`, `+`/`%20`, Content-Type, gzip, HTTP/1.1↔HTTP/2, and header normalization.

## 17. Key lifecycle, revocation, and capability migration

Algorithm migration does not replace the **credential lifecycle**. A credential may be:

- `ACTIVE` and allowed only for V1.
- `ACTIVE`, granted both V1+V2 during overlap.
- `ACTIVE`, requiring V2; V1 denied.
- `EXPIRED`, `REVOKED`, or client `DISABLED`: no suite is accepted.

Test matrix:

| Key/policy | Signature | Outcome |
| --- | --- | --- |
| K4 ACTIVE, V2 only | V2 MAC with K4/V2 secret | Pass if timestamp/nonce fresh |
| K4 ACTIVE, V2 only | Valid V1 MAC with old secret | Reject by policy |
| K4 ACTIVE, V2 only | V2 MAC with K3/V2 secret | Reject MAC/key mismatch |
| K3 ACTIVE, V1 overlap | Valid V1 MAC | Pass only within window |
| K3 REVOKED | Valid V1 MAC with K3 | Reject even though MAC is mathematically valid |
| K4 ACTIVE but secret manager times out | Any | Fail closed; do not use a default secret |
| Client owner disabled | Valid V2 MAC | Reject per client state |
| Target tenant lacks grant | V2 MAC, fresh nonce | Authentication may pass; authorization denies |

**Never try an older secret after a MAC fails**: `X-Key-Id` must resolve the exact secret version. During rotation, key IDs should not be reused for different secrets. If multiple secrets are provisioned under one credential, suite-to-key mapping must be explicit and reviewed.

If the same request is re-signed under another suite, the nonce scope must match the threat model; never casually create new namespaces per suite.

## 18. Emergency suite revocation capability

Consider a scenario: the V1 canonicalizer accidentally omits a critical signed header. The HMAC primitive remains strong, yet the protocol has an integrity flaw. You need the ability to **disable** V1 at the verifier:

1. Identify affected clients/routes/regions.
2. Update global/route/credential policy to deny V1.
3. Distribute the policy revision to verifiers; enforce freshness bounds.
4. Test that a request with a **valid V1 MAC** is rejected after the policy update.
5. Test that V2 still passes when V2 credentials are provisioned and fresh nonces are used.
6. Revoke/rotate V1 keys if necessary.
7. Update capability metadata and purge caches/ETags if required by policy.
8. Monitor all gateways/regions; alert if any V1 requests are still accepted.
9. Application rollbacks must not re-enable the denied V1 suite.

A discovery response ceasing to list V1 **does not prove** V1 is blocked at the verifier. Likewise, publishing a revocation event does not prove every cache has updated; active probes and safety deadlines are required.

## 19. Monitoring: spotting suite errors and rollout progress

Possible logical metrics:

| Metric | Bounded labels | Meaning |
| --- | --- | --- |
| `hmac.authentication.attempts` | `suite`, `route`, `result`, `reason` | HMAC requests by suite/outcome |
| `hmac.suite.policy.denied` | `suite`, `route`, `reason` | Suites rejected by effective policy |
| `hmac.crypto.selftest` | `suite`, `status` | Provider readiness |
| `hmac.capability.policy_revision` | `region`, `revision_group` | Rollout convergence |
| `hmac.credential.provisioning` | `suite`, `stage` | Whether clients have V2 keys provisioned |
| `hmac.replay.claim.result` | `outcome` | Nonce first-use/replay/unknown |
| `hmac.authentication.duration` | `route`, `result` | Verifier cost per traffic |

Use `suite` from the allowlist enum and `route` from route groups, never raw arbitrary suite headers. Never put key IDs, client IDs, tenant IDs, nonces, raw paths, signatures, or secrets in metric labels.

Track:

- V1/V2 accepted ratio and V1 traffic decline.
- `SUITE_NOT_PROVISIONED` counts as clients migrate.
- Intermittent 401/503s per gateway after V2 rollout.
- Crypto self-test failures and pod readiness.
- Stale key/policy revisions after an emergency disable.
- Replay spikes and nonce store latency while multiple suites are active.
- Rising signature mismatches from canonicalization/version drift.
- Valid HMAC yet authorization denied: a permissions issue, **not suite support**.

**Do not** emit a metric `component="raw_target"` just because a MAC failed; isolating broken fields requires ground-truth test vectors/diagnostics. Public errors must avoid creating internal key/grant enumeration oracles.

## 20. Golden vectors and cross-SDK contract testing

Each suite needs an independent set of conformance fixtures:

| Test artifact | Input | Expected |
| --- | --- | --- |
| Canonicalization | Method/raw URI/headers/body bytes | **Exact canonical UTF-8 bytes** |
| Body digest | Raw body bytes | Exact SHA-256/SHA-512 digest |
| HMAC primitive | Test secret + message | Independently verified MAC bytes |
| Wire encoding | MAC bytes | Canonical padded Base64 |
| HTTP verification | Signed request + registry/Clock/nonce fixture | Pass/reject and internal reason |
| Gateway E2E | Signed request through real proxy | Correct signature/identity/nonce at trust boundary |

A widely used HMAC-SHA256 primitive vector: 20-byte key `0x0b` and ASCII message `Hi There` yields expected hex:

~~~text
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
~~~

This is a **primitive test**, not the V1 signature of the illustrative HTTP request. V2 HmacSHA512 needs a different expected MAC, computed and verified by an independent implementation; never generate expected values with the very function under test.

### Variants to test

- Same raw body split into different chunks → identical digest.
- Query key ordering, duplicate queries, `%2F`, `+`, raw path through gateway.
- Header name casing, signed header OWS, duplicate headers.
- JSON body whitespace, Unicode, gzip Content-Encoding, and empty bytes.
- Changing `X-Signing-Suite` while keeping the signature → reject.
- Right suite with wrong secret/key ID → reject.
- Nonce/timestamp tampering → HMAC mismatch.
- V1 disabled, valid V1 MAC → policy reject.
- Valid HMAC but tenant lacks grant → 403/404 authorization.

Client SDKs may use Java, Go, Python, or Node.js; every implementation must run **the same golden fixtures**, not just round-trips against a server sharing the same canonicalizer library.

## 21. JUnit 5: effective capability policy

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.EnumSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

class EffectiveSuitePolicyTest {

    private final EffectiveSuitePolicy policy =
        new EffectiveSuitePolicy(
            EnumSet.allOf(SigningSuite.class),
            EnumSet.allOf(SigningSuite.class));

    @Test
    void runtimeSupportDoesNotGrantSuiteToCredential() {
        CredentialPolicy c = new CredentialPolicy(
            "partner-a-k4", "partner-a", true,
            Set.of(SigningSuite.V1_SHA256));

        var routes = EnumSet.allOf(SigningSuite.class);

        assertTrue(policy.permits(
            SigningSuite.V1_SHA256, routes, c));
        assertFalse(policy.permits(
            SigningSuite.V2_SHA512, routes, c));
    }

    @Test
    void routeCanDisableV1DespiteGlobalSupport() {
        CredentialPolicy c = new CredentialPolicy(
            "partner-a-k4", "partner-a", true,
            EnumSet.allOf(SigningSuite.class));

        assertFalse(policy.permits(
            SigningSuite.V1_SHA256,
            Set.of(SigningSuite.V2_SHA512), c));
    }

    @Test
    void revokedCredentialFailsEverySuite() {
        CredentialPolicy c = new CredentialPolicy(
            "partner-a-k4", "partner-a", false,
            EnumSet.allOf(SigningSuite.class));

        assertFalse(policy.permits(
            SigningSuite.V1_SHA256,
            EnumSet.allOf(SigningSuite.class), c));
        assertFalse(policy.permits(
            SigningSuite.V2_SHA512,
            EnumSet.allOf(SigningSuite.class), c));
    }

    @Test
    void rejectsUnknownSuiteWithoutDefault() {
        assertNull(SigningSuite.parseExactly("none"));
        assertNull(SigningSuite.parseExactly("hmac-v1-sha256 "));
        assertNull(SigningSuite.parseExactly("HMAC-V1-SHA256"));
    }
}
~~~

These tests prove only **policy selection**, not signature or nonce checks. Add integration tests through the real `SecurityFilterChain` with a **positive control**: K4/V2 provisioned, V2 request passes; same K4 sending a valid V1 MAC when V1 is disabled → rejected. If all requests return 401 due to a broken filter, a standalone negative test will pass falsely.

### MockMvc test skeleton

~~~java
@Test
void rejectsV1EvenIfV1MacIsCryptographicallyCorrect()
        throws Exception {
    fixtures.provisionKey("partner-a-k4", "v2");
    fixtures.enableRoute("orders", "v2");
    fixtures.useFixedClock("2026-11-28T04:00:00Z");

    var validV2 = independentSigner.signedPost(
        "hmac-v2-sha512", "partner-a-k4",
        "/api/hmac/orders", "{\"orderId\":\"o1\"}");
    mockMvc.perform(validV2)
        .andExpect(status().is2xxSuccessful());

    var validV1MacButDenied = independentSigner.signedPost(
        "hmac-v1-sha256", "partner-a-k4",
        "/api/hmac/orders", "{\"orderId\":\"o2\"}");
    mockMvc.perform(validV1MacButDenied)
        .andExpect(status().isUnauthorized());
}
~~~

This is a **skeleton**, not a standalone compilable class: `fixtures`, `independentSigner`, keys, and route configs are project-provided. Fresh nonces must be used for the two requests; the 401 test should assert internal reason `SUITE_POLICY_DENIED`, not `TIMESTAMP_OUT_OF_WINDOW`. If tests use static 2026 timestamps, inject an appropriate `Clock.fixed` into the verifier.

With `WebTestClient`, run equivalent tests through `SecurityWebFilterChain` and a reactive nonce store; verify cancellation/release of `DataBuffer`, and never `block()` on the event loop.

## 22. Server capability test matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| CAP-01 | JCA provider supports V1 | MAC/known-answer test PASS |
| CAP-02 | JCA provider cannot run V2 | V2 not advertised or routed to failing pod |
| CAP-03 | Global V1+V2, credential only V1 | V1 pass, V2 denied |
| CAP-04 | Route only V2, credential has both V1/V2 | V1 rejected |
| CAP-05 | Unknown suite or `none` | Reject, no unsigned mode |
| CAP-06 | Miscased/whitespace suite | Reject per exact grammar |
| CAP-07 | Two `X-Signing-Suite` headers | Reject duplicate |
| CAP-08 | Suite ID changed after signing | Signature mismatch |
| CAP-09 | Suite omitted from MAC canonical bytes | Negative test must catch it |
| CAP-10 | Valid V1 MAC while V1 disabled | Reject despite cryptographically valid MAC |
| CAP-11 | V2 valid secret + fresh nonce | Authentication passes |
| CAP-12 | K4 claims V2 but uses K3 secret | Reject, no fallback |
| CAP-13 | Key K3 REVOKED | Reject across all suites |
| CAP-14 | Client disabled | Reject |
| CAP-15 | Tenant disabled | Reject per policy |
| CAP-16 | V1 SHA-256 body digest | 32 bytes/64 lowercase hex |
| CAP-17 | V2 SHA-512 body digest | 64 bytes/128 lowercase hex |
| CAP-18 | V1 canonical Base64 MAC | 32-byte MAC |
| CAP-19 | V2 canonical Base64 MAC | 64-byte MAC |
| CAP-20 | Wrong signature length/malformed Base64 | Reject |
| CAP-21 | Modify method/path/query/signed header | MAC mismatch |
| CAP-22 | Modify raw body/timestamp/nonce | MAC mismatch |
| CAP-23 | V2 first-use nonce | Atomic claim succeeds |
| CAP-24 | Replay same signature/nonce | Reject, no second business side effect |
| CAP-25 | Nonce reuse V1→V2 | Blocked per published scope |
| CAP-26 | Nonce store timeout/UNKNOWN | Fail closed |
| CAP-27 | Secret store unavailable | 503 or dependency error, no fallback |
| CAP-28 | Gateway A/B both support V2 | V2 passes through both |
| CAP-29 | Gateway B lacks V2 support | Do not advertise V2 globally or route to B |
| CAP-30 | Proxy rewrites canonical path | Test external/internal target contract |
| CAP-31 | Client spoofs gateway identity header | Does not bypass HMAC |
| CAP-32 | HTTP/1.1↔HTTP/2 | Header/raw-target parity per suite |
| CAP-33 | Public metadata contains per-client secrets | Privacy test FAILS |
| CAP-34 | Stale metadata cache | Verifier still enforces new policy |
| CAP-35 | Forged metadata asks to downgrade suite | Client refuses to lower minimum |
| CAP-36 | V1 deprecated yet still allowed | Can pass during overlap |
| CAP-37 | V1 disabled after deadline | Rejected across all verifiers |
| CAP-38 | Code rollback after V1 revocation | Does not automatically re-enable V1 |
| CAP-39 | V2 advertised while K4 unprovisioned | Reject K4/V2 |
| CAP-40 | HSM/V2 provider unavailable | Fail readiness/fail closed |
| CAP-41 | Large body exceeding size limit | 413, no unbounded buffering |
| CAP-42 | Valid V2 HMAC, wrong tenant permissions | 403/404, no data leak |
| CAP-43 | Unknown credential vs. wrong MAC | Public responses do not create a clear oracle |
| CAP-44 | Replay across another region | Per global anti-replay guarantee, no double-accept |
| CAP-45 | HMAC filter registered twice | No false self-replay |
| CAP-46 | Advertise V2 before full rollout | Test catches capability inconsistency |
| CAP-47 | Verifier tries multiple suites/fallback secrets | Security test FAILS |
| CAP-48 | Missing V2 golden vector | CI release gate blocks |

Scenarios CAP-01–20 suit unit/contract tests; CAP-21–27 and 39–45 suit Spring integration tests; CAP-28–38 and 46 suit gateway/E2E tests; CAP-02, 26–27, and 40 require fault injection. Never measure "support" solely with a single 2xx request.

## 23. Exercise: analyzing flawed capabilities in a rollout

A payment platform has:

~~~text
Old suite: hmac-v1-sha256
New suite: hmac-v2-sha512
Global server config: both enabled
Gateway A: V1 + V2 deployed
Gateway B: only V1 deployed
Credential partner-a-k4: V2 key NOT provisioned
Credential partner-b-k7: V2 key provisioned
Discovery: advertises V2 preferred for all clients
~~~

Observed issues:

- `partner-a` sending V2 always gets 401.
- `partner-b` sending V2 succeeds sometimes and fails sometimes depending on gateway.
- One SDK automatically retries V1 after V2 is rejected.
- One verifier tries the old K3 secret when K4 MAC fails and accepts the request.
- Ops removes V1 from discovery, yet old pods still accept validly signed V1 requests.

Analyze:

1. Why is `runtime supports V2` insufficient for K4?
2. Why does global discovery not reflect actual readiness?
3. What should the proper order of deploy, provision, canary, advertise, and enforce be?
4. Why is automatic client fallback after 401/503 dangerous?
5. Why is trying secret K3 after K4 MAC failure a key/algorithm confusion bug?
6. How must the suite ID be bound into canonical bytes?
7. If V1 and V2 share a credential and nonce, how should replay scope be designed?
8. Why does removing V1 from metadata not prove V1 is disabled?
9. Which negative tests catch V1 still being accepted on Gateway B?
10. Should HTTP 426 be used to "require new HMAC"?
11. How should monitoring separate provider, key provisioning, and signature mismatch errors?
12. Once V2 MAC/nonce pass but tenant policy denies, is that an authentication or authorization failure?

**Solution outline:** effective capability is the intersection of runtime/deployment/policy/route/credential. Provision V2 keys and deploy across the entire path before advertising. Never fall back after 401. Sign the suite ID, and verify exactly one suite and one key per request. Disabling must be enforced at the verifier, not just in metadata. Valid HMACs must still go through authorization.

## 24. Server capability implementation checklist

- [ ] Each signing suite has a fixed ID/version and contract for MAC, body digest, canonical request, and encoding.
- [ ] Distinguish implemented, runtime support, deployed, enabled, advertised, provisioned, and accepted.
- [ ] Runtime/provider/HSM self-tests use known-answer vectors, not just `getInstance`.
- [ ] Effective suite policy = intersection of global, route, deployment, and credential state/grants.
- [ ] Discovery uses HTTPS or signed metadata fitting the trust model, with schemaVersion/revision/expiry.
- [ ] Public metadata never leaks credential existence, key material, or tenant grants.
- [ ] Clients never lower minimum suite on timeout/401/stale metadata.
- [ ] Suite header is an untrusted selector parsed against an exact allowlist.
- [ ] Duplicate, unknown, empty headers and malformed Base64 are rejected.
- [ ] Suite ID, key ID, timestamp, nonce, and body digest are bound by HMAC.
- [ ] Verifier selects **one** suite and **one** secret by exact key ID, with zero fallback.
- [ ] Separate secrets per suite/key version or a reviewed KDF with domain separation.
- [ ] Key ACTIVE/REVOKED, client/tenant enablement, and freshness policy are always checked.
- [ ] Nonce claim is atomic **after valid MAC**, with cross-version scope defined.
- [ ] Secret manager/Redis/HSM unavailable fails closed, never entering unsigned/weak modes.
- [ ] Valid authentication is not authorization: check tenant/action/resource independently.
- [ ] MVC/WebFlux body capture is bounded; proxies preserve exact raw URI/headers/body per suite contract.
- [ ] All gateways/regions have consistent suite readiness and policy revisions before global advertisement.
- [ ] If the gateway verifies HMAC, the backend verifies internal mTLS/assertions bound to the request.
- [ ] Migration follows phases: deploy → provision → canary → dual support → enforce → retire.
- [ ] Rollbacks never silently resurrect disabled/revoked suites or keys.
- [ ] Byte-level and HMAC golden vectors are cross-checked independently across languages.
- [ ] CI runs selection policy, downgrade, nonce replay, proxy E2E, and fault injection tests.
- [ ] Monitoring uses finite labels by suite/route/result/region, excluding key ID, nonce, or signature.
- [ ] Emergency disable includes probes confirming V1 is rejected at **every** verifier.
- [ ] Public errors do not create key/suite enumeration oracles, and logs never expose secrets or sensitive bodies.

**Server capability is not a right decided by the client.** A server can implement multiple HMAC algorithms, yet only accept a specific suite when runtime, deployment, route, policy, and credential all permit it; the suite ID must be protected by the signature itself. Safe algorithm agility demands consistent rollouts, anti-fallback/anti-downgrade controls, key lifecycles, replay nonces, and independent authorization—backed by conformance tests proving every gateway and client is signing **the exact same published contract**.
