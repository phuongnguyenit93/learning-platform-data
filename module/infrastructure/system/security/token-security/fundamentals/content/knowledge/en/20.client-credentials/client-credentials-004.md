# Service identity without end user

In microservices architectures, not every API call starts from a logged-in user. A service may need to fetch inventory data periodically, execute background tasks, synchronize reports, or call another internal service **using that service's own identity**. The OAuth 2.0 **Client Credentials Grant** is designed for scenarios where a client accesses resources **within the client's own permissions** or under an authorization arrangement representable by the client's identity itself — **without needing an end user at token issuance time**.

For example: `billing-worker` calls `invoice-api` to retrieve due invoices. The authorization server (AS) authenticates `billing-worker` as **a registered client**, checks which grants and scopes it is allowed to use, and issues an **access token** intended for `invoice-api`. The resource server (RS) verifies the token and policy before returning data. The token does not claim a specific employee logged in merely because the request was initiated by an automated program.

**Model to remember:**

```text
No interactive end user

billing-worker --(client authentication)--> Authorization Server
                                               |
                          check client, grant, scope, resource
                                               |
                                               v
                           access token for invoice-api
                                               |
                                               v
billing-worker --(Bearer access token)--> invoice-api
                                               |
                                  check token + API policy
                                               |
                                               v
                                         Allow or deny
```

**Core point:** a `client_credentials` access token represents a **service principal / workload identity under the AS's model**, and does not automatically represent user A or user B. When an API needs to know **which end user** authorized an operation, an appropriate delegation mechanism must be used; **never inject an arbitrary `sub=user-123` or `user_id`** into a service token to fabricate permissions on a user's behalf.

This lesson belongs to the **Client credentials** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module: exploring trust models and token lifecycles for JWT/opaque tokens, access/refresh tokens, authentication, authorization, and OAuth 2.0/OIDC; issuance, claim verification, scope, audience, storage, revocation, and preventing token theft/replay. The focus is **service identity without an end user**, trust boundaries, and issuing and using access tokens *machine-to-machine* (M2M).

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain when to use the **Client Credentials Grant** and why this flow **does not require user-agent redirects, authorization codes, or user login**.
2. Distinguish **OAuth client identity**, **service principal**, **workload identity**, **end-user identity**, and **authorization grant**.
3. Describe how a client sends **POST `application/x-www-form-urlencoded` UTF-8** to the token endpoint, authenticates using the method registered with the AS, and receives an access token.
4. Distinguish `client_id`, client secret/private key/certificate, `sub`, `client_id` claims, scope, audience, and business permissions.
5. Explain why a `client_credentials` access token may be **JWT** or **opaque**, and why the API must verify the exact token type, issuer, audience, expiration, and authorization policy.
6. Design least privilege for service-to-service calls, especially in multi-tenant environments and sensitive operations.
7. Use Java/Spring Security OAuth2 Client and Resource Server examples to perform/verify service calls in the proper roles.
8. Distinguish a service token from a **user-delegated token**, OAuth Token Exchange, and **on-behalf-of** cases.
9. Protect and rotate client credentials, access tokens, logs, and token caches; handle AS/RS errors and key compromises.
10. Build a test matrix against identity confusion, token substitution, wrong audience, scope escalation, and replay.

## 2. The four OAuth 2.0 roles in an M2M scenario

OAuth 2.0 defines four roles; not every role appears as a **distinct human being** in the Client Credentials Grant.

| Role | In a user-facing flow | In Client Credentials M2M |
| --- | --- | --- |
| **Resource owner** | May be a user controlling personal data | May be the organization/system owning the resource; no interactive user required |
| **Client** | Web/mobile app acting on behalf of a user per grant | **Service or job** requesting an access token under its own permissions |
| **Authorization server (AS)** | Handles authentication/consent/grant and issues tokens | **Authenticates client** and checks service principal policies before issuing tokens |
| **Resource server (RS)** | API receiving access tokens and checking permissions | API checking M2M token, service permissions, and resource policies |

**There is no interactive user consent prompt in a typical Client Credentials flow.** Instead, an administrator, provisioning pipeline, or trust policy pre-defines which clients may call which APIs, which scopes/resources, environment boundaries, and security conditions. The AS must never automatically grant all scopes merely because the client proved its identity.

### 2.1. No browser redirect or PKCE authorization code

The Client Credentials Grant does not rely on an **authorization code** delivered via a browser. Consequently, this flow typically has:

- **No `/authorize` via a user-agent**.
- **No `redirect_uri`, `state`, `code_verifier`, or `code_challenge`**.
- **No end-user login/interactive consent step within the token request transaction**.
- **No OIDC `nonce` for an ID token merely to prove a user logged in**.

PKCE protects the **Authorization Code Flow**, not a technique tacked onto Client Credentials to replace client authentication. Security in M2M comes from **appropriate client authentication, least-privilege permissions, audience/scope verification, secure credential storage, and revocation capabilities**.

### 2.2. Appropriate tasks

- Scheduled worker `billing-worker` accessing `invoice-api` with `invoices:read` scope.
- Service `inventory-sync` updating stock on `catalog-api` under workload permissions.
- CI/CD bot granted bounded permissions to publish artifacts to a deployment API.
- Reconciliation job running on a schedule and calling APIs per organizational policy.
- Observability service requesting telemetry from an API authorized for its client.

**Inappropriate** when a request actually requires authorization **under an end user's identity/context** yet a developer wants to "skip login for convenience." Reading personal profiles or initiating financial transactions for a user generally requires user-delegated authorization or a well-defined service delegation model, not just overly broad client credentials.

## 3. Service identity: "who is calling" and "on whose behalf" are two separate questions

In distributed systems, multiple layers of identity can exist:

1. **Workload/process identity:** the instance, pod, job, or service account executing code.
2. **OAuth client identity:** the `client_id` and credential/key/certificate registered at the AS.
3. **Service principal:** the permission subject that the AS/authorization policy associates with the OAuth client or workload.
4. **End-user identity:** an actual user account, present only when a trusted flow/source has authenticated and represented it accurately.
5. **Actor/delegation context:** in systems supporting delegation, a token may represent the user/actor per a thoroughly validated profile.

**These identities are not automatically identical.** A pod named `payments-worker-17` does not prove it is the OAuth client `payments-worker` without a trusted key/binding; a self-declared `client_id` in a request is not a credential either. An authenticated service **does not mean** it inherently carries the permissions of all users.

### 3.1. Example separating identity and authorization

```text
Authenticated client:
  client_id = reports-service

Issued access token:
  audience = analytics-api
  scopes = reports:aggregate
  token subject = service principal (per AS profile)

Not asserted:
  end_user = "Alice"
  user_consent = true
  owner_of_any_customer_record = reports-service
```

The `analytics-api` may let the service generate aggregate reports per policy. However, the API **must not infer** that `reports-service` owns all personal data or is permitted to modify any profile.

### 3.2. Authentication differs from authorization

- **Client authentication:** AS verifies the client actually holds an accepted credential/key/certificate.
- **Grant authorization:** AS decides whether the client may use `client_credentials` and request that scope/resource.
- **Token validation:** RS verifies the access token issued by a trusted AS for **the current RS**.
- **Resource authorization:** RS enforces policy on a specific operation/object, e.g., the service may only read one organization's data.

Even when the first three steps succeed, a transaction may still receive **403 Forbidden** because resource policy disallows it.

## 4. Full Client Credentials flow

```mermaid
sequenceDiagram
    participant S as billing-worker / OAuth Client
    participant AS as Authorization Server
    participant RS as invoice-api / Resource Server
    S->>AS: POST /token, grant_type=client_credentials + client auth
    AS->>AS: Authenticate client, check grant, scope, resource
    AS-->>S: JSON access_token, token_type, expires_in, scope
    S->>RS: GET /invoices/due + Authorization: Bearer access_token
    RS->>RS: Validate issuer, audience, expiry, token type, scope
    RS->>RS: Policy on account/tenant and resource
    RS-->>S: 200 data or 401/403
```

Basic flow:

1. **Provisioning:** the organization registers a client/service principal at the AS, granting `client_credentials` permission and appropriate scope/audience/tenant policies.
2. **Credential:** the service receives its secret/key/certificate via a secure management channel, never from public source code.
3. **Request:** the service sends a `POST` to the token endpoint over TLS with `grant_type=client_credentials` and **client authentication**.
4. **AS verification:** client identity, client status, permitted grant, permission to request scope/resource, rate limits, and mTLS/`private_key_jwt` conditions if applicable.
5. **AS issues token:** JWT or opaque access token containing audience/scope, issuer, expiry, and profile-appropriate metadata.
6. **Service calls RS:** sends the access token to the right API via `Authorization: Bearer` or a profile-mandated sender-constrained mechanism.
7. **RS decides:** processes the API call only when the token is valid **and** business policy permits it.
8. **Lifecycle:** the service may reuse a still-valid access token in a secure cache, requesting a new one when needed; client keys and tokens must be manageable and revocable.

No authorization code or mandatory refresh token exists in this flow. Every step involving credentials requires **TLS** and must never write raw tokens/secrets to logs.

## 5. Token request: `POST` form-urlencoded

Per **RFC 6749 §4.4**, the Client Credentials Grant sends a token request via **HTTP POST** with `grant_type=client_credentials` in **`application/x-www-form-urlencoded` UTF-8**.

Example with client authentication using HTTP Basic:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Authorization: Basic <CLIENT_AUTH_PLACEHOLDER>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=invoices%3Aread
```

`<CLIENT_AUTH_PLACEHOLDER>` is an illustrative value, **not a real credential**. For confidential clients using Basic, the header carries the client's identifier and secret encoded per OAuth rules; Base64 **is not security encryption**.

### 5.1. Key parameters

| Location | Field | Meaning |
| --- | --- | --- |
| HTTP method | `POST` | Token exchange; do not use GET to carry client secrets |
| Request header | `Content-Type: application/x-www-form-urlencoded` | Request body format, not JSON |
| Body | `grant_type=client_credentials` | Selects grant per RFC 6749 |
| Body | `scope` (optional) | Scope requested by client, **does not self-grant permissions** |
| Body | `resource` (if AS supports RFC 8707) | Intended resource server; AS must evaluate policy |
| Client authentication | Basic, `private_key_jwt`, mTLS... | Proves client identity per registration |

In a plain client credentials request, **do not send** user `username`/`password`, `authorization_code`, `code_verifier`, `redirect_uri`, or `refresh_token`. Those parameters belong to other flows/purposes.

### 5.2. Proper form encoding for scope

Example requesting two scopes:

```text
grant_type=client_credentials&scope=invoices%3Aread+invoices%3Aexport
```

After **a single UTF-8 form decode**, `scope` is:

```text
invoices:read invoices:export
```

Scopes in OAuth are typically space-separated. `+` in form encoding represents a space; if a real value contains `+`, it must be encoded as `%2B`. Never assemble bodies containing secrets using custom encoding hacks; use standard SDKs/form encoders.

### 5.3. Resource Indicator per RFC 8707

If the AS supports the `resource` parameter:

```text
grant_type=client_credentials
&scope=invoices%3Aread
&resource=https%3A%2F%2Fapi.example.test%2Finvoices
```

Line breaks are for readability only; the actual form is **a single string of `name=value` pairs joined by `&`**. Requesting `resource` **does not automatically create** an audience or permission. The AS must approve the resource and issue an appropriate token; the RS verifies `aud`/resource binding in the token or via introspection.

### 5.4. JSON is the token response format, not the request

An illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "FAKE_ACCESS_TOKEN_NOT_USABLE",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "invoices:read"
}
```

This is a **placeholder**, not a valid access token. `expires_in=600` is an example, **not a mandatory lifetime**. Actual lifetime is set by AS policy. The token may be JWT or opaque; the client **should not rely on decoding the access token to self-determine permissions** instead of using the token response/authorization contract.

### 5.5. Do not issue refresh tokens by default

**RFC 6749 §4.4.3 states that a refresh token SHOULD NOT be included in a Client Credentials Grant response.** That matches the fact that the service can **re-authenticate with its client credential** when needing a new access token, rather than using a refresh token representing a user session.

This is **SHOULD NOT**, not an assertion that no extension/provider in the world could ever issue a refresh token for client credentials. When an AS has special behavior, inspect the profile and threat model; **do not design M2M clients to depend on refresh tokens by default**.

## 6. Only eligible clients may use Client Credentials

Per RFC 6749, **the Client Credentials Grant is used by confidential clients**. A confidential client can protect its credentials or rely on an equivalent client authentication mechanism per profile.

### 6.1. Public clients cannot keep shared secrets

An SPA delivering JavaScript source to a browser, or a publicly distributed mobile app, cannot keep a `client_secret` embedded in its bundle as a secret known only to the app owner.

**Anti-pattern:**

```javascript
// WRONG: client secret is exposed to everyone downloading the app.
const clientId = "backend-service";
const clientSecret = "REPLACE_WITH_REAL_SECRET_IN_PRODUCTION";
fetch("https://id.example.test/oauth2/token", {
  method: "POST",
  body: "grant_type=client_credentials&client_secret=" + clientSecret
});
```

Anyone can inspect the bundle, proxy network requests, or decompile the app to extract the secret. CORS does not prove who is calling; the `Origin` header is not client authentication either.

**Right approach:** a backend/BFF or workload server holds credentials; when browser/mobile needs user-scoped permissions, use Authorization Code + PKCE, and/or have the backend enforce clear policies for permitted M2M tasks.

### 6.2. Do not use a service name as proof of identity

Example:

```text
client_id=orders-service
```

`client_id` is an **identifier** to select AS configuration. A request merely claiming `client_id` does not prove the sender is genuinely `orders-service`. Authentication requires a registered credential/key/certificate, or workload identity federation trusted by the AS per profile.

### 6.3. Cloud service accounts and OAuth client registration

A workload may be issued a **workload identity** or short-lived credential by its cloud platform. The AS can establish **federation** to accept assertions from a trusted platform and map them to a service principal, reducing reliance on static client secrets.

However, **service account names, Kubernetes service accounts, SPIFFE IDs, OAuth client IDs, and JWT `sub` values** are not by default interchangeable strings. The system must define and verify **configured identity mappings**, rather than matching names via raw strings.

## 7. Client authentication: comparing methods

The AS authenticates the **client** before deciding whether to issue an access token. Choices differ in operations and risk:

| Method | Proof | Characteristics/risks | Suitable when |
| --- | --- | --- | --- |
| **`client_secret_basic`** | Client ID + secret via HTTP Basic | Easy integration, though shared secret can be copied; must rotate and guard | Closed backend, controlled environment |
| **`client_secret_post`** | Secret in form body | Secret easily leaks if request body is logged; disfavored over Basic per RFC 6749 | Compatibility when supported and evaluated by AS |
| **`private_key_jwt`** | JWT assertion signed by client's private key | AS verifies public key; must manage `aud`, `exp`, `jti`, anti-replay | Service with strong signing key controls |
| **mTLS client authentication** | Client certificate in TLS | Can use PKI/certificate rotation; requires proper trust store/termination config | Services with certificate infrastructure |
| **Workload identity federation** | Assertion from a trusted workload identity provider | Fewer long-lived secrets, though trust config/audience/subject mapping must be tight | Cloud/Kubernetes or supporting infrastructure |

**DPoP** per RFC 9449 is typically used to prove key possession and **bind an access token to the sender**; it **should not by default be considered a replacement for client authentication** across all methods or profiles.

### 7.1. Client secret in HTTP Basic

Per OAuth 2.0 §2.3.1, when using HTTP Basic, client ID and client secret are **form-encoded** before joining as username/password for Base64 encoding. For secrets containing `:`, `+`, or special characters, use a **standards-compliant OAuth client library** instead of ad-hoc Basic concatenation.

```http
Authorization: Basic <BASE64_ENCODED_CLIENT_CREDENTIALS>
```

Never log this header. Base64 is only **encoding**; once TLS is decrypted and the header appears in logs, the secret can be recovered immediately.

### 7.2. `private_key_jwt`

Line-wrapped form example:

```text
grant_type=client_credentials
&client_id=billing-worker
&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=SIGNED_ASSERTION_TEST_ONLY
```

The AS must verify the assertion per profile and client registration, including:

- Signature using a key registered by the client and an allowed algorithm.
- `iss`, `sub`/client identity per profile.
- `aud` pointing to the exact AS/token endpoint per policy.
- `exp`/`iat`/`nbf` when applicable and assertion age limits.
- `jti` or appropriate replay protection, never accepting the same proof indefinitely.

**Never use a client assertion in place of an access token** to call `invoice-api`. This JWT assertion serves **client authentication at the AS**, not as an RS token by default.

### 7.3. mTLS

In an mTLS model, the client presents a certificate over TLS, and the AS verifies the trust chain/identity and maps it to the right OAuth client registration. **TLS-terminating proxies must preserve the trust boundary**; never let an external client send a header faking certificate identity and have the AS trust it.

mTLS can serve **client authentication** and/or **certificate-bound access tokens** per RFC 8705. The two functions must be configured and tested separately: a client authenticated via mTLS does not automatically mean every token is bound to the same certificate.

### 7.4. Do not mix methods to "strengthen authentication"

Do not send `client_secret_basic`, `client_secret_post`, and another assertion simultaneously in the same request unless the profile/AS explicitly defines a combination. OAuth 2.0 forbids clients from using multiple client authentication methods ambiguously in a single request. The AS must identify **one exact client** from trusted proof and reject invalid combinations.

## 8. How does the AS decide whether to authorize a service principal?

**Successful client authentication does not equal successful authorization.** The AS must check:

1. Client registration exists, is `ACTIVE`, and is permitted to use `client_credentials`.
2. Credential/key/certificate is valid and matches the declared client.
3. Client belongs to the right **tenant/environment** if required by policy; never use a production registration to request staging tokens or vice versa.
4. Requested scope is in the client's **scope allowlist**.
5. Requested resource/audience is a target the client is permitted to access.
6. Any organizational conditions: workload attestation, network policy, time/risk policy, token lifetime limits.
7. If issuing a sender-constrained token, the binding is attached to the right client/key.
8. Rate limits/token issuance audits are enforced without logging credentials.

### 8.1. Example issuance policy

```text
Client registration:
  client_id: billing-worker
  allowed_grants: [client_credentials]
  auth_method: private_key_jwt
  allowed_resources: [invoice-api]
  allowed_scopes: [invoices:read, invoices:mark-due]
  tenant_binding: tenant-acme
  max_access_token_lifetime: configured-short-ttl
```

Request:

```text
grant_type=client_credentials
scope=invoices:read invoices:delete
resource=payments-api
```

The AS must **reject** or downscope strictly per standards and policy — **never** grant `invoices:delete` or audience `payments-api` just because the client wrote them in the form.

### 8.2. Scope is not an immutable client "role"

`scope=invoices:read` in a token expresses a **permission scope granted to the token**; it does not automatically prove permission over every invoice of every tenant. The RS may also need:

```text
allow =
    token_is_valid
    AND token_aud == invoice-api
    AND scope_contains(invoices:read)
    AND client_is_allowed_for_tenant
    AND resource_ownership_policy_allows
```

**Least privilege model:** create **separate client registrations** for services, environments, and functions with different risk profiles. Never use one "super-client" with `admin:*` as a shared key across all microservices.

## 9. Access token claims: a service principal does not turn into an end user

An illustrative M2M JWT access token **describing the payload, not a real signed JWT**:

```json
{
  "iss": "https://id.example.test",
  "sub": "billing-worker",
  "aud": "invoice-api",
  "client_id": "billing-worker",
  "scope": "invoices:read",
  "iat": 1800000000,
  "exp": 1800000600,
  "jti": "example-token-identifier"
}
```

Values above are instructional examples only, especially the hypothetical dates/expiry. A real token must be signed/formatted by the AS per profile and validated by the RS. **Never copy/paste a JSON payload and call it an access token**.

### 9.1. Meaning of claims

| Claim/metadata | Meaning | What must NOT be inferred |
|---|---|---|
| `iss` | AS issuing the token | Does not prove the token is meant for every API of that issuer |
| `sub` | Subject per AS/token profile | Not a human end-user by default |
| `client_id` | OAuth client associated with the token if provided by profile | Does not automatically permit every operation of that client |
| `aud` | Intended recipient resource server | Must not be matched via substring/prefix |
| `scope` | Scopes granted to the access token | Does not automatically confer ownership of resources |
| `iat`/`nbf`/`exp` | Issued-at, not-before, and expiration times per applicable claim | Does not imply the token has not been revoked |
| `jti` | Token identifier when present | Not automatically an anti-replay nonce without state/policy |
| `cnf` | Confirmation/sender binding per profile when applicable | Never skip verifying the corresponding key/certificate proof |

**The RFC 9068 JWT access token profile** provides specific rules for `iss`, `sub`, `aud`, `exp`, `iat`, `jti`, `client_id`, and token type. In Client Credentials, **`sub` may represent the client/service subject** per profile, rather than a human. Whether `sub` equals `client_id` or represents an AS-defined identifier must be interpreted per the **agreed profile and issuer documentation**.

### 9.2. Do not use `sub` to fake a "user service"

Flawed model:

```text
Client credentials token:
  sub: user-123
  client_id: billing-worker
  scope: orders:write

API assumes:
  sub == user-123 => permitted to modify all of user-123's orders
```

If the token did not originate from a **verified user-authorized grant**, `sub=user-123` is an unsubstantiated claim and can cause **identity confusion**. Never "fabricate" a fake user inside an M2M token to bypass policies requiring user consent.

If the system has a dedicated **system account** as a permission principal, define it clearly as a **service/system principal**; never mix it with a real end user in audits and authorization.

### 9.3. OIDC ID tokens have no default role here

Client Credentials is an **OAuth 2.0 grant**; it does not by default create an end-user **OpenID Connect login** session. A token issued via client credentials is typically an **access token** for APIs, not an ID token proving a user logged in.

If a resource server accepts an OIDC **ID token** in place of an access token, that is a **token substitution/confusion** flaw. The RS must verify token type, audience, issuer, and applicable profile rules.

## 10. JWT vs opaque access tokens in M2M

The Client Credentials Grant does not mandate that the access token be a JWT. The AS can issue:

| Characteristic | JWT access token | Opaque/reference access token |
| --- | --- | --- |
| Format | Structured with claims, typically digitally signed JWS | Opaque string not carrying publicly readable claims |
| Verification at RS | Check signature, issuer, audience, expiry, type, scope... | Typically call introspection or query a trusted store |
| Revocation | May need denylist/session lookup or short TTL to block before `exp` | AS can return `active=false` via introspection |
| Exposure if logged | Both credential and readable claims exposed if JWS | Still a **credential** even though claims are unreadable |
| Caching | JWKS/token validation may be cached; revocation state may lag | Introspection metadata may be cached; revocation may lag |

**Do not let token format dictate permissions informally.** With JWTs, a valid signature does not replace audience/scope. With opaque tokens, `active=true` from introspection also does not replace **checking resource binding and policy**.

### 10.1. JWT access tokens must be intended for the exact API

Example:

```text
access_token:
  iss = https://id.example.test
  aud = invoice-api
  scope = invoices:read
  client_id = billing-worker
```

`invoice-api` may proceed to check read permissions. `payments-api` must **reject** this token on audience mismatch, even though both APIs share the issuer and run internally.

Audience checking may involve a **string or array** depending on format/profile; **exact membership** for the intended recipient must be matched. Never accept `aud.startsWith("invoice")` or `aud.contains("api")`.

### 10.2. Opaque tokens are not "safe to log"

An opaque bearer token does not expose readable claims directly, yet it remains an **access key**. Anyone holding the token can try calling the RS until it is rejected, expires, or sender binding blocks it. Never log `Authorization: Bearer ...` in gateways, apps, APMs, traces, metrics, or support tickets.

### 10.3. Sender-constrained tokens

mTLS certificate-bound tokens (RFC 8705) or DPoP-bound tokens (RFC 9449) can restrict simply **copying the token string** to call an API, provided the RS properly enforces proof of key possession.

However:

- A token having a `cnf` claim is not enough; the RS must verify the actual **sender proof/certificate**.
- Private keys/certificates can still be compromised, or the runtime environment hijacked.
- Not every token type and client supports sender constraints.
- Sender constraints do not allow escalating scope, skipping audience, or impersonating users.

## 11. Resource server: verifying service tokens and policies

When the RS receives:

```http
GET /v1/invoices/due HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_M2M_TEST_ONLY>
```

Typical verification layers:

1. **Transport:** TLS, Bearer header/DPoP/mTLS per profile; never accept tokens from query strings unless explicitly permitted.
2. **Token origin:** signature/JWKS and allowlisted algorithms for JWT, or trusted introspection for opaque tokens.
3. **Issuer:** `iss` is an AS trusted by the RS **for this API and environment**.
4. **Token type/profile:** RS accepts only the appropriate access token type; rejects ID tokens, refresh tokens, or client assertions.
5. **Lifetime:** `exp`, `nbf`, controlled clock skew; never accept indefinitely.
6. **Audience:** `aud` contains the **exact current resource server**.
7. **Scope/permissions:** token holds the required scope, e.g., `invoices:read`.
8. **Service principal policy:** which client/service is allowed to call the endpoint.
9. **Resource/tenant authorization:** is it permitted to read that tenant's invoices, given data state and active policies?
10. **Revocation and sender constraint** if required by the security contract.

**Critical authorization point:** if a service holds a token with `invoices:read` yet tries to fetch invoices of another tenant, the RS **must still reject it**, unless explicit cross-tenant permissions exist and have undergone security review.

### 11.1. 401 and 403

| RS response | Scenario |
| --- | --- |
| **401 Unauthorized** | Missing token, expired/bad signature/wrong issuer/wrong audience/wrong token type, or token verification failed |
| **403 Forbidden** | Token is valid, yet lacks scope or service/resource policy denies access |

In OAuth Bearer usage (RFC 6750), `invalid_token` and `insufficient_scope` carry distinct semantics. HTTP status codes and `WWW-Authenticate` headers should follow the profile/implementation; never conflate token verification failures with business authorization denials.

### 11.2. Do not substitute IP or network location for identity

The fact that `billing-worker` runs in a private subnet does not prove the request came from an AS-authenticated client. IP allowlists, service mesh mTLS, and network policies provide **defense in depth**, not replacements for OAuth access token/scope/audience checks when required by the API contract.

## 12. Service identity differs from delegated user identity

This is the most important distinction in the lesson.

| Question | Client Credentials | User-delegated Authorization Code |
| --- | --- | --- |
| Does an end user participate in the grant? | **Not required** | Yes, via authentication/authorization flow |
| Authorization endpoint/browser redirect? | No | Yes |
| Client authentication? | Required per confidential client/profile | Depends on client type; required for confidential clients |
| PKCE `code_verifier`? | Not PKCE's flow | Protects code exchange |
| Who does the token represent? | **Client/service principal** per profile | Grant/permissions tied to user/client/resource |
| Where do permissions come from? | Policy/registration/workload authorization | User + AS/client/resource policy |
| User OIDC ID token? | Not by default | May be issued in OIDC |
| Scope/audience? | AS grants per service's permissions | AS grants per approved grant |
| Acting "on behalf of Alice" | **Not automatically valid** | Carries user context when properly issued/verified |

### 12.1. Example where Client Credentials should be used

```text
inventory-sync -> GET /stock/snapshots

Business rule:
  "Every day at 02:00, service inventory-sync reads inventory metrics
   for a tenant authorized by the organization's administrators."

Authorization:
  service identity, allowed audience, read-only scope,
  tenant binding, audited as inventory-sync
```

Here there is no need for a user to log in at 02:00. Using client credentials is natural.

### 12.2. Example where an end user must NOT be "impersonated"

```text
orders-service -> POST /users/{userId}/transfer-funds

Business rule:
  "Transfer funds upon the active request of an authenticated user."
```

If `orders-service` only has client credentials and picks `userId` from the HTTP body, the API must not treat that as user consent/authorization. It requires a **delegated user token**, an on-behalf-of/token exchange mechanism, or a dedicated authorized business workflow (e.g., a payment system with explicit authority and approval/audit), depending on the threat model.

### 12.3. OAuth Token Exchange / on-behalf-of

**RFC 8693 Token Exchange** enables token exchange patterns involving `subject_token`, `actor_token`, audience/resource, and token type per AS policy, which can represent *on-behalf-of* or *delegation* contexts. However:

- A Client Credentials Token **does not turn into a user-delegated token** merely because `scope` is `users:write`.
- The AS must verify the subject token/actor token and **approve delegation** per policy.
- The RS must know how to interpret the **subject/actor semantics** of the token profile; never trust a client self-inserting `act` or `user_id`.
- Token Exchange does not mean "swap any token for any audience."

If there is no user-delegation requirement, do not introduce token exchange merely to overcomplicate simple M2M calls; Client Credentials with least privilege usually suffices.

## 13. Java/Spring Security OAuth2 Client: M2M configuration

Spring Security provides **OAuth2 Client** support for the Client Credentials Grant. Leverage the library to handle form encoding, client authentication, token caching, and OAuth errors instead of reimplementing the entire protocol.

### 13.1. Client registration

Illustrative `application.yml` for the `billing-worker` service:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          billing-to-invoices:
            provider: internal-auth-server
            client-id: billing-worker
            client-secret: REPLACE_WITH_VALUE_FROM_SECRET_MANAGER
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - invoices:read
        provider:
          internal-auth-server:
            token-uri: https://id.example.test/oauth2/token
```

**This is an instructional configuration, not a real secret or production configuration.** In deployment, client secret values must be fetched from an appropriate secret manager/configuration, never hardcoded in YAML, repositories, images, or logs. If using environment variables to pass secrets, you still must protect the process environment, CI/CD, diagnostic dumps, and read permissions.

`token-uri` must come from **trusted AS configuration**, not request input. If using `issuer-uri`/discovery, verify the metadata matches the right issuer and policy.

### 13.2. Authorization manager for service principals

For Spring servlet/backend applications using `OAuth2AuthorizedClientService`, you can configure `AuthorizedClientServiceOAuth2AuthorizedClientManager` to obtain and store authorized clients for **client credentials**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;

@Configuration
public class MachineOAuth2ClientConfig {

    @Bean
    OAuth2AuthorizedClientManager machineAuthorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientService clients
    ) {
        AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, clients);

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

Example using the manager inside a downstream caller class:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.web.client.RestClient;

public final class InvoiceApiClient {
    private final OAuth2AuthorizedClientManager tokens;
    private final RestClient invoices;

    public InvoiceApiClient(OAuth2AuthorizedClientManager tokens) {
        this.tokens = tokens;
        this.invoices = RestClient.builder()
            .baseUrl("https://api.example.test")
            .build();
    }

    public String readDueInvoices() {
        OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
            .withClientRegistrationId("billing-to-invoices")
            .principal("billing-worker")
            .build();

        OAuth2AuthorizedClient authorized = tokens.authorize(request);
        if (authorized == null || authorized.getAccessToken() == null) {
            throw new IllegalStateException("M2M token unavailable");
        }

        String accessToken = authorized.getAccessToken().getTokenValue();

        // Never log accessToken, request, or authorized client object.
        return invoices.get()
            .uri("/v1/invoices/due")
            .headers(h -> h.setBearerAuth(accessToken))
            .retrieve()
            .body(String.class);
    }
}
```

**Points to understand:**

- `.principal("billing-worker")` in **`OAuth2AuthorizeRequest`** is a **stable principal key for managing the authorized client/cache within Spring's context**; it does not claim an end user named `billing-worker` exists.
- If the service also handles HTTP user requests, **never accidentally pass the logged-in user's principal to manage M2M client tokens**, which would tie caching/access control to a user in violation of the model.
- With multiple instances, authorized-client storage/caching policies must consider races/TTL and token protection.
- `RestClient` illustrates Spring versions supporting this API; proper dependencies/auto-configuration, timeouts, retries, and HTTP error handling are required. The classes above **are not a standalone runnable application**.
- The example uses a Bearer token. If the AS issues a **sender-constrained token**, the HTTP client must also supply the matching mTLS/DPoP proof; setting the Bearer header alone is insufficient.

### 13.3. Managing cache and concurrency

A service may handle hundreds of requests and should not **request a new token on every API call**. The authorized client manager can help reuse unexpired access tokens; however:

- **Refresh ahead with reasonable clock-skew margin** instead of using a token right up to `exp`.
- New Client Credentials tokens are typically acquired via client authentication, **without relying on refresh tokens**.
- If multiple nodes/threads see an expired token simultaneously, mitigate **thundering herd** at the AS via caching/locking/rate policies.
- Never cache tokens indefinitely, and never use a token intended for audience A on API B.
- After a client is disabled or credentials are revoked, the cache must not self-authorize; the RS must still enforce token revocation/lifetime.

## 14. Java/Spring Resource Server: protecting the API against service tokens

An `invoice-api` must act as a **resource server**, not merely an HTTP endpoint trusting a service name in a header.

### 14.1. Resource server configuration for JWT

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test
```

`issuer-uri` helps Spring configure issuer/JWKS verification per the provider, yet **is not enough to guarantee the right API audience in every setup**. The RS must configure an audience validator/token type and policy matching the profile.

### 14.2. `SecurityFilterChain` with scopes

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class InvoiceApiSecurity {

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/invoices/**")
                    .hasAuthority("SCOPE_invoices:read")
                .requestMatchers(HttpMethod.POST, "/v1/invoices/**")
                    .hasAuthority("SCOPE_invoices:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()
            ));

        return http.build();
    }
}
```

Spring Security typically maps JWT scopes to authorities prefixed with `SCOPE_`. However, this is **only part of verification**. Real configurations must also:

- Enforce `aud=invoice-api` via a validator aligned with the issuer/profile.
- Accept only valid access token types/uses; reject OIDC ID tokens or refresh tokens.
- Restrict permitted service principals/clients if the endpoint is not open to every client holding `invoices:read`.
- Enforce tenant, invoice ownership, and business state checks in service/method policies.
- Evaluate CSRF depending on API/cookie/session model; never blindly strip protection from another system merely because an endpoint uses JWTs.

### 14.3. Illustrative audience validator

```java
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

public final class InvoiceAudienceValidator
    implements OAuth2TokenValidator<Jwt> {

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        boolean accepted = jwt.getAudience().contains("invoice-api");
        if (accepted) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Invalid audience", null)
        );
    }
}
```

This validator **must be registered with `JwtDecoder` alongside the default validators** (issuer/expiry/...); never replace the entire validator chain with only an audience check. Whether the service token's `aud` is an array or a string, the JWT library handles the list; the RS must match the **exact** expected audience.

### 14.4. Do not assume `sub` is a user

An anti-pattern:

```java
// WRONG in an API accepting both user-delegated and M2M access tokens.
String userId = jwt.getSubject();
userAccountService.transferFundsAsUser(userId, transfer);
```

If the M2M token has `sub=billing-worker`, this code turns a service principal into a user. The API must distinguish **permitted principal types** per endpoint; if multiple token profiles exist, use explicit validators/authorization policies to define subject semantics.

### 14.5. Opaque introspection

For opaque tokens, Spring Security can use resource server **opaque token introspection** instead of a JWT decoder. Configure the introspection endpoint and RS credentials via a secret manager, validate the AS's response, and **still check audience, scope, and service/tenant policy**. `active=true` alone is insufficient for sensitive endpoints.

## 15. Least privilege between microservices

Services are often deployed on the same network and share observability pipelines, yet **must not share a global client credential**.

### 15.1. Separate clients by function

| Service | Audience | Scope | Additional constraints |
| --- | --- | --- | --- |
| `billing-worker` | `invoice-api` | `invoices:read` | Registered tenants only, read due data |
| `payment-settler` | `payments-api` | `payments:settle` | Separate risk approvals/policies |
| `inventory-sync` | `catalog-api` | `inventory:update` | Only SKUs from permitted sources |

If all three share one client credential with `admin:*`, leaking `inventory-sync`'s secret would let an attacker perform payment operations. Separating identities reduces the **blast radius**.

### 15.2. One service calling multiple APIs

If a service needs both `invoice-api` and `catalog-api`, it can:

- Register a client with controlled audiences/resources and **request separate tokens with the exact audience for each API** when the AS supports resource indicators; or
- Use **separate client registrations/credentials** per trust boundary and operational policy.

Never send a token with `aud=invoice-api` to `catalog-api` and then disable the RS's audience check "temporarily." That is a cross-service token reuse flaw.

### 15.3. Multi-tenant

A service token with `invoices:read` does not prove which **tenant** the service may access. Boundaries must be enforced:

```text
token.client_id = billing-worker
token.aud = invoice-api
token.scope includes invoices:read
request.tenant_id = tenant-B

Policy:
  billing-worker is allowed only tenant-A
  => DENY tenant-B (403)
```

The AS may embed tenant context in the token or manage per-tenant grants; the RS must still verify the tenant/token/resource mapping from a trusted source. Never trust a client-supplied `X-Tenant-Id` without binding it to identity.

### 15.4. Auditing "who performed the action"

For M2M, audit events should describe:

```json
{
  "event": "invoice_batch_read",
  "actor_type": "SERVICE",
  "client_id": "billing-worker",
  "tenant_ref": "safe-tenant-reference",
  "resource_type": "invoice_batch",
  "result": "ALLOWED",
  "request_id": "example-request-74"
}
```

This is hypothetical metadata. Never add `end_user_id` if **no verified end user exists**; if delegated tokens are used later, audits must distinguish **actor** and **subject/user** per profile.

## 16. Credentials, token storage, and lifecycle

The Client Credentials Grant has no default refresh token; services normally need the **ability to re-authenticate** to obtain access tokens. Protecting the **root client credential** is therefore especially important.

### 16.1. Issuing, storing, and rotating client secrets

Sound workflow:

1. Provision a dedicated client/service principal with least-privilege scopes/audience.
2. Generate a strong secret/key/certificate in a secret manager, KMS/HSM, or appropriate PKI.
3. Grant read access only to required runtimes; avoid placing secrets in repositories, Docker images, startup args, CI logs, or tickets.
4. Provide a **zero-downtime rotation** mechanism when the platform supports accepting two keys during a managed transition window.
5. After deploying the new secret/key, verify token issuance, then revoke the old secret.
6. Audit registration changes, secret read accesses, failed client authentications, and anomalous activity.

**Never pass a client secret from outside into an API "so the service can request tokens on someone's behalf"** without a compelling reason; that turns the service into a dangerous credential-forwarding endpoint.

### 16.2. Access token cache

M2M access tokens can be held in **protected memory/cache** until near expiration:

- Use a cache key distinguishing **client registration, issuer, audience/resource, scope, and security context** appropriately.
- Never share tokens across different services simply because they use the same issuer.
- Use an effective lifetime **shorter than `exp`** by a clock-skew margin to avoid races.
- Never write access tokens to a distributed cache without access control, encryption, and retention policies.
- After rotating credentials, evaluate remaining valid access tokens and early-blocking policies.

### 16.3. TTL and revocation

Short access token TTLs limit the abuse window on leakage; however, **they do not stop an attacker from requesting new tokens if the client credential remains valid**. When a client secret/private key leaks, **disable or rotate the root credential** and evaluate already-issued access tokens.

With self-contained JWTs, an RS checking only signatures and `exp` may continue accepting old access tokens until expiration without a denylist/session-version check. With opaque tokens, introspection can reflect revocation, though introspection caching introduces latency. An "emergency access cut-off" design must define concrete **revocation propagation**.

### 16.4. Do not solve every problem with overly long-lived tokens

A 30-day service access token reduces requests to the AS, yet **expands the usage window when compromised**. Instead, implement proper caching/management and reliable credential authentication to acquire short-lived tokens as needed.

## 17. Token theft, replay, and sender-constraining risks

### 17.1. Bearer tokens are copyable credentials

If the RS accepts `Authorization: Bearer <token>`, anyone possessing an unexpired token can attempt to call the API within the token's bounds. **Signed JWTs do not prevent verbatim copying of the JWT.** Opaque tokens are no different in their bearer nature.

Therefore:

- Never log `Authorization` headers or token endpoint bodies.
- Never pass tokens via URL queries, URL fragments, uncontrolled job payloads, analytics, or support tickets.
- Use TLS, narrow audiences/scopes, and appropriate lifetimes.
- Evaluate sender-constrained access tokens when the threat model requires preventing replay from copied tokens alone.

### 17.2. mTLS-bound access tokens

If a token is bound to a client certificate, the RS must verify that the connecting client **actually possesses the matching certificate**; merely reading the `cnf` claim without checking the TLS peer is insufficient.

### 17.3. DPoP-bound access tokens

DPoP requires a signed proof tied to the request/URL/method, key, and anti-replay fields per RFC 9449. Implementations must verify `htu`, `htm`, `iat`, `jti`, access token hash, and nonce when required by the profile, alongside replay cache controls.

**Never confuse a DPoP proof with an access token** and never assume DPoP equals `client_secret_basic`. Never log raw proofs or private keys.

### 17.4. Service mesh does not automatically grant OAuth scopes

Service mesh mTLS can protect **workload-to-workload connections** and verify workload identity at the infrastructure layer. It does not automatically decide OAuth `invoices:read` permissions or access to invoice #123. An architecture may **combine** workload mTLS with OAuth access tokens/ABAC; it must define which layer is the policy authority for each decision.

## 18. Do not let service tokens become a "super-user"

### 18.1. One secret shared across all services

```text
client_id = internal-superuser
client_secret = shared-by-20-microservices
scope = *
audience = every-api
```

Issues: cannot distinguish who called, rotation is hard, and credential compromise on one service impacts the whole system. Replace with **service-specific registrations**, minimal audience/scopes, and per-client auditing.

### 18.2. RS skips scope because the request "came from the internal network"

```text
if caller_ip_is_private:
    allow_admin_operation()
```

This confuses network location with business permissions. Identity, audience, scope, and policy are required; network isolation only adds one defense layer.

### 18.3. Turning a client ID into a user ID

```text
sub=billing-worker
API maps sub to UserAccount with role ADMIN
```

Service principals must be handled under a **distinct principal namespace/type** or clear differentiating policy. Never allow a service token to call an endpoint **requiring a user** just because names collide in the database.

### 18.4. Issuing tokens for every resource

The AS issues `aud=["invoice-api","payments-api","user-api"]` for every Client Credentials request. This widens the blast radius. Whenever possible, issue **tokens tailored to a specific resource** or only audiences actually granted by policy, while each RS continues validating its own audience.

### 18.5. Client sets `tenant_id` or `user_id` itself

```text
POST /token
grant_type=client_credentials
user_id=user-999
tenant_id=tenant-other
```

Custom fields do not become trusted sources simply by appearing in a token request. If the AS supports context parameters, all values must be **authenticated/bound to registration/policy**. The RS must likewise reject self-asserted tenant headers from clients without checking the token.

## 19. AS and RS errors: distinguishing causes

### 19.1. Token endpoint

| Result | Example cause | Handling |
| --- | --- | --- |
| `invalid_client` | Wrong secret, invalid assertion/certificate, client unauthenticated | Fix/rotate credential; never bypass auth |
| `unauthorized_client` | Client not permitted to use `client_credentials` | Fix registration/policy with approval |
| `unsupported_grant_type` | AS does not support the grant | Pick flow per contract, never weaken security |
| `invalid_scope` | Scope invalid or not granted | Pick policy-compliant scope |
| `invalid_request` | Malformed form/missing/duplicate fields | Fix UTF-8 form-urlencoded POST |
| 5xx/timeout | AS/token store/PKI/network failure | Bounded retries, never self-mint tokens |

With client authentication via Basic, the token endpoint may use **HTTP 401** and `WWW-Authenticate` per OAuth; other grant errors are typically **HTTP 400**. Do not treat every token endpoint error as "the user must log in again."

### 19.2. Resource server

| Result | Example |
| --- | --- |
| **401 `invalid_token`** | Missing access token, wrong issuer/audience, expired, invalid signature |
| **403 `insufficient_scope`** | Valid M2M token missing `invoices:write` |
| **403 policy denied** | Has `invoices:read` but tenant is disallowed |
| **5xx** | RS backend failure unrelated to token; classify separately |

### 19.3. Do not retry infinitely

If `client_secret` is wrong, repeatedly retrying `POST /token` will not make it right; it also triggers lockouts/rate limits. If the RS returns 403 due to missing scope/tenant policy, **requesting a new token with the same permissions** usually solves nothing. Distinguish **misconfiguration**, **credential rotation**, **token expiry**, and **authorization denial**.

### 19.4. Fail closed

If the AS cannot verify the client or grant state, **do not issue an access token**. If the RS cannot verify the JWT/opaque token or required permissions, **do not auto-permit** just because the request came from inside the network. Define an incident/rate-limiting contract rather than turning identity failures into bypasses.

## 20. Logging, telemetry, and auditing without leaking credentials

The Client Credentials Grant produces sensitive credentials in both **token requests** and **token responses**:

- Client secrets/private keys/client assertions/certificates.
- JWT/opaque access tokens and response token fields.
- HTTP `Authorization: Basic` at the token endpoint.
- HTTP `Authorization: Bearer` at the RS.
- DPoP proofs and sender-binding data if any.

**Never log these values verbatim** in apps, proxies/ingress, APMs, traces, metric labels, crash reports, or tickets.

Illustrative event:

```json
{
  "event": "oauth_client_credentials_issued",
  "client_id": "billing-worker",
  "grant_type": "client_credentials",
  "resource": "invoice-api",
  "result": "ISSUED",
  "duration_ms": 34,
  "request_id": "test-request-247"
}
```

This is hypothetical metadata. Even `client_id`, `resource`, and tenant references require proper read permissions and retention. Never print raw JSON token responses to debug.

### 20.1. Do not use raw tokens as correlation IDs

Logging a substring of a JWT/opaque token as a log key still exposes credential-derived data and creates tracking risks. Prefer system-controlled **request IDs**, trace IDs, and audit event IDs that cannot be used to authenticate. If token correlation is genuinely needed, design an internally reviewed mechanism.

### 20.2. Audits distinguish services and users

For M2M:

```text
actor_type = SERVICE
actor_ref = billing-worker
delegated_user = NONE
```

For user-delegated requests, there may be an **actor service** and **subject user** per profile. Never fabricate a `user_id` field or assign an operator as the principal of every batch job just to make logs "look nice."

## 21. Compromised M2M client credentials or access tokens

### 21.1. Access token leaked

If a bearer access token for `billing-worker` appears in logs:

1. Stop the token logging source, isolate log sinks and copies.
2. Determine remaining token lifetime and which audiences/scopes/tenants could be accessed.
3. Check whether the RS can block early via denylist/introspection/session state; otherwise identify the remaining `exp` window.
4. Investigate abnormal API calls via request IDs and audits, without copying the raw token.
5. Fix logging/telemetry and add sentinel tests to prevent recurrence.

Revoking the **client secret** alone does not necessarily expire already-issued access JWTs immediately if the RS only checks signature and `exp`.

### 21.2. Client secret or private key leaked

This can be more severe than leaking a short-lived access token because an attacker can **mint new access tokens**:

1. Disable/rotate the affected client credential; if a key leaked, untrust that key per PKI/JWKS/trust policy.
2. Consider **suspending the OAuth client registration** when an emergency halt on new issuance is needed.
3. Identify access tokens issued from the suspected credential/client and apply RS blocking/revocation policies.
4. Audit scopes/audiences, tenants, API writes, and service account activity.
5. Purge secrets from CI/CD, containers, repos, secret stores, logs, crash reports, and backups.
6. Issue a new credential via a secure channel, verify identity/policy, and re-enable when safe.
7. Audit secret read permissions and client authentication, adding rotation tests.

### 21.3. Do not merely "wait for the token to expire"

With a leaked access token, a short TTL limits the abuse window. With a leaked **client credential**, however, an attacker can repeat token requests while the client stays active and the credential remains trusted by the AS. **Revoking the root credential and assessing issued tokens** are two separate tracks.

## 22. Client Credentials test matrix

| Test case | Input/context | Result to prove |
| --- | --- | --- |
| Valid client | Correct client auth, allowed grant | AS issues access token for approved scope/audience |
| No user session | Service request with no browser user | M2M works per policy, no fake user identity appears |
| Spoofed client ID | Declares `client_id` only, missing auth proof | No token issued |
| Wrong secret | Invalid Basic/secret | `invalid_client` |
| Disabled client | Inactive registration | No token issued |
| Disallowed grant | Client only allowed authorization code | `unauthorized_client` |
| Over-scoped request | Requests `invoices:delete`, only has `invoices:read` | No privilege escalation |
| Wrong resource | Requests token for `payments-api` against policy | No unauthorized audience granted |
| SPA embedding client secret | Copyable secret | Security review rejects architecture |
| JSON instead of form | `Content-Type: application/json` | Does not bypass token endpoint contract |
| Two client auth methods | Basic alongside `client_secret_post` | Reject ambiguity |
| Expired `private_key_jwt` | Assertion past `exp` | Client not authenticated |
| `private_key_jwt` replay | Reused assertion `jti` per policy | Replay blocked |
| mTLS wrong cert/binding | Certificate does not match client | No token issued or RS rejects |
| Valid audience | `aud=invoice-api`, calls invoice API | Passes audience, still checks scope/policy |
| Wrong audience | Invoice API token sent to payments API | RS rejects |
| Missing scope | `invoices:read` token calls write | 403 |
| Wrong tenant | Tenant A token accesses tenant B | 403 |
| ID token instead of access token | OIDC ID token in Bearer header | RS rejects |
| Client assertion instead of access token | JWT proof sent to RS | RS rejects |
| User impersonation | Service passes self-selected `user_id` | Does not become user-delegated authorization |
| Expired JWT | `exp` in the past | RS rejects |
| Opaque introspection inactive | `active=false` | RS rejects |
| RS cannot reach introspection | AS/introspection timeout | Fail closed |
| AS cannot read client registration | Store outage | No new tokens issued |
| Cache uses wrong audience | Token A used for API B | Not sent / RS rejects |
| Concurrent cache expiry | Multiple threads/nodes request token | No secret leak, thundering herd limited |
| Credential rotation | Old secret invalidated | Token endpoint rejects old secret |
| Raw token appears in DEBUG log | App/proxy/APM capture | E2E test catches security flaw |

### 22.1. Unit/integration tests for Spring client

Tests should cover:

1. `ClientRegistration` has the right `client_credentials` and registered auth method.
2. `OAuth2AuthorizedClientManager` is called with a **stable service principal**, never accidentally using an end user ID.
3. Token requests use **POST form-urlencoded** with the proper client auth method.
4. Tokens are cached/renewed per TTL, with no client secrets in logs.
5. `invalid_client`/AS unavailable errors do not cause the client to call the RS with empty or fake tokens.

Test pseudocode:

```java
@Test
void machineClientDoesNotImpersonateEndUser() {
    given(tokenProvider.tokenFor(
        "billing-to-invoices", "billing-worker"))
        .willReturn(accessTokenFor("invoice-api", "invoices:read"));

    invoiceClient.readDueInvoices();

    verify(tokenProvider).tokenFor(
        "billing-to-invoices", "billing-worker");
    verifyNoInteractions(endUserTokenProvider);
}
```

`tokenProvider`, `accessTokenFor`, and `endUserTokenProvider` are **hypothetical test fixtures**, not built-in Spring APIs. In integration tests, verify both the HTTP request and the RS's security principal.

### 22.2. Resource server security tests

```text
Given access token:
  iss = trusted-AS
  aud = invoice-api
  client_id = billing-worker
  scope = invoices:read

GET /v1/invoices/due
  -> allowed only for configured tenant/resource policy

POST /v1/invoices/999/delete
  -> forbidden without invoices:delete

GET /v1/invoices?tenant=other-tenant
  -> forbidden unless explicitly permitted

Replace aud = payments-api
  -> rejected as invalid token

Replace token with OIDC ID token
  -> rejected as wrong token type/profile
```

This is a scenario skeleton, not a real JWT. When signing test JWTs, use test keys/issuers and **never** disable signature/issuer validation in production for testing convenience.

### 22.3. End-to-end with two resource servers

1. Register `billing-worker` to only request `invoice-api` and `invoices:read`.
2. Use test client credentials to request a token from the right token endpoint.
3. Call invoice API → check audience/scope and policy.
4. Call payments API using the **same token** → rejected due to wrong audience.
5. Request `payments:refund` at the token endpoint → AS does not grant it.
6. Use the M2M token to call an API demanding a user-delegated token → rejected.
7. Rotate the client secret/key and verify old client auth is rejected.
8. Query log sinks with a sentinel: confirm no secrets, assertions, or access tokens appear.

## 23. Business scenarios

### A — Job running at midnight

`settlement-job` runs nightly to check due transactions. No user is logged in.

**Appropriate design:** dedicated client/service principal, permitted `client_credentials`, `settlements:read` scope, and `settlement-api` audience. Audit logs record **actor_type=SERVICE**, `client_id=settlement-job`; policy still decides which transaction periods may be read.

**Do not do:** put an accountant's account in `sub` and store their refresh token so the job runs "as them." That model depends on a user session and blurs accountability.

### B — Order service calling User API

`orders-service` has valid client credentials. A request hits `GET /users/123/private-profile`; the service passes `user_id=123`.

**Risk:** the API mistakes service identity for user 123's permissions. **Solution:** the API only gives the service data allowed under explicit service permissions; if user 123's permissions are needed, use a user-delegated token/Token Exchange or an AS-verified user-delegation workflow.

### C — One token reused across multiple APIs

`inventory-sync` requests a token `aud=catalog-api` and sends it to `payments-api`. A developer removes audience validation because "both APIs are internal."

**Wrong:** tokens can be misused cross-API, creating a confused deputy. Request separate tokens with the right audience/resource, restrict scopes, and have the payments API reject tokens not meant for it.

### D — Secret leaked in CI logs

A pipeline prints the client secret during test execution; an attacker has read access to CI logs.

**Handling:** secure logs, rotate/disable the secret, investigate access tokens issued for that client after the leak time, audit API calls, purge log copies, and fix the pipeline. **Merely refreshing the access token does not fix a leaked client secret**.

### E — Overly privileged system account

All microservices share an account named `system-admin` with `admin:*` permissions.

**Consequence:** impossible to trace which service did what, loss of incident isolation, hard to rotate, and easy privilege escalation. Use **separate principals**, narrow token audiences/scopes, auditing, and approvals for sensitive actions.

### F — mTLS enabled yet API called with wrong scope

`billing-worker` presents a valid certificate, yet its access token only has `invoices:read`. It calls `POST /invoices/delete`.

**Conclusion:** mTLS proves connection/key or client identity depending on design; **it does not automatically grant `invoices:delete`**. The RS must return 403 if the token/service lacks permission.

## 24. Practice exercises

### Exercise A — Pick the right grant

Classify:

1. A bot aggregating inventory nightly with no user online.
2. A web user wanting to view their personal profile through an app.
3. A backend needing to call downstream **on behalf of a user who already has an access token**.
4. Service A needing to push metrics to Service B under the workload's own scope.

Explain which cases use Client Credentials and which require Authorization Code + PKCE, user-delegated grants, or Token Exchange. **Never use client credentials to impersonate a user.**

### Exercise B — Classify claims

Hypothetical token:

```json
{
  "iss": "https://id.example.test",
  "sub": "billing-worker",
  "client_id": "billing-worker",
  "aud": "invoice-api",
  "scope": "invoices:read",
  "exp": 1800000600
}
```

Identify: who is the **service principal**? Is there proof user Alice logged in? Which API is the token for? Can it delete invoices or read all tenants by default?

**Guidance:** no user authentication context is proven; `aud` is the invoice API; `scope` is read-only; tenant policy remains mandatory.

### Exercise C — Fix the token request

A developer sends:

```http
GET /oauth2/token?grant_type=client_credentials&client_secret=SECRET_THAT HTTP/1.1
Host: id.example.test
```

Convert it to **HTTPS POST form-urlencoded UTF-8**, choose client authentication per registration, and explain why secrets must not go in queries. Why is `client_id` alone insufficient?

### Exercise D — Least privilege across three services

Design client registrations for:

- `inventory-sync` reading/updating inventory.
- `billing-worker` reading due invoices.
- `payment-settler` executing settlements.

Write a table of `client_id`, `aud`, `scope`, auth method, tenant/resource policy, TTL, and audit. Identify which service needs special approval/controls.

### Exercise E — Prevent user impersonation

An endpoint receives an M2M Bearer token, reads `sub`, and creates a user session with the same name. Explain why this logic is flawed and propose how to separate `SERVICE`/`USER` principals, token profiles, and authorization policies.

### Exercise F — Token leaked while key remains active

An M2M access JWT was logged for 10 minutes. The client secret was not leaked. Analyze:

1. The replay window of the unexpired JWT.
2. Which audience/scope limits the damage.
3. Which revocation/denylist/introspection mechanism blocks it early.
4. Why logging/backups still need fixing and audits checked.

Then examine the scenario where **the client secret also leaked**: why must the root credential be disabled/rotated rather than only revoking one access token?

### Exercise G — Multi-tenant policy

`billing-worker` is permitted `tenant-A`, yet the API request uses `X-Tenant-Id: tenant-B`. The token has valid issuer/audience/scope. Write an authorization condition causing the API to reject it and explain why headers not bound to identity must not be trusted.

### Exercise H — Spring testing

Based on `InvoiceApiClient` in the Java section:

1. Mock `OAuth2AuthorizedClientManager` to return a test token.
2. Verify the principal passed to the manager is a **stable service principal**.
3. Verify the downstream HTTP call only receives `Authorization: Bearer` with that test token.
4. Test 401/403, token unavailable, timeouts, and bounded retries.
5. Verify tokens/secrets do not appear in console/app/proxy/APM logs.

**Pass criteria:** test tokens are not production credentials; a test proves the API does not assume a fake end user.

## 25. Pre-production deployment checklist

- [ ] Choose **Client Credentials Grant** only when the workload accesses resources using **the client's own permissions**, without needing an end user/delegation in the transaction.
- [ ] Client is a confidential client or equivalent trusted workload authentication/profile at the AS; never embed client secrets in SPAs/mobile apps.
- [ ] Each service/trust boundary has its own managed registration and service principal; no shared super-client.
- [ ] Appropriate client authentication: `client_secret_basic`, `private_key_jwt`, mTLS, or federation per registration and risk policy.
- [ ] Client secrets/private keys/certificates stored in secret manager/PKI with rotation/revocation; never committed to git or printed in logs.
- [ ] Token requests use **HTTPS POST**, `application/x-www-form-urlencoded` UTF-8, `grant_type=client_credentials`, properly encoded scope/resource.
- [ ] AS rejects wrong credentials, disabled clients, disallowed grants, out-of-policy scopes/resources, and ambiguous request parameters.
- [ ] AS issues access tokens with **exact audience and least-privilege scopes**, appropriate TTL; does not issue refresh tokens by default for Client Credentials.
- [ ] Service stores/caches access tokens securely; never uses API A's token for API B, never caches indefinitely.
- [ ] RS checks JWT signature/JWKS or opaque introspection, issuer, token type, audience, expiration, scope, and sender constraints when applicable.
- [ ] API distinguishes **SERVICE** from **USER principals**; never interprets a service token's `sub` as an end user.
- [ ] API enforces resource/tenant policies separate from scope; never trusts arbitrary client-passed `tenant_id`/`user_id`.
- [ ] If on-behalf-of is required, use an AS-verified user-delegated grant/Token Exchange, never inject user identity manually.
- [ ] Never skip audience/scope because two services share a network/VPC/service mesh.
- [ ] Never log raw access tokens, client secrets, Basic headers, client assertions, private keys, DPoP proofs, or token responses.
- [ ] Access-controlled logs/audits use request IDs and `actor_type=SERVICE`, without fabricating `user_id`.
- [ ] Handling exists for both leaked access tokens **and** client credentials; do not assume secret rotation revokes all issued JWTs.
- [ ] Token cache/retries have timeouts, avoid thundering herd, and distinguish token endpoint errors from RS 401/403.
- [ ] Tested wrong issuer/audience/scope/client, user impersonation, multi-tenant, revoked credentials, store outages, and token logging.
- [ ] Reviewed blast radius, client ownership, key rotation, revocation propagation, and incident response playbooks.

## 26. Self-check questions

**1. Does the Client Credentials Grant require a logged-in user at token request time?** No. It uses permissions granted to the client/service principal and requires no interactive end user.

**2. Is `client_id` a secret proving client identity?** No. It is generally an identifier; client authentication/binding is required.

**3. Does Client Credentials require `code_verifier`/PKCE?** No. PKCE protects the Authorization Code Flow.

**4. What format does the token endpoint expect for requests?** HTTPS POST with UTF-8 form-urlencoded containing `grant_type=client_credentials` and applicable fields; client auth per registration.

**5. Must an M2M access token be a JWT?** No. It may be JWT or opaque depending on the AS/profile.

**6. Is `sub` in an M2M token a user ID?** Not by default. It must be interpreted per AS profile; in Client Credentials it may represent the client's subject/service principal.

**7. Why must an M2M token not arbitrarily call APIs on behalf of Alice?** Because the token does not prove Alice authenticated/authorized; verified delegated authorization/workflows are required.

**8. Once the client is authenticated, why is `scope` still needed?** Authentication confirms who is calling; authorization controls which operations are allowed.

**9. Can an access token with `aud=invoice-api` be used at `payments-api`?** No, the RS must reject it if the token is not intended for it.

**10. Does a token with `invoices:read` allow reading every tenant?** No. The RS still needs tenant and resource policies.

**11. Should a refresh token be issued by default in Client Credentials?** No. RFC 6749 states a refresh token **SHOULD NOT** appear in responses of this flow.

**12. Why is a leaked client secret more dangerous than a short-lived JWT?** An attacker can request **new tokens repeatedly** while the credential remains active.

**13. Do mTLS or DPoP replace scope/audience?** No. They provide sender/identity binding per profile, not business permissions.

**14. Should a service receiving 403 insufficient scope keep retrying token requests?** No. The grant/policy must be updated with approval.

**15. Can an OIDC ID token serve as an M2M access token?** No. ID tokens are meant for OIDC clients; the RS must verify access token type/audience.

**16. Is `client_secret_post` safer than Basic because the secret is in the body?** Not by default. Bodies can be logged; RFC 6749 recommends against it compared to Basic.

**17. If the AS cannot read client registrations, should it issue "temporary" tokens?** No. Fail closed.

**18. Is `principal("billing-worker")` in Spring's `OAuth2AuthorizedClientManager` a logged-in user?** No. In that example it is a stable identifier managing the authorized client for the workload.

**19. Does rotating a client secret automatically invalidate old JWT access tokens?** Not necessarily. The RS needs revocation/denylist or waiting until `exp` if validating offline only.

**20. Does a cloud-issued workload identity automatically equal an OAuth client identity?** No. The AS must map and verify trust/binding per registration/federation policy.

## 27. Related standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `§4.4 Client Credentials Grant`, confidential clients, client authentication, access tokens, and `§4.4.3` on refresh tokens.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** using access tokens with resource servers and protecting bearer credentials.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access tokens, claims, and token validation.
- **RFC 7662 — OAuth 2.0 Token Introspection:** status/metadata of opaque access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking access/refresh tokens per AS policy.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** `resource` and audience/resource-specific tokens.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT assertions and client authentication.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client auth and certificate-bound access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens, proof of possession, and replay.
- **RFC 8693 — OAuth 2.0 Token Exchange:** subject/actor tokens, delegation/on-behalf-of when supported by the AS.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** modern OAuth security for tokens, clients, grants, and risks.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** discovering AS metadata and endpoints via trusted configuration.
- **OWASP OAuth 2.0 Security Cheat Sheet:** controls for client authentication, token lifecycle, validation, and least privilege.

**Conclusion:** **The Client Credentials Grant authenticates a client/workload and issues an access token for a service principal's permissions, without fabricating an end-user identity.** A secure system needs managed client registrations, strong revocable credentials, tokens scoped strictly to **minimal audience/scope**, an RS verifying tokens and resource policies, and **separation between SERVICE principals and USER/delegated principals**. When business logic requires acting "on behalf of a user," use an AS-verified authorization flow instead of borrowing client credentials to fake a user. Protect credentials and access tokens throughout their lifecycle, because exposing the **root credential** lets an attacker keep requesting new tokens even after old access tokens expire.
