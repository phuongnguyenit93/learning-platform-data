# What Event or Attribute Does a Claim Represent?

## Learning Objectives

In the **Claims** chapter of the token security module, a *claim* is **a statement about a subject, token, authentication process, or usage context**, made by an issuer. A claim may describe an **attribute** (such as a subject identifier) or information about an **event** (such as the time when authentication occurred). However, a claim is an **assertion recorded in data**, not the actual real-world event itself, and not inherently sufficient proof to grant authorization.

After this lesson, you will be able to:

1. Define a claim in JWT/OIDC and distinguish claims about the **token**, **subject**, **authentication event**, **delegated authority**, and **application context**.
2. Accurately explain `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`, and OIDC claims such as `auth_time`, `amr`, `acr`, and `email_verified`.
3. Understand the difference between a claim value **recorded at issuance time** and the state **currently true at the time of the API call**.
4. Validate data types, semantics, and trusted sources of claims, especially for JWT access tokens, ID tokens, and opaque tokens.
5. Use claims as **verified inputs** for authorization decisions based on scope, audience, tenant, and actual resources without confusing them with absolute permissions.

## 1. A Claim Is a "Statement," Not "Self-Evident Truth"

In a JWT (JSON Web Token), a **claim** is a **name–value** pair inside a JSON object. It expresses what the token creator **asserts** about the subject or related factors:

~~~json
{
  "sub": "user-123",
  "email_verified": true,
  "auth_time": 1893455700,
  "aud": "shop-web"
}
~~~

Roughly interpreted in plain words:

- `sub = user-123`: the token describes a subject with identifier `user-123` **within the issuer's identifier namespace**.
- `email_verified = true`: the issuer has recorded that the corresponding email address was verified according to its process; this is not proof that the current email is immutable or sufficient to grant administrative privileges.
- `auth_time = 1893455700`: the issuer asserts that a **user authentication event** took place at that time (Unix time), provided this claim fits the token type and profile.
- `aud = shop-web`: the token is intended for the recipient `shop-web`; it does not mean an arbitrary API is allowed to accept the token.

This clarifies the question **"What event or attribute does a claim represent?"**: you need to know *what the claim is about*, *at what point in time*, *which issuer is making the statement*, and *which recipient is authorized to rely on that statement*.

### Three Things to Separate

| Level | Interpretation | Sufficient to Grant Access? |
|---|---|---|
| **Declared value** | JSON in the payload contains `role: "admin"`. | **No**: anyone can construct this JSON. |
| **Source-verified claim** | The JWT is verified with a trusted key and the claim has valid structure, issuer, and audience. | **Not necessarily**: the token might be for the wrong purpose, the role might be stale, or it might not apply to this resource. |
| **Authorization decision** | The API checks the appropriate claims **alongside** permissions, tenant, state, and the target object being accessed. | **May allow**, if all current policies are satisfied. |

Even with a validly signed JWT, `sub` only identifies **the subject described by the token**. With a **bearer token**, it does not prove that the presenter of the token is the original subject: a token can be stolen and replayed.

## 2. Types of Information a Claim Can Represent

Not every claim is "user information." Some claims describe the **token**, some describe an **event**, and some express **attributes or authorization conditions**.

| Category | Examples | What Does the Claim Represent? | What Must Not Be Inferred |
|---|---|---|---|
| **Issuer** | `iss` | Identity of the issuer that issued the token. | The `iss` string by itself does not prove the issuer actually signed the token. |
| **Subject** | `sub` | Principal/subject identifier defined by the issuer. | Does not guarantee the sender of the request is that user. |
| **Audience** | `aud` | The client or API the token is intended for, depending on token type. | Not a blanket permission list for every API in the same system. |
| **Token lifecycle** | `iat`, `nbf`, `exp`, `jti` | Issuance time, validity window, and token identifier. | Does not prove the current session has not been revoked or that the token is not being replayed. |
| **Authentication event** | `auth_time`, `amr`, `acr` | When authentication occurred and the recorded authentication method/context. | Does not assert that the current request just performed MFA or that the device is still secure. |
| **Identity attributes** | `name`, `email`, `email_verified` | Information known or asserted by the issuer about the subject. | Not inherently a business permission or a globally unique identifier. |
| **Access delegation** | `scope`, `roles`, `permissions` | Scope or permissions asserted under the token contract. | Does not automatically allow viewing/modifying every record. |
| **Application context** | `tenant_id`, `department` | Business-domain information placed into the token. | Not inherently standard, trusted, or fresh. |

These categories help interpret meaning, **not as a rigid taxonomy within a single standard**. The same claim can affect multiple steps: `aud` is information about the intended recipient, yet it is also a mandatory condition for an API to decide whether to accept the token.

## 3. Standard Claims in JWT: Who Issued It, for Whom, and Until When?

RFC 7519 defines several common **registered claim names**. "Registered" means the names and meanings are registered so systems understand them consistently; **it does not mean every JWT must contain all of them**. A profile such as JWT access tokens for OAuth 2.0 may impose its own mandatory requirements.

### `iss` – issuer

~~~json
{"iss": "https://auth.example.test"}
~~~

**Interpretation:** the token asserts that the issuer is `https://auth.example.test`. The Resource Server must match it against a **configured trusted issuer** and use the exact key set/endpoint of that issuer. Do not use an unverified `iss` as a reason to automatically add a new issuer to the trust list.

### `sub` – subject

~~~json
{"sub": "user-123"}
~~~

**Interpretation:** the token speaks about the subject `user-123`. The identifier must be interpreted within the **issuer's scope**; two different issuers can use the same string `user-123` for different subjects. In OIDC, the **`(iss, sub)`** pair is typically a more stable identity key than email. In the `client_credentials` flow, the subject may be an application or service principal depending on the profile, not necessarily an end user.

**Do not confuse** `sub` with `client_id`: `client_id` identifies the application to which the token was issued, whereas `sub` identifies the subject the token refers to according to the issuer's semantics.

### `aud` – audience

~~~json
{"aud": "orders-api"}
~~~

Or, if the profile supports multiple recipients:

~~~json
{"aud": ["orders-api", "reporting-api"]}
~~~

**Interpretation:** the token is intended to be processed by the stated recipients. For an **access token**, the Resource Server must be part of the granted audience; for an **OIDC ID token**, the audience usually targets the **client ID**, so an ID token must not be used in place of an API access token.

Validation must check the exact data type (string or allowed array), exact values, and profile contract. Do not validate using substring matching such as `aud.includes("orders")`, because `another-orders-api` could be accepted by mistake.

### `iat`, `nbf`, `exp` – timestamps and validity bounds

~~~json
{
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900
}
~~~

The values above are **NumericDate**: seconds since the Unix epoch, **not milliseconds** from JavaScript `Date.now()`. They express:

- **`iat` – issued at:** when the token was issued. This is a statement about the **token issuance event**, not when the user authenticated.
- **`nbf` – not before:** the token must not be accepted before this time.
- **`exp` – expiration:** the token must not be accepted on or after the expiration time.

Typically the time condition is `now >= nbf` and `now < exp`, possibly accounting for a small clock skew per policy. **`iat` does not by itself guarantee the token is "fresh"**; if an API needs to limit token age, it must enforce its own rule.

A JWT still has a valid signature after it expires: **a signature does not replace checking `exp`**. A token with `exp` in the future also does not indicate that the account has not been locked or that permissions have not been revoked.

### `jti` – JWT ID

~~~json
{"jti": "session-a-token-438f"}
~~~

**Interpretation:** an identifier for the JWT, which can be used for sanitized logs, revocation lists, or replay detection mechanisms **if the system has corresponding rules and state storage**. Simply adding `jti` does **not** turn an access token into a one-time-use token and does not by itself prevent an attacker from replaying a copied bearer token.

### Quick Reference Table

| Claim | Statement About | Common JWT Type | What Needs to Be Checked? |
|---|---|---|---|
| `iss` | Issuing authority | String | Trusted issuer, keys bound to the right issuer. |
| `sub` | Subject | String | Interpretation per issuer and profile. |
| `aud` | Recipient | String or array of strings | Audience intended for the current endpoint. |
| `exp` | Expiration bound | NumericDate | Do not accept on or after `exp`. |
| `nbf` | Validity start time | NumericDate | Do not accept before `nbf`. |
| `iat` | Token issuance event | NumericDate | Token age if required by policy. |
| `jti` | Token identifier | String | Identification, revocation, or tracking policy if applicable. |

## 4. Authentication Event Claims in OIDC

OIDC layers identity authentication information on top of OAuth 2.0. In OIDC, an **ID token** is provided to the **client** to represent the result of user authentication. Several claims help the client understand **when** and **how** authentication took place.

Illustrative **ID token payload example**:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "shop-web",
  "iat": 1893456000,
  "exp": 1893456900,
  "auth_time": 1893455700,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:strong",
  "nonce": "opaque-client-request-value",
  "email": "user@example.test",
  "email_verified": true
}
~~~

**Note:** these fields do not have to appear simultaneously in every ID token. Most values are examples for learning semantics, not an assertion that `urn:example:assurance:strong` represents a globally standardized assurance level.

### `auth_time` – when did the login/authentication event occur?

`auth_time` records the time of **End-User authentication** reported by the OpenID Provider (OP), in NumericDate. It is **different** from `iat`:

~~~text
auth_time = 10:00    # User completed authentication
iat       = 10:25    # OP issued an ID token later
~~~

The two timestamps can differ because a login session already existed, a token was re-issued, or other interactive flows occurred. If business logic requires recent authentication to confirm a sensitive operation, evaluate `auth_time` and your **reauthentication/step-up** policy—do not simply look at `iat` and conclude the user "just logged in."

### `amr` – authentication methods used

`amr` (Authentication Methods References) can be an array containing the methods used during authentication, such as the example `["pwd", "otp"]`. The meaning of the codes must follow the provider's definitions and contract; do not assume every `otp` value achieves the same assurance level or that a code automatically confirms compliant MFA.

### `acr` – authentication context/assurance class

`acr` (Authentication Context Class Reference) indicates the authentication context class the OP asserts was satisfied. Specific values depend on the agreement between the client and the OP. Applications must explicitly define **which class is sufficient for sensitive actions**, rather than merely checking that the claim exists.

### `nonce` – binding the OIDC response to the request

In OIDC flows that use `nonce`, the client generates an unpredictable value and verifies that the returned ID token has a **nonce matching the initial authentication request**. This binds the response to the request session and helps mitigate certain replay/response-mixing attacks. **The ID token `nonce` is not a general-purpose anti-replay mechanism for all bearer access tokens**.

### `email`, `email_verified` – attributes at the time known to the issuer

- `email` is information about an email address; it can change and is not necessarily unique across the entire system.
- `email_verified` indicates that the OP performed an email control verification step under its policy at the time of recording; it is **not** equivalent to a legal certificate, application access permission, or immutable identifier.

You should not automatically grant the `admin` role based on an email address having a specific domain without explicit identity/organization verification and clear policy. Using `(iss, sub)` for stable identity linking is usually more appropriate than using email as a primary key.

**Important:** these OIDC claims do not turn an **ID token** into an access token. Business APIs must require an access token with the appropriate audience/purpose and check the API's own permissions.

## 5. Claims for Authorization in Access Tokens

An **access token** is used to request access to a **Resource Server**. Claims in a JWT access token, or equivalent metadata from introspecting an opaque token, usually help the Resource Server determine the **granted scope**.

Example of an **illustrative** JWT access token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "tenant_id": "tenant-a",
  "iat": 1893456000,
  "exp": 1893456900
}
~~~

Different groups of information:

- `sub` and `client_id` refer to the **subject** and **client**; they are not interchangeable.
- `aud` identifies the **Resource Server** authorized to accept the token.
- `scope` states the authorization scope granted under the AS–RS contract.
- `tenant_id` is a **system-specific** claim to help evaluate tenant context; it is not a mandatory claim of every JWT.

### `scope` Differs from `role` and `permission`

Suppose `scope="orders:read"`. The token allows the client to **request** read operations on orders that the subject is permitted to access; it **does not automatically grant permission to read all orders**.

| Information | Example | Meaning | Insufficient to Conclude |
|---|---|---|---|
| **Scope** | `orders:read` | Granted API access scope. | Allowed to read someone else's orders. |
| **Role** | `support-agent` | Business role under system policy. | Support across all tenants. |
| **Permission** | `orders:read:any` | Specific operation permission defined in the application. | Bypassing tenant/data-state constraints. |
| **Ownership** | `order.ownerId == sub` | Relationship between principal and record. | Permission to delete or issue a refund. |

`scope` is a common claim name in **JWT access token profiles**, such as RFC 9068; its representation may differ when the AS and API use another contract. `roles`, `permissions`, and `tenant_id` are common application-level names, **not mandatory registered JWT claims**. Always clearly specify which claims are issued, their data types, and where they are allowed to be used.

### Principal, Action, Resource, Context

A practical authorization decision can be viewed as:

~~~text
authorize(principal, action, resource, context) -> PERMIT or DENY
~~~

Example:

~~~text
principal: user-123, tenant-a
action:    orders:read
resource:  order-42, owner=user-999, tenant-b
context:   request arriving from shop-web application
token:     aud=orders-api, scope=orders:read, unexpired
decision:  DENY unless explicit cross-tenant authorization exists
~~~

A token can pass the verification layer and still **be denied** at the object-level authorization layer. Lacking this layer leads to **BOLA/IDOR** risks and cross-tenant access.

## 6. Is a Claim a Snapshot of Current State?

Many claims reflect information **at the time the issuer recorded it or issued the token**. A valid signature later only proves the token was not tampered with relative to the trusted key; it **does not automatically update** claim contents when the world changes.

### Scenario: Permission Revoked While JWT Is Still Valid

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant C as Client
    participant Admin as Administrator
    participant API as Orders API
    AS-->>C: JWT with permission=orders:write, exp in 15 minutes
    Admin->>AS: Revoke user's permission
    C->>API: Send old unexpired JWT
    API->>API: Check signature and exp: still valid
    Note over API: Permission in JWT may be a stale snapshot
    API->>API: Check current policy/permissions if business logic requires
    API-->>C: Allow or deny according to current policy
~~~

Examples of claims that can become **stale**:

| Claim/Info | What Can Change After Issuance | Mitigation |
|---|---|---|
| `roles` / `permissions` | User loses privileges or transfers departments. | Appropriate TTL; check current permissions for sensitive actions. |
| `tenant_id` / membership | Subject leaves tenant or is removed from a group. | Verify membership per policy and enforce tenant isolation on the API side. |
| `email` / `email_verified` | Email changes or ownership changes. | Do not use email as a stable authorization key; update identity source. |
| `auth_time` / `amr` / `acr` | Old authentication step is no longer "recent" enough for a new operation. | Require reauthentication or step-up as needed, verifying results per profile. |
| `sub` / account status | Account is locked even though subject remains the same identifier. | Check session/account status or revocation mechanisms. |

**Locally self-verified JWT:** if the API only checks signature, issuer, audience, and `exp`, an already-issued access token may continue to be accepted until it expires. **Opaque token with introspection:** centralized state can update faster, though introspection caching still introduces latency. Therefore, TTL, revocation, and permission-freshness policies must align with risk level.

### Event Claims Are Not a Comprehensive Audit Log

`iat` indicates when the token was issued; `auth_time` indicates when user authentication occurred as asserted by the OP. These values **do not replace** independent audit logs, state-update histories, verified IP addresses, or transaction evidence. A system needing to prove a legal/business event chain must maintain its own appropriate audit sources.

## 7. Data Types, Claim Names, and Interpretation Contracts

A JSON payload can contain **strings, numbers, booleans, arrays, objects, or null**. However, each standard or profile claim has a **specified type and semantics**. Do not perform implicit type coercion to make a malformed token acceptable.

Example:

~~~json
{
  "sub": "user-123",
  "aud": ["orders-api"],
  "exp": 1893456900,
  "email_verified": true,
  "amr": ["pwd", "otp"],
  "scope": "orders:read orders:write",
  "tenant_id": "tenant-a"
}
~~~

### Data Type Pitfalls

1. `"exp": "1893456900"` is a **string**, not a NumericDate as required by the `exp` claim. Do not silently convert it and ignore the profile violation.
2. `"email_verified": "false"` is a non-empty string; in some languages or libraries, coercing it to boolean can yield **true**. For OIDC, handle **boolean `false`** strictly.
3. `"aud": "orders-api"` and `"aud": ["orders-api"]` are two forms supported by JWT; only accept the type and cardinality permitted by your token profile.
4. `"scope": "orders:read orders:write"` is a space-delimited string of scope values per common OAuth/JWT access token profile representation. Do not validate via substring matching—for instance, `scope.includes("orders:read")` can mistakenly match `orders:read:all`.
5. `"roles": ["admin"]` is not equivalent to `"roles": "admin"`; the app needs an explicit data-type contract rather than guessing.
6. `null`, an **absent** claim, and an empty string are distinct cases. If a claim required for an authorization decision is not validly present, the API must **deny** under fail-closed (default-deny) principles.

### Claim Name Categories in JWT

RFC 7519 distinguishes:

| Name Category | Meaning | Examples |
|---|---|---|
| **Registered claim names** | Names registered with standard semantics. | `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`. |
| **Public claim names** | Names defined by users, which should be registered or use collision-resistant names per RFC rules. | A URI identifier designed to avoid collisions. |
| **Private claim names** | Names agreed upon between two or more parties. | `tenant_id`, `department`, `permissions` in a private contract. |

For custom claims, clearly document **type**, **source of truth**, **freshness**, **sensitivity**, **intended audience**, and **authorization semantics**. If multiple teams use the same name `role` with different meanings, **claim confusion** easily occurs. Using namespaced names or clear conventions reduces collisions, but **does not replace verification and authorization**.

## 8. What Verification Layers Must a Trusted Claim Pass Through?

Before using a claim, the API must evaluate the **entire token containing it**.

~~~mermaid
flowchart TD
    A["Client presents token"] --> B{"Valid format, type, and size?"}
    B -- No --> X["401 / Reject"]
    B -- Yes --> C{"Trusted verification source?"}
    C -- No --> X
    C -- Yes --> D{"Valid JWT signature / trusted introspection?"}
    D -- No --> X
    D -- Yes --> E{"Valid iss, aud, exp, nbf, token purpose, and status?"}
    E -- No --> X
    E -- Yes --> F{"Valid types and semantics of required claims?"}
    F -- No --> X
    F -- Yes --> G{"Sufficient scope, current policy, and resource permissions?"}
    G -- No --> Y["403 / Reject"]
    G -- Yes --> Z["Allow operation within scope"]
~~~

**For signed JWTs (JWS):** Base64URL parsing/decoding only lets you read the payload; it does **not** verify the issuer. The API must verify the signature using keys belonging to the configured issuer, restrict accepted algorithms, and validate claims. **For encrypted JWTs (JWE):** successful decryption does not necessarily prove the issuer; if the profile requires a signature, the corresponding signing layer must be verified, e.g., a nested JWT. **For opaque tokens:** the API retrieves state/metadata from a trusted introspection service or lookup store, never guessing claims from token appearance.

Do not fetch signing keys from a URL or issuer suggested by an unverified token; do not accept algorithms outside the API's policy. Likewise, do not accept an **ID token** or **refresh token** as an access token simply because they contain familiar claims.

### Resource Server Enforcement Pseudocode

~~~text
request GET /orders/42 with Bearer <access-token>

policy = trustedConfiguration("orders-api")
verified = verifyTokenForResourceServer(request.token, policy)
    # JWT: trusted issuer/signing key/alg + required claims
    # Opaque: authenticated introspection + active/metadata
if not verified:
    return 401

claims = verified.claims
require claims.audience matches "orders-api"
require claims.tokenType == access_token
require claims.notExpired and claims.notBeforeSatisfied

if "orders:read" not in normalizedGrantedScopes(claims):
    return 403

order = repository.get("42")
if order is absent:
    return 404

principal = verifiedPrincipalFromClaims(claims)
if not canRead(principal, order, currentPolicy):
    return 403  # or 404 per existence-protection policy

return 200 with allowed order fields
~~~

This is **pseudocode for control ordering**, not the syntax of a specific library. The choice of mandatory claims and expected values must be defined by the **contract between the issuer and the Resource Server**. A JWT having a `scope` claim does not require every system to structure its principal in this exact way.

## 9. Java Example: Reading Verified Claims, Not Manually Parsing Tokens

Once a standard security layer in the application has verified the **access token intended for this API**, the service can use normalized attributes to make authorization decisions. The following example illustrates **only the Java policy portion**, excluding JWS/JWE/introspection verification:

~~~java
import java.util.Objects;
import java.util.Set;

record VerifiedPrincipal(
    String subject,
    String tenantId,
    Set<String> scopes,
    boolean active
) {}

record Order(String id, String ownerId, String tenantId) {}

final class OrderAuthorization {
    static boolean canRead(VerifiedPrincipal principal, Order order) {
        if (principal == null || order == null || !principal.active()) {
            return false;
        }
        if (principal.scopes() == null
                || !principal.scopes().contains("orders:read")) {
            return false;
        }
        if (principal.subject() == null || principal.subject().isBlank()
                || principal.tenantId() == null || principal.tenantId().isBlank()) {
            return false;
        }
        if (!Objects.equals(principal.tenantId(), order.tenantId())) {
            return false;
        }
        return Objects.equals(principal.subject(), order.ownerId());
    }
}
~~~

The layer constructing `VerifiedPrincipal` **must** obtain data from the token verification result, and at appropriate risk levels must check current account/tenant status. `Order` must come from a **trusted database**, never using a client-supplied object as the basis for ownership. `write`, `cancel`, or administrative actions require separate policies; `orders:read` does not imply those permissions.

### Why Not Use `email` as the Primary Identifier?

Suppose an API looks up a user by `email` and allows loading data for any account with a matching email. Email addresses can change or be recycled; different OPs may report the same email, and verification status carries meaning only under each OP's policy. With OIDC, you should **link identities by verified `(iss, sub)`** and use an internal ID to manage resources and permissions. Email can still serve for display/contact purposes, but it is not inherently sufficient as an authorization key.

## 10. Claim Misconceptions That Commonly Create Security Bugs

| Misconception | Why Is It Wrong? | Correct Understanding |
|---|---|---|
| "Having `sub` and `role` in the JWT means the user is authenticated." | JSON can be forged; the JWT may have an invalid signature, issuer, audience, or expiration. | Verify the token against a trusted policy before using claims. |
| "`iat` is the last login time." | `iat` is **token issuance time**, which can be far from `auth_time`. | Use `auth_time`/reauthentication policy when authentication freshness is required. |
| "`email_verified=true` means the email is always accurate and carries company permissions." | It is an OP assertion per its verification process, not a business permission. | Link durable identities and check permissions in the target system. |
| "`scope=orders:read` allows reading all orders." | Scope does not indicate who owns a record or which tenant it belongs to. | Enforce object-level authorization. |
| "`aud` containing a similar API name is good enough." | Substring matching expands the audience beyond what was intended. | Match audience strictly per standard and contract. |
| "If `exp` hasn't arrived, the token is definitely not revoked." | Expiration and revocation are two separate mechanisms. | Apply status/TTL checks as required. |
| "Having `jti` prevents replay." | `jti` is only an identifier; there is no automatic state check. | Implement explicit replay protection if required. |
| "`roles` and `permissions` are mandatory claims in every JWT." | Names may be private claims or profile-defined. | Consult the token/profile contract of each AS and API. |
| "The ID token has `email`, so it can be sent to the API instead of an access token." | ID tokens are for OIDC clients, with a different audience and purpose. | Resource Servers must only accept valid access tokens. |
| "Seeing `otp` in `amr` means all sensitive operations are allowed." | Assurance level, freshness, and transaction type depend on policy. | Evaluate `acr`/`amr`/`auth_time` per contract and step-up when needed. |

## 11. Self-Check Scenarios

**Scenario A – Token has a valid signature, but permission claims are stale.** A JWT access token has `roles=["finance-admin"]` and 15 minutes remaining before expiration. An administrator just revoked the role. The API only verifies the signature and `exp`, then allows a refund. Where is the weakness?

**Explanation:** Claims reflect state at the time the token was issued. For sensitive operations, the system needs sufficiently fast update/revocation policies and current-permission checks rather than treating roles inside a token as always-current data.

**Scenario B – Distinguishing authentication time from token issuance.** An OIDC ID token has `auth_time=10:00` and `iat=11:00`. The application requires the user to have reauthenticated within 5 minutes before changing their password. Is checking `iat` alone sufficient?

**Explanation:** No. `iat` only indicates when the token was issued. You must evaluate `auth_time` and enforce reauthentication or step-up per policy.

**Scenario C – Missing or wrong-type claim.** An API receives `"exp": "1893456900"` as a string. Should it be treated as valid after implicit type coercion?

**Explanation:** No. `exp` is a NumericDate per the standard; a token with the wrong type or failing profile requirements must be rejected under a consistent verification policy.

**Scenario D – Using email to link accounts.** Two issuers issue ID tokens for two different people who share the same email. Can they be treated as the same principal?

**Explanation:** No. Email is not a globally immutable identifier; in OIDC, a verified `(iss, sub)` pair is the appropriate basis for identity linking, combined with internal account management rules.

**Scenario E – Right scope, wrong resource.** A valid JWT for `orders-api` has `scope=orders:read`, the subject belongs to tenant A, but the order belongs to tenant B. Should the API return the order?

**Explanation:** No, unless the system has explicitly granted and verified cross-tenant permissions. A scope claim does not replace record-level policy.

**Scenario F – Copied bearer token.** An attacker obtains a JWT with `sub=user-123`, `jti`, and a valid signature. The token has not expired. Does the `jti` claim by itself stop the attacker from calling the API?

**Explanation:** No. If the API accepts pure bearer tokens without replay/revocation controls, a copied token can be used within its scope of permissions. Mitigate risk with TLS, secure storage, not logging tokens, narrow TTL/scope/audience, and consider DPoP/mTLS when sender binding is needed.

## Checklist When Designing and Reading Claims

1. **Define meaning:** does each claim speak about the token, subject, authentication event, context, or permission? Clearly state the issuer and intended recipient.
2. **Define types:** `exp`/`iat`/`nbf` are NumericDate, `email_verified` is boolean in OIDC, `aud` supports string/array per profile, and scopes have a clearly specified structure.
3. **Define trust source:** signature/JWE/introspection must be verified before using data; never trust manually decoded payloads or client-submitted claims.
4. **Define time semantics:** distinguish `iat` from `auth_time`, attributes at issuance time from current state, and define acceptable revocation latency.
5. **Define purpose:** access tokens are for APIs, ID tokens are for OIDC clients, refresh tokens are used at the token endpoint; never interchange them just because they are all JWTs.
6. **Define permission boundaries:** audience matches the API, scope matches the action, and principal/tenant/ownership/specific permissions match the resource.
7. **Minimize sensitive data:** only include genuinely needed claims in tokens; signed JWS payloads are readable, and tokens can pass through logs/intermediaries if poorly designed.
8. **Test rejection cases:** absent claims, `null`, wrong types, wrong issuer/audience, expired tokens, stale roles, wrong tenant, revoked tokens, and replayed bearer tokens.

## Key Takeaways

**A claim is a structured assertion made by an issuer about a subject, token, authentication event, or authorization context.** `iat` speaks to the token issuance event; `auth_time` speaks to the user authentication event; `sub` and `email` describe identity/attributes; `aud`, `exp`, and `scope` establish usage boundaries. **An assertion is only trustworthy under the right verification model and at the right time**, and it must still pass through authorization policies for the actual resource. No single claim replaces full token verification, lifecycle protection, revocation, or replay defense.

### References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 – JSON Web Token Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [OpenID Connect Core 1.0 – ID Token and Standard Claims](https://openid.net/specs/openid-connect-core-1_0.html)
- [RFC 8176 – Authentication Method Reference Values](https://www.rfc-editor.org/rfc/rfc8176)
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
