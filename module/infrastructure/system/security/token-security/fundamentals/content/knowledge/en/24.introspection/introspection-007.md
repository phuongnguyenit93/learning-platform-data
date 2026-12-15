# Token Revocation Reflected Through Introspection

**Token revocation** is the act of making a token or authorization grant **no longer permitted for use**, whereas **token introspection** is how a resource server (RS) asks an authorization server (AS) about a **token's status and metadata** at query time. In the OAuth 2.0 ecosystem, **RFC 7009** specifies the token revocation endpoint; **RFC 7662** specifies the token introspection endpoint. The two protocols serve distinct functions yet work together so the RS can recognize revoked tokens.

Suppose the `orders-api` service receives an opaque access token issued to an application. The user revokes the application's access at 10:00. After the AS persists the revoked state, the RS calls introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Authorization: Basic BASE64_RS_INTROSPECTION_CREDENTIALS_TEST
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=OPAQUE_ACCESS_TOKEN_TEST_ONLY&token_type_hint=access_token
```

Expected result when the token **is no longer active for the RS**:

```json
{
  "active": false
}
```

**`active: false` does not mean every incident is "the user just clicked revoke."** The AS can return inactive because the token expired, never existed, is the wrong type, has no remaining grant, or the RS is not authorized to know about the token. Conversely, **`active: true` indicates only that the AS currently treats the token as active within the introspection context**; the RS must still verify **audience, scope, token type, tenant, and permissions for the specific resource**.

```text
                 OAuth client / User / Admin
                           |
                           | Revoke token or grant
                           v
                  Authorization Server
                  token/grant state: REVOKED
                           |
                 RS queries introspection over TLS
                           |
                           v
                POST /introspect(token)
                           |
                           v
                 {"active": false}
                           |
                           v
                 RS DENIES API request

Sensitive points:
    [1] Has AS persisted the revocation yet?
    [2] Does introspection read the latest state?
    [3] Is RS caching an old "active=true" result?
    [4] Does RS fail closed when AS does not respond?
```

This lesson belongs to the **Introspection** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Module scope covers trust models and the lifecycle of JWT/opaque tokens, access/refresh tokens in authentication, authorization, and OAuth 2.0/OIDC; issuance, claim verification, scope/audience, storage, revocation, and preventing token theft/replay. The focus here is **how token revocation is reflected through introspection**, where delays can arise, and how to implement RSs and ASs safely.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **token revocation** (RFC 7009), **token introspection** (RFC 7662), **local JWT validation**, and **resource authorization**.
2. Trace the path from a revocation request to `active=false` in introspection and onward to rejection at the RS.
3. Explain introspection HTTP requirements: **POST, form-urlencoded, `token`, optional `token_type_hint`, and RS authentication**.
4. Read `active` and response fields `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, `nbf`, `iat`, `token_type`, `jti` accurately when returned by the AS.
5. Avoid false inferences: **`active=false` does not always mean revoked**, **`active=true` does not grant access**, and **HTTP 401 from introspection is not an inactive response**.
6. Explain the difference between revoking an **opaque token** and revoking a **self-contained JWT**, especially with offline RS validation and caching.
7. Design caching/consistency/TTL and measurable **revocation propagation** targets.
8. Implement resource server introspection and audience/scope checks in **Java/Spring Security** with fail-closed error handling.
9. Prevent token scanning, leakage, replay, SSRF, confused deputy, token-type confusion, and cross-tenant authorization bugs.
10. Write a test matrix covering revocation, races, stale caches, outages, expiry, multi-region setups, and incident response.

## 2. Roles and Trust Boundaries

| Role / Component | Primary Responsibility | Must Not Confuse |
| --- | --- | --- |
| **Authorization Server (AS)** | Issues tokens, manages grants, token status, revocation/introspection endpoints | AS does not decide every resource-level permission on behalf of RS |
| **OAuth Client** | Obtains and uses access tokens; may call revocation endpoint per AS conditions | Client cannot forge `active=false` or `active=true` by editing a JWT |
| **Resource Server (RS)** | Receives access tokens, checks token active/issuer/audience/scope and API policy | RS must not treat any arbitrary JSON response as trusted introspection |
| **End user / resource owner** | May withdraw consent/grant via OP/AS UI | User logout does not automatically expire all tokens immediately |
| **Administrator** | May disable clients, revoke grants, lock accounts/signing keys per policy | Admin approval and user consent are distinct authorities |
| **Token/grant store** | Stores status, expiry, revocation markers, controlled metadata | Need not store raw tokens or sync instantly across all regions |
| **Cache/CDN/API gateway** | May cache introspection/authorization decisions | Cache must not accidentally retain `active=true` longer than security targets |

**Trusted data flow:**

1. The RS extracts the token from the API request; **caller-supplied tokens are untrusted input**.
2. The RS calls the **configured AS introspection endpoint** over TLS with authentication/authorization accepted by the AS.
3. The AS verifies the RS and its authority to introspect this token, reads token/grant state, and returns permitted metadata.
4. The RS interprets the response per **RFC 7662 and the AS/RS contract**, then enforces its own API policies.

The RS must never let the caller **specify the introspection URI, issuer, or JWKS URL** via tokens/queries, preventing SSRF, token exfiltration, and issuer confusion.

## 3. Token Lifecycle: "Issued" Differs from "Still Permitted"

A token can exist as a byte sequence from issuance until expiration, yet **permission to use it** may change before `exp`. Conceptually:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: Token becomes usable
    ISSUED --> NOT_YET_VALID: nbf in future
    NOT_YET_VALID --> ACTIVE: Reaches nbf
    ACTIVE --> REVOKED: Explicit revocation / grant invalidation
    ACTIVE --> EXPIRED: Reaches exp
    ACTIVE --> DISABLED: Client/account/policy invalidated
    REVOKED --> [*]
    EXPIRED --> [*]
    DISABLED --> [*]
```

This is a conceptual model, not a mandatory state machine across every AS. A token might omit `nbf`, and disabling a user/account may or may not **immediately** invalidate all previously issued tokens depending on policy. Define your system's actual behavior.

### 3.1. "Revoked" Is Not "Expired"

- **Expired:** `exp` has passed; the AS may return `active=false` with no revocation event.
- **Revoked:** the AS/authority marked the token/grant unusable **prior to expiration**.
- **Not yet valid:** `nbf` has not been reached; unacceptable right now.
- **Unknown token:** the AS cannot locate or recognize it.
- **Wrong context:** the token may be valid elsewhere, yet not meant for the current RS.

All of these can lead to `active=false` or denial, yet **auditing and remediation differ**. Never conclude "the user revoked it" solely from an inactive response.

### 3.2. Token Material Does Not Mutate on Revocation

A signed JWT retains a cryptographically valid signature after revocation. An opaque bearer string likewise does not change bytes when the AS marks it revoked. What changes is the **authorization state** at the AS and the policies the RS must enforce.

```text
JWT bytes before revoke == JWT bytes after revoke
JWT signature before revoke == signature after revoke

BUT:
  AS grant/token status changes ACTIVE -> REVOKED
  Introspection: active=true -> active=false
  RS with live introspection: allow candidate -> deny
```

If an RS verifies only the JWT signature and `exp` **without querying AS/revocation state**, it may keep accepting the old JWT until `exp`. That is not a cryptographic flaw, but a consequence of **stateless validation**.

## 4. RFC 7662: Token Introspection Requirements

The introspection endpoint allows a **protected resource**/RS to request information about a token. The AS must protect the endpoint, authenticate/authorize the caller per policy, and **avoid returning sensitive metadata to unauthorized clients**.

### 4.1. Standard HTTP Request

```http
POST /oauth2/introspect HTTP/1.1
Host: id.example.test
Authorization: Basic BASE64_RS_SECRET_TEST_ONLY
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=OPAQUE_TOKEN_TEST_ONLY&token_type_hint=access_token
```

| Component | Meaning |
| --- | --- |
| `POST` | Sends token in body, not URL query |
| `Content-Type` | `application/x-www-form-urlencoded` |
| `token` | Token to introspect; **required** |
| `token_type_hint` | Hint for token type, **optional** |
| RS authentication | Basic or mTLS/private-key/client auth per AS/profile |
| TLS | Protects token and introspection credentials in transit |

`token_type_hint=access_token` helps the AS search the right store/token type if supported; **it has no absolute binding force**. Under RFC 7662, the AS may ignore the hint; if the token is not found under the hinted type, it should check other types per implementation/spec. **The RS must verify the token type suits the API**, never treating a token as an access token solely because the caller sent hint `access_token`.

### 4.2. RS Must Be Authorized to Introspect

The introspection credential is **not** the client secret a frontend application uses to log in. It proves the RS/service is authorized by the AS to introspect within an appropriate scope.

Example logical registration configuration:

```text
introspection_client_id = orders-api-introspector
introspection_endpoint = https://id.example.test/oauth2/introspect
allowed_resources = [orders-api]
allowed_token_types = [access_token]
authentication_method = client_secret_basic or mTLS
```

The AS may restrict responses by token audience, ownership, or client query rights. **Never expose the introspection endpoint publicly** to anyone holding a token string, as that invites bulk token probing and harvesting of subject/scope/metadata.

### 4.3. Do Not Call Introspection Arbitrarily from a Browser

An SPA/public client embedding an introspection client secret in JavaScript leaks that secret. Introspection is normally a **back-channel exchange between RS and AS**, suited to confidential server-to-server authentication. Never expose the endpoint directly to frontends and rely on CORS for authentication.

## 5. Introspection Response: `active` Is the Central Signal

### 5.1. Active Token

Simulated response for a token still valid for `orders-api`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read",
  "client_id": "storefront-web",
  "username": "user-42",
  "token_type": "Bearer",
  "exp": 1800000600,
  "iat": 1800000000,
  "nbf": 1800000000,
  "sub": "opaque-stable-subject-42",
  "aud": ["orders-api"],
  "iss": "https://id.example.test",
  "jti": "example-token-id"
}
```

These values are **fixtures**, not real credentials; timestamps are illustrative only. `active` is required by RFC 7662, while many remaining fields are **optional**. The AS may omit `username`, `aud`, `jti`, or other metadata when unneeded or due to privacy policies.

### 5.2. Inactive Token

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": false
}
```

This is a valid RFC 7662 response for an inactive token or when the AS withholds metadata from the caller. Under RFC 7662, inactive responses normally **include nothing beyond `active`**; this prevents an oracle distinguishing existing tokens, former owners, or inactivation reasons.

**Never infer from `active=false` that "the token was revoked by Alice"** unless a separate trusted audit channel supplies the reason. From the RS's standpoint, what matters is **blocking the token**.

### 5.3. Meaning of the Fields

| Field | Content | What RS Must Do |
| --- | --- | --- |
| **`active`** | Boolean token status at AS in context | `false`/missing/invalid → deny; `true` insufficient alone to allow |
| `scope` | Granted scopes, usually space-delimited string | Check exact endpoint permissions; never use requested scope |
| `client_id` | Client associated with token | Apply client allowlist/policy when required |
| `username` | Username per AS if provided | Never use as immutable subject key or assume present |
| `token_type` | E.g., `Bearer` | Does not replace RS token-type/profile policy |
| `exp` | Expiry in epoch seconds | Reject expired tokens; account for clock skew |
| `iat` | Issuance timestamp | Can enforce age limits per policy |
| `nbf` | Not-before | Do not accept before valid start time |
| `sub` | Subject per grant/profile | Distinguish user vs. service principal |
| `aud` | Intended audiences | Must exactly include the current RS |
| `iss` | Issuer | Match trusted AS configuration |
| `jti` | Token identifier when present | For audit/revocation state if profile defines; does not imply anti-replay |

Do not treat optional fields as **mandatory under RFC 7662**. However, for an API requiring specific audience/issuer/scope, **missing required metadata** may force **denial** or require an equivalent trusted AS-side check under an AS/RS contract. Never lower security requirements merely because a response omitted a field.

### 5.4. HTTP 200 with `active=false` Differs from HTTP 401

| Introspection Outcome | Primary Meaning | RS Decision |
| --- | --- | --- |
| **200 + `active=true`** | AS deems token active in context | Still check issuer/aud/type/scope/policy |
| **200 + `active=false`** | Token inactive or metadata withheld | Deny token |
| **401/403** from introspection endpoint | RS introspection credentials/query authority rejected or denied by AS policy | **Fail closed**; alert misconfiguration, never auto-allow |
| **400** | Malformed introspection request/missing token | Fail closed, fix integration |
| **429/5xx/timeout/network failure** | No trusted introspection response | Fail closed or **security-approved** fallback, never auto-accept |
| **200 malformed JSON/missing `active`** | Invalid response | Fail closed, never assume true |

Endpoints may return varying OAuth errors depending on AS implementation; **never write logic assuming "every HTTP 200 is active."**

## 6. RFC 7009: How Is Revocation Sent?

The token revocation endpoint lets **authorized clients** ask the AS to revoke a token, usually an access token or refresh token. Users/admins acting through UIs may invoke an AS backend service to revoke grants; browsers need not call the RFC 7009 endpoint directly.

### 6.1. Illustrative Request

```http
POST /oauth2/revoke HTTP/1.1
Host: id.example.test
Authorization: Basic BASE64_REGISTERED_CLIENT_CREDENTIALS_TEST
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN_TEST_ONLY&token_type_hint=refresh_token
```

**Never send raw tokens in URL queries.** `token_type_hint` is only a hint; clients cannot use it to alter token nature or grant ownership. The AS must verify client/authority and token ownership per policy.

### 6.2. Revocation Returning 200 Does Not Prove the Token Existed

RFC 7009 specifies that success is normally **HTTP 200**, even if the client submits an invalid/unrecognized token (once request authentication succeeds), minimizing leakage about token existence.

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Length: 0
```

Never infer **HTTP 200 = AS confirmed the token was previously active**. Nor does **200 prove every resource server sees the latest state**: caching, replication delays, and offline JWT validation may still remain.

### 6.3. Revoking a Refresh Token Can Affect Access Tokens

Relationship between tokens:

```text
Authorization grant G1
   |
   +-- Refresh token R1
   |
   +-- Access token A1 (aud=orders-api)
   |
   +-- Access token A2 (aud=profile-api)
```

When revoking `R1`, the AS may invalidate the grant and associated access tokens under the same authorization grant depending on policy and capability. RFC 7009 recommends that **if a refresh token is revoked and the AS supports access-token revocation**, access tokens based on the same authorization grant should also be invalidated. Revoking an access token **may** simultaneously affect the refresh token depending on policy.

**Never assume cascade relationships are identical across all providers.** Inspect the AS contract, token family/rotation behavior, and actual service revocation rules.

### 6.4. Other Revocation Paths

Tokens/grants can also be invalidated when:

- A user withdraws consent for an OAuth client.
- An admin disables a client or revokes tenant permissions.
- Security systems detect refresh-token reuse or credential theft.
- An account/session is locked per policy.
- A grant/token family expires or has its version bumped.
- Authorization policies or signing keys change during an incident.

These may be **AS-internal events** rather than direct `/revoke` requests. Still, the RS needs protection against tokens becoming inactive via introspection or equivalent mechanisms.

## 7. From Revocation to `active=false`: The Chain of Conditions

```mermaid
sequenceDiagram
    actor U as User / Admin
    participant C as OAuth Client
    participant AS as Authorization Server
    participant S as Token/Grant Store
    participant RS as Resource Server
    U->>AS: Revoke consent/grant (or C POST /revoke)
    AS->>AS: Authenticate caller, check authority and token/grant
    AS->>S: Write REVOKED state / increment grant version
    S-->>AS: Commit result
    AS-->>U: Confirm per user/admin flow
    C->>RS: API request with old access token
    RS->>AS: POST /introspect token + RS authentication
    AS->>S: Read token/grant status
    S-->>AS: REVOKED
    AS-->>RS: 200 {"active": false}
    RS-->>C: 401 invalid_token (per profile)
```

For this to hold, you need:

1. **Authenticated/authorized revocation:** the requester is genuinely permitted to revoke that token/grant.
2. **Persisted state:** the AS or authoritative store recorded the revocation; not merely a UI flag change.
3. **Introspection queries authoritative state:** not a permanent snapshot captured at issuance time.
4. **Sufficiently fast data consistency:** all AS nodes/regions serving introspection see the revocation within security objectives.
5. **RS does not retain old `active=true` indefinitely:** caches have managed TTLs/invalidation.
6. **RS enforces denial:** never falls back to "JWT signature valid => allow" if policy requires revocation-aware validation.

### 7.1. Different Success Criteria

```text
Revoke API returns 200
    => AS accepted/processed the request per RFC 7009 contract.

Introspection returns {"active": false}
    => AS currently does not consider the token active for this RS/caller.

RS rejects API request
    => The token no longer grants access to that endpoint.
```

These three steps differ in **protocol, timing, and responsible system**. Test all three when "revoke must stop access."

### 7.2. Never Make Revocation a Silent "Best Effort"

If a user clicks "Disconnect app" yet the backend only flips a UI `disconnected=true` flag without invalidating the grant/refresh token and the RS accepts the access token indefinitely, the UX creates a **false security promise**. Explicitly verify disabling the grant/refresh, access-token revocation propagation, and completed state.

## 8. Opaque vs. JWT: Revocation Visibility

| Dimension | Opaque Access Token with Introspection | Offline-Only JWT Access Token | JWT Introspected/Checked by RS |
| --- | --- | --- | --- |
| Token form | Reference string obscuring claims | Self-contained signed JWT | JWT, plus RS queries status |
| How RS verifies | Queries AS/token store | Checks signature, issuer, audience, expiry, scope locally | Checks JWT per profile + AS state |
| Sees revocation before `exp` | Usually yes if AS/introspection state updates | **Not automatically** without denylist/events/state check | Possible, depends on introspection and cache |
| Latency depends on | Network, AS, replicas, positive cache | JWT TTL and local revocation mechanisms if any | Network, AS state, cache, and local validation |
| During AS outage | Without trusted data, **fail closed** | Still validates JWT, yet may miss revocations | Policy decides; default fail closed if live state mandatory |
| Log secret leakage risk | Opaque is still a bearer credential | JWT is also a bearer credential; claims readable | Does not change token sensitivity |

**JWT vs. opaque does not determine "revocability" by format name alone.** The right question is: *Which source of truth does the RS use to determine whether a token remains active, and how fast does that information update?*

### 8.1. A JWT Retains a Valid Signature After Revocation

For instance, a JWT has `exp` in 15 minutes. The client is disabled after 2 minutes:

```text
T=00  AS issues JWT, exp at T=15
T=02  Admin revokes grant
T=03  RS local validation:
        signature OK, exp OK, aud OK, scope OK
        => may ALLOW if RS lacks revocation state

T=03  RS revocation-aware introspection:
        AS active=false
        => DENY
```

Do not call this "a broken JWT signature." It is an **architectural trade-off between availability/latency and revocation lag**. If early revocation is required, add denylists, introspection, grant-version checks, event invalidation, or appropriately short token TTLs.

### 8.2. Opaque Tokens Also Have Stale Caches

Opaque tokens are typically introspected by the RS, yet if the RS caches `active=true` for 5 minutes it **can still keep accepting a revoked token** while the cache entry lives. Opaque format **does not automatically guarantee instant revocation**.

### 8.3. AS JWT Introspection Needs Authoritative State

An AS might introspect a JWT by checking only signature and `exp` **and return `active=true` without consulting a revocation store**. In that case, introspection **does not reflect revocation as intended**. Verify whether the AS tracks `jti`, grant versions, session versions, or denylists and uses them when computing `active`.

### 8.4. Access Tokens and Refresh Tokens Have Different Roles

Refresh tokens are for **requesting new tokens at the AS**, never accepted by the RS as access tokens. RFC 7662 can cover introspection for any token types an AS supports, yet **the RS must reject refresh tokens** on API calls even if an introspection endpoint reports the token active in a refresh context.

## 9. `active=true` Does Not Replace Audience, Scope, and Authorization

When introspection returns:

```json
{
  "active": true,
  "iss": "https://id.example.test",
  "aud": ["profile-api"],
  "scope": "profile:read",
  "client_id": "profile-viewer",
  "sub": "subject-42"
}
```

the token **is not intended for `orders-api`**. The Orders RS must reject it rather than accepting merely because the AS reported active.

### 9.1. Safe Decision Formula

```text
allow(request, token, introspection) =
    introspection_is_authenticated_and_trusted
    AND introspection.active == true
    AND token_type_matches_resource_policy
    AND issuer_matches_expected_authority
    AND audience_contains_this_resource
    AND token_time_policy_is_satisfied
    AND token_scope_contains_required_permission
    AND client/subject/tenant_policy_allows
    AND resource_level_authorization_allows
    AND sender_binding_valid_if_required
```

Certain conditions may be guaranteed by the AS and **bound specifically to the RS** within a trusted protocol. However, if the RS needs proof of audience/issuer and the response provides neither the field nor an equivalent guarantee, **do not guess**. A generic `active=true` is not a license to call every API.

### 9.2. Do Not Confuse Authentication with Authorization

- **Introspection active:** the token is still usable according to the AS.
- **Authentication at RS:** a valid bearer credential and principal exist per token profile.
- **Authorization:** is the principal/client permitted to access this endpoint, tenant, and object?

Example: `scope=orders:read` yet accessing an order in another tenant:

```text
active=true
aud=orders-api
scope=orders:read
subject=user-A
requested_order.tenant=tenant-B
user-A belongs only tenant-A

=> 403 FORBIDDEN despite active token.
```

### 9.3. Service Principals Do Not Become End Users

With `grant_type=client_credentials`, the token may represent a **service principal** with no end user involved. If the RS reads `sub` and creates a user session, identity confusion occurs. Use client/grant/profile semantics and distinct policies for **SERVICE** vs. **USER**.

### 9.4. OIDC ID Tokens Are Not Access Tokens

An OIDC ID token has `aud` pointing to the RP/client, not a business RS. A valid ID token must still be rejected when a caller sends it as an access token to an API not supporting that profile. An introspection response never waives token-type checking.

## 10. Revocation Propagation: Fast or Slow Depending on Architecture

**Propagation time** is the duration from when revocation is accepted/committed by the AS until RSs stop accepting the token across all protected execution paths.

```text
T0      AS commits REVOKED
T0+5ms  AS primary introspection reads REVOKED
T0+2s   Replica in region B receives revoke
T0+30s  RS X positive introspection cache expires
T0+60s  RS Y cache expires

Effective worst observed rejection time:
    depends on replication delay + RS cache expiry + other paths
```

These numbers are **illustrative only**, not universal SLAs or actual timings. If both RS caches and replicas are stale, acceptance of revoked tokens can extend across multiple layers.

### 10.1. Synchronous Revocation State

A system with a primary authoritative store where introspection reads newly committed state can reflect revocation nearly immediately on the next request, absent stale caches. Still, network failures, failovers, races, and already-authorized in-flight requests remain; never promise **"0 ms after revocation no request can finish"** unless the architecture enforces it.

### 10.2. Eventual Consistency and Multi-Region

An AS may replicate token status across regions:

- Region A receives the revocation and returns `active=false`.
- Region B reads a lagging replica and still returns `active=true`.
- An RS behind a load balancer alternates between A and B, causing **non-monotonic outcomes** without versioning/consistency constraints.

Mitigations:

1. Persist a **revocation epoch/grant version** in the store and ensure reads satisfy consistency bounds.
2. Route introspection for sensitive tokens to an authoritative source or bounded-staleness replica.
3. Distribute **invalidation events** to caches/RSs with retries, ordering, and replay recovery.
4. Use **short-lived access tokens** to cap the worst-case window.
5. Measure **time-to-deny**, not merely time-to-revoke API response.

### 10.3. Enforcing "Once Revoked, Never Resurrected"

Once a node learns a token is revoked, stale replicas must never flip it back to active if policy requires monotonic rejection. Maintain a sufficiently durable **revoked marker/version** and avoid pruning it too early. Exact storage mechanics vary, yet the invariant to test is:

```text
Once token/grant is terminally revoked,
no stale replication/update may legitimately restore ACTIVE
without a new, separately authorized grant/token.
```

### 10.4. Requests Already Past Checks Before Revocation

An API request may pass RS introspection and authorization at `T0-1ms`, then an admin revokes at `T0` while business logic executes. Normal revocation **does not roll back an already-authorized business transaction**. For high-risk operations (funds transfers, bulk deletions), you may need **commit-time re-checks**, transaction locks, or separate step-up/approval. Never treat introspection as a general rollback mechanism.

## 11. Introspection Caching: Trading Performance for Revocation Freshness

Introspecting on every API request adds latency and throughput load to the AS, so many RSs or API gateways cache results. **Caching an `active=true` decision also caches an access grant.**

### 11.1. Positive Caching

Example: RS caches active responses for 60 seconds:

```text
T=00   RS introspects token -> active=true, caches for 60s
T=05   AS revokes token -> active=false centrally
T=10   RS cache hit -> active=true (STALE)
T=60   cache expires; RS introspects -> active=false; DENY
```

**Here revocation can lag up to the full cache TTL** (plus replication/clock/race delays). Never set cache TTL beyond `exp - now`. TTLs should reflect security objectives and privilege sensitivity, not performance alone.

### 11.2. Negative Caching

Caching `active=false` can curb AS load from fake tokens/replay, but watch out:

- Attackers sending millions of distinct strings cause **cache pollution/DoS**.
- Tokens transitioning from not-yet-valid or un-replicated state may become legitimately active shortly after; overly long **negative TTLs** cause false denials.
- Never log or expose raw tokens in key dumps/diagnostics.
- Never cache network/auth errors as a meaningful AS `active=false` verdict; keep them distinct for alerting.

### 11.3. Cache Keys Must Isolate Context

At minimum, cached results must bind **issuer/AS, RS/audience/policy context, token reference, and token type where applicable**. Never use an active response from `orders-api` to authorize `payments-api`.

```text
Possible cache key conceptual fields:
    trusted_issuer
    resource_server_identifier
    token_kind_or_profile
    high_entropy_token_lookup_digest

Cache value:
    introspection response (minimized)
    insertion/expires timestamp
    issuer/token/grant version if supported
```

A plain hash of a token can expose linkability or allow brute-forcing if the token is weak. When cache keys must avoid raw tokens, a reviewed **HMAC with a protected internal cache key** can be used; this is not mandated by RFC 7662. Even with HMAC, cache values and metrics still need proper read permissions and retention.

### 11.4. Event-Based Cache Invalidation

The AS can push token/grant revocation events to RSs or cache layers. This cuts latency, yet **events can be dropped, delayed, duplicated, or reordered**, so TTLs, reconciliation, and fail-closed policies remain required. Never rely on unauthenticated webhooks for invalidation (or worse, allow forged webhooks to mark tokens active).

### 11.5. Separating Performance and Security SLAs

Low-risk APIs may tolerate short positive caches if evaluated; payment/admin APIs may require tighter freshness. Explicitly define:

- **Maximum acceptable stale allow interval** on revocation.
- **Maximum introspection endpoint latency**/timeout.
- **Expected AS outage behavior**.
- **Cache TTL** per issuer/token type/scope/resource.
- **How to force emergency denial** during severe incidents.

Never claim "revocation takes effect immediately" when production caches `active=true` for 5 minutes.

## 12. AS Data Model: Revocation State as the Source of Truth

An AS issuing opaque tokens may store token state in a database/KV store. For JWTs, an AS supporting pre-expiry revocation may store **grant state, token IDs, denylists, or security versions**, depending on design.

### 12.1. Illustrative Token/Grant Tables

```text
AuthorizationGrant:
    grant_id                 server-generated identifier
    subject_or_client_ref    verified principal
    oauth_client_id          registered client
    resource_audience        approved resource server(s)
    approved_scope_set       only authorized scopes
    tenant_ref               policy-bound tenant
    grant_status             ACTIVE | REVOKED | EXPIRED | DISABLED
    grant_version            monotonically increasing version
    revoked_at               optional trusted timestamp

AccessTokenRecord:
    token_lookup_digest      non-reversible keyed reference/hash
    grant_id                 foreign key to AuthorizationGrant
    token_type               ACCESS
    token_status             ACTIVE | REVOKED | EXPIRED
    issued_at                trusted issuance time
    not_before               optional effective time
    expires_at               bounded expiry time
    audience                 approved audience
    scope                    approved token scope
    token_identifier         jti or opaque record key
```

**This is a logical model**, not an RFC 7662 mandatory schema. Systems may store token hashes, reference IDs, security versions, or event logs instead of raw bearer tokens. Protect data linking subjects/clients/scopes/tenants and restrict query access.

### 12.2. Computing `active` on the Server

Pseudocode:

```text
introspect(token, verifiedIntrospectionCaller):
    require callerAuthenticated(verifiedIntrospectionCaller)
    require callerAuthorizedForIntrospection()

    record = tokenStore.lookupByProtectedTokenReference(token)

    if record missing or record.kind not allowed:
        return {"active": false}

    grant = grantStore.load(record.grantId)

    if caller not allowed to know/use this token for this resource:
        return {"active": false}

    active =
        record.status == ACTIVE
        AND grant.status == ACTIVE
        AND now >= record.notBefore, if present
        AND now < record.expiresAt
        AND clientRegistrationNotDisabledUnderPolicy
        AND requiredAccountOrTenantStateStillValid

    if not active:
        return {"active": false}

    return minimalMetadataAllowedToCaller(record, grant,
                                          active=true)
```

**This is not RFC-mandated code**; the AS must explicitly define policies for client disabling, account locking, scope changes, token families, and audiences. Avoid leaking token existence or subject metadata to unauthorized callers.

### 12.3. Why Must Grant State Be Checked?

An individual token record may still read `ACTIVE` while its **parent grant was revoked** because the user withdrew consent. If introspection inspects only the token row, it can erroneously return `active=true`:

```text
token_record.status  = ACTIVE
authorization_grant.status = REVOKED

Result must reflect intended revocation model:
    active=false
```

In some architectures, the AS updates every child token row directly; in others, it checks `grant_version` or the parent grant during introspection. What the security objective demands is **never honoring state whose authority has ended**, rather than prescribing one schema.

### 12.4. Never Restore Old Tokens via "Unrevoke"

If a user wants to re-grant an application access after revoking it, issue a **new authorization grant/token**. Never silently flip a revoked refresh token back to active, as an attacker might still hold a copy. Restoring an account or client policy is a different decision from resurrecting old token material.

## 13. Java/Spring Security: RS Using Opaque Token Introspection

Spring Security Resource Server supports **opaque token introspection** to protect APIs using AS responses. Basic configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://id.example.test/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: PLACEHOLDER_FROM_SECRET_MANAGER_AT_RUNTIME
```

**Warning:** `client-secret` above is a **non-functional placeholder**. In production, inject secrets from a secret manager/managed config with strict read access, auditing, and rotation; never commit credentials to source. The URI must be trusted and pinned to the registered AS; configure TLS truststores, timeouts, and outage handling.

**Spring Boot/Spring Security versions vary in APIs, properties, and options.** Verify compatibility against your real framework version. Never assume configuring `opaquetoken` alone enforces tenant/audience isolation or blocks all token-type confusion.

### 13.1. Filter Chain for the Orders API

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersResourceServerSecurity {
    @Bean
    SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.opaqueToken(
                Customizer.withDefaults()
            ));

        return http.build();
    }
}
```

**Meaning:**

- Requests carrying Bearer tokens pass through **`OpaqueTokenIntrospector`**.
- If the AS returns `active=false`, the token is not accepted to establish an authenticated principal.
- When active and the response carries `scope`, Spring can map scopes into `SCOPE_...` authorities per configuration.
- Endpoints must still **check audience/issuer/token type/client and tenant/resource policies** as shown next.
- Never blindly disable CSRF/cookie/session protections: pure Bearer APIs and apps also using browser cookies have different threat models.

### 13.2. Checking Audience and Issuer After Introspection

`active=true` from the AS is insufficient if client/RS lack an explicit audience contract. Wrap a configured introspector to enforce additional policy. **Illustrative** Java example matching Spring/AS attribute types:

```java
import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class PolicyCheckingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedAudience;

    public PolicyCheckingIntrospector(
        OpaqueTokenIntrospector delegate,
        String expectedIssuer,
        String expectedAudience
    ) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedIssuer = Objects.requireNonNull(expectedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // delegate already performed authenticated POST to AS and required active=true.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Object issuer = principal.getAttribute("iss");
        if (!expectedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException("Invalid token issuer");
        }

        Object audience = principal.getAttribute("aud");
        boolean matchesAudience =
            (audience instanceof String s && expectedAudience.equals(s))
            || (audience instanceof Collection<?> values
                 && values.contains(expectedAudience));

        if (!matchesAudience) {
            throw new BadOpaqueTokenException("Invalid token audience");
        }

        return principal;
    }
}
```

The example uses Java 16+ pattern-matching `instanceof`. It is an **illustrative class** lacking bean wiring for `delegate`, checking only two fields to highlight the security boundary. Production implementations must:

1. Register a **delegate introspector configured by Spring/SDK with exact URI, TLS, and client authentication**.
2. Ensure `active=false`/bad JSON/HTTP errors/timeouts from `delegate` **never produce a valid principal**.
3. Accept only **token types/access token profiles** permitted by the RS, rejecting refresh/ID/client assertions.
4. Validate `exp`/`nbf`/required scopes/client/tenant/sender proof per AS/RS model.
5. If the AS omits `aud` or `iss` from metadata, **require an equivalent AS-side verification contract** or deny—never arbitrarily comment out guards.
6. Never log `token` in exceptions or full debug `principal` dumps.

### 13.3. Bean Registration Must Avoid Self-Reference

Creating a `@Bean OpaqueTokenIntrospector` that injects `OpaqueTokenIntrospector` from the same context risks circular dependencies or unwanted auto-config overrides. Depending on framework version, construct the delegate explicitly (via `SpringOpaqueTokenIntrospector` or matching builder) and **wrap** it in the policy checker, or configure the introspector via the supported DSL. Never inject a bean into itself.

### 13.4. Inactive Tokens and RS HTTP Responses

For invalid/expired/revoked tokens, resource servers usually return **401 Unauthorized** with OAuth Bearer error `invalid_token` per RFC 6750 where applicable. For active tokens lacking `orders:write`, return **403 Forbidden** / `insufficient_scope`.

**Never let an introspection network outage turn into "anonymous request treated as authenticated."** Outages can surface as `503` at the service layer to distinguish availability failures from invalid credentials, **granting no access** without trusted active evidence.

### 13.5. Never Mock `active=true` in Unit Tests and Assume Production Parity

A test mocking `OpaqueTokenIntrospector` skips TLS/Basic/AS/JSON errors. Run **real integration tests** against a test AS supporting token revocation and introspection; unit tests verifying controllers/authorization policies alone do not substitute for end-to-end checks.

## 14. Java: Standalone Introspection Client Pattern

To understand request/response mechanics, imagine an RS calling the AS with Java `HttpClient`. In production, **prefer Spring Security/resource-server SDKs** over writing an incomplete custom introspection client.

### 14.1. POST Builder and Response Classification

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public final class EducationalIntrospectionClient {
    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    private final URI trustedEndpoint =
        URI.create("https://id.example.test/oauth2/introspect");

    // Values must come from a secret manager, never hardcoded.
    public HttpRequest newRequest(
        String accessToken,
        String introspectorClientId,
        char[] introspectorClientSecret
    ) {
        if (accessToken == null || accessToken.isBlank()) {
            throw new IllegalArgumentException("Access token is required");
        }

        // Form-encode both client ID and client secret per OAuth 2.0
        // before assembling HTTP Basic credentials.
        String body = "token="
            + URLEncoder.encode(accessToken, StandardCharsets.UTF_8)
            + "&token_type_hint=access_token";

        String encodedId = URLEncoder.encode(
            introspectorClientId, StandardCharsets.UTF_8);
        String encodedSecret = URLEncoder.encode(
            new String(introspectorClientSecret), StandardCharsets.UTF_8);
        String basicParts = encodedId + ":" + encodedSecret;
        String basic = Base64.getEncoder().encodeToString(
            basicParts.getBytes(StandardCharsets.UTF_8));

        return HttpRequest.newBuilder(trustedEndpoint)
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type",
                "application/x-www-form-urlencoded")
            .header("Accept", "application/json")
            .header("Authorization", "Basic " + basic)
            .POST(HttpRequest.BodyPublishers.ofString(body))
            .build();
    }
}
```

**Warning:** this is **educational code about HTTP transport**, **not a complete production client**. Per RFC 6749 §2.3.1, client ID/secret require form-encoding before joining for Basic; the example illustrates that step yet creates `String` instances holding secrets that cannot be reliably zeroed, and omits structured error parsing, issuer/audience policies, caching/retries, key rotation, and production TLS tuning. In production, use vetted OAuth client libraries, secret managers, and resource-server frameworks; never copy this snippet verbatim into live systems.

### 14.2. Checking the Response at the JSON Layer

Response-checking pseudocode:

```text
response = executeAuthenticatedIntrospectionRequest()

if HTTP status != 200:
    raise IntrospectionUnavailableOrUnauthorized

json = strictParseJsonObject(response.body)
if json.active is not Boolean:
    raise InvalidIntrospectionResponse

if json.active == false:
    raise InvalidAccessToken

require issuer/audience/token_type/exp/nbf/scope/client policy
require resource/tenant authorization separately

return authenticatedPrincipalWithVerifiedClaims
```

Never convert `"false"` (string) to boolean via permissive parsers; never treat `json.get("active") != null` as true; never default `active=true` when the field is missing.

### 14.3. Why 200 Responses Require Strict Parsing

A bug like:

```java
// WRONG: any 200 response from the endpoint is treated as allow.
if (response.statusCode() == 200) {
    return allow();
}
```

will **accept `{"active":false}` too**. This single bug defeats the entire revocation design. Parse and verify **exact boolean `true`**, then run policy checks.

## 15. Revocation at the AS: Java/Pseudocode Example via Grant State

When handling revocation, the AS must update **authoritative authorization state** rather than just "removing access token strings from logs."

```java
// PSEUDOCODE: not a built-in Spring Authorization Server API.
@org.springframework.transaction.annotation.Transactional
public void revokeGrant(
    String grantRef,
    VerifiedAuthority caller
) {
    var grant = grantRepository.lockById(grantRef);
    if (grant == null) {
        return; // Per endpoint/profile, avoid leaking existence.
    }

    policy.requireCallerCanRevoke(caller, grant);

    if (!grant.isRevoked()) {
        grant.markRevoked();
        grant.incrementVersion();
        grantRepository.save(grant);
    }

    // If tokenStore is in the same database, update required state
    // within an appropriate transaction.
    // If event bus is external, use outbox/retry/reconciliation.
    outbox.enqueueGrantRevoked(grantRef, grant.version());
}
```

`VerifiedAuthority`, `grantRepository`, `outbox`, and their methods are illustrative abstractions, not built-in classes. **Never return 200 unconditionally to unauthenticated/unauthorized callers**; RFC 7009's masking of token existence does not waive client authentication.

### 15.1. Never Publish Events Before Durable State

If the AS emits a `revoked` event and the DB transaction rolls back, the RS may deny a still-valid token; conversely, committing the DB while dropping the event leaves caches active. A **transactional outbox** or equivalent consistency pattern publishes post-commit with retries/reconciliation. Even with an outbox, the RS still needs bounded TTLs/freshness.

### 15.2. Never Rewrite a JWT Signature on Revocation

An already-issued JWT cannot have bytes/claims altered while keeping its old signature. A revocation-aware AS can check `jti`, grant IDs, session/security versions, or denylists to return `active=false`. Issuing a replacement token is **new issuance**, not editing the old JWT.

### 15.3. Spring Authorization Server

Spring Authorization Server includes concepts such as `OAuth2AuthorizationService`, token metadata/invalidation, and AS endpoints. Depending on version and storage adapter, verify:

- The revocation endpoint enforces proper client authentication/ownership/token hints.
- Access/refresh tokens link properly to the authorization grant.
- Introspection lookups read **invalidated state** and required consent/grant policies.
- Multi-instance persistence provides appropriate consistency.
- Revoked tokens never "re-activate" after restarts/cache misses/replication.

Never infer from a framework exposing `/oauth2/introspect` that the entire system guarantees instant revocation: response caches, resource server behavior, and replication still depend on operational architecture.

## 16. Securing the Introspection Endpoint

### 16.1. Introspection Is a Metadata Disclosure Point

An active response can reveal `sub`, `client_id`, `scope`, `aud`, lifetimes, and principal identifiers. If arbitrary clients can scan tokens through the endpoint, they can:

- Determine whether a token string exists/is active.
- Probe which services/users hold what privileges.
- Guess tenants or accounts.
- Overload the AS via brute-force token lookups.

Controls:

1. **Authenticate/authorize** callers; appropriate scopes/roles for introspection.
2. Protect with TLS, adding IP restrictions/mTLS when threat models demand.
3. Return **minimal metadata** needed by the RS, especially avoiding subject exposure when unnecessary.
4. Return `{"active":false}` when withholding inactive/unauthorized token details per RFC.
5. Rate limits, quotas, anomaly detection, and store protection against token scans.
6. Never log raw tokens or Basic headers.

### 16.2. Never Let Tokens Route to Arbitrary ASs

A multi-issuer resource server reading an unverified `iss` claim to build an introspection URL invites SSRF/token exfiltration:

```text
Attacker sends opaque string or JWT with untrusted iss URL
RS picks introspection endpoint from that URL
RS sends bearer token to attacker's server
```

**Right:** select issuer/endpoint from trusted **registration/trust configuration** and verified request routing, never from URLs inside unverified tokens.

### 16.3. Never Log Tokens Even When Inactive

A bearer token does not become "safe to log" once introspection returns `false`:

- The token might have suffered temporary replication lag/AS errors.
- The client might have accidentally sent a refresh token or client assertion.
- Logs might capture a credential still active in another environment.
- Combining tokens with session/user metadata raises correlation risks.

Log reason codes and request IDs; never print token prefixes/suffixes by default.

### 16.4. Dedicated Client Authentication Credentials for RSs

Introspection Basic secrets/private keys must:

- Never be embedded in SPAs/native apps.
- Never be shared with resource-owner passwords.
- Live in secret managers/PKI with rotation and least privilege.
- Never be dumped by outbound proxies/HTTP interceptors.
- Never be forwarded across redirects to other hosts.

The AS should audit RS introspection calls under the **registered introspector identity**, excluding raw tokens.

### 16.5. Distinguish Caller Authorization from Token Authorization

The AS authenticating `orders-api-introspector` means **the RS is authorized to ask**; it does not mean `user-42`'s token is active. Conversely, an active token does not mean any caller can read its metadata. The two authorization layers must stay independent.

## 17. Error Handling and Failing Closed Under High Load

### 17.1. AS Failures Do Not Grant Access

Dangerous pattern:

```java
// WRONG: turns an introspection outage into a bypass.
try {
    return introspectAndAuthorize(token);
} catch (Exception e) {
    return allowBecauseInternalNetwork();
}
```

If security requires **latest active state on every request**, endpoints must never allow requests through on AS timeout. Depending on UX, the RS may return **503 Service Unavailable** rather than 401 to indicate a dependency outage, never minting an authenticated principal out of silence.

### 17.2. Retries Must Be Bounded

- Retry transient network/`5xx` errors with **timeouts, backoff, jitter, and max attempts**.
- Never retry indefinitely per request, causing cascading AS failures.
- Never retry `invalid_client` thousands of times with the same broken secret; that is a config/rotation error.
- Never retry `active=false` hoping to hit a lagging node that has not seen revocation.
- Use circuit breakers strictly per policy; never open an allow path when a circuit is open.

### 17.3. Cache Fallback Only When Security Contract Permits

Some systems permit **bounded stale introspection** during outages for low-risk APIs. If doing so, explicitly define:

- Maximum stale interval and eligible resource classes.
- Never use stale positive caches once a token/grant is **known** to be revoked.
- Never use stale caches for admin/payment APIs when immediate revocation is required.
- Monitoring, auditing, emergency deny, and backpressure.

This is a **deliberate trade-off exception**, not a recommended default. Absent explicit requirements, **fail closed** is the conservative stance.

### 17.4. Error Mapping

Illustrative classification rules:

| Internal Event | HTTP to API Caller (Illustrative) | Audit Code |
| --- | --- | --- |
| Token inactive | 401 / `invalid_token` | `INTROSPECTION_INACTIVE` |
| Token active, wrong audience | 401 / `invalid_token` | `AUDIENCE_MISMATCH` |
| Token active, missing scope | 403 / `insufficient_scope` | `SCOPE_DENIED` |
| Token active, tenant policy denies | 403 | `RESOURCE_POLICY_DENIED` |
| AS introspection 401 | 503/5xx per service contract; **never allow** | `INTROSPECTION_CLIENT_AUTH_FAILED` |
| Introspection timeout | 503 per service contract; **never allow** | `INTROSPECTION_UNAVAILABLE` |
| JSON missing `active` | 503/401 per parser/error contract; **never allow** | `INTROSPECTION_INVALID_RESPONSE` |

The RS should avoid returning sensitive token/subject details to failing callers. Record **controlled reason codes** for operators without leaking raw tokens.

## 18. Introspection in OAuth/OIDC and Other Grants

### 18.1. Authorization Code + PKCE

The user authenticates and consents at the OP/AS, the AS issues a code, the client exchanges the code with `code_verifier` at the token endpoint, and receives an API access token. **Introspection does not replace PKCE**: it inspects tokens only post-issuance. If an authorization code is intercepted, PKCE remains essential to stop unauthorized code exchange.

### 18.2. Client Credentials

A service using `client_credentials` receives an M2M access token. Introspection returns `client_id`, scope/audience, and optionally `sub` per token profile. **Never invent an end-user identity** merely because `sub` is present. Revoking client registration or credentials does not automatically cause old JWT access tokens to be rejected immediately by offline RSs.

### 18.3. Refresh-Token Rotation

A client uses a refresh token to obtain new access tokens. When the AS detects **reuse of a rotated refresh token**, it can revoke the token family/authorization grant per security policy. Subsequent introspection on related access tokens **can reflect `active=false`** if the AS/store links token families and grants.

Never assume all providers share identical family-revocation semantics; check contracts/implementations.

### 18.4. OIDC Logout

User logout at an RP or OP **does not automatically equal** revoking all access tokens. If the system implements logout-triggered grant revocation, the AS updates state and introspection reflects inactive. Otherwise, access tokens may stay active. Distinguish **OP SSO sessions**, **RP application sessions**, **refresh tokens**, and **access tokens**.

### 18.5. Sender-Constrained Tokens

For mTLS-bound tokens (RFC 8705) or DPoP-bound tokens (RFC 9449), introspection may return confirmation metadata such as `cnf` per profile. However, **AS returning `active=true` does not replace the RS verifying the client certificate or DPoP proof** on the request. If the RS skips sender proof, copied tokens can be misused.

## 19. Testing: Revocation Must Change Real Outcomes

The most important test is **E2E revoke → introspection inactive → RS deny**, not merely testing that the AS returns 200 on the revocation endpoint.

### 19.1. Functional Test Matrix

| # | Scenario | Expected Introspection / RS Behavior |
| --- | --- | --- |
| 1 | Active opaque access token, valid audience/scope | `active=true`, RS may allow after policy |
| 2 | Unissued opaque token | `active=false`, RS denies |
| 3 | Expired token `exp` | `active=false` or RS time-check denies |
| 4 | Token before `nbf` | RS denies / AS inactive per policy |
| 5 | Token freshly revoked via RFC 7009 | Introspection shows new `active=false` state |
| 6 | Revoke nonexistent token with authenticated client | Endpoint follows RFC 7009 without leaking existence |
| 7 | Revocation request wrong client secret | Unauthorized revocation blocked; client auth error |
| 8 | Another client tries revoking unowned token | AS rejects/masks existence per policy |
| 9 | Revoke refresh token with cascade configured | Related access tokens turn inactive per policy |
| 10 | Revoke access token, refresh stays active per policy | Test AS semantics specifically; never guess cascades |
| 11 | User revokes consent | Grant cannot mint new tokens; old tokens per policy |
| 12 | Admin disables OAuth client | Token issuance blocked; existing AT state per policy |
| 13 | Token family revoked due to refresh reuse | Related tokens invalidated per policy |
| 14 | JWT revoked, RS offline-only validation | Confirm **revocation is not reflected automatically** |
| 15 | JWT revoked, AS tracks `jti`/grant | Introspection reflects inactive |
| 16 | Active token with wrong audience | `active=true` possible, RS **still denies** |
| 17 | Active token missing scope | RS 403, no privilege escalation |
| 18 | Active token from another tenant | RS policy denies |
| 19 | Client Credentials token sent to user-only endpoint | RS denies per principal type |
| 20 | OIDC ID token sent as access token | RS denies token type/aud |
| 21 | Refresh token sent to RS | RS denies, even if still active for refresh at AS |
| 22 | Wrong introspection hint | AS follows RFC; RS never trusts hint as token type |
| 23 | Introspection without `token` | 400/standard error, deny |
| 24 | Introspection lacking RS authentication | AS withholds protected metadata |
| 25 | Introspection caller lacks rights to that token | `active=false` or error per AS policy, no metadata leak |
| 26 | Introspection returns `{"active":false}` | RS denies despite HTTP 200 |
| 27 | Response `{"active":"true"}` | Denied because string is not Boolean |
| 28 | Response missing `active` | Fail closed |
| 29 | Response `{"active":true}` yet missing `aud` | Deny without equivalent AS contract |
| 30 | HTTP 401 from introspection | Misconfigured RS auth, fail closed |
| 31 | HTTP 5xx/timeout | Fail closed or explicitly evaluated fallback |
| 32 | Basic introspection secret rotated | Old secret rejected, new works |
| 33 | Revoked token while RS positive cache valid | Measure stale-allow window against security SLA |
| 34 | Cache TTL expires post-revocation | RS re-introspects → inactive → denies |
| 35 | Cache cross-audience confusion | API A response not reused for API B |
| 36 | Multi-region replication lag | Revoked token never re-activates contrary to policy |
| 37 | Concurrent revocation and API request | Verify ordering/authorization boundary |
| 38 | AS restart after revocation | Old token does not revert to active |
| 39 | Introspection rate limit | No bypass created, clear failure handling |
| 40 | Token in URL/logs/APM | Security test fails |
| 41 | DPoP/mTLS token missing proof | RS denies despite active introspection |
| 42 | Wrong introspection issuer host | RS never sends token to untrusted endpoint |
| 43 | Revoked grant while token row active | Introspection must check parent grant state |
| 44 | Malformed form-urlencoded/duplicate `token` fields | AS never parses ambiguity into access |

### 19.2. Test for `active=false`

Pseudocode:

```java
// Java test pseudocode; helpers are not built-in APIs.
@Test
void revokedTokenDoesNotAuthorizeOrdersApi() {
    var accessToken = testAuthorizationServer.issueOpaqueAccessToken(
        "orders-api", "orders:read");

    assertTrue(testAuthorizationServer.introspect(accessToken).active());

    testAuthorizationServer.revoke(accessToken);

    assertFalse(testAuthorizationServer.introspect(accessToken).active());
    assertEquals(401, ordersApi.getOrders(accessToken).statusCode());
}
```

`testAuthorizationServer.issueOpaqueAccessToken`, `revoke`, and `ordersApi.getOrders` are **synthetic test fixtures**. Real tests must hit configured HTTP endpoints rather than faking booleans to claim integration works.

### 19.3. Testing Stale Caches and Boundaries

```text
Given:
  introspection positive TTL = 30 s
  token exp = T+120 s
  AS revokes token at T+5 s

When:
  RS receives request at T+6 s and T+31 s

Then:
  T+6 s may be stale-allowed under this explicit cache policy
  T+31 s must revalidate and deny if AS state visible
  Observed time-to-deny must meet defined security objective
```

If the security SLA requires **revocation within 2 seconds**, a 30-second cache **fails** unless backed by invalidation and additional guarantees. Avoid arbitrary `Thread.sleep` in production; use controlled clocks/test fixtures and verify consistency.

### 19.4. Negative Paths Must Check Side Effects

When the AS returns inactive or the RS cannot verify the token:

1. Never execute unauthorized business writes, DB updates, money transfers, or message publishes.
2. Never create authenticated sessions or fake user principals.
3. Never call downstream APIs using that credential.
4. Never retain stale-positive caches after receiving a revoked marker.
5. Never log raw bearer tokens or introspection credentials.
6. Never fall back to skipping audience/scope checks.

### 19.5. Metrics to Verify Operations

Never place token IDs or raw tokens into metric labels due to cardinality, privacy, and security. Use aggregate metrics:

```text
introspection_requests_total{result="active|inactive|error"}
introspection_request_duration_seconds
introspection_cache_hits_total{kind="positive|negative"}
introspection_fail_closed_total{reason="timeout|bad_response|auth"}
revocation_requests_total{result="accepted|error"}
revocation_propagation_delay_seconds
resource_access_denied_total{reason="inactive|audience|scope|policy"}
```

Measuring `revocation_propagation_delay_seconds` requires test/telemetry correlation **without leaking bearer tokens** and clear definitions of revoke-commit vs. RS-reject timestamps. Never infer from aggregate `active=false` counts that revocation is always fast.

## 20. Practical Scenarios

### Scenario A — User Revokes App Access, API Still Returns 200

A user revoked calendar access, yet `calendar-api` keeps returning data:

1. Did the AS record the grant as `REVOKED`?
2. Does direct AS introspection return `active=false`?
3. How long is the RS's positive cache TTL?
4. Is the token an offline JWT or an introspected opaque token?
5. Did the API request pass authorization before the revocation timestamp?

Never look solely at a "Disconnected" UI state and conclude all requests are blocked.

### Scenario B — Opaque Token Revoked, Yet Gateway Only Checks `exp`

A gateway caches opaque tokens with `active=true` and `exp` of 30 minutes, with no short TTL. When the user revokes after 1 minute, the API keeps allowing for 29 minutes.

**Fix:** set cache TTLs per revocation objective, event invalidation/short-lived tokens, or per-request introspection on sensitive endpoints. `exp` does not replace grant state.

### Scenario C — JWT Revoked, Yet RS Has No Denylist

A signed JWT has 15 minutes left. The AS has a denylist, yet the RS validates offline only. **There is no natural way for the RS to see that change.** Add introspection/denylist checks/event feeds/short TTLs. Do not try editing JWT signatures; fix the enforcement architecture.

### Scenario D — Introspection HTTP 200, API Must Still Reject

The AS returns:

```json
{
  "active": false
}
```

A custom client checks only `HTTP status == 200` and allows. **Critical bug:** boolean `active` is mandatory and cannot be skipped. Write negative tests and use a vetted framework introspector.

### Scenario E — Token Active, Yet Wrong Audience

`profile-api` has an active token `aud=profile-api`. An attacker sends it to `payments-api` under the same issuer. If Payments RS checks only `active=true` and matching scope names, cross-resource reuse occurs. **Enforce audience/client/resource binding.**

### Scenario F — AS Introspection Outage

The AS loses DB connectivity. The RS cannot verify revocation state. If code catches exceptions and allows because "we are on an internal network," an availability outage becomes a security bypass. **Fail closed** or use an explicitly risk-evaluated, staleness-bounded fallback.

### Scenario G — Refresh Token Still Active After Consent Revocation

The user revokes consent and the UI reports success, yet the client keeps using a refresh token to mint new access tokens. The flaw lies in **AS grant/token-family state** and issuance gates, not RS introspection alone. Revoke/audit refresh grants and test refresh flows.

### Scenario H — Two-Region Inconsistency

AS region A returns inactive while region B returns active for the same token after revocation, due to replica lag, caches, or missing shared versioning. **Fix consistency/invalidation**, test monotonic state, and measure time-to-deny across all regions.

### Scenario I — RS Introspection Credential Leaked

A CI job logs `orders-api-introspector`'s Basic credentials. An attacker can query introspection to probe metadata or load the AS depending on policy. Rotate/disable introspection credentials, review endpoint access logs, and restrict allowed audiences/clients. **Never wait for access tokens to expire when handling an RS credential leak.**

## 21. Incident Response for Token Theft and Revocation Delays

### 21.1. Distinguishing Access Token Leaks from Client Secret Leaks

- **Leaked bearer access token:** attacker can replay the active token at matching audience/scope RSs; revoke token/rotate grant/denylist/TTL per architecture.
- **Leaked refresh token:** attacker can mint new access tokens; revoke refresh family, check reuse/rotation, evaluate already-issued access tokens.
- **Leaked OAuth client secret/private key:** attacker can mint new tokens or call introspection/revocation depending on client privileges; rotate/disable source credentials.
- **Leaked RS introspection credential:** attacker can abuse metadata queries; rotate and restrict endpoint permissions.

Never treat "log out user" as a complete remediation for every type of leak.

### 21.2. Containment Procedure

1. **Stop the leak source:** disable header/body dumps, revoke unneeded log access, isolate crash reports/APMs.
2. **Scope the incident:** issuer, token type, audience, scope, grant/client, timeframe, and target RSs.
3. **Revoke at the right layer:** access tokens, refresh token families, grants/consents, or client credentials per threat model.
4. **Verify AS state:** introspection returns inactive across necessary paths/regions.
5. **Verify RS enforcement:** API requests using matching fixtures are denied; measure cache/replication lag.
6. **Assess business impact:** unauthorized calls, tenant/resource accesses, writes completed before revocation.
7. **Audit logs/backups:** handle credential copies per retention/forensic policies without pasting tokens into tickets.
8. **Harden prevention:** TTLs, sender constraints, scope/audience minimization, monitoring, integration tests.

### 21.3. "Revoked" Yet Token Still Accepted

A useful incident report separates:

```text
revocation_requested_at:
revocation_committed_at:
first_introspection_inactive_at:
last_observed_rs_allow_at:
first_observed_rs_deny_at:
cache_ttl_and_replication_context:
token_audience_and_scope:
affected_resources:
corrective_action:
```

These are **investigation fields**; never paste raw access tokens into reports. When timing data was not captured, record **unknown** rather than inventing latencies.

## 22. Practice Exercises

### Exercise A — Interpreting State

Three tokens:

```text
Token A: exp in 10 minutes, revoked 2 minutes ago.
Token B: no revocation event, exp passed 1 minute ago.
Token C: active at AS, aud=profile-api, caller invokes orders-api.
```

Identify the appropriate introspection/RS responses and explain why `active=false` cannot itself reveal whether A or B fell into which category.

### Exercise B — Using the Right RFC

Given two endpoints:

```text
POST /revoke
POST /introspect
```

Explain **who calls each, inputs, outputs, and purpose**. Why does `/revoke` returning HTTP 200 not prove a token was previously active? Why does `/introspect` returning HTTP 200 not prove a token is active?

### Exercise C — Measuring Revocation Propagation

System parameters:

```text
AS replica lag: up to 3 s
RS positive cache TTL: 45 s
Token exp: in 10 min
```

Discuss the *stale-allow window* that can arise. If the revocation SLA is 5 seconds, what must change in AS replication, cache TTL, invalidation, and RS behavior? **Do not state an exact worst-case figure without knowing interactions across cache tiers, clocks, and networks.**

### Exercise D — Writing an RS Policy

Introspection returns:

```json
{
  "active": true,
  "iss": "https://id.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "client_id": "shop-web",
  "sub": "user-42"
}
```

Request:

```text
POST /v1/orders/99/cancel
Order 99 belongs to tenant-B
User 42 belongs only tenant-A
```

Write the checks on method/action scope, tenant membership, and resource ownership causing the RS to deny despite an active token.

### Exercise E — Fixing Buggy Java Code

```java
// WRONG: 200 response does not prove active=true.
if (introspectionResponse.statusCode() == 200) {
    return true;
}
```

Describe proper parsing/validation: HTTP 200 + JSON object + Boolean `active=true` + issuer/aud/type/scope/expiry/policy; fail closed on errors or inactive.

### Exercise F — Revoked JWT

A JWT access token with `aud=orders-api` has 20 minutes remaining. The AS marks the grant `REVOKED`, yet the RS uses only JWKS and `exp` to validate. Diagram why the RS still allows it and three strategies to cut lag: introspection/denylist checks, event invalidation/grant versions, or short TTLs.

### Exercise G — Refresh Token Family

A client uses refresh token `R1` to obtain `A1`; after rotation, an attacker reuses `R1`. The AS decides to revoke the family. Identify which tokens/grants must be invalidated per AS policy and write tests showing:

1. The old refresh token cannot mint new tokens.
2. The current refresh token in the family is revoked per policy.
3. Related access tokens become inactive via introspection if the AS targets that guarantee.
4. The RS denies access within revocation propagation policy.

### Exercise H — Outage and Fail Closed

AS introspection times out after 5 seconds. The app has:

```text
try introspect
catch timeout -> allow if request from private subnet
```

Explain the risk. Design timeouts/retries/circuit breakers/HTTP 503 and alerts without granting access when reliable active state is absent.

### Exercise I — Introspection as an Oracle

A public endpoint lets anyone submit `token` and returns `sub`, `scope`, and `active`. Describe token scanning, metadata privacy, rate limiting, authenticated RS identities, audience restrictions, and minimal `active=false` responses.

### Exercise J — Cache Key Isolation

Two RSs `orders-api` and `payments-api` share a Redis cache for introspection results keyed solely by the token string. Identify cross-audience response reuse, raw tokens in cache keys/diagnostics, stale-TTL risks, and design a protective cache key/context.

### Exercise K — Consent Revocation and Logout

A user selects "Disconnect app" yet stays logged into the OP and RP. The access JWT has 8 minutes left. Distinguish **grant revocation**, **refresh family revocation**, **access JWT denial**, **RP logout**, and **OP logout**, stating what introspection needs to reflect revocation promptly.

## 23. Production Deployment Checklist

- [ ] Understand **RFC 7009 revoke** differs from **RFC 7662 introspection**; revoke API HTTP 200 does not itself prove tokens are inactive at every RS.
- [ ] AS maintains authoritative token/grant state linking client, subject/service, resource/audience, scopes, expiry, and revocation.
- [ ] Introspection of revoked tokens returns **`active=false`** in RS contexts per policy.
- [ ] Inactive introspection responses withhold unneeded subject/scope/expiry details.
- [ ] RS calls the endpoint with **POST form-urlencoded**, `token`, and optional `token_type_hint` over HTTPS.
- [ ] Introspection endpoint enforces **caller authentication/authorization**, rate limits, and privacy controls.
- [ ] RS never lets callers select introspection URLs/issuers; uses fixed/allowlisted trust configs.
- [ ] RS accepts `active` only as an exact Boolean true; 200/JSON missing `active` is insufficient.
- [ ] HTTP 401/403/5xx/timeouts/malformed JSON from introspection never build an authenticated principal; **fail closed** per policy.
- [ ] RS verifies token type, issuer, audience, expiry/not-before, scope, client/subject/tenant, and resource policy.
- [ ] RS rejects ID tokens, refresh tokens, and client assertions when the endpoint requires an access token.
- [ ] RS has a policy when introspection omits `aud`/`iss`; never drops security checks without an equivalent AS contract.
- [ ] Offline JWT access tokens use revocation-aware mechanisms when pre-expiry revocation is required; never equate a valid signature with latest grant state.
- [ ] Positive introspection cache TTLs and invalidation match security objectives and never exceed token expiry.
- [ ] Cache keys isolate issuer, audience/RS, token type/policy; never write raw tokens into cache dumps/logs.
- [ ] Negative caching, rate limits, and circuit breakers neither open bypasses nor exhaust AS/RS via token scanning.
- [ ] Multi-instance/region setups use proper consistency/versioning/replication; terminally revoked tokens never resurrect.
- [ ] Test token revocation vs. refresh/parent grant revocation, token families, and client disabling per published semantics.
- [ ] Measure **revocation commit → first introspection inactive → RS deny** across required paths/regions.
- [ ] High-risk APIs consider commit-time re-checks to stop requests already past auth prior to revocation.
- [ ] mTLS/DPoP-bound tokens undergo RS sender-proof verification, not merely introspection `cnf`.
- [ ] Introspection credentials live in secret managers/PKI with least privilege/rotation and never follow redirects.
- [ ] Never log raw tokens, Basic headers, client secrets, unneeded UserInfo/PII, form bodies, or client assertions.
- [ ] Integration tests cover `active=false`, wrong aud/scope/issuer/type, outages, stale caches, revocation cascades, multi-region, and concurrency.
- [ ] Incident plan distinguishes access token theft, refresh theft, client credential theft, and introspection credential theft.

## 24. Self-Check Questions

**1. How do revocation and introspection differ?** Revocation updates the permission state of a token/grant; introspection queries that status and metadata.

**2. Which RFC defines the token revocation endpoint?** RFC 7009.

**3. Which RFC defines the introspection endpoint?** RFC 7662.

**4. Which field must an introspection request contain?** `token`; `token_type_hint` is optional.

**5. What HTTP method and encoding does an introspection request use?** POST, `application/x-www-form-urlencoded`, over TLS.

**6. If the AS returns `{"active":false}`, was the token definitely revoked by the user?** No; it could be expired, unknown, out of context, or withheld from the caller.

**7. Does AS returning HTTP 200 mean the token is active?** No. HTTP 200 with `active=false` is still a valid response.

**8. When an RS receives HTTP 401 from introspection, should it let the token through?** No. That is an introspection caller authentication/authorization or integration failure; fail closed.

**9. Does `active=true` grant access to all APIs?** No. The RS still verifies audience, scope, type, issuer, tenant, and resource policies.

**10. Why do signed JWTs keep working after revocation if the RS is offline?** Signature and expiry do not reflect updated grant state without a revocation-aware mechanism.

**11. Do opaque tokens automatically guarantee instant revocation?** No, not if the RS caches active results or AS replicas lag.

**12. Does `token_type_hint=access_token` turn a refresh token into an access token?** No. It is only an AS lookup hint; the RS still verifies token type.

**13. Does revoking a refresh token always revoke related access tokens across every provider?** Never assume; check RFC/provider semantics and actual implementation.

**14. Should an introspection response be cached for 1 hour if the token lives 1 hour?** Only if security objectives tolerate that revocation lag; usually far too long for sensitive permissions.

**15. On `active=false`, may raw bearer tokens be logged for debugging?** No. Tokens remain sensitive credential data.

**16. If a token with `aud=profile-api` introspects active, can it be used at the Orders API?** No; wrong audience.

**17. If a token is active with `scope=orders:read`, can it delete an order?** No; write/delete scope/permissions and matching resource policy are required.

**18. If the revocation API returns 200, are all RSs guaranteed to deny immediately?** No. Introspection, caches, replicas, and offline JWT validation still matter.

**19. Why must the introspection endpoint authenticate the RS?** Because it can reveal token state and sensitive claims, creating a token enumeration oracle if public.

**20. May an RS introspect at a URI read from an unverified JWT `iss`?** No. That risks SSRF/token exfiltration and issuer confusion.

**21. When the AS times out, what should the RS do?** Never allow by default; fail closed or use a security-reviewed fallback per service contract.

**22. Does user logout at an RP automatically revoke access tokens?** Not necessarily. Sessions and token/grant revocation have separate lifecycles.

**23. How does a leaked client secret differ from a leaked access token?** Client credentials may let an attacker mint new tokens; access tokens are normally limited to their issued scope and lifetime.

**24. What must revocation tests ultimately prove?** The token/grant is invalidated at the AS, introspection reflects inactive, and the RS rejects API requests within freshness objectives.

## 25. Standards References

- **RFC 7662 — OAuth 2.0 Token Introspection:** POST request, `active` semantics, optional response members, caller authorization, and protected metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, token hint, client authentication, and access/refresh revocation relationships.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth clients/grants, token endpoint, client authentication, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer token transport, `invalid_token`/`insufficient_scope`, and token protection.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** issuer, audience, expiry, client ID, scope, and resource-server JWT validation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token theft/replay, refresh token rotation, sender constraints, and best practices.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource indicators and token separation.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client auth and certificate-bound access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession, `cnf`, and token replay protection.
- **RFC 8693 — OAuth 2.0 Token Exchange:** token types, subject/actor, and delegation per policy when applicable.
- **OpenID Connect Core 1.0:** ID token, UserInfo, and OIDC authentication lifecycle; distinct from access token introspection.
- **OWASP OAuth 2.0 Security Cheat Sheet:** least privilege, token handling, redirects, client authentication, and protecting bearer tokens.
- **Spring Security OAuth2 Resource Server documentation:** opaque token introspection, `OpaqueTokenIntrospector`, authority mapping, and authorization rules.
- **Spring Authorization Server documentation:** token grant storage, token revocation/introspection endpoints, and extension points.

**Conclusion:** **Token revocation takes effect in practice only when resource servers stop accepting invalidated tokens.** RFC 7009 provides the means to request revocation; RFC 7662 lets the RS query the AS for token state via `active`. For **opaque tokens**, introspection is typically the primary check; for **self-contained JWTs**, revocation-aware checks are needed to block tokens before `exp`. In all cases, **`active=false` must result in denial**, while **`active=true` must still pass token type, issuer, audience, scope, tenant, and resource-policy checks**. Caching, replication, outages, and offline JWT paths determine real revocation latency; **measure from revocation commit to RS denial**, protect introspection endpoints/credentials, and design fail-closed so stolen or replayed tokens never retain access past published bounds.
