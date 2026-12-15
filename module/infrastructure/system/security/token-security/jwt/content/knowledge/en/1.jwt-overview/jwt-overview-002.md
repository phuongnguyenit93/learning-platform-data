# Roles of Issuer, Holder, and Verifier

## 1. Why Must the Three Roles Be Distinguished?

In a system using **JSON Web Token (JWT)**, the same token string may pass through multiple components, yet each component has **different permissions, responsibilities, and trust levels**. For example, an identity service issues the token, a client application holds the token, and an orders API validates the token before processing a request. Without distinguishing these roles, systems easily make mistakes such as allowing the client application to self-assert permissions, only decoding the token while skipping verification, or accepting a token originally issued for another API.

The three roles to understand are:

1. **Issuer:** creates assertions (*claims*) and issues the JWT according to policy.
2. **Holder:** receives, stores, and presents the token to the place of use; usually a client application or another service calling an API.
3. **Verifier:** receives the JWT and evaluates the trustworthiness and validity of the token before using the claims for a specific purpose.

Roles are **functions within an interaction**, not necessarily three independent servers or three independent organizations. A single service can both verify an incoming token and issue a new token for another interaction. Conversely, one issuer can issue tokens for many holders and many verifiers.

Within the scope of **Security - JSON Web Token (JWT)**, this article analyzes the trust relationships among the three roles independently of programming languages, platforms, and frameworks.

## 2. The Big Picture

```mermaid
flowchart LR
    S["Information source / subject"] -->|"Provides evidence or data"| I["Issuer<br/>Issuing party"]
    I -->|"Issued JWT"| H["Holder<br/>Token-holding party"]
    H -->|"Presents JWT in request"| V["Verifier<br/>Verifying party"]
    I -.->|"Establishes trust, public keys / metadata"| V
    V -->|"Verification result and policy"| D{"Accept request?"}
    D -->|"Eligible"| A["Execute operation"]
    D -->|"Not eligible"| R["Reject"]
```

Two relationship paths must be separated:

- **Token transmission path:** issuer → holder → verifier. The holder can forward the JWT contents without having the right to modify signed claims.
- **Trust relationship:** issuer ↔ verifier, established through configuration of allowed issuers, algorithms, keys, intended recipients, token types, and claim acceptance rules. The fact that the verifier *receives* a JWT from the holder **does not mean** the verifier should trust the holder or that token.

A JWT typically contains `iss` (*issuer*), `sub` (*subject*), and `aud` (*audience*). These three claims are **not synonymous** with the three roles:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Issuer** | The entity that issues and makes the assertions | `https://identity.example.org` |
| **Holder** | The entity currently possessing and presenting the token | A mobile app calling an API |
| **Verifier** | The entity checking the token to decide whether to use the claims | The orders API |
| **Subject (`sub`)** | The subject that the claims relate to | `account-42` |
| **Audience (`aud`)** | The intended consumer of the token | `orders-api` |

The holder may represent the subject, but is not by default the subject. An intermediary service may hold a token on behalf of a user; a workload may hold a token issued for that workload itself. The audience identifies where the token is intended to be used, whereas the verifier is the specific component performing the check; in a distributed system there may be multiple verifier instances serving the same audience.

## 3. Issuer: What Is the Issuing Party Responsible for Asserting?

### 3.1. Origin of a Trusted JWT

The issuer is the party that decides **whether to issue a token**, **to whom** the token is issued, **for what purpose**, **for how long**, and **which claims it carries**. Depending on the system, the issuer may be an identity service, an authorization server, an inter-enterprise federation system, or an internal service delegated issuance responsibility.

Typical issuance flow:

1. Receive a token issuance request or signal from a trusted process.
2. Check issuance conditions: identity, credentials, access rights, or delegated evaluation results, depending on the protocol.
3. Select claims reflecting **exactly what the issuer has authority to assert**.
4. Bind the token to the issuer, intended recipient, purpose, and expiration.
5. Sign the JWT with an appropriate key, or use JWE if the use case requires encryption; signing and encryption may be combined.
6. Deliver the token to the holder over a protected channel.

Example claims section of a JWT for the orders API:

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

In this example, `iat`, `nbf`, and `exp` are **NumericDate values in seconds since the Unix epoch**; the intended validity is 15 minutes. `scope` is a claim used under a specific authorization contract, not a mandatory registered claim of the JWT standard.

The issuer is asserting that the token pertains to `account-42`, is aimed at `orders-api`, and has scope `orders:read` within a time window. The issuer **cannot unilaterally dictate** that every other API must accept or enforce those claims.

### 3.2. Key Responsibilities of the Issuer

| Responsibility | Why is it needed? |
| --- | --- |
| **Well-founded issuance** | Claims that are wrong at the source can still be validly signed; a signature does not itself validate the truthfulness of source data |
| **Restricting audience and scope** | Avoids issuing a token with overly broad permissions or one usable in unintended places |
| **Restricting lifetime** | Narrows the window during which a stolen token or changed permissions can still be used |
| **Protecting issuing keys** | If a signing key is leaked, an attacker can forge tokens that appear to be issued by the issuer |
| **Managing key lifecycle** | Verifiers must have a way to obtain valid keys, transition to new keys, and stop trusting revoked keys |
| **Minimizing sensitive data** | The payload of a signed JWS-formatted JWT can be read by the token holder |
| **Defining the claims contract** | Verifiers need to know the data type, meaning, and trust boundaries of each claim |

When the issuer uses **asymmetric signatures**, the issuer keeps the private key for signing, and verifiers receive the trusted public key for verification. With **symmetric MACs** such as HS256, both the signing party and the verifying party share the secret key; any verifier holding this key also has the ability to generate valid MACs. Therefore, the design must consider trust boundaries and key custody.

The issuer must not grant extra permissions simply because a client submits a `role` or `scope` value on its own. Values requested by the client must be validated against the authorization policy.

### 3.3. The Issuer Is Not Inherently the Direct Identity Verification Point

An issuer may rely on a prior authentication process, verification results from another identity source, or a trust relationship between services. In some architectures, one component verifies identity while another signs the token. What matters is that the issuer **is accountable for the validity of the issued assertions** under the trust contract, regardless of how many internal steps occur.

## 4. Holder: The Party Holding and Presenting the Token

### 4.1. What Does the Holder Do?

The holder is the party that **receives**, **stores**, **presents**, or in some cases **forwards** the token. The holder can be a browser application, a mobile app, an intermediary service, an automated job, or one service calling another service.

Example of an HTTP request carrying a token:

```http
GET /orders HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
```

This is a common way to transmit a bearer access token, **not a mandatory syntax of JWT**. A JWT can be transported via many protocol-appropriate mechanisms. Conversely, many bearer tokens are not JWTs.

The holder can **read** the header and payload of a compact JWS-formatted JWT because they are Base64url-encoded, but the holder **must not be treated as the source of truth** for the claims. If the payload is altered after the token is signed, the signature will no longer be valid. Nor is decoding and displaying data by the holder a security verification step.

### 4.2. Holder and Subject Can Differ

Consider three cases:

| Case | Holder | Subject referred to |
| --- | --- | --- |
| User application calling an API | Client application holding the token | User account `account-42` |
| Payment service calling reconciliation service using service identity | Payment service | May be the identity of the payment service itself |
| Intermediary service forwarding a received token | Intermediary service | May remain the original user or another identity depending on design |

One cannot look only at `sub` and conclude **who is holding the token at the time of the request**. If the system needs to bind a token to a specific presenter, there must be a sender-binding mechanism or additional flow. Claims alone do not prove possession of a key or device.

### 4.3. Protecting the Token Is the Holder's Responsibility

With a **bearer token**, the ability to use the token generally rests on **possessing the token**. Anyone who captures the token can attempt to replay it until the token is rejected. Therefore, the holder needs to:

- Transmit the token only over a secure channel such as HTTPS/TLS and to the intended endpoint.
- Choose a token storage location suited to the environment and threat model; restrict readability by malicious or untrusted code.
- Avoid placing tokens in URLs, logs, public error reports, analytics systems, or unprotected shared channels.
- Use the token within its granted scope and lifetime; delete or stop using the token when no longer needed.
- Not arbitrarily forward tokens to other services, especially when the audience differs or the delegation model does not permit it.

Some systems use **sender-constrained tokens**: the token is bound to a key or channel over which the presenter must prove control, such as mechanisms built on DPoP or mutual TLS in appropriate contexts. In that case, merely copying the token string may not suffice to use it; the verifier must also verify the binding proof. This is a property of an **additional protocol/protection mechanism**, not the default behavior of every JWT.

### 4.4. The Holder Does Not Decide Authorization on Its Own

A client application may use claims to adjust the UI, such as hiding an action button. However, that does not replace **API-side permission checks**. The holder can be tampered with, and client-side code is not the final control point for protected data.

## 5. Verifier: The Verifying Party Deciding Whether to Accept the JWT

### 5.1. Receiving a Token Does Not Mean Trusting the Token

The verifier is the party that receives a JWT for a specific purpose and evaluates whether the claims can be used. It may be an API, a gateway, a message inspection service, or a verification component in a larger system.

The verifier must distinguish:

- **Decoding/parsing:** reading and parsing the token parts.
- **Cryptographic protection verification:** for JWS, verifying the signature or MAC; for JWE, decrypting and checking integrity protection according to the algorithm used.
- **Token validation:** checking issuer, audience, token type, expiration, required claims, and protocol constraints.
- **Authorization decision:** evaluating whether the specific request is permitted under the current business state.

A token with a valid signature can still be rejected due to wrong audience, expiration, incorrect token type, insufficient permissions, or an untrusted issuer.

### 5.2. Validation Flow for a Signed JWT

In the case of a JWS-formatted JWT intended for an API, a reference flow is:

1. **Receive and parse with limits:** confirm that structure, format, size, and token type match the processing purpose.
2. **Determine trust policy:** accept only issuers and key sets configured or distributed via a trusted source. The `iss` field in the token is **an assertion to be verified**, not a directive permitting arbitrary key fetching from the Internet.
3. **Select and verify key/algorithm:** permit only predefined algorithms, select the appropriate key from the trusted key set, and verify the signature/MAC. `alg` and `kid` carried by the token must not alter security policy on their own.
4. **Check context:** the token was issued by the expected issuer (`iss`), targets the right recipient (`aud`), and has an appropriate type/purpose; verify all other token profile constraints.
5. **Check time:** `exp` has not expired, `nbf` is already in effect, along with reasonable bounds for `iat` and clock skew if required by the system.
6. **Check claims contract:** required claims must be present, of the right type, properly formatted, and meaningful according to business conventions.
7. **Apply usage policy:** check operation permissions, resource permissions, account status, sender constraints, or revocation status where applicable.

There is no single list of required fields for **every** JWT. Specific requirements depend on the protocol, token profile, and verifier policy. If a token lacks `aud` while the verifier requires an audience, the token must be rejected; the fact that a library can parse the token does not make it acceptable.

### 5.3. The Verifier Must Have a Trust Source Independent of the Holder

For example: an attacker crafts a JWT with header `alg: "RS256"` and payload `iss: "https://trusted.example.org"`. Merely having the token **self-declare** this does not make it a token issued by the trusted issuer. The verifier must verify it using the key associated with that issuer under the trust mechanism, while also checking all required constraints.

In particular, the verifier should not:

- Accept `alg: none` to authenticate protected access.
- Allow the token to specify an arbitrary key URL and immediately fetch and trust that key.
- Trust a valid signature while ignoring `iss`, `aud`, or token type.
- Allow one API to accept another API's token simply because both share the same issuer.
- Treat `roles`, `scope`, or `sub` as an absolute access pass without checking actual policy.

With JWE, successful decryption only indicates that the recipient can recover the protected content. The verifier must still check claims and origin as required by the design; **content confidentiality does not by itself prove who the issuer is**.

## 6. End-to-End Example: From Issuance to Permission Check

Suppose the following components exist:

- **Issuer:** `https://identity.example.org`, issuing signed JWTs for the orders API.
- **Holder:** a shopping application acting on behalf of the user.
- **Verifier:** `orders-api`, handling order read requests.
- **Subject:** account `account-42`.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant H as Holder: shopping app
    participant I as Issuer: identity service
    participant V as Verifier: orders-api
    U->>H: Request to view orders
    H->>I: Execute token request flow
    I->>I: Check grant conditions and build claims
    I-->>H: Validly signed JWT, aud=orders-api
    H->>V: Send GET /orders + JWT
    V->>V: Verify cryptographic protection, issuer, audience, expiration
    V->>V: Check scope and resource permissions
    alt Valid and authorized
        V-->>H: 200 + order data allowed to be viewed
    else Invalid or unauthorized
        V-->>H: Reject according to API rules
    end
```

Suppose the token carries the claims:

```json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "exp": 1893456900,
  "scope": "orders:read"
}
```

In a valid call, the verifier can use `sub` to associate the request with the account and `scope` as one input to permission evaluation. Even with `orders:read`, the verifier can still deny reading an order **outside the scope the user is permitted to access**. The token cannot unilaterally decide permissions on individual resources.

### What Happens When a Link Fails?

| Scenario | Involved parties | Appropriate handling |
| --- | --- | --- |
| Holder modifies `scope` to `orders:write` on a signed JWT | Holder/Verifier | Signature no longer matches; verifier rejects |
| Token intended for `orders-api` is sent to `payments-api` | Holder/Verifier | Payments API rejects because `aud` is wrong |
| Token has expired, though signature is still valid | Verifier | Reject because `exp` fails check |
| Issuer signs wrong permission claim from the start | Issuer | Signature cannot fix a business flaw; issuance flow and policy must be controlled |
| Bearer token is stolen | Holder/Verifier | Protect token storage; restrict lifetime and scope; use revocation or sender constraints when needed |
| Account is locked after token is issued | Issuer/Verifier | Verifier needs to check current status or have a revocation mechanism if immediate effect is required |

### Another Scenario: Service-to-Service Communication

In a service-to-service flow, the subject may be a **workload identity** rather than a user. For example, a reporting service holds a token issued to itself by the issuer to call `statistics-api`. The statistics API still verifies the issuer, audience, expiration, and corresponding access rights.

This shows that the three roles do not depend on whether a user logs in or not. One must clearly identify **which party is granted permissions**, **which party presents the token**, and **which party is responsible for checking**.

## 7. Easily Confused Trust Boundaries

### 7.1. Holder Is Not Issuer

Receiving a valid token **does not grant the holder authority to create new claims in the name of the issuer**. The holder may request re-issuance or token exchange through an authorized protocol, but a newly issued token must be created by an authorized party through a separate process.

If an intermediary service both holds an incoming token and issues an outgoing token, then in **two different interaction steps**, that service performs two different roles. Do not use an incoming token as the sole basis to arbitrarily issue broader permissions.

### 7.2. Subject Is Not the Issuer

`sub` describes the subject the token pertains to, whereas `iss` describes who makes the assertion. A user cannot become a trusted issuer simply by putting their own name in `iss` inside the payload. The verifier must determine whether the issuer is permitted to speak about a subject within that scope.

In multi-organization or multi-tenant systems, the same `sub` value may appear under different issuers. To avoid colliding identities, systems typically must evaluate **issuer together with subject** (and tenant context if the contract requires), rather than using `sub` in isolation.

### 7.3. A Valid Signature Does Not Equal an Access Decision

The signature protects **integrity and origin according to the key**. Access rights are the decision of the verifier or relevant policy component. For example, a user holding a report-reading scope may still be denied access to a confidential report because they do not belong to the authorized group.

### 7.4. Verifier Does Not Necessarily Contact Issuer on Every Request

If the verifier has trusted keys and rules, a signed JWT can be verified locally. However, requirements for immediate revocation, replay detection, session limits, or obtaining the latest permission state may demand a lookup service, revocation list, or other synchronization mechanism. Choosing local verification versus consulting a centralized source depends on operational and data-freshness requirements.

### 7.5. Multiple Verifiers Do Not Necessarily Share the Same Policy

The same issuer may issue tokens for many APIs, yet each verifier must specify:

- Which issuers and key sets are trusted?
- What type of token is it and for which audience?
- Which claims must be present and what do they mean?
- Which scopes and permissions map to which operations and resources?
- How are lifetime, revocation, and sender constraints handled?

One should not deploy under the assumption "same system means a token works everywhere."

## 8. Division of Responsibilities Across the Token Lifecycle

| Stage | Issuer | Holder | Verifier |
| --- | --- | --- | --- |
| **Before issuance** | Check conditions, determine permissions and intended recipient | Provide request/evidence per protocol | Define token acceptance policy |
| **When creating token** | Select claims, expiration, sign or encrypt appropriately | Receive token over a secure channel | Prepare trusted keys and metadata |
| **During use** | Maintain key source / related services | Protect and present token to the right place | Verify, validate claims, decide permissions |
| **Upon expiration** | May issue a new token under separate rules | Stop using expired token, refresh if permitted | Reject expired token |
| **When permissions change** | Update issuance policy, deploy revocation if applicable | Do not assume continued use of old permissions | Check status/revocation if required by the system |
| **When a key is compromised** | Stop trusting compromised key, rotate key, coordinate response | Re-acquire token if needed | Update trusted key set, reject untrusted tokens |

Parties must agree on an operating contract, especially when issuer and verifier belong to **different organizations**. Without clear agreement on keys, algorithms, audience, claims, and revocation, having standard JWT syntax alone is not enough to achieve secure interoperability.

## 9. Guiding Questions for Design Analysis

When encountering a diagram involving JWT, first ask the following questions:

1. **Who actually signs/issues the token?** Which component has authority and key control? Can the trusted issuer be identified independently?
2. **Who is holding the token?** A user app, an intermediary service, or a workload? Is the token bearer or sender-constrained?
3. **Who is the token about?** Does `sub` represent a user, a service, or another entity? Is the holder necessarily the subject?
4. **Who is allowed to use the token?** What are `aud` and the token type? Does each verifier check its own context properly?
5. **What does the recipient verify?** Does it verify signature/algorithm/key, issuer, time, required claims, and authorization requirements?
6. **What if the token is leaked or permissions change?** Are there replay-mitigation mechanisms, short lifetimes, revocation, or status checks?

### Thought Exercise

A token is validly signed by issuer A, containing `sub: "employee-7"`, `aud: "inventory-api"`, and `scope: "inventory:read"`. An intermediary service holds this token and sends it to `billing-api`.

**Analysis:** A is the issuer; the intermediary service is the holder in the current request; `billing-api` is the verifier; `employee-7` is the subject. Because the token's audience is `inventory-api`, `billing-api` must reject it even though the signature is valid. To use appropriate permissions for `billing-api`, the system needs an authorized token issuance or exchange process with the appropriate audience and claims; the payload cannot simply be modified.

## 10. Summary

Each role answers a different question:

- **Issuer:** "Who has the authority to make these assertions and by what mechanism are they protected?"
- **Holder:** "Who holds and presents the token, and how is the token protected in transit?"
- **Verifier:** "Why is the token trustworthy **in my context**, and is the specific request permitted?"

Secure JWT design requires **proper issuance**, **protecting the token while held**, and **context-appropriate verification**. If any one of the three links is missing, the signature or JSON format alone does not guarantee security.

## Reference Standards

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): definition of JWT and claims such as `iss`, `sub`, `aud`, and `exp`.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): integrity protection and signature/MAC verification.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): format for protecting content confidentiality.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verification practices, algorithm trust, and preventing cross-context token misuse.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how bearer tokens are used in the OAuth 2.0 protocol, not limited to JWT.
