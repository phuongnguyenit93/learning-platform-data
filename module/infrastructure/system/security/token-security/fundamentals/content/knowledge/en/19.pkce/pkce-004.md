# S256 transformation

An SPA or mobile application uses the **OAuth 2.0 Authorization Code flow**. Once the user consents, the authorization server sends the **authorization code** back to the application via a browser or redirect mechanism. If an attacker observes that code, can they exchange it for an access token before the legitimate client? **PKCE** (*Proof Key for Code Exchange*, pronounced "pixy") is designed to reduce **authorization-code interception/injection** risks by forcing the party exchanging the code to prove possession of the **`code_verifier`** used when initiating the transaction.

In PKCE, the client generates a temporary random secret `code_verifier` and sends **`code_challenge`** in the authorization request. With the **S256 transformation**, the challenge is computed as:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
```

In this formula, **BASE64URL-ENCODE must omit `=` padding**. The AS stores the challenge alongside the authorization code. When the client exchanges the code at the token endpoint, it sends the **original `code_verifier`** so the AS can recompute S256 and compare. An attacker who steals only the authorization code **without the corresponding verifier** cannot exchange the code for tokens when the AS enforces PKCE properly.

This lesson belongs to the **PKCE** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses precisely on the **S256 transformation**, while connecting it to the trust model and token lifecycle in OAuth 2.0/OIDC: JWT/opaque access tokens, refresh tokens, issuer/audience/scope, token storage, revocation, and preventing token theft/replay. S256 protects **one step in token issuance**, and does not replace controls after tokens are issued.

By the end of this lesson, you will be able to:

- Compute the **S256 code challenge accurately byte-by-byte** from an RFC 7636–compliant code verifier.
- Distinguish the **secret random value (`code_verifier`)** from the **public commitment (`code_challenge`)**, along with `code_challenge_method=S256`.
- Identify bugs involving standard Base64, retained padding, hashing hex strings, hashing the wrong character encoding, or decoding the verifier before hashing.
- Write Java and JavaScript code to generate challenges and self-verify against the **official RFC 7636 test vector**.
- Explain why the AS must store the binding between authorization code and challenge, verify at the token endpoint, and block PKCE downgrade/stripping.
- Distinguish S256 from **`state`, OIDC `nonce`, client authentication, TLS, audience, scope, and DPoP**.
- Design tests for intercepted codes, wrong verifiers, forged callbacks, multi-tab flows, replay, log leakage, and post-exchange JWT/opaque tokens.

## 1. Where does PKCE sit in the Authorization Code flow?

The OAuth Authorization Code flow separates the **authorization endpoint** (client directs the browser to the AS) and the **token endpoint** (client exchanges the code for tokens). PKCE adds a pair of values for that specific transaction:

1. **Before redirect:** the client creates a random `code_verifier`, keeps it secret, and computes `code_challenge` via S256.
2. **Authorization request:** the client sends the challenge and method name `S256`; **no verifier is sent** at this step.
3. **AS issues code:** if approved, the AS binds the authorization code to the challenge/method/client/redirect context.
4. **Token request:** the client sends the authorization code along with the **original verifier**; confidential clients also authenticate per contract.
5. **AS verifies:** the AS recomputes `BASE64URL(SHA256(ASCII(verifier)))` and compares against the stored challenge. On mismatch, **no token is issued**.
6. **API token usage:** the resource server must still validate the access token, audience, scope, and business permissions.

```mermaid
sequenceDiagram
    participant U as Browser / user
    participant C as OAuth client
    participant AS as Authorization server
    participant RS as Resource server
    C->>C: Generate verifier via CSPRNG, compute S256 challenge
    C->>C: Store verifier + state in pending transaction
    C-->>U: Redirect with code_challenge and method=S256
    U->>AS: GET /authorize
    AS->>AS: Bind challenge/method to authorization request
    AS->>U: Authentication, consent per policy
    AS-->>U: Redirect code + state
    U->>C: Callback
    C->>C: Verify state, issuer, and transaction context
    C->>AS: POST /token with code + original code_verifier
    AS->>AS: Recompute S256(verifier), compare to challenge bound to code
    AS-->>C: Access token if all checks succeed
    C->>RS: Send access token with right audience/scope
    RS-->>C: Only permitted data/actions
```

PKCE **does not turn an authorization code into an access token**. The code must still be issued by the AS, short-lived, single-use, and bound to the right client and redirect URI under OAuth rules.

## 2. Three values to distinguish

| Value | Created by? | Appears where? | Purpose |
| --- | --- | --- | --- |
| `code_verifier` | Client, via cryptographic RNG | Kept temporarily by client; **sent to token endpoint** during code exchange | Secret proving the client initiated the flow |
| `code_challenge` | Client, transformed from verifier | **Authorization request**; AS stores with transaction/code | Commitment for AS to verify the verifier later |
| `code_challenge_method` | Client chooses, AS must support | Authorization request, e.g., `S256` | Specifies the transform so AS can recompute |

With **`S256`**, a challenge is solely the **Base64URL-encoded digest of the verifier**, not an encrypted verifier that can be decrypted back. When the verifier is generated with sufficient randomness, an observer seeing the challenge cannot practically deduce the verifier within standard security bounds.

**Do not equate** challenge with `state` or OIDC `nonce`. They are generated and verified at different points in the flow:

- **`state`**: links the callback to the **browser/authorization transaction**, defending against CSRF by design.
- **OIDC `nonce`**: if sent, checked inside the **verified ID token** to bind the ID token to the authentication request.
- **`code_verifier`**: checked by the AS at the **token endpoint** to bind the authorization code to the client that created the challenge.

## 3. The exact S256 formula

RFC 7636, section 4.2 defines:

```text
S256:
    code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))

plain:
    code_challenge = code_verifier
```

Where:

1. **`ASCII(code_verifier)`** converts the valid verifier characters directly into **ASCII bytes**. Do not append a newline, add spaces, or turn `code_verifier` into a hex string.
2. **`SHA256(...)`** computes the SHA-256 digest of the **verifier bytes themselves**. The digest is **32 bytes** (256 bits).
3. **`BASE64URL-ENCODE(...)`** converts the 32-byte digest to **Base64URL**, replacing `+` with `-`, `/` with `_`, and **omitting `=` padding**.
4. **`code_challenge_method=S256`** explicitly tells the AS to apply this exact calculation when exchanging the code.

```mermaid
flowchart TD
    VER[code_verifier: valid ASCII string] --> A[ASCII bytes]
    A --> H[SHA-256 digest: 32 bytes]
    H --> B[Base64URL encode: URL-safe alphabet]
    B --> N[Remove padding]
    N --> CH[code_challenge: 43 characters for S256]
    CH --> AUTH[Authorization endpoint + method=S256]
    VER -->|Keep secret, send later| TOKEN[Token endpoint]
    TOKEN --> CHECK[AS recomputes challenge and compares]
    AUTH --> CHECK
```

### 3.1. Why is the S256 result 43 characters?

SHA-256 always outputs 32 bytes. Base64 represents 32 bytes as 44 characters **when padded** to complete 4-character blocks. For 32 bytes, the Base64 result ends with **one `=` sign**. Removing that `=` leaves **43 characters**.

Therefore, in **standard S256**, a valid SHA-256 challenge is always **43 characters** long. However, the RFC's ABNF for `code_challenge` allows 43–128 characters to accommodate other methods; **never conclude an arbitrary 43-character string is a properly computed challenge**.

### 3.2. S256 is not keyed encryption

SHA-256 is a **cryptographic hash function**, not a reversible cipher. Base64URL is a **byte-to-character representation encoding**, not cryptographic encryption.

S256 **has no AS shared secret**, does not sign JWTs, does not encrypt authorization codes, and does not prove user identity. The secrecy of the verifier relies primarily on **CSPRNG/entropy**, while the challenge allows the AS to verify that the verifier at code exchange matches the original commitment.

## 4. Requirements for `code_verifier` under RFC 7636

RFC 7636 section 4.1 defines `code_verifier` as a high-entropy string of **43 to 128 characters** from the `unreserved` set:

```abnf
code-verifier = 43*128unreserved
unreserved = ALPHA / DIGIT / "-" / "." / "_" / "~"
```

This means:

| Rule | Valid example | Invalid example |
| --- | --- | --- |
| Length | 43 to 128 characters | 20 characters or 129 characters |
| Letters | `A-Z` and `a-z` | Accented letters like `á`, `Đ` |
| Digits | `0-9` | No issue with digits, provided sufficient entropy |
| Allowed symbols | `-`, `.`, `_`, `~` | `+`, `/`, `=`, spaces |
| Content | Random string via CSPRNG | Timestamps, usernames, predictable UUIDs, or fixed strings |

**Valid charset/length does not guarantee security.** For example, a string of 43 `a`s is formally valid yet has **near-zero entropy**; an attacker can guess the verifier. It must be generated from a **secure random source**.

### 4.1. Generation method recommended by RFC 7636

A practical option:

1. Generate **32 bytes** using a cryptographically secure random number generator (CSPRNG).
2. Encode the 32 bytes as **Base64URL without padding**.
3. Obtain a **43-character** verifier with **256 bits of input entropy** when the CSPRNG is cryptographically sound.

```text
code_verifier = BASE64URL-ENCODE(CSPRNG(32 bytes))
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
```

**The two Base64URL steps in this process operate on different data**: the first converts **random bytes** into the verifier; the second converts the **SHA-256 digest of the verifier string** into the challenge.

Do not confuse this with `SHA256(32 random bytes)` when computing the challenge: the AS hashes the **ASCII of the encoded verifier**, not the raw random bytes again.

### 4.2. Insecure verifier generation patterns

- `Math.random()`, timestamps, sequence numbers, or email/user IDs.
- Reusing an access token, refresh token, client secret, or password as a verifier.
- Generating one verifier at app installation and using it for every login.
- Reusing a verifier across multiple concurrent tabs/authorization codes.
- Putting the verifier in the authorization URL, callback query, or logs for "convenient debugging".
- Using a short nonce/CSRF token and treating it as a verifier.

**Principle:** every **authorization request/transaction** requires a **dedicated verifier**, preserved until code exchange, then consumed/deleted per lifecycle.

## 5. Official test vector from RFC 7636

RFC 7636, Appendix B provides a standard example to test code:

**Code verifier:**

```text
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

**Expected S256 code challenge:**

```text
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
```

The value above is a **public test vector**, for testing/learning only — **never use it as a real verifier in production**. A correct S256 implementation must transform that fixed verifier string into **every exact character** of the challenge.

### 5.1. Byte-level explanation of the test vector

`code_verifier` contains only unreserved ASCII characters. Converting to bytes introduces no BOM, appends no newline, and preserves case. Hashing produces a **binary byte digest**; Base64URL-encode the **binary digest** rather than a hex string. The result uses the URL-safe `-` character and has no padding.

Do not eyeball test vectors or manipulate strings by hand; use a trusted SHA-256/Base64URL library and include an exact check in your unit-test suite.

## 6. Java 11+: generating a standard verifier and challenge

Java provides `SecureRandom`, `MessageDigest`, and `Base64.getUrlEncoder().withoutPadding()` to implement the transformation without writing cryptography manually:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceS256 {
    private static final SecureRandom RANDOM = new SecureRandom();

    private PkceS256() {
    }

    public static String newCodeVerifier() {
        byte[] randomBytes = new byte[32];
        RANDOM.nextBytes(randomBytes);
        // 32 random bytes -> Base64URL without padding -> 43 chars.
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(randomBytes);
    }

    public static String codeChallenge(String codeVerifier) {
        if (codeVerifier == null
                || !codeVerifier.matches("[A-Za-z0-9._~-]{43,128}")) {
            throw new IllegalArgumentException(
                    "code_verifier does not conform to RFC 7636"
            );
        }
        try {
            // Hash ASCII of the verifier STRING, not raw random
            // bytes, and not a hex string.
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(
                    codeVerifier.getBytes(StandardCharsets.US_ASCII)
            );
            return Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable", e);
        }
    }

    public static void main(String[] args) {
        String verifier = newCodeVerifier();
        String challenge = codeChallenge(verifier);
        System.out.println("Verifier length: " + verifier.length());
        System.out.println("Challenge length: " + challenge.length());
        // Never log the verifier value in a real application!
    }
}
```

This is an example **suitable for learning the algorithm**. A real OAuth application must add transaction store protection, redirect/PKCE state, an HTTP client, and token validation. `SecureRandom` must run on a trusted runtime, and the verifier must never appear in logs or telemetry.

### 6.1. Java unit test with the RFC vector

```java
// JUnit 5 illustration; place in your application's actual test suite.
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class PkceS256Test {
    @Test
    void matchesRfc7636AppendixB() {
        String verifier =
                "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
        String expected =
                "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM";

        assertEquals(expected, PkceS256.codeChallenge(verifier));
    }
}
```

This test is crucial: errors from hashing the wrong input or using standard Base64 can "look plausible" yet fail to match the AS.

### 6.2. Checking the verifier value

The regex `[A-Za-z0-9._~-]{43,128}` checks syntax. A verifier crafted from a repeated character still passes the regex, so the **verifier-generation code** must guarantee entropy. The AS usually sees the verifier only at the token request and cannot independently prove it was randomly generated; **responsibility for the random source lies with the client**.

## 7. Browser JavaScript: Web Crypto and Base64URL

For SPAs, use the **Web Crypto API** instead of `Math.random()` or rolling your own SHA-256. An illustrative snippet for a browser secure context:

```javascript
function base64url(bytes) {
  // Convert bytes to binary string for btoa.
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

function createVerifier() {
  const randomBytes = new Uint8Array(32);
  crypto.getRandomValues(randomBytes);
  return base64url(randomBytes);
}

async function s256Challenge(verifier) {
  if (!/^[A-Za-z0-9._~-]{43,128}$/.test(verifier)) {
    throw new Error("Invalid PKCE verifier");
  }
  const asciiBytes = new TextEncoder().encode(verifier);
  const hashBuffer = await crypto.subtle.digest("SHA-256", asciiBytes);
  return base64url(new Uint8Array(hashBuffer));
}

const verifier = createVerifier();
const challenge = await s256Challenge(verifier);
// Store verifier in OAuth transaction, do not send it to /authorize.
// Authorization request: code_challenge=challenge,
// code_challenge_method=S256.
```

`TextEncoder` outputs UTF-8, yet because the verifier contains only unreserved ASCII, UTF-8 bytes here **are identical to the ASCII bytes** required by the RFC. The input-restricting regex is a vital safeguard. Never use arbitrary Unicode strings or accented characters as a verifier.

### 7.1. Never put `code_verifier` in URL queries

Common mistake:

```text
WRONG: /authorize?...&code_verifier=<secret>
RIGHT: /authorize?...&code_challenge=<S256-result>&code_challenge_method=S256
```

`code_verifier` appears only in the **token request** over a protected channel. Query URLs can be recorded in history, logs, referrers, and analytics tools. Sending the verifier in the authorization request defeats PKCE: an attacker observing both code and verifier can exchange the code if other conditions allow.

## 8. Sample Authorization Code + S256 request

The client builds a transaction:

```text
state = high-entropy-random-state-for-this-browser-transaction
code_verifier = CSPRNG-generated-43-char-verifier
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
expected_issuer = https://login.example.com
requested_scopes = openid orders.read
expected_resource = https://api.example.com/orders
redirect_uri = https://shop.example.com/oauth/callback
```

The HTTP authorization request looks like:

```http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fshop.example.com%2Foauth%2Fcallback&scope=openid%20orders.read&state=<random-state>&code_challenge=<43-char-challenge>&code_challenge_method=S256 HTTP/1.1
Host: login.example.com
```

**Placeholders are not real values.** In real requests, parameters must be properly URL-encoded. The AS must know the registered client/redirect URI, permitted scopes/grants, and valid challenge method. Login/consent screens belong to the AS/OP, not to the client collecting user passwords directly.

### 8.1. Why is the challenge allowed in the URL?

The challenge is a **commitment derived from the verifier**; by design it can be sent publicly in the authorization request without **revealing the original verifier** if the verifier is sufficiently random. Still, the authorization URL contains `state`, requested scopes, and potentially privacy-sensitive metadata; avoid logging raw URLs or sending them to unnecessary analytics systems.

The challenge does not convince the AS that the client is authenticated: **proof of possession happens later**, when the client sends the verifier at the token endpoint.

## 9. Callback and token request: sending the original verifier

After AS approval, the browser is redirected to the registered redirect URI:

```http
HTTP/1.1 302 Found
Location: https://shop.example.com/oauth/callback?code=<one-time-code>&state=<same-random-state>
```

The client **first checks `state`**, the browser/session transaction, expected issuer, redirect URI, and anti-mix-up conditions per design. It then looks up the `code_verifier` **stored for this exact transaction** and sends the token request:

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fshop.example.com%2Foauth%2Fcallback&client_id=orders-web&code_verifier=<original-verifier>
```

`code_verifier` must be the **original string**, not `code_challenge`, not a hex digest string, and not Base64-hashed again. The AS takes the raw verifier, **computes S256 itself**, and compares against the challenge stored with the authorization code.

For a **confidential client**, the token endpoint must also perform client authentication via its registered method (e.g., client secret, private-key JWT, or mTLS). **PKCE does not replace client authentication**; nor does a client secret replace S256.

### 9.1. Verification on the authorization server side

Pseudocode:

```text
function exchangeAuthorizationCode(code, verifier, authenticatedClient,
                                   presentedRedirectUri):
    authorization = lookupAuthorizationCode(code)
    require authorization exists and notExpired and notConsumed
    require authorization.clientId == authenticatedClientOrRegisteredPublicId
    require redirectUriMatchesAuthorization(presentedRedirectUri)
    require authorization.pkceMethod == "S256"
    require authorization.hasPkceChallenge
    require verifier conforms to RFC7636 syntax

    candidateChallenge = BASE64URL(SHA256(ASCII(verifier)))
    require secureEqual(candidateChallenge, authorization.pkceChallenge)

    atomicallyConsume(authorization)
    issueAccessTokenUnderGrantedScopesAndAudience()
```

This is **pseudocode**, not an exhaustive list of every OAuth token endpoint condition. In practice, client identity, redirect URI, grant, scope/resource, code lifetime, one-time use, and PKCE method must all be validated per standard and policy.

Comparisons should avoid unnecessary side-channel leaks (constant-time comparison where appropriate), while enforcing length/charset limits before processing. However, **enforcing the proper binding between authorization code and challenge** matters more than any single hash call.

## 10. What must the authorization server store?

When issuing an authorization code, the AS must persist information to verify the token exchange:

```text
AuthorizationCodeRecord {
    code_digest: <protected lookup value>,
    client_id: orders-web,
    redirect_uri: https://shop.example.com/oauth/callback,
    code_challenge: <S256 challenge>,
    code_challenge_method: S256,
    subject: <authorized principal>,
    granted_scopes: [openid, orders.read],
    target_resource: https://api.example.com/orders,
    issued_at: ...,
    expires_at: ...,
    consumed_at: null,
    additional_grant_context: ...
}
```

This is a **conceptual schema**. The AS may use a database, cache, or other protected authorization store. Key requirements:

- **Challenge/method must be tied to the authorization code itself**, not a global "lastChallenge" variable for the client.
- **Method must be stored or integrity-bound**, preventing an attacker from specifying a different method at token exchange.
- The code must be **short-lived, single-use, and bound to client/redirect context**.
- **Granted scopes and audience** are determined by the AS, never elevated based on parameters sent by the client at the token endpoint.
- Do not store plaintext codes or tokens in logs; use a digest/HMAC for lookup if suitable for the design.
- Transactions/atomic consumption are needed so two requests with the same code cannot both succeed.

### 10.1. Taking the challenge solely from the token request is wrong

Anti-pattern:

```text
POST /token
    code=stolen-code
    code_verifier=attacker-verifier
    code_challenge=SHA256(attacker-verifier)    # self-asserted by attacker
```

If the AS trusts a challenge asserted in the **token request**, an attacker can create a fresh verifier/challenge pair for a stolen code. **The challenge must be bound at the authorization endpoint before the AS issues the code**; the token endpoint does not allow changing the challenge.

## 11. Why is S256 stronger than `plain`?

RFC 7636 defines two methods:

| Method | Challenge | What an observer sees |
| --- | --- | --- |
| `plain` | `code_challenge = code_verifier` | Verifier appears directly in the authorization request |
| **`S256`** | `code_challenge = BASE64URL(SHA256(ASCII(verifier)))` | Sees only hash-derived challenge, without the original verifier |

With `plain`, if an attacker observes both the **authorization request** and the **authorization response/code**, they have enough to attempt a token exchange. `S256` is designed against scenarios where **both request and response are readable without knowing the original verifier secret**.

Under RFC 7636, clients capable of S256 **must use S256**; `plain` is only for clients unable to support S256 under RFC conditions. Per modern security practice/RFC 9700, **configure ASs and clients to use S256**, avoiding unnecessary fallbacks/downgrades.

### 11.1. Never silently fall back to `plain` on AS errors

Dangerous handling:

```text
try S256
if server returns any error:
    retry with plain and same verifier          # WRONG
```

Attackers can exploit fallback paths or a misconfigured AS to force a downgrade. Instead:

1. Check metadata/capabilities of the configured AS.
2. Use `S256` per modern profiles.
3. If the AS genuinely does not support S256, **stop and fix configuration/evaluate support**, rather than silently lowering protection.
4. Never send the raw verifier in the authorization request "just to make it work".

### 11.2. Omitted method

RFC 7636 defines that **if `code_challenge_method` is omitted, the default method is `plain`** for compatibility. Thus, a client intending S256 must **explicitly send `code_challenge_method=S256`**.

The AS needs policies against **PKCE stripping/downgrade**: never let a token request without a verifier "pass" validation if the authorization request should have used PKCE; require PKCE for protected clients/flows.

## 12. Threat analysis: attacker knows code yet not verifier

Suppose an SPA initiates Authorization Code + PKCE:

- Verifier `V` is randomly generated and stored in the client's transaction store.
- Challenge `C = S256(V)` is sent to the AS.
- The AS issues authorization code `K` bound to `C`.
- An attacker intercepts `K` via redirect URI or URL leakage yet **lacks `V`**.

The attacker tries:

```text
POST /token
    code = K
    code_verifier = V_attacker
```

The AS computes `S256(V_attacker)` and compares it to `C`. Mismatch ⇒ **rejected**. The attacker cannot exchange the code merely by knowing challenge `C` because finding a valid verifier requires solving the preimage problem on SHA-256 for a high-entropy verifier.

**Limitation of this conclusion:** if an attacker controls client JavaScript, obtains **both code and verifier**, or forces the legitimate client to execute the token exchange for them, PKCE no longer protects under the "code-interception only" assumption. **PKCE is not defense against XSS, endpoint RCE, or post-issuance token theft.**

### 12.1. Authorization-code injection

Beyond code interception, an attacker may try to **inject a code from another transaction** into the client's callback. With PKCE properly enforced, the attacker's code is typically bound to a **different challenge**, so it cannot be exchanged using the victim transaction's verifier. Even so, the client must still **verify state/transaction, issuer, and redirect context**; never use PKCE as an excuse to drop callback protections.

### 12.2. Pre-computed or predictable verifiers

If an application uses a **fixed verifier** across logins, an attacker can learn it from the binary/source or guess configuration, causing S256 to no longer prove each flow was started by the right client instance. **S256 is only strong when the verifier is secret and unpredictable**.

## 13. PKCE stripping and enforcement at the AS

A critical flaw occurs when an AS/SDK accepts **the same client or grant** via two paths:

1. Authorization request includes `code_challenge`; token endpoint requires verifier.
2. Authorization request **has the challenge stripped** yet the AS still issues a code, and the token endpoint allows exchanging the code **without a verifier**.

If an attacker can strip/alter the challenge parameter in some context, the protection collapses. Countermeasures:

- AS **mandates PKCE** for configured OAuth clients/flows, especially public clients.
- When an authorization code has `S256` bound, the token endpoint **strictly requires the verifier**, with no bypass branch.
- Do not allow the token request to add/change the stored challenge/method.
- Reject unsupported methods and malformed challenges/verifiers.
- Protect authorization endpoint, redirect URI, registration, and state/issuer context.
- Monitor telemetry for `invalid_grant` token exchange failures by internal reason without logging secrets.

```mermaid
flowchart TD
    REQ[Authorization request] --> MUST{Client/flow requires PKCE?}
    MUST -->|Yes yet missing challenge| REJECT[Reject]
    MUST -->|Valid S256 challenge| ISSUE[AS issues code bound to challenge]
    MUST -->|Not mandatory per profile| POLICY[Apply corresponding policy]
    ISSUE --> EXCHANGE[Token request: code + verifier]
    EXCHANGE --> MATCH{Code/client/redirect/time and S256 match?}
    MATCH -->|No| REJECT
    MATCH -->|Yes| TOKEN[Issue access token per grant]
```

### 13.1. Metadata on supported methods

OAuth Authorization Server Metadata (RFC 8414) may publish `code_challenge_methods_supported`, for example:

```json
{
  "issuer": "https://login.example.com",
  "authorization_endpoint": "https://login.example.com/authorize",
  "token_endpoint": "https://login.example.com/oauth2/token",
  "code_challenge_methods_supported": ["S256"]
}
```

This metadata field is **not always present**. Clients must never trust an unknown AS merely because it advertises `S256`. Issuer, endpoints, client registrations, and metadata must come from **managed trusted sources**, with S256 verified in actual integration testing.

## 14. PKCE across SPA, mobile, and confidential backends

| Architecture | Why is S256 needed? | Where is the verifier stored? | What else must be protected? |
| --- | --- | --- | --- |
| **SPA public client** | Code passes through browser; no secret can be kept confidential | Transient transaction in memory/SDK storage suited for redirect | XSS, state/session, callback, access/refresh tokens |
| **Native mobile public client** | Code can be intercepted via redirect handler/deep link | Transient app state, tied to app instance flow | System browser, redirect URI, keychain/keystore, device loss |
| **CLI/native desktop** | Localhost/custom scheme redirect can be hijacked by another listener | Process memory/temporary OS credential context | Localhost binding, session/user separation, history/logs |
| **Confidential web/BFF client** | Adds defense in depth against code interception/injection | Server-side pending transaction store | Client authentication, session cookie, CSRF, KMS/DB |

**S256 is valuable even for confidential clients**; client authentication and PKCE solve different problems. A backend with a secure client secret can still suffer **authorization code injection** if callback/session binding is flawed.

### 14.1. SPAs must persist the verifier across redirects

When an SPA redirects away, JavaScript memory disappears. An OAuth SDK may store `state`, `code_verifier`, and related metadata in **sessionStorage or a temporary transaction store** to handle the callback. That alone does not create an XSS-safe environment:

- `code_verifier` is a temporary secret; keep it only long enough to finish the authorization flow.
- Never store the verifier in `localStorage` permanently or share it across flows.
- Never write the verifier to URLs, source maps, logs, or metrics.
- Once the callback finishes or expires, **delete the transaction**.

### 14.2. Mobile redirects do not replace PKCE

Native apps typically use **Authorization Code + PKCE** via the OS browser, avoiding embedded fake webviews to collect passwords. With custom URL schemes, another app can register the same scheme; with claimed HTTPS links, domain/app association checks are still needed. PKCE reduces the risk of **a code received by another app**, yet must combine with redirect URI registration/validation.

### 14.3. BFF keeps verifiers and OAuth tokens out of the browser

The BFF creates the verifier and state on the backend; the browser receives only the redirect and post-login holds an appropriately `HttpOnly`/`Secure`/`SameSite` session cookie. The BFF must bind the transaction to the browser session. **Never look up the verifier solely by `state` without session binding**, as an attacker could attempt to attach their callback to the victim's session.

## 15. Multiple tabs and multiple authorization requests

A web app may have two Authorization Code flows open simultaneously:

| Transaction | State | Verifier | Challenge | Scopes |
| --- | --- | --- | --- | --- |
| A | `state-A` | `verifier-A` | `S256(verifier-A)` | `openid orders.read` |
| B | `state-B` | `verifier-B` | `S256(verifier-B)` | `openid orders.create` |

The client **must not** keep just a single `latestVerifier` variable. If callback A arrives after callback B, code A must be exchanged with **verifier-A**, not verifier-B.

**Proper design:**

1. Each flow has its **own state and verifier**, never shared.
2. The transaction store maps `state → verifier, issuer, redirect URI, scopes, nonce, expiresAt`.
3. Callback verifies `state` **belongs to the current browser/session**, is unexpired, and is unused.
4. Client retrieves that transaction's exact verifier and exchanges the code at the **right token endpoint**.
5. Consume the transaction once; duplicate callback requests do not reuse the old code/verifier.
6. Bound the number of pending flows and their lifetime to prevent DoS/memory leaks.

PKCE works properly **per individual authorization code**, not as "one challenge for the entire client".

## 16. PKCE, state, nonce, redirect URI, and issuer: distinct defense layers

| Mechanism | Verified where? | Primary risk mitigated |
| --- | --- | --- |
| **S256 PKCE** | AS token endpoint | Authorization code intercepted/injected yet attacker lacks verifier |
| **`state`/browser transaction binding** | OAuth client callback | Callback outside session, login CSRF, and transaction confusion |
| **OIDC `nonce`** | OIDC client checking ID token | ID token unbound to authentication request/replay per profile |
| **Registered redirect URI** | AS authorization/token endpoints and client | Delivering code to attacker URI or wrong client |
| **Issuer identification (`iss`)** | OAuth client and RS per profile | Mix-up across multiple authorization servers |
| **Client authentication** | AS token endpoint | Proving confidential client possesses registered credentials |
| **TLS** | All network paths | Network eavesdropping/tampering |
| **Audience (`aud`)** | Resource server checking access token | Valid token issued for a different API |
| **Scope + object policy** | Resource server | Actions or data unauthorized for token/principal |

**No single mechanism replaces all the others.** A valid `state` does not prove a valid `code_verifier`; a valid `code_verifier` does not prove the user has rights to all Orders; an ID token with a valid nonce cannot be used as a Bearer access token for APIs.

### 16.1. Note on CSRF and PKCE

OAuth Security BCP (RFC 9700) notes that **PKCE can provide CSRF protection under proper implementation conditions**, particularly when the AS strictly enforces binding codes to challenges. However, applications with multiple tabs, multiple providers, login sessions, or callback-context business logic still commonly need **explicit transaction binding**.

For this lesson, the recommended pattern is **PKCE S256 + random state bound to browser session + issuer/redirect binding**. This configuration is straightforward to explain and test; never conclude "using PKCE lets us drop state/nonce" without assessing the profile, SDK, and security model.

### 16.2. OIDC Code Flow

An OIDC client may send `scope=openid` and `nonce` per profile. If `nonce` is sent, the client must verify the claim inside the **verified ID token**. PKCE protects the authorization code, **it does not verify the ID token signature**. ID tokens are checked for `iss`, `aud` matching client ID, `exp`, and `nonce` as applicable.

The Orders API continues to accept only **access tokens** with the proper audience. Never send an ID token to an API just because it shares the same issuer or user subject.

## 17. Common Base64/SHA-256 mistakes

| Mistake | Wrong result | Correct approach |
| --- | --- | --- |
| Hashing **initial random bytes** instead of verifier ASCII | Challenge differs from AS computation | `SHA256(ASCII(code_verifier))` |
| Hashing **hex string of verifier** | Alters entire input | Hash verifier ASCII bytes directly |
| Encoding SHA-256 digest as **64-char hex** | Not RFC 7636 S256 challenge | Base64URL of **32-byte digest** |
| Using standard Base64 with `+`, `/` | Non-URL-safe alphabet characters | Base64URL `-`, `_` |
| Keeping `=` padding | S256 challenge is 44 chars instead of 43 | **Omit padding** |
| Hashing `verifier + "\\n"` from shell echo | Wrong digest | Do not append newline/space |
| Trimming/normalizing/lowercasing verifier | Verifier is mutated | Use exact verbatim verifier string |
| Creating verifier from Unicode `á`/emoji | Violates standard charset | 43–128 unreserved ASCII chars |
| Sending challenge as verifier | AS computes S256 of challenge, mismatch | Token request sends **original verifier** |
| Sending `code_challenge_method=plain` after hashing | AS handles as plain, mismatch or downgrade | Explicit `S256` |
| Omitting method assuming S256 default | RFC defaults to plain | Explicit `code_challenge_method=S256` |
| Generating 12-char verifier or sequential string | Predictable/fails ABNF | CSPRNG ≥ 32 bytes, Base64URL |

### 17.1. "Double encoding" example

Wrong:

```text
randomBytes = CSPRNG(32)
verifier = BASE64URL(randomBytes)
challenge = BASE64URL(SHA256(BASE64URL(ASCII(verifier))))
```

Right:

```text
randomBytes = CSPRNG(32)
verifier = BASE64URL(randomBytes)
challenge = BASE64URL(SHA256(ASCII(verifier)))
```

In the wrong version, the client unnecessarily Base64URL-encoded the **verifier string** before hashing, yielding a challenge different from what the AS computes upon receiving the original verifier.

### 17.2. Why not use the platform default charset?

A compliant verifier permits only ASCII, so `StandardCharsets.US_ASCII` in Java clearly expresses intent. UTF-8 of ASCII characters produces identical bytes, yet failing to restrict charset/length makes it easy for out-of-range Unicode to slip into the flow and behave unexpectedly. **Validate syntax before computing S256**.

## 18. Debugging `invalid_grant` errors caused by S256

When the token endpoint rejects a code exchange, OAuth RFCs typically return `invalid_grant` for an invalid code or mismatched binding. There is no standard message reporting "SHA-256 mismatch" in detail to clients.

Check in order **without printing secrets to logs**:

1. **Did the client use the right `state`/transaction?** Were verifiers mixed between two tabs?
2. **Valid verifier syntax?** 43–128 chars, unreserved ASCII, no padding, no newline?
3. **Does challenge match the RFC 7636 test vector?** If not, hash/Base64URL bug.
4. **Did the authorization request include `code_challenge_method=S256`?** Was it stripped or rewritten by a proxy?
5. **Did the AS store challenge/method alongside the exact code?** Was any global state overwritten?
6. **Did the token request send the original verifier?** Not the challenge, not a hex hash.
7. **Do Client ID/redirect URI/issuer match the transaction?** Was the wrong token endpoint called?
8. **Is the code unexpired/unused?** Duplicate browser callback or retry after the AS already consumed the code?
9. **Is confidential client authentication valid?** This failure is independent of PKCE.
10. **Did network/URL encoding alter the verifier?** Is the HTTP form serializer correct?

**Never disable PKCE to "find the bug" in production.** Verify using test vectors in unit tests and diagnostic metadata containing no verifier, challenge, code, or access token.

### 18.1. What is safe to log?

Log: internal correlation ID, issuer identifier, client ID per policy, method=S256, verifier/challenge length (if needed), failure stage, and error code. **Never log `code_verifier`, authorization code, access token, or refresh token values**. Even the challenge, though less secret than the verifier, should be logged sparingly alongside transaction IDs to limit unnecessary tracking/correlation.

### 18.2. Hashing is right yet AS still rejects

Matching the test vector **only confirms the client's S256 algorithm is right**. The AS can still reject if the code expired, was already used, belongs to another client, has a redirect URI mismatch, failed client authentication, had its grant revoked, or if the token request used invalid HTTP form encoding. Distinguish **wrong PKCE transformation** from **wrong OAuth transaction binding**.

## 19. PKCE does not protect access/refresh tokens after issuance

When code exchange succeeds, the AS may return:

```json
{
  "access_token": "<orders-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read",
  "refresh_token": "<optional-refresh-token>"
}
```

**PKCE's primary role ends at authorization code exchange**. It does not automatically:

- Stop XSS JavaScript from reading an access token if an SPA stores it in `localStorage`.
- Stop an attacker from using a **copied bearer access token** while still valid.
- Guarantee a JWT access token has the right `aud`, `iss`, `exp`, or scope.
- Enforce refresh token rotation/revocation.
- Prevent a client from sending a token to the wrong API.
- Check resource owner/tenant or business roles.

### 19.1. Both JWT and opaque tokens need resource server validation

| Access token | Resource server validates | Can PKCE replace it? |
| --- | --- | --- |
| **JWT access token (JWS)** | Signature, algorithm/key, `iss`, `aud`, `exp`, `nbf`, type/profile, scope, object policy | **No** |
| **Opaque access token** | Introspection `active` from trusted AS, resource binding/audience, scope, expiry/policy | **No** |
| **Sender-constrained token** | Checks above + DPoP proof/mTLS certificate binding | **No** |

Never send `code_verifier` to a resource server. The verifier serves only the AS/token endpoint during Authorization Code exchange.

### 19.2. Are refresh tokens mandatory?

No. Authorization Code + PKCE may return only an access token or also a refresh token depending on AS policy. If a refresh token is issued to a **public client**, OAuth Security BCP requires rotation or sender constraints to mitigate replay under applicable conditions. For a confidential BFF, refresh tokens need client binding, server-side storage, expiry/revocation, and corresponding policy.

**S256 does not turn a public client into a confidential client**, nor does it relax refresh token management requirements.

## 20. Applied scenario analysis

### 20.1. Scenario A: attacker sees only the authorization code

A mobile app uses S256 and keeps the verifier in app context. A rogue redirect handler app receives the code without the verifier. If the AS validates PKCE properly, **the attacker's token exchange is rejected**. This is the core goal.

**Limitation:** if the attacker can also read app memory and steal the verifier, S256 cannot help. Runtime/OS storage and post-issuance tokens must still be protected.

### 20.2. Scenario B: two tabs share a single verifier

Tabs A and B start logging in close together. The client uses a single `globalVerifier`, overwritten by tab B. A's callback arrives later and uses verifier B. **Right outcome** when the AS enforces PKCE: A's token request is rejected. **Fix:** per-state transaction mapping + separate verifiers; never turn off PKCE to bypass the error.

### 20.3. Scenario C: frontend puts verifier in authorization URL

A developer debugging the flow adds `code_verifier` to the `/authorize` URL. Attackers/telemetry can observe the secret. Even though the code challenge is still right, **the anti-code-interception goal is undermined**. Remove the verifier parameter, revoke/re-test affected flows.

### 20.4. Scenario D: app uses `plain` because it is "easy to compute"

The client uses `code_challenge=verifier` in the query string. Attackers observing the request learn the verifier. **Solution:** use `S256`, verify AS support; never retain an unassessed fallback to plain.

### 20.5. Scenario E: JWT access token passes S256 yet has wrong audience

A client exchanges a code for an access token meant for Reports API, then sends it to Orders API. Orders must **reject** based on audience, regardless of the prior code flow using PKCE properly. **PKCE protects the code exchange; audience protects the resource server.**

### 20.6. Scenario F: missing nonce/state while verifier is valid

A forged callback or wrong issuer may carry an authorization code/verifier associated with the wrong browser/session transaction. If the client skips state and issuer context verification, login confusion can happen even if the AS uses PKCE. **Combine transaction binding and PKCE**, without misassigning responsibilities.

### 20.7. Scenario G: verifier reused indefinitely

A mobile app creates a verifier once at install time and persists it permanently in settings. If an attacker steals it, many future authorization codes can be abused; using S256 cannot rescue flawed entropy/lifecycle design. **Every authorization transaction needs a fresh verifier**, deleted upon completion.

## 21. S256 transformation test matrix

| # | Test input / behavior | Expected result |
| --- | --- | --- |
| 1 | RFC 7636 Appendix B verifier | S256 challenge **matches RFC vector exactly** |
| 2 | 32 CSPRNG bytes Base64URL-encoded | 43-character verifier, valid syntax |
| 3 | Random 43-char verifier | Base64URL SHA-256 challenge is exactly 43 chars |
| 4 | 42-character verifier | Client/AS rejects |
| 5 | 129-character verifier | Client/AS rejects |
| 6 | Verifier containing `+`, `/`, or `=` | Rejected for invalid charset |
| 7 | Verifier containing spaces, newline, or Unicode | Rejected |
| 8 | Verifier of identical characters | Generator entropy policy test; never used as production secret |
| 9 | Hashing raw random bytes instead of verifier ASCII | Does not match RFC vector |
| 10 | Hashing hex string | Does not match RFC vector |
| 11 | Hashing `verifier + newline` | Does not match RFC vector |
| 12 | Hex-encoding SHA-256 digest | Does not match RFC vector |
| 13 | Standard Base64 with `+` and `/` | Mismatches on vectors containing those symbols |
| 14 | Base64URL retaining `=` padding | Invalid standard S256 format |
| 15 | Valid challenge yet `code_challenge_method=plain` | Token exchange not treated as S256 |
| 16 | Authorization request omits method for S256-required client | AS applies anti-downgrade policy, does not silently grant S256 protection |
| 17 | Code issued with challenge A, token request sends verifier B | `invalid_grant`/rejected; no token issued |
| 18 | Token request sends only challenge, no verifier | Rejected |
| 19 | Token request alters bound challenge | AS refuses challenge override |
| 20 | Public client authorization request omits PKCE when AS requires it | AS rejects request |
| 21 | Attacker intercepts code, lacks verifier | Cannot redeem code |
| 22 | Callback state invalid despite verifier existing in app | Client rejects prior to token exchange |
| 23 | Callbacks for two tabs arrive out of order | Each code uses its own transaction's verifier |
| 24 | Callback replays same code/state | Client/AS rejects reuse |
| 25 | Multi-issuer callback from AS A while client selected AS B | Rejects mix-up, never sends code/verifier to wrong AS |
| 26 | Confidential client auth fails despite valid S256 | AS rejects token request |
| 27 | Valid S256 yet expired authorization code | AS rejects |
| 28 | Valid S256 yet redirect URI mismatch | AS rejects per redirect binding |
| 29 | Token issued properly, yet JWT access token `aud` mismatches RS | RS rejects |
| 30 | Bearer access token copied post-issuance | Evaluate impact/TTL/revocation model, do not expect PKCE to block |
| 31 | Public client refresh token reused after rotation | AS enforces reuse policy per BCP |
| 32 | Verifier/code appears in access logs/telemetry | Redaction/security test detects and stops leak |
| 33 | AS returns 503 or token endpoint times out | Client does not disable PKCE or retry infinitely |
| 34 | SDK uses `SHA-256` yet double-Base64URL-encodes | Vector and integration tests catch bug |

Maintain **unit tests** for formulas/encodings, **Authorization Code integration tests** against a real test-environment AS, **negative tests** for PKCE binding/downgrade, **browser/native E2E tests** for callbacks/sessions, and **security reviews** against token theft/replay threat models. Do not just test "login returns 200".

## 22. S256 implementation checklist

1. **Compliant code verifier?** 43–128 unreserved ASCII chars, generated per flow with CSPRNG, sufficient entropy?
2. **Exact formula?** `BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))`, hashing raw original verifier directly without hex/extra newlines?
3. **No padding?** 43-character challenge for SHA-256, URL-safe Base64URL, no `=`?
4. **RFC 7636 test vector included?** Verifier `dBjft...` produces exact challenge `E9Mel...` in a pinned unit test?
5. **Valid authorization request?** `code_challenge` sent with `code_challenge_method=S256`, verifier absent from URL?
6. **AS enforces PKCE?** Code binds challenge/method, token endpoint requires matching verifier and blocks stripping/downgrade?
7. **Valid token exchange?** Sends original verifier, never challenge; AS validates code/client/redirect/expiry/one-time use?
8. **Transaction binding?** `state`/browser session, issuer, redirect URI, and verifier stored per authorization flow?
9. **Multi-tab handled?** No global verifier, no overwriting transactions, single-use callback consumption?
10. **Right client classification?** SPA/mobile are public clients; confidential backends still use client authentication and should use PKCE?
11. **Proper OIDC?** If nonce sent, verify ID token nonce; never use ID token as API access token?
12. **Post-exchange token protection?** Access token TTL, refresh policy, storage, revocation, sender constraints per threat model?
13. **Resource server validates?** JWT signature/opaque introspection, `iss`, `aud`, `exp`, scopes, and owner/tenant?
14. **No secret logging?** Codes, verifiers, access/refresh tokens, and sensitive callback URLs excluded from telemetry/URL analytics?
15. **Clear failure policy?** If AS lacks S256 or errors out, never silently fall back to plain or disable PKCE?
16. **Security testing?** Code interception/injection, PKCE stripping, wrong verifier, reused code, callback CSRF, mix-up, and multi-tab?

## 23. Operational summary: one-minute S256 audit

When reviewing PKCE code, ask four questions:

**Question 1 — Is the verifier genuinely secret and random?** Generated per flow, high entropy, 43–128 valid characters, kept away from authorization URLs/logs.

**Question 2 — Is the challenge byte-accurate?** Hash **ASCII of the exact verifier string** with SHA-256, Base64URL-encode the **32-byte digest**, and **omit padding**. S256 output is 43 characters, verified against the RFC test vector.

**Question 3 — Does the AS bind the challenge to the code?** Authorization request sends challenge/method; token endpoint takes original verifier, **recomputes challenge and matches stored value**, while verifying client/redirect/expiry and one-time code.

**Question 4 — Are the other defense layers intact?** `state`/issuer/nonce/PKCE transactions protect the flow, while the resource server must check `aud`/scope/claims/permissions and the system must protect access/refresh tokens from theft.

**Conclusion:** **the S256 transformation is a one-way transformation from a random `code_verifier` to a public `code_challenge`**. The exact formula is **`BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))`** with **unpadded** Base64URL; the AS uses the original verifier at the token endpoint to verify the challenge bound to the authorization code. S256 reduces the risk of a code interceptor exchanging it for tokens, yet only works when **the verifier has high entropy, remains confidential, the AS enforces PKCE against downgrades, and transactions are properly bound**. Protecting scope, audience, token storage, revocation, and replay continues after the authorization code is exchanged for an access token.

## References

- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): section 4.1 verifier, section 4.2 S256 transformation, sections 4.3/4.5 requests, Appendix B test vector.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE, CSRF, authorization-code injection, downgrade defenses, and bearer token risks.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code flow, client authentication, token endpoint, code binding, and scope.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): `code_challenge_methods_supported` metadata and trusted AS endpoints.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer in authorization responses and mix-up prevention.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restriction for tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting access tokens via Authorization header and bearer risks.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `aud`, `exp`, and `nbf` claims.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token JWT validation and resource server audiences.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque token status at resource servers.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking OAuth access/refresh tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens outside PKCE's scope.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, `nonce`, and OIDC verification.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): practical guidance on PKCE, redirect URIs, token storage, and security.
