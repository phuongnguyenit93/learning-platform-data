# Code challenge methods

In the OAuth 2.0 Authorization Code flow, an application sends `response_type=code` and waits for the authorization server (AS) to redirect the browser back to a callback with an **authorization code**. If an attacker intercepts that code before the application exchanges it, can they call the token endpoint themselves to obtain an access token? **PKCE (Proof Key for Code Exchange)** reduces that risk by binding the authorization code to a temporary random secret of **that exact authorization transaction**.

The **`code_challenge_method`** parameter specifies how the client creates **`code_challenge`** from **`code_verifier`**. The two methods defined in RFC 7636 are **`S256`** and **`plain`**. They do not offer equivalent protection: **`S256` is the preferred option and should be mandatory in modern systems**; `plain` exposes the verifier in the authorization request, weakening defense against certain request-interception models.

This lesson belongs to the **PKCE** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It focuses on code challenge methods, string and entropy rules, the S256 formula, the full authorization/token exchange, AS-side validation, downgrade/code-interception defenses, Java and JavaScript, Spring Security, and the relationship between PKCE and JWTs, opaque tokens, and access/refresh tokens in OAuth 2.0/OIDC.

## 1. Three values to distinguish: verifier, challenge, and method

| Value | Created by | Where is it used? | Is it a secret? |
|---|---|---|---|
| **`code_verifier`** | OAuth client, fresh per authorization transaction. | Sent to the **token endpoint** when exchanging the authorization code. | **Yes**: must be protected from parties not authorized to exchange the code. |
| **`code_challenge`** | Client derived from the verifier. | Sent to the **authorization endpoint**, linked by the AS to the code. | Not an independent secret when using `S256`; transaction integrity must still be protected. |
| **`code_challenge_method`** | Client chooses from methods supported by AS. | Sent alongside challenge at the **authorization endpoint**. | Not a secret; determines how the AS verifies the verifier. |

Example with PKCE:

```text
Authorization request:
  response_type=code
  client_id=orders-web
  code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
  code_challenge_method=S256

Token request:
  grant_type=authorization_code
  code=AUTHORIZATION_CODE_PLACEHOLDER
  code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

The verifier/challenge strings here are **public test vectors from RFC 7636**, used to verify the algorithm — **never reuse them as secrets in production systems**. The authorization code in the example is only a placeholder.

**Mandatory rule:** the verifier never travels in the authorization URL as a PKCE parameter. The AS only knows the challenge from the initial request; when exchanging the code, the AS receives the verifier and verifies that it produces the stored challenge.

## 2. Why is PKCE needed in the Authorization Code flow?

The Authorization Code flow separates two channels:

1. **Front channel:** the browser/external user-agent navigates to the authorization endpoint and receives a redirect carrying the authorization code.
2. **Token exchange:** the client calls the token endpoint with the code and required bindings to obtain an access token.

An authorization code can leak via deep-link hijacking, callback URL logs, browser extensions, another app registering the same private-use URI scheme, open redirects, or a compromised client environment. The code itself must be short-lived, single-use, and bound to the client/redirect, yet **public clients cannot protect a static client secret**.

```mermaid
flowchart TD
    C[Client generates random verifier] --> H[Create S256 challenge]
    H --> A[Authorization request: challenge + method]
    A --> AS[Authorization Server authenticates / issues code]
    AS --> R[Redirect callback with code]
    R --> T[Client sends code + verifier to token endpoint]
    T --> V{AS recomputes challenge and compares to stored?}
    V -- Mismatch --> D[invalid_grant / reject]
    V -- Match --> B{Code valid, unused, matching client/redirect?}
    B -- No --> D
    B -- Yes --> I[Exchange code once; issue tokens per grant]
```

An attacker who obtains the **code without the verifier** cannot pass the PKCE check if the AS implements it correctly and the method is not downgraded. PKCE does not prove the party presenting the **access token** later is the legitimate user: a stolen bearer access token can still be replayed while valid.

## 3. Two code challenge methods in RFC 7636

| Characteristic | `S256` | `plain` |
|---|---|---|
| Challenge construction | `BASE64URL(SHA256(ASCII(code_verifier)))` | `code_challenge = code_verifier` |
| Is verifier directly exposed in authorization request? | **No**; only the Base64URL-encoded digest is present. | **Yes**, because the challenge is the verifier itself. |
| Protection if attacker sees authorization request/challenge but not verifier | Yes, relying on high verifier entropy and preimage resistance of SHA-256. | No; attacker learns the verifier from the challenge. |
| Support in RFC 7636 | Standard method; AS implementing PKCE must support it. | Included in standard for constrained compatibility cases. |
| Recommendation for new deployments | **Use and enforce** wherever supported. | Avoid; consider only as a risk-assessed compatibility exception. |
| Value sent in token request | **Original** verifier, not the challenge. | Original verifier (identical to challenge). |

### The `S256` method

Definition:

```text
code_challenge = BASE64URL-ENCODE(
    SHA256(ASCII(code_verifier))
)
```

- `ASCII(code_verifier)`: converts the verifier string to ASCII bytes within the valid charset.
- `SHA256(...)`: SHA-256 hash function returning **32 bytes**.
- `BASE64URL-ENCODE(...)`: encodes using the URL-safe alphabet, **omitting `=` padding characters**.
- Standard S256 output for 32 SHA-256 bytes is always **43 characters** long.

**SHA-256 is not keyed encryption**, nor a digital signature, and there is no operation to "decrypt" the challenge back into the verifier. Guessing resistance relies on **sufficient verifier entropy** and the one-way structure of the hash function.

### The `plain` method

Definition:

```text
code_challenge = code_verifier
```

The AS verifies the verifier at the token endpoint **by exact equality** against the stored challenge. If an attacker can read the authorization request, they can learn the verifier even without reading the token request.

RFC 7636 includes `plain` for compatibility with clients limited in hashing capabilities. However, modern applications (Java backends, browser Web Crypto, mobile OS APIs) routinely support SHA-256; **never choose `plain` just because it is simpler to code**.

## 4. Default value when `code_challenge_method` is missing

Under RFC 7636, if a client **sends `code_challenge` without `code_challenge_method`**, the AS treats it as **`plain`** per the specification's default rule.

Example:

```text
code_challenge=abc...
# Missing code_challenge_method
=> RFC 7636 interprets method as "plain", not "S256".
```

Consequences:

- Never assume every request containing `code_challenge` uses S256.
- An **`S256`-only** policy must reject requests missing the method even though the RFC defines a `plain` default.
- A request missing **both challenge and method** does not magically become a PKCE flow; if the client/profile mandates PKCE, the AS must reject rather than issue an unbound code.
- A client sending `code_challenge_method=S256` without a challenge is an invalid request and must not silently skip PKCE.
- Unrecognized methods (e.g., unregistered/unsupported `S512`) must be rejected; never fall back automatically.

**Never perform a "try S256, if it fails try plain" downgrade**: client and server must agree on a valid method upfront and store that method bound to the authorization code.

## 5. Syntax and entropy of `code_verifier`

RFC 7636 specifies:

```text
code-verifier = 43*128unreserved

unreserved = ALPHA / DIGIT / "-" / "." / "_" / "~"
```

That means the verifier must be **43 to 128 ASCII characters** long, and each character must belong to one of:

- Letters `A–Z`, `a–z`.
- Digits `0–9`.
- Characters `- . _ ~`.

No spaces, `+`, `/`, `=`, newlines, or arbitrary Unicode.

**Length does not equal entropy**. A string of 128 `A`s remains trivial to guess. The verifier must be generated with a **CSPRNG** (cryptographically secure pseudorandom number generator), freshly per authorization transaction, without timestamps, user IDs, sequential counters, or non-cryptographic random functions.

### Common verifier generation pattern

Generate **32 random bytes** and Base64URL-encode **without padding**:

```text
randomBytes = CSPRNG(32 bytes)
code_verifier = BASE64URL(randomBytes)
=> 43 characters, corresponding to ~256 bits of entropy
```

This is the RFC 7636–recommended way to obtain a high-entropy verifier. There is no need to generate a 128-character verifier when 32 random bytes already meet security requirements; being longer does not compensate for leaking the verifier.

**Lifecycle:** every time an authorization transaction opens, generate a fresh verifier, bind it to the transaction, and delete it after the code exchange completes or fails. Never write it to logs, analytics, crash reports, callback queries, or browser URLs.

## 6. Standard S256 test vector for self-verification

RFC 7636 gives the verifier:

```text
dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

Corresponding S256 challenge:

```text
E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM
```

A compliant implementation must produce the **exact** result above from the given verifier.

| Step | Data/transformation | Key reminder |
|---|---|---|
| 1 | Verifier ASCII bytes | No Unicode normalization or appended newlines. |
| 2 | SHA-256 over verifier bytes | Use real SHA-256, never a custom hash. |
| 3 | Base64URL over 32-byte digest | Use `-` and `_` instead of `+` and `/`; omit padding. |
| 4 | Challenge matching | Exact string/byte comparison; case-sensitive. |

**Do not Base64URL-encode the verifier and then hash that Base64URL string** if the verifier is already the final string. The S256 formula hashes the **ASCII bytes of the exact verifier string sent to the token endpoint**.

### Common test vector pitfalls

- Calling `SHA256(UTF-16 bytes)` instead of ASCII bytes.
- Using standard Base64 with `+`, `/`, or keeping `=`.
- Hashing the hex representation of the verifier rather than the raw verifier.
- Having a trailing `\n` newline from terminal input.
- Returning the challenge as a hexadecimal SHA-256 digest (64 hex chars) instead of Base64URL.
- Using Base64URL of the verifier as the S256 challenge without hashing.

These mistakes typically cause the code exchange to return `invalid_grant` even when the initial authorization redirect succeeded.

## 7. Authorization request sending challenge and method

The client creates the verifier/challenge, securely stores the verifier in a transaction, and initiates login.

Example authorization request (split across lines for readability; in actual transmission it must be properly URL-encoded on a valid request target):

```http
GET /oauth2/authorize?
  response_type=code&
  client_id=orders-web&
  redirect_uri=https%3A%2F%2Fapp.example.test%2Flogin%2Fcallback&
  scope=openid%20orders.read&
  state=RANDOM_TRANSACTION_STATE&
  code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM&
  code_challenge_method=S256
HTTP/1.1
Host: id.example.test
```

Here `state` must be randomly generated for the transaction, while the challenge uses the test vector **strictly for illustration**.

**The `code_verifier` field must not appear in the authorization request**. If it does, an attacker can directly grab the verifier when URLs or logs leak, defeating PKCE's design protection.

### `response_type` and `code_challenge_method` differ

| Parameter | Receiver | Meaning |
|---|---|---|
| `response_type=code` | Authorization endpoint | AS returns an authorization **code** via redirect. |
| `code_challenge_method=S256` | Authorization endpoint | AS uses S256 to verify the verifier during the code exchange step. |
| `grant_type=authorization_code` | Token endpoint | Client is exchanging an authorization code for tokens. |

The PKCE method does not dictate whether the AS issues a **JWT or opaque access token**, whether a **refresh token** is issued, or which scopes the access token carries. Those are separate AS and token-profile decisions.

## 8. Full S256 flow: from challenge to token

```mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant C as OAuth/OIDC Client
    participant B as Browser / External User-Agent
    participant AS as Authorization Server
    participant RS as Orders Resource Server
    C->>C: CSPRNG generates verifier + S256 challenge + state
    C->>B: Redirect authorization request
    B->>AS: response_type=code, challenge, method=S256, state
    AS->>AS: Validate client, redirect, scope; store challenge/method
    AS->>U: Authentication / consent if needed
    AS-->>B: Redirect callback with code + state (+ iss if applicable)
    B->>C: Deliver code to callback
    C->>C: Validate state, issuer, and transaction
    C->>AS: POST token: code, verifier, grant_type=authorization_code
    AS->>AS: Compute BASE64URL(SHA256(ASCII(verifier)))
    AS->>AS: Match stored challenge and verify code binding
    AS-->>C: Access token; ID/refresh token if issued
    C->>RS: Authorization: Bearer access token
    RS->>RS: JWT/opaque validation, aud, scope, resource permissions
    RS-->>C: API response
```

Do not confuse two distinct moments:

- **When issuing the authorization code:** the AS stores the method and challenge bound to the code/authorization transaction.
- **When exchanging the code:** the AS receives the verifier and uses the **stored method** to compute the challenge and compare.

The client cannot change the method from S256 to plain at the token endpoint. The token endpoint does not accept `code_challenge_method` as a proposal to pick a new algorithm; it must use the **method bound to the code stored by the AS**.

## 9. Token exchange and AS-side validation rules

The client sends an HTTP POST to the **token endpoint of the chosen issuer**:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTH_PLACEHOLDER

grant_type=authorization_code&
code=AUTHORIZATION_CODE_PLACEHOLDER&
redirect_uri=https%3A%2F%2Fapp.example.test%2Flogin%2Fcallback&
code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

The payload has line breaks for readability; real requests must be properly form-url-encoded. The Basic header here illustrates a **confidential client**; public SPAs/mobile apps must not embed a fixed client secret and call themselves confidential clients. The AS may require `client_id` for public clients per contract.

### Authorization server checklist

1. Verify **issuer/token endpoint**, client ID, and client authentication per registration.
2. Locate the authorization code and ensure it was issued to the **right client**.
3. Confirm the code is **unused**, **unexpired**, and matches the redirect URI/transaction.
4. Retrieve the **`code_challenge` and `code_challenge_method` stored when issuing the code**.
5. Validate verifier syntax and length; reject if verifier is missing when PKCE is required.
6. If method is `S256`: recompute S256 from verifier; if `plain` is explicitly allowed by policy: compare verifier directly to challenge.
7. Compare exact match using a timing-leak-resistant comparison where appropriate.
8. **Consume the code once atomically**, preventing two nodes from issuing tokens from a single code.
9. Issue access tokens strictly per **granted scope/resource/grant**, never escalating privileges from the token request.
10. Write audit logs with transaction references and error codes; **never log raw codes, verifiers, or tokens**.

### Conceptually sound AS pseudocode

```text
exchangeAuthorizationCode(code, verifier, client, redirectUri):
    transaction = findCodeTransaction(code)
    if transaction missing/expired/used:
        reject invalid_grant

    check client binding, redirect URI, issuer and grant status

    if transaction.PKCE_required:
        require verifier matches PKCE syntax
        if transaction.method == "S256":
            expected = BASE64URL(SHA256(ASCII(verifier)))
        else if transaction.method == "plain" AND policy explicitly allows:
            expected = verifier
        else:
            reject invalid_grant

        require constant-time comparison(expected, transaction.challenge)
    else:
        follow explicit non-PKCE compatibility policy, never downgrade silently

    atomically consume the code, then issue permitted tokens
```

This is a conceptual algorithm, not complete production AS code. Real implementations must handle transactions, concurrency, timeouts, crashes between consumption and token issuance, replay detection, logging, and legacy compatibility policies.

## 10. Java sample for generating `code_verifier` and `S256` challenge

Java provides `SecureRandom`, `MessageDigest`, and a Base64URL encoder. Compilable example on modern Java:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceSupport {

    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder BASE64_URL =
            Base64.getUrlEncoder().withoutPadding();

    private PkceSupport() { }

    public static String generateVerifier() {
        byte[] random = new byte[32];  // 256 bits
        RANDOM.nextBytes(random);
        return BASE64_URL.encodeToString(random); // 43 chars
    }

    public static String s256Challenge(String verifier) {
        try {
            byte[] bytes = verifier.getBytes(StandardCharsets.US_ASCII);
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(bytes);
            return BASE64_URL.encodeToString(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    public static void main(String[] args) {
        String knownVerifier =
                "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk";
        String expected =
                "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM";

        if (!expected.equals(s256Challenge(knownVerifier))) {
            throw new IllegalStateException("PKCE vector mismatch");
        }

        String freshVerifier = generateVerifier();
        String freshChallenge = s256Challenge(freshVerifier);

        // In production, store verifier in the authorization transaction.
        // Put only freshChallenge into the authorization endpoint URL.
        System.out.println("S256 challenge length=" + freshChallenge.length());
    }
}
```

This sample does not validate external verifier syntax; if a method accepts an untrusted verifier, validate per RFC before hashing. `US_ASCII` is only safe when input falls within the RFC 7636 character set; do not silently substitute out-of-range Unicode characters. Never output `freshVerifier` to logs or send it to a resource server.

### Validating verifier syntax in Java

```java
private static final java.util.regex.Pattern VERIFIER =
    java.util.regex.Pattern.compile("^[A-Za-z0-9._~-]{43,128}$");

public static boolean isValidVerifier(String value) {
    return value != null && VERIFIER.matcher(value).matches();
}
```

The regex only confirms **length and charset**, not high entropy. A repeated string of 43 `A`s passes the regex yet **must never be generated by a client**.

## 11. JavaScript/browser: use Web Crypto, not `Math.random()`

The browser can generate a verifier and compute an S256 challenge via the Web Crypto API in a secure context.

```javascript
const base64Url = (bytes) => {
  let binary = "";
  for (const value of bytes) {
    binary += String.fromCharCode(value);
  }
  return btoa(binary)
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replace(/=+$/, "");
};

function createVerifier() {
  const random = new Uint8Array(32);
  crypto.getRandomValues(random);
  return base64Url(random);
}

async function createS256Challenge(verifier) {
  const bytes = new TextEncoder().encode(verifier);
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  return base64Url(new Uint8Array(hash));
}

async function beginAuthorization() {
  const verifier = createVerifier();
  const challenge = await createS256Challenge(verifier);
  // Store verifier in transaction state per app model.
  // Send only challenge + method=S256 to authorization endpoint.
  return { verifier, challenge, challengeMethod: "S256" };
}
```

`TextEncoder` produces UTF-8 bytes, yet for **RFC 7636 verifiers containing only ASCII**, UTF-8 and ASCII yield identical byte sequences; do not apply this function to invalid Unicode strings. This is an illustrative snippet; real apps still need **`state`, per-transaction storage, issuer binding, redirect URI handling, code exchange, and cleanup**.

An SPA cannot turn a client secret into an actual secret by embedding it in JavaScript. **PKCE does not make a browser a confidential client**. Where feasible, consider a BFF architecture to keep tokens server-side.

## 12. AS-side safe S256 verification in Java

A standalone verifier component (PKCE validation logic) can be written as follows:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;
import java.util.regex.Pattern;

public final class PkceVerifier {

    private static final Pattern SYNTAX =
            Pattern.compile("^[A-Za-z0-9._~-]{43,128}$");

    public static boolean matches(
            String verifier,
            String storedChallenge,
            String storedMethod) {

        if (verifier == null || !SYNTAX.matcher(verifier).matches()) {
            return false;
        }
        if (storedChallenge == null) {
            return false;
        }

        String computed;
        if ("S256".equals(storedMethod)) {
            try {
                byte[] digest = MessageDigest.getInstance("SHA-256")
                        .digest(verifier.getBytes(StandardCharsets.US_ASCII));
                computed = Base64.getUrlEncoder()
                        .withoutPadding()
                        .encodeToString(digest);
            } catch (NoSuchAlgorithmException ex) {
                throw new IllegalStateException(ex);
            }
        } else {
            // S256-only policy: reject plain, null, or unknown methods.
            return false;
        }

        byte[] actual = computed.getBytes(StandardCharsets.US_ASCII);
        byte[] expected =
                storedChallenge.getBytes(StandardCharsets.US_ASCII);
        return MessageDigest.isEqual(actual, expected);
    }
}
```

**This is only the challenge comparison function** inside an **S256-only** system. A real authorization server must also store challenge/method bound to the code, validate client, redirect URI, grant, expiration, single-use status, and handle races/transactions. Never let the client submit arbitrary `storedMethod` or `storedChallenge` values during token exchange.

A dangerous bug is **failing to find a challenge in the code record and returning true** for "legacy client compatibility". If the system mandates PKCE, a missing challenge must fail the token exchange. Never accept a challenge supplied by the client **after** the code has already been issued.

## 13. Preventing downgrade from S256 to plain or no PKCE

*Downgrade* means weakening PKCE while parties believe S256 is still in use.

### Typical cases

| Scenario | Why is it dangerous? | Right response under S256-only policy |
|---|---|---|
| Client omits `code_challenge_method` while sending challenge. | Per RFC, default method becomes `plain`. | Reject authorization request. |
| Client sends `code_challenge_method=plain`. | Challenge equals verifier, easily exposed in authorization URL. | Reject. |
| Client sends `S256` yet proxy/library strips challenge. | Code might be issued unbound. | Reject, never skip PKCE. |
| AS "falls back" to plain comparison after an S256 mismatch. | Attacker can force the weaker check. | Reject with `invalid_grant`. |
| Token request sends method=plain trying to overwrite stored S256 record. | Client manipulates algorithm after code issuance. | Ignore/reject out-of-contract parameter; use stored method. |
| Wrong verifier, yet AS issues token because client authenticated with secret. | PKCE is bypassed despite commitment on authorization code. | Reject; client authentication does not replace PKCE. |
| AS accepts loose variants like `s256`, `S-256`, `S512`. | Unregistered algorithm/behavior confusion. | Accept only exact supported method names. |
| Client uses a static verifier on every login. | An attacker learning one verifier can exploit future transactions. | Generate a fresh CSPRNG verifier per transaction. |

In legacy environments still requiring `plain`, isolate the **policy strictly to specific clients/profiles**, set a deprecation timeline, and monitor usage; never silently downgrade the entire system. Even when permitting `plain` syntactically, the AS must still verify the verifier and bind the code to the right client/redirect.

**Subtle point:** the `code_challenge_method` parameter is sent by the client and need not be secret, yet the **AS must lock the chosen method onto the authorization transaction**. If the method can be altered during code exchange, the protection model loses its meaning.

## 14. Role of PKCE alongside `state`, `nonce`, and issuer

PKCE addresses an important part of code interception, yet does not replace other defenses.

| Mechanism | What target does it protect? | Replaces PKCE? |
|---|---|---|
| **`state`** | Binds authorization response to transaction/client session; mitigates CSRF/response injection. | No. |
| **`nonce` in OIDC** | Binds ID token to login request, when used per profile. | No. |
| **PKCE S256** | Binds authorization code to the party holding the verifier. | Dedicated mechanism for code exchange. |
| **Issuer binding/RFC 9207** | Prevents authorization server confusion, especially multi-AS. | No. |
| **Exact redirect URI** | Prevents codes from going to unregistered callbacks or being misrouted. | No. |
| **Client authentication** | Proves confidential client identity at token endpoint. | Complementary, does not replace PKCE. |
| **Access token audience/scope** | Restricts target resource server and permitted actions. | No. |
| **DPoP or mTLS** | Binds tokens to the holder of the appropriate key to reduce replay. | No; applies at another token layer. |

Suppose a client receives a callback with a wrong `state` even though the code matches the verifier. **Do not proceed with the token exchange** because the transaction/session may be confused or injected by an attacker. Conversely, a valid `state` with a wrong verifier must still fail at the token endpoint.

### Does PKCE completely stop login CSRF?

Avoid claiming that. PKCE can assist transaction binding, yet clients must still enforce proper **CSRF/transaction binding** and issuer validation. Browsers can have multiple tabs and multiple authorization transactions; store verifiers by **transaction identity**, never in a single global verifier overwritten when another tab starts logging in.

## 15. PKCE in BFF, SPA, and mobile

| Environment | Where verifier is generated/stored | How code is exchanged | Key protections needed |
|---|---|---|---|
| **Web backend/BFF** | Backend generates and temporarily stores in authorization request repository/server session. | Backend calls AS token endpoint. | Session/CSRF, secure cookies, multi-tab isolation, code binding, client authentication. |
| **SPA public client** | Browser runtime and transaction storage per architecture. | Browser calls token endpoint when permitted by AS. | XSS, state/issuer binding, PKCE S256, token storage, CORS. |
| **Mobile native public client** | App creates verifier with OS CSPRNG, stores in transaction. | App calls token endpoint over TLS. | External user-agent, app links/redirects, lifecycle, and Keychain/Keystore for refresh tokens. |
| **Desktop native** | App creates verifier and stores per flow. | Native token request. | System browser, loopback/private-use URI per RFC 8252, PKCE. |

### BFF

With a BFF, the browser usually **never needs to see the verifier or OAuth tokens**; the backend retains authorization transaction secrets and exchanges the code server-side. After login, the browser holds a protected session cookie rather than an OAuth refresh token in JavaScript.

**Do not treat an `HttpOnly` cookie as a substitute for CSRF defense.** A BFF still needs session validation, appropriate `Secure`/`SameSite` cookies, session fixation protection, and API authorization.

### SPA

An SPA cannot keep a static client secret like a confidential backend. JavaScript can use Web Crypto to implement S256; there is no common reason to downgrade to `plain`. When receiving refresh tokens, rotation or sender constraints for public clients are required per policy and RFC 9700; consider a BFF for sensitive data.

### Mobile

Per RFC 8252, native apps should use an **external user-agent** (system browser/secure tabs), never an embedded webview controlling the login screen. Apps must defend against code interception via redirects/deep links using PKCE and valid redirect policies. **PKCE does not stop a compromised runtime from reading the verifier**, so device, app links, storage, and session protections remain necessary.

## 16. Spring Security OAuth2 Client: configuring PKCE S256

Spring Security supports PKCE in OAuth2 Client flows. Example registering a **confidential web client** with a trusted issuer:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          orders-login:
            provider: orders-idp
            client-id: "ORDERS_CLIENT_ID_PLACEHOLDER"
            client-secret: "ORDERS_CLIENT_SECRET_FROM_SECRET_MANAGER"
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: openid,profile,orders.read
        provider:
          orders-idp:
            issuer-uri: "https://id.example.test"
```

**`PLACEHOLDER` and `FROM_SECRET_MANAGER` strings are not real secrets.** Confidential clients must load secrets from secure configuration management. Public SPAs/mobile apps must never embed the same client secret in their bundle/app package.

In Spring Security 6.x, you can customize the authorization request resolver to add PKCE:

```java
@Configuration
public class OAuthLoginSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(
            HttpSecurity http,
            ClientRegistrationRepository registrations) throws Exception {

        DefaultOAuth2AuthorizationRequestResolver resolver =
                new DefaultOAuth2AuthorizationRequestResolver(
                    registrations, "/oauth2/authorization");

        resolver.setAuthorizationRequestCustomizer(
                OAuth2AuthorizationRequestCustomizers.withPkce());

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/health").permitAll()
                .anyRequest().authenticated());

        http.oauth2Login(login -> login.authorizationEndpoint(
                endpoint -> endpoint.authorizationRequestResolver(resolver)));

        return http.build();
    }
}
```

This is a configuration example for **Spring Security servlet OAuth2 Login**, omitting `import` statements and session/CSRF/authorized-client persistence setup. The framework may automatically add PKCE in certain cases and versions; explicit configuration should be **verified with integration tests** confirming the actual authorization request includes `code_challenge_method=S256`, the token request includes the verifier, and the AS validates properly. Do not assume declaring a resolver or merely setting `issuer-uri` covers the entire security policy.

If the AS or library supports `code_challenge_methods_supported` in metadata (RFC 8414), `S256` is typically advertised. **Discovery indicates capability**, not a guarantee that a given client sent PKCE or that the AS enforced PKCE on a specific request. Test the actual flow.

## 17. Code challenge methods and AS metadata

OAuth 2.0 Authorization Server Metadata (RFC 8414) defines the **`code_challenge_methods_supported`** field, for example:

```json
{
  "issuer": "https://id.example.test",
  "authorization_endpoint": "https://id.example.test/oauth2/authorize",
  "token_endpoint": "https://id.example.test/oauth2/token",
  "code_challenge_methods_supported": ["S256"]
}
```

Some ASs may additionally advertise `plain` for compatibility:

```json
{
  "code_challenge_methods_supported": ["S256", "plain"]
}
```

**Do not confuse AS capability with client choice:**

- AS supports S256 ⇒ client **should choose S256** and send the method parameter explicitly.
- AS supports plain ⇒ does not mean the client must use plain.
- Metadata lacks the PKCE field ⇒ consult AS docs/implementation rather than assuming "AS lacks support, disable PKCE".
- Metadata served by a different issuer ⇒ untrusted, even if the method list looks right.
- Method names must match the registry/contract; **never invent a custom method** and expect the AS to compute the same.

**Metadata is not where per-transaction verifiers/challenges are stored.** Those ephemeral values belong in the authorization request/code record of the AS and client themselves.

## 18. Once PKCE succeeds: tokens still require validation and authorization

After a successful token exchange, the AS may return:

```json
{
  "access_token": "ACCESS_TOKEN_PLACEHOLDER",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

With OIDC, the token response may include an **ID token**, and if policy allows, a **refresh token**. PKCE **does not dictate token format**: the access token can be JWT or opaque.

| Credential | Purpose | Relation to PKCE |
|---|---|---|
| **Authorization code** | Exchanged once at the token endpoint. | PKCE directly protects the code exchange. |
| **JWT access token** | Credential for resource servers, carrying claims and signature per profile. | RS still verifies signature, `iss`, `aud`, `exp`, scope, token type. |
| **Opaque access token** | Credential requiring RS to check trusted status/metadata. | Introspection/lookup still requires `active`, audience, scope, and policy. |
| **ID token (OIDC)** | RP verifies authentication and user identity. | Does not replace access token; client checks `aud`, issuer, signature, `nonce` when applicable. |
| **Refresh token** | Requests new access tokens at AS. | Not protected solely by initial PKCE; requires rotation/sender constraints, TTL/revocation. |

### Audience and scope limit blast radius if a token leaks

Suppose a token is issued with `aud=orders-api`, `scope=orders.read`. Payments API must reject it for **wrong audience**; Orders API must reject `orders.approve` actions for **missing scope**. However, if an attacker steals a still-valid Bearer access token, they **can still use it to read resources within the granted permissions**.

PKCE **does not prevent Bearer token replay after issuance**. Sender-constrained access tokens like DPoP (RFC 9449) or mTLS (RFC 8705), storage protection, short lifetimes, revocation, and object-level authorization form the subsequent layers.

## 19. Error codes and PKCE troubleshooting

| Step | Error | Handling |
|---|---|---|
| Authorization request | Missing `code_challenge` in a mandatory flow. | AS rejects request, does not issue an unbound code. |
| Authorization request | `plain` method under S256-only policy. | AS rejects, no fallback. |
| Authorization request | Unsupported method. | AS returns appropriate authorization error, e.g., `invalid_request` per context. |
| Authorization request | Invalid challenge syntax/length. | AS rejects early. |
| Token request | Missing or invalid verifier. | AS rejects, typically `invalid_grant` in code exchange flows. |
| Token request | S256(verifier) differs from stored challenge. | `invalid_grant`, no token issued. |
| Token request | Expired/already-used code. | `invalid_grant`, prevents replay. |
| Token request | Client/redirect URI mismatch. | Reject exchange per OAuth token endpoint errors. |
| Token request | Wrong AS/token endpoint selected. | Do not send code/verifier to another AS; enforce issuer binding. |
| Resource server API | Access token invalid signature/issuer/audience/expired. | Typically `401 invalid_token`. |
| Resource server API | Valid token lacking required scope. | Typically `403 insufficient_scope`. |

If the AS receives a token request with a mismatched verifier, **retrying the same code with a different verifier** is not normal handling. Check whether the client **grabbed the verifier from another tab/session**, mis-encoded Base64URL, transformed the string incorrectly, or got downgraded. Once a code is consumed/expired, the client must start a new authorization transaction.

Never write codes or verifiers to debug logs. Log the transaction ID, negotiated method, codes like `PKCE_VERIFIER_MISMATCH`, `MISSING_CHALLENGE`, or `UNSUPPORTED_METHOD`, and timestamp.

## 20. Dangerous or subtle implementation mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Generating verifier with `Math.random()` or timestamp. | Verifier can be guessed. | 32 bytes CSPRNG, Base64URL no padding. |
| Reusing one verifier across all logins. | One leak compromises multiple code transactions. | Fresh verifier per transaction. |
| Using `plain` due to not knowing how to compute SHA-256. | Authorization request exposes verifier directly. | Use S256 via standard crypto libraries. |
| Omitting `code_challenge_method`, assuming server defaults to S256. | RFC defaults to plain when challenge is present. | Send method=S256 explicitly; AS enforces by policy. |
| Falling back to plain on S256 mismatch. | Downgrade potentially allowing unauthorized code exchange. | Reject, never fall back. |
| Storing challenge without storing method bound to code. | Server may apply wrong validation logic. | Store challenge + method with code/client/redirect. |
| Letting token request overwrite initial challenge. | Attacker controls PKCE check after receiving code. | Use only values locked at the AS. |
| Using standard Base64 or adding padding. | Mismatch or syntax error per profile. | Base64URL without `=`. |
| Hashing UTF-16 bytes. | S256 diverges from RFC. | ASCII bytes of valid verifier. |
| Declaring `response_type=code` while token request lacks verifier. | Code left unprotected if AS permits it. | AS rejects when PKCE is required. |
| Storing one global verifier across tabs. | Tab B overwrites Tab A's transaction. | Key verifiers by transaction/state. |
| Checking PKCE only, skipping `state`/issuer validation. | Login injection or AS mix-up remains possible. | Independent complementary validation layers. |
| Writing raw code, verifier, or Authorization header to logs. | Anyone reading logs can steal credentials. | Redaction, least-privilege log access. |
| Treating PKCE as an access token sender constraint. | Leaked bearer tokens can still be replayed. | DPoP/mTLS and proper token security. |
| Blindly accepting any JWT after code flow if signature is valid. | Wrong audience/type/expiry or privilege escalation. | Full RS validation and authorization. |

## 21. Code challenge methods test matrix

Assume the AS enforces **S256-only** for client `orders-web`; the client uses issuer `https://id.example.test`, a registered redirect URI, and an access token for `orders-api`.

| ID | Scenario | Expectation |
|---|---|---|
| P01 | RFC 7636 vector verifier computed with S256. | Challenge equals `E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM`. |
| P02 | Verifier generated from 32 CSPRNG bytes. | 43-character verifier within RFC charset. |
| P03 | 42-character verifier. | Rejected, too short. |
| P04 | 129-character verifier. | Rejected, too long. |
| P05 | Verifier containing `=`, `+`, `/`, whitespace, or Unicode. | Rejected for invalid syntax. |
| P06 | Verifier of a single repeated character despite valid length. | Client generation test/entropy review catches flaw; regex alone is insufficient. |
| P07 | Authorization request with challenge and `method=S256`. | AS stores challenge/method bound to transaction. |
| P08 | Challenge present yet method missing under S256-only policy. | Rejected; never defaults to accepting plain. |
| P09 | `method=plain` under S256-only policy. | Rejected before issuing code. |
| P10 | `method=s256` or unknown method. | Rejected due to method name mismatch. |
| P11 | Method present without challenge. | Invalid request rejected. |
| P12 | Authorization Code flow requiring PKCE without challenge. | Rejected, no unbound code issued. |
| P13 | Token request with matching verifier. | PKCE passes if code/client/redirect remain valid. |
| P14 | Verifier off by one character. | `invalid_grant`, no token issued. |
| P15 | Valid verifier yet code belongs to another client. | Rejected due to client binding. |
| P16 | Valid verifier yet redirect URI mismatches transaction. | Exchange rejected. |
| P17 | Used code resubmitted with old verifier. | Replay rejected, no new token issued. |
| P18 | Two concurrent requests exchanging the same code. | Only one code consumption succeeds. |
| P19 | Expired code even with valid verifier. | Rejected. |
| P20 | Token request tries specifying `method=plain` to bypass stored S256. | No downgrade, rejected or out-of-contract param ignored. |
| P21 | S256 mismatch and client/server tries plain. | Security test fails; must reject. |
| P22 | Client uses one tab's verifier for another tab's code. | Rejected, proving transaction isolation. |
| P23 | Callback has mismatched `state` yet valid verifier. | Client rejects prior to token exchange. |
| P24 | Callback issuer differs from initial AS. | Mix-up rejected. |
| P25 | OIDC ID token has nonce differing from request. | OIDC client rejects. |
| P26 | AS metadata supports only `S256`. | Client chooses S256, no downgrade. |
| P27 | AS metadata advertises both S256/plain yet client policy is S256-only. | Client still uses S256. |
| P28 | JWT access token from valid code flow has `aud=payments-api` at Orders API. | Resource server rejects. |
| P29 | Invalid JWT signature, even though code challenge matched. | RS rejects; PKCE does not replace signature checks. |
| P30 | Opaque access token introspection `active=false`. | RS rejects. |
| P31 | Valid access token missing `orders.approve`. | Approve API rejects `403`. |
| P32 | Token has valid audience/scope yet order belongs to another tenant. | RS rejects per object-level policy. |
| P33 | Bearer access token stolen after PKCE. | Can be replayed while valid; test additional defense layers. |
| P34 | Refresh token reused after rotation. | AS detects/rejects per family policy. |
| P35 | Callback/token request writes raw code or verifier to logs. | Redaction/security tests detect violation. |
| P36 | Web backend/Spring fails to actually send PKCE despite expectation. | Integration test fails; configure resolver/enforcement. |

### Distinguishing test layers

- **Unit tests:** RFC test vector, syntax, ASCII/Base64URL encoding, CSPRNG verifier generation, challenge function.
- **Authorization-server integration tests:** send real requests, verify method stored with code, verifier comparison, one-time/client/redirect binding, downgrade resistance.
- **Browser/mobile end-to-end tests:** multi-tab verifier isolation, state/callback/issuer, external user-agent, and failure handling.
- **Resource-server tests:** access JWT signature/issuer/audience/scope/expiry, opaque introspection, tenant/object authorization, and revocation.
- **Logging/security tests:** no raw code/verifier/token in URL logs, traces, analytics, or error reports.

Mocking a principal or using Spring Security Test `jwt()` does not prove the authorization server enforces PKCE properly. For end-to-end verification, use a test-environment AS/JWKS, fresh verifiers/challenges, and actual protocol code exchanges.

## 22. Study scenarios

### Scenario A — missing method, client assumes S256

A client generates an S256 challenge and sends `code_challenge` without `code_challenge_method`. The AS implements the RFC 7636 default of `plain`.

**Question:** When the client sends the original verifier at the token endpoint, why does the exchange fail?

> Because the AS validates under `plain`: comparing the verifier directly against the challenge. Yet the challenge the client sent is the Base64URL-encoded SHA-256 digest, so the two strings mismatch. Fix by sending **`code_challenge_method=S256`**, not by disabling PKCE.

### Scenario B — code leaked while verifier remains secret

An attacker grabs the code from a redirect URL. The authorization transaction used `S256`, and the client kept the verifier properly.

**Question:** Can the attacker exchange the code for an access token?

> No, provided the AS enforces PKCE properly, the code remains bound to the client/redirect, and the attacker lacks the verifier. URL logs, TTL, and one-time codes must still be addressed; if the attacker compromises the client runtime, other verifier exposure paths may exist.

### Scenario C — plain when authorization URL is logged

An app uses `code_challenge_method=plain`. A proxy logs the full authorization request, and an attacker has read access to logs.

**Question:** Does PKCE still protect if the code is also intercepted?

> Very weakly in this model: the challenge is the verifier itself, so anyone reading the URL learns the verifier. Use S256, redaction, and client/redirect checks; never rely on a single defense layer.

### Scenario D — BFF has a client secret, so no PKCE needed?

A web backend uses confidential client authentication with private-key JWT or a client secret. The team wants to skip PKCE because they already have client authentication.

**Question:** Does this align with modern practice?

> Do not skip PKCE merely because client authentication exists. They protect different properties; PKCE binds the code to the transaction and adds defense against interception/injection. Enforce S256 per AS/client policy.

### Scenario E — one verifier across multiple tabs

Tab 1 starts login, generating verifier V1; tab 2 starts login, overwriting a global variable with V2. Tab 1's callback arrives first and uses V2 to exchange the code.

**Question:** What happens and how do you fix it?

> The AS must reject because S256(V2) mismatches tab 1's code challenge. The client must store verifiers **per transaction**, bound to `state`/session; never use a single global variable across concurrent flows.

### Scenario F — PKCE passes yet API gets wrong audience

An authorization code is exchanged for an access token via PKCE successfully. The token has `aud=payments-api` yet is sent to `orders-api`.

**Question:** Should Orders API allow it because PKCE passed?

> No. PKCE proves the code exchange matched the transaction, not authorization for another resource server. Orders API must reject the wrong audience and still check scope/tenant when the token is valid.

### Self-assessment questions

1. At which steps are `code_verifier`, `code_challenge`, and `code_challenge_method` created, stored, and sent?
2. What is the exact formula for S256? Why must Base64 padding never be added?
3. What is the most critical security condition differentiating `plain` from S256?
4. When `code_challenge_method` is omitted while a challenge is present, what method does RFC 7636 default to?
5. Why must an S256-only AS reject `plain` and refuse to fall back on an S256 mismatch?
6. What length, character set, and entropy requirements apply to a valid verifier?
7. Why must verifiers never be generated from timestamps or shared across tabs?
8. Why must the server store the challenge **and method** bound to the authorization code?
9. Does PKCE replace `state`, `nonce`, issuer validation, or redirect URI binding?
10. Does PKCE inherently prevent refresh token or Bearer access token theft?
11. What else must a resource server check on a JWT access token after PKCE?
12. Why doesn't `code_challenge_methods_supported` in metadata prove a client actually uses S256?

## 23. Key takeaways

- **Code challenge methods in RFC 7636 are `S256` and `plain`**. **S256 is the default secure choice** for modern deployments.
- **S256 = BASE64URL(SHA256(ASCII(code_verifier)))**; the Base64URL string has no padding. `plain` simply copies the verifier as the challenge and can expose the verifier on the front channel.
- **The verifier needs 43–128 unreserved characters generated via CSPRNG**, typically 32 random bytes → 43-char Base64URL. Generate fresh per authorization transaction.
- **The authorization endpoint receives challenge + method**, while the **token endpoint receives the verifier**. The AS uses the method/challenge **stored with the code**, never letting the client reselect after code issuance.
- **No fallback/downgrade**: a missing method is interpreted by RFC 7636 as plain, yet an AS under an S256-only policy must reject it; wrong verifiers/used codes must be rejected.
- **PKCE does not replace state, nonce, issuer, redirect, or client authentication**. Codes must expire quickly, bind to the right client/grant, and be single-use.
- **BFFs, SPAs, and mobile apps** can all use S256 with suitable transaction storage; public clients cannot keep fixed client secrets like backends.
- **PKCE only protects the code exchange**, not JWT/opaque choices, scopes, audiences, or token revocation. Access/refresh/ID tokens must still be protected and verified for their intended purposes.
- **Verify with RFC test vectors, AS integration tests, and API authorization tests**, rather than relying solely on whether the login UI succeeds.

### Reference standards

- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): verifier syntax, S256/plain, test vector, authorization/token requests, and validation.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code grant and single-use code requirement.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): PKCE, interception/injection defense, issuer mix-up, and token protection.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): `code_challenge_methods_supported` and issuer discovery.
- [RFC 9207 — Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer binding to prevent mix-up.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): PKCE, external user-agent, and mobile redirect security.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) and [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token validation, audience, and scope.
- [RFC 7662 — Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): status checking and token revocation.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens, distinct from PKCE.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): OIDC code flow, ID tokens, `nonce`, and token validation.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html) and [OAuth 2.0 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): Spring Security OAuth2 Client and PKCE integration.
