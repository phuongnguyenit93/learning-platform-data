# Changing Issuer, Audience, or Token Type with Active Consumers

## 1. Why Is Changing the Token Contract a System-Wide Migration?

A JWT ecosystem typically spans multiple issuers, API gateways, resource servers, web/mobile apps, internal services, partner integrations, and background workers. Each component may issue, receive, cache, or verify tokens under a contract that has existed for years.

When changing the issuer, audience, or token type, updating configuration at the authorization server alone is insufficient. During a transition period, the system may simultaneously hold new tokens from the new issuer and unexpired old tokens, new and old resource identifiers, access tokens under the new profile and tokens under the legacy profile, upgraded consumers and consumers that cannot update immediately, plus JWKS/discovery/introspection caches across multiple versions.

An unplanned migration can cause widespread outages, accept the wrong token type, reject legitimate users, or expand trust for temporary compatibility and never tighten it again.

This article explains how to change **issuer**, **audience**, or **token type/profile** while consumers remain active. The goal is continuous service availability while preserving trust boundaries, revocation capability, and authorization controls. The content applies broadly to OAuth 2.0, OpenID Connect, JWT/JWS, and distributed systems, independent of Java or any framework.

## 2. Distinguishing Three Changes That Are Often Conflated

### 2.1. Changing the Issuer

The issuer (`iss`) identifies the entity that issued the token. Resource servers use `iss` to select trust configuration, verification keys, metadata, policies, and sometimes the subject namespace.

Issuer changes occur when migrating identity providers, consolidating authorization servers, changing domains or issuer identifiers, switching identity vendors, or splitting issuers by environment/tenant/security domain.

The issuer is an exact identifier in the token contract. Changing hostname, URL, or trailing slash produces a distinct issuer under exact comparison. Never normalize issuer strings speculatively.

### 2.2. Changing the Audience

The audience (`aud`) identifies the intended recipient of the token. For access tokens, audience typically represents an API/resource server or resource identifier.

Audience changes occur when renaming or canonicalizing resource URIs, splitting one API into multiple resource servers, moving an API to a new domain, replacing audience aliases with canonical resource identifiers, or separating privileges among services that previously shared an audience.

Audience defines the recipient boundary. If a resource server accepts an overly broad audience, tokens can be used where they were never intended.

### 2.3. Changing the Token Type or Profile

The token type/profile defines what the token represents and which validation rules apply. Common changes include:

- Migrating from a custom JWT access token to the RFC 9068 JWT access token profile.
- Adding or changing the JOSE header `typ`.
- Standardizing claims such as `client_id`, `scope`, `jti`, `iss`, `aud`.
- Distinguishing access tokens, ID Tokens, and refresh tokens.
- Migrating between JWTs and opaque access tokens.
- Replacing a custom `token_use` claim with a standard profile or vice versa.

A token with a valid signature is not automatically the right token type for an endpoint. Resource servers must verify both token profile and intended use.

### 2.4. Three Independent Changes That May Happen Together

| Attribute | Question | Primary check |
| --- | --- | --- |
| `iss` | Who issued the token? | Exact issuer trust, discovery, JWKS |
| `aud` | Which resource is the token for? | Audience match per resource |
| Token type/profile | Which credential kind is this token? | `typ`, required claims, endpoint context, validation rules |

Changing one attribute does not automatically alter the other two. A migration plan must document each dimension of change, affected consumers, and start/end dates.

## 3. Invariants Throughout the Migration

### 3.1. Never Weaken Verification to Preserve Compatibility

Never disable issuer validation, accept every audience or broad wildcards, accept any validly signed token, accept ID Tokens in place of access tokens, ignore token type/profile, fetch JWKS from arbitrary URLs in tokens, or preserve legacy trust indefinitely because some consumers have not upgraded.

Compatibility must specify an explicit list of permitted issuers, audiences, and profiles, a deadline, specific consumers, and retirement criteria.

### 3.2. Never Modify Claims Inside a Signed Token

Never rewrite `iss`, `aud`, `typ`, or claims inside a signed JWT and reuse the old signature. The signature covers header and payload; any modification invalidates the signature.

If a token with a different issuer, audience, or profile is needed, have a trusted issuer mint a new token, or use an explicitly designed token exchange/delegation mechanism.

### 3.3. Never Confuse Compatibility with Trust

A consumer may support two contract versions for a bounded period, but must validate each version under its own trust policy. Being able to parse a token does not mean being permitted to accept it.

### 3.4. Preserve Least Privilege

During migration, never add audiences solely to avoid errors on un-updated consumers, never grant broader scopes to legacy tokens, never share signing keys or client credentials across trust domains in ways that blur provenance, never lengthen token lifetimes just to buy migration time, and never let legacy consumers continue granting privileges removed by the new contract.

### 3.5. Always Have an End Date

Every compatibility window must specify a start date, planned end date, approved extension criteria, metrics proving consumer cutover, an accountable owner for remaining consumers, and actions upon expiration.

Without an end date, temporary compatibility tends to become permanent configuration.

## 4. Inventory Before Making Changes

### 4.1. Enumerate All Issuers and Consumers

Before altering the token contract, inventory:

- Current and target authorization servers/issuers.
- JWKS URIs and discovery metadata.
- API gateways, reverse proxies, and resource servers.
- Web apps, mobile apps, and desktop clients.
- External partners.
- Workers, schedulers, queue consumers, and batch jobs.
- Analytics, audit, or gateway policy engines that inspect claims.
- Caches, introspection services, and token exchange clients.

Do not inspect only active API callers. Consumers can hide in infrequently run jobs, offline devices, legacy apps, or partners sending periodic requests.

### 4.2. Build a Consumer Contract Matrix

| Consumer | Current issuer | Current audience | Token profile | Upgrade cadence | Owner |
| --- | --- | --- | --- | --- | --- |
| Web application | issuer-A | web-api | legacy access JWT | Fast deployment | Web team |
| Mobile app | issuer-A | mobile-api | legacy access JWT | Depends on app release | Mobile team |
| Order service | issuer-A | orders-api | legacy access JWT | Independent deploy | Order team |
| Partner gateway | issuer-A | partner-api | custom JWT | Requires partner coordination | Partner owner |
| Background worker | issuer-A | jobs-api | legacy access JWT | Scheduled deploy | Platform team |

This is an example. The real inventory must be verified against configuration, traffic, redacted logs, repositories, and owner sign-off. Never assume zero observed traffic means zero consumers.

### 4.3. Capture the Current Token Contract

Record exact issuer strings, exact audience values and data types (string vs. array), JOSE headers (`alg`/`kid`/`typ`/`cty`), required and custom claims, `sub`/`tenant`/`scope`/`role` rules, token lifetimes, refresh policy and revocation behavior, JWKS cache/refresh policy, HTTP/OAuth error rules, clock skew, and time synchronization requirements.

Never collect or store raw bearer tokens in inventory documents. Use generated test fixtures or redacted claims.

### 4.4. Identify Hidden Dependencies

Consumers may depend on details outside the formal contract:

- Comparing `iss` against hardcoded strings.
- Reading `aud` assuming it is always a string.
- Assuming `sub` is always an email address.
- Assuming `role` is a specific array or string format.
- Relying on a custom `token_use` claim.
- Accepting only one PEM label or one algorithm.
- Caching metadata/JWKS longer than expected.
- Using an ID Token as a bearer token because the issuer previously shared the same audience.

Migration testing must cover these real-world behaviors and then normalize the contract.

## 5. Designing the Target Token Contract

### 5.1. Define with Specifications and Test Vectors

Before issuing new tokens, create a contract with an explicit version or profile ID. Example:

~~~yaml
profile: access-token-v2
issuer: https://identity.example.net/
audience:
  - https://api.example.net/orders
typ: at+jwt
required_claims:
  - iss
  - sub
  - aud
  - exp
  - iat
  - jti
  - client_id
  - scope
algorithms:
  - ES256
~~~

This is an illustrative contract document, not a copy-paste config for every system. Claims and algorithms must align with RFCs/profiles, your threat model, and consumer capabilities.

### 5.2. Choose a Stable Issuer Identifier

The new issuer needs a pre-published exact identifier, HTTPS on an organization-controlled domain, consistent metadata/discovery, a JWKS URI with a clear trust chain, key rotation/incident response policies, and subject migration/account-linking rules.

Never change the issuer per deployment or use temporary hostnames. If a domain must change, treat it as a planned migration with explicit overlap and trust removal.

### 5.3. Choose Audience Along Resource Boundaries

The new audience should reflect the receiving resource. Prefer identifiers that are stable, unique, and meaningful under the contract.

Avoid generic audiences like `api`, `internal`, or `backend` when multiple resources have distinct permissions and trust boundaries. Never add a new audience to tokens merely to keep legacy consumers working; consider token exchange or issuing separate per-resource tokens.

### 5.4. Define Token Type/Profile

For JWT access tokens per RFC 9068, JOSE header `typ` uses `at+jwt`; resource servers must validate tokens per the access token profile and mandatory claims.

Distinguish:

- **Access token**: credential sent to a resource server to access a resource.
- **ID Token**: OpenID Connect assertion for the client describing the authentication event and subject; audience is typically the client ID.
- **Refresh token**: credential used at the token endpoint to request new access tokens; never sent to resource servers.
- **Logout/session token or custom assertion**: used only under a dedicated contract.

Never accept an ID Token as an access token merely because both are JWTs and both contain `sub`.

### 5.5. Claims and Subject Mapping

If the new issuer uses different subject identifiers, decide whether to preserve `sub` or mint new identifiers, which issuer namespace `sub` is unique within, whether an account-linking table is needed, whether consumers use `sub` as a database key, how historical audit data maps old/new subjects, and whether a new subject could collide with an existing account.

Never assume `sub` is identical across two issuers. Subject values are usually meaningful only within an issuer's namespace; the pair `(iss, sub)` is a far more reliable identifier in many systems.

## 6. Changing the Issuer While Consumers Are Active

### 6.1. Why Changing Issuer Is Not Just Changing a URL

Resource servers typically use `iss` to select verification config. Changing the issuer can simultaneously change discovery metadata/JWKS URI, signing keys/`kid`, `sub` namespace, token lifetime policy, claims/token profile, and revocation/introspection mechanisms.

Legacy consumers may hardcode the old issuer or permit only a single issuer in their allowlist.

### 6.2. Two Issuers During the Transition Window

A consumer can temporarily trust both the old and new issuers when both are configured explicitly:

~~~text
Trusted issuer set during migration:
  issuer-A:
    jwks = trusted JWKS A
    profile = access-token-v1
    audience = orders-api

  issuer-B:
    jwks = trusted JWKS B
    profile = access-token-v2
    audience = https://api.example.net/orders
~~~

Upon receiving a token, the verifier identifies the issuer by exact value, selects the corresponding trust configuration, verifies using that issuer's keys, and applies the matching profile.

Never try issuer A's keys when a token declares issuer B and verification fails. Never share a single JWKS cache keyed solely by `kid`.

### 6.3. Staged Issuer Migration

Recommended sequence:

1. **Prepare the new issuer**: finalize domain, metadata, JWKS, key management, monitoring, and policies.
2. **Publish trust config**: deploy the new issuer config to consumers without forcing all traffic to switch immediately.
3. **Test new tokens**: issue test fixtures and verify across all consumer types.
4. **Deploy dual-issuer consumers**: allow only the two specific issuers, their matching profiles/audiences, and an explicit end date.
5. **Canary new token issuance**: move a small group of clients or traffic to the new issuer.
6. **Observe**: monitor success rates, issuer mismatches, unknown `kid`, invalid audience, and authorization errors.
7. **Expand issuance**: gradually migrate clients and services to the new issuer.
8. **Drain old tokens**: stop minting new tokens from the old issuer; wait for old tokens to expire or revoke per policy.
9. **Remove legacy trust**: only after all consumers have migrated and no valid legacy tokens remain to be accepted.
10. **Verify decommission**: audit traffic, scheduled jobs, partners, and caches before shutting down the old issuer.

### 6.4. Never Silently Re-Sign Old Tokens with the New Issuer

The new issuer must not take claims from an old token and re-sign them without verifying origin, permissions, and subject mapping. When token conversion is needed, use token exchange or a policy-enforced migration service:

- Fully verify the source token.
- Validate source issuer/audience/profile.
- Verify the client is authorized to exchange.
- Resolve trusted subject mapping.
- Downscope permissions for the target resource.
- Issue the new token with target issuer/audience/profile.
- Audit the link between source and target tokens without logging raw tokens.

OAuth 2.0 Token Exchange per RFC 8693 is one option when the OAuth model and authorization server support it.

### 6.5. Subject Migration and Account Linking

If the new issuer mints different `sub` values, never link accounts by email address alone if emails can change, be recycled, or lack uniform verification.

Use an evidence-backed identity linking process: old identifier in old issuer namespace, new identifier in new issuer namespace, protected account-linking record, proof of control over both identities or an approved administrative workflow, audit trail of who/which flow created the link, and procedures for handling collisions, duplicates, and account recovery.

Never automatically merge two accounts just because `sub`, email, or display name matches.

## 7. Changing the Audience While Resource Servers Are Serving Traffic

### 7.1. Audience Must Be Validated Exactly

JWT `aud` may be a string or an array of strings. Verifiers must handle it per standard and policy:

- A string `aud` must match the configured resource identifier.
- For an array, the resource server must appear in the permitted audience set.
- Reject empty or missing audiences when required by profile.
- Never match by substring, prefix, or unapproved wildcards.
- Never treat a gateway's audience as the audience for every downstream service.

### 7.2. Audience Migration Can Broaden or Narrow Acceptance

Example:

~~~text
Old:
  aud = "api"

Target:
  aud = "https://api.example.net/orders"
~~~

If multiple services previously shared `api`, this migration is the opportunity to separate trust boundaries. Never preserve the shared audience indefinitely just because legacy consumers have not updated config.

### 7.3. Transition Options

**Option A — Consumer accepts bounded old/new audiences.** During transition, the resource server accepts exact old and new audiences under allowed issuers/profiles, with an end date and metrics split by audience.

**Option B — Issuer issues separate per-audience tokens.** Clients/services receive tokens scoped to specific resources. This reduces blast radius and fits when resources have distinct privileges.

**Option C — Token exchange.** An upstream component exchanges the source token for a token carrying the target audience. The authorization server validates client, subject, actor, and permissions before issuing.

**Option D — Time-bounded resource alias.** Use only when the alias has clear semantics and each resource verifies the alias belongs strictly to itself. Never create a shared alias allowing multiple APIs to accept the same token.

### 7.4. Caution with Multi-Audience Tokens

A token with `aud=[old-api,new-api]` can ease short-term compatibility, but every recipient in the list can accept that token.

Before using this approach, confirm both resources share the same trust boundary, scopes are appropriate for both, evaluate where a leaked token could be replayed, set an end date, and never use multi-audience tokens to mask an ongoing resource split.

If two APIs carry different privileges, issuing separate tokens is usually safer.

### 7.5. Never Edit `aud` Inside an Already-Issued Token

Never append an audience to an old token's payload or rewrite `aud` inside a gateway. If a token was issued for the old audience, the new resource must reject it unless a pre-designed migration contract issues a fresh suitable token.

## 8. Changing Token Type or Profile

### 8.1. Why Checking Only the Signature Is Insufficient

An ID Token can be signed by a trusted issuer with a valid signature. Yet it was issued for an OIDC client, not inherently for an API. If an API checks only signature and `sub`, an ID Token can be misused as an access token.

Resource servers must check issuer/audience, token type/profile, required claims, time/token status, scope/permissions, and sender constraints where applicable.

### 8.2. Standardizing the JWT Access Token Profile

RFC 9068 defines the JWT Profile for OAuth 2.0 Access Tokens. Under this profile, protected header `typ` uses `at+jwt`; claims such as `iss`, `sub`, `aud`, `exp`, `iat`, `jti`, `client_id`, and `scope`/authorization data follow profile rules.

When migrating from a custom JWT to RFC 9068:

1. Inventory custom claims currently used by consumers.
2. Map them to registered/standard claims only when semantics truly match.
3. Do not rename claims without aligning semantics and validation.
4. Update consumers to validate `typ` and the profile.
5. Keep an adapter for the legacy profile during the compatibility window.
6. Issue new tokens under the target profile.
7. Measure remaining legacy token usage.
8. Remove the legacy adapter once old tokens expire and consumers have migrated.

### 8.3. `typ` Does Not Replace Other Checks

`typ` is a profile signal in the JOSE header. Verifiers must still validate issuer, audience, signature, algorithm, required claims, and token context.

Never accept a token merely because `typ=at+jwt`. Never treat a self-asserted `typ` as standalone proof; it is meaningful only after verifying the entire token against trust configuration.

### 8.4. Distinguishing ID Token and Access Token

| Attribute | OIDC ID Token | OAuth Access Token |
| --- | --- | --- |
| Purpose | Client verifies authentication outcome | Resource server enforces API access control |
| Audience | Typically client ID | Target resource/API |
| Primary consumer | OIDC client | Resource server |
| Claims | Authentication context such as `auth_time`, `nonce` when applicable | Authorization context such as `scope`/permissions |
| Sent to API | Not by default | Yes |
| Validation | Per OpenID Connect Core | Per OAuth access-token profile |

Never turn an ID Token into an access token simply by adding `scope` or changing header `typ`.

### 8.5. Custom `token_use` or `token_type` Claims

A system may use a custom claim like `token_use=access` or `token_type=refresh`. When migrating, define exact values and semantics, accept the claim only within a validated issuer/profile, prevent custom claims from contradicting JOSE `typ`, reject tokens whose profile mismatches the endpoint, and set a sunset date for legacy claims.

Never reuse a standard-looking claim name with different semantics.

### 8.6. Migrating Between JWT and Opaque Access Tokens

Opaque tokens do not contain locally readable claims. Resource servers usually need introspection or a state lookup mechanism.

Migration requires supporting the parser/validator for the contract-defined token format, routing to the right validation path per endpoint/client/issuer policy, configuring the introspection endpoint and client authentication, setting cache TTL and unavailability behavior, protecting introspection responses and avoiding token logging, and planning revocation/timeouts/availability.

Never guess whether a token is JWT or opaque by trying one parser and falling back broadly. Use client/resource configuration or known token profiles. Reject tokens that do not match an allowed format.

## 9. Combining Multiple Changes Without Creating Ambiguity

### 9.1. Build a Source-Target Matrix

If changing issuer, audience, and profile at the same time, enumerate permitted combinations explicitly:

| Issuer | Audience | Profile | Status |
| --- | --- | --- | --- |
| `issuer-A` | `orders-api` | `legacy-v1` | Accepted only during drain window |
| `issuer-B` | `orders-api` | `legacy-v1` | Rejected unless a migration contract exists |
| `issuer-A` | `new-orders-uri` | `access-v2` | Rejected unless issued and tested |
| `issuer-B` | `new-orders-uri` | `access-v2` | Target contract |

Never create a wildcard acceptance matrix allowing issuer A or B, old or new audience, and any profile. Every valid combination must have a clear rationale and dedicated validation rules.

### 9.2. Prefer Separating Migration Dimensions

When feasible, change one dimension per stage:

1. Standardize consumer validation and inventory.
2. Migrate token profile while keeping issuer/audience fixed.
3. Migrate audience per resource.
4. Migrate issuer.
5. Retire legacy contracts.

Ordering may adjust based on dependencies, but avoid changing all three dimensions at once without an exhaustive test matrix. Separating dimensions simplifies root-cause analysis when failures occur.

### 9.3. When Simultaneous Changes Are Unavoidable

When deadlines or vendor switches force simultaneous changes, explicitly define each `(issuer, audience, profile)` tuple, configure each tuple as an independent trust profile, create test vectors for every allowed tuple, deploy consumers before issuers, canary and roll back per tuple, monitor traffic separately per tuple, and reject undefined combinations.

## 10. Phased Rollout

### 10.1. Phase 0 — Discovery and Baseline

Collect consumer inventory, traffic baselines, error rates, token lifetimes, cache ages, and owners. Define objectives, end date, rollback triggers, and security invariants.

### 10.2. Phase 1 — Prepare the New Issuer and Contract

The new issuer must be ready before consumers migrate: metadata/JWKS reachable, valid TLS/domain, securely managed signing keys, documented token profile and claims, defined resource audiences, operational revocation/incident response, and test vectors distributed to consumers.

### 10.3. Phase 2 — Consumers Support the New Contract

Deploy updated verifiers first. During compatibility, consumers accept only the listed old/new tuples. Validate using token fixtures and staging issuers.

Consumers need telemetry distinguishing old vs. new tokens without logging raw tokens.

### 10.4. Phase 3 — Canary Issuance

Shift a small group of clients, tenants, or traffic to the new tokens. Keep the canary small enough to roll back cleanly yet broad enough to exercise diverse consumers.

Monitor issuer mismatches, invalid audience, wrong token type/profile, signature/key lookup failures, introspection/JWKS dependency failures, post-authentication authorization denials, and refresh/token exchange rates.

### 10.5. Phase 4 — Expansion

Expand only when critical consumers verify new tokens cleanly, no security errors or unexpected 401/403 spikes appear, JWKS/discovery propagation is stable, mobile/partner rollouts show confirmed progress, and the rollback path has been tested.

Expand by consumer cohort rather than flipping everything at once when dependencies are uneven.

### 10.6. Phase 5 — Drain Legacy Tokens

Stop issuing new tokens under the old contract. Unexpired old tokens may still be accepted until `exp` if policy permits and they are not revoked.

Drain duration must account for maximum access token lifetime, clock skew, refresh token lifetime and ability to mint old tokens, client retries/backoff, queued jobs holding tokens, offline mobile/partner devices, and cache/propagation delays.

Refresh tokens require special care: if old refresh tokens can still mint access tokens under the old issuer/profile, legacy issuance has not stopped. Revoke/retire old refresh families or migrate refresh flows to the new issuer/profile per plan.

### 10.7. Phase 6 — Decommission

Remove old issuer/audience/profile trust only once no valid legacy tokens remain to be accepted, no active consumers rely on the legacy contract, no refresh session can mint legacy tokens, partners have confirmed cutover or old integrations are disabled, queued jobs have drained, metrics/audits show zero legacy activity over the defined observation window, and runbooks/configs have removed legacy trust.

Do not rely solely on 24 hours of zero traffic if token lifetimes or job schedules exceed 24 hours.

## 11. Safe Rollback

### 11.1. Consumer Rollback and Issuer Rollback Differ

If a new consumer fails, you can roll back the consumer version only if you ensure the old version will not receive new tokens. If the issuer has already started emitting new tokens, rolling back consumers alone can cause an outage.

The rollback plan must establish whether legacy issuance can resume, whether old keys remain secure and retained, whether old consumers still trust the old issuer, how long already-issued new tokens remain valid, whether new tokens/sessions must be revoked, and whether the new audience/profile should be disabled immediately or drained.

### 11.2. Never Roll Back by Widening Trust Indefinitely

When errors occur, never temporarily accept any issuer/audience or disable validation. Use pre-tested rollback tuples scoped to specific consumers/traffic with an end date.

### 11.3. Once the Old Issuer Is Decommissioned

If the old issuer has been shut down or its private keys destroyed, rollback may be impossible. Before decommissioning, explicitly decide the point of irreversibility and establish recovery procedures using the new issuer.

Never keep old private keys alive indefinitely just in case of rollback; balance recoverability against key compromise risk.

## 12. Long-Lived Consumers That Cannot Update Immediately

### 12.1. Mobile Applications

Mobile apps may lag due to users not updating, app store review/staged rollouts, unsupported older devices, or multi-day offline periods.

Establish a minimum supported version/deadline, authenticated remote config if rollout control is needed, avoid lengthening token lifetimes just for old apps, provide a clear upgrade/re-auth flow, reject legacy clients/profiles after the deadline per policy, and track client versions without embedding sensitive data in tokens.

### 12.2. Partner Integrations

Partners often have separate deployment and approval cycles. Provide the new contract and test vectors, JWKS/discovery endpoints, start date for accepting new tokens, end date for legacy tokens, error-handling guidance, incident contacts, and a sandbox.

Never allow partners to pick arbitrary issuers or audiences. Each partner/client needs an explicit trust profile and scoped permissions.

### 12.3. Background Workers and Queues

Workers may process old messages after an API switches issuers. Never store long-lived bearer tokens inside queued messages for replay by workers.

Workers should authenticate via workload identity, read minimal business context, obtain fresh credentials for the current audience/profile, use protected delegation assertions if subject propagation is required, re-evaluate authorization at execution time under current policy, and handle expired messages or legacy contract versions.

Dead-letter queues and retry topics must have retention and migration plans; never replay stale payloads while bypassing current authorization.

### 12.4. Consumers That Cannot Upgrade

If a consumer cannot support the new contract, options are a narrowly scoped gateway/adapter with a firm end date, token exchange at a trusted boundary, a separate API version with a decommission deadline, or disabling the integration and requiring upgrade.

An adapter must never escalate an old token into broader permissions. It must verify the source token, validate client/resource, mint a least-privilege new token, and audit the translation.

## 13. JWKS, Discovery, and Caching During Issuer Migration

### 13.1. Pre-Publish Metadata

Before issuing tokens from the new issuer, verify discovery metadata contains the exact issuer string, `jwks_uri` points to the right endpoint in the trust domain, TLS certificates and DNS are valid, JWKS includes the public key for the upcoming `kid`, caches/CDNs serve fresh data, and no private key material exists in JWKS.

### 13.2. Key Overlap Does Not Replace Issuer Overlap

Two issuers might share key material yet remain distinct trust identities. Conversely, one issuer may rotate multiple keys. Never infer issuer solely from `kid` or key thumbprint.

Issuer selection must come from trust configuration; key selection happens inside that issuer's namespace.

### 13.3. Stale Caches and Unknown `kid`

A consumer may receive a token from the new issuer before its JWKS cache contains the new key. Implement controlled refresh on unknown `kid` with single-flight coalescing, timeouts, rate limits, and fail-closed behavior. Never use a JWKS URI taken from an unverified token.

### 13.4. Metadata Caches Must Not Outlive Migration Policy

Discovery/JWKS cache TTLs affect cutover and decommission speed. Cap staleness, provide an invalidation path, and monitor cache age. In an emergency issuer/key compromise, `stale-if-error` must never continue trusting a revoked key.

## 14. Error-Handling Rules

### 14.1. Distinguishing Authentication Failures from Dependency Failures

| Situation | Verification outcome | Common representation |
| --- | --- | --- |
| Issuer not in trust allowlist | Untrusted token | `401 invalid_token` |
| Trusted issuer but invalid signature | Invalid token | `401 invalid_token` |
| Audience does not match resource | Token not intended for API | `401 invalid_token` |
| Wrong token type/profile | Wrong credential type | `401 invalid_token` |
| JWKS unreachable and no usable key | Cannot verify | `503` or dependency error per contract |
| Valid token missing required scope | Authenticated, insufficient privileges | `403 insufficient_scope` or policy error |
| Introspection endpoint failure | Cannot determine opaque token state | Fail closed, dependency unavailable |

Exact HTTP/OAuth codes must follow the API contract and relevant RFCs. Crucially, never turn a dependency failure into an allow decision.

### 14.2. Never Expose Internal Trust Details

Client responses should not disclose internal JWKS URIs, hostnames/network topology, sensitive key identifier details, stack traces, raw tokens, or sensitive claims.

Log server-side with error codes and redacted correlation IDs.

## 15. Verification Pseudocode During the Migration Window

### 15.1. Selecting Trust Profile by Exact Issuer

~~~text
function authenticateAccessToken(token, resource):
    header = parseProtectedHeaderWithLimits(token)
    untrustedClaims = parseClaimsWithoutTrust(token)

    issuer = untrustedClaims.iss
    profile = trustRegistry.findExactIssuer(issuer)

    if profile is absent:
        return INVALID_TOKEN

    if resource not in profile.allowedResources:
        return INVALID_TOKEN

    require header.alg in profile.allowedAlgorithms
    require header.typ matches profile.expectedTokenType

    keySet = jwksProvider.getForTrustedIssuer(profile)
    key = selectUniqueKey(keySet, header.kid, header.alg)

    if key is absent:
        keySet = jwksProvider.refreshOnce(profile)
        key = selectUniqueKey(keySet, header.kid, header.alg)

    if key is absent:
        return INVALID_TOKEN_OR_DEPENDENCY_FAILURE

    require verifyJwsSignature(token, key, header.alg)
    claims = parseVerifiedClaims(token)

    require claims.iss == profile.issuer
    require resource in claims.aud
    require claims.exp is valid
    require claims.nbf is valid when present
    require validateProfileClaims(claims, profile)
    require validateAuthorization(claims, resource)

    return AUTHENTICATED
~~~

This snippet is illustrative pseudocode. Reading `iss` before signature verification is strictly for lookup in a pre-configured registry; every trust decision waits until signature and claims are verified. Never use an unverified issuer to dynamically construct configuration or perform arbitrary network fetches.

### 15.2. Never Fall Back Across Token Types

~~~text
function validateEndpointCredential(token, endpoint):
    expected = endpoint.allowedTokenProfiles
    tokenProfile = identifyProfileFromTrustedConfiguration(token)

    if tokenProfile not in expected:
        return REJECT

    return validateUsingExactProfile(token, tokenProfile)
~~~

Never try an ID Token validator, access-token validator, and refresh-token validator sequentially and accept whichever succeeds. Each endpoint must know which credential type is permitted.

## 16. Issuer Migration Test Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| IS-01 | Legacy-issuer token while consumer is in migration window | Accept if legacy tuple is still permitted and token is valid |
| IS-02 | New-issuer token on updated consumer | Accept under new JWKS/profile |
| IS-03 | Unknown issuer not in registry | Reject |
| IS-04 | Issuer A token signed with issuer B key | Reject |
| IS-05 | `iss` differs by trailing slash or hostname | Reject if exact issuer does not match |
| IS-06 | New issuer lacks corresponding JWKS key | Fail closed; dependency/unknown-key path |
| IS-07 | Old and new subjects mapped improperly | Test catches account collision |
| IS-08 | Legacy issuer past migration window | Reject old token |
| IS-09 | Old refresh token keeps minting old tokens | Detect and block per retirement policy |
| IS-10 | Token exchange from old issuer to new issuer | Issue only if subject, client, resource, and scope are permitted |

## 17. Audience Migration Test Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| AU-01 | New audience matches resource | Accept if all other checks pass |
| AU-02 | Only old audience during compatibility window | Accept only if resource permits legacy tuple |
| AU-03 | Audience mismatch | Reject |
| AU-04 | Audience is array containing current resource | Accept per profile and policy |
| AU-05 | Audience array contains multiple resources across trust boundaries | Reject or refuse to issue per policy |
| AU-06 | Audience shares prefix with resource without exact match | Reject |
| AU-07 | Gateway-audience token sent directly to downstream | Reject if downstream is not in audience |
| AU-08 | Old token has `aud` modified without re-signing | Signature fails |
| AU-09 | New token has new audience but overly broad legacy scopes | Reject authorization |
| AU-10 | Past migration window with legacy audience still sent | Reject and alert on remaining consumer |

## 18. Token Type/Profile Migration Test Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| TP-01 | New access token profile with valid `typ` | Accept if claims and signature are valid |
| TP-02 | ID Token sent to resource server | Reject |
| TP-03 | Refresh token sent to API | Reject |
| TP-04 | Validly signed token with wrong `typ` | Reject |
| TP-05 | Token missing required claim of new profile | Reject |
| TP-06 | Legacy custom profile inside migration window | Accept only under explicit legacy configuration |
| TP-07 | Legacy profile after deadline | Reject |
| TP-08 | JWT access token migrated to opaque | Route through introspection path |
| TP-09 | Opaque token sent to JWT-only endpoint | Reject |
| TP-10 | Introspection unavailable | Fail closed, never treat token as active |
| TP-11 | Token with custom `token_use` conflicting with `typ` | Reject |
| TP-12 | ID Token with client ID `aud` where API expects resource URI | Reject |

## 19. Rollout, Rollback, and Active Consumer Test Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| RO-01 | New consumers deployed before new issuer | Continue serving old contract, ready for new contract |
| RO-02 | New issuer canary | Only selected cohort receives new tokens |
| RO-03 | Error rate exceeds threshold during canary | Rollout halts and triggers defined rollback |
| RO-04 | Consumer rollback after new tokens issued | Old consumers do not receive new tokens; issuer/traffic coordinated per rollback plan |
| RO-05 | Legacy mobile app still active | Enforces minimum version/deadline or bounded compatibility path |
| RO-06 | Partner has not migrated | Tracked by owner/deadline; no global trust expansion |
| RO-07 | Worker processes legacy message | Obtains current credentials and enforces current authorization |
| RO-08 | Old refresh token can still mint legacy tokens | Revoke/retire or migrate refresh family |
| RO-09 | Legacy traffic hits zero while old tokens remain unexpired | Do not decommission based on traffic alone |
| RO-10 | Compatibility window ends | Remove legacy trust and confirm old requests are rejected |

## 20. Observability and Completion Criteria

### 20.1. Metrics

Monitor request counts by normalized issuer/profile/audience, authentication success/failure rates per tuple, issuer mismatch/unknown issuer, invalid audience, wrong token type/profile, unknown `kid`/JWKS refresh/cache age, introspection success/failure/latency, refresh token grants per client/issuer, token exchange success/failure by target resource, post-authentication authorization denials, and traffic from legacy consumer/client versions.

Never use raw tokens, emails, subjects, or unbounded `kid` values as metric labels. That causes data leaks or cardinality explosions.

### 20.2. Logging and Audit

You may log normalized issuer, profile ID, audience/resource ID, verified client ID, validation outcome, error category, and correlation ID.

Never log raw bearer tokens, refresh tokens, private keys, full personal claims, or secrets. Logs require access control and retention policies.

### 20.3. Rollout Halt Criteria

Pause expansion if authentication failures cross thresholds, critical consumers fail to verify new tokens, tokens are accepted with wrong issuer/audience/type, JWKS/discovery/introspection becomes unstable, subject mapping causes collisions/cross-account access, legacy refresh tokens keep minting unexpected tokens, or rollback cannot execute per plan.

### 20.4. Decommission Criteria

Finish only when legacy-contract issuance has ceased, no refresh session can mint legacy tokens, active consumers have migrated or been disabled, partners/mobile/workers are accounted for, old tokens have expired or been revoked per policy, legacy tuples are rejected on every resource server, old configs/trust anchors/secrets are no longer used, and audits/runbooks reflect the final state.

## 21. Common Mistakes and Resolutions

| Mistake | Cause | Consequence | Resolution |
| --- | --- | --- | --- |
| Changing issuer only on auth server | Forgot consumers | APIs reject new tokens | Consumer-first rollout and trust registry |
| Accepting all issuers | Seeking quick compatibility | Untrusted issuers accepted | Exact allowlist and deadline |
| Sharing JWKS cache across issuers | Keying cache only by `kid` | Wrong key selected | Namespace by issuer |
| Rewriting `iss` in old tokens | Assuming claims are mutable | Signature becomes invalid | Issue fresh token or exchange |
| Adding generic audience | Avoiding consumer errors | Broadens recipients and blast radius | Per-resource audiences |
| Substring audience matching | Convenient comparison | Unintended resources accept token | Exact matching |
| Using ID Token to call API | Confusing JWT with access token | Broken token semantics | Validate exact token profile |
| Ignoring `typ` | Verifying signature only | Wrong token type accepted | Validate profile and endpoint context |
| Letting old refresh tokens live forever | Draining only access tokens | Legacy issuance continues | Retire/revoke refresh families |
| Ignoring mobile/partners | Looking only at internal deploys | Late outages on legacy clients | Inventory and deadlines |
| Rolling back via broad trust | Missing rollback design | Security downgrade | Roll back using tested tuples |
| Decommissioning on low traffic | Ignoring long-lived tokens/jobs | Legacy consumers break or trust removed early | Account for max lifetime, job cadence, and owners |
| Mapping subjects by email | Assuming email is immutable | Account collisions | Evidence-backed account linking |
| Changing all dimensions at once | Not isolating causes | Hard to debug and roll back | Staged migration or tuple matrix |

## 22. Migration Checklist

### 22.1. Inventory and Contract

- [ ] Enumerated issuers, consumers, resource servers, and partners.
- [ ] Recorded exact issuer strings, audiences, token types/profiles, and claims.
- [ ] Checked whether consumers hardcode claims or issuers.
- [ ] Determined maximum token/refresh lifetimes and cache TTLs.
- [ ] Assigned owners for every active consumer.
- [ ] Produced target contract and test vectors.

### 22.2. Trust and Validation

- [ ] New issuer registered explicitly in trust registry.
- [ ] JWKS/discovery endpoints configured over trusted channels.
- [ ] Key caches namespaced by issuer.
- [ ] Audience matched per resource.
- [ ] Token type/profile enforced.
- [ ] ID Tokens and refresh tokens disallowed as access tokens.
- [ ] No broad validation fallbacks.
- [ ] Subject mapping/account linking controlled.

### 22.3. Rollout

- [ ] Consumers deployed before issuing new tokens.
- [ ] Compatibility window has an end date.
- [ ] Canary has metrics and rollback triggers.
- [ ] Mobile, partners, workers, and queues accounted for.
- [ ] Old refresh tokens prevented from unexpectedly minting legacy tokens.
- [ ] Rollback tested in a representative environment.

### 22.4. Decommission

- [ ] Legacy issuance stopped.
- [ ] Old tokens expired or revoked.
- [ ] No active consumers rely on the old contract.
- [ ] Legacy tuples rejected.
- [ ] Old JWKS/discovery/trust config removed on schedule.
- [ ] Old secrets and keys retired per key lifecycle.
- [ ] Audits, dashboards, and runbooks updated.

## 23. Self-Check Questions

1. How do issuer, audience, and token type/profile differ?
2. Why can changing the issuer affect the subject namespace?
3. Why cannot `iss` or `aud` be modified inside a signed JWT?
4. Why does a resource server need a multi-issuer trust registry?
5. When is accepting old/new audiences permissible during a migration window?
6. Why can multi-audience tokens increase blast radius?
7. How do ID Tokens and access tokens differ in audience and primary consumer?
8. Which `typ` value does RFC 9068 use for JWT access tokens?
9. Why should you not try multiple validators and accept whichever succeeds?
10. How does token exchange help with issuer/audience migration?
11. Why must refresh tokens be accounted for during the drain phase?
12. How should slow-upgrading mobile apps and partners be handled?
13. What risks arise when rolling back consumers after the issuer has emitted new tokens?
14. What conditions must be met before decommissioning the old issuer?

## 24. Standards and References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), `iss`, `sub`, `aud`, `exp` claims and JWT structure.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), issuer/audience validation, token substitution, and JWT type separation.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068), access token profile and JOSE `typ=at+jwt`.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414), metadata and `jwks_uri`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707), resource/audience in token requests.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693), token exchange across subject, actor, and target resource.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), checking opaque access token state.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009), revoking access tokens and refresh tokens.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749), token endpoint, access tokens, and refresh tokens.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), bearer access token usage and authentication errors.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html), ID Tokens, audience/client, and validation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700), securing OAuth flows and token handling.
