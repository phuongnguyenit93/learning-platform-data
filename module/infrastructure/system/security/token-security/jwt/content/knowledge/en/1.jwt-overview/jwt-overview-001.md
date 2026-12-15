# What Is JWT and the Problem of Representing Information Between Parties

## 1. Context: When One Party Needs to Convey Trusted Information to Another

Imagine a system with an **identity service**, an **orders API**, and a **client application**. A user logs in with the identity service, and then the client application calls the orders API. The API needs to know:

- Which subject is the request associated with?
- Who made the assertions about that subject, and does the API trust that party?
- For which API and during what time window is the information allowed to be used?
- Was the information modified while passing through the client application or the network?

If only a plain JSON object like the following is sent, the API can read it but **has no basis to trust** its contents:

```json
{
  "userId": "account-42",
  "role": "admin"
}
```

Any party controlling the request could change `role` to `admin`. Conversely, if every API had to call back to the identity service to query every attribute on every request, the system would depend on the connectivity, latency, and availability of that service.

**JSON Web Token (JWT)** provides a way to **represent a set of claims** in JSON for transfer between parties, accompanied by an appropriate protection mechanism such as a digital signature or encryption. JWT is especially useful when the recipient needs to verify an assertion made by the issuer without querying the issuer on every use.

Key takeaway: **JWT is a token format that carries claims; it does not by itself define the login process, authorization policy, or token exchange protocol.**

## 2. What Is a JWT?

JWT is specified in [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519). A JWT carries a **JWT Claims Set** — a JSON object containing the information the issuer wants the recipient to consider. For example: the subject identifier, the issuer, the intended recipient, the expiration time, or the scope of granted permissions.

In practice, two common ways of protecting a JWT are:

| Representation | Mechanism | What the recipient can verify or obtain |
| --- | --- | --- |
| **JWT as JWS** (JSON Web Signature) | Cryptographically signs or authenticates the content | Integrity and origin according to a trusted key; **the payload remains readable** |
| **JWT as JWE** (JSON Web Encryption) | Encrypts the content | Confidentiality of the content against parties without decryption capability; plus integrity protection from the chosen encryption mechanism |

A JWT can be nested in a sign-then-encrypt form when both properties are required. The JWT standard also describes an unprotected form without a signature (`alg: none`), but **that form must not be accepted to make security decisions**.

In the examples below, "JWT" primarily refers to a **signed JWT in JWS Compact Serialization** — a form very commonly seen in HTTP APIs.

### The Three Parts of a Signed JWT

A compact JWS typically has the following structure:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Three segments separated by dots (`.`):

1. **Header**: metadata used to process the token, such as the algorithm `alg`, type `typ`, and key ID `kid`.
2. **Payload**: a set of claims describing the subject and usage context.
3. **Signature**: the result of signing or cryptographically authenticating the two preceding encoded segments according to the specified algorithm and configured policy.

`Base64url` is only a way to represent data in URL-safe characters; **it does not confidentially encrypt the content**. Anyone holding a JWS-formatted JWT can decode the first two segments to view the header and payload without a key.

The following example shows **illustrative JSON components**, not a token with a valid generated signature:

**Header**

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-key-01"
}
```

**Payload**

```json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900,
  "scope": "orders:read"
}
```

In this example, the issuer asserts that the token pertains to `account-42`, is intended for `orders-api`, has scope `orders:read`, and has an intended validity window of 15 minutes. The illustrative timestamps are **Unix timestamps in seconds**. `RS256` is only the algorithm declared in the example; the receiving side accepts only algorithms and keys configured as valid.

A **compact JWE** has **five parts**, not three like JWS: protected header, encrypted key, initialization vector, ciphertext, and authentication tag. Therefore, the rule "a JWT always has three parts" applies only to the common compact JWS form, not to every JWT.

## 3. What Problems Does JWT Solve?

### 3.1. Standardizing How to Describe a Subject or Event

Parties can agree on the names and meanings of claims such as `iss`, `sub`, `aud`, and `exp` without having to invent a custom format for each integration. The issuer can still add domain-specific claims according to the contract between the parties.

JWT solves **how assertions are represented and carried**; the specific meaning of business claims still needs to be agreed upon by both parties. For instance, `role: "manager"` does not carry a universal authorization meaning across all systems.

### 3.2. Detecting Tampering in Transit

With a properly configured JWS, the recipient verifies the signature using the key corresponding to a **trusted issuer**. If the payload is modified after signing, verification fails. Thanks to this, the client application can **forward** the token without being able to arbitrarily alter the claims.

However, **a valid signature does not guarantee that the content is true in reality**. It only indicates that the protected data matches the verification key. The recipient must still evaluate whether the issuer is trusted, whether the token is still valid, whether the token is intended for it, and whether the current policy permits the operation.

### 3.3. Enabling Local Verification in a Distributed System

For example, the identity service signs the JWT with a private key; the orders API configured with the valid public key can verify the signature locally at the API. In this case, the API does not necessarily have to call the identity service on every request.

That capability can reduce network queries and operational dependencies, but **does not inherently create a completely stateless system**. Early token revocation, immediate permission updates, key management, replay detection, or session limits may still require storing state or performing centralized lookups.

### 3.4. Binding an Assertion to the Right Usage Context

A JWT can contain the issuer (`iss`), intended recipient (`aud`), and expiration (`exp`). These help prevent a token valid in one place from being mistakenly used in another.

For example, a JWT with `aud: "orders-api"` must be rejected by the payments API if the payments API requires a different audience, even if the signature is still valid. **Signature validity is not sufficient for acceptance in a given context.**

## 4. Participating Parties and Typical Usage Flow

Three fundamental roles:

- **Issuer**: creates claims and issues the JWT; must have a trustworthy basis for making those assertions.
- **Holder / Client**: receives the token, stores it appropriately, and presents it to the recipient when needed. The token holder is not necessarily the subject described in `sub`.
- **Recipient / Verifier**: decides whether to trust the issuer; verifies the signature or decrypts according to configuration, evaluates claims, and applies its own policy.

```mermaid
sequenceDiagram
    participant C as Client Application
    participant I as Issuing Service
    participant A as Orders API
    C->>I: Provide credentials / request token issuance
    I->>I: Check issuance conditions
    I-->>C: Signed JWT, aud = orders-api
    C->>A: HTTP request + JWT
    A->>A: Check key, signature, iss, aud, expiration
    A->>A: Evaluate permissions for the requested operation
    A-->>C: Data or access error
```

A common way to send an access token over HTTP is:

```http
GET /orders HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
```

This is only a **possible way of using it**: a JWT is not required to be transmitted in the `Authorization` header, and **not every bearer access token is a JWT**. Protocols for issuing, transmitting, and refreshing tokens (for example, OAuth 2.0 or OpenID Connect in their respective cases) are defined separately.

In the *bearer* model, any party possessing a valid token can generally use it within the granted scope. Therefore, in addition to validating the token, protecting the token from theft is a critical requirement.

## 5. Understanding the Exact Meaning of Claims

According to RFC 7519, there is a group of registered claim names (*registered claims*). **The standard does not require every JWT to contain all of these claims**; the recipient must explicitly specify which claims are required in the application context.

| Claim | Meaning | Points to note when using |
| --- | --- | --- |
| `iss` | Issuer: the issuing party | Match against a configured trusted issuer, not just read for display |
| `sub` | Subject: the subject being referred to | An identifier within the issuer's context; not by default an email or username |
| `aud` | Audience: the intended recipient | The recipient must verify it belongs to the allowed audience; may be a string or an array |
| `exp` | Expiration Time: expiration timestamp | Reject after expiration; handle clock skew within an allowed limit |
| `nbf` | Not Before: validity start timestamp | Reject before this time |
| `iat` | Issued At: issuance timestamp | Can be used to evaluate token age; does not replace `exp` |
| `jti` | JWT ID: token identifier | Supports token identification, replay prevention, or revocation if the system maintains appropriate data |

`exp`, `nbf`, and `iat` use the **NumericDate** type, typically seconds since the Unix epoch, not arbitrary date strings or milliseconds. Interpretation must follow the standard and the application contract.

In addition, there are **public claims** and **private claims**. For example:

- `scope: "orders:read"` is a convention that may appear in access tokens, but **it is not a core JWT registered claim**.
- `department`, `tenant_id`, and `roles` may be claims agreed upon privately; their format, meaning, and trust boundaries must be clearly defined.

One cannot conclude an account is allowed to delete orders simply because the JWT has a `role` claim. The API must still evaluate the claim against the specific policy, resource, and operation.

## 6. What Makes a JWT Acceptable?

A common mental error is: "Decoding shows valid JSON, so it can be trusted." **Decoding, signature verification, and authorization are three different tasks.**

For example, for an API to accept a **signed** JWT as an access token, the validation process typically includes:

1. **Token format and type**: parse with limits, verify the token is of the expected type; do not mistakenly accept an ID token or another JWT type for an API.
2. **Trusted issuer and keys**: use only the issuer/key set configured or retrieved via a trusted key distribution mechanism. The `kid` field only hints at selecting a key within that set, **it does not create trust on its own**.
3. **Algorithm and signature**: accept only algorithms allowed by the recipient's policy; verify the signature with the corresponding key. Do not blindly trust the `alg` declared by the token itself.
4. **Recipient context**: match `iss`, `aud`, and other constraints; a token intended for API A is not implicitly usable at API B.
5. **Time**: check `exp`, `nbf`, and constraints on `iat` if applicable; allow only a small, well-defined clock skew.
6. **Application rules**: check required claims, data types, permission scope, account/resource status, and revocation rules if applicable.

This is a principled description; details depend on the token profile and protocol of each system. Well-vetted JWT libraries can perform many technical checks, but **configuring the trust level and token usage policy remains the responsibility of the system**.

### Distinguishing Four Concepts

| Concept | Question answered | What role does JWT play? |
| --- | --- | --- |
| **Authentication** | Who is proving identity, and by what means? | Can carry authentication results asserted by the issuer; does not perform the login step itself |
| **Token validation** | Is the token trustworthy in this context? | Signature, issuer, audience, expiration, and constraints are verified |
| **Authorization** | Which operations is the subject allowed to perform? | Claims can serve as inputs to policy; does not make the entire decision on its own |
| **Encryption** | Who can read the content? | JWT as JWE can protect confidentiality; ordinary JWS does not |

## 7. End-to-End Example: Orders API and Payments API

An organization has a shared token issuing service and two APIs: `orders-api` and `payments-api`.

**Step 1 — Issuance.** After checking grant conditions, the issuer creates a signed JWT with `sub: "account-42"`, `aud: "orders-api"`, `scope: "orders:read"`, and a short expiration.

**Step 2 — Calling the Orders API.** The client application sends the JWT to `orders-api`. The API checks the issuer, signature, expiration, and audience, then allows only order-reading operations that match the policy and business data. The API can verify the JWT locally if it already has the trusted key.

**Step 3 — Attempting to use the same token at the Payments API.** `payments-api` rejects the token because `aud` is not intended for it. Having the token signed by the same issuer does **not** turn it into a pass usable across all APIs.

**Step 4 — Permissions change before the token expires.** If the account is locked or the read-orders permission is removed, the already-issued JWT may still pass signature and time checks. To reflect changes immediately, the system must have additional measures such as status checks, revocation lists, key rotation in appropriate cases, or short lifetime design.

This example shows that the primary value of JWT is **carrying verifiable assertions to the right recipient**; freshness of state and business policy are separate issues.

## 8. JWT vs. Session Identifier Tokens or Opaque Tokens

JWT is not the right solution for every system. An **opaque token** is merely a reference value that the recipient cannot interpret on its own; the system must look up the associated information (or use an introspection mechanism) when needed.

| Criterion | Signed JWT containing claims | Opaque token / reference session ID |
| --- | --- | --- |
| Information in token | Holder can usually read claims | The token itself does not reveal business content |
| Content validation | Can be verified locally if a trusted key is available | Typically requires querying a session store or lookup service |
| Changing permission data | Claims can become stale until expiration or additional checks | Current state can be fetched from storage |
| Early revocation | Requires additional strategy if immediate effect is desired | Reference can be invalidated at the lookup store |
| Transmission overhead | Tokens with many claims are usually longer | Reference identifiers are usually short |
| Operational dependencies | Requires key lifecycle and strict validation rules | Requires availability of the lookup store or verification service |

JWT is suitable when a **set of claims needs to be forwarded and verified among parties that have established a trust relationship**. An opaque token or server-side session may be more suitable when centralized control, immediate revocation, or limiting metadata exposure is needed. Both styles can also coexist within a single architecture.

## 9. Limitations and Risks to Understand from the Start

### Signed JWTs Do Not Hide Data

Do not put passwords, secrets, unnecessary personal data, or sensitive information into the payload just because the token is "signed". With a compact JWS, anyone who receives the token can decode the payload. Use JWE when content confidentiality between supporting parties is genuinely required, while still minimizing the amount of data in the token.

### A Signature Does Not Prevent a Token from Being Stolen and Reused

A bearer access token can be reused by anyone who obtains it until it is rejected by policy, expires, or is revoked. Protect transport with HTTPS/TLS, minimize scope and lifetime, protect token storage, and avoid logging raw tokens or placing them in URLs.

### Not Every Valid Token Fits the Intended Purpose

A JWT issued to identify a user (*ID token*) may have a valid structure and signature yet does not automatically become an access token for an API. The recipient must check **type, issuer, audience, and usage contract** to avoid confusion between token types.

### Self-Contained Tokens Do Not Mean Permissions Are Always Fresh

If a token with `roles` is issued at time T, changing permissions at T+1 does not automatically update already-issued tokens. Short lifetimes, current status checks, introspection, or revocation lists are options depending on business requirements and risk level.

### Key Management Is Part of the Trust Relationship

Parties need proper processes for provisioning, storing, rotating, and distrusting keys. When using asymmetric signatures, the issuer holds the **private key**; the verifier only needs the **public key** to verify. With symmetric MACs such as HS256, all parties that can verify must know the shared secret, so there is not the same separation boundary as with asymmetric signatures.

Trusted keys should not be inferred from arbitrary URLs or metadata inside the token; use only configured and controlled key sources. The `kid` parameter is a key selection identifier, not independent proof.

## 10. Mental Checklist When Designing JWT Exchange

Before choosing JWT as the way to represent information between parties, answer:

1. **Who issues?** Which issuer is permitted to assert what, and how does the recipient establish trust with the issuer?
2. **Who receives?** How does each API check `aud`, token type, and intended purpose?
3. **What is trusted?** Which claims are required, what does each claim mean, and is cross-checking against current state needed?
4. **Trusted for how long?** How long does the token live, and is there a revocation mechanism or handling for permission changes?
5. **Who can read or use it?** Use JWS or JWE, how is the bearer token protected, and is unnecessary data placed in the payload?
6. **Verified with what?** How are algorithm policy, key sources, key rotation, signature verification, and time handling defined?

**Conclusion:** JWT solves the problem of **packaging and exchanging assertions in a standard format between parties with a trust relationship**. With proper signing, the recipient can verify the integrity and origin of claims; with proper encryption, confidentiality can be protected. However, JWT does not by itself replace identity authentication, authorization, session management, or revocation mechanisms.

## Standards for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): concepts and registered claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures/MACs and compact serialization.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): encryption and compact serialization.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security practices, algorithm restrictions, and preventing token context confusion.
