# Resource Server

In OAuth, a **resource server** is the system that provides protected resources and accepts access tokens to decide whether to allow an access request. In practice, this is typically an API such as a user profile API, orders API, or documents API.

For example, a task management application is permitted by the user to read documents. The application calls the documents API with an access token. The documents API is the resource server: it must verify that the token is intended for it, is still valid, and has appropriate permissions before returning data. The fact that the application signed in successfully does not replace checks at the API.

This lesson focuses on the resource server's boundary of responsibility in IAM: identifying access rights from a token, verifying presented evidence, and applying policies on specific resources.

## 1. Where Does the Resource Server Sit in the System?

An OAuth system typically has the following roles:

| Role | Primary responsibility | Example |
| --- | --- | --- |
| Resource owner | Entity with authority to grant access to resources in the appropriate context | User allowing an app to read their personal calendar |
| Client | Requests authorization and uses access tokens to call resources | Calendar management web application |
| Authorization server | Authenticates the client when needed, processes authorization, and issues tokens | IAM service that issues tokens |
| Resource server | Receives API requests, verifies tokens, and enforces permissions on resources | Calendar API |

These roles are a separation of protocol responsibilities, not necessarily four separate servers. One IAM product may deploy multiple roles within the same system, yet the responsibility of issuing tokens and the responsibility of protecting resources still need to be distinguished.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization server
    participant R as Resource server
    C->>A: Request token using appropriate grant
    A-->>C: Access token
    C->>R: Call API with access token
    R->>R: Verify token and resource policy
    R-->>C: Data or access error
```

This is a simplified diagram. Steps for user sign-in, consenting to permissions, exchanging an authorization code, or authenticating the client depend on the flow and are not fully depicted here.

A resource server normally does not receive the user's password to re-verify on every API call. It relies on the trust mechanism established with the authorization server and the access token verification mechanism.

## 2. What Does a Resource Server Protect?

A resource is not just a database record. It can be:

- Profiles, documents, photos, or personal data.
- Actions such as creating orders, approving expenses, changing permissions, or deleting accounts.
- A dataset returned via search, reporting, or export.
- A system capability such as running background jobs or managing configuration.

The API must protect both the operation and the affected data. A token with invoice read permission does not mean permission to read every customer's invoices.

Suppose an API has two endpoints:

```http
GET /api/invoices/inv-204
POST /api/invoices/inv-204/approve
```

Both endpoints may access the same invoice while requiring different permissions:

| Request | Illustrative condition |
| --- | --- |
| Read invoice | Token intended for Invoice API, has read scope, subject is allowed to read this invoice |
| Approve invoice | Token intended for Invoice API, has approve scope, subject has appropriate role and satisfies approval policy |

Checking only "valid token" on both endpoints leaves authorization incomplete.

## 3. Access Token Is an Input, Not the Final Decision

A client typically presents a bearer access token via a header:

```http
GET /api/invoices/inv-204 HTTP/1.1
Host: invoices.example.test
Authorization: Bearer <access-token>
```

With a bearer token, any party possessing the token can exercise the permissions it represents unless additional binding mechanisms are used. Therefore, tokens must be protected in transit, at rest, and when appearing in observability systems.

The resource server must distinguish three questions:

1. **Is this token accepted?** Check issuer, integrity or introspection result, expiration, and intended audience.
2. **What types of actions does this token allow?** Read scopes, permissions, or authorization details per the contract with the authorization server.
3. **Is this request permitted on this specific resource?** Apply tenant, owner, role, and business condition checks.

A token with a valid signature may still be intended for a different API. A token intended for the right API may still lack the required scope. A token with the right scope may still be rejected when accessing a resource outside the subject's tenant.

### The Subject Is Not Always a User

In user-involved flows, an access token may represent delegated permissions associated with a user. In flows such as client credentials, the token is typically tied to a client or workload and does not represent a signed-in user.

The resource server needs to understand the identity model published by the issuer. Do not assume every `sub` value is a user account ID, or that having a client ID tells you which user performed the action.

## 4. Access Tokens Can Be JWTs or Opaque Tokens

OAuth does not mandate that every access token be a JWT. The resource server must know how to verify tokens according to the system's trust configuration.

| Characteristic | JWT access token | Opaque access token |
| --- | --- | --- |
| View from resource server | Has structure and readable claims | String whose contents must not be inferred locally |
| Common verification method | Verify signature and claims per chosen profile | Call introspection or verification mechanism provided by the issuer |
| Per-request network dependency | Can be verified locally once keys and configuration are present | Typically requires lookup, optionally cached per policy |
| Early revocation | Not automatically detected solely via signature and time checks | May be reflected via lookup status, depending on system and cache |
| What to avoid | Merely decoding payload and trusting claims | Inferring a token is valid because the string has a certain length or shape |

These are common implementation patterns, not absolute boundaries. A JWT can also be introspected; a system using opaque tokens may offer another internal lookup mechanism. The API must follow the issuer's token contract.

## 5. Verifying JWT Access Tokens

A JWT can typically have its header and payload decoded without a secret key. **Reading claims does not prove the token is trustworthy.**

Suppose an illustrative token payload is:

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-184",
  "aud": "invoice-api",
  "exp": 1900000000,
  "scope": "invoice:read",
  "tenant_id": "tenant-a"
}
```

`tenant_id` here is a custom claim of the illustrative system, not a universal mandatory OAuth claim. Claim names, scope structure, and the meaning of subject must be agreed upon between the issuer and the API.

A verification process typically includes the following steps.

### 5.1. Verify Signature Using Configured Trust Mechanism

The resource server must:

- Accept only configured issuers.
- Accept only permitted algorithms per the token contract.
- Select verification keys from the issuer's trusted key source.
- Reject tokens that fail signature verification.

Do not take an algorithm or key download address self-declared by the token as the sole source of trust. In particular, do not download a key from an arbitrary URL inside the token and use that key to conclude the token is valid.

When using a public key set and `kid`, the `kid` value only helps select a key from the trusted key set. It does not by itself prove that the key or issuer is valid.

### 5.2. Verify Issuer

The `iss` claim must match the issuer accepted by the API per configuration.

A system with staging and production environments must prevent production APIs from accepting tokens from a staging issuer merely because both use a similar JWT format.

In a system accepting multiple issuers, configuration must explicitly specify which issuers are permitted, which keys belong to which issuer, and how identities are mapped accordingly. Do not use one shared key list to bypass issuer boundaries.

### 5.3. Verify Audience

The `aud` claim identifies the target audience for which the token is intended. The resource server must confirm that the token was issued for its API under the agreed audience convention.

Example:

```text
Token A: aud = invoice-api
Token B: aud = profile-api
```

Invoice API must not accept Token B merely because its signature is valid and it has not expired.

Client ID and API audience are two different concepts. A client being allowed to call an API does not make every token issued to that client valid at the API.

Some tokens have multiple audiences; the API needs a verification mechanism that properly supports that structure and the chosen issuance policy, rather than performing arbitrary string comparisons.

### 5.4. Verify Time and Profile Requirements

The resource server must check expiration and related time conditions per the token profile, such as:

- `exp`: expiration time.
- `nbf`: not-before time when the token becomes accepted, if present.
- Other required claims and token-type identification rules per the configured profile.

A small clock skew may be allowed per operational policy. Do not widen skew to the point that long-expired tokens are still accepted.

A signature does not replace time checks. Unverified claims must also not be used to establish an identity or authorize a request.

### 5.5. Build Security Context After Verification

Only after the token passes checks should middleware construct a context such as:

```text
issuer
subject
client identity, if present and well-defined
mapped scopes or permissions
verified tenant context
token expiry
```

This context helps the business layer check permissions. It should not pass the entire raw token through every layer or automatically turn every claim into administrative rights.

## 6. Verifying Opaque Tokens via Introspection

With opaque tokens, an API usually lacks self-contained data for local verification. The resource server can call the token introspection endpoint provided by the authorization server.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource server
    participant A as Authorization server
    C->>R: Request with opaque access token
    R->>A: Introspection over protected channel
    A-->>R: Token status and metadata
    R->>R: Check permissions and resource
    R-->>C: Result
```

An illustrative response:

```json
{
  "active": true,
  "sub": "user-184",
  "client_id": "expense-web",
  "scope": "invoice:read",
  "aud": "invoice-api",
  "exp": 1900000000
}
```

The resource server must follow these principles:

1. Use the exact introspection endpoint configured as trusted.
2. Protect the connection and authenticate the resource server per the endpoint's required mechanism.
3. Only continue processing the token when the response indicates the token is active.
4. Check that the token applies to the API and current request per metadata and issuer contract.
5. Check resource permissions after the token verification step.

`active: true` does not automatically mean "allowed to call every endpoint". Returned metadata depends on the authorization server and the introspection caller's permissions. If information needed to guarantee an access condition is missing, the API must not assume that condition is met.

### Introspection Timeouts and Caching

If introspection times out or errors, the resource server must not assume the token is valid. The request must not be authorized when the API lacks sufficient evidence to accept the token; external error codes should reflect an appropriate error type, such as a dependency error, rather than always asserting the token is definitely invalid.

Caching introspection results reduces latency but introduces a trade-off: status changes or token revocations may not be recognized by the API until the cache expires.

Cache duration must match token lifetime, revocation requirements, and API sensitivity. Do not cache an active response indefinitely, and do not continue using an expired result merely to maintain availability.

## 7. Authorization After the Token Is Valid

A clean design typically places token verification in a shared security layer and resource checks close to the business layer.

For example, the Invoice API has the policy:

```text
GET /invoices/{invoiceId}

Allow when simultaneously:
- Token is valid and intended for invoice-api.
- Has scope invoice:read.
- Subject belongs to the invoice's tenant.
- Subject is the owner or has permission to read others' invoices.
```

The following pseudocode illustrates the order of responsibilities, not a snippet to copy and run directly:

```text
handleGetInvoice(request):
    principal = verifyAccessToken(request.authorizationHeader)
    requireScope(principal, "invoice:read")

    invoice = findInvoiceWithinAuthorizedTenant(
        principal.tenantId,
        request.invoiceId
    )

    if invoice does not exist:
        return notFoundAccordingToApiPolicy()

    requireInvoiceReadPermission(principal, invoice)
    return mapToAllowedInvoiceFields(principal, invoice)
```

Key points to note:

- The tenant used to scope queries must originate from the verified context and system policy.
- If the request contains a tenant ID in the URL or header, the API must verify the subject is allowed to work with that tenant.
- Do not use a client-supplied tenant header to override the tenant in the security context.
- Unpredictable resource IDs do not replace ownership or access permission checks.
- Permission to read a record does not necessarily include permission to read all data fields.
- For write operations, check permissions on the action and resource state before modifying data.

For example, employee A has the `invoice:read` scope but modifies the ID in the URL to retrieve employee B's invoice. If the API only checks the scope, unauthorized object-level access can still occur. Scope checks and invoice-level permission checks complement each other.

## 8. Resource Server and OpenID Connect

OpenID Connect adds a user identification layer on top of OAuth. In this architecture, a client may receive both an ID token and an access token, yet the two token types serve different purposes.

| Token type | API-related purpose |
| --- | --- |
| Access token | Presented by the client to access the resource server within granted permissions |
| ID token | Provides the OIDC client with information about the authentication event and user per OIDC |

An API should not accept an ID token in place of an access token. An ID token typically has the OIDC client as its audience, not the resource API. If an API accepts any JWT signed by the issuer without distinguishing purpose and audience, it can accept the wrong token type.

A user signing in successfully at a client is not necessarily permitted to approve invoices. The authentication event answers a different question than business authorization at the resource server.

Similarly, an access token containing user claims does not automatically turn the API into an OIDC client. The resource server still needs to perform its resource-protection role according to the access token contract.

## 9. Returning Meaningful Errors

For APIs using bearer tokens, common cases include:

| Case | Response approach |
| --- | --- |
| No credentials on a resource requiring a token | Typically return 401 with an appropriate challenge |
| Expired token, invalid signature, wrong issuer, or wrong audience | Typically return 401 with an invalid token error |
| Valid token but missing required scope | Typically return 403 with an insufficient scope error |
| Valid token but object policy denies access | Typically return 403 or 404 per resource-disclosure minimization policy |
| Token verification mechanism has a dependency failure | Do not authorize; return an appropriate service error per API design |

Example of an invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="invoice-api", error="invalid_token"
```

Example of insufficient scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="invoice-api", error="insufficient_scope", scope="invoice:read"
```

When a request completely lacks credentials, the challenge does not need to disclose detailed token errors. Do not return raw tokens, keys, internal verification details, or sensitive data in error messages.

The resource server is not responsible for exchanging a refresh token to automatically fix every rejected request. Typically, the client works with the authorization server to obtain or refresh an access token under an allowed flow, and then sends a new request when appropriate.

## 10. Boundaries Frequently Implemented Incorrectly

### Checking Only at the API Gateway

A gateway can verify tokens and reject bad requests early. However, if the backend API remains directly reachable or trusts an identity header that can be spoofed, gateway checks can be bypassed.

A design must clearly specify:

- Which access paths to the API are allowed.
- Which component verifies the token.
- How identity is propagated between components.
- On what evidence the API trusts the intermediary component.
- Which component enforces permissions on business resources.

If the gateway passes identity down to the API, there must be a trusted channel, access controls, and mechanisms preventing clients from injecting that header themselves. Merely "having passed through the gateway" is insufficient if infrastructure does not enforce these conditions.

### Forwarding Tokens Automatically to Another API

Suppose Invoice API calls Storage API downstream. An access token with audience `invoice-api` is not implicitly suitable at Storage API.

Downstream calls must use a token authorized for the target API and an appropriate permission model. Depending on the architecture, that may be a workload token or an explicitly implemented delegation/token exchange mechanism. Do not widen audience validation just to make an existing token-forwarding flow work.

### Trusting Client-Asserted Claims

Clients may send fields like `role=admin`, `userId`, or `tenantId`. These fields are merely request data until the system validates them against trusted identity and policy.

Even claims inside a verified token need well-defined semantics. A role claim from an external issuer must not automatically map to internal administrative rights without an approved mapping policy.

### Treating Logout as Revoking All Permissions at the API

Signing out at the client does not guarantee an already-issued access token immediately loses validity at the resource server.

With locally verified JWTs, the API may continue accepting the token until expiration unless supplementary status or policy check mechanisms exist. Token lifetime, revocation, security events, and re-check policies must be designed alongside business requirements.

## 11. Operating a Resource Server

For long-term IAM control, APIs need observability and safe configuration changes:

- **Key rotation:** cache keys per policy, support the issuer's transition period, and control key reloading when encountering a new `kid`.
- **Time synchronization:** avoid clock drift causing valid tokens to be rejected or expired tokens to be accepted.
- **Token processing limits:** limit header sizes and parsing costs to reduce abuse risk.
- **Secret protection:** do not log raw access tokens, refresh tokens, or Authorization headers.
- **Auditing:** log allow or deny decisions with appropriate subject identifier, action type, resource, and correlation ID; protect personal data in logs.
- **Error monitoring:** distinguish token errors from scope errors, resource policy errors, and introspection failures to diagnose root causes accurately.
- **Permission change management:** identify which permissions live in tokens and which must be checked from current sources when business requires rapid revocation.

Standard signed JWTs do not encrypt the payload. Therefore, do not place passwords or secrets inside claims merely because the token is signed.

## 12. Complete Scenario

An expense system has client `expense-web`, an authorization server, and Invoice API.

User An is issued an access token:

```text
issuer: https://identity.example.test
audience: invoice-api
subject: user-an
scope: invoice:read
tenant: company-a
```

The following requests have different outcomes:

| Request | Illustrative decision | Reason |
| --- | --- | --- |
| Read An's invoice in company-a | Allow if data policy allows | Token and object permissions match |
| Approve invoice | Deny | Token lacks approval scope; also requires corresponding business permission |
| Read invoice belonging to company-b | Deny or do not disclose existence | Crosses tenant boundary |
| Call Profile API with the above token | Profile API denies | Audience is not intended for Profile API |
| Use token after expiration time | Deny | Token is no longer temporally valid |
| Use login ID token instead of access token | Deny per access token verification policy | Wrong token purpose or audience |

This scenario illustrates the resource server's core responsibility: establishing a chain of trust from the token to the identity or delegated permissions, and then checking those permissions against the actual action and resource. An API only fulfills this role when both token verification and business authorization are enforced at the appropriate access boundary.
