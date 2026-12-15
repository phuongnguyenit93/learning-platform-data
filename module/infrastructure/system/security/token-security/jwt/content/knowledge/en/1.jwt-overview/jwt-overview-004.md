# JWT Is a Data Format, Not an Authentication Protocol

## 1. Why Distinguish a Token Format from an Authentication Protocol?

When seeing a system send a string with three dot-separated segments, many people immediately conclude: "The system uses JWT to log in." This conclusion is usually premature. That string may be a **JWT**, yet looking only at the format cannot tell you how the user logged in, who verified their identity, which flow issued the token, which APIs are allowed to use the token, or how the session will end.

Imagine a shopping application calling the orders API:

- The user may have logged in through an authentication flow.
- An authoritative service issues a token after evaluating conditions.
- The application receives the token and sends it to the API.
- The API validates the token and then decides whether to allow the operation.

In that flow, JWT may serve as the **token's data representation format**. The login process, token issuance, token transfer, verification, and session management are governed by other protocols, policies, and components.

Making this distinction helps avoid dangerous assumptions:

- Being able to parse a JWT does not mean the user has been authenticated.
- A valid JWT signature does not by itself prove that the initial login flow was secure.
- JWT does not define how a browser redirects for login, exchanges authorization codes, refreshes tokens, or logs out.
- Having JWT does not mean the system uses OAuth 2.0 or OpenID Connect.
- Not every access token is a JWT; an access token can also be an opaque string.

**JWT is a token format based on JSON and cryptographic protection mechanisms. JWT is not an authentication protocol, not a login flow, and not a complete identity management system.**

This article falls under the **Security - JSON Web Token (JWT)** domain from a general security perspective, independent of programming languages and frameworks.

## 2. What Is a Data Format?

A **data format** describes how information is organized and represented so that parties can create, transmit, read, and interpret data under the same rules. It answers questions such as:

- What components does the data have?
- How are data fields named and represented?
- How is data encoded into byte or character strings?
- Is there any mechanism to protect the integrity or confidentiality of the data?

Examples:

| Format | Primary purpose |
| --- | --- |
| JSON | Represent structured data in text form |
| XML | Represent structured data using elements and attributes |
| CSV | Represent tabular data in rows and columns |
| JWT | Represent a JSON claims set as a token that can be protected by JWS or JWE |

A single format can be used across many different protocols. JSON can appear in APIs, configurations, queue messages, or data files; JSON itself does not decide who sends first, who must authenticate, or which message is allowed next.

Similarly, JWT can appear in many contexts. JWT does not define:

- Who is permitted to issue tokens.
- How the holder obtains a token.
- Which endpoint the recipient must call to verify.
- Whether the user logs in with a password, security key, or another method.
- How the application must handle redirects, session state, and logout.
- How existing tokens are revoked when permissions change.

Those questions belong to **the system's protocols, token usage profiles, policies, and architecture**.

## 3. What Does JWT Actually Define?

JWT is specified in [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519). It defines how to represent a **JWT Claims Set** — a collection of assertions organized into a JSON object — and how to package that claims set inside a protected structure.

Example of a claims set:

```json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "iat": 1893456000,
  "exp": 1893456900,
  "scope": "orders:read"
}
```

Fields in the example:

- `iss`: asserted issuer.
- `sub`: subject referred to by the token.
- `aud`: intended recipient.
- `iat`: issuance time.
- `exp`: expiration time.
- `scope`: a claim by convention of a token profile or application; not a mandatory core JWT registered claim.

The `iat` and `exp` times in JWT use the **NumericDate** type, typically represented as seconds since the Unix epoch. JWT defines the general meaning of several registered claims, but does not require every JWT to contain all of them. The protocol or application contract determines which claims are required in a specific context.

### The Three Parts of a Compact JWS-Formatted JWT

A JWT protected by JWS in compact form typically has the structure:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

Example header:

```json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "key-2026-01"
}
```

The roles of the three parts:

1. **Protected Header:** describes cryptographic processing information such as the algorithm and required metadata.
2. **Payload:** contains the JWT Claims Set.
3. **Signature:** the signature or message authentication code (MAC) value generated according to JWS.

Base64url is a data representation method, **not confidential encryption**. Anyone holding a JWS-formatted JWT can usually read the header and payload. JWS protects integrity and origin by key; it does not hide claims on its own.

### JWT Can Use JWE

A JWT can also be protected with **JSON Web Encryption (JWE)** when content confidentiality is needed. Compact JWE typically has five parts:

```text
BASE64URL(protected-header).
BASE64URL(encrypted-key).
BASE64URL(initialization-vector).
BASE64URL(ciphertext).
BASE64URL(authentication-tag)
```

JWE protects content according to the selected encryption algorithm. If a system requires both origin verification and content confidentiality, a nested JWT structure per the standard can be used. Whether JWS or JWE, JWT still provides only **a way to represent and protect token data**; it does not define the entire user authentication process.

## 4. What Is a Protocol?

A **protocol** is a set of rules governing how parties interact and exchange messages to achieve a goal. A protocol typically defines:

- Which parties participate and their roles.
- Which party may send which message, under what conditions.
- Message ordering and state transitions.
- How parties are identified, authenticated, or prove authority.
- How responses, errors, timeouts, states, and edge cases are handled.
- How messages are protected and how parties validate results.

For example, a login protocol might stipulate:

1. The application redirects the user to an identity service.
2. The identity service asks the user to prove their identity.
3. The service verifies the evidence and applies authentication policy.
4. The service returns a result via a standardized message or flow.
5. The application processes the result, creates a session, or uses tokens per the protocol.

A protocol defines **how interaction happens**. A message format defines **how data inside a message is represented**. A protocol can use JWT, plain JSON, XML, opaque strings, or many other formats.

### Comparison Table

| Aspect | JWT format | Authentication / authorization protocol |
| --- | --- | --- |
| Core question | How is token data represented? | How do parties interact and exchange evidence/results? |
| Components | Header, claims, signature or encrypted data | Roles, messages, endpoints, processing steps, states, and rules |
| Interaction order | Does not define a login flow | Can define message sequence |
| User identity verification | Does not perform on its own | Can specify how to authenticate or consume authentication results |
| Token issuance | Does not define issuance flow | Can specify how and under what conditions tokens are issued |
| Sessions and logout | Does not manage on its own | Can specify or coordinate with session management mechanisms |
| Examples | JWT, JWS, JWE | OpenID Connect, OAuth 2.0 within their scopes, SAML 2.0 |

Note: OAuth 2.0 is primarily an **authorization framework**, not a user authentication protocol. OpenID Connect adds an identity/authentication layer on top of OAuth 2.0. SAML 2.0 defines an assertion framework and related exchange protocols. The standards have different scopes; one should not simply call all of them "login protocols."

## 5. JWT Does Not Perform Login

Login is a process in which a system collects and evaluates evidence to identify a user or subject. Depending on the design, evidence may be:

- A password or passphrase.
- A one-time code.
- A security key or cryptographic credentials.
- A digital certificate or workload identity.
- An authentication result from a trusted identity provider.

JWT does not specify how to collect or verify any of the above evidence. Nor does JWT provide a login UI, challenges, redirects, session cookies, or protections against forged login requests.

A service may, **after successful authentication**, create a JWT to record certain assertions and issue the token to the application. In this situation:

- Authentication occurs in another step or component.
- Token issuance policy determines which claims are placed into the JWT.
- The JWT carries the issued results/assertions.
- The recipient validates the token according to its contract and policy.

The appearance of a JWT after login does not mean JWT was the protocol that performed the login.

### Illustrative Example

Suppose an application uses an identity service:

```mermaid
sequenceDiagram
    actor U as User
    participant A as Application
    participant I as Identity Service
    participant API as Orders API
    U->>A: Initiate login
    A->>I: Transition to authentication flow
    I->>U: Request identity evidence
    U->>I: Provide evidence
    I->>I: Verify and apply policy
    I-->>A: Result per protocol
    Note over I,A: Service may issue JWT token after this step
    A->>API: Data request + access token
    API->>API: Verify token and check permissions
    API-->>A: Data or rejection
```

The diagram depicts only a typical architecture, not a mandatory flow for JWT. Redirection methods, message types, token issuance, and session creation depend on the chosen protocol.

## 6. JWT Does Not Authenticate the Token Holder on Its Own

This is an important misconception. If the verifier verifies the JWT signature, the verifier can conclude that the protected data matches the key used and the origin associated with that key under the trust configuration. However, this **does not by itself prove that the party sending the request is the subject in the token**.

For example:

- The JWT has `sub: "account-42"`.
- The issuer validly signed the token.
- An attacker copies the bearer token from the user's device.
- The attacker sends the token to the API.

If the API requires only a valid bearer token, the attacker can use the token until it expires, is revoked, or is rejected by another condition. The signature can still be valid even when the sender is not the account owner.

Therefore, it is necessary to distinguish:

| Concept | What is proven / decided |
| --- | --- |
| **Authentication** | A subject has proven identity according to an accepted mechanism |
| **Token validation** | The token satisfies the cryptographic and context rules required by the verifier |
| **Sender verification** | The presenting party proves control over a key or channel bound to the token, if the mechanism requires it |
| **Authorization** | Which operations on which resources the subject or sender is allowed to perform |

Some sender-constrained token mechanisms can bind a token to the presenter's key, such as DPoP or mutual TLS in appropriate contexts. The verifier then also checks the binding proof. This is an additional protocol mechanism; **not a default property of JWT**.

## 7. Which Protocols Can Use JWT?

JWT is a format that can be used across different architectures and protocols. However, each protocol specifies its own purpose and token interpretation.

### 7.1. OAuth 2.0 and Access Tokens

OAuth 2.0 is an authorization framework that allows a client to obtain access to resources through defined roles and flows. An access token is a credential representing the granted access rights. **OAuth 2.0 does not require an access token to be a JWT.**

An access token can be:

- **Opaque token:** a reference string that does not reveal claims on its own; the resource server may need a lookup or introspection to know status and permissions.
- **JWT access token:** a token carrying claims under an agreed usage profile; the resource server can verify locally if it has trusted configuration and keys.

If the access token is a JWT, the JWT format does not replace OAuth 2.0 rules on clients, authorization servers, resource servers, scopes, grants, redirects, consent, or token endpoints.

### 7.2. OpenID Connect and ID Tokens

OpenID Connect (OIDC) is an identity layer built on top of OAuth 2.0. OIDC uses **ID tokens** to convey assertions about authentication results and the subject to the client under OIDC rules. An ID token is represented as a JWT and has specific verification requirements, such as issuer, audience, signature, time, and parameters tied to the authentication request.

This does not mean every JWT is an ID token. An ID token is intended for the client to interpret authentication results under OIDC; an access token is intended to grant access to resources. One must not take an arbitrary token and substitute it for the other type.

### 7.3. SAML and Other Assertion Formats

SAML 2.0 uses assertions typically represented in XML and defines exchange, authentication, and federation mechanisms. This illustrates that a cross-organization authentication system **does not have to use JWT**. Other assertion formats can be used if dictated by the protocol and ecosystem of the participating parties.

### 7.4. Internal Service-to-Service Tokens

A system can also define its own trust contract between services: an issuer issues a JWT for a specific audience; the receiving service verifies signature, claims, and permissions. This is an architecture using JWT, but does not automatically become OAuth 2.0 or OIDC unless it implements the rules of those standards.

## 8. Access Token, ID Token, and JWT: Not Three Synonyms

These concepts reside at different layers:

| Term | Which layer does it belong to? | Description |
| --- | --- | --- |
| **JWT** | Token format | Way to represent a set of claims protected per JWS/JWE |
| **Access token** | Role/type of credential in an authorization protocol | Represents granted resource access permissions |
| **ID token** | Token type in OpenID Connect | Conveys authentication info and claims about the subject to the client per OIDC |
| **Refresh token** | Credential in a token re-issuance flow | Used with the authorization server to request a new access token per policy |
| **Bearer token** | Token usage model | Any party possessing the token can present it; requires protection against leakage and replay |

An access token can be a JWT or opaque. An ID token under OIDC is a JWT. A refresh token can be an opaque string or another form depending on the system; it should not be assumed to be a JWT. Bearer describes how a credential is used, not its internal data structure.

## 9. What JWT Does Not Define

To avoid misassigning responsibilities to JWT, examine the following table:

| Question | Does JWT define this itself? | Component/rules that typically handle it |
| --- | --- | --- |
| Where does the user enter a password? | No | Application and authentication protocol/flow |
| How is identity proven? | No | Authentication mechanism and identity policy |
| Who is allowed to issue tokens? | No | Trust relationship, issuance protocol, and issuer configuration |
| Which endpoint is called to request a token? | No | Token issuance protocol, e.g., OAuth 2.0 |
| How does the browser redirect? | No | Protocol and client application |
| How does the client send the token? | No | Token transport/usage rules, e.g., Bearer Token Usage |
| Which key does the API verify against? | Does not choose trust source itself | Issuer configuration, key distribution, and verification policy |
| Which data can the user access? | No | Authorization policy and business rules |
| What does logout do to the session? | No | Session management, logout protocol, and revocation mechanisms |
| How are tokens refreshed? | No | Refresh/re-issuance protocol and policy |
| How are tokens revoked early? | No universal immediate mechanism | Revocation list, introspection, or stateful design |
| How are token theft and replay prevented? | Does not solve on its own | TLS, secure storage, short lifetime, sender constraint, and additional controls |

JWT can carry claims useful to these processes, but **carrying information about an activity does not mean defining that activity**.

## 10. Example Comparing Two Designs

### Design A: JWT Used as a Token Format

An organization already has an identity service and an authorization flow. This service issues a JWT after conditions are met. The API receives the token, verifies the issuer, key, audience, expiration, and permissions per contract.

In this design, JWT is the format representing claims. The token issuance protocol, how the client requests tokens, session management, and access rules are handled by other components.

### Design B: Merely Creating a JWT and Treating It as Login

An application constructs a payload on its own:

```json
{
  "sub": "account-42",
  "role": "admin",
  "exp": 1999999999
}
```

Then the application Base64url-encodes the payload and sends it to the API. The API merely decodes the JSON, sees `role: "admin"`, and grants access.

This design **does not create a secure authentication flow**. The payload is not protected by a verified cryptographic mechanism; the sender can alter claims. Even if the application signs the token, the API still needs to know the key belongs to a trusted issuer, verify the signature, audience, time, token type, and permission policy. Constructing a string that looks like a JWT proves neither identity nor permissions.

### Placing Both Designs Side by Side

| Criterion | Design A | Design B |
| --- | --- | --- |
| Source of claims | Authoritative issuer and clear issuance flow | Self-constructed payload or untrusted source |
| Token protection | JWS/JWE mechanism and managed keys | Only Base64url decoding or unverified signing |
| Recipient | Has verification policy | Trusts content that can be tampered with |
| Usage context | Has issuer, audience, token type, and claims contract | Unbound or unchecked bindings |
| Authentication/authorization | Handled by separate protocols and policies | Mistaken for reading a JSON field |

## 11. How to Analyze a System That Uses JWT

When reading architecture documents or integration diagrams, split the questions into four layers:

1. **Format:** Is the token a JWT? Is it JWS or JWE? Which claims are carried? Are there custom claims needing an interpretation contract?
2. **Protocol:** By what flow does the client obtain the token? Who is the authorization server or identity provider? Is OAuth 2.0, OIDC, or another protocol used?
3. **Trust and verification:** Which issuers does the verifier trust, where does it get keys, and how does it verify algorithms, audience, token type, and time?
4. **Policy and lifecycle:** Which operations does the token permit? How are permission state changes reflected? How are refresh, revocation, logout, and expiration handled?

An accurate phrasing in a design document is:

> "The system uses JWT as the access token format. The client obtains the token via the defined authorization grant flow. The resource server validates the token against configured issuer, keys, audience, and policy."

This sentence clearly separates **format**, **issuance flow**, **recipient**, and **verification rules**.

Avoid vague phrasing such as "JWT handles login," "JWT is OAuth," or "the API logs in with JWT" without specifically describing the protocol and components performing those steps.

## 12. Conclusion

JWT is a standardized **token data format** for representing claims and protecting them with JWS or JWE. It does not authenticate users on its own, does not define login flows, does not govern token issuance processes, does not manage sessions, and does not decide access rights by itself.

A system can use JWT inside OAuth 2.0, OpenID Connect, or a custom service architecture. The protocol defines how parties interact; JWT provides a token data representation chosen by the protocol or application contract. Understanding this boundary correctly helps design, evaluate, and operate authentication/authorization systems more securely.

## Standards for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): definition of the JWT format and claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): integrity/signature protection mechanism and JWS representation.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): content encryption format.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security practices when using JWT.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization framework and grant roles/flows.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how bearer access tokens are used.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): identity layer on OAuth 2.0 and ID token rules.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation mechanism in OAuth 2.0.
