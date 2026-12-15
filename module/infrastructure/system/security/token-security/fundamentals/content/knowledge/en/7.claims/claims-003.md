# Subject and Principal Identification

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **subject (`sub`)** is, why an identifier in a token does not by itself prove access permission, and why it does not necessarily represent a human user.
- Distinguish **subject**, **principal**, **user/account**, **client**, **actor**, and **tenant** in OAuth 2.0/OpenID Connect (OIDC) systems.
- Recognize the necessity of the **(issuer, subject)** identity key and how to safely map it to an internal principal.
- Understand the difference between a subject in an OIDC ID token, a user access token, and a service access token.
- Design steps to validate tokens, resolve principals, check current permissions, and prevent identity confusion across issuers/tenants.

## 1. Why a `sub` String Does Not Fully Answer "Who?"

An application receives a token with an illustrative payload:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "account-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1730000900
}
~~~

This is only a **mock JSON payload**, not a complete JWT, and it does not contain a real user identifier.

When the Resource Server sees **sub = account-42**, it must answer several questions rather than just reading a string:

1. Which **issuer (`iss`)** issued the token, is it trusted, and is it intended for the current API?
2. Does **`sub`** in this token type refer to a user, an application, or another entity?
3. Which **internal principal** does the subject map to, and is that account still active?
4. Which **tenant**'s resource is the request targeting?
5. Does that principal have permission to perform the specific action **at this point in time**?

If these questions are skipped, a token with a valid signature can still be misused or mapped to the wrong account.

> **Principle:** A subject is identifying information asserted by an issuer within a specific scope. A principal is the entity recognized by the application and used within the processing context. Neither replaces the authorization decision.

## 2. Distinguishing Subject, Principal, and Related Entities

| Concept | Meaning | Example | Pitfall to Avoid |
|---|---|---|---|
| **Subject** | The entity a token or assertion refers to according to the issuer's semantics. | subject: user-42 | Treating this string as globally unique across the entire Internet. |
| **Issuer** | The component issuing and responsible for the claims. | https://idp-a.example.test | Ignoring the issuer when looking up a user. |
| **Principal** | The entity recognized by the system in an authentication context. | UserPrincipal(id=781) | Granting access merely because a username or subject is known. |
| **Account** | An account record managed by the application/IAM. | internal user 781 | Equating an internal account directly with an external subject without mapping. |
| **Client** | The application requesting and using access. | dashboard-client | Treating the client and the user as the same entity. |
| **Actor** | The component performing an action, which may differ from the subject on whose behalf the action is delegated. | orders-worker acting for user | Failing to record the delegation chain in audit logs. |
| **Tenant** | The organizational/data boundary where policies apply. | tenant-blue | Using a role in tenant A to operate on tenant B. |

In a framework, a **Principal** object may hold an internal user ID, principal type, session/identity attributes, and authentication context. It does not necessarily have the same structure as a JWT and does not have to be a natural person.

**Authentication** identifies the entity and verifies evidence. **Authorization** decides what that entity is allowed to do to which resources. A verified subject must still go through the authorization step.

## 3. `sub` in JWT: Uniqueness Scope and Comparison Rules

According to RFC 7519, the **`sub`** claim identifies the principal that is the subject of the JWT. The **`sub`** value is a string, required to be unique within the issuer's context or within a clearly designed global scope. You cannot infer that a short subject like **42** exists for only one person across all identity providers.

Two issuers can issue:

~~~text
Issuer A:
    iss = https://idp-a.example.test
    sub = 42

Issuer B:
    iss = https://idp-b.example.test
    sub = 42
~~~

These two subjects are **not inherently the same person**.

Therefore, for systems trusting multiple issuers, a mapping key is typically built from:

~~~text
externalIdentityKey = (verifiedIssuer, verifiedSubject)

(idp-a.example.test, 42)  -> internalPrincipalId = 781
(idp-b.example.test, 42)  -> internalPrincipalId = 994
~~~

**(iss, sub)** is an appropriate basis for identification, but it must only be used after the token is verified according to its exact type/profile. The API must still check audience, expiration, and required context; this pair must not be treated as an access permit.

### Subject Is an Opaque Value to the Receiving Application

In most integrations, the receiving application does not need to know the algorithm the issuer used to generate the subject. Avoid:

- Converting the string **0042** into the number **42**, losing meaningful characters.
- Lowercasing the entire subject or trimming whitespace when the contract does not permit it.
- Splitting the subject on hyphens to guess department codes, tenants, or roles.
- Assuming an email-formatted subject is always the current or verified email.
- Treating a UUID-like structure as a sign that a token is trustworthy.
- Using a client-supplied subject string in a query/header instead of the subject from a verified token.

When matching identifiers, follow the issuer/profile's data type and comparison rules. Two values that look similar are not necessarily the same subject.

## 4. In OIDC, `sub` Is the End-User Identifier Issued to the Client

In OpenID Connect, an **ID token** is issued by the OpenID Provider to the **relying party/client** to provide information about the authentication event and the End-User.

Example:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "opaque-user-p9D2",
  "aud": "dashboard-client",
  "iat": 1730000000,
  "exp": 1730000900,
  "auth_time": 1729999950
}
~~~

This is an illustrative ID token payload, not a complete token.

**`iss`** identifies the OpenID Provider, **`sub`** identifies the End-User relative to the issuer, **`aud`** is the client receiving the ID token, and **`iat`** is the issuance time. The **`auth_time`** claim, if present, indicates when user authentication occurred; it is not synonymous with when the token was issued.

Because the audience of an ID token is typically the **client**, a Resource Server must not accept an ID token in place of an access token simply because both contain **`sub`**, **`iss`**, or email. The API must require an access token of the right type, issuer, and audience.

### Public and Pairwise Subject Identifiers

OIDC distinguishes two ways of issuing subject identifiers:

| Type | Characteristics | Design Consequence |
|---|---|---|
| **Public subject identifier** | The same End-User may receive the same subject from an issuer across multiple clients. | Clients can correlate data by subject if they share information. |
| **Pairwise subject identifier** | The identifier is calculated per the relying party's **sector identifier**. | Different sectors generally see different subjects even for the same End-User. |

Example of a user in a system issuing pairwise identifiers:

~~~text
Issuer: https://login.example.test

Sector A: app-a.example.test  -> sub = pairwise-7xA
Sector B: app-b.example.test  -> sub = pairwise-9Qk
~~~

Having two different `sub` values **does not prove two different users**. Nor may you merge them into one simply by guessing string patterns. OIDC specifies stability and non-reassignment of subjects within an issuer's scope; pairwise rules serve to restrict identity correlation across sectors.

### UserInfo Must Match `sub` with the ID Token

OIDC allows retrieving additional claims from the **UserInfo endpoint**. The client must compare the **`sub`** returned by UserInfo against the **`sub`** of the verified ID token. If they do not match, the UserInfo data must not be used for that session. This comparison prevents mixing data from two different users or sessions.

**Email, name, and picture** from UserInfo are profile data, not a replacement for a verified subject.

## 5. `sub` in Access Tokens: User or Service?

OAuth 2.0 addresses authorizing a client to call resources. Access tokens can be issued in various flows; therefore, a Resource Server should not assume that **every `sub` is a browser-logged-in human user**.

### Case A: Access on Behalf of a User

A dashboard is authorized to read a user's orders:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "person-42",
  "client_id": "dashboard-client",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1730000900
}
~~~

Under the illustrated JWT access token contract, **`sub`** identifies the user/resource owner and **`client_id`** identifies the authorized application. These two entities are distinct.

Even if the user has permission to update orders, a client granted only the **`orders:read`** scope must not perform write operations through that token.

### Case B: Client Credentials, No End User

An automated data-sync worker receives an access token under the application's own authority:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "nightly-sync-service",
  "client_id": "nightly-sync-service",
  "aud": "inventory-api",
  "scope": "inventory:sync",
  "exp": 1730000900
}
~~~

This is an example under a **specific access token profile**. In RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), the subject of an access token issued via client credentials may correspond to the client identifier per profile requirements. Other systems/profiles may have their own rules; you must rely on the issuer contract to interpret **`sub`**.

A dangerous mistake is a generic implementation like:

~~~text
user = loadUserById(token.sub)
authorizeUsingUserRoles(user)
~~~

If the token actually represents a workload, the API could mistakenly map it to a human user with a colliding ID. You must identify the principal type and grant flow before making authorization decisions.

### Case C: Application or Service Acting on Behalf of a Subject

In a multi-service architecture, the following may exist simultaneously:

~~~text
End-User        = employee A
OAuth Client    = dashboard-client
Calling Service = orders-worker
Target API      = billing-api
Action          = create refund request
~~~

The user, client, and service are **distinct entities**. If the system supports token exchange/delegation, the token contract may describe a subject–actor relationship. Do not guess the delegation chain from `sub` or because a client claims "I am acting on behalf of A." Only trust attributes verified under the corresponding delegation profile.

## 6. Subject Does Not Replace Role, Permission, Scope, and Audience

Suppose a verified access token contains:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "person-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "tenant_id": "tenant-blue",
  "roles": ["order_manager"],
  "exp": 1730000900
}
~~~

**`tenant_id`** and **`roles`** in this example are custom claims under the issuer's contract, not mandatory standard claims of every access token.

| Information | What Can It Be Used For? | What It Does Not Prove by Itself |
|---|---|---|
| **`sub`** | Identify the subject within the issuer's scope. | Permission to access every record of that subject or tenant. |
| **`iss`** | Verify the issuing source. | That the token is intended for the current API. |
| **`aud`** | Verify the target API/recipient. | That the principal holds business permissions. |
| **`scope`** | Verify the granted OAuth scope. | That the subject has permission on each specific resource. |
| **`roles`** | Policy input if supported by the contract. | That the role is still active and applies to every tenant. |
| **`tenant_id`** | Supplement tenant context when properly verified. | That the client-requested resource actually belongs to that tenant. |

An appropriate access decision might look like:

~~~text
ALLOW only if:
    token_is_valid_for_orders_api
    AND scope_contains_exactly("orders:read")
    AND subject_resolves_to_active_principal
    AND current_permission_allows("order:read", order.tenant)
    AND principal_can_access(order)
    AND business_policy_allows_read(order)
~~~

**Neither a valid token nor a stable subject automatically grants access.** The system must evaluate business permissions against the current time and specific resource.

## 7. From Claims to Verified Principal: Verification Steps

The processing pipeline must separate **data from the request** from **trusted context verified by the server**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Orders API
    participant AS as Issuer/Introspection
    participant DIR as Principal directory
    participant POL as Policy store

    C->>API: Request + access token
    API->>AS: Verify token per profile (or use local trusted keys)
    AS-->>API: Verified claims and status
    API->>API: Check iss, aud, token type, exp/nbf, scope
    API->>DIR: Resolve (verified iss, verified sub, principal type)
    DIR-->>API: Internal principal and status
    API->>POL: Check permissions against tenant/resource
    POL-->>API: ALLOW or DENY
    API-->>C: Response
~~~

For digitally signed JWTs, the Resource Server can verify **locally** using trusted keys and issuer configuration, without necessarily making an RPC to the AS on every request. For opaque tokens, introspection (RFC 7662) may be required. The diagram illustrates responsibilities rather than mandating one specific implementation.

The layers:

1. **Token validation:** confirm JWT signature or introspection, trusted issuer, exact audience, token type/profile, algorithm/keys, and time validity.
2. **Claim interpretation:** interpret `sub`, `client_id`, `scope`, and custom claims according to the exact token type and grant flow.
3. **Principal resolution:** map the verified subject to an internal account/workload, with principal type and status.
4. **Authorization:** check scope, permissions, tenant, resource relationship, and current conditions.
5. **Audit:** record necessary identifiers/status in a controlled manner, without logging raw bearer tokens.

In particular, **an unsigned-checked JWT payload is untrusted data**; you cannot use `sub` from that payload to look up a user and grant access before the token is validated.

## 8. Designing Subject-to-Internal-Principal Mapping

When integrating multiple issuers, store external identifiers separately from internal business IDs:

~~~text
InternalPrincipal
    id: 781
    type: HUMAN_USER
    status: ACTIVE

ExternalIdentity
    issuer: https://idp-a.example.test
    subject: 42
    internal_principal_id: 781
    link_status: VERIFIED

TenantMembership
    internal_principal_id: 781
    tenant_id: tenant-blue
    role: order_manager
    status: ACTIVE
~~~

Principles:

- **ExternalIdentity** is only created/linked through an issuer and subject verification process.
- A stable **internal principal ID** prevents the application from depending on mutable usernames or emails.
- **Principal type** prevents treating a service token as a human user account.
- **Tenant membership** lives in explicit relationship/authorization tables rather than being inferred from the subject string.
- When an account is locked or deleted, the mapping must be managed so another entity cannot inherit old permissions/resources.
- If one principal is linked to multiple external identities, each link must be verified and necessary history retained.

### Should Email Be Used as an Identity Key?

Generally **no**. Email can change, be recycled, remain unverified, or collide across issuers. Example:

~~~text
issuer = idp-a, sub = u-17, email = alex@example.test
issuer = idp-b, sub = u-91, email = alex@example.test
~~~

Do not automatically merge two subjects into one user solely because the emails match, even if each token contains **`email_verified`**. The email verification claim has meaning within the issuer's scope and at the time of verification; it does not by itself prove the two subjects are the same entity.

An **account linking** workflow requires proper verification of the participating accounts and anti-takeover policies.

## 9. Multi-Tenant: Same Principal, Different Permissions per Organization

Suppose `user-42` has been properly mapped to principal `781`:

~~~text
principal 781
    tenant-blue  -> order_manager
    tenant-green -> order_viewer
~~~

A request to update an order in `tenant-green` arrives at the API:

~~~http
PUT /tenants/tenant-green/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer EXAMPLE_ACCESS_TOKEN
Content-Type: application/json

{"status": "approved"}
~~~

Even if the token has the **`orders:write`** scope, the principal may not have the **`order:update`** permission in `tenant-green`. The API must check the **actual tenant of the order** from the database/server state along with the role/permission in that exact tenant.

If you only check `sub` and the `order_manager` role in `tenant-blue` and then allow modifying an order belonging to `tenant-green`, the system suffers from **Broken Object Level Authorization (BOLA/IDOR)**.

At the authorization step, distinguish:

- Who is the verified token's subject?
- Is the corresponding internal principal active?
- Which tenant does the resource belong to according to a trusted data source?
- Does the principal have active membership and current permission in that tenant?
- Does the token's scope allow the client to request that action?
- Is the action still valid under current business state?

## 10. Identity Mapping and Authorization Pseudocode

The example below is **descriptive pseudocode**. A production implementation requires a vetted token validator/library and clear error policies:

~~~text
function getOrder(request, orderId):
    rawToken = extractAccessToken(request)

    context = validateAccessToken(
        rawToken,
        trustedIssuers = configuredIssuerSet,
        requiredAudience = "orders-api",
        requiredTokenProfile = configuredAccessTokenProfile
    )

    if context.invalidOrExpired:
        return HTTP_401

    if not exactScopeMatch(context.scopes, "orders:read"):
        return HTTP_403

    key = {
        issuer: context.verifiedIssuer,
        subject: context.verifiedSubject
    }

    principal = principalDirectory.resolveIdentity(
        key,
        allowedPrincipalTypes = ["HUMAN_USER", "AUTHORIZED_SERVICE"]
    )

    if principal == null or not principal.active:
        return HTTP_403

    order = ordersRepository.find(orderId)
    if order == null:
        return HTTP_404

    if not policyEngine.allow(
        principal = principal,
        client = context.verifiedClientIdIfAvailable,
        action = "order:read",
        tenant = order.tenantId,
        resource = order
    ):
        return HTTP_403

    return HTTP_200(order.toAuthorizedView())
~~~

Key points to understand:

- **`validateAccessToken`** must enforce the issuer/audience contract, trusted algorithms/keys or introspection, expiration, and token type. Never choose an algorithm simply because the sender declared it in the header.
- **`verifiedSubject`** must only come from a verified token. If a token/profile lacks a subject required by the API schema, reject it or handle it under an explicit contract; never guess identity.
- **`resolveIdentity`** must not merge issuers simply because `sub` matches; it must inspect the verified principal type.
- **`order.tenantId`** comes from server data, not merely from a client-supplied URL/header.
- **`policyEngine`** evaluates account status and current permissions. If revocation checks are needed, the system must design an appropriate SLA.
- In systems with a centralized policy store, network errors must be handled by policy; sensitive APIs must never fail open simply due to missing data.

## 11. Security Vulnerabilities Around Subject and Principal

| Bug | Consequence | Mitigation |
|---|---|---|
| Using `sub` as a unique key, ignoring issuer. | Token from issuer B can match an account from issuer A. | Key mappings by verified issuer and subject. |
| Trusting `sub` before checking signature or token status. | Forged payload can impersonate a privileged user. | Verify token per profile before reading claims as evidence. |
| Letting an ID token call a Resource Server. | Audience and token-purpose confusion. | APIs accept only access tokens of the right type/audience. |
| Confusing a client-credentials `sub` with an end-user. | A service token could exercise user account permissions. | Distinguish grant/profile, principal type, and client. |
| Merging users by matching email. | Account takeover or wrong entity linking. | Account linking with independent verification. |
| Reusing an internal ID for another account. | A new entity may inherit old data/permissions. | Stable internal identifiers, clear deletion and lifecycle policies. |
| Applying a user's role across all tenants. | Cross-organization access. | Check permissions against the resource's actual tenant. |
| Trusting `X-User-Id` from public requests. | Clients can set any arbitrary identity. | Only consume authentication context from a trusted, protected proxy/gateway. |
| Caching principals solely by `sub`. | Results from another issuer may be served by mistake. | Key caches by issuer, subject, and required context. |
| Logging raw access tokens. | Bearer tokens can be stolen and reused. | Mask/redact tokens; log only necessary verified metadata. |

### Token Substitution and Confused Identity

**Token substitution** occurs when a token valid for one purpose is wrongly accepted for another purpose. For example, a token with **`aud=dashboard-client`** must not be treated as an access token for **`orders-api`**, even if `sub` is valid and the signature verifies.

**Identity confusion** can arise when the gateway, application, and database use different keys—for instance, the gateway validates the issuer, but the API caches users solely by `sub`. To prevent this, all layers must agree on identifier structure and trust boundaries.

## 12. Identity Lifecycle Differs from Access-Permission Lifecycle

A subject can remain stable for years, while a principal's status and permissions change frequently:

1. The issuer assigns a subject to an account.
2. The application maps the subject to a principal and assigns roles per tenant.
3. An administrator revokes a role or locks the account.
4. An already-issued access token may not yet have reached its expiration time.
5. The Resource Server must enforce revocation policies and current-permission checks according to risk requirements.

**A stable identity does not mean permanent access rights.**

When using offline self-verified JWTs, a valid signature does not indicate that `roles`/`permissions` in the token are still fresh. To revoke access rapidly, you can use principal status checks, introspection, denylists, or state synchronization mechanisms. Opaque tokens also incur cache and network latency when using introspection.

Scenarios requiring specific rules:

- **Email or display name change:** do not automatically alter the external subject mapping.
- **Migration between issuers:** requires a verified identity linking/re-identification workflow, never merging by email.
- **Account deactivation:** retain the mapping for auditing where appropriate, but prevent deactivated principals from continuing to use permissions.
- **User data deletion:** never reassign a subject/internal ID in a way that grants a new entity access to old data.
- **Compromised device/session:** revoke refresh tokens/sessions and control circulating access tokens per policy.

## 13. Subject Privacy

Even a random-string subject can be a **personally correlatable identifier**. Therefore, merely omitting an email address is not a reason to share `sub` broadly.

- Minimize claims in tokens to actual needs; Orders API typically does not need date of birth or street address.
- Avoid putting emails, employee numbers, or sensitive personal data into `sub` when a stable opaque identifier can be used.
- In OIDC, **pairwise subjects** reduce the ability of clients in different sectors to correlate data solely via `sub`.
- Restrict access to external identity mapping tables, as they can link multiple identities belonging to one person.
- Minimize exposing `sub` in URLs, telemetry, logs, and exports; log only metadata necessary for operations/audits.

Pairwise subjects **do not guarantee complete anonymity**. Clients may still correlate users via other attributes if received; the full data flow must be evaluated.

## 14. Practice Exercises

Assume the following three requests use access tokens with verified signatures, valid timestamps, and valid audiences, but different contexts:

**Scenario A.**

~~~text
iss = https://idp-a.example.test
sub = 42
client_id = dashboard
~~~

**Scenario B.**

~~~text
iss = https://idp-b.example.test
sub = 42
client_id = dashboard
~~~

**Scenario C.**

~~~text
iss = https://idp-a.example.test
sub = nightly-sync-service
client_id = nightly-sync-service
grant = client_credentials per issuer profile
~~~

Evaluate:

1. **Are A and B definitely the same person?** No. Matching `sub` across different issuers does not prove the same entity.
2. **Is C an end user?** Do not assume so. Under the illustrated client-credentials model, this is a service/client principal and corresponding policies must apply.
3. **If A has the `manager` role in `tenant-blue`, can A edit `tenant-green` orders?** Only if current policy permits it; a role in one tenant does not automatically extend to another tenant.
4. **If B has the same email as A, can the two accounts be automatically merged?** No. Verified identity linking and explicit policies are required.
5. **If `sub` is valid but the token is expired, can the API grant access?** No; the token must be accepted before constructing a principal from its claims.

## 15. Implementation Checklist

When building or reviewing token security and principal identification:

- **Token source:** check issuer, audience, type/profile, expiration, and signature/trusted key or introspection.
- **Subject:** understand `sub` semantics per issuer, token type, and grant; do not mutate the string.
- **Identity key:** map by issuer and subject, plus contract-required context; maintain migration rules and never reassign IDs.
- **Principal type:** distinguish user, service, client, and actor/delegation when needed.
- **OIDC:** verify ID token against client audience; match `sub` when calling UserInfo; consider public/pairwise identifiers.
- **Account linking:** never auto-merge solely because of matching email, username, or phone number.
- **Multi-tenant:** determine the resource's tenant from a server source and check current roles/permissions in that tenant.
- **Lifecycle:** account locking, permission revocation, and bounded token/session lifetimes.
- **Audit:** avoid logging raw tokens, protect mapping data, and retain sufficient trace for incident analysis.
- **Testing:** test two issuers with the same `sub`, leading-zero subjects, misused ID tokens, service tokens impersonating users, mid-session permission changes, and cross-tenant access.

## Conclusion

**Subject (`sub`)** describes the subject according to the issuer and token semantics, while **principal** is the entity the system resolves from verified evidence and uses in the processing context. In OIDC, the ID token `sub` identifies the End-User to the issuer and is intended for the client. In OAuth 2.0 access tokens, `sub` may represent a user or a service depending on the flow and profile.

For secure handling, a Resource Server must **verify the token before trusting claims**, map external identities using **`(iss, sub)`** within the proper scope, distinguish principal types, and then check scope, current permissions, and actual tenant/resource rules. Accurate identification is a necessary condition for authorization, but it does not replace access control policy.

### References

- [RFC 7519 — JSON Web Token (JWT), Section 4.1.2: Subject](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.2)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [OpenID Connect Core 1.0 — ID Token, Subject Identifier Types](https://openid.net/specs/openid-connect-core-1_0.html)
- [OpenID Connect Core 1.0 — UserInfo Response Validation](https://openid.net/specs/openid-connect-core-1_0.html#UserInfoResponse)
