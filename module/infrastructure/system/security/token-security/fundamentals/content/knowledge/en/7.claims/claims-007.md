# Scope Claim

In OAuth 2.0, **scope** is how a client expresses the access scope it requests and that the Authorization Server (AS) permits. When an access token carries that information, the **scope claim** lets the Resource Server (API) know which operational permissions the token was granted under the system's contract. For example, a token with `orders:read` may be used to request reading orders, whereas `orders:write` is a separate scope that must be granted independently if the API requires it.

This lesson belongs to the **Claims** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The focus is on properly understanding scope in the trust model of JWTs, opaque tokens, access tokens, and refresh tokens; how the AS issues it, how the API validates it, bounding audience, time, and data permissions, and handling revoked or stolen tokens.

**Core message:** the scope claim is only **one input** to an authorization decision. The API must only use it **after the token has been verified**, and must only allow the operation when the user or client actually has permission on the target resource.

## 1. What Is Scope, and What Is a Scope Claim?

Three terms commonly appear at different stages:

| Concept | Where Does It Appear? | Meaning |
|---|---|---|
| **Requested scope** | Client sends `scope` in the authorization request or token request | Permissions the client **wants to request**; not yet granted permissions |
| **Granted scope** | AS decides after checking client, grant, consent, and policy | Permissions **actually approved** for the grant/token |
| **Scope claim** | A `scope` attribute may appear in a JWT access token or introspection response | How the Resource Server learns the granted permission scope to validate requests |

Example:

~~~text
Client requests:    orders:read orders:write
AS approves only:   orders:read
API needs read:     orders:read       -> may pass scope check
API needs delete:   orders:delete     -> missing scope, deny
~~~

Even if the client sent `orders:write`, the AS is under no obligation to grant that scope. Clients and APIs must rely on **what was actually granted**, not what appeared in the initial request.

**Scope is not a credential.** The string `orders:read` by itself does not prove the sender logged in or is allowed access. It only carries security value when bound to a trusted token/state, with the right issuer and audience, still valid, and cross-checked by the API against policy.

## 2. Trust Model of the Scope Claim

~~~mermaid
flowchart LR
    U["User / authorized party"]
    C["Client: orders-web"]
    AS["Authorization Server"]
    API["Resource Server: Orders API"]
    DB[("Orders + ACL/tenant policy")]

    C -->|"Request orders:read orders:write"| AS
    U -->|"Authenticate / consent when needed"| AS
    AS -->|"Evaluate client, grant, policy"| AS
    AS -->|"Issue access token: orders:read"| C
    C -->|"GET /orders/123 + access token"| API
    API -->|"Verify token, scope"| API
    API -->|"Check order owner"| DB
    DB -->|"Authorized data"| API
~~~

Each party answers a different question:

1. **Client:** what permissions do I need to perform this feature?
2. **User, admin, or policy:** should the client be allowed to use the requested scope?
3. **Authorization Server:** do the client, grant, authorized party, and policy allow issuing this scope at issuance time?
4. **Resource Server:** is the access token valid, intended for this API, and holding the required scope?
5. **Data authorization layer:** does this subject/client have permission on the **specific order**?

A common mistake is skipping step 5. A valid access token with `orders:read` does not automatically grant access to view all orders across all users or all tenants.

## 3. Scope Syntax in OAuth 2.0

In OAuth 2.0, a standard `scope` value is represented as a **list of ASCII space-delimited (`SP`) scope tokens**. Each scope token is a non-whitespace character sequence; exact names are defined by the AS and API.

Examples:

~~~text
orders:read
orders:read orders:write
profile email
https://api.example.test/orders.read
~~~

Key points to remember:

- **Spaces delimit scopes**, not commas or semicolons by default.
- **Scope tokens are case-sensitive** per OAuth: `orders:read` differs from `Orders:Read` unless the system contract defines another mechanism.
- **Order carries no hierarchy**; `orders:read orders:write` and `orders:write orders:read` generally express the same permission set.
- **Do not assume inherited permissions:** `orders:admin` does not automatically imply every other scope, and `orders:write` does not automatically include `orders:read`.
- **Do not assume scope is a URL:** colons, hyphens, or URLs can be part of a scope name if the AS/API supports them; meaning must be defined in system documentation.

Per RFC 6749 syntax, scope tokens belong to an allowed ASCII character set; space is used as the delimiter, while double quotes and backslashes are excluded from scope-token characters. Systems should use clear, stable, unambiguous scope names and validate syntax/token profile strictly.

### Is `scope` a String or an Array?

Under the **RFC 9068 JWT access token profile**, the `scope` claim, if present, is a space-delimited **string** of scopes:

~~~json
{
  "scope": "orders:read orders:export"
}
~~~

Some identity providers use a custom field such as `scp`, which may be represented as a string or an array under their contract:

~~~json
{
  "scp": ["orders:read", "orders:export"]
}
~~~

The `scp` example above only illustrates a **provider-chosen profile**; it is not the default replacement for the `scope` claim in RFC 9068. The Resource Server must know which format it accepts. Never automatically treat every similarly named claim (`scope`, `scp`, `roles`, `permissions`) as equivalent.

### What If the `scope` Claim Is Missing?

Not every access token is required to have the exact same claim structure. For an API whose endpoint requires a specific scope, **without corresponding trusted permission scope information, access must not be granted**. The API may obtain permissions from introspection results, the token profile, or another trusted policy source; never default to `admin` or `read-all` when the claim is absent.

In an authorization/token request, if the client omits `scope`, the AS may apply default scopes or deny under OAuth policy. That is different from a Resource Server guessing permissions for a token lacking `scope`.

## 4. How `scope` Differs from Claim, Role, Permission, and Audience

A **claim** is an attribute expressed in a token or verification result, e.g., `iss`, `sub`, `aud`, `exp`, `scope`. **Scope is a claim with specific permission semantics** when defined by the token profile.

| Component | Question Answered | Example | Must Not Be Confused With |
|---|---|---|---|
| `scope` | Which **operation scopes** were granted to the token? | `orders:read` | Ownership of all orders |
| `iss` | Who issued the token? | `https://auth.example.test` | Trusted issuer assertion before verification |
| `aud` | Which **API/recipient** is the token intended for? | `https://orders-api.example.test` | Client ID or scope name |
| `sub` | Who is the subject per issuer/profile contract? | `user-42` | Sufficient proof to modify someone else's data |
| `client_id` / `azp` | Application issued the token or authorized party, depending on profile | `orders-web` | User identity |
| `roles` / `permissions` | System-specific role/permission information | `manager`, `order:approve` | Standard generic OAuth scope |
| **ACL/ABAC/ReBAC** | What can the subject/client do on a **specific object**? | User 42 owns order 123 | Permissions inferred solely from scope |
| **Consent/grant** | What did the authorizing entity approve for the client? | Approved `orders:read` | Token signature or validity status |

**Audience differs from scope:** an access token intended for the Billing API must not be accepted by the Orders API just because it happens to carry `orders:read`. The API must check `aud` before using the `scope` claim.

**Role differs from scope:** a user holding the `ADMIN` role in an organization might still be using an access token granted only `orders:read`. If an endpoint requires `orders:write`, **the user's underlying role does not automatically expand the token**. The reverse is also true: an `orders:read` scope cannot override a tenant rule or ACL barring the user from viewing that order.

## 5. Scope in the OAuth 2.0 Authorization Code + PKCE Flow

Suppose client `orders-web` requests to read and export orders. The AS supports Authorization Code + PKCE; OIDC may also be used if the app needs user sign-in.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Orders API

    C->>AS: /authorize?scope=orders:read orders:export + state + PKCE
    AS->>U: Authenticate / request consent if needed
    AS->>AS: Validate grant and allowed scopes
    AS-->>C: Callback authorization code + state
    C->>C: Verify state
    C->>AS: /token: code + code_verifier
    AS->>AS: Verify code, PKCE, client, and policy
    AS-->>C: Access token with granted scopes
    C->>API: GET /orders/123 + Bearer token
    API->>API: Verify token + scope + data permissions
    API-->>C: Authorized data
~~~

### 5.1. Client Sends Requested Scopes

Simplified authorization request example:

~~~http
GET /authorize?response_type=code&client_id=orders-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread%20orders%3Aexport&state=<STATE>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

`scope=orders%3Aread%20orders%3Aexport` URL-decodes to `orders:read orders:export`. The `%20` here is **URL percent-encoding**, not a literal percent sign in the scope name.

The client's requested scopes are an input for AS evaluation. The AS must still verify the client, registered callback, code challenge, user state, grant, consent, and resource policies. **There is no mechanism allowing a client to grant itself scopes by adding text to a URL.**

### 5.2. AS Decides to Grant Fewer Scopes Than Requested

Suppose the user approves reading orders, not exporting data. The AS can narrow the grant to `orders:read`. After the client exchanges the valid authorization code at the token endpoint, illustrative response:

~~~json
{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

In OAuth 2.0, **when the granted scope differs from the requested scope**, the AS must return the `scope` parameter in the token response so the client knows the actual granted scope. When unchanged, the token response may omit repeating `scope` per protocol rules; the client must still rely on the contract and trusted grant evidence, never inferring from unverified payloads.

The client must not invoke export functionality simply because it previously requested `orders:export`. If additional permissions are needed, the client must follow the appropriate AS authorization flow.

### 5.3. API Validates Actual Scopes

The client calls:

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer <ACCESS_TOKEN>
~~~

The API must verify the token first, then check `orders:read` and verify ownership of order `123`. When the client calls `POST /orders/export`, if the endpoint requires `orders:export`, a token with only `orders:read` must be rejected.

**Scopes granted in the token can be read after JWT verification or retrieved from introspection.** The API never uses a `scope` parameter sent by the client in the business request's query/body as an authorization source.

## 6. Scope Claim in a JWT Access Token

A **signed** JWT access token (JWS) may contain a payload like:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "client_id": "orders-web",
  "scope": "orders:read orders:export",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000600,
  "jti": "at-1001"
}
~~~

This is an **illustrative payload**, not a complete JWT with a valid signature. Timestamps are Unix seconds for illustration. A real token must also include a protected header, signature, and profile-compliant attributes.

- `scope` is the scope granted to **this token**, not the entirety of `user-42`'s underlying privileges.
- `aud` restricts the token to the Orders API. Any other API must reject the token if it is not within the valid audience.
- `client_id` identifies the client per profile; `sub` identifies the subject in the issuer's context. The two claims serve distinct roles.
- `exp` and `nbf` bound validity time; scope does not allow an API to bypass expiration.
- `jti`, if present, is a JWT identifier that can aid tracking/revocation; by itself it does not prove the token has not been revoked.

A typical JWS string has three dot-separated parts `header.payload.signature`. **Base64url decoding the payload only lets you read JSON; it does not verify the signature.** Changing `scope` to `orders:admin` and re-encoding invalidates the old signature. The Resource Server must verify the signature using keys, issuer, and algorithms configured as trusted.

### Process the Resource Server Must Follow

1. Receive the access token via a supported channel (typically the `Authorization: Bearer` header over HTTPS).
2. Validate structure/token type, length/size limits, and allowed algorithms; never trust decoded claims upfront.
3. Verify the signature with trusted keys for the issuer; never fetch JWKS from arbitrary URLs in token headers.
4. Strictly validate `iss`, `aud`, `exp`, `nbf` if present, and mandatory profile claims. Small configured clock skew may be applied.
5. Extract the **verified scope claim** per profile, e.g., a space-delimited `scope` string in RFC 9068.
6. Verify the token's scope set contains the **exact** scope required by the endpoint; never auto-expand or change casing.
7. Check subject/client/tenant and permissions on the **actual record** or operation.
8. Enforce additional revocation status, key binding, or other policies if required by the system.

**Checking `scope` while skipping `aud` is a token confusion flaw.** **Checking `scope` while skipping object-level authorization is a BOLA/IDOR flaw.** Both can lead to unauthorized access despite a valid token signature.

## 7. Scope in Opaque Tokens and Introspection

An **opaque access token** does not let the Resource Server read claims from the token string itself. The API typically uses **token introspection** or looks up corresponding state provided by a trusted AS.

Illustrative introspection request:

~~~http
POST /introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <AUTHENTICATED_RESOURCE_SERVER_CREDENTIALS>

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Example response when the token is active:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read",
  "exp": 1800000600
}
~~~

`scope` in an introspection response is trusted **when** the response comes from the right AS over a protected connection and authentication mechanism. The API must still check `active: true`, audience, scope, and resource policies. If `active: false`, the API must reject; never use any other claim to "rescue" an inactive token.

**Watch out for caching:** caching introspection responses for too long can cause the API to keep honoring old scopes/status after a grant or token is revoked. Cache TTL must be bounded by `exp` and revocation requirements. Do not assume introspection always returns every JWT claim; returned fields depend on the AS, introspection client permissions, and contract.

## 8. Using Scope in Java: Exact Matching

For a space-delimited `scope` string, the Resource Server should parse it into a **verified set of scopes** and match exact elements rather than doing substring searches.

The Java 11+ example below handles only **a scope claim already produced by a trusted token verification component**. It does **not** verify JWTs/opaque tokens and must never be run directly on a manually decoded payload.

~~~java
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

public final class ScopePolicy {
    private ScopePolicy() {}

    // Only call after JWT verifier/introspection has verified the token.
    public static Set<String> parseVerifiedScope(String scopeClaim) {
        if (scopeClaim == null || scopeClaim.isBlank()) {
            return Collections.emptySet();
        }

        Set<String> scopes = new HashSet<>();

        // OAuth scopes are ASCII space-delimited tokens.
        for (String item : scopeClaim.split(" ")) {
            if (!item.isEmpty()) {
                scopes.add(item);
            }
        }

        return Collections.unmodifiableSet(scopes);
    }

    public static boolean hasAllRequired(
            Set<String> verifiedScopes,
            Set<String> requiredScopes
    ) {
        return verifiedScopes.containsAll(requiredScopes);
    }
}
~~~

Usage:

~~~java
Set<String> granted = ScopePolicy.parseVerifiedScope(
        "orders:read orders:export"
);

boolean mayRead = ScopePolicy.hasAllRequired(
        granted, Set.of("orders:read")
); // true

boolean mayDelete = ScopePolicy.hasAllRequired(
        granted, Set.of("orders:delete")
); // false
~~~

This function illustrates **exact set membership** logic only. In production, your library or integration layer must also verify the claim's type is string per token profile, validate allowed scope formats, check issuer, audience, signature/time/status, and map to appropriate authorities. Never accept a client-supplied `scope` value from the HTTP request.

### Two Very Dangerous Matching Mistakes

**Mistake 1 — Using `contains` on an unsplit string:**

~~~java
String scope = "orders:read-all";

// WRONG: returns true even without the exact scope "orders:read".
boolean allowed = scope.contains("orders:read");
~~~

**Mistake 2 — Treating scopes as an ad-hoc hierarchy:**

~~~text
Token has:          orders:write
Endpoint requires:  orders:read
Wrong assumption:   write always implies read
Right conclusion:   only equivalent if the API contract
                    explicitly defines and policy checks it.
~~~

**Rule:** match exact values per contract. If the API has composite permissions like `orders:*` or an admin scope covering multiple operations, define an **explicit, controlled mapping policy**; never implement prefix wildcards or infer permissions from scope names.

### Necessary Conditions for an Endpoint

~~~text
GET /orders/123:
    valid token (issuer, audience, time, signature/status)
    AND exact scope "orders:read"
    AND tenant constraint
    AND user/client mayRead(order 123)

POST /orders/export:
    valid token
    AND exact scope "orders:export"
    AND policy permits exporting this data set
~~~

An endpoint may require **all** listed scopes or **any one** of multiple scopes; AND/OR logic must be defined explicitly by policy. Never default to `containsAny` when business rules require all scopes.

## 9. HTTP 401, 403, and `insufficient_scope`

OAuth 2.0 Bearer Token Usage specifies how Resource Servers report certain token errors. Distinguish two cases:

| Scenario | Typically Appropriate Response | Meaning |
|---|---|---|
| Missing token, or wrong signature/expired/wrong audience | `401 Unauthorized`; optionally with `WWW-Authenticate: Bearer` and appropriate error | API has no valid credential |
| Valid token lacking an endpoint-required scope | `403 Forbidden`, typically with `WWW-Authenticate: Bearer error="insufficient_scope"` when applicable | Valid credential, insufficient operation scope |
| Token has scope, but subject lacks object permissions | `403` or `404` per resource-existence-hiding policy | Resource permission error; should not trigger blind refresh |
| Introspection reports `active: false` | Handle as invalid token | Do not use expired/inactive claims |

Example challenge for insufficient scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:export"
~~~

The `scope` field in the challenge indicates the required scope if the API chooses to disclose it; do not expose overly sensitive details about permissions or resources. Clients must handle missing scopes via an appropriate authorization flow, **never looping refreshes indefinitely** on a grant that only has `orders:read`.

Applications may return a structured response body to guide users, yet must never include tokens, secrets, or internal details in error responses.

## 10. Scope in OIDC: `openid`, `profile`, and `offline_access`

OpenID Connect uses the `scope` parameter in authorization requests to request **authentication services and claim sets**. It does not carry the same semantics as business API scopes.

| Scope | Common Meaning | What Must Not Be Inferred |
|---|---|---|
| `openid` | Requests OpenID Connect and an ID token per applicable flow | Token grants permission to call all APIs |
| `profile` | Requests standard profile claims via the corresponding OIDC mechanism | Permission to edit user profiles |
| `email` | Requests email-related information per OIDC | That email is always verified or usable by APIs as an authorization key |
| `offline_access` | Requests capability to issue a refresh token per OIDC/policy | Guaranteed refresh token issuance or permanent session |
| `orders:read` | Business scope defined by the Orders API/AS | Built-in standard OIDC scope |

Example request combining sign-in and API permissions:

~~~text
scope=openid profile orders:read
~~~

The client may receive an **ID token** to verify user authentication and an **access token** to call the Orders API, yet each token has its own purpose, audience, and verification rules.

**Never send an ID token directly to the Orders API in place of an access token.** An ID token typically has the **client ID** as `aud`, not the Orders API. Including OIDC scopes in the authorization request does not turn an ID token into an API authorization token.

## 11. Scope in Client Credentials and Delegated Permissions

Not every access token represents an active end user.

| Scenario | Underlying Subject / Authority | Example Scope | API Note |
|---|---|---|---|
| **User-based Authorization Code** | Grant bound to user and client | `orders:read` | Check user/client permissions on the order |
| **Client Credentials** | Authority of the service/client itself | `inventory:sync` | Do not fabricate a human user from the token; authorize based on service/tenant |
| **Token exchange/on-behalf-of** where AS supports | Forwarded/constrained authority per policy | `reports:generate` | Verify new actor/subject/audience; never self-escalate privileges |
| **Refresh token grant** | Issued grant and current policy | Scope must not exceed existing grant | Never refresh to "request extra" unapproved permissions |

For example, a `warehouse-job` service uses client credentials to obtain a token with only `inventory:sync`. An API requiring `orders:read` must reject it even if the token has a valid signature from the same issuer.

When one API calls another API, **never forward the exact access token to a service with a different audience**. If user-context authority is needed for a downstream API, use a resource-specific token issuance or token exchange mechanism supported by the AS and architecture, always bounding scope and subject/actor.

## 12. Designing Scopes Under Least Privilege

Well-designed scopes help the AS issue precise permissions and help APIs enforce checks cleanly. Design principles:

1. **Name by resource and action** where appropriate: `orders:read`, `orders:create`, `orders:cancel`. Clearly document what each permission affects.
2. **Avoid overly broad scopes** like `all` or `admin` when a client only needs to read orders. Broad scopes amplify the blast radius of token leaks.
3. **Separate read and write permissions**; isolate sensitive operations such as bulk export, payment, deletion, or administration.
4. **Request permissions just-in-time** (incremental authorization) if supported; never ask at login for scopes only potentially needed in the future.
5. **Distinguish scope from object permissions:** `orders:read` is an operation type; viewing another tenant's order requires dedicated policy/ACL checks.
6. **Scope definitions per audience/resource:** avoid giving the same scope name two conflicting meanings across two APIs.
7. **Maintain change management:** never silently change the semantics of an active scope; version scopes/APIs or support safe migrations when needed.
8. **Explicitly define aggregate permissions:** if `orders:manage` encompasses other operations, express that in policy rather than relying solely on string conventions.
9. **Support revocation and monitoring:** compromised tokens/grants or suspended clients must be handled within acceptable timeframes.

Scopes do not easily express fine-grained rules like "only read document X, up to amount Y, before time Z." You can combine resource constraints, policies, and **Rich Authorization Requests (RAR)** if supported by the AS to express structured permissions. Even then, final issuance and enforcement must occur in trusted components.

## 13. Scope Lifecycle Across Expiration, Refresh, and Revocation

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Client requests scope
    Requested --> Denied: AS / user / admin denies
    Requested --> Granted: Scope approved
    Granted --> Active: AS issues access token
    Active --> Expired: Token reaches exp
    Active --> Revoked: Blocked/revoked
    Expired --> Active: Mint new token if grant remains valid
    Granted --> Revoked: Grant revoked
    Denied --> [*]
    Revoked --> [*]
~~~

The diagram illustrates the flow; **grants, access tokens, and refresh tokens have separate lifecycles**. After an access token expires, previously approved scopes may still belong to an active grant, allowing the AS to mint a new token per policy. Conversely, removing user permissions or revoking the grant can stop the AS from issuing new tokens, even while a previously issued JWT still exists on the client device.

Three practical notes:

- **Refreshing does not expand scopes:** a refresh token does not allow a client to upgrade `orders:read` to `orders:write`; granting new permissions requires an appropriate grant/policy.
- **Scopes in a signed JWT do not update in place:** user or admin permission changes do not rewrite claims in already-issued tokens. If immediate effect is required, APIs must combine live state/source permission checks or revocation controls.
- **Caching affects revocation:** if an API caches introspection results, stale scopes/status can persist within the cache TTL. Size TTLs based on `exp` and revocation timeliness requirements.

A stolen access token with a valid scope can still be replayed if it is a **bearer token**. Signatures prevent modifying claims, yet do not stop someone holding the exact token from resending it. Enforce HTTPS, avoid logging tokens, store safely, use short TTLs, detect anomalies, and consider **DPoP/mTLS** if the system supports sender-constrained tokens.

## 14. Common Vulnerabilities Related to the Scope Claim

| Anti-pattern | Example | Consequence and Fix |
|---|---|---|
| **Trusting unverified scope** | Base64url-decoding JWT and reading `scope` | Attackers fabricate scopes. Verify token first |
| **Substring matching** | `scope.contains("read")` | `orders:read-all`/`files:read` misparsed; split into a set and match exact items |
| **Assuming implicit scope hierarchy** | `write` automatically includes `read` | Uncontracted privileges; enforce explicit policy |
| **Trusting originally requested scope** | Client asked for `orders:export`, granted only `orders:read` | Over-privileged API calls; rely on granted scope |
| **Skipping audience check** | Billing API token with `orders:read` accepted by Orders API | Token confusion; check `aud` |
| **Using ID token as access token** | API reads `sub`/`scope` from ID token | Wrong token purpose; verify token type and audience |
| **Skipping object/tenant permissions** | GET `/orders/999` checks only `orders:read` | BOLA/IDOR; check ACL, tenant, and ownership |
| **Mapping every claim blindly to permissions** | Reading `roles=ADMIN` or `scp` outside profile | Privilege escalation beyond contract; accept only trusted sources/types |
| **Overly broad scopes** | `all:write` granted to a read-only app | High breach impact on token leak; apply least privilege |
| **Ignoring revocation** | JWT unexpired after user loses permissions | Stale privileges persist; apply state/denylist/short TTLs per policy |
| **Sharing tokens across APIs** | API A sends a token with `aud=A` to API B | Token leakage or wrong audience; issue tokens scoped for API B per policy |

## 15. Case Study: Read, Export, and Cancel Order Permissions

A system has three endpoints:

| Endpoint | Minimum Scope | Additional Data Checks |
|---|---|---|
| `GET /orders/{id}` | `orders:read` | Subject may view orders in the right tenant |
| `POST /orders/export` | `orders:export` | Subject may export records within permitted scope |
| `POST /orders/{id}/cancel` | `orders:cancel` | Order state permits cancellation and subject has cancel rights |

The AS issues a token to `orders-web`:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders-api.example.test",
  "scope": "orders:read orders:export",
  "exp": 1800000600
}
~~~

Assume the token **verifies successfully**, is unexpired, and the system confirms `user-42` belongs to tenant `t-1` and may only view order `123` within that tenant.

| Request | Outcome | Explanation |
|---|---|---|
| `GET /orders/123` | May allow | Has `orders:read`, right audience, valid object permissions |
| `POST /orders/export` for orders in tenant `t-1` | May allow | Has `orders:export`; must filter records per user permissions |
| `POST /orders/123/cancel` | Reject | Token lacks `orders:cancel` |
| `GET /orders/999` in another tenant | Reject | Read scope is present, but tenant policy forbids it |
| Send the token above to `billing-api.example.test` | Reject | Token audience is for Orders API |
| Send an OIDC ID token instead of the token above | Reject | ID token is not an API access token |
| Use the token after `exp` | Reject | Scope does not extend token validity |

The "may allow" outcomes emphasize that scope is only one condition. The API must still verify every other business condition. If the server returns `403` or `404` for an unauthorized object, follow your policy for limiting resource-existence disclosure.

### Quick Self-Check

**Q1.** Client requests `orders:read orders:delete`; AS grants only `orders:read`. Can the client delete? **No.** Requested scope is not granted scope.

**Q2.** The scope claim is `orders:read-all`. The API requires exact `orders:read` and only does substring matching. Is that correct? **No.** Match individual scope tokens strictly.

**Q3.** Token has `orders:read`, yet `aud` is the Billing API. Should Orders API accept it? **No.** Wrong audience.

**Q4.** Token has right issuer, audience, signature, and read scope; order belongs to another user. Return data? **No.** Check resource-level permissions.

**Q5.** An issued JWT has `orders:export`, and the user's export right was just revoked. Does a self-verifying JWT API notice immediately? **Not by default.** A state/policy check or waiting for expiration is needed by design.

**Q6.** Does the `openid` scope prove the user can call all APIs? **No.** It is an OIDC scope; APIs require access tokens with appropriate audiences and business scopes.

## 16. Scope Claim Implementation Checklist

1. **Design names and semantics:** each scope defines specific permissions, operations, resources, and applicable APIs.
2. **Grant only approved permissions:** AS evaluates client, user/admin, grant, consent, audience, and policy before issuance.
3. **Use granted scopes:** never treat scopes requested in the initial request as proof of permission.
4. **Accept the right token:** access tokens for APIs; never use ID tokens for API authorization or refresh tokens to call Resource Servers.
5. **Verify before reading permissions:** issuer, audience, token type/profile, signature or introspection, expiration, and status when needed.
6. **Normalize per contract:** space-delimited string `scope` in standard profiles; `scp`/`roles` only when explicitly defined by the provider.
7. **Exact matching:** match against a set of scopes, case-sensitively; no substring or ad-hoc wildcard matching.
8. **Check data permissions:** scope does not replace ACLs, tenants, subject/client policies, or object-level checks.
9. **Handle errors properly:** invalid tokens typically `401`; valid tokens missing scope typically `403`/`insufficient_scope`.
10. **Protect lifecycle:** short-lived tokens, grant-bound refresh, proper rotation/revocation, bearer protection, and bounded state caching.
11. **Validate downstream calls:** each API accepts only tokens with its own audience and scopes.
12. **Review permissions periodically:** avoid overly broad scopes and update policies when organizational roles change.

**Key takeaway:** `scope` is a claim or attribute describing **the permission scope granted to a token**, not a promise that the client or user is allowed to perform anything vaguely matching that name. A safe authorization decision requires **a verified token + valid audience + matching scope + user/client/tenant policy on the specific resource**.

### Reference Standards

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749), especially Section 3.3 (Access Token Scope) and token response rules.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer authorization, `insufficient_scope`, and error handling.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `scope`, and opaque token inspection.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): representing the `scope` claim in JWT access tokens.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security practices.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience binding.
- [RFC 9396 — OAuth 2.0 Rich Authorization Requests](https://www.rfc-editor.org/rfc/rfc9396): structured permissions when simple scopes are insufficient.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `openid`, `profile`, `email`, `offline_access` scopes and distinguishing ID tokens from access tokens.
