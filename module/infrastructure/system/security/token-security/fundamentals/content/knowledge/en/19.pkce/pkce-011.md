# Downgrade and plain method policy

## 1. Why is PKCE method policy a security decision?

In the **PKCE** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson explains an easily overlooked class of bugs: a system claims to *support PKCE*, yet still permits **downgrading to the `plain` method** or **skipping PKCE checks** on certain branches. For the OAuth 2.0 Authorization Code flow, that can allow a stolen authorization code to be exchanged for an access token.

Consider the **Shop Mobile** app accessing **Orders API**. The client generates an ephemeral secret `code_verifier`, sends a derived value `code_challenge` in the authorization request, and later sends `code_verifier` to the token endpoint when exchanging the code. With **S256**, the challenge is computed with SHA-256; with **plain**, the challenge is the verifier itself. Choosing the wrong method can immediately expose the secret intended to appear only during code exchange.

In this lesson, **downgrade** means a flow that ought to be protected by PKCE S256 gets shifted to `plain`, no PKCE at all, or nominally carries PKCE while the token endpoint stops enforcing validation. This is not merely an algorithm compatibility detail: it changes **the proof a party holding an authorization code must supply to receive tokens**.

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Distinguish `code_verifier`, `code_challenge`, `code_challenge_method`, and why S256 is stronger than `plain` against code interception.
2. Clearly delineate **technical support per RFC 7636** from an Authorization Server's (AS) **S256-only policy**.
3. Identify downgrade vectors: stripping the challenge, stripping the method parameter, swapping method/challenge, bypassing token endpoint checks, and silent fallbacks.
4. Design policies by client and grant, covering legacy clients, migrations, auditing, and safe rejection.
5. Write end-to-end tests ensuring codes remain bound to the right method/challenge and are exchanged only once.
6. Connect PKCE to client authentication, state/issuer, redirect URIs, access tokens, refresh tokens, and resource/action permissions.

### 1.2. Scope and terminology

**PKCE** stands for *Proof Key for Code Exchange* (RFC 7636), used with the **Authorization Code flow**. The two standard challenge methods defined in RFC 7636 are `plain` and `S256`. PKCE is **not** a JWT signing algorithm, not an access token encryption mechanism, and not a user authentication method.

| Term | Meaning |
|---|---|
| `code_verifier` | High-entropy random value kept secret by client for **one** authorization request |
| `code_challenge` | Value sent in authorization request, derived from verifier |
| `code_challenge_method` | Challenge calculation method: `S256` or `plain` per RFC 7636 |
| Authorization code | Short-lived, single-use credential returned by AS via browser redirect and exchanged by client at token endpoint |
| Code interception | Another party reads the authorization code before the legitimate client exchanges it |
| Downgrade | Flow protection weakened from S256 to plain/no-PKCE, or PKCE enforcement skipped |
| Method policy | AS/client rules governing which PKCE methods are **allowed** per client/flow type |

**Remember:** supporting a method in the protocol **does not mean** an AS should allow that method for every client.

## 2. How does PKCE operate with S256 and plain?

Before directing the browser to the authorization endpoint, the client generates a distinct cryptographic verifier. RFC 7636 specifies the verifier consists of **43–128 characters** from the unreserved set `[A-Z] [a-z] [0-9] "-" "." "_" "~"` with enough entropy to be unpredictable.

### 2.1. S256: sending the hash of the verifier over the front channel

With `S256`, the client computes:

~~~text
code_verifier = random, unpredictable string used for one request only
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
~~~

Illustrative authorization request (values abbreviated):

~~~http
GET /oauth2/authorize?response_type=code&client_id=shop-mobile&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=orders%3Aread&state=<RANDOM_STATE>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

The AS persists the challenge and method **bound to the issued authorization code**. Upon receiving the code from the redirect URI, the client sends:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&client_id=shop-mobile&code_verifier=<ORIGINAL_CODE_VERIFIER>
~~~

The AS recomputes S256 from the verifier and compares against the **challenge saved from the authorization request**. A party seeing only `code_challenge` on the front channel normally cannot deduce a strong verifier by inverting SHA-256.

### 2.2. plain: sending the raw verifier in the authorization request

With `plain`:

~~~text
code_challenge = code_verifier
code_challenge_method = plain
~~~

That means the value proving possession at the token endpoint has **already appeared verbatim in the authorization request**. Illustrative path:

~~~mermaid
sequenceDiagram
    participant C as Public client
    participant B as Browser
    participant AS as Authorization Server
    participant X as Party reading request/code
    C->>C: Generate verifier V
    C->>B: /authorize?code_challenge=V&method=plain
    B->>AS: Authorization request carrying V
    X-->>X: Reads V from front channel/logs
    AS-->>B: Redirect with code C1
    X-->>X: Captures C1 via weak path
    X->>AS: POST /token: code=C1, verifier=V
    Note over AS: If no other bindings block, X can exchange code
~~~

Not everyone who sees the URL can automatically exchange the code: an attacker still needs to **capture the authorization code**, satisfy client/redirect bindings, client authentication if applicable, TTL, and code state. However, for a **public client**, `client_id` alone is no secret proof. Once both the code and plain challenge leak, PKCE plain offers none of S256's defense for that scenario.

### 2.3. Security-focused comparison

| Characteristic | `S256` | `plain` |
|---|---|---|
| Challenge appearing on front channel | Base64url hash of verifier | **The verifier itself** |
| Can someone reading the challenge deduce the verifier? | Computationally infeasible if verifier has proper entropy | **Immediately yes** |
| Protection if attacker observes authorization request **and** steals code | Helpful, assuming verifier does not leak elsewhere | Adds no extra secrecy layer |
| How AS checks at token endpoint | Hash verifier then compare to stored challenge | Compare verifier directly to stored challenge |
| Recommendation for new clients | **Mandatory per this lesson's secure policy** | Disallowed by default |
| RFC 7636 protocol compatibility | Yes; mandatory to implement per RFC | Allowed by spec, yet needs policy restrictions |

**RFC 7636 requires AS support for S256; `plain` is optional.** Clients capable of S256 must use S256; `plain` exists only when a client has technical reasons preventing S256 support and knows out-of-band that the AS supports `plain`. In modern systems capable of SHA-256, **there is no typical reason to ship new clients with `plain`**.

### 2.4. PKCE does not make authorization requests confidential

Authorization requests traverse the user-agent and can be recorded in browsers, reverse proxies, observability pipelines, or redirect handlers. With S256, the challenge **is not the verifier**, yet it still serves as correlation data so full URLs need not be logged unless required for security. With plain, that very URL can contain the verifier; logging the challenge equals storing the credential to redeem the code.

TLS remains mandatory, yet **HTTPS does not protect data from components that receive and decrypt the request**. That is why S256 matters even when HTTPS is enabled.

## 3. Four common downgrade vectors

Distinguish **missing PKCE**, **accepted plain**, **altered method/challenge**, and **server skipping verifier validation**. These flaws have different fixes.

### 3.1. Downgrade Type A: authorization request loses code_challenge

The client intended to send:

~~~text
code_challenge=<HASH_OF_V>
code_challenge_method=S256
~~~

yet due to a buggy SDK, proxy config, old client, or an attacker able to alter requests, the request reaching the AS **lacks `code_challenge`**. If the AS still issues an unbound code, the client silently drops into a weaker Authorization Code flow.

**Control:** AS enforces policy requiring PKCE for protected clients/grants; **reject immediately at the authorization endpoint** if mandatory challenge or method is missing. Never wait until the token endpoint and fall back to a "legacy" non-PKCE exchange branch.

### 3.2. Downgrade Type B: plain chosen instead of S256

For example, an S256-capable client hits a fallback config and sends:

~~~text
code_challenge=<RAW_VERIFIER>
code_challenge_method=plain
~~~

If the AS accepts it despite registration requiring S256, the verifier appears on the front channel. An attacker able to read the challenge and steal the code gains an easy path to redeem it.

**Control:** AS checks **method value at the authorization endpoint** against the client's allowlist; for S256-required clients, reject `plain` rather than merely logging a warning. Clients should also audit SDK configs and never auto-retry with plain on error.

### 3.3. Downgrade Type C: tampering with method or challenge in transit

An attacker able to tamper with the authorization request may try changing:

~~~text
Before:
    code_challenge = S256(V_client)
    code_challenge_method = S256

After (tampered):
    code_challenge = V_attacker
    code_challenge_method = plain
~~~

If the AS accepts plain and the attacker later captures the code, the attacker knows the verifier matching the **challenge the AS actually stored**. This scenario requires the attacker to **alter the authorization request** and capture the code; do not describe it as an automatic consequence of swapping only the method string.

If only the method is changed from S256 to plain while keeping the hashed challenge, the legitimate client will submit its original verifier and **mismatch**; typically that causes a **DoS** rather than immediately letting an attacker take tokens. Successful impersonation requires controlling the corresponding values and boundaries.

**Control:** S256 policy rejects plain, client/AS maintain request binding, and threat models needing stronger anti-parameter-tampering can adopt **PAR** (Pushed Authorization Requests, RFC 9126) and **JAR** (JWT-Secured Authorization Request, RFC 9101) per profile to protect request integrity.

### 3.4. Downgrade Type D: token endpoint skips PKCE verification

Critically flawed code pattern:

~~~java
// WRONG: code has a challenge yet token endpoint skips check if verifier missing.
if (request.codeVerifier() == null) {
    return issueTokenFromCode(request.code());
}
~~~

Another dangerous variant:

~~~java
// WRONG: client re-sends method at token endpoint to ask for
// another verification rule or skip checks.
String method = request.pkceMethodOrDefault("plain");
if (method.equals("plain")) {
    return issueTokenAfterWeakOrNoCheck();
}
~~~

**The token endpoint must never let callers reselect the method.** Method/challenge are properties of the **accepted authorization request bound to the code**. When a code carries a PKCE challenge, missing/wrong verifiers must be rejected. There is no "client authenticated so skip PKCE" branch for a PKCE-bound code.

### 3.5. Summary by interception point

| Failure | First enforcement point | Secondary enforcement point |
|---|---|---|
| Missing challenge | Authorization endpoint checks PKCE required | Issue no unbound code |
| Method is plain | Authorization endpoint checks allowed methods | No auto-downgrade after error |
| Challenge/method tampered | AS policy, request integrity per profile | Code binding, state/issuer, PKCE check |
| Missing/wrong verifier on exchange | Token endpoint checks **stored** method/challenge | Issue no tokens, audit error |
| Code exchanged twice | Token endpoint consumes code atomically | Detect replay and handle grant |

## 4. Mandatory standard rules vs. system-specific policy

"The protocol defines plain" is often misunderstood as "the server must let plain run". Distinguish:

**What RFC 7636 requires for interoperability:** S256 is defined and must be supported; plain may be implemented for compatibility. For an authorization request carrying a challenge, the token endpoint validates the verifier using the **method bound to the initial request**. When `code_challenge_method` is omitted, RFC 7636 specifies **the default value is plain**.

**What a secure modern policy should enforce:** clients must supply a challenge, explicitly send `code_challenge_method=S256`, and the AS accepts only S256 for that registration. Because the RFC defaults omitted methods to plain, **never let a missing method be silently interpreted and accepted** under an S256-only policy.

### 4.1. Suggested policy table

| Authorization request | AS under S256-only policy |
|---|---|
| Valid challenge + `code_challenge_method=S256` | May proceed if other checks pass |
| Valid challenge + `code_challenge_method=plain` | **Reject** |
| Challenge present yet method omitted | **Reject** because protocol default is plain |
| Method S256 present yet challenge missing | **Reject** |
| Misspelled method, e.g., `s256` | **Reject**; method identifier must match exact defined value |
| Unsupported method | **Reject**, no fallback |
| Challenge fails charset or length | **Reject** |
| Both challenge and method absent | **Reject** |
| Two conflicting `code_challenge_method` values | **Reject** ambiguous request |

HTTP auth-schemes like Bearer follow different case rules than PKCE method identifiers. **Never normalize `s256`, `S-256`, or `SHA256` to `S256`** when the spec/client registration strictly accepts `S256`.

### 4.2. RFC 9700 and downgrade boundaries

OAuth 2.0 Security Best Current Practice (RFC 9700) promotes PKCE in Authorization Code flows, especially for public clients, and mandates protections against downgrades bypassing PKCE validation. The policies presented in this lesson are **stricter than minimum compatibility**: mandate PKCE and S256 for every new Authorization Code client, rejecting plain regardless of technical AS support.

For confidential clients, PKCE **complements** code interception/injection defenses; it **does not replace** registered client authentication such as `client_secret_basic`, `private_key_jwt`, or mTLS.

### 4.3. Policy must be enforced at both endpoints

**Authorization endpoint:**

- Accept only registered clients, `authorization_code` grant type, and valid redirect URIs.
- When policy mandates S256, reject requests missing challenge, missing method, or specifying plain/unknown methods.
- Persist the exact accepted challenge and method alongside code, client, redirect URI, grant, and TTL.
- Never issue a code first hoping the token endpoint guesses the client should have used PKCE.

**Token endpoint:**

- Authenticate confidential clients, or identify public clients per registration and check code-to-client binding.
- Check code is unexpired, unused, and matches client, redirect URI, and issuer.
- Read **stored method/challenge from the code**, rejecting new methods attempting downgrade.
- Check verifier format and S256; on failure return OAuth error and issue zero tokens.
- Consume the code exactly once using suitable transactions/compare-and-swap.
- Issue only approved subject, scope, and resource/audience per grant.

**Client SDK:**

- Generate only S256, using a fresh random verifier per request.
- Persist verifier and issuer/state/redirect URI in a protected pending authorization context.
- Never automatically retry with plain or drop PKCE if a token request fails.
- Keep the verifier out of authorization request URLs, logs, or analytics.

### 4.4. Why must both client and AS enforce policy?

If only the client commits to S256 while the AS still accepts plain, other clients, buggy builds, or tampered requests can use the weaker method. If the AS checks only at the authorization endpoint while the token endpoint ignores verifiers, stored challenges become decorative. **Both code issuance and code exchange must be protected.**

## 5. Configuring PKCE per client registration

One AS may serve SPAs, native mobile apps, web backends, BFFs, and legacy clients. Avoid a single global `pkceOptional=true` toggle across all client types. Derive policy from **client registration, grant, and security posture**, recording policy versions applied.

### 5.1. Client type matrix and recommended policy

| Client | Secret storage | PKCE for Authorization Code | `plain` |
|---|---|---|---|
| New SPA/browser public client | No long-term confidential secret | **Mandatory S256** | **Disallowed** |
| New native/mobile public client | App-embedded secrets untrusted | **Mandatory S256** | **Disallowed** |
| New BFF/confidential web app | Backend holds client credentials | **Mandatory S256 per policy** + client auth | **Disallowed** |
| Long-lived confidential backend | Protected secret/key | Migrate to S256 + client auth | Consider controlled exception only if genuinely unable to migrate yet |
| Legacy public client lacking S256 | Holds no strong secret | **Falls short of S256-only goal** | Do not allow by default; prioritize upgrade or block |
| Machine-to-machine `client_credentials` | Workload authentication | **PKCE not applicable** (no authorization code) | Not applicable |

**Note on table:** this is **recommended policy for new systems**, not a claim that RFCs compel all existing confidential clients to use S256 in every profile. Raising policy strictness must align with actual client and AS capabilities.

### 5.2. Internal registration metadata example

~~~yaml
# Illustrative internal Authorization Server metadata, NOT a
# standard schema/property set of OAuth or Spring Authorization Server.
client_id: shop-mobile
client_type: public
allowed_grant_types:
  - authorization_code
pkce:
  required: true
  allowed_methods:
    - S256
  reject_missing_method: true
  reject_legacy_plain: true
redirect_uris:
  - https://app.example.com/oauth/callback
allowed_resources:
  - https://orders.example.com
~~~

Meaning: even if the Authorization Server library version technically supports `plain`, the system **rejects** `plain` for `shop-mobile` right at the authorization request.

Never put toggles like `pkce_required=false` in the authorization request letting clients opt themselves out of policy. Policy must come from trusted AS-side configuration, never browser-supplied parameters.

### 5.3. Policy changes after an authorization code was issued

Suppose code C1 was issued under S256. Later an admin updates client policy. When C1 is exchanged, the AS must still check the **S256 challenge bound to C1 itself**; never treat the new policy as an excuse to drop the verifier.

Conversely, if a system just switched from plain to S256-only, any live plain codes must be handled intentionally:

- **Safest:** stop issuing new plain codes; consider invalidating remaining plain codes.
- If a brief transition window exists, define strict time/issuer/client boundaries and never mix methods across codes.
- Never reinterpret a code issued under `plain` as `S256`; that breaks client verifier matching and violates invariants.
- Never relax token endpoint policy based on client-reported errors.

### 5.4. Every callback still needs request binding

PKCE checks that the exchanger knows the verifier. The client must also know **which request an authorization response belongs to**. In OIDC, add nonce/ID token verification where profile-applicable. With multiple Authorization Servers, bind the response issuer to the selected issuer.

~~~text
pending_authorization:
    state_random
    issuer_expected
    client_registration_id
    redirect_uri
    verifier_secret
    method = S256
    created_at / expires_at
    consumed = false
~~~

Never share one fixed verifier across tabs or users; a global variable can be overwritten, mixing up client requests. **PKCE does not replace state/CSRF protection or issuer mix-up protection.**

## 6. `plain` exceptions and legacy client deprecation plan

In reality, very old clients using `plain` or ASs that previously skipped PKCE may exist. That is a **security-contract change**, never solved by weakening the entire system.

### 6.1. When may an exception be considered?

Consider only when ALL hold:

1. Verified the client **genuinely** cannot support S256 for a concrete technical reason, not mere misconfiguration.
2. Assessed data/resources accessible if an authorization code is intercepted, client type, and redirect channel trustworthiness.
3. Documented business justification, **exception expiration date**, accountable owner, and upgrade plan.
4. Exception is **scoped strictly to a specific `client_id`/registration** and recorded in server-side AS policy.
5. Appropriate risk mitigations are deployed while acknowledging they **do not turn plain into S256**.

For a **public client** where both code and authorization request can leak, allowing plain may fail code-interception protection entirely. For sensitive data or known threats, **blocking the legacy client** may be necessary.

### 6.2. Mitigations that do not replace S256

| Mitigation | Benefit | Does not solve |
|---|---|---|
| HTTPS/TLS | Stops passive wire eavesdropping | URL/log copies after TLS termination |
| Short code TTL | Shrinks code exchange window | Attacker exchanges fast once knowing plain verifier |
| Single-use code | Blocks second redemption | Attacker can exchange **before** legitimate client |
| Client authentication | Protects confidential clients if secret/key unexposed | Public clients lack long-term secrets |
| Redirect URI binding | Limits code misuse across wrong redirects/clients | Does not hide plain verifier in authorization request |
| Least-privilege scope/audience | Limits blast radius of issued access token | Does not prevent unauthorized code exchange |
| PAR/JAR per profile | Reduces tampering with authorization request params | Does not guarantee plain hides verifier in all contexts |
| Logging redaction | Reduces stored copies of credentials | Does not turn plain challenge into a one-way hash |

Combining controls yields defense in depth, yet **plain's structural flaw remains** whenever an attacker observes both the authorization request/challenge and the authorization code.

### 6.3. Recommended migration procedure

1. **Inventory:** identify clients sending `plain`, omitting method, or lacking challenges. Record only `client_id`, method, counts, SDK version, and outcome codes—**never log raw challenges/verifiers/codes**.
2. **Announce change:** publish mandatory `code_challenge_method=S256` contract, cutoff date, and expected error codes; provide per-platform samples.
3. **Pilot:** turn on S256-only in test environments and for selected clients; verify code exchange, refresh, multi-tab logins, and logout.
4. **Block plain in waves:** disable plain per registration; never re-enable globally just because one client fails.
5. **Monitor:** track `invalid_request`, `invalid_grant`, rejected method types, and authorization success rates without collecting raw secrets.
6. **Retire exceptions:** revoke plain allowances, check live codes, and remove expired compatibility configs.

**Rollback:** if an operational incident forces rollback, roll back strictly within approved scope with risk review and audit. Never auto-fall back to plain "to restore logins" without a security decision.

### 6.4. Legacy implementation bugs to catch

| Symptom | Likely root cause |
|---|---|
| Client sends challenge yet omits method | SDK expects RFC plain default |
| Client sends `S256` yet AS returns unsupported | Outdated/misconfigured AS lacking standard support |
| Client sends method `SHA256` or `s256` | Non-standard method name |
| Client sends `code_challenge=code_verifier` despite method `S256` | Forgot to hash verifier or wrong hash |
| Client sends hex hash | Wrong encoding; needs unpadded Base64url |
| Client uses standard Base64 with `+`, `/`, `=` | Non-compliant S256 challenge encoding |
| Client sends previous request's verifier | Pending request storage or multi-tab bug |
| Token endpoint accepts code when verifier omitted | Missing AS PKCE check; fix immediately |

## 7. Generating compliant verifiers and S256 challenges in Java

Self-contained Java example for computing **S256**. Production apps should use a maintained OAuth/OIDC SDK/framework to drive the full Authorization Code flow rather than hand-crafting redirects and token requests.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceS256 {
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    public record Pair(String verifier, String challenge) {}

    public static Pair createForOneAuthorizationRequest() throws Exception {
        byte[] random = new byte[32]; // 256-bit entropy
        SECURE_RANDOM.nextBytes(random);

        // 32 random bytes -> 43 unpadded Base64url chars.
        String verifier = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(random);

        byte[] sha256 = MessageDigest.getInstance("SHA-256").digest(
            verifier.getBytes(StandardCharsets.US_ASCII));

        String challenge = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(sha256);

        return new Pair(verifier, challenge);
    }
}
~~~

### 7.1. Why pick 32 bytes from SecureRandom?

- `SecureRandom` is Java's appropriate cryptographic randomness source when the system environment is securely configured.
- 32 bytes yield **256 bits of input entropy**; unpadded Base64url produces 43 characters, meeting RFC 7636's minimum verifier length.
- Never use `Math.random()`, timestamps, user IDs, unvetted custom UUIDs, or a single static verifier across authorization requests.
- Each verifier must be stored safely, **bound to the right state/authorization request**, and deleted on completion/expiry.

This snippet does not handle browser redirects, callback state, client authentication, or token storage; those belong to OAuth/OIDC libraries and app architecture.

### 7.2. Constructing the authorization request URL

Client constructs the request with S256 **explicitly**:

~~~http
GET /oauth2/authorize?response_type=code&client_id=shop-mobile&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&state=<RANDOM_STATE>&code_challenge=<BASE64URL_SHA256_OF_VERIFIER>&code_challenge_method=S256 HTTP/1.1
Host: login.example.com
~~~

Never manually concatenate URLs without parameter encoding in production. Use standard URI builders/SDKs to safeguard special characters and prevent duplicate/malformed query parameters.

### 7.3. Token request cannot reselect method

After verifying the callback, the client sends:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&client_id=shop-mobile&code_verifier=<ORIGINAL_VERIFIER>
~~~

**Never add `code_challenge_method=plain` at the token endpoint** to alter matching rules. The AS must apply the method/challenge stored with the code. Confidential clients also send registered **client authentication** alongside PKCE.

## 8. Java pseudocode: enforcing method policy and fail closed

This is **design-guiding pseudocode**, not actual Spring Authorization Server APIs/classes. Types `ClientRegistration`, `AuthorizationRequest`, `AuthorizationCodeRecord`, `OAuthError`, and `TokenIssuer` are assumed for illustration.

### 8.1. Authorization endpoint rejects downgrades

~~~java
void validatePkceForNewCode(
        ClientRegistration client,
        AuthorizationRequest request) {

    require(client.allowedGrant("authorization_code"));
    require(client.registeredRedirectUri(request.redirectUri()));

    // Policy stored by AS, never taken from browser query.
    if (client.pkceS256Required()) {
        if (request.codeChallenge() == null
                || !"S256".equals(request.codeChallengeMethod())) {
            throw OAuthError.invalidRequest(
                "PKCE S256 required for this client");
        }
    }

    require(pkceSyntax.isValidChallenge(request.codeChallenge()));
    // Code must store both accepted challenge and method.
}
~~~

In an S256-only setup, **omitting `code_challenge_method` must also be rejected**. Although RFC 7636 defaults it to `plain`, an S256-only policy must not silently let that request proceed.

### 8.2. Token endpoint ignores client-asserted methods

~~~java
void verifyPkceAtTokenEndpoint(
        AuthorizationCodeRecord code,
        String presentedVerifier) {

    // Method comes strictly from the record issued with the code.
    String storedMethod = code.codeChallengeMethod();

    if (!"S256".equals(storedMethod)) {
        throw OAuthError.invalidGrant();
    }
    if (!pkceSyntax.isValidVerifier(presentedVerifier)) {
        throw OAuthError.invalidGrant();
    }

    byte[] hashed = sha256.ascii(presentedVerifier);
    String computed = base64url.noPadding(hashed);
    boolean valid = constantTime.equals(
        computed, code.codeChallenge());

    if (!valid) {
        throw OAuthError.invalidGrant();
    }
}
~~~

Notes:

- `sha256`, `base64url`, and `constantTime` are **assumed helpers**.
- Check `storedMethod` prior to verification; never treat a missing method as S256.
- Client cannot modify method/challenge via parameters sent during code exchange.
- If `plain` is supported for a legacy exception client, the AS must isolate it on an **explicitly policy-gated branch**, never mixing it into the S256 branch as a silent fallback.

### 8.3. Coupling PKCE with single-use code checks

~~~java
TokenResponse exchange(
        VerifiedClient client,
        TokenRequest request) {

    require(client.allowedGrant("authorization_code"));

    return transaction.run(() -> {
        AuthorizationCodeRecord code =
            codeStore.lockAndRead(request.code());

        require(code != null);
        require(code.isActiveAndNotExpired());
        require(code.clientId().equals(client.id()));
        redirectUriPolicy.verifyOriginalBinding(
            code.redirectUri(), request.redirectUri());

        verifyPkceAtTokenEndpoint(
            code, request.codeVerifier());

        ApprovedGrant grant = grantPolicy.recheck(
            code.grantedSubject(),
            code.grantedScopes(),
            code.allowedResources(),
            client);

        codeStore.markConsumedExactlyOnce(code.id());
        return issuer.issueWithinApprovedGrant(grant);
    });
}
~~~

This code expresses logic only. Production requires **atomic consumption**, consistent grant/token state, guarantees against signing/returning two token sets for one code, proper error responses, rollback handling, and revocation/auditing. Practical deployments use a **trusted Authorization Server framework** rather than hand-coding a token endpoint.

**Pitfall to avoid:** if detecting an already-USED code triggers audit/revocation inside the transaction yet throwing an exception rolls back the whole transaction, the security action might never persist. Structure transaction boundaries so state changes commit **before returning the error** when required by policy.

## 9. Spring Security and Spring Authorization Server: policy in the right place

In Java/Spring apps, distinguish the **side creating PKCE requests** from the **side validating PKCE and issuing tokens**.

| Component | Role |
|---|---|
| **Spring Security OAuth2 Client / OAuth2 Login** | Client builds authorization requests, saves verifiers, handles callbacks, and exchanges codes |
| **Spring Authorization Server** | AS receives authorization requests, enforces PKCE/client policy, stores code challenge/method, handles token endpoint |
| **Spring Security OAuth2 Resource Server** | Orders API receives access tokens, validates JWT/opaque tokens and resource permissions |

Configuring `oauth2Login` on Shop Web **does not guarantee** an external AS rejects plain. Conversely, an AS with an S256-only policy will reject a client that fails to build challenges properly. Both ends must be configured consistently.

### 9.1. Client registration example for a web backend

~~~yaml
# application.yml - illustrative OAuth2 client configuration.
spring:
  security:
    oauth2:
      client:
        registration:
          shop:
            provider: company
            client-id: shop-web
            client-secret: ${OAUTH_CLIENT_SECRET}
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - orders:read
        provider:
          company:
            issuer-uri: https://login.example.com
~~~

This configures the **client**, not the AS's allowed PKCE methods policy. Keep the client secret in a secret manager/backend, never committed to the repo. For ASs without OIDC discovery, provider config may require explicit authorization URI, token URI, and metadata.

In Spring Security, how PKCE is enabled and authorization requests customized **depends on framework version and client type**. For public clients, client frameworks often support PKCE; for confidential clients, **verify S256 is actually enabled** rather than assuming client secrets imply PKCE is active on every flow.

### 9.2. Inspecting what the client sends

In test environments, inspect the outbound authorization request from the client:

~~~text
response_type=code
client_id=shop-web
redirect_uri=https://shop.example.com/login/oauth2/code/shop
code_challenge=<43_CHAR_BASE64URL_SHA256_DIGEST>
code_challenge_method=S256
state=<REQUEST_SPECIFIC_VALUE>
~~~

**Never log raw verifiers** to test. Tests can use synthetic verifier fixtures or protected test stores to compute expected challenges without putting production secrets into traces.

Useful assertion:

~~~java
// Pseudocode asserting on parsed authorization request:
assertEquals("S256", request.codeChallengeMethod());
assertTrue(request.codeChallenge() != null);
assertEquals(43, request.codeChallenge().length());
assertFalse(request.hasParameter("code_verifier"));
~~~

Length 43 results from unpadded Base64url of 32-byte SHA-256. It is a useful sanity check catching S256 formatting mistakes, **though it does not replace checking that the challenge actually derives from the right verifier**.

### 9.3. Configuring Spring Authorization Server

Spring Authorization Server provides components/providers handling authorization code requests and token exchanges, plus validator/customizer hooks depending on version. To mandate S256:

1. Identify client registrations permitted `authorization_code`.
2. In **authorization endpoint validation**, mandate a challenge and exact method `S256`.
3. Issue no codes if requests omit PKCE, specify `plain`, or fail syntax.
4. Persist accepted challenge and method into authorization/code state.
5. At the **token endpoint**, let the provider verify the verifier against persisted data without adding fallback branches.
6. Test over real HTTP across multiple AS instances rather than unit-testing a method parser alone.

Illustrative policy-check model (pseudocode, not specific Spring APIs):

~~~java
void validateAuthorizationRequest(
        RegisteredClient client,
        ParsedAuthorizationRequest request) {

    if (!"authorization_code".equals(request.responseType())) {
        return; // Other flows have their own validators.
    }

    require(client.isAllowedForAuthorizationCode());
    require(client.isRedirectUriAllowed(request.redirectUri()));

    // Default for new clients: PKCE S256 always required.
    require("S256".equals(request.codeChallengeMethod()));
    require(pkceSyntax.isValidS256Challenge(request.codeChallenge()));
}
~~~

Do not copy the hypothetical type names above expecting them to compile as real classes. **Consult the exact extension/validation APIs for your Spring Authorization Server version**. Where the framework already enforces standard PKCE checks, customizations should **supplement policy**, never replace and inadvertently disable default redirect/client/consent checks.

### 9.4. Common configuration mismatches during migration

~~~text
Spring OAuth2 Client:
    code_challenge_method = S256  (correct)

AS:
    pkceRequired = false
    allowPlain = true

=> Current client works, yet AS still accepts plain requests
   or non-PKCE flows from other clients/misconfigurations.
~~~

Conversely:

~~~text
AS:
    pkceRequired = true
    allowedMethods = [S256]

Client:
    code_challenge_method omitted

=> AS rejects; never downgrade AS to plain to mask a client bug.
~~~

When debugging, separate **initial request errors** from **token exchange errors**; an `invalid_grant` due to a wrong verifier must never be resolved by disabling PKCE.

## 10. Error handling: reject at the right point without leaking secrets

### 10.1. Authorization endpoint receives a non-compliant request

For authorization requests missing a challenge or using an invalid method, the AS should reject using an **appropriate OAuth error response** with `invalid_request` or profile-matching error.

Illustrative internal record:

~~~text
Authorization request:
  client_id=shop-mobile
  code_challenge=<VALUE>
  code_challenge_method=plain

Policy:
  required=S256

Decision:
  REJECT
  category=PKCE_METHOD_DISALLOWED
~~~

Responses to clients must be concise and never echo raw verifiers/challenges. When **redirect URI is invalid**, never redirect errors or codes to that URI. Exact error delivery at the authorization endpoint depends on redirect URI validity and OAuth standards.

### 10.2. Token endpoint receives a wrong or missing verifier

For codes bound to S256 whose token request lacks/fails the verifier, the AS must **issue zero tokens**. Sample response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
~~~

In practice, `invalid_grant` often covers invalid, used, expired, wrong-redirect/client codes, or mismatched verifiers per profile/implementation. Never place the actual `code_verifier` in `error_description` for debugging.

If **confidential client authentication** fails, the appropriate error is typically `invalid_client` (with dedicated status and `WWW-Authenticate` rules per RFC 6749); never switch to public client mode to retry.

### 10.3. Never fall back on error

Wrong client pattern:

~~~javascript
// WRONG: never try plain when an S256 authorization request fails.
try {
  await beginAuthorization("S256");
} catch (_) {
  await beginAuthorization("plain"); // Security downgrade
}
~~~

If an AS rejects S256 as unsupported, fix the root cause in issuer/registration or SDK; **never automatically downgrade the method just to keep login going**. If a plain exception was approved, the client must carry an explicit owner-tracked, time-bound configuration rather than switching dynamically on unverified error responses.

### 10.4. Do not let error details assist guessing codes/verifiers

| Detail in response/log | Risk |
|---|---|
| "First 35 chars of verifier matched" | Leaks secret information |
| Printing full plain verifier/challenge | Creates credential copies |
| Printing raw authorization code | Usable by log readers before expiry |
| Logging raw client secret/private_key_jwt | Compromises confidential client authentication |
| Printing out-of-policy scopes/tenants | Leaks policy or data details |

The AS may log events with `requestId`, `clientId`, `method`, `reasonCode`, and protected `authRequestId`; real credentials are unnecessary for downgrade analysis.

### 10.5. Token endpoint errors vs. Orders API errors

PKCE is checked when **exchanging the authorization code**. Once the client holds an access token, Orders API validates the token per resource server type and bindings:

~~~text
Authorization Code exchange:
    invalid_grant -> No access token issued.

Orders API resource request:
    invalid_token / HTTP 401 -> Access token rejected.
    insufficient_scope / HTTP 403 -> Token valid yet lacks scope.
    resource authorization / HTTP 403 or 404 -> Lacks object permissions.
~~~

**Never add `code_verifier` checks to every business API request.** PKCE is not a proof-of-possession mechanism for already-issued bearer access tokens. If access token replay prevention is needed, consider DPoP/mTLS sender constraints per appropriate profile.

## 11. Comprehensive testing of downgrade and plain policy

### 11.1. Authorization endpoint: positive and negative cases

| Test | Expected S256-only policy outcome |
|---|---|
| Valid 43-char S256 challenge + method S256 | Passes PKCE check, proceeds to other authorization checks |
| Missing challenge, missing method | **Reject**, issue no code |
| Challenge present, missing method | **Reject** because RFC default would be plain |
| Method S256, missing challenge | **Reject** |
| Method plain, valid challenge | **Reject** |
| Method `s256` or `SHA256` | **Reject**, no silent normalization |
| Unknown method | **Reject** |
| Challenge invalid charset | **Reject** |
| S256 challenge wrong length | **Reject** |
| Duplicate method/challenge parameters | **Reject** ambiguous request |
| Request attempts `allow_plain=true` | Does not relax AS policy |
| Another client registration tries using S256-only client's `client_id` | Enforces policy of actual registered/verified client, not arbitrary claims |
| Client uses non-authorization_code grant | PKCE not auto-applied; runs matching grant's validator |

**A request with a valid 43-char challenge can still be forged** if the sender picked an arbitrary string; the token endpoint must prove the verifier actually produces that challenge.

### 11.2. Token endpoint: verifier and method binding

| Test | Expectation |
|---|---|
| Unexpired S256 code + right client + right verifier | May issue tokens within grant |
| Missing verifier | Reject |
| Wrong verifier | Reject |
| 42-char or 129-char verifier | Reject per RFC |
| Verifier containing invalid chars | Reject |
| Verifier hashing to different challenge | Reject |
| Right verifier yet token request sends method plain | Ignore/reject out-of-contract method field; keep stored method |
| Code A's challenge, Code B's verifier | Reject |
| Client A's code submitted by Client B | Reject |
| Confidential client with valid secret yet wrong verifier | Reject; do not skip PKCE |
| Previously used code | Reject per replay policy |
| Two concurrent requests using same code | At most one consumption and token issuance |
| Token request redirect URI differs from initial URI | Reject per OAuth rules |
| Expired code | Reject |

### 11.3. Path downgrade tests

Simulate **four variants**:

1. Client builds an S256 request yet the challenge is stripped before reaching the AS; AS must reject **right at the authorization endpoint**.
2. S256 request is swapped to `plain` while keeping the hashed challenge; AS must reject rather than merely causing a token-endpoint mismatch.
3. Both method `plain` and challenge are replaced with an attacker-known verifier; AS must reject **by policy**, without waiting to see if the attacker steals the code.
4. AS accepts an S256 authorization request, then token request omits verifier or tries requesting method plain; AS must reject **at the token endpoint**.

Tests must target real S256-only client registrations on the AS, not merely mock a client utility function.

### 11.4. Testing with the RFC 7636 proof vector

RFC 7636 Appendix B supplies the test vector:

~~~text
code_verifier:
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk

S256 code_challenge:
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
~~~

Both the Java client helper and token endpoint validator can use this pair to verify SHA-256 + unpadded Base64url. It checks only S256 calculation, **not plain-rejection policy or code replay**.

### 11.5. Browser, BFF, and multi-tab

- Every authorization request must have its own verifier/state, never a shared mutable global across tabs.
- Tab B's callback must never use Tab A's verifier.
- If the user denies consent or callback reports an error, the client must not exchange fake/wrong codes.
- Client never puts verifier in authorization request URLs or logs codes/plain challenges/verifiers.
- When a BFF holds pending requests server-side, the browser cannot submit a different verifier to "fix errors".
- When a callback has the wrong issuer, the client never sends the code to a token endpoint self-asserted in the callback URL.
- When a token request times out after the AS committed `code=USED`, disallow infinite retries with the same code.

### 11.6. Resource server and token lifecycle tests

Even when PKCE passes:

- JWT access tokens with invalid signature, issuer, audience, timestamps, or token type must be rejected.
- Inactive opaque tokens must be rejected per introspection/policy.
- OIDC ID tokens must never substitute for access tokens at Orders API.
- An `orders:read` token must not let Alice read Bob's orders outside permissions.
- Refresh tokens for public clients need replay defenses (rotation or sender constraints).
- Token revocation and offline JWT expiry must operate as designed; never assume PKCE blocks access token replay.

## 12. Reasoning scenarios on downgrade

### Scenario A — client omits method

Shop Mobile sends `code_challenge=<VALUE>` without `code_challenge_method`, because the developer assumed the AS defaults to SHA-256.

**Question:** Under RFC 7636, how does the AS interpret the method if using protocol defaults? What must an S256-only policy do?

**Answer:** When method is omitted, RFC 7636 defines the default as **`plain`**, not `S256`. An AS with an S256-only policy must **reject**, requiring the client to send `code_challenge_method=S256` explicitly.

### Scenario B — fallback on unsupported challenge method

A client SDK sends S256, receives an error from a misconfigured AS, and automatically retries with plain so the user can log in.

**Question:** Should fallback be permitted?

**Answer:** No. That is a downgrade. The client should halt, report an AS configuration/capability error, verify the issuer, and upgrade the AS/SDK. Any plain exception requires an explicit policy decision, limited client scope, and an expiration date—never dynamic creation from an error response.

### Scenario C — plain verifier leaks into access logs

A legacy client uses `code_challenge_method=plain` and a reverse proxy logs the full authorization request URL. An attacker steals both the URL and the authorization code.

**Question:** Does PKCE plain still protect code exchange like S256?

**Answer:** No. The challenge is the verifier itself, so the URL exposed the value required at the token endpoint. If the attacker also meets other bindings like code/client/redirect and the code is unconsumed, they can attempt to exchange it before the legitimate client.

### Scenario D — AS accepts S256 yet token endpoint has a bypass branch

The authorization request carries a valid S256 challenge. The token endpoint issues tokens without a verifier whenever the code has status ACTIVE.

**Question:** Is an S256 policy at the authorization endpoint sufficient?

**Answer:** No. That is PKCE in name only. The token endpoint must check the verifier against the **stored challenge and method bound to the code**; missing/wrong verifiers must be rejected even when the client authenticated.

### Scenario E — altering only method while keeping challenge

The original request had challenge S256(V). An attacker changes method to plain while leaving challenge as hash S256(V). The client sends the original verifier V as before.

**Question:** Can we claim the attacker succeeded in exchanging the code for tokens?

**Answer:** No. Under `plain`, the AS compares V against hash S256(V), which normally **mismatches**, causing a DoS. To capture tokens via plain, the attacker would also need to control the matching challenge, hold the code, and satisfy other bindings. Either way, an S256-only AS policy must reject plain upfront.

### Scenario F — confidential client with strong secret

Shop Web uses `client_secret_basic` over HTTPS; the dev team wants to drop PKCE thinking the client secret is sufficient.

**Question:** Can all PKCE requirements be dropped?

**Answer:** PKCE and client authentication protect distinct boundaries. The secret lets the AS authenticate the confidential client, whereas PKCE binds the code to the request holding the verifier. For new systems under an S256-only policy, enforce **both** and never let one factor waive the other.

### Scenario G — public client self-declares policy

The authorization request adds `pkce_required=false`, while client registration requires S256.

**Question:** Which configuration should the AS trust?

**Answer:** Policy from **AS-side** client registration and security config. Parameters in caller/browser-controlled requests must never relax mandatory bindings.

### Scenario H — code already used on another node

An AS runs three instances using local caches for consumed status. Node A exchanges the code and issues tokens; Node B has not synced yet and also issues tokens when the same code arrives again.

**Question:** Does proper PKCE stop this bug?

**Answer:** No. A valid verifier can be presented twice. Authorization codes require **cluster-wide atomic single-use**; PKCE does not replace transactions, locks, or consistent compare-and-swap.

### Scenario I — enabling S256-only breaks a legacy client

An old mobile app's current SDK lacks SHA-256 support, while the API serves highly sensitive data.

**Question:** Is keeping plain to avoid disruption always the best choice?

**Answer:** No. Evaluate risk, upgrade feasibility, privilege scope, and security commitments. It may be necessary to **stop issuing tokens** to the old client until upgraded. If a plain exception is granted, assign an owner, deadline, and extra controls rather than loosening the entire AS.

### Scenario J — valid PKCE yet broad access token audience

A client exchanges a code via S256 successfully; the AS returns a JWT whose audience covers every API in the org with scopes exceeding the grant.

**Question:** Does PKCE make that token safe?

**Answer:** No. PKCE protects **code exchange**, not issuance authorization. The AS must mint tokens with proper subject, client, scope, audience, and TTL; resource servers must enforce per-object/action permissions.

### Scenario K — token endpoint pulled from callback query

A client supports two ASs. The callback includes `issuer=other` and `token_endpoint=https://attacker.example/token`; code and verifier are sent to that endpoint.

**Question:** What went wrong?

**Answer:** Mix-up and secret exposure risk. The token endpoint must come from **trusted metadata** for the issuer bound to the pending request; the client must verify the authorization response issuer per profile. Never forward codes, verifiers, or client secrets to an endpoint self-asserted in callback URLs.

### Scenario L — refresh token leaked post-login

An app uses PKCE S256 properly yet writes the refresh token into crash reports.

**Question:** Does PKCE block refresh token replay?

**Answer:** No. Refresh tokens require secure storage, redaction, client/grant binding, rotation or sender constraints per threat model, TTL, and revocation. PKCE is not a replay defense for issued refresh tokens.

## 13. Incident response when AS accepts downgrades

If testing proves the AS issued non-PKCE or `plain` authorization codes for a client required to use S256, treat it as an **issuance boundary vulnerability**, not merely a login UI error.

1. **Scope impact:** affected client registrations, issuers, endpoints, AS versions, configuration timeframe, and impacted grants.
2. **Stop issuing weak codes:** enforce policy rejecting plain/missing challenges; do not patch by letting the token endpoint accept new methods.
3. **Identify live authorization codes:** consider invalidating non-compliant codes without disrupting valid out-of-scope S256 codes.
4. **Assess issued tokens:** scopes/audiences/subjects, code reuse events, anomalous code exchanges, and potential grant/token revocation.
5. **Audit logs/telemetry:** check where authorization URLs with plain `code_challenge`, callback codes, token endpoint verifiers, client secrets, and token responses were stored.
6. **Notify and upgrade clients:** remove fallbacks, align registration policies, and verify end-to-end.
7. **Restore controls:** add anti-downgrade tests at **both** authorization and token endpoints, and monitor anomalies/errors.

**Revocation note:** if refresh tokens/grants are revoked, an already-issued JWT access token validated offline by a resource server can remain valid until `exp` without a denylist/session state. Response must evaluate **active API access**, not just refresh token status.

### 13.1. Observability without storing secrets

Recommended metrics/events:

~~~text
issuerId
clientId
authorizationRequestCount
pkceMethod=S256|plain|missing|unsupported
pkcePolicyDecision=ALLOW|DENY
tokenExchangeResult=SUCCESS|INVALID_GRANT|INVALID_CLIENT
codeReuseDetected=true|false
policyVersion
requestId
~~~

Never record `code_verifier`, raw authorization codes, token responses, client assertions, private keys, or full URLs containing credentials. If using hashed event identifiers for incident correlation, assess data policy and user-tracking implications.

### 13.2. Preventing policy drift across environments

Production might reject plain while staging accidentally permits it due to missing config. When shipping new SDKs, tests must verify:

- All AS instances/regions share identical registration policies.
- Test environments enforce S256 strictly, with no relaxed branches hiding bugs.
- Token endpoint refuses to verify with any method differing from the stored challenge.
- Deployments/rollbacks never open unapproved windows accepting plain.
- Anti-downgrade suites run in CI with dedicated test client fixtures, never production tokens.

## 14. Common mistakes

| Mistake | Why is it dangerous? | Fix |
|---|---|---|
| Assuming missing method means S256 | RFC 7636 defaults missing method to **plain** | Require explicit `S256` |
| Accepting plain for all clients because RFC defines it | Challenge immediately exposes verifier | Enforce S256-only for new clients |
| Client auto-falls back to plain on S256 error | Weakens method under errors/tampering | Fail closed, fix AS/SDK |
| Authorization endpoint issues code without PKCE | Code can be exchanged without verifier | Enforce challenge per registration |
| Token endpoint skips verifier if client authenticated | Bypasses code-specific protection | Enforce client auth and PKCE together |
| Token endpoint reads method from exchange request | Attacker can request weaker method | Use method stored with code |
| Storing challenge without storing method | Unknown how to verify verifier | Store both and original policy |
| One verifier shared across tabs/users | Mixes requests and widens exposure | Dedicated verifier per authorization |
| Generating verifier with timestamp/Math.random | Predictable | High-entropy CSPRNG |
| Using hex hash as S256 challenge | Non-compliant RFC encoding | SHA-256 then unpadded Base64url |
| Checking PKCE only on client | AS can still issue rogue tokens | Server-side AS enforcement |
| Issuing tokens before marking code USED | Race exchanges same code multiple times | Atomic single-use, transaction |
| Logging authorization URL containing plain verifier | Creates secret copies | Eliminate plain, redact URLs/secrets |
| Treating PKCE as OIDC login proof | Misunderstands PKCE's role | Verify ID token and nonce where applicable |
| Substituting PKCE for audience/scope checks | Tokens may be over-privileged | Grant policy and RS authorization |
| Believing PKCE prevents access token replay | Bearer tokens can still be replayed | TTL, token storage, DPoP/mTLS when appropriate |

## 15. Lesson wrap-up checklist

When designing a client and AS implementing Authorization Code + PKCE:

1. **Client type:** classify public/confidential; confidential clients must authenticate at the token endpoint per registered method.
2. **Method:** new clients **emit only S256**; AS rejects plain, missing method, missing challenge, and unknown methods per policy.
3. **Verifier:** CSPRNG, 43–128 unreserved characters; unique per request, stored in protected pending state.
4. **Challenge:** `BASE64URL_NO_PADDING(SHA256(ASCII(verifier)))`; never send verifier to authorization endpoint.
5. **Binding:** code binds client ID, redirect URI, challenge+method, issuer, grant, expiry, and single-use status.
6. **Token exchange:** HTTP POST over TLS, verifying client, code, redirect URI, and verifier per **stored method**.
7. **Fail closed:** no plain fallback, no skipping missing verifiers, no redeeming USED/expired codes.
8. **Concurrency:** atomic code consumption across all AS nodes; handle retries/network timeouts and revocation/auditing.
9. **Request context:** state/CSRF, issuer binding, OIDC nonce when applicable; never infer endpoints from callbacks.
10. **Token issuance:** subject/scope/audience/TTL and client binding strictly match grant; never elevate privileges at token endpoint.
11. **Token usage:** access token sent to right API, JWT/opaque validation, resource/action/tenant authorization.
12. **Refresh/lifecycle:** protect refresh tokens and detect reuse; PKCE does not replace refresh rotation.
13. **Observability:** monitor methods/rejections/attempts while never logging codes, verifiers, or access/refresh tokens.
14. **Legacy:** plain exceptions have owners, deadlines, registration scope, and upgrade plans; prefer blocking if risk exceeds threshold.
15. **Testing:** authorization endpoint, token endpoint, multi-tab, multi-AS, replay, scope/audience, and end-to-end anti-downgrade.

### One-minute summary

~~~text
S256:
    Authorization request  -> code_challenge = BASE64URL(SHA256(verifier))
    Token request          -> code_verifier = verifier
    AS                    -> recomputes S256 and matches stored challenge

plain:
    Authorization request  -> code_challenge = verifier (exposed on front channel)
    Token request          -> code_verifier = verifier
    => Does not protect like S256 when code and request are observed.

S256-only policy:
    missing challenge/method -> DENY
    method=plain             -> DENY
    method unknown           -> DENY
    wrong/missing verifier   -> DENY
    code USED/expired        -> DENY
~~~

**Conclusion:** PKCE provides meaningful security only when **the AS enforces the appropriate method, persists method/challenge bound to the code, and verifies the verifier at code exchange**. For new systems, choose **S256-only** rather than permitting `plain` or silently downgrading over compatibility errors. Even with S256 working properly, **client authentication where applicable, state/issuer/redirect binding, single-use codes, proper scopes/audiences, access/refresh token protection, and resource-level authorization** remain required.

## References

- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): verifier/challenge syntax, S256/plain methods, support requirements, and Appendix B test vector.
- [RFC 7636, §4.3 — Client Sends the Code Challenge with Authorization Request](https://www.rfc-editor.org/rfc/rfc7636#section-4.3): `code_challenge`, `code_challenge_method` parameters, and `plain` default.
- [RFC 7636, §4.6 — Server Verifies code_verifier](https://www.rfc-editor.org/rfc/rfc7636#section-4.6): verifying verifier using method bound to code.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE, downgrade, code interception/injection, refresh token replay.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code Grant, client authentication, redirect URIs, token endpoint, and errors.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): preventing authorization server mix-up.
- [RFC 9101 — The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request](https://www.rfc-editor.org/rfc/rfc9101): JAR and authorization request integrity where applicable.
- [RFC 9126 — OAuth 2.0 Pushed Authorization Requests](https://www.rfc-editor.org/rfc/rfc9126): PAR and back-channel request registration.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): native redirects, external user-agent, and PKCE.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovering trusted issuers and endpoints.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): issuer, audience, and access token claims.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque access token status.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens after incidents.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens against access token replay.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, nonce, and integration with OIDC Authorization Code flow.
- [Spring Security Reference — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): authorized clients and Authorization Code flow in Java.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): authorization endpoint, token endpoint, and custom validation.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): practical guidance preventing OAuth code/token leakage.
