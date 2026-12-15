# Authorization Server

## 1. What Is an Authorization Server?

An **Authorization Server (AS)** is the component in OAuth responsible for processing authorization requests and issuing tokens to clients after the conditions of the authorization flow are satisfied. Clients use access tokens to call protected resources at a resource server.

In an IAM system, the authorization server answers the question: **Which application gets to receive a token, based on what authorization basis, to access which resources, and to what extent?**

For example, an expense management application wants to read a user's invoices from an accounting API. The user signs in through the identity system, the system checks authorization policies, and then the authorization server issues an access token to the application. The accounting API receives the token and independently decides whether the specific request is allowed to execute.

The authorization server does not necessarily store invoice data, does not necessarily store user passwords, and does not perform all business-level authorization checks on behalf of the API. It may use an identity provider, directory, or separate policy service to accomplish its work.

## 2. Position in the OAuth Model

OAuth distinguishes four main roles:

| Role | Responsibility | Example |
|---|---|---|
| Resource owner | Entity with authority to grant access to resources | User who owns invoice data |
| Client | Application requesting tokens and using tokens to access resources | Expense management application |
| Authorization server | Processes authorization requests and issues tokens | OAuth service of the IAM platform |
| Resource server | Accepts tokens and protects resources | Accounting API |

In a flow involving a user, the browser typically participates in redirects between the client and the authorization server. The browser is the message transport medium for the flow; it does not replace any of the OAuth roles in the table.

```mermaid
flowchart LR
    U[User] --> C[Client]
    C -->|Authorization request| AS[Authorization server]
    AS -->|Authentication and policy| ID[Identity system]
    AS -->|Issue token| C
    C -->|Access token| RS[Resource server]
    RS --> D[Protected resource]
```

One product may implement multiple roles within the same system. However, when designing or analyzing an incident, the responsibility of issuing tokens must still be distinguished from the responsibility of accepting tokens and controlling data access.

## 3. Core Responsibilities

### 3.1. Identifying and Controlling Clients

The authorization server manages client registration information, such as:

- `client_id` to identify the application.
- Registered redirect URIs.
- Permitted grant types and response types.
- Client authentication method, if the client type is capable of keeping secrets.
- Scopes and resources the client is allowed to request.

`client_id` is an identifier, not a secret, and does not by itself prove a client's identity. An application knowing another application's `client_id` does not thereby become that application.

A **confidential client**, such as a backend running on a managed server, can use a client secret, private key, or appropriate authentication mechanism. A **public client**, such as an application running entirely in a browser or a mobile app distributed to users, cannot rely on a secret embedded in source code to reliably prove its identity.

PKCE helps bind the exchange of an authorization code to the party that created the authorization request. PKCE does not turn a public client into a confidential client and does not replace client authentication when such authentication is required.

### 3.2. Coordinating User Authentication When the Flow Requires It

In a user-involved flow, the authorization server must have an appropriate basis to know which user is granting authorization. It can:

- Display a sign-in workflow managed by the system itself.
- Use an existing sign-in session.
- Delegate authentication to a federated identity provider.
- Require MFA or step-up authentication according to policy.

Not every token request has an interactive user. With client credentials, the client receives a token based on the application's own identity and permissions; there is no step where a user signs in or consents in a browser.

### 3.3. Evaluating Authorization Requests

Successful authentication is not enough to issue all permissions a client requests. The authorization server also evaluates client constraints, subject permissions, target resources, organizational policies, and consent appropriate to the flow.

For example, a client requests `invoices.read invoices.write`, but policy only permits reading. The system may reject the request or grant a narrower scope according to defined behavior. The client must handle the scope actually granted rather than assuming every requested scope was approved.

A consent screen is only one way to capture an authorization decision. It does not have to appear on every token issuance: some permissions may have been pre-approved by the user, or decided by an administrator according to organizational policy.

### 3.4. Issuing and Managing Tokens

The authorization server determines token format, contents, lifetime, and usage conditions. Common types include:

| Type | Purpose | Typical recipient |
|---|---|---|
| Authorization code | Temporary representation of the authorization result, used to exchange for tokens | Token endpoint of the authorization server |
| Access token | Allows the client to request access to protected resources | Resource server |
| Refresh token | Allows the client to request a new access token when eligible | Token endpoint of the authorization server |
| ID token | Conveys information about the authentication event and user in OIDC | Client acting as relying party |

An authorization code is not an access token. An ID token is also not a token used in place of an access token to call an API. Not every token response contains a refresh token or ID token.

An access token can be a JWT or an opaque string. OAuth does not require every access token to be a JWT; clients should also not depend on decoding the access token themselves if the integration contract does not specify doing so.

## 4. Common Endpoints

Specific path names depend on the implementation; URLs should not be guessed by concatenating strings from a product name.

| Endpoint or document | Function | Notes |
|---|---|---|
| Authorization endpoint | Receives authorization requests through the user agent in corresponding flows | May involve sign-in, session, and consent |
| Token endpoint | Receives a grant or refresh token to process token issuance requests | Checks grant, client binding, and client authentication when applicable |
| Metadata/discovery document | Publishes issuer, endpoints, and supported capabilities | Must be fetched from a trusted configuration source |
| JWKS endpoint | Publishes the set of public keys used for declared verification purposes | Does not contain private keys and does not by itself prove a token source is trustworthy |
| Introspection endpoint | Allows authorized parties to check token status and metadata | Only use when supported and permitted by the deployment |
| Revocation endpoint | Receives token revocation requests per supported mechanism | Does not mean every API immediately knows every JWT has been revoked |

Do not assume a system supports introspection, revocation, or every token type merely because it provides an authorization endpoint and token endpoint. Clients and resource servers must rely on metadata and actual integration configurations.

If a resource server verifies JWTs using public keys, being able to download a key is not enough to trust a token. The resource server must still know which issuers are accepted, which resource the token is intended for, and which algorithms are permitted.

## 5. Example: Authorization Code with PKCE

Suppose there are three components:

- Client: `https://expense.example`.
- Authorization server: `https://identity.example`.
- Resource server: Invoice API at `https://api.example`.

Domains, identifiers, and values below are for illustration only.

### 5.1. Client Creates the Authorization Transaction

The client generates a random `code_verifier` with suitable unpredictability, keeps it bound to the ongoing transaction, and computes `code_challenge` using the S256 method:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

The base64url value here omits `=` padding. The client simultaneously generates an unpredictable `state` value to correlate the response with the original transaction. In OIDC deployments that use `nonce`, the client must also generate, store, and verify it as required by the flow.

Example OAuth authorization request:

```http
GET /authorize?response_type=code&client_id=expense-web&redirect_uri=https%3A%2F%2Fexpense.example%2Fcallback&scope=invoices.read&state=STATE_VALUE&code_challenge=CHALLENGE_VALUE&code_challenge_method=S256 HTTP/1.1
Host: identity.example
```

`STATE_VALUE` and `CHALLENGE_VALUE` are placeholders, not values to reuse in a real application.

### 5.2. Authorization Server Validates the Request

Before issuing a code, the authorization server checks at least the conditions appropriate for the configuration and flow:

1. Whether the client exists and is permitted to use this flow.
2. Whether the redirect URI matches registration under the applicable rules.
3. Whether the requested scopes and resources are valid.
4. Whether the PKCE requirement conforms to policy.
5. Whether the user has been authenticated to the required level.
6. Whether the authorization basis and relevant policies permit granting access.

For typical web clients, redirect URI matching must strictly follow registered URIs. Using wildcards or partial domain matching can create opportunities to redirect codes to an attacker-controlled address. Some client types have separate redirect rules, such as loopback redirects for native apps; handle them according to the applicable profile rather than inventing broad exceptions.

If the redirect URI is invalid, the authorization server should not redirect errors to that very untrusted address.

### 5.3. Authorization Server Returns the Code

After authorization succeeds, the authorization server redirects the browser back to the validated callback:

```http
HTTP/1.1 302 Found
Location: https://expense.example/callback?code=CODE_VALUE&state=STATE_VALUE
```

The client checks `state` against the stored transaction before proceeding. The code should be short-lived, single-use, and bound to the client along with the relevant transaction details.

### 5.4. Client Exchanges the Code for Tokens

The client sends the code to the token endpoint over a TLS connection, accompanied by the corresponding `code_verifier`. The example below illustrates a public client; a confidential client must also authenticate using its registered method.

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=expense-web&code=CODE_VALUE&redirect_uri=https%3A%2F%2Fexpense.example%2Fcallback&code_verifier=VERIFIER_VALUE
```

The authorization server checks that the code is valid, unused, and matches the client and redirect URI as required by the flow. It recomputes the challenge from the verifier to compare against the challenge bound to the code. Having the code without the right verifier will not suffice to exchange for a token in a valid PKCE transaction.

An illustrative response:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "invoices.read"
}
```

The 600-second lifetime is only an example, not a universal requirement. The decision to issue a refresh token depends on the client, grant, policies, and applied protections.

### 5.5. Resource Server Verifies Token and Permissions

The client sends the access token to the API:

```http
GET /invoices/INV-2026-001 HTTP/1.1
Host: api.example
Authorization: Bearer ACCESS_TOKEN_VALUE
```

The API must verify the token according to its token type and trust contract with the authorization server. With a JWT access token, checks typically include signature, allowed algorithm, issuer, audience, expiration, and relevant claims. With an opaque token, the API can use introspection or a designed verification mechanism.

Next, the API also checks permissions on the specific object: the `invoices.read` scope does not by itself prove the user is allowed to read every invoice. The API must ensure the invoice belongs to the right tenant and the subject has permission to access that invoice.

## 6. Relationship with OIDC and Identity Providers

OAuth focuses on access authorization; an OAuth access token by itself is not a general sign-in contract for a client.

**OpenID Connect (OIDC)** adds an identity layer on top of OAuth. When an authorization server supports and executes OIDC, it acts as an **OpenID Provider (OP)**. In an OIDC request, the client uses the `openid` scope along with appropriate parameters, and can receive an ID token according to the flow.

| Concept | Focus |
|---|---|
| Authorization server | Handles authorization grants and issues OAuth tokens |
| OpenID Provider | Provides OIDC functionality, including ID tokens and corresponding behaviors |
| Identity provider | Broad concept of a system that provides or asserts identity |
| Directory/identity store | Stores accounts, groups, and identity attributes |

An authorization server can use an internal directory, delegate sign-in to an external identity provider, or integrate both. Do not treat a directory and an authorization server as the same component merely because they reside in the same IAM product.

In OIDC, the client must verify the ID token per the applicable profile, including issuer, audience, signature, expiration, and `nonce` when applicable. Do not use display email as the default unique identifier; the issuer and subject pair helps distinguish identity within a provider's context.

## 7. Important Trust Boundaries

### 7.1. Clients Only Trust Configured Authorization Servers

Do not pull the issuer, token endpoint, or JWKS URL from arbitrary user-supplied input and send secrets, codes, or tokens there. For applications supporting multiple issuers, clearly associate each transaction with its expected issuer to avoid mix-ups across issuers.

Metadata assists with configuration discovery, yet the metadata source must still be established and validated according to the application's trust model.

### 7.2. Resource Servers Only Accept Tokens Intended for Them

A token with a valid signature may have been issued for a different API. Therefore, a valid signature does not replace checking audience, issuer, and token usage purpose.

Similarly, a token with an appropriate scope in tenant A does not automatically grant access to tenant B's data. Tenant and object binding must be present in the API's access control design.

### 7.3. Authorization Server Is a High-Trust Component

An attacker who controls token issuance or signing keys can mint access credentials that APIs trust. Therefore, both token issuance flows and administrative functions must be protected:

- Apply least privilege to administrators and operational identities.
- Protect private keys and secrets using appropriate key and secret management mechanisms.
- Restrict the ability to change client redirect URIs, authentication methods, and permissions.
- Audit administrative permission grants, client registrations, and trust configuration changes.
- Separate routine operational permissions from permissions that can alter token issuance capabilities.

## 8. Token Lifecycle and Impact on Access Rights

### 8.1. Refresh Tokens Are Not Perpetual Access

A refresh token is sensitive data used to request new tokens. The authorization server must bind it to the client and authorization context, enforce lifetime policies, support revocation, and protect against theft.

Measures may include rotation, reuse detection, or sender-constraining when supported by the system. When rotation is applied, a new refresh token replaces the old token per policy; reusing an old token may be a signal of leakage. The design must also handle concurrent requests and retries to avoid drawing false conclusions about a legitimate transaction.

When exchanging a refresh token for an access token, the authorization server should not expand scope beyond what was originally granted. Changes in account status and policy must be considered according to the system's permission lifecycle design.

### 8.2. Revocation Does Not Always Take Effect Immediately at Every API

If an API only verifies JWTs locally and does not query status at the authorization server, an already-issued JWT may still be accepted until it expires, even if the session or refresh token has been revoked.

To react faster, the system needs appropriate supplementary mechanisms, such as short-lived access tokens, online status checks, revocation status updates, or policy checks at API call time. Each option involves trade-offs in latency, availability, and permission freshness.

### 8.3. Sign-Out and Token Revocation Are Different Operations

During a single session of application usage, the following may coexist:

- The client application's session.
- The sign-in session at the authorization server or identity provider.
- Issued access tokens and refresh tokens.

Closing an application session does not automatically clear the SSO session; ending an SSO session also does not guarantee every access token immediately becomes invalid. Sign-out requirements must specify which states must end and which parties must be notified.

## 9. Common Design Mistakes

| Mistake | Consequence | How to address |
|---|---|---|
| Treating `client_id` as proof of authentication | Impersonated clients may be mistakenly trusted | Apply appropriate authentication methods for confidential clients; properly protect public client flows |
| Embedding client secrets in publicly distributed apps | Secrets can be extracted | Do not rely on embedded secrets; use flows suited for public clients |
| Allowing overly broad redirect URIs | Codes or responses may go to an attacker's address | Register and check redirect URIs under strict rules |
| Using ID tokens to call APIs | Mismatched intended recipient and token purpose | Use access tokens intended for the corresponding resource server |
| Checking only the JWT signature | Accepts tokens with wrong issuer, audience, or purpose | Perform full checks per token profile and trust contract |
| Equating scopes with all business permissions | Data leakage across users or tenants | Combine scopes with permission checks on specific objects |
| Assuming revoking a refresh token invalidates all JWTs immediately | Blocked accounts may still use unexpired access tokens | Explicitly design revocation latency and API verification mechanisms |
| Logging codes, tokens, or secrets | Turns observability systems into credential leak sources | Redact sensitive data and use correlation IDs without credentials |

## 10. Operating an Authorization Server in IAM

The authorization server directly affects sign-in and token issuance availability. However, the impact of an outage depends on how resource servers verify tokens:

- If an API verifies JWTs locally using cached public keys, it can continue processing still-valid tokens in some scenarios where the authorization server is temporarily unavailable.
- If an API depends on online introspection for every request, an authorization server outage can directly impact API calls.
- Even if existing access tokens remain usable, new sign-ins, code exchanges, and refresh token operations may still be disrupted.

Monitor success rates and latency of the authorization endpoint, token endpoint, and any supplementary endpoints actually in use. Notable events include client authentication failures, expired or reused codes, PKCE errors, refresh token reuse, and client configuration changes.

When rotating signing keys, coordinate with key publication mechanisms and verifier caches. Removing an old public key too early can cause still-valid tokens to be rejected; continuing to trust a compromised key too long prolongs risk. Scheduled rotation and key compromise response are two scenarios requiring different policies.

Audit logs should reflect the subject, client, grant type, relevant resource or scope, outcome, and policy reason at an appropriate level. Recording full tokens or secrets is unnecessary to trace a transaction.

## 11. End-to-End Scenario

An employee uses an expense application to read company invoices:

1. The client initiates Authorization Code with PKCE and redirects the user to the authorization server.
2. The authorization server coordinates user authentication, checks MFA requirements if policy requires, and determines permissions granted to the client.
3. The client receives the code, validates the transaction, and exchanges the code for an access token at the token endpoint.
4. An access token is issued for the invoice API with an appropriate read scope.
5. The API verifies the token, checks the tenant, and checks permissions on the requested invoice before returning data.
6. When the employee leaves the company, the IAM system disables the identity and revokes associated permissions or credentials; the effect on already-issued tokens depends on the designed revocation and verification mechanisms.

Through this scenario, the authorization server is the place that issues access credentials under a controlled trust relationship. An IAM system is only complete when the client properly protects transactions and tokens, and the resource server properly verifies tokens and enforces permissions on specific resources.
