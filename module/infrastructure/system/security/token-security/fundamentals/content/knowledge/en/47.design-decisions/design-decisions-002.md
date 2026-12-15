# Choosing local validation vs. introspection

## 1. The decision problem

Every request to a resource server requires an authentication decision: is the presented credential valid, still active, and issued within the API's trust scope? For access tokens, two common implementation approaches are:

- **Local validation:** The resource server verifies the token itself in-process. This is commonly used with signed JWTs; the API retrieves public keys from the issuer's JWKS and checks the signature and claims.
- **Token introspection:** The resource server sends the token to the Authorization Server's (AS) introspection endpoint to query its status and metadata. This is commonly used with opaque/reference tokens, though an AS can also support JWT introspection.

This decision directly affects request latency, resilience during AS incidents, how quickly token revocation takes effect, how claims are distributed, operational overhead, and trust boundaries between services.

Neither option is always better. You need to start from security and operational requirements: how fast must a token be invalidated, can the API depend on an online AS, how many resource servers exist, how frequently does permission data change, and what level of stale-cache risk can the system accept?

After this lesson, learners can:

- Distinguish local validation and introspection, and understand they are not strictly synonymous with JWT and opaque tokens.
- Compare latency, availability, revocation freshness, privacy, scale, and operational overhead.
- Design proper local JWT checks and secure introspection calls.
- Evaluate the impact of caching, key rotation, network failures, and AS outages.
- Choose a local, centralized, or hybrid model based on measurable requirements.
- Write an architectural decision with rationale, trade-offs, and review triggers.

## 2. Two axes to separate: token format and verification method

JWT/opaque describe **the form and representation of the token**. Local validation/introspection describe **where and how the system verifies the token**. These two concepts often go together but are not identical.

| Token format | Local validation | Introspection |
| --- | --- | --- |
| JWT access token | Common: verify signature and claims with trusted keys | Possible: AS accepts JWT and returns status/metadata via RFC 7662 |
| Opaque/reference access token | Requires server-side lookup or dedicated mechanism; cannot self-decode to infer state | Common: query AS or authorization service |
| Refresh token | Resource server should not verify this locally as an access token | Usually handled only by the token endpoint under refresh grant; do not send refresh tokens to business APIs |
| ID token | OIDC client verifies per OIDC Core, do not use as access token | Do not turn an ID token into an API credential just because it can be introspected |

A JWT with a valid signature still requires checking issuer, audience, expiration, token profile, and permissions. An opaque token has no readable payload; the resource server must query the token-managing authority or use a trusted reference mechanism. Conversely, introspection is not exclusively for opaque tokens: an AS can check a JWT, apply session/revocation state, and return a standardized result.

Therefore, the primary architectural question is: **does the resource server decide on its own based on the token data and received trust material, or must it query a central authority on each verification?**

## 3. How does local validation work?

With an asymmetrically signed JWT access token, the AS signs the token using a private key. The resource server retrieves the public key from a trusted JWKS endpoint and verifies the token locally.

Basic flow:

```mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant JWKS as JWKS endpoint
    participant C as Client
    participant API as Resource Server
    AS->>AS: Issue and sign JWT access token
    AS-->>C: access_token
    API->>JWKS: Fetch public keys (startup/cache/refresh)
    JWKS-->>API: JWKS
    C->>API: Request + Bearer JWT
    API->>API: Verify signature, iss, aud, exp, nbf, profile
    API->>API: Check scope and resource permissions
    API-->>C: Allow or deny
```

The resource server does not need to call the AS on every request if the public key is validly cached. It must execute all the following steps:

1. Parse the token according to the supported format and profile.
2. Accept only algorithms on the configured allowlist; do not let the token header choose the algorithm.
3. Select the right key by the `kid` header claim from the registered issuer's JWKS.
4. Verify the signature using a vetted library.
5. Check that `issuer` matches the trusted issuer exactly.
6. Check that `audience` contains the current resource/API.
7. Check `expiration`, `not-before`, and a small approved clock tolerance.
8. Check token type/profile and required claims per the access token contract.
9. Map scope/permissions and check permissions on the endpoint, tenant, and object.

**A valid signature does not mean the request is authorized.** Local validation only establishes that the token is trustworthy per the issuer and technical conditions; authorization must still apply business policies.

### 3.1. Advantages

- No round trip to the AS on every request; lower and more predictable latency.
- The resource server can continue verifying tokens when the AS is temporarily unreachable, provided valid trusted keys exist and policy allows.
- Reduces load on the introspection endpoint and reduces runtime coupling between APIs and the AS.
- Well-suited for systems with high request volume, many services, and tight latency requirements.
- JWTs can carry the necessary claims for the resource server to decide without additional lookups.

### 3.2. Limitations and risks

- Tokens are generally not invalidated immediately across all APIs if the resource server only verifies signatures and expiration.
- Claims in the token can become stale when roles, consent, tenant membership, or account status change.
- Every resource server must properly configure issuer, audience, algorithms, key caching, and claim mapping.
- JWT tokens are typically larger than opaque tokens and can contain unnecessary claims if issuance is poorly designed.
- Key rotation, JWKS refresh, clock skew, and validator configuration become operational responsibilities at each resource server.
- If multiple APIs share a single audience or accept overly broad claims, a token can be used across unintended boundaries.

## 4. How does introspection work?

With introspection, the resource server sends the token to an endpoint of the AS or authorization service. The endpoint verifies the token against centralized state and returns metadata. RFC 7662 defines the introspection protocol for OAuth 2.0.

Basic flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Resource Server
    participant AS as Authorization Server
    participant DB as Token / Session Store
    C->>API: Request + Bearer opaque token
    API->>AS: POST /introspect (authenticated resource server)
    AS->>DB: Look up token, expiry, revocation, policy
    DB-->>AS: State and metadata
    AS-->>API: active + permitted metadata
    API->>API: Check audience, scope, and resource permissions
    API-->>C: Allow or deny
```

An introspection request typically uses the `token` form parameter and an optional `token_type_hint`. The resource server must authenticate to the introspection endpoint per AS configuration, such as client authentication, mTLS, or a supported mechanism. Communication must be protected by TLS and the endpoint must only allow authorized resource servers to query token status.

The response can include `active`, `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, `iat`, `nbf`, `jti`, and other metadata depending on the AS. Under RFC 7662, the `active` field is the core signal; do not assume all extension fields are always present. The resource server must verify audience, scope, and context per the agreed contract, rather than allowing all operations simply upon seeing `active=true`.

### 4.1. Advantages

- The AS can check centralized token state, including expiry, revocation, session, consent, or dynamic policy by design.
- Opaque tokens do not have to carry claims that are easily readable or decodable at the client.
- Can reduce effective revocation time compared to pure local JWT validation, if uncached or short-cached.
- Permission or account status changes can be reflected faster without waiting for old tokens to expire.
- Resource servers have fewer responsibilities for handling token formats and signing keys; state verification logic is centralized.

### 4.2. Limitations and risks

- Every request can incur an additional network round trip, increasing latency and cost.
- The introspection endpoint becomes an online dependency; an outage can affect multiple APIs simultaneously.
- The AS must handle high introspection traffic and can become a bottleneck.
- Resource servers must manage client credentials, TLS, timeouts, retries, and circuit breakers.
- Introspection caching reduces load but creates a revocation delay; caching too long defeats the freshness benefit.
- If the AS returns overly broad metadata, the resource server receives more data than necessary; fields must be restricted and privacy protected.
- Connection failures must have a clear policy; failing open can turn an outage into a vulnerability allowing unverified tokens.

## 5. Comparison by decision criteria

| Criterion | Local validation (usually JWT) | Introspection (usually opaque) |
| --- | --- | --- |
| Per-request latency | Low; primarily CPU and key cache | Includes network round trip; depends on AS |
| Resource server throughput | Easy to scale horizontally, low central load | Depends on introspection capacity and scale |
| AS outage | Can continue if keys are cached and policy allows | Cannot verify new tokens without valid result/cache |
| Revocation freshness | Limited without denylist/push/session check | Closer to real-time if calling AS on every request |
| Claim freshness | Claims in token stay stale until expiration | Metadata can reflect current state |
| Token size | JWT is typically larger due to claims and signature | Opaque token is typically shorter |
| Privacy | Claims can be read by holders of unencrypted JWT; sensitive claims should generally be avoided | Content stays server-side; API receives introspected metadata |
| Key management | Resource server must trust JWKS, rotation, and algorithms | AS retains most token logic; resource server must still protect introspection credentials |
| Operational coupling | Lower at runtime, but coupled to issuer/JWKS | Higher because requests depend on a central endpoint |
| Debugging | Can inspect verified claims; do not log tokens | Relies on introspection reason codes/metadata; do not log tokens |
| Multi-resource | Audience and scope must be scoped to the right API | AS can enforce per-resource policy centrally |
| Cost | CPU and key distribution; fewer network calls | Network, AS capacity, credentials, and cache |

This table describes tendencies, not absolute guarantees. A JWT system might call a policy service on every request and still depend on the network; an introspection system might cache results and achieve low latency. You must measure with actual workloads, cache policies, and topologies.

## 6. Token revocation: the factor that often decides the choice

The most important question is usually: **after a token is revoked, how soon must the API stop accepting it?**

### 6.1. Pure local JWT validation

If the resource server only verifies the signature and claims, an already-issued JWT remains valid until expiration according to the verifier. Marking a token revoked in the AS database does not automatically alter the JWT already held by the client.

Ways to reduce this window:

- Short access token TTL, balanced against risk level and user experience.
- Denylist by `jti` or token reference, cached and synchronized across instances.
- Session/version check or policy lookup for sensitive operations.
- Push events or a revocation feed so resource servers update state.
- Using introspection for endpoints or token types requiring high freshness.

Each added mechanism has a cost and can make local validation partially dependent on central state. You must calculate propagation latency, availability, and behavior when the cache/event bus fails.

### 6.2. Introspection

If the resource server calls the AS every time, revocation status can be reflected on the very next introspection call. However, the outcome still depends on:

- Whether the AS writes revocation state immediately or with eventual consistency.
- Whether introspection replicas read fresh data.
- Whether the resource server caches positive responses.
- Whether caches are invalidated upon revocation.
- Whether in-flight requests started before the revocation timestamp.

Therefore, introspection does not automatically guarantee absolute instantaneous revocation. You must define a revocation freshness SLA from the time of the revocation request to the last API acceptance of the token.

### 6.3. Freshness budget example

Suppose the system requirement is that a revoked token must stop being accepted within at most 15 seconds:

| Component | Illustrative budget |
| --- | --- |
| AS writes revocation state | 2 seconds |
| State sync to introspection replicas | 3 seconds |
| Positive cache at resource server | Maximum 5 seconds |
| In-flight requests / propagation margin | 5 seconds |
| Total | 15 seconds |

This is an example budget allocation, not a default specification. If local validation uses a denylist/push event, a similar budget must be drawn up for publishing, delivery, cache invalidation, and request processing. If you cannot prove the SLA, do not claim that token revocation takes effect immediately.

## 7. Caching: the trade-off between performance and freshness

Caching appears in both models:

- Local validation caches public keys/JWKS, not authorization decisions for every subject.
- Introspection caches `active`/metadata results to reduce AS call volume.

### 7.1. JWKS caching

JWKS caching lets the resource server verify JWTs without calling the issuer on every request. Design considerations:

- Reasonable cache TTL, supporting refresh when encountering a new `kid`.
- Rotation overlap so new tokens are verified while old keys remain trusted for the required duration.
- Do not fetch keys from arbitrary URLs supplied by the token.
- Handle JWKS timeouts/5xx: do not accept unverified signatures.
- Have stale key limits and a runbook for key compromise.
- Check issuer and audience independently of the signature.

If a signing key is exposed, simply waiting for the JWKS cache to expire may not be sufficient. An emergency procedure is needed to remove the key, block tokens, update trust, and monitor propagation across all resource servers.

### 7.2. Introspection caching

Introspection caching must define:

- Positive cache TTL: how long an active token is kept.
- Negative cache TTL: how long an inactive or non-existent token is cached.
- Whether the cache key binds to the token, resource/audience, and required client context.
- Upon revocation, whether the AS has an invalidation/push mechanism or relies on waiting out the TTL.
- Tokens about to expire must not be cached active past their expiration.
- Responses with different audiences/scopes per resource must not be mistakenly shared.
- Caches must not store raw tokens in readable form; protect storage, memory dumps, and observability.

A long positive cache TTL improves performance but slows revocation. A short TTL improves freshness but increases load and coupling. Set the TTL according to the revocation SLA and AS capacity, not by intuition.

## 8. Failure modes and the fail-closed principle

| Incident | Local validation | Introspection |
| --- | --- | --- |
| AS token endpoint down | Does not affect verifying already-issued tokens if keys/cache remain valid | Introspection may still work if on a separate endpoint; token refresh/issuance is affected |
| JWKS endpoint down | Cached keys can continue to be used per policy; unknown new keys cannot be verified | Not necessarily affected if the introspection server verifies tokens itself |
| Introspection endpoint down | Not applicable for local path | Cannot verify new tokens; use cache only within approved limits |
| Key compromise | Requires emergency key removal/denylist or trust state change | AS can reject tokens via centralized state if detected |
| Revocation store down | Local JWT may not know revocation status | AS may be unable to safely conclude active |
| Network partition | Local path is usually more fault-tolerant | Resource server loses path to central authority |

Safety principle: if there is insufficient evidence to verify a credential, never treat the token as valid. For introspection timeouts/5xx, fail-closed is the default. Using previously verified cached results for a very brief stale window may be permitted only if approved by the risk owner, quantified in an SLA, and strictly bounded. Never use blanket fail-open.

With local validation, a temporarily down JWKS endpoint does not mean all JWTs must be rejected immediately if cached keys are still within the trust window. However, tokens with a new `kid` or unverifiable keys must be rejected. If a key compromise is announced, stale caches can be dangerous and require emergency invalidation.

## 9. Security and privacy considerations

### 9.1. Trust boundaries and audience

Local validation must check the exact issuer and audience. Do not accept any token signed by a shared issuer. One issuer might issue ID tokens, access tokens for multiple APIs, exchanged tokens, and tokens intended for different clients.

Introspection must also verify resource context. The AS needs to know which resource server is asking and whether the token is intended for that resource. The resource server should not rely solely on `active=true` if the audience, scope, or tenant does not match.

### 9.2. Protecting the introspection endpoint

- Only registered resource servers may call the endpoint.
- Use strong client authentication, mTLS, or an AS-supported mechanism.
- Protect transport with TLS and verify certificates.
- Enforce rate limits, timeouts, and payload size limits.
- Do not log raw tokens into logs, traces, or error reports.
- Do not return excessive claims or unnecessary personal data.
- Monitor for abnormal introspection behavior and credential compromise.

The introspection endpoint can become an enumeration target. An `active=false` response should not reveal why the token is inactive or whether the token ever existed if doing so creates risk.

### 9.3. Protecting local JWT validation

- Use a maintained JWT library; do not roll your own verifier.
- Allowlist algorithms and key types.
- Fetch JWKS from the configured issuer, not from an arbitrary URL inside the token.
- Check `iss`, `aud`, `exp`, `nbf`, and token profile.
- Do not put sensitive data in the JWT payload just because the payload is signed.
- Limit TTL and scope; do not issue broadly scoped tokens across multiple APIs.
- Protect cache keys and telemetry; do not log raw tokens.

## 10. Hybrid model: matching verification to risk level

Many systems do not need to pick a single method for every API. They can divide by risk level:

| Use case | Potential model | Rationale |
| --- | --- | --- |
| Low-sensitivity data read API, high request volume | Local JWT validation, short TTL | Low latency, low AS dependency |
| Financial APIs or high-risk operations | Introspection or supplementary policy check | Requires near-real-time state and permissions |
| APIs needing operation during AS outage | Local JWT with key cache and bounded TTL | Reduces runtime dependency |
| Opaque tokens for mobile/backend | Introspection | AS manages state centrally |
| Service-to-service token exchange | Local validation for target token plus policy/actor check when needed | Keeps latency low without skipping delegation checks |
| Fast-acting logout/revocation | Short-cached introspection or revocation event/check | Shrinks the window where old tokens are accepted |

Hybrid approaches must be explicitly designed. For example, an API normally uses local JWT validation, while a fund-transfer endpoint additionally calls a policy service to check account status and limits. Do not silently introspect certain requests without measuring latency, setting timeouts, and defining failure modes.

## 11. Architecture decision workflow

To select a method, gather requirements first:

1. **Revocation SLA:** After revocation, what is the maximum time the API may still accept the token?
2. **Latency budget:** How many milliseconds can each request add for verification?
3. **Availability target:** How long must the API continue operating when the AS/introspection is unreachable?
4. **Request volume:** Total QPS and number of resource servers/regions?
5. **Claim freshness:** How often do roles, consent, account state, and tenant membership change?
6. **Token format:** JWT or opaque; who issues and who manages lifecycle?
7. **Privacy:** Which claims is the resource server allowed to receive? Does data need to stay at the AS?
8. **Operations:** Does the operations team have the capability to manage JWKS rotation, caching, introspection capacity, and incidents?

Then score by priority and validate via load testing and failure injection. An example criteria comparison:

| Criterion | Local validation | Introspection |
| --- | --- | --- |
| Revocation within seconds | Requires supplementary denylist/event/policy check | Achievable with very short cache and sufficient AS capacity |
| Very tight latency budget | Often suitable | Needs measurement and may not fit |
| Must serve during AS outage | Advantageous if keys are cached | Harder without an approved cache |
| Constantly changing permissions | JWT claims can go stale | Easier to reflect fresh state |
| Avoid disseminating claims | JWT payload must be minimized or encrypted per use case | Opaque + introspection is often more suitable |

Do not choose by counting winning cells. Criteria weights must reflect business impact and the threat model. A 5-second revocation requirement may outweigh a few milliseconds of latency; a public read-only API may prioritize availability and throughput.

## 12. Example Architecture Decision Record (ADR)

Illustrative example for a high-traffic order-reading API:

```text
ADR-012: Access token verification at Orders API

Status: Accepted

Context:
- Orders API handles high read volume and requires low latency.
- Access tokens are issued by the internal issuer as JWTs.
- Tokens contain only minimal claims, with dedicated audience orders-api.
- Access tokens have a short TTL per policy.
- Revocation SLA for normal read flows is longer than the JWKS/key rotation propagation window.

Decision:
- Use local JWT validation with public keys fetched from the trusted issuer's JWKS.
- Enforce checks for signature, algorithm allowlist, iss, aud, exp, nbf, and token profile.
- Scope and tenant/resource permissions are checked at the API.
- Sensitive operations requiring fresh state will call a dedicated policy service.
- Do not log raw tokens.

Consequences:
- Reduces network round trips and introspection load.
- API continues verifying tokens when AS is temporarily down if key cache remains valid.
- Revocation is not immediate; TTL, denylist, and incident runbook must meet SLA.
- Requires operating JWKS refresh, key rotation, clock sync, and alerting.
- If the revocation SLA changes, this decision must be re-evaluated.
```

An ADR should state the owner, decision date, options considered, accepted risks, measurement approach, and review triggers. Do not copy this example into a production decision if your system's requirements differ.

## 13. Common mistakes

**Assuming JWT is always better than opaque tokens.** Local JWT validation helps latency, but can make revocation and claim freshness harder. Choose by SLA and threat model.

**Assuming introspection is always real-time.** Caching, replication lag, and in-flight requests still create a stale window. Measure actual revocation propagation.

**Checking only the JWT signature.** Issuer, audience, time claims, token profile, and scope are required; a signature does not grant permissions.

**Checking only `active=true` from introspection.** You must verify audience/resource, scope, tenant, and other authorization conditions.

**Using a long cache while still claiming immediate revocation.** Cache TTL must stay within the freshness budget and have an invalidation mechanism if needed.

**Failing open when the introspection endpoint errors.** Inability to verify a token does not mean it is valid. Use fail-closed or tightly bounded, approved stale caching.

**Using introspection for every request without capacity planning.** The central endpoint can become a bottleneck and single point of failure. Load test, rate limit, and scale appropriately.

**Using local validation without a key rotation runbook.** New keys are not picked up or compromised keys remain trusted too long. Test rotation and emergency removal.

**Using one shared audience across all APIs.** Tokens issued for one resource can be used at another. Restrict audience per resource.

## 14. Pre-finalization checklist

- [ ] Separated token format (JWT/opaque) from validation method (local/introspection).
- [ ] Defined revocation freshness SLA and measured propagation/caching.
- [ ] Defined latency budget, QPS, availability, and AS dependencies.
- [ ] Local validation includes algorithm allowlist, JWKS trust, key rotation, issuer, audience, expiry, and profile validation.
- [ ] Introspection endpoint has client authentication, TLS, rate limits, timeouts, and response contract.
- [ ] Scope, tenant, and resource authorization are checked after token verification.
- [ ] Cache TTL does not exceed freshness SLA; revocation invalidation tested if applicable.
- [ ] Failure modes are defined; no unbounded fail-open.
- [ ] Tokens/claims are not leaked via logs, traces, metrics, or cache dumps.
- [ ] Load tests, outage tests, key rotation tests, and revocation propagation tests are in place.
- [ ] ADR records rationale, trade-offs, owner, and review triggers.

## 15. Self-check questions

**1. Does local validation strictly require the token to be a JWT?**

Not strictly, though signed JWTs are the common case because resource servers can verify them with public keys. Opaque tokens require a state lookup or dedicated verification mechanism; the string cannot be decoded to extract claims.

**2. Is introspection only for opaque tokens?**

No. An AS can introspect JWTs as well to apply central revocation, session, or policy state. Opaque tokens are simply the common introspection use case.

**3. Why doesn't local JWT validation automatically revoke a token right when the AS revokes it?**

The resource server only sees the signature and claims inside the token; without querying central state or receiving revocation information, it does not know the token was marked revoked. Short TTLs, denylists, push events, or policy lookups can shrink this window.

**4. Is a 5-minute introspection cache compatible with a 10-second revocation SLA?**

No, if positive-response caching can keep a token active for the full 5 minutes without reliable invalidation. The TTL or invalidation mechanism must stay within the 10-second freshness budget.

**5. If the introspection endpoint times out, what should the API do?**

By default, reject the unverified request (fail-closed). Only use stale cached results within a brief window if approved by the risk owner, explicitly documented in policy, and backed by metrics/alerts.

**6. Why do we still need to check scope after introspection returns `active=true`?**

`active=true` indicates the token is considered active according to the AS; it does not by itself prove the token has the audience, scope, or permissions for the specific resource being accessed by the request.

## Standard reference documents

- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection protocol, resource server authentication, and response attributes.
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 9068 – JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 8414 – OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): authorization server metadata and endpoints.
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation endpoint and semantics.
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): safe practices when handling JWTs.
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
