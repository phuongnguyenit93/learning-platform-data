# What Is a Token

## 1. Tokens in Identity and Access Management

In IAM, a **token** is a data value issued by one party and verified by another party for a security purpose, such as representing permission to call an API or conveying an authentication result. A token typically appears as a string that software stores and transmits according to a defined protocol.

A token only has meaning within the system and rules that defined it. A random-looking string, a JSON object, or a Base64-encoded value does not by itself become trustworthy evidence. The recipient must know who issued it, whether the token is intended for them, whether it is still valid, and what it is permitted to be used for.

For example, an expense management application is granted permission to read a user's transactions. The application receives an access token to call the transactions API under the granted permissions. Seeing a token does not cause the API to allow the application to transfer funds, modify profiles, or read every customer's data.

In this lesson, a token is understood as security data in software. Hardware authentication devices are sometimes also called security tokens; OTP codes are another type of proof with their own usage pattern. When designing a system, explicitly specify which type is being discussed.

## 2. Why Do Systems Use Tokens?

If every API directly received a user's password, the calling application would need access to a secret with a very broad scope. Controlling which application can do what, for how long, and on which resources becomes difficult.

Tokens help represent a specific permission or security result as data that the parties have agreed how to process. For example, an expense application can be granted permission to read transactions for a period of time, instead of being given the right to use the user's password for every purpose.

For OAuth 2.0, an access token is a credential used to access protected resources. It represents the authorization granted to the client, with specific scopes and duration; its format is not required to be JWT. [RFC 6749, Section 1.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.4)

Using tokens enables the following design decisions:

- Granting narrow permissions per application or workload.
- Limiting the intended recipient and lifetime of an access credential.
- Separating the authorization-issuing system from the business-logic API.
- Tracking and revoking access according to the lifecycle of an account, client, or session.

Those benefits must be implemented through policies and verification mechanisms. Merely replacing a password with a permanent string usable across every API does not by itself create the principle of least privilege.

## 3. Who Issues, Who Holds, and Who Verifies a Token?

In a typical OAuth model, the roles are:

| Role | Responsibility in the expense app example |
| --- | --- |
| Resource owner | The party with authority to permit the app to access data under the applicable model |
| Client | The application that needs to call the transactions API |
| Authorization server | Evaluates authorization conditions and issues the access token |
| Resource server | The API that receives the token and enforces access control |

These are logical roles. The authorization server and resource server may reside in different services or within the same product. An application may also call an API on its own behalf, such as a scheduled reconciliation job, rather than always acting on behalf of a signed-in user.

The flow below only illustrates using an access token after a valid authorization grant process; it does not describe a complete OAuth grant:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization server
    participant R as Resource API
    C->>A: Request token via an allowed flow
    A-->>C: Access token with limited permissions
    C->>R: API request with access token
    R->>R: Verify token and check business permissions
    R-->>C: Result or access error
```

The token holder is not necessarily identical to the subject represented by the token. An application may hold a token issued to access a user's resources. This is why audit log design must distinguish the user, the client, and the actual caller.

## 4. Different Token Types Have Different Purposes

Do not design a single parameter named `token` and accept every kind of security data that happens to share the same shape.

| Type | Primary purpose | Intended recipient for that purpose |
| --- | --- | --- |
| Access token | Present authorization to access protected resources | The appropriate resource server |
| Refresh token | Request a new access token under the authorization policy | The authorization server |
| ID token in OpenID Connect | Provide information about the user's authentication | The client performing sign-in |
| Password reset token | Allow completing an account recovery transaction | The account recovery service |

A refresh token is a separate credential and is not used in place of an access token at business APIs; issuing a refresh token is optional. [RFC 6749, Section 1.5](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.5)

In OpenID Connect, an ID token contains claims related to user authentication and is represented as a JWT. Because an ID token and an access token have different purposes, an API must not implicitly accept an ID token as its access credential. [OpenID Connect Core, Section 2](https://openid.net/specs/openid-connect-core-1_0.html#IDToken)

For example, an application receives an ID token to process the sign-in result and an access token to call the transactions API. Even though both may look like JWTs, swapping them still violates the intended purpose and audience.

A password recovery token should also not be used as a regular login session. Designs for recovery transactions may require single use, short expiration, and binding to the exact account, unlike how an access token is used across multiple requests within its validity window.

## 5. Token Does Not Mean JWT

**JWT — JSON Web Token** is one way of representing claims. Claims can be protected with a signature or MAC via JWS, and can be encrypted via JWE. Being able to read the content does not prove the token has been verified; signing and encryption serve different goals. [RFC 7519, Sections 1 and 3](https://www.rfc-editor.org/rfc/rfc7519.html#section-1)

Two common representations in access token design are:

| Representation | Conceptual example | How does the recipient obtain related information? |
| --- | --- | --- |
| Opaque token | A value with no meaning for the client to interpret itself | Uses a lookup or verification mechanism agreed with the issuer |
| Token containing verifiable data | A JWT protected appropriately for the usage profile | Reads the data and verifies it using configured libraries, keys, and policies |

With opaque tokens, permissions can be stored on the issuing system's side and checked by the API through appropriate infrastructure. With JWTs, an API can verify much of the information locally if it has the required keys and configuration. Both approaches still require designing for expiration, account status, and permission revocation.

Clients should use an access token according to the protocol contract, without guessing structure from dot counts or string prefixes. A format change made by the authorization server must not cause a business client to start self-issuing or self-interpreting permissions.

In common JWS-based JWTs, the payload is Base64url-encoded for representation, not kept secret by Base64url. Do not place passwords, secret keys, or unnecessary personal data in the payload just because it is signed.

## 6. What Information Is a Claim Inside the Token Model?

A **claim** is a statement about a subject or context, represented as a name and a value. For example, the issuer can make statements about the represented subject, intended recipient, or access scope.

The snippet below is only an example of logical information, not a complete token and cannot be used for authentication:

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-1842",
  "aud": "transactions-api",
  "scope": "transactions:read",
  "tenant_id": "company-a"
}
```

In this example:

- `iss` identifies the issuer.
- `sub` identifies the subject within the corresponding identity scope.
- `aud` indicates the intended recipient.
- `scope` in this integration represents the granted scope.
- `tenant_id` is a claim defined by the example system for a multi-tenant context.

Not every token must contain all of the fields above. Claim names, data types, semantics, and required fields depend on the protocol or profile. In particular, `scope` and `tenant_id` in the example are not fields that every JWT automatically has.

For opaque tokens, the client may not see the corresponding information inside the token string itself. That does not mean the system does not know whom the token represents or what permissions were granted; that information may reside in server-side records or verification results.

## 7. Bearer Token: Holding the Token Can Mean Being Able to Use the Access

A bearer token is used based on the caller possessing the token, without requiring proof of holding a separate cryptographic key to use that token. Therefore, protecting the token in storage and transit is an essential requirement. The standard way to send it over HTTP is the `Authorization` header with the `Bearer` scheme. [RFC 6750, Sections 1.2 and 2.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-1.2)

Example request sent over HTTPS to an appropriate API:

```http
GET /v1/transactions HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
Accept: application/json
```

`ACCESS_TOKEN_PLACEHOLDER` is a placeholder, not a real token. The word `Bearer` indicates how the credential is used, not whether the token is a JWT or opaque.

If a real token leaks in logs or screenshots, anyone who obtains it can attempt to call the API anywhere the token is accepted. A valid signature cannot distinguish the legitimate holder from someone who just stole a bearer token.

Some designs bind the token to a sender's key and require additional proof. When doing so, the corresponding mechanism must be properly implemented; merely adding a claim containing a device name does not by itself create protection against stolen-token use.

## 8. A Valid Token Still Requires Business-Level Permission Checks

A secure API needs to handle two sequential groups of questions:

1. Is the credential accepted for this API and this request?
2. Is the identified subject allowed to perform this action on this specific resource?

In the first group, the system checks the token's protection mechanism, issuer, audience, time constraints, and token-type requirements. If sender binding or revocation status applies, the system must enforce those as well.

In the second group, the system applies scope, roles, attributes, tenant, data ownership, and business rules. A syntactically valid claim value does not replace an authorization decision.

For example, user A's token has `transactions:read`. The user calls:

```http
GET /v1/accounts/account-of-user-b/transactions HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_OF_USER_A_PLACEHOLDER
```

The API must still check whether A is authorized for B's account. If it only checks the signature and scope and then returns data, the system has skipped object-level authorization.

In a multi-tenant context, the API must also not take a `tenant_id` arbitrarily sent by the caller in a header and treat it as equivalent to a verified claim. Tenant selection must be cross-checked against a trusted identity and access policy.

## 9. Tokens Have a Lifecycle

A token is managed from issuance until it is no longer accepted:

```text
Grant conditions satisfied
  -> issue token with purpose and limits
  -> client stores and uses it per protocol
  -> recipient verifies it on each use
  -> expires or is revoked per policy
```

Expiration bounds the usage window. Revocation handles situations where access must stop early, such as a locked account, a compromised client, or a user revoking granted consent. How fast or slow the system reacts depends on status-checking design, caching, and how tokens are issued.

The fact that a JWT's signature can be verified locally does not mean the entire system is automatically stateless. If an API only checks signature and time, a permission change on the server may not immediately affect already-issued tokens. The system must choose a mechanism matching the revocation latency acceptable to the business.

When a token expires, the client must go through an allowed flow to obtain a new token. The client cannot modify a time field in a token and keep sending it. Whether a refresh token exists and whether issuance continues are governed by system policy.

UI sign-out also needs clear design. Deleting application-side data does not necessarily invalidate every already-issued copy of an access token immediately. Distinguish ending the user session, stopping new token issuance, and blocking use of existing tokens.

## 10. Protecting Tokens in Implementation

Because a token can be a credential, how it is handled must match the privilege value it carries:

| Situation | Handling to design |
| --- | --- |
| Transit between client and API | Use a protected channel and verify the intended target server |
| Logging requests | Mask or strip credentials before writing logs, traces, and error reports |
| Client-side storage | Choose a mechanism based on client type, theft risk, and required storage duration |
| Attaching to URLs | Avoid exposing tokens in browser history, shared links, and URL logs |
| Forwarding requests to other services | Only forward credentials when allowed by design and to the intended recipient |
| Workload tokens | Manage permissions and lifecycle of machine identities; do not treat them as permanent shared secrets |

For browsers, there is no single token storage location suitable for every model. Design must consider what JavaScript can read, XSS impact, how cookies are sent, and CSRF protection requirements. For server-side applications or native apps, credential protection capabilities and process lifecycles differ.

Do not paste real tokens into online decoding tools to inspect payloads. During investigation, use controlled environments, dummy data, or redacted credentials. Being able to read a token is not a reason to expose it publicly.

## 11. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| A token is always a JWT | Token is a broad concept; JWT is one representation |
| Base64 decoding verifies a token | Reading data is different from verifying integrity and trustworthiness |
| A signature keeps the content secret | Signing does not encrypt the payload |
| An unexpired token can do anything | It must match the intended purpose, recipient, and resource permissions |
| ID tokens and access tokens are interchangeable | Each type has its own recipient and usage rules |
| Changing a password always invalidates all tokens immediately | Effect depends on the implemented policies and revocation mechanisms |
| Tokens are only for human users | Workloads and applications can also receive access credentials |

When reading documentation for an IAM system, identify what purpose the token serves, who issues it, who may receive it, how it is verified, its permission limits, its lifetime, and its revocation mechanism. Those questions connect the token concept to authentication, SSO, identity lifecycle, and the principle of least privilege in real systems.
