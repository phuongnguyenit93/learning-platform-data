# Access Token

## 1. What Is an Access Token?

An **access token** is a credential issued by an authorization server and used by a client when requesting access to protected resources at a resource server. The token represents an authorization with specific constraints, such as target resource, scope of operations, and validity period.

For example, an expense management application receives an access token to read invoices from an accounting API. The application sends the token in requests to the API; the API verifies the token and then checks whether the caller is allowed to read the specific invoice.

In an IAM system, access tokens help separate two activities:

- **Issuing tokens:** the authorization server evaluates the client, authorization basis, and policy before issuing a token.
- **Using tokens:** the resource server verifies the token and enforces access control when receiving requests.

An access token is not a user's password. Nor is it implicitly a complete identity profile, a browser login session, or proof that the token holder may operate on all data in the system.

## 2. Which Components Does an Access Token Pass Through?

| Component | Role regarding the access token |
|---|---|
| Authorization server | Issues the token after authorization conditions are met |
| Client | Receives, protects, and sends the token to permitted resources |
| Resource server | Verifies the token and decides whether to process the request |
| Resource owner | In user-involved flows, the entity with authority to grant access to the resource |

Simplified usage flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization server
    participant RS as Resource server
    C->>AS: Request token using appropriate grant
    AS->>AS: Validate grant, client, and policy
    AS-->>C: Access token and related metadata
    C->>RS: API request with access token
    RS->>RS: Verify token and check permissions
    RS-->>C: Permitted data or denial response
```

The diagram omits grant-specific steps. For example, Authorization Code adds user interaction and a code exchange step, whereas client credentials relies on application identity without a user signing in.

## 3. Whose Permissions Does the Token Represent?

Do not assume every access token represents a human user.

### 3.1. Tokens in User-Involved Flows

A client may receive a token based on permissions granted to the client by a user or organizational policy. When processing the token, the API may need to know both the user subject and the acting application.

For example, user Lan allows the expense application to read invoices. The fact that Lan has permission to edit invoices does not mean the application can edit them if the token was only granted read scope.

### 3.2. Tokens for Applications or Workloads

A synchronization service may use client credentials to obtain a token for reading a product catalog. In this case, the token represents the application's permissions or workload identity; it should not be artificially attributed to a fictional user.

How the subject, client, and attributes are represented depends on the system's token profile. One must not infer the subject type solely from a custom field name or from the fact that the token has a JWT structure.

### 3.3. Effective Permission Is the Intersection of Multiple Limits

A useful way to visualize it is:

```text
Effective permission of a request
    is constrained by permissions granted in the token
    and the token's target resource
    and the API's active policy
    and permissions on the specific object
    and the relevant user, client, or workload context.
```

This is a reasoning model, not a calculation that every IAM product implements identically.

## 4. Distinguishing Access Tokens from Other Artifacts

| Artifact | Primary purpose | Recipient in the corresponding flow |
|---|---|---|
| Authorization code | Temporary value for the client to exchange for tokens | Token endpoint |
| Access token | Requests access to protected resources | Resource server |
| Refresh token | Requests issuance of new access tokens when eligible | Token endpoint |
| ID token | Conveys user authentication information per OIDC | Client acting as relying party |
| Session cookie | Binds browser to a session of an application or service | The system managing that session |

An ID token with a valid signature does not thereby become an access token for an API. The ID token's audience is typically tied to the client receiving the login result, whereas an access token must match the resource being called.

Similarly, a refresh token must not be sent to a business API instead of an access token. Each artifact has its own purpose, intended recipient, and protection requirements.

## 5. Formats: Opaque Tokens and JWTs

### 5.1. Opaque Access Tokens

An opaque token is a value where the consumer does not rely on reading its internal structure to understand permissions. Illustrative example:

```text
ACCESS_TOKEN_OPAQUE_VALUE
```

The string above is only a placeholder, not a template for generating real tokens. Real tokens must be issued using a mechanism with suitable unpredictability and security.

A resource server can verify opaque tokens through introspection or a lookup mechanism designed by the system. An introspection response may contain an `active` status and fields such as scope, client, subject, or expiration depending on the deployment.

The resource server does not merely check `active: true` and ignore all remaining conditions. It must still ensure the token matches the resource being served and the requested permissions. The introspection endpoint must also be protected; not everyone who knows a token should be able to read its metadata.

### 5.2. JWT Access Tokens

A JWT can carry claims for the resource server to verify according to an agreed profile. A signed JWT typically has three dot-separated parts:

```text
BASE64URL_HEADER.BASE64URL_PAYLOAD.BASE64URL_SIGNATURE
```

Not every JWT is an access token, and not every access token is a JWT.

Illustrative payload example for a JWT access token profile:

```json
{
  "iss": "https://identity.example",
  "sub": "user-1842",
  "aud": "https://api.example/invoices",
  "client_id": "expense-web",
  "scope": "invoices.read",
  "iat": 1800000000,
  "exp": 1800000600,
  "jti": "token-example-001",
  "tenant_id": "tenant-a"
}
```

The values above are example data. Required claim names, data types, and exact semantics must follow the token profile applied by the authorization server and resource server; do not treat this payload as a universal schema for all access tokens. `tenant_id` is a custom claim in the example.

| Claim | Common meaning | What to avoid |
|---|---|---|
| `iss` | Token issuer | Trusting any issuer appearing in the payload |
| `sub` | Token subject within issuer context | Assuming it is always a user or always an email |
| `aud` | Token target audience | Accepting a token intended for another API |
| `scope` | Granted permission scopes per usage profile | Equating scope with all permissions on all objects |
| `exp` | Expiration timestamp | Checking only the signature and ignoring expiration |
| `iat` | Issuance timestamp | Inferring expiration solely from issuance time |
| `jti` | Token identifier per usage profile | Assuming having a `jti` automatically prevents replay |

Base64url decoding only makes the data readable; it does not verify the signature. In addition, a signed-only JWT does not hide its payload. Do not place passwords, secrets, or unnecessary sensitive information into the payload assuming recipients cannot read it.

### 5.3. Format Does Not Determine the Entire Operational Model

| Aspect | Opaque token | Signed JWT access token |
|---|---|---|
| Does the caller need to understand contents? | Usually not | Clients also usually do not need to depend on payload |
| Verification at API | Possible via introspection or lookup | Can be verified locally with trusted keys |
| Status changes after issuance | Depends on lookup mechanism and cache | Depends on lifetime and supplementary status update mechanisms |
| Information exposure to holder | Depends on value and lookup access | Payload is readable if the token is only signed |
| Dependency on token issuer at API call time | Depends on verification design | Can be reduced via local verification and key caching |

A system can still introspect JWTs or cache introspection results for opaque tokens. Therefore, conclusions about revocation or availability should not be drawn solely from format.

## 6. Bearer Tokens and Sender-Constrained Tokens

### 6.1. Bearer Tokens

With a bearer token, any party holding the token can use it under conditions accepted by the resource server, without proving possession of a private key corresponding to the token.

This turns a stolen token into a replayable credential. TLS protects transmission over the connection, yet does not prevent every situation where a token leaks from logs, browsers, application memory, or observability systems.

### 6.2. Sender-Constrained Tokens

Some deployments bind a token to a key or certificate of the sender, such as through DPoP or mTLS. The resource server must verify both the token and the corresponding proof per the applied mechanism.

This binding can limit the usefulness of an isolated stolen token. However, it does not automatically solve client compromise or cases where the client's key is also leaked. Do not mechanically apply bearer token sending and verification rules to every token type.

## 7. Sending Access Tokens to an API

With bearer tokens, the common way to send them is the `Authorization` header:

```http
GET /invoices/INV-001 HTTP/1.1
Host: api.example
Authorization: Bearer ACCESS_TOKEN_VALUE
Accept: application/json
```

`ACCESS_TOKEN_VALUE` is only a placeholder. Actual requests must be transmitted over an appropriately protected connection, normally HTTPS with proper certificate verification.

Do not place access tokens in URLs as a default integration approach. URLs can appear in browser history, server logs, proxies, analytics tools, and other intermediary systems.

The client must send tokens only to the exact configured resource. When following redirects or calling a URL provided by external data, do not automatically forward headers carrying tokens to another host.

## 8. What Does the Resource Server Need to Verify?

Token verification and business authorization checks are two related but distinct layers.

### 8.1. Verify Token Per Trust Contract

For JWT access tokens, the resource server typically needs to:

1. Accept the right token type and configured profile.
2. Check the algorithm against an allowlist rather than trusting an algorithm proposed by the token itself.
3. Verify the signature using keys obtained from the issuer's trusted source.
4. Verify `iss` belongs to an accepted issuer.
5. Verify `aud` contains the recipient expected by the API per the applicable profile.
6. Check `exp`, `nbf` when present, and other required time constraints, with clearly bounded clock skew.
7. Check required claims, status, or sender constraints if required by the mechanism in use.

Do not download keys from an arbitrary URL merely because the token contains that URL. `kid` is only a key-selection hint within an already-trusted context, not a basis for trusting a new issuer or key source.

With opaque tokens, the resource server performs the corresponding verification mechanism, checking status and required attributes from a trusted result. If caching is used, cache TTL affects the freshness of token status.

### 8.2. Check Permissions on the Actual Request

After the token is accepted, the API still needs to consider:

- Does the scope allow the type of operation being requested?
- Does the subject have permission on the specific record?
- Does the data belong to the right tenant?
- Do RBAC, ABAC, or business policies permit it?
- Does the current context satisfy any additional conditions?

For example, Lan's token has scope `invoices.read` and belongs to `tenant-a`. A request to read an invoice of `tenant-b` must be denied if Lan lacks appropriate permission, even though the token has a valid signature and is unexpired.

Pseudocode showing processing order:

```text
token = extractAuthorizationCredential(request)
context = verifyTokenUsingConfiguredTrust(token)

requireScope(context, "invoices.read")
invoice = loadInvoice(request.invoiceId)
requireAllowedTenant(context, invoice)
requireBusinessPermission(context, "read", invoice)

return allowedInvoiceFields(invoice)
```

This is pseudocode about responsibilities, not a complete token verifier. Applications should use verification components suited to their platform and token profile rather than hand-writing JWT checkers using string splitting.

### 8.3. Distinguishing Token Errors from Insufficient Permissions

An invalid bearer token response may look like:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

If the token is accepted but lacks the required scope, a bearer-mechanism response may be:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="invoices.read"
```

Returned details also depend on the protocol profile and API policy. Do not include tokens, secrets, or sensitive internal details in error messages. Clients should also not treat every `403` error as a sign to refresh the token; the error may stem from insufficient business permissions or a tenant mismatch.

## 9. Lifetime and Lifecycle of Access Tokens

### 9.1. Receiving the Token

An illustrative token response:

```json
{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "invoices.read"
}
```

`expires_in` expresses the lifetime in seconds starting from when the response was generated. The number 600 is only an example; there is no single lifetime suitable for every API or every risk level.

Clients need to pay attention to the scopes actually granted and the token type. Do not assume a response always includes a refresh token or that tokens always have the same format across environments.

### 9.2. Usage and Expiration

Short lifetimes can narrow the window for using a stolen token, yet also increase token re-issuance demand and operational dependency. Long lifetimes reduce re-issuances but can prolong the impact of compromised credentials or changed permissions.

Clients may proactively request a new token before expiration with a reasonable buffer. However, the decision to accept a token still belongs to the resource server; client clocks and caches do not replace API-side checks.

### 9.3. Obtaining a New Token

If a refresh token exists and policy permits, the client uses it at the token endpoint to request a new access token. If no refresh token exists, the application re-runs an appropriate flow; workloads can request new tokens using their own credentials.

Do not extend lifetime by modifying the `exp` claim on the client. That operation breaks token integrity and does not produce a valid token.

When multiple concurrent requests detect an expired token, the client must coordinate re-issuance to avoid triggering competing refreshes, especially when the system uses refresh token rotation.

### 9.4. Revocation and Permission Changes

Issued tokens do not necessarily reflect every subsequent change immediately. For instance, a role claim inside a JWT may still carry the value at issuance time even though the user just had that role removed.

If an API only verifies JWTs locally, the token may continue to be accepted until expiration, unless supplementary status or policy check mechanisms exist. Online introspection also has update latency if the resource server uses caching.

Therefore, when designing permission lifecycles, clearly define:

- Which events must prevent issuing new tokens.
- Which events must invalidate already-issued tokens.
- How much revocation latency the system accepts.
- Which APIs need fresher policy or status checks.

Signing out of an application, ending an SSO session, and revoking an access token are distinct actions. Do not treat one action as implicit proof that all the remaining actions have occurred.

## 10. Protecting Tokens at Clients and Infrastructure

### 10.1. Do Not Let Tokens Become Ordinary Observability Data

Access tokens must be treated as credentials. Places that can expose tokens include HTTP logs, distributed traces, error reporting tools, screenshots, and command history.

Headers or fields containing tokens must be redacted at all relevant layers, including clients, gateways, proxies, and backends. Masking at only one layer does not guarantee other layers are not recording the original value.

For tracing, use a transaction correlation ID or a suitably designed token identifier. Logging the entire token is unnecessary to know a request was rejected as expired.

### 10.2. Choose Storage Suited to the Application Type

Backend applications need to restrict storage locations, access permissions, and token retention duration. Native applications need to use platform-appropriate credential protection mechanisms instead of writing tokens to world-readable files.

In a browser, storing tokens where JavaScript can read them increases the risk of extraction upon XSS. Keeping them in memory also does not prevent malicious script running inside the application from using the token or performing actions on the user's behalf.

A backend-for-frontend architecture can keep access tokens on the server side and use a session cookie for the browser. An `HttpOnly` cookie restricts JavaScript from directly reading the cookie value, yet does not by itself prevent XSS script from making requests within the session. Cookies also need attributes like `Secure`, `SameSite`, and CSRF defenses suited to the application flow.

No single storage choice eliminates every risk. Storage choices must align with the threat model, session management, and the application's XSS and CSRF defenses.

### 10.3. Limit Permissions and Scope of Use

Request only scopes needed for the current task. Do not ask for write permissions merely because they might be needed in the future, and do not use one broadly privileged token for every service.

When service A calls service B, do not automatically forward an externally received token if the token was not issued for B or the delegation model does not allow it. The system may need separate workload credentials or an explicitly designed delegation/token exchange mechanism.

## 11. Common Misconceptions and Mistakes

| Misconception or mistake | Problem | Proper handling |
|---|---|---|
| A readable token is a verified token | Decoding does not check signature or issuer | Verify per trust contract before using claims |
| A JWT with a valid signature works at any API | Token may be intended for another audience | Verify configured audience and issuer |
| Having read scope allows reading every record | Missing object-level and tenant checks | Enforce business permissions after token checks |
| An access token always represents a user | Ignores application or workload identities | Determine subject by grant and token profile |
| An access token is an ID token | Confuses purpose and target recipient | Separate OIDC login handling from API access |
| Having `jti` prevents replay | Identifier does not create anti-replay on its own | Apply appropriate mechanisms if replay prevention is required |
| Revoking a refresh token invalidates access tokens immediately | Ignores already-issued tokens and caches | Explicitly design and verify access token revocation mechanisms |
| Refreshing on any permission error | Creates token request loops without fixing root cause | Distinguish expired tokens from missing scope or business permissions |
| Storing a token in another JWT payload encrypts it | Adding an encoding layer does not provide confidentiality | Use genuinely appropriate data protection mechanisms |

## 12. IAM Scenario: Employee Has Invoice Read Permission Revoked

Lan is issued a 10-minute access token with scope `invoices.read` to use the expense application. Two minutes later, an administrator revokes Lan's permission to read invoices.

If the API only verifies the token's signature, issuer, audience, and expiration, the old token may still pass the token verification layer for the remaining eight minutes. That does not mean the API must allow reading: if the API checks current permissions at the business step, it can deny the request immediately under the new state.

If permissions are decided purely from claims at issuance time, the system must accept this window or address it with an appropriate revocation design. Preventing the refresh token from issuing more access tokens solves only part of the lifecycle.

To evaluate the design, ask: where is the old token still accepted, at what point does the API check permissions, how long do caches live, and to which components are revocation events propagated? Those answers determine the actual effectiveness of permission revocation in IAM.

Access tokens work well when permissions are clearly bounded at issuance, credentials are protected during use, and the resource server enforces full policies on every request.
