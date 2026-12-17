# Secure Random Generation, Length, and Standards-Compliant Base64url Encoding

## Lesson Objectives

After this lesson, learners can generate `code_verifier`, `code_challenge`, `state`, and `nonce` using a secure source of randomness; choose appropriate lengths; explain Base64url encoding; compute a PKCE challenge using the `S256` method; and audit common mistakes that cause authorization flows to fail or weaken security.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, as well as defenses for web, mobile, and service applications. The content applies at the general protocol and security architecture level, independent of programming language or framework.

## Why Generation and Representation Matter

OAuth 2.0 and OIDC use several random values to link steps of a transaction and prevent attackers from forging or replaying responses:

- `code_verifier` is a temporary secret created and retained by the client during a PKCE transaction.
- `code_challenge` is a value computed from the verifier and sent to the authorization server before the user authenticates.
- `state` binds the authorization response to the request initiated by the client, helping prevent forgery and transaction mix-up.
- `nonce` binds the ID token to an OIDC authentication request, helping detect replayed tokens or tokens attached to the wrong transaction.

These values must be unpredictable. If they are generated from timestamps, counters, usernames, or an insecure random number generator, an attacker can guess or reconstruct them to interfere with the flow. If they are improperly encoded, the client and authorization server may compute different values, causing PKCE to fail or data to be mishandled.

## Use a Cryptographically Secure Pseudorandom Number Generator

Use a **Cryptographically Secure Pseudorandom Number Generator (CSPRNG)** provided by the operating system, platform, or runtime environment. A CSPRNG is designed to produce unpredictable output even when an attacker knows previous outputs.

Examples of suitable sources:

- Web: Web Crypto API, such as `crypto.getRandomValues()`.
- Mobile and desktop: secure random number generation APIs of the operating system or platform.
- Backend and services: the runtime's CSPRNG or a trusted cryptographic library backed by the operating system.

Do not use `Math.random()`, timestamps, sequence numbers, counters, user IDs, sequential session IDs, or predictable values to generate verifiers, `state`, or `nonce`. Standard UUIDs or general identifiers should also not substitute for a CSPRNG unless their entropy level and generator properties are explicitly verified.

A strong random value must satisfy three criteria:

1. Generated independently for each authentication/authorization transaction.
2. Sufficient entropy so brute-force guessing is infeasible in practice.
3. Stored and bound to the right transaction until verification completes, then deleted or marked as used.

## Required Length and Entropy

String length and entropy are different concepts. Length indicates how many characters are represented; entropy indicates how many bits of true randomness exist. A long string consisting only of a timestamp or repeated characters still has low entropy.

### `code_verifier` in PKCE

RFC 7636 specifies that `code_verifier` must be **43 to 128 characters** long, using URI unreserved characters: ASCII letters, digits, and the characters `-`, `.`, `_`, `~`.

A straightforward generation method is to produce **32 random bytes**, encode them with Base64url, and strip padding. Thirty-two bytes provide 256 bits of entropy; the unpadded Base64url representation is 43 characters long, sits within the PKCE bounds, and uses only valid characters.

```text
32 random bytes
      |
      v
Base64url, strip trailing '='
      |
      v
43-character code_verifier
```

Longer verifiers may be used as long as the result contains 43 to 128 valid characters and is generated from a secure source of randomness. There is no need to manually append characters for length if the verifier is already properly generated.

### `state` and `nonce`

OAuth 2.0 and OIDC do not mandate a universal fixed string length for `state` and `nonce`. Applications should choose values with sufficiently high entropy, independent for each transaction. A practical recommendation is to generate **at least 128 bits of randomness**; 32 bytes (256 bits) can be used for a consistent generation pattern and wide safety margin.

If 32 bytes are generated and encoded as unpadded Base64url, the `state` or `nonce` string is also 43 characters long. This is a common implementation choice, not a protocol mandate. What matters is unpredictability, per-transaction uniqueness, and proper storage/validation.

| Value | Purpose | Recommended practical length/entropy | Sent through the browser? |
|---|---|---|---|
| `code_verifier` | Proves the client exchanging the code is the party that initiated PKCE. | RFC 7636: 43–128 valid characters; 32 CSPRNG bytes Base64url-encoded to 43 chars is a suitable choice. | Not sent in the authorization request; sent only in the token request during code exchange. |
| `code_challenge` | Value derived from the verifier for the authorization server to bind to the authorization code. | With `S256`, SHA-256 produces 32 bytes; unpadded Base64url yields 43 characters. | Yes, sent in the authorization request. Does not need to be kept secret. |
| `state` | Binds the callback to the initiated transaction, preventing forgery/response mix-up. | No universal mandatory length; should have at least 128 bits of entropy. | Yes, in the authorization request and response. |
| `nonce` | Binds the ID token to the OIDC request, preventing replay in the wrong context. | No universal mandatory length; should have at least 128 bits of entropy. | Yes, in the authorization request; the corresponding value is verified in the ID token. |

## How Do Base64 and Base64url Differ?

Standard Base64 encodes binary data into text using an alphabet of letters, digits, `+`, `/`, and optional trailing `=` characters for padding. Base64url is a safer variant when placed inside URLs or URL components:

- Replace `+` with `-`.
- Replace `/` with `_`.
- Strip trailing `=` padding when producing unpadded Base64url.

Example character mapping:

| Base64 | Base64url |
|---|---|
| `+` | `-` |
| `/` | `_` |
| Trailing `=` | Removed in unpadded representation |

Base64url is a representation encoding, not secret encryption. Anyone holding a Base64url string can decode it back to the original data if they know the format. Therefore, do not rely on Base64url to protect secrets; unpredictability comes from the CSPRNG and proper data management.

In PKCE, Base64url is used to represent the verifier and the hash digest. For `S256`, `code_challenge` must be the Base64url encoding of the 32-byte SHA-256 digest without padding. Do not use standard Base64, keep `=` characters, alter casing, or substitute characters arbitrarily.

## Computing `code_challenge` with `S256`

With PKCE, the client generates `code_verifier` first. Next, the client computes:

```text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
```

Exact sequence:

1. Generate the verifier using a CSPRNG and ensure it has 43–128 valid characters.
2. Take the ASCII bytes of the `code_verifier` string itself. Because the verifier contains only valid ASCII characters, each character is represented by its corresponding ASCII byte.
3. Compute SHA-256 over those bytes, producing a 32-byte digest.
4. Encode the digest using Base64url and strip trailing `=` padding.
5. Send `code_challenge` along with `code_challenge_method=S256` in the authorization request.
6. Retain the exact verifier on the client to send to the token endpoint when exchanging the authorization code.

The authorization server stores or binds the challenge to the authorization code. When the client exchanges the code, the server recomputes the challenge from the received verifier and compares it with the stored challenge. If they do not match, the server rejects the exchange.

```mermaid
flowchart TD
    A[CSPRNG generates 32 bytes] --> B[Unpadded Base64url]
    B --> C[43-character code_verifier]
    C --> D[Convert verifier to ASCII bytes]
    D --> E[SHA-256]
    E --> F[Unpadded Base64url]
    F --> G[code_challenge]
    G --> H[Send challenge and S256 in authorization request]
    C --> I[Keep verifier in transaction]
    I --> J[Send verifier in token request]
    J --> K[Authorization server recomputes challenge]
    K --> L{Challenge matches?}
    L -- Yes --> M[Proceed with code exchange]
    L -- No --> N[Reject token request]
```

Do not send the verifier in the authorization request. If an attacker observes only the challenge and authorization code, they still cannot successfully exchange the code without the corresponding verifier.

## Implementation Example Using the Web Crypto API

The following JavaScript snippet illustrates generating random bytes, encoding unpadded Base64url, and computing PKCE `S256`. The Web Crypto API requires an appropriate secure context (typically HTTPS or localhost during development).

```javascript
function randomBytes(length = 32) {
  const bytes = new Uint8Array(length);
  crypto.getRandomValues(bytes);
  return bytes;
}

function base64url(bytes) {
  let binary = "";
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }

  return btoa(binary)
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

async function createPkcePair() {
  // 32 random bytes -> 43-character Base64url verifier.
  const verifier = base64url(randomBytes(32));

  // Verifier is ASCII-only; TextEncoder produces exact corresponding ASCII bytes.
  const verifierBytes = new TextEncoder().encode(verifier);
  const digest = await crypto.subtle.digest("SHA-256", verifierBytes);
  const challenge = base64url(new Uint8Array(digest));

  return {
    code_verifier: verifier,
    code_challenge: challenge,
    code_challenge_method: "S256"
  };
}

function createState() {
  return base64url(randomBytes(32));
}

function createNonce() {
  return base64url(randomBytes(32));
}
```

In this example, every call to `createState()` or `createNonce()` produces a fresh value from 32 random bytes. In a production application, `state`, `nonce`, and `verifier` must be bound to the exact sign-in transaction, stored appropriately for the client architecture, given a short expiration, and deleted once completed or canceled.

Never log verifiers or refresh/access tokens to the console or logs. Challenges, `state`, and `nonce` may appear in URLs or protocol messages, yet logging full callback URLs should still be avoided because URLs can contain authorization codes and transaction correlation values.

## Proper `state` Management

The client generates a random `state` before redirecting the user to the authorization server and stores the link between `state` and the pending transaction. When the callback returns, the client must verify that the received `state` matches an active transaction initiated by the client itself.

A typical handling sequence:

1. Generate `state` with a CSPRNG each time authorization starts.
2. Store `state` along with a client/backend-side session or transaction identifier.
3. Send `state` in the authorization request.
4. Upon receiving a success or error callback, extract `state` from the response and match it against the pending transaction.
5. Reject the response if `state` is missing, mismatched, expired, or already consumed.
6. Mark the transaction complete and delete `state` after processing.

`state` does not need to contain personal information or business data. If the app needs to preserve a post-login return path, store that path in client/server-side state and use `state` as a random lookup key. Do not embed arbitrary URLs into `state` and redirect without validation, as doing so can create an open redirect.

Because `state` usually travels through the browser, it is not a secret in the same sense as the verifier. Nevertheless, an unpredictable value bound to the right session prevents attackers from crafting or injecting an authorization response into another session. Never reuse a static `state` across logins.

## Proper `nonce` Management

In OIDC, a client can send `nonce` in the authorization request. The OpenID Provider places the corresponding value into the `nonce` claim of the ID token. The client must compare this claim against the `nonce` saved for the initial transaction before accepting the ID token.

Procedure:

1. Generate an independent random `nonce` for each OIDC authentication request.
2. Store `nonce` bound to the pending transaction and session.
3. Send `nonce` in the authorization request.
4. Receive the ID token and verify its signature, issuer, audience, expiration, and required claims.
5. Match the `nonce` claim in the ID token against the stored value.
6. Reject the ID token if `nonce` is missing when required by the transaction, or if the value does not match.
7. Delete `nonce` after the transaction ends.

`nonce` does not replace `state`. `state` is verified in the authorization response to bind the callback to the transaction; `nonce` is verified inside the ID token to bind the authentication token to the OIDC request. Using one random value for both roles weakens separation of concerns and can introduce implementation bugs.

## Storing and Binding Values to Transactions

Values must be stored in the right place for the right duration:

| Value | Where to keep it | When to delete? |
|---|---|---|
| `code_verifier` | Client-side transaction memory; for web backends, can be stored server-side per session. For public clients, use appropriate temporary storage protected from malicious code in the runtime. | After successful code exchange, transaction failure, or expiration. |
| `state` | Transaction state bound to the user agent/session or server-side transaction. | After callback verification or transaction expiration. |
| `nonce` | OIDC transaction state bound to the authentication request. | After ID token verification or transaction expiration. |
| `code_challenge` | Can be recomputed from the verifier or held in transaction data if needed; the authorization server stores it linked to the code. | After the transaction ends per policy. |

Each parallel login must have its own set of values. If a user opens two tabs and starts two transactions, one transaction must never overwrite the verifier, `state`, or `nonce` of the other. For multi-tab, multi-process, or multi-instance apps, maintain separate transaction keys and process callbacks under the matching key.

## Common Encoding and Representation Errors

| Mistake | Consequence | How to avoid |
|---|---|---|
| Using `Math.random()` or timestamps | Values are predictable. | Use a platform or OS CSPRNG. |
| Generating too short a verifier | Fails PKCE length bounds or reduces entropy. | Use 32 random bytes and unpadded Base64url to yield a 43-character verifier. |
| Using characters outside the allowed set | Authorization server rejects the request or client compatibility breaks. | Use unpadded Base64url or validate characters per RFC 7636. |
| Using standard Base64 | May produce `+`, `/`, `=`, incompatible with PKCE encoding. | Convert `+` to `-`, `/` to `_`, and strip trailing padding. |
| Keeping `=` padding in the challenge | Challenge does not conform to required Base64url encoding. | Strip all trailing `=` characters. |
| Hashing Base64url-decoded bytes of the verifier instead of ASCII bytes of the verifier | Challenge does not match the standard PKCE calculation. | Run SHA-256 over the ASCII bytes of the `code_verifier` itself. |
| Base64url-encoding before hashing, or hashing twice | Wrong order of operations. | Hash the verifier first, then Base64url-encode the digest. |
| Using `plain` instead of `S256` for new deployments | Lacks hashing layer protecting the challenge. | Use `code_challenge_method=S256`. |
| Reusing verifier/state/nonce across transactions | May cross-match responses or open replay opportunities. | Generate a fresh set of values per transaction and delete after use. |
| Checking only the ID token signature and skipping `nonce` | May accept a validly signed token belonging to a different transaction. | Verify `nonce` alongside mandatory OIDC claims. |

## Example Transaction with All Three Values

A web application starts an OIDC login. The backend generates a verifier, computes the challenge, and independently generates `state` and `nonce`. Illustrative values:

```text
code_verifier = <random string 43-128 valid characters>
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
state = <independent random value>
nonce = <independent random value>
```

The backend stores the verifier, `state`, and `nonce` in the pending transaction, then redirects the browser to the authorization endpoint with the challenge, `state`, and `nonce`. When the callback returns, the backend checks `state` first. If `state` is valid, the backend sends the authorization code and verifier to the token endpoint. After receiving the ID token, the backend verifies its signature, issuer, audience, expiration, and `nonce`. If all checks succeed, the backend establishes the application session and deletes the temporary transaction data.

If the callback returns a mismatched `state`, the backend rejects the response and does not exchange the code. If the token endpoint rejects due to a verifier mismatch, the backend cancels the transaction and initiates a new flow when needed. If the ID token has a `nonce` different from the stored value, the backend does not create a login session from that token.

## Pre-Production Checklist

- Are all values generated from the platform's CSPRNG?
- Does `code_verifier` have 43 to 128 valid PKCE characters?
- Is `code_challenge` computed from the ASCII bytes of the verifier using SHA-256?
- Is the challenge represented in unpadded Base64url and does the request specify `code_challenge_method=S256`?
- Do `state` and `nonce` have sufficiently high entropy and are they generated separately per transaction?
- Is `state` matched against the pending transaction on both success and error responses?
- Is `nonce` verified inside the validated ID token?
- Is the verifier sent only to the token endpoint and excluded from authorization URLs and logs?
- Are temporary values stored bound to the exact session/transaction and deleted upon completion?
- Can parallel transactions coexist independently without overwriting each other's state?

## Self-Check

1. Why is `Math.random()` unsuitable for generating `code_verifier`, `state`, or `nonce`?
2. What length and character set does RFC 7636 specify for `code_verifier`?
3. Why do 32 random bytes encoded in unpadded Base64url produce a 43-character verifier?
4. In which characters does Base64url differ from standard Base64, and how is padding handled?
5. Which input data must the PKCE `S256` formula hash, and in what order is the result encoded?
6. Which parts of the flow do `state` and `nonce` protect? Why are they not interchangeable?
7. What must a client do if `state` does not match or if `nonce` in the ID token differs from the value sent?

During implementation, generate every value from a CSPRNG, use unpadded Base64url for strings requiring URL-safe representation, adhere to PKCE verifier bounds, and bind `state`/`nonce`/verifier to each individual transaction. Accurate computation and proper storage/deletion lifecycle enable clients to both exchange authorization codes safely and verify OIDC responses in the right context.