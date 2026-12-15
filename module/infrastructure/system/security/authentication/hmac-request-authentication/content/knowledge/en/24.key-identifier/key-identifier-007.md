# Key ID and Tenants in HTTP Request Authentication with HMAC

> **Chapter:** Key identifier  
> **Lesson:** Key ID and tenant — accurately determining which shared secret is permitted to verify a request when a system serves multiple tenants, multiple clients, and multiple key generations.  
> **Scope:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. Authenticating HTTP requests with HMAC over a canonical request containing method, URI, signed headers, and body; preventing replay via timestamp/nonce, managing key rotation, testing proxies/gateways, and maintaining the boundary between **authentication** and **authorization**.

## 1. The Problem: The Same Key ID Can Exist Across Two Tenants

Suppose a payment API serves two independent businesses:

```text
tenant-a
  client-01
    key ID: shared-kid -> secret A

tenant-b
  client-01
    key ID: shared-kid -> secret B
```

Both use the exact same string `shared-kid`. There is **nothing wrong with this** if the key identifier contract is unique **within a tenant/client scope** rather than globally across the entire system.

However, if the verifier looks up the secret like this:

```java
// WRONG if Key ID is not globally unique:
SecretKey secret = globalKeys.get(request.header("X-Key-Id"));
```

then `shared-kid` could return the other tenant's secret. Consequences include sporadic authentication failures, polluted key caches, rejected legitimate requests, or—far worse—**misauthenticating the wrong identity/tenant** if downstream steps rely on unverified tenant fields.

An illustrative request:

```http
POST /v1/tenants/tenant-a/transfers?mode=commit HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Tenant-Id: tenant-a
X-Client-Id: client-01
X-Key-Id: shared-kid
X-Timestamp: 1795800000
X-Nonce: QW7TqnhFEcB7hKrLNZ5IQA
X-Idempotency-Key: transfer-101
Authorization: HMAC-SHA256 Credential="tenant-a/client-01/shared-kid", SignedHeaders="content-type;host;x-client-id;x-idempotency-key;x-key-id;x-nonce;x-tenant-id;x-timestamp", Signature="<base64url-hmac-sha256>"

{"transferId":"transfer-101","amountMinorUnits":100000}
```

Here:

- `tenant-a` is the subscriber/organization scope the request **claims**.
- `client-01` is the **claimed** client/service principal within that tenant.
- `shared-kid` is the **claimed** key record identifier.
- `Credential` repeats the triple above in the illustrative profile's Authorization parameter.
- HMAC is what tests whether the sender genuinely holds the corresponding secret.
- Which account can transfer funds is **a separate authorization decision**.

**Operational theorem:** `Key ID` is a *selector/hint* to locate a **candidate key**—not a secret, not proof of authentication, and not proof of tenant access rights.

### 1.1 Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish tenant ID, client ID, key ID, authenticated principal, and resource owner.
2. Design **composite key references** instead of looking up `kid` alone.
3. Bind tenant/client/key ID/audience/profile into the canonical HMAC request.
4. Prevent tenant confusion when path, host, headers, and Authorization Credential disagree.
5. Design caches, rotation, revocation, migrations, and audit trails scoped to the right tenant.
6. Write a Java 17 signer/verifier with a tenant-aware key resolver, MAC validation, timestamp/nonce, and authorization.
7. Test cross-tenant attacks, key ID collisions, proxy rewrites, and cross-tenant replay.

## 2. Four Identifiers That Must Never Be Conflated

| Name | Example | Where does it come from? | Trustworthiness before HMAC |
| --- | --- | --- | --- |
| **Tenant ID** | `tenant-a` | Host/path/header or internal data | Merely an assertion/routing hint if taken from request |
| **Client ID** | `client-01` | Signer's header/Credential | Merely an assertion |
| **Key ID (kid)** | `shared-kid` | Header/Credential to select key | Merely a selector |
| **Authenticated principal** | `tenant-a/client-01` | Result of valid MAC + key policy | Trusted within authentication and key policy scope |
| **Resource owner/tenant** | `tenant-a` | Route + database ownership/policy | Must be verified at authorization layer |

Note: the same client ID can be issued across multiple tenants, and one client can hold multiple key IDs during rotation. Conversely, one tenant holds many service principals. Never assume a one-to-one relationship.

### 2.1 Tenant ID Does Not Automatically Become the Principal

A request may contain:

```http
X-Tenant-Id: tenant-b
```

An attacker can send any arbitrary string here. **Even if the request is validly HMAC-signed with tenant-a's key**, that signature only confirms tenant-a/client emitted the request; it does not grant that client authority to act on tenant-b.

If the system takes the tenant from the path or host, it must cross-check against the **tenant authenticated after MAC** and resource access policies. Some products support formal delegation/cross-tenant access; that is an explicitly granted permission, not an automatic result of swapping a header.

### 2.2 Key ID Does Not Need to Be a Secret

A Key ID like `key-2026-11` or `shared-kid` can appear in controlled HTTP requests and logs. **Never build security around hiding `kid`.** HMAC relies on a high-entropy shared secret; knowing `kid` does not enable computing a valid tag.

Even so, key IDs can leak operational details if they contain sensitive tenant names, vault secret paths, personal names, or infrastructure topology. Prefer **opaque identifiers**, restrict syntax, and avoid logging unnecessary sensitive metadata.

### 2.3 Audience and Signing Profile Also Belong to Key Identity

Do not identify a key solely by:

```text
tenantId + keyId
```

if the same tenant has multiple clients, environments, or signing profiles. A safer reference:

```text
KeyRef {
    audience,
    tenantId,
    clientId,
    keyId,
    signingProfile
}
```

Example:

```text
(payments-api-prod, tenant-a, client-01, shared-kid, hmac-tenant-key-v1)
(payments-api-prod, tenant-b, client-01, shared-kid, hmac-tenant-key-v1)
```

These are **two distinct references**, even though `clientId` and `keyId` look identical. `audience` must come from server policy/trust boundary; never let a client alter an audience header to verify against a different system.

## 3. Proper Perspective on Key ID Uniqueness

There are three common choices:

| Policy | Advantage | Risk to manage |
| --- | --- | --- |
| Globally unique `kid` across entire system | Simpler lookup | Must still bind tenant; global ID does not replace authorization |
| Unique `kid` within each tenant | Lets each tenant use `primary` or `v1` | Must resolve by tenant + kid, plus client if needed |
| Unique `kid` within each client of a tenant | Fits multiple service principals with independent rotation | Requires composite tenant + client + kid |

This lesson chooses **`kid` unique within a client belonging to a tenant**, adding audience and signing profile to prevent cross-protocol key confusion.

This does not mandate every system follow that exact policy. If an organization uses globally unique UUID key IDs, it should still record tenant/client ownership and **verify exact ownership** on every verification.

### 3.1 Example "Duplicate `kid`" Bug in Caching

```java
// Dangerous:
Map<String, byte[]> cacheByKid;

// Tenant A loads cacheByKid["shared-kid"] = secretA.
// Tenant B loads cacheByKid["shared-kid"] = secretB.
// A's next request could be checked against secretB.
```

Change to:

```java
record KeyRef(
    String audience,
    String tenant,
    String client,
    String kid,
    String profile) {}

Map<KeyRef, KeyMaterial> cacheByKeyRef;
```

Use a typed composite key or an unambiguous prefix-free/length-prefixed encoding; never concatenate arbitrary strings if components could contain delimiters.

### 3.2 Negative Result Caching Must Also Be Tenant-Scoped

A "key not found" cache structured as `missing["shared-kid"]` can cause tenant B to suffer because tenant A lacked the kid. Negative caches must also:

- Be keyed by the full composite reference.
- Have bounded TTLs and invalidate upon new key issuance.
- Never mask newly provisioned keys after rotation.
- Never store responses carrying secrets or another tenant's metadata.

Never fall back from `tenant-a/client-01/shared-kid` to `default/shared-kid` just to "make the request work." Any fallback must be an explicit policy; in this profile **there is zero fallback**.

## 4. Threat Model: Where Is Tenant Confusion Dangerous?

An HMAC request passes through multiple layers:

```mermaid
flowchart TD
    A["External HTTP request"] --> B["Ingress / gateway parse path, host, signed fields"]
    B --> C["Candidate KeyRef from tenant + client + kid + audience + profile"]
    C --> D["Tenant-scoped key resolver"]
    D --> E{"Key active, belongs to exact owner?"}
    E -->|No| R["Reject"]
    E -->|Yes| F["Canonical bytes include tenant/client/kid/path/headers/body"]
    F --> G["HMAC-SHA256 and constant-time compare"]
    G --> H{"MAC valid?"}
    H -->|No| R
    H -->|Yes| I["Authenticated principal = owner of KeyRef"]
    I --> J["Cross-check route tenant + signed tenant"]
    J --> K["Timestamp, nonce; resource/tenant authorization"]
    K --> L["Idempotency + business operation"]
```

Common vulnerabilities:

1. **Cross-tenant key lookup:** cache keyed only by `kid`.
2. **Unsigned tenant:** key resolver reads tenant header, yet canonical message omits tenant, allowing post-sign tenant tampering.
3. **Confused deputy:** gateway authenticates with tenant A's key while backend picks tenant B's database/schema from another header.
4. **Host/path confusion:** signing `X-Tenant-Id` without signing/checking the path or authority containing the tenant.
5. **Client ID collision:** system treats `client-01` as a global principal while two tenants both have that client ID.
6. **Key ID enumeration:** overly specific error differences for existing vs. non-existent keys create a probing oracle.
7. **Revocation lag:** one node revokes tenant A's key while another still holds a stale cache.
8. **Tenant migration:** moving a tenant across regions or domains while still honoring requests signed for the old audience.
9. **Replay namespace confusion:** using `kid+nonce` or bare `nonce` with the wrong scope, causing false positives or missed reuse.
10. **Business idempotency leak:** caching results by idempotency key without tenant/client ownership, returning tenant A's receipt to tenant B.

### 4.1 Never Use Client-Claimed Tenant as Proof of Access

A verifier may use `X-Tenant-Id` **pre-MAC** as input to **locate a candidate secret**. That is reasonable when resource limits and key ownership policies are enforced.

Prior to valid MAC, however, that input remains untrusted. Never:

- Grant tenant privileges.
- Select a database to read sensitive tenant-scoped data.
- Record a replay nonce as though it were verified.
- Create a tenant-owned idempotency record.
- Emit an audit event stating "tenant A authenticated" simply because the header said so.

Once the MAC passes, the true identity is the **key owner** returned by the resolver; verify it against the tenant/client/kid in the message and actual context.

### 4.2 Source of Truth for Tenant

Depending on architecture, the resource tenant may come from:

- Route `/v1/tenants/{tenantId}/...`.
- Verified domain/authority via a trusted gateway.
- Database ownership mapping (`accountId → tenantId`).
- A formally delegated principal authorized on another tenant.

**There is no universal header that is always the source of truth.** In this example, the path tenant is the context that must match the authenticated tenant, while database authorization still verifies ownership of the actual resource.

## 5. Selecting Credentials and Avoiding Parser Ambiguity

Illustrative profile:

```text
Authorization: HMAC-SHA256 Credential="<tenant>/<client>/<kid>", SignedHeaders="<list>", Signature="<tag>"
```

Example:

```text
Credential="tenant-a/client-01/shared-kid"
```

Headers `X-Tenant-Id`, `X-Client-Id`, and `X-Key-Id` also appear for compatibility with HTTP filters. Because **two places declare the same information**, the profile requires:

\[
\text{Credential tenant/client/kid} =
\text{X-Tenant-Id/X-Client-Id/X-Key-Id}.
\]

If they disagree, **reject** rather than silently preferring Credential or headers by precedence.

### 5.1 A Single Source Would Be Simpler

In a real API, you can choose **Credential alone** carrying tenant/client/kid and put Credential in the canonical message without duplicating `X-*` headers. Or use only the three signed headers alongside a differently formatted signature header.

What matters is not the number of fields, but **an unambiguous contract** that binds all identity selectors into the HMAC under server policy.

### 5.2 Grammar Should Be Narrow and Versioned

Example profile:

```text
tenant-id: [a-z0-9][a-z0-9-]{0,47}
client-id: [a-z0-9][a-z0-9-]{0,47}
key-id:    [a-z0-9][a-z0-9-]{0,47}

Credential = tenant-id "/" client-id "/" key-id
```

All strings are lowercase ASCII without `/`, `:`, whitespace, CR/LF, or Unicode. This is an **illustrative policy**, not a universal constraint for all multi-tenant systems.

Systems with Unicode tenant IDs or different path formats need a specified mapping/IDNA/escaping step rather than feeding unnormalized data into key resolvers or caches and hoping layers agree.

### 5.3 Duplicate Headers and Credential Parameters

Reject if present:

```http
X-Tenant-Id: tenant-a
x-tenant-id: tenant-b
```

HTTP header names are case-insensitive. If a proxy or framework merges two values into a comma-separated list, reject values failing the grammar; ideally **block duplicates at the hop that still sees raw header lines**.

Likewise, `Authorization` must not have multiple values for the scheme, multiple `Credential` params, or differing key IDs where a parser picks first or last. Never parse broad schemes with `split(",")` lacking quoted-string rules; narrow profiles can use a strict, fully anchored parser.

## 6. Canonical Request Must Bind Tenant and Key ID

A design signing only:

```text
method + LF + rawTarget + LF + bodyHash
```

omits tenant and key ID, creating **credential swapping** or cross-context confusion risks whenever the key resolver and backend trust unsigned fields.

Profile `hmac-tenant-key-v1` requires:

```text
hmac-tenant-key-v1
payments-api-prod
tenant-a
client-01
shared-kid
tenant-a/client-01/shared-kid
POST
/v1/tenants/tenant-a/transfers?mode=commit
content-type;host;x-client-id;x-idempotency-key;x-key-id;x-nonce;x-tenant-id;x-timestamp
content-type:application/json
host:api.example.test
x-client-id:client-01
x-idempotency-key:transfer-101
x-key-id:shared-kid
x-nonce:QW7TqnhFEcB7hKrLNZ5IQA
x-tenant-id:tenant-a
x-timestamp:1795800000
<sha256-lowercase-hex-of-raw-body>
```

Here:

| Canonical part | Why bind it? |
| --- | --- |
| `hmac-tenant-key-v1` | Prevents signing profile/version confusion |
| `payments-api-prod` | Prevents replaying requests against another audience |
| `tenant-a` | Binds tag to asserted/policy-selected tenant |
| `client-01` | Binds tag to client identity |
| `shared-kid` | Binds tag to key selector |
| `tenant-a/client-01/shared-kid` | Binds the exact Authorization Credential |
| `POST` | HTTP action |
| Raw target containing `tenant-a` | Prevents tampering with route/resource tenant |
| Canonical `SignedHeaders` | Prevents dropping a signed field from policy |
| Each `name:value` | Protects signed HTTP header values |
| Body digest | Protects payload bytes |

Some information appears **twice** (standalone tenant/client/kid and inside Credential/headers) to make binding explicit for practice. A production profile can eliminate duplication if it remains unambiguous and all parties follow the exact versioned format.

### 6.1 Exact Byte-Level Rules

- Encoding: UTF-8; all illustrative metadata is ASCII-only.
- Line separator: single LF byte `0x0A`.
- No CRLF and no trailing LF.
- Header names: lowercase ASCII, ordinal sorted.
- Fixed required `SignedHeaders`: `content-type;host;x-client-id;x-idempotency-key;x-key-id;x-nonce;x-tenant-id;x-timestamp`.
- Values: printable ASCII with no whitespace/CR/LF in this profile; each field has one valid value.
- Body digest: SHA-256 of **raw body bytes**, 64 lowercase hex chars.
- Signature: full 32-byte HMAC-SHA256, unpadded Base64URL (43 chars).

```text
bodyHash = lowercase_hex(SHA256(rawBodyBytes))
canonicalBytes = UTF8(joinWithLF(
  version, audience, claimedTenant, claimedClient, claimedKid,
  credential, method, rawTarget, signedHeaderNames,
  for each signedHeaderName: name + ":" + value,
  bodyHash))
tag = HMAC_SHA256(resolvedTenantScopedSecret, canonicalBytes)
signature = BASE64URL_NO_PADDING(tag)
```

Never use a client-supplied canonical request string as the source of verification. The server must reconstruct it from the **actual request at the trust boundary**, using the exact method/path/host/headers/body processed by business logic.

### 6.2 Why Have Tenant in Both the URI and a Signed Header?

Those two locations play **different roles**:

- The URI denotes the resource/tenant targeted by the HTTP request.
- `X-Tenant-Id` denotes the tenant the client asserts as part of its credential.
- HMAC protects **both** from independent alteration.
- Post-MAC, the server verifies they **match or satisfy an explicit delegation policy**.

A valid HMAC for a request with `tenant-b` in the route and `tenant-a` in the credential **does not merge the two tenants into one identity**.

### 6.3 Exclude Signature from the Signed Message Itself

`Authorization` carries `Signature` (the HMAC tag), so the entire Authorization header cannot go into the canonical message without circular self-reference. The example binds `Credential` and `SignedHeaders` only, then computes the tag and formats `Authorization`. No circular signing occurs.

## 7. Distinguishing Authentication Errors, Tenant Mismatch, and Authorization

A solid verifier enforces multiple gates:

| Case | Suggested internal outcome | Reason |
| --- | --- | --- |
| Tenant/client/kid fails grammar | `BAD_FORMAT` | Malformed input |
| Key reference does not exist | `AUTH_FAILED` | No candidate key in the right scope |
| Key revoked/expired | `AUTH_FAILED` | Disallowed by key policy |
| Wrong HMAC | `BAD_SIGNATURE` internally | Secret/canonical bytes mismatch |
| Valid HMAC, route tenant differs from principal tenant | `TENANT_MISMATCH` | Disallow cross-tenant access outside policy |
| Valid HMAC and matching tenant, missing resource permission | `FORBIDDEN` | Independent authorization |
| Valid MAC/time/rights, nonce already used | `REPLAY` | Replay defense |
| Replay store unavailable | `STORE_UNAVAILABLE` | Cannot confirm nonce is fresh |

**Do not necessarily expose these internal codes to clients.** Public APIs can collapse authentication failures into a generic response to curb account/key enumeration; access-restricted diagnostics preserve detailed categories.

### 7.1 Valid MAC Does Not Imply Permissions Within the Tenant

A service principal may hold a valid key to call a **status-read** endpoint yet lack `transfer.create` permission. In that case:

```text
key owner = tenant-a/client-01
HMAC = valid
nonce = new
route tenant = tenant-a
requested action = transfer.create
authorization = DENY
```

The server must reject at authorization. Holding a shared secret does not authorize acting on every account within that tenant, let alone accessing another tenant's resources.

### 7.2 Cross-Tenant Delegation Must Be Explicit

Some architectures allow a third-party service to act on another tenant via consent or delegated scope. In that case:

- The authenticated principal still comes from the key owner.
- The target tenant comes from the trusted resource/route.
- Policy explicitly checks `principal -> action -> targetTenant/resource`.
- Audits record both **actor tenant** and **target tenant**.
- Canonical signature still protects route and selector.

Never implement delegation by unconditionally skipping tenant equality checks.

## 8. Java 17: Tenant-Aware Key ID Resolver and HMAC Verifier

The Java 17 example below uses only the JDK and **sends no real HTTP traffic**. It fixes a single signing profile to highlight the constraints:

1. Two tenants share `client-01` and `shared-kid`, yet have **different secrets**.
2. The key resolver uses composite `KeyRef(audience, tenant, client, kid, profile)`.
3. Tenant/client/kid appear in both Credential and signed headers; the verifier enforces agreement.
4. Canonical bytes bind tenant/client/kid, credential, method, raw target, required `SignedHeaders`, and raw body digest.
5. Tags are compared with `MessageDigest.isEqual` after strict Base64URL decoding.
6. Keys carry active/revoked status and validity intervals evaluated against the server clock.
7. The verifier separates valid MAC from route tenant access and action permissions.
8. Signed timestamp/nonce are checked; the demo replay store uses typed `ReplayKey` and atomic in-memory insertion.
9. Negative tests cover cross-tenant routes, wrong secrets, revoked keys, duplicate headers, replay, and store unavailability.

**Limitations:** `SignedRequest` simulates inputs already parsed and split from Authorization params by an HTTP adapter. The code does not implement HTTP/2 parsing, TLS, a secret vault, Redis TTLs, database authorization, or business transactions. It must not be used verbatim as a production payment authenticator.

Save as `TenantKeyIdentifierDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TenantKeyIdentifierDemo {
    private static final String PROFILE = "hmac-tenant-key-v1";
    private static final String AUDIENCE = "payments-api-prod";
    private static final String HOST = "api.example.test";
    private static final String METHOD = "POST";
    private static final String ALGORITHM = "HmacSHA256";
    private static final long PAST = 300;
    private static final long FUTURE = 60;

    private static final String[] SIGNED_NAMES = {
        "content-type", "host", "x-client-id",
        "x-idempotency-key", "x-key-id", "x-nonce",
        "x-tenant-id", "x-timestamp"
    };
    private static final String SIGNED_HEADERS =
        String.join(";", SIGNED_NAMES);
    private static final Set<String> REQUIRED = Set.of(
        SIGNED_NAMES);

    private static final Pattern TARGET = Pattern.compile(
        "^/v1/tenants/([a-z0-9][a-z0-9-]{0,47})"
        + "/transfers\\?mode=commit$");
    private static final String ID_GRAMMAR =
        "[a-z0-9][a-z0-9-]{0,47}";

    private TenantKeyIdentifierDemo() {}

    record KeyRef(
        String audience, String tenant, String client,
        String kid, String profile) {}

    record KeyMaterial(
        byte[] secret, Instant activeFrom,
        Instant expiresAt, boolean revoked) {

        KeyMaterial {
            if (secret == null || secret.length < 32
                    || activeFrom == null || expiresAt == null
                    || !activeFrom.isBefore(expiresAt)) {
                throw new IllegalArgumentException("Bad key material");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }

        boolean active(Instant now) {
            return !revoked
                && !now.isBefore(activeFrom)
                && now.isBefore(expiresAt);
        }
    }

    static final class KeyDirectory {
        private final Map<KeyRef, KeyMaterial> keys;

        KeyDirectory(Map<KeyRef, KeyMaterial> entries) {
            keys = Map.copyOf(entries);
        }

        KeyMaterial findActive(KeyRef ref, Instant now) {
            KeyMaterial material = keys.get(ref);
            return material != null && material.active(now)
                    ? material : null;
        }
    }

    record Header(String name, String value) {}

    public record SignedRequest(
        String method,
        String rawTarget,
        List<Header> headers,
        String credential,
        String signedHeaders,
        String signature,
        byte[] body) {

        public SignedRequest {
            headers = List.copyOf(headers);
            body = body == null ? null : body.clone();
        }

        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    record ReplayKey(
        String audience, String tenant,
        String client, String nonce) {}

    static final class StoreUnavailable extends Exception {
        StoreUnavailable(String reason) {
            super(reason);
        }
    }

    interface ReplayStore {
        boolean claimOnce(ReplayKey key) throws StoreUnavailable;
    }

    // Single-JVM demo: atomic insert, no TTL, not durable.
    static final class MemoryReplayStore implements ReplayStore {
        private final Set<ReplayKey> used =
            ConcurrentHashMap.newKeySet();

        @Override
        public boolean claimOnce(ReplayKey key) {
            return used.add(key);
        }
    }

    @FunctionalInterface
    interface AuthorizationPolicy {
        boolean allowTransfer(KeyRef principal, String targetTenant);
    }

    enum Verdict {
        ACCEPTED, BAD_FORMAT, AUTH_FAILED,
        BAD_SIGNATURE, EXPIRED, FUTURE_TIMESTAMP,
        TENANT_MISMATCH, FORBIDDEN, REPLAY,
        STORE_UNAVAILABLE
    }

    static Map<String, String> strictHeaders(SignedRequest request) {
        if (request == null || request.headers() == null) {
            throw new IllegalArgumentException("Missing request");
        }

        Map<String, String> fields = new LinkedHashMap<>();
        for (Header header : request.headers()) {
            if (header == null || header.name() == null
                    || !header.name()
                        .matches("[A-Za-z][A-Za-z0-9-]{0,63}")
                    || header.value() == null
                    || header.value().isEmpty()
                    || header.value().length() > 128) {
                throw new IllegalArgumentException("Invalid header");
            }

            String name = header.name().toLowerCase(Locale.ROOT);
            if (!REQUIRED.contains(name)
                    || fields.containsKey(name)) {
                // Duplicate regardless of casing, or field outside profile.
                throw new IllegalArgumentException(
                    "Unexpected or duplicate header");
            }

            for (int i = 0; i < header.value().length(); i++) {
                char c = header.value().charAt(i);
                if (c < 0x21 || c > 0x7E) {
                    // No whitespace/CRLF/Unicode in this profile.
                    throw new IllegalArgumentException(
                        "Unsupported value character");
                }
            }
            fields.put(name, header.value());
        }

        if (!fields.keySet().equals(REQUIRED)) {
            throw new IllegalArgumentException(
                "Missing required signed header");
        }

        if (!"application/json".equals(fields.get("content-type"))
                || !HOST.equals(fields.get("host"))
                || !fields.get("x-tenant-id").matches(ID_GRAMMAR)
                || !fields.get("x-client-id").matches(ID_GRAMMAR)
                || !fields.get("x-key-id").matches(ID_GRAMMAR)
                || !fields.get("x-idempotency-key")
                    .matches("[A-Za-z0-9._-]{1,80}")
                || !fields.get("x-timestamp")
                    .matches("[1-9][0-9]{9,11}")
                || !validNonce(fields.get("x-nonce"))) {
            throw new IllegalArgumentException(
                "Invalid signed header semantics");
        }
        return fields;
    }

    static boolean validNonce(String nonce) {
        if (nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(nonce);
            return decoded.length == 16
                && Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(decoded).equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    static String targetTenant(String rawTarget) {
        if (rawTarget == null) {
            throw new IllegalArgumentException("Missing target");
        }
        Matcher matcher = TARGET.matcher(rawTarget);
        if (!matcher.matches()) {
            throw new IllegalArgumentException("Invalid raw target");
        }
        return matcher.group(1);
    }

    static byte[] canonicalBytes(
        SignedRequest request, Map<String, String> fields)
        throws GeneralSecurityException {

        if (!METHOD.equals(request.method())
                || !SIGNED_HEADERS.equals(request.signedHeaders())
                || request.body() == null
                || request.body().length == 0
                || request.body().length > 1_048_576) {
            throw new IllegalArgumentException(
                "Invalid method/profile/body");
        }

        // Path syntax must satisfy contract structure.
        targetTenant(request.rawTarget());

        String tenant = fields.get("x-tenant-id");
        String client = fields.get("x-client-id");
        String kid = fields.get("x-key-id");
        String expectedCredential = tenant + "/" + client + "/" + kid;

        if (!expectedCredential.equals(request.credential())) {
            throw new IllegalArgumentException(
                "Credential and header mismatch");
        }

        String digestHex = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(request.body()));

        List<String> lines = new ArrayList<>();
        lines.add(PROFILE);
        lines.add(AUDIENCE);
        lines.add(tenant);
        lines.add(client);
        lines.add(kid);
        lines.add(request.credential());
        lines.add(request.method());
        lines.add(request.rawTarget());
        lines.add(request.signedHeaders());

        for (String name : SIGNED_NAMES) {
            lines.add(name + ":" + fields.get(name));
        }
        lines.add(digestHex);

        return String.join("\n", lines)
            .getBytes(StandardCharsets.UTF_8);
    }

    static byte[] mac(byte[] secret, byte[] message)
        throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(message);
    }

    static byte[] randomKey(SecureRandom rng) {
        byte[] bytes = new byte[32];
        rng.nextBytes(bytes);
        return bytes;
    }

    static String randomNonce(SecureRandom rng) {
        byte[] bytes = new byte[16];
        rng.nextBytes(bytes);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(bytes);
    }

    static SignedRequest signForDemo(
        KeyRef ref, byte[] secret, String routeTenant,
        String nonce, String idempotencyKey, byte[] body,
        Clock clock) throws GeneralSecurityException {

        String rawTarget = "/v1/tenants/" + routeTenant
            + "/transfers?mode=commit";
        List<Header> headers = List.of(
            new Header("X-Nonce", nonce),
            new Header("X-Key-Id", ref.kid()),
            new Header("Host", HOST),
            new Header("X-Tenant-Id", ref.tenant()),
            new Header("Content-Type", "application/json"),
            new Header("X-Timestamp",
                Long.toString(clock.instant().getEpochSecond())),
            new Header("X-Client-Id", ref.client()),
            new Header("X-Idempotency-Key", idempotencyKey));

        SignedRequest draft = new SignedRequest(
            METHOD, rawTarget, headers,
            ref.tenant() + "/" + ref.client() + "/" + ref.kid(),
            SIGNED_HEADERS, "", body);

        byte[] tag = mac(
            secret, canonicalBytes(draft, strictHeaders(draft)));

        String signature = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(tag);

        return new SignedRequest(
            draft.method(), draft.rawTarget(), draft.headers(),
            draft.credential(), draft.signedHeaders(),
            signature, draft.body());
    }

    static Verdict verify(
        SignedRequest request,
        KeyDirectory directory,
        ReplayStore replayStore,
        AuthorizationPolicy policy,
        Clock serverClock)
        throws GeneralSecurityException {

        if (directory == null || replayStore == null
                || policy == null || serverClock == null
                || request == null) {
            return Verdict.BAD_FORMAT;
        }

        final Map<String, String> fields;
        final byte[] canonical;
        final String target;
        try {
            fields = strictHeaders(request);
            canonical = canonicalBytes(request, fields);
            target = targetTenant(request.rawTarget());
        } catch (IllegalArgumentException invalid) {
            return Verdict.BAD_FORMAT;
        }

        String tenant = fields.get("x-tenant-id");
        String client = fields.get("x-client-id");
        String kid = fields.get("x-key-id");
        KeyRef candidate = new KeyRef(
            AUDIENCE, tenant, client, kid, PROFILE);

        // Use unverified tenant ONLY to pick a CANDIDATE KEY.
        // Never treat it as principal until MAC matches.
        Instant now = serverClock.instant();
        KeyMaterial material =
            directory.findActive(candidate, now);
        if (material == null) {
            return Verdict.AUTH_FAILED;
        }

        if (request.signature() == null
                || !request.signature()
                    .matches("[A-Za-z0-9_-]{43}")) {
            return Verdict.BAD_FORMAT;
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder()
                .decode(request.signature());
        } catch (IllegalArgumentException malformed) {
            return Verdict.BAD_FORMAT;
        }

        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(supplied)
                    .equals(request.signature())) {
            return Verdict.BAD_FORMAT;
        }

        byte[] expected = mac(material.secret(), canonical);
        if (!MessageDigest.isEqual(expected, supplied)) {
            return Verdict.BAD_SIGNATURE;
        }

        long signedAt = Long.parseLong(fields.get("x-timestamp"));
        long nowSeconds = now.getEpochSecond();

        final long earliest;
        final long latest;
        try {
            earliest = Math.subtractExact(nowSeconds, PAST);
            latest = Math.addExact(nowSeconds, FUTURE);
        } catch (ArithmeticException overflow) {
            return Verdict.BAD_FORMAT;
        }

        if (signedAt < earliest) {
            return Verdict.EXPIRED;
        }
        if (signedAt > latest) {
            return Verdict.FUTURE_TIMESTAMP;
        }

        // Valid MAC evidence established for candidate -> principal.
        if (!candidate.tenant().equals(target)) {
            return Verdict.TENANT_MISMATCH;
        }

        // Authorization is a SEPARATE layer post-authentication.
        if (!policy.allowTransfer(candidate, target)) {
            return Verdict.FORBIDDEN;
        }

        ReplayKey replayKey = new ReplayKey(
            AUDIENCE, candidate.tenant(), candidate.client(),
            fields.get("x-nonce"));
        try {
            return replayStore.claimOnce(replayKey)
                ? Verdict.ACCEPTED : Verdict.REPLAY;
        } catch (StoreUnavailable unavailable) {
            return Verdict.STORE_UNAVAILABLE;
        }
    }

    static SignedRequest replaceHeader(
        SignedRequest request, String name, String newValue) {
        List<Header> changed = new ArrayList<>();
        for (Header header : request.headers()) {
            if (header.name().equalsIgnoreCase(name)) {
                changed.add(new Header(header.name(), newValue));
            } else {
                changed.add(header);
            }
        }
        return new SignedRequest(
            request.method(), request.rawTarget(), changed,
            request.credential(), request.signedHeaders(),
            request.signature(), request.body());
    }

    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();
        byte[] secretA = randomKey(rng);
        byte[] secretB = randomKey(rng);
        byte[] secretOld = randomKey(rng);
        byte[] secretNew = randomKey(rng);

        KeyRef refA = new KeyRef(
            AUDIENCE, "tenant-a", "client-01",
            "shared-kid", PROFILE);
        KeyRef refB = new KeyRef(
            AUDIENCE, "tenant-b", "client-01",
            "shared-kid", PROFILE);
        KeyRef refOld = new KeyRef(
            AUDIENCE, "tenant-a", "client-01",
            "old-kid", PROFILE);
        KeyRef refNew = new KeyRef(
            AUDIENCE, "tenant-a", "client-01",
            "new-kid", PROFILE);

        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant until = Instant.parse("2027-01-01T00:00:00Z");
        KeyDirectory directory = new KeyDirectory(Map.of(
            refA, new KeyMaterial(secretA, from, until, false),
            refB, new KeyMaterial(secretB, from, until, false),
            refOld, new KeyMaterial(secretOld, from, until, true),
            refNew, new KeyMaterial(secretNew, from, until, false)
        ));

        Clock clock = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"),
            ZoneOffset.UTC);

        byte[] body = (
            "{\"transferId\":\"transfer-101\","
            + "\"amountMinorUnits\":100000}"
        ).getBytes(StandardCharsets.UTF_8);

        ReplayStore sharedReplay = new MemoryReplayStore();
        AuthorizationPolicy allowWithinTenant =
            (principal, target) ->
                principal.tenant().equals(target);
        AuthorizationPolicy denyAll = (principal, target) -> false;

        // Tenant A and B both use kid="shared-kid".
        // Intentionally reuse the same NONCE across two tenants: separate scopes.
        String sameNonce = randomNonce(rng);
        SignedRequest firstA = signForDemo(
            refA, secretA, "tenant-a", sameNonce,
            "transfer-101", body, clock);
        SignedRequest firstB = signForDemo(
            refB, secretB, "tenant-b", sameNonce,
            "transfer-101", body, clock);

        System.out.println("Tenant A: " + verify(
            firstA, directory, sharedReplay,
            allowWithinTenant, clock));
        System.out.println("Tenant A exact replay: " + verify(
            firstA, directory, sharedReplay,
            allowWithinTenant, clock));
        System.out.println("Tenant B, same kid and nonce: " + verify(
            firstB, directory, sharedReplay,
            allowWithinTenant, clock));

        // Claimed tenant A yet tag computed with B's secret.
        SignedRequest wrongSecret = signForDemo(
            refA, secretB, "tenant-a", randomNonce(rng),
            "transfer-102", body, clock);
        System.out.println("Wrong tenant secret: " + verify(
            wrongSecret, directory, sharedReplay,
            allowWithinTenant, clock));

        // B validly signs a request targeting tenant A's path.
        SignedRequest crossTenant = signForDemo(
            refB, secretB, "tenant-a", randomNonce(rng),
            "transfer-103", body, clock);
        System.out.println("Cross-tenant route: " + verify(
            crossTenant, directory, sharedReplay,
            allowWithinTenant, clock));

        // Alter claimed tenant after signing; credential no longer matches.
        SignedRequest tampered = replaceHeader(
            firstA, "X-Tenant-Id", "tenant-b");
        System.out.println("Tampered tenant header: " + verify(
            tampered, directory, sharedReplay,
            allowWithinTenant, clock));

        // Revoked key: HMAC signed with old secret is still rejected.
        SignedRequest revoked = signForDemo(
            refOld, secretOld, "tenant-a", randomNonce(rng),
            "transfer-104", body, clock);
        System.out.println("Revoked key: " + verify(
            revoked, directory, sharedReplay,
            allowWithinTenant, clock));

        // New signed request with another active key during rotation.
        SignedRequest rotated = signForDemo(
            refNew, secretNew, "tenant-a", randomNonce(rng),
            "transfer-105", body, clock);
        System.out.println("Active rotated key: " + verify(
            rotated, directory, sharedReplay,
            allowWithinTenant, clock));

        // Real key, real MAC, right tenant, yet lacking permission.
        SignedRequest noPermission = signForDemo(
            refB, secretB, "tenant-b", randomNonce(rng),
            "transfer-106", body, clock);
        System.out.println("Valid MAC but no permission: " + verify(
            noPermission, directory, sharedReplay,
            denyAll, clock));

        // Duplicate case-insensitive header.
        List<Header> duplicate = new ArrayList<>(firstA.headers());
        duplicate.add(new Header("x-tenant-id", "tenant-a"));
        SignedRequest duplicateTenant = new SignedRequest(
            firstA.method(), firstA.rawTarget(), duplicate,
            firstA.credential(), firstA.signedHeaders(),
            firstA.signature(), firstA.body());
        System.out.println("Duplicate tenant header: " + verify(
            duplicateTenant, directory, sharedReplay,
            allowWithinTenant, clock));

        // Validly signed expired timestamp.
        SignedRequest expired = signForDemo(
            refA, secretA, "tenant-a", randomNonce(rng),
            "transfer-107", body,
            Clock.offset(clock, Duration.ofSeconds(-301)));
        System.out.println("Expired signed timestamp: " + verify(
            expired, directory, sharedReplay,
            allowWithinTenant, clock));

        ReplayStore unavailable = key -> {
            throw new StoreUnavailable("timeout");
        };
        SignedRequest fresh = signForDemo(
            refA, secretA, "tenant-a", randomNonce(rng),
            "transfer-108", body, clock);
        System.out.println("Replay store unavailable: " + verify(
            fresh, directory, unavailable,
            allowWithinTenant, clock));
    }
}
```

Compile and run with JDK 17:

```bash
javac -encoding UTF-8 TenantKeyIdentifierDemo.java
java TenantKeyIdentifierDemo
```

**Expected verdict output**:

```text
Tenant A: ACCEPTED
Tenant A exact replay: REPLAY
Tenant B, same kid and nonce: ACCEPTED
Wrong tenant secret: BAD_SIGNATURE
Cross-tenant route: TENANT_MISMATCH
Tampered tenant header: BAD_FORMAT
Revoked key: AUTH_FAILED
Active rotated key: ACCEPTED
Valid MAC but no permission: FORBIDDEN
Duplicate tenant header: BAD_FORMAT
Expired signed timestamp: EXPIRED
Replay store unavailable: STORE_UNAVAILABLE
```

### 8.1 Interpreting Notable Cases

- **Tenant A and B sharing `shared-kid`:** the resolver picks the right secret via composite `KeyRef`; no need to force `kid` globally unique just to avoid confusion.
- **Same nonce across A and B:** the example's replay namespace isolates by authenticated tenant/client. The first call for each tenant succeeds; replaying A's request is still blocked.
- **Wrong secret:** Request claims tenant A yet signs with B's secret → MAC mismatches A's secret. Knowing `kid` alone cannot impersonate tenant A.
- **Cross-tenant route:** B signs validly with B's key targeting tenant A's path → valid MAC, route vs. actor tenant mismatch → rejected.
- **Tampered tenant header:** Changing the tenant header while keeping the old Credential and tag → credential/header mismatch rejected before MAC.
- **Revoked key:** Never override revocation policy just because a tag computes validly with an old key.
- **Active key post-rotation:** A's new key resolves and verifies within A's scope; client identity does not change.
- **FORBIDDEN:** Successful authentication does not grant permission to create a transfer.
- **Replay store outage:** Unsure if nonce is fresh → fail closed.

### 8.2 Specific Limitations of the Example

**Never use the demo verbatim as a production verifier.**

1. `SignedRequest` is a simulated DTO, not an HTTP message properly handled by a parser, framework, and gateway.
2. The demo pre-splits `Credential`/`SignedHeaders`/`Signature`; production must parse `Authorization` by grammar and reject duplicates, quote/escape ambiguity, and HTTP/2 discrepancies.
3. `KeyDirectory` is an immutable Map holding test secrets; it lacks a vault, KMS, database, cache propagation, auditing, or secret zeroization.
4. `MemoryReplayStore` lacks TTLs, durability, cross-node consistency, and failover; production requires an appropriate atomic shared store.
5. `AuthorizationPolicy` in the demo is a stubbed decision interface; production needs permissions by tenant, resource ownership, action, and delegated scopes.
6. The demo accepts only a fixed set of signed headers and a narrow target regex; production must specify full request parsing/canonicalization and trust boundaries.
7. The code implements neither an idempotency store nor transactional side effects. `ACCEPTED` only means it passed **the demo's gates**, not that a financial transaction was recorded.
8. The console demo prints internal verdicts; public APIs must never turn key-existence or tenant-status errors into enumeration oracles.

## 9. Key Rotation: Tenant A Rotating Does Not Affect Tenant B

Rotation phase:

```text
tenant-a/client-01:
  old-kid -> secret A-old (revoked/retiring)
  new-kid -> secret A-new (active)

tenant-b/client-01:
  shared-kid -> secret B (active, independent)
```

Scenarios to distinguish:

| Scenario | Right outcome |
| --- | --- |
| Tenant A adds `new-kid` | None of B's keys are altered |
| Both A keys active during overlap | Whichever key ID the request specifies resolves to that exact key |
| A revokes `old-kid` | Never fall back to secret B or a default key |
| B has an `old-kid` with the same name | A's revocation never revokes B's independent key |
| Client A changes key ID on retry | Signed key ID + tag must update; still same principal/business operation |
| A changes signing profile version | Verifier accepts only policy-permitted profiles |
| Shared secret compromised | Revoke the exact key/owner; assess full blast radius |

### 9.1 Active Window by Clock and Timestamp

There are two distinct time checks:

1. **Request freshness:** signed timestamp falls within e.g. `now-300 ≤ signedAt ≤ now+60`.
2. **Key validity:** key is eligible at verification time per policy (`notBefore/notAfter/revoked`).

Some organizations also require the signing timestamp to fall inside the key's lifetime. If so, specify clock skew, grace periods, and `signedAt` handling explicitly; never assume "a request signed before key revocation is always valid" or "a key activated today may sign timestamps from yesterday."

The demo checks **key active at server `now`** alongside request freshness, without adding a `signedAt`-in-key-lifetime rule. That decision must be explicit in production.

### 9.2 Rotation and Cache Invalidation

Key resolver caches must key by the full composite reference, never by `kid` alone. When revoking/rotating:

- Propagate events by exact `KeyRef`.
- Never let stale caches keep honoring revoked keys past the allowed window.
- Align cache TTLs with the revocation SLA.
- Never retain secrets in logs, errors, or stack traces.
- Test across multiple API instances and regions during overlap.
- Never try all secrets sequentially until a MAC matches; requests must declare an explicit key selector.

### 9.3 Do Not Split the Nonce Namespace by Key ID Arbitrarily

If tenant A/client-01 uses nonce N to sign with the old key and then re-signs another request with the new key **still reusing nonce N**, anti-replay policy may require rejecting the second request.

Example namespace:

```text
hmac-replay:v1:<audience>:<authenticated-tenant>:<authenticated-client>:<nonce>
```

**There is no key ID** in this namespace because the profile mandates one-time nonces across client/tenant/audience throughout rotation.

This is an illustrative policy; if a system intentionally scopes by key ID, document and version the anti-replay impact clearly.

## 10. Replay Protection: Never Use an Unverified Tenant as a Trusted Namespace

Nonces must be HMAC-protected alongside tenant/client/kid. The server checks:

1. Field names/values, Credential, and SignedHeaders satisfy grammar with no duplicates.
2. Candidate key via `audience + tenant + client + kid + profile`.
3. Key active per policy.
4. Canonical bytes contain tenant/selector, method, target, signed timestamp, nonce, and body digest.
5. MAC matches via `MessageDigest.isEqual`.
6. Signed timestamp falls within the window.
7. Cross-check route/resource tenant against authenticated key owner; enforce authorization.
8. Atomically claim nonce within the **verified principal's scope**.
9. Only after all gates pass, hand off to the business idempotency/transaction layer.

### 10.1 Replay TTL

With a 300-second past allowance and 60-second future allowance, the maximum span from earliest receipt to the end of a signed timestamp's validity is:

\[
TTL_{\text{min}} \approx PAST + FUTURE = 360 \text{ seconds}.
\]

Fixed TTLs should add an appropriate margin for clock skew, TTL granularity, cross-instance variance, and operations; for example, **420 seconds** is an illustrative figure assuming a 60-second evaluated margin.

On single-primary Redis:

```redis
SET hmac-replay:v1:payments-api-prod:tenant-a:client-01:<nonce> 1 NX EX 420
```

`NX` provides atomic insert-if-absent on the primary, though it does not by itself guarantee durability under asynchronous replication/failover or global uniqueness across multiple active primaries. If the store times out or state is uncertain, **fail closed** and execute no side effects.

### 10.2 Is a Same-Nonce Request in Another Tenant a Replay?

Under the illustrative scope, the same nonce between **separately authenticated tenant A and tenant B** does not collide on the replay key. Claiming a nonce for A never consumes B's nonce.

Conversely, client A switching from `old-kid` to `new-kid` while reusing a nonce counts as a replay, since the uniqueness scope omits key ID.

This is why namespaces must be designed **around the authenticated principal**, never bare global nonces or individual key IDs.

## 11. Idempotency Keys and Tenants Across Retries

A signed HTTP request may be retried if the client misses the response. Rules:

```text
Attempt 1:
  tenant=tenant-a, client=client-01
  keyId=old-kid
  nonce=N1, timestamp=T1, signature=M1
  idempotencyKey=transfer-101

Attempt 2 (retry of same business intent):
  tenant=tenant-a, client=client-01
  keyId=new-kid (if rotation valid)
  nonce=N2 (NEW), timestamp=T2, signature=M2 (NEW)
  idempotencyKey=transfer-101 (UNCHANGED)
```

Idempotency scope should bind:

```text
(audience, authenticatedTenant, authenticatedClient,
 operationType, idempotencyKey)
```

**Never fold key ID and nonce** into the business idempotency key. Changing them on retry does not turn one transfer into a new transaction.

### 11.1 Avoiding Cross-Tenant Response Leaks

Two tenants might both send `X-Idempotency-Key: transfer-101`. If the server uses a global map keyed solely by key text, tenant B could receive tenant A's cached receipt.

You must:

- Authenticate the exact tenant/client via key policy and MAC.
- Verify authorization for the target/resource.
- Scope idempotency rows by authenticated tenant/client/operation.
- Bind a stable business fingerprint; reusing the same key with a different amount/currency/account must conflict.
- Return cached results only if permitted for the calling principal.

Idempotency retention usually lasts much longer than nonce replay TTLs and must align with retry/side-effect contracts, especially in payments.

## 12. Proxies/Gateways: Where Tenant Confusion Commonly Occurs

A request may traverse:

```text
Client -> CDN -> Gateway -> HMAC Filter -> Service -> DB
```

| Boundary | Common failure | Mitigation |
| --- | --- | --- |
| HTTP/1.1 `Host` | Host can be spoofed by client | Verify allowlist, bind authority/audience |
| HTTP/2 `:authority` | Disagrees with backend `Host` | Normalize per profile adapter, reject conflicts |
| Gateway path rewrite | `/tenants/A` becomes `/internal/B` | Preserve original verified target/tenant context |
| `X-Forwarded-Host` | Client-sent header trusted as gateway assertion | Gateway strips/recreates across trust boundary |
| Duplicate `X-Tenant-Id` | Proxy picks first, backend picks last | Reject duplicates at hop seeing raw field lines |
| Credential parser | Ambiguous list/quote/escape handling | Parse scheme strictly, single Credential |
| Key resolver cache | Cache keyed only by `kid` | Composite `KeyRef` with tenant/client/audience |
| Secret vault | Wrong secret path when tenant moves | Ownership check, no default fallback |
| Multi-region | Inconsistent revocation/key caches | Versioned invalidation and failover tests |
| Replay cache | Separate local states | Shared atomic store, explicit uniqueness scope |
| DB routing | Uses unsigned tenant header | Use authenticated principal + authorization |
| Observability | Logs full secret/canonical response | Redaction, low-cardinality metric labels |

### 12.1 Host and Tenant Subdomains

If a system uses:

```text
tenant-a.api.example.test
tenant-b.api.example.test
```

then authority can carry tenant context. HTTP/2 has `:authority` while HTTP/1.1 has `Host`. Define a single rule to determine tenant, normalize IDNA/default ports if needed, and verify the authority-derived tenant matches the key owner and authorization.

Never allow `Host: tenant-a...` alongside `X-Forwarded-Host: tenant-b...` to steer DB routing out of contract. That is a **confused deputy** variant: the verifier trusts one context while the backend executes against another.

### 12.2 Cross-Protocol Testing

Test requests with the same meaning traveling across:

- HTTP/1.1 client → backend directly.
- HTTP/2 client → gateway → HTTP/1.1 backend.
- Gateway preserving original target before/after rewrites.
- Gateway altering internal authority.
- Header names with varied casing or ordering.
- Duplicate tenant/client/key headers.
- Proxy retries re-sending the same signed nonce.
- Failover to a node with a different key cache or clock.

Lock down the **trust boundary** before implementation. Never try to match signatures over differing wire framing bytes if the canonicalization profile signs agreed semantics rather than raw transport framing.

## 13. Hiding Key and Tenant Details in Public Errors

Separate internal diagnostics from client-facing data.

**Do not return:**

```json
{
  "error": "Key shared-kid exists only in tenant-b",
  "vaultPath": "secret/payments/tenant-b/client-01/shared-kid",
  "validFrom": "2026-01-01T00:00:00Z"
}
```

This response leaks system topology, key policies, and aids tenant/key ID enumeration.

**Consider** a generic public authentication error per API contract, e.g.:

```json
{
  "error": "request_authentication_failed",
  "requestId": "req-correlation-example"
}
```

In internal observability, classify `unknown-key`, `key-revoked`, `bad-signature`, and `tenant-mismatch` under access control and retention policies; never log raw secrets or expected MACs. Key existence can still leak via lookup/cache timing; apply threat modeling, rate limits, caching policies, and probing-pattern alerts.

### 13.1 Do Not Conflate `403` and `401`

An API can return:

- `401`/authentication error code for missing keys or bad MACs.
- `403` for an authenticated principal lacking permissions.
- `400` for malformed input syntax.

Still, error grouping and timing must align with the contract and anti-enumeration needs. Never hardcode fixed HTTP status codes before establishing API policy. What is mandatory is **never executing business logic** when key, MAC, tenant, or permission checks fail.

## 14. Negative Testing and Tenant Protection Matrix

| Test | Input / Action | Expectation |
| --- | --- | --- |
| Two tenants sharing `kid` | A and B both have `shared-kid`, different secrets | Each valid request passes when composite lookup resolves accurately |
| Two tenants sharing client ID | Both use `client-01` | Principals never merged |
| Lookup keyed only by `kid` | Cache holds both A and B | Test catches secret collision/misrouting |
| B signs request for B's path | Valid B HMAC | Succeeds if B is authorized |
| B signs request for A's path | Valid B HMAC | `TENANT_MISMATCH` or delegation policy rejection |
| A claims tenant A using B's secret | HMAC computed with secret B | `BAD_SIGNATURE` |
| Tamper tenant header post-sign | Keep old Credential/tag | `BAD_FORMAT`/`BAD_SIGNATURE`, no business execution |
| Tamper Credential tenant post-sign | Keep old header/tag | Reject mismatch/MAC |
| Swap `kid` to another tenant's key | Keep old tag | Reject key owner/MAC |
| Non-existent `kid` | Random `kid` | Generic authentication failure |
| Revoked key | Valid MAC using old secret | Key policy rejects |
| Not-yet-active key | Future `notBefore` | Reject |
| Expired key | Server time outside active interval | Reject |
| Overlapping rotation | A has two active key IDs | Select exact key ID; never try all |
| Negative cache keyed by `kid` | A lacks `kid`, B has `kid` | Never falsely blocks B |
| Stale cache post-revocation | Node missing invalidation | Test propagation and revocation SLA |
| Duplicate `X-Tenant-Id` | Differing case | Parse rejects |
| Duplicate `X-Key-Id` | Two key IDs | Reject |
| Unicode/whitespace in key ID | Outside grammar | Reject |
| Host disagrees with expected audience | Signed/altered host | Reject |
| URI target tenant altered | Keep old tag | MAC mismatch |
| Expired signed timestamp | Signed at `now-301` | `EXPIRED` |
| Future signed timestamp | Signed at `now+61` | `FUTURE_TIMESTAMP` |
| Exact replay in A | Same nonce/tag | `REPLAY` |
| Same nonce in B | Scope B, valid B HMAC | No collision with A's replay per policy |
| Same nonce across A's rotation | Old/new key | Rejected as reuse under A's namespace |
| Store timeout | Claim status uncertain | Fail closed |
| Same idempotency text in A/B | Two cross-tenant operations | Cached results never leak across |
| Valid HMAC, missing permissions | Right tenant, missing action | `FORBIDDEN` |
| Explicit external delegation | Actor A on B's resource | Accepted only per policy/consent |
| Gateway rewrites `Host` | Proxy rewrite | Adapter trusted or MAC rejects |
| HTTP/2 → HTTP/1.1 | `:authority` mapping | No tenant confusion |
| Raw JSON bytes reformatted | Body digest differs | MAC mismatch |
| Multi-region split-brain | Two replay/idempotency owners | Proper consistency/fencing enforced |

### 14.1 Golden Test Vectors for Key ID/Tenant Binding

A cross-language vector set should include:

```text
profile: hmac-tenant-key-v1
algorithm: HmacSHA256
audience: payments-api-prod
tenant_id: tenant-a
client_id: client-01
key_id: shared-kid
credential: tenant-a/client-01/shared-kid
raw_target: /v1/tenants/tenant-a/transfers?mode=commit
method: POST
host: api.example.test
content_type: application/json
timestamp: <fixed-epoch-seconds>
nonce: <fixed-22-char-base64url>
idempotency_key: transfer-101
signed_headers: content-type;host;x-client-id;x-idempotency-key;x-key-id;x-nonce;x-tenant-id;x-timestamp
test_secret_hex: <32-byte-test-key>
raw_body_utf8_hex: <exact-json-body-bytes>
body_sha256_hex: <64-lowercase-hex>
canonical_utf8_hex: <exact-canonical-bytes>
hmac_tag_hex: <64-lowercase-hex>
signature_base64url: <43-char-tag>
```

`<...>` are **placeholders**, not computed vectors. When producing real vectors, use fixed test secrets, validate bytes/tags against an independent implementation, and add a vector B having **identical `kid`/client ID as A yet different secret and tenant**.

### 14.2 Testing Time-Dependent Caching and Rotation

With `Clock.fixed`, test:

- Before `activeFrom`.
- Exactly at `activeFrom`.
- Just before `expiresAt`.
- Exactly at `expiresAt`.
- Revocation while the key is inside its validity interval.
- Rotating A's key without disturbing B's key sharing the same `kid`.
- Cache refresh/invalidation and negative caching.
- Client signing a fresh attempt with the new key and the same idempotency key.

Key lifetime boundaries must be tested separately from the signed timestamp window. Never test only whether "`kid` exists," since keys are also constrained by audience, client, tenant, and active status.

## 15. Common Implementation Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Global `keys.get(kid)` | Mixes tenant/client keys | Composite `KeyRef` |
| Cache keyed only by tenant/kid | Two clients sharing `kid` collide | Add client/audience/profile |
| Failing to MAC-bind tenant/client/kid | Credential swapping/context confusion | Include selectors in canonical string |
| Trusting `X-Tenant-Id` pre-MAC | Tenant spoofing or poisoning | Use solely as lookup hint pre-auth |
| Inferring tenant only from untrusted `Host` | Host header spoofing | Gateway policy + authority validation |
| Signing header A while backend reads header B | Confused deputy | Single trusted request context |
| Returning cached results by global idempotency key | Cross-tenant data leak | Scope and authorization |
| Including `kid` in replay keys arbitrarily | Nonce reuse during rotation | Scope per principal/audience policy |
| Revoking on one node only | Stale secrets still accepted | Propagation/invalidation |
| Negative cache missing tenant | Blocks other tenants' keys | Composite cache key |
| Falling back to default tenant/key | Cross-tenant auth confusion | Fail closed |
| Returning "tenant/key exists" publicly | Enumeration oracle | Generic public errors |
| Auto-normalizing Unicode IDs | Parser mismatch | Explicit grammar/version |
| Duplicate tenant/kid headers | Verifier/backend pick differently | Reject duplicates |
| Valid MAC ⇒ automatically authorized | Cross-resource/tenant breach | Resource authorization |
| Moving tenant while keeping old audience unchecked | Cross-environment replay | Audience/version/migration policy |
| Using in-memory replay map in production | Replays across instances | Shared atomic state |
| Using one ID for key/nonce/idempotency | Conflates three distinct lifecycles | Separate distinct responsibilities |

## 16. Code Review Checklist for Multi-Tenant HMAC

1. **Key ID scope:** Is `kid` defined as unique globally, per tenant, or per client? Is it clearly documented?
2. **Key resolver:** Does it look up by `audience + tenant + client + kid + profile` or an equally unambiguous key?
3. **Key ownership:** Do vault/DB records enforce exact tenant/client ownership?
4. **Caching:** Do positive, negative, refresh, and revoke caches use composite keys and proper isolation?
5. **Signed selectors:** Are tenant, client, key ID, Credential, and signed-header list all protected by MAC?
6. **Audience/version:** Can messages ever be replayed against another API or environment?
7. **Authority:** Do `Host`/HTTP2 `:authority` and original request target enforce clear trust boundaries?
8. **Route tenant:** Post-MAC, is the target tenant checked against the authenticated principal and delegation policy?
9. **Header validation:** Are duplicates, CRLF, percent-encoding ambiguity, and invalid ID grammars rejected?
10. **Tag comparison:** Is strict Base64URL decoding paired with `MessageDigest.isEqual`?
11. **Key status:** Are active-from/until, revocation, and grace/overlap windows enforced per policy?
12. **Clock skew:** Is the signed timestamp evaluated against the server clock rather than treating client time as `now`?
13. **Replay:** Is atomic claim executed post-MAC/time in an authenticated tenant/client namespace with adequate TTL?
14. **Permissions:** Are actor, action, and resource ownership evaluated independently of possessing the secret?
15. **Retries:** Are nonce/timestamp/tag refreshed while keeping business idempotency key unchanged and tenant-scoped?
16. **Gateway:** Are rewrites, forwarded headers, HTTP/1.1↔HTTP/2 translations, and auto-retries tested?
17. **Observability:** Are secrets, full tags, and raw bodies excluded from logs, and public errors free of enumeration?
18. **Incident recovery:** Can one tenant/key be revoked independently without breaking another tenant sharing the same `kid`?
19. **Golden vectors:** Do cross-language tests and negative vectors cover mutated tenant/client/kid/path?
20. **Operational fail-closed:** Do key-store or replay-store failures halt business execution?

## 17. Practice Exercises

**Exercise 1 — Composite key:** Given `tenant-a/client-01/shared-kid` and `tenant-b/client-01/shared-kid`, sketch the lookup key for databases and caches. Explain why `kid` cannot be the sole key.

**Exercise 2 — Client ID collision:** Two services in different tenants are both named `client-01`. Add `client` to `KeyRef` and test that cache mapping never mixes owners.

**Exercise 3 — MAC binding:** Sign a request for tenant A, then edit `X-Tenant-Id` to tenant B while keeping the tag. Distinguish rejections caused by Credential/header mismatch vs. MAC mismatch.

**Exercise 4 — Valid signature, wrong route:** Use key B to validly sign a request targeting `/tenants/tenant-a/...`. Why must the verifier never treat "valid MAC" as proof B may act on A?

**Exercise 5 — Independent rotation:** Revoke `old-kid` in tenant A while keeping tenant B's identically named `kid` active. Verify the change does not affect B.

**Exercise 6 — Key lifetime:** Test `activeFrom` and `expiresAt` boundaries, the signed timestamp window, and key policy. Send a request with a valid MAC whose key has been revoked.

**Exercise 7 — Replay namespace:** Generate two requests A and B with identical nonces, distinct secrets, and valid HMACs. With replay scoped by authenticated tenant/client, explain why they do not collide, and what happens to the same nonce inside A across rotation.

**Exercise 8 — Authorization:** Grant client A read permission without transfer-creation permission. Produce a valid HMAC and fresh nonce; enforce an authorization policy denying `transfer.create`.

**Exercise 9 — Idempotency:** Client A signs a retry with a new nonce/key ID after key rotation while keeping the operation ID; the backend executes only one transfer. Tenant B sending the same text key must never read A's cached receipt.

**Exercise 10 — Proxy:** Test differing `Host` or `:authority`, spoofed forwarded hosts, and gateway tenant path rewrites. Establish which context serves as the source of truth.

**Exercise 11 — Negative cache:** Construct a scenario where tenant A lacks `shared-kid` while tenant B has it. Demonstrate that a negative cache keyed only by `kid` causes false rejections.

**Exercise 12 — Fuzz inputs:** Generate tenant IDs containing `:`, `/`, Unicode, whitespace, CRLF, duplicate header names with mixed casing, and duplicate authorization parameters. All must fail closed per profile.

**Exercise 13 — Key enumeration:** Design uniform public errors for unknown tenant/key and bad MAC while retaining restricted internal diagnostics. Evaluate rate limiting and timing.

**Exercise 14 — Cross-language:** Build Java/Go/Node/Python golden vectors sharing identical `kid` across two tenants; verify canonical bytes line by line and exact HMAC tags.

## 18. Self-Check Questions

1. Is Key ID a secret, an authenticated identity, or a selector?
2. Is having the same Key ID in two tenants necessarily a design bug?
3. Why are lookups and caches keyed solely by `kid` dangerous?
4. Besides tenant ID and `kid`, what else should a `KeyRef` bind?
5. Pre-MAC, what may `X-Tenant-Id` be used for and what must it **never** be used for?
6. Why must tenant/client/kid be MAC-bound alongside method/URI/body?
7. How should the verifier handle a Credential tenant differing from `X-Tenant-Id`?
8. Does a valid HMAC using tenant B's secret grant permission on tenant A's resources?
9. In delegated architectures, how should actor tenant and target tenant be handled?
10. Why must public errors never reveal "`kid` exists in tenant X"?
11. What key format should both negative caches and positive caches share?
12. Should A's key rotation automatically affect B when both share a `kid`?
13. Why does a replay namespace scoped by authenticated tenant/client typically omit `kid`?
14. Is using the same nonce across two tenants automatically a replay?
15. Are server clocks and key validity intervals identical to the timestamp freshness window?
16. How do HTTP/2 `:authority` and HTTP/1.1 `Host` affect tenant routing?
17. Why can an unsigned `X-Forwarded-Host` create a confused deputy?
18. What changes and what stays constant on a retry after key rotation?
19. May two tenants sharing the same `X-Idempotency-Key` text share a cached response?
20. Why must a multi-tenant HMAC verifier still check authorization and idempotency before executing business logic?

**Takeaway:** **Key ID is merely one component of a scoped lookup key**, not a certificate of identity or tenant authority. In multi-tenant HMAC systems, the resolver must look up secrets by **audience + tenant + client + key ID + signing profile**, check owner and lifecycle, and construct a canonical request signing **these identifiers alongside HTTP method/target/headers/body, timestamp, and nonce**. Only post-MAC should the system bind the authenticated principal, cross-check the route/resource tenant, and evaluate authorization. Replay stores and idempotency must namespace by the authenticated principal rather than conflating with `kid`; gateways/HTTP2, key rotation, cache invalidation, and public error policies must all be tested to prevent cross-tenant confusion.
