# Limiting the Lifetime of Data Packaged in JWTs

## 1. Why Does Data in JWTs Need a Short Lifetime?

JWTs typically carry authentication details and partial authorization context across clients, API gateways, and resource servers. Because tokens can be verified locally without querying state on every request, JWTs are convenient for distributed systems. However, this self-contained nature creates a data problem: **every claim placed in a token becomes a data copy distributed to every party receiving that token**.

For example, an access token might contain an email, full name, tenant, role list, and profile info. Once issued, that data can persist in browsers or devices, request headers across proxies/gateways/services, caches, logs, traces, error trackers, message queues, background jobs, and backups.

When a user updates their email, leaves a tenant, loses permissions, or requests data deletion, copies already packaged into JWTs do not vanish on their own. The `exp` claim stops verifiers from accepting a token after a given timestamp, yet does not delete token contents from wherever they were stored.

Therefore, systems must simultaneously control **what data enters a JWT** and **how long a JWT may persist and be accepted**. The objective is to minimize copied personal data, shorten the window during which stale copies remain usable, and limit the impact of token compromise.

This article belongs to the **Data and Privacy** chapter of the **Security - JSON Web Token (JWT)** module. The content applies broadly to JWT, OAuth 2.0, and distributed systems, independent of programming language or framework.

## 2. Distinguishing Token Lifetime from Data Retention

### 2.1. Token Lifetime

Token lifetime is the duration during which a verifier accepts a token under time conditions, typically based on:

- `iat`: timestamp when the token was issued.
- `nbf`: timestamp when the token becomes valid.
- `exp`: timestamp when the token expires.
- Clock skew: clock drift tolerance allowed by policy.

In JWTs, NumericDate time values represent seconds since the Unix epoch. Verifiers must enforce consistent time policies and never extend validity when a token is rejected.

### 2.2. Data Retention

Data retention is how long a copy of data remains stored in a specific system or location. For instance:

- A browser still holds a cookie containing a JWT.
- A client still stores a token in secure storage.
- An API gateway keeps a request in cache.
- A logging platform retains headers or payloads.
- Backups retain snapshots containing tokens.

These durations are independent of `exp`. A token may expire after 5 minutes while a copy of it sits in logs for 90 days. Verifiers will reject the expired token, yet personal data inside its payload persists in logs until purged under the retention policy.

### 2.3. Four Concepts Not to Confuse

| Concept | Question to Answer | Typical Mechanism |
| --- | --- | --- |
| Validity | Is the token accepted right now? | `exp`, `nbf`, signature, issuer, audience, policy |
| Storage lifetime | Where is the token copy stored and for how long? | Cookie expiry, secure storage, cache TTL, log retention |
| Data freshness | Do claims still reflect current state? | Token TTL, introspection, version/epoch, policy lookup |
| Deletion | Have data copies been purged or handled as requested? | Data lifecycle, log deletion, backup expiry, revocation |

A system may have short token lifetimes alongside long data retention. Conversely, a client may delete a token from a device while the server continues accepting a stolen copy until `exp`. All four dimensions require explicit design.

## 3. JWTs Are Distributed Data Copies

### 3.1. Claims Are a Snapshot at Issuance Time

When an issuer mints a JWT, claims reflect data and decisions at issuance time. If a token contains:

~~~json
{
  "sub": "user-42",
  "email": "user@example.com",
  "tenant_id": "tenant-7",
  "roles": ["manager"],
  "exp": 1760000300
}
~~~

the email, tenant, and role inside the token form a snapshot. If the user later changes their email or has the role revoked, old tokens retain old values until purged from storage or past acceptance expiration.

### 3.2. More Claims Mean More Copies

A single token is often transmitted across many requests. If a token carries 2 KB of personal data and travels to 10 services across hundreds of requests, the same dataset gets replicated across numerous infrastructure layers.

This increases the number of locations needing protection, the likelihood of data surfacing in logs or telemetry, the cost of fulfilling access/correction/deletion requests, the blast radius if tokens or intermediaries are compromised, and the difficulty of propagating rapid updates.

Smaller token size is a secondary benefit; the primary goal is reducing replicated personal data and privileges.

### 3.3. A JWT Is Not a User Profile

JWTs should carry the minimal information needed for verifiers to confirm token validity and authorize requests. User profiles, addresses, phone numbers, payment details, or granular business data belong in systems dedicated to managing them.

If a downstream service needs a profile attribute, query an access-controlled data source using a verified subject identifier. Never embed full profiles in tokens merely to save one lookup.

## 4. Data Minimization Principles for JWTs

### 4.1. Include Only Strictly Necessary Claims

Before adding a claim, answer:

1. Which resource server needs this claim?
2. Is the claim used for verification, authorization, or display only?
3. Can the data be retrieved from an authoritative source when needed?
4. Does the claim change frequently?
5. If the token leaks, what risk does this claim pose?
6. Must the claim exist for the entire token lifetime or only for a single request?

If a claim only serves UI rendering, analytics, or display names, it generally does not belong in an access token.

### 4.2. Classify Claims by Purpose

| Group | Examples | Handling |
| --- | --- | --- |
| Subject identifier | `sub` | Use a stable identifier limiting direct identity inference |
| Token source and target | `iss`, `aud` | Needed for trust validation; keep accurate and minimal |
| Time and token ID | `iat`, `exp`, `nbf`, `jti` | Used for validity, replay, and auditing per policy |
| Access privileges | `scope`, needed permissions | Grant only privileges required for the resource and duration |
| Tenant context | tenant identifier | Include only if the resource needs it and it is verified |
| Personal profile | email, name, phone, address | Usually omitted from access tokens |
| Sensitive data | passwords, secrets, financial/special data | Never include in standard bearer JWTs |
| Display data | avatar URL, display name, locale | Fetch from profile API or suitable cache |
| Operational data | trace ID, debug flags | Pass via observability context; never use as privileges |

### 4.3. Standard Claims Do Not Mean Mandatory Inclusion

JWT defines registered claims such as `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, and `jti`. Having a standardized name does not mean every token must carry every claim or pack extra personal data inside.

Issuers and resource servers must agree on a token profile. Issue only claims mandated by profile and policy; never copy every property of a user object into the payload.

### 4.4. Avoid Large Structural Claims

Never embed full role lists or ACLs covering thousands of resources, large user group lists, complete profiles or historical records, order/product/transaction lists, or arbitrary database JSON dumps.

Instead, use compact functional scopes/permissions and enforce object-level authorization at the resource server. When policies are highly dynamic or permission sets are huge, consider introspection or an authorization service.

## 5. Personal and Sensitive Data That Should Not Reside in JWTs

### 5.1. Do Not Put Secrets or Credentials in Claims

Never put passwords or password hashes, API keys/client secrets/refresh secrets, private keys/seeds/recovery codes, other session cookies/bearer tokens, or database/cloud/internal system credentials into JWT payloads.

A signed JWT does not make the payload confidential. Standard JWS only protects integrity and origin; any party holding the token can Base64URL-decode the header and payload.

### 5.2. Limit Direct Identifying Data

Attributes such as email, phone number, full name, home address, birth date, or employee ID increase direct identifiability and data linkability. If a resource server only needs the subject, use an appropriate identifier instead of personal profile fields.

Never place personal data in tokens merely for convenient logging or display.

### 5.3. Especially Sensitive Data

Health data, biometrics, financial data, precise location, or other sensitive categories must be handled according to threat models and applicable legal obligations. Bearer JWTs traverse too many systems to serve as suitable containers for such data.

If a business workflow genuinely requires sensitive data, retrieve it from a specialized system over a separately authenticated and authorized flow returning only minimal required results.

### 5.4. Pseudonymization Is Not Anonymization

A `sub` like `usr_8f3...` reduces direct exposure of names or emails, yet if it can be linked back to an individual via other data, it may still constitute personal data.

Pseudonymous identifiers reduce direct exposure without rendering data anonymous. Control linkability, mapping-table access, and identifier retention.

## 6. Designing Subject Identifiers to Reduce Data Linkability

### 6.1. Avoid Using Email as Subject

Emails can change, are reused across many services, and easily correlate a person's activity. Using email as `sub` lets every token-receiving resource see the same direct identifier.

Prefer stable subject identifiers scoped to the issuer and fit for purpose. Never assume a subject must be a username or email.

### 6.2. Pairwise Subject Identifiers

In systems with multiple clients or resource domains, pairwise identifiers limit parties from linking the same person across separate services.

~~~text
Same person:
  subject for app-A = pairwise-id-A
  subject for app-B = pairwise-id-B
  subject for app-C = pairwise-id-C
~~~

The issuer maintains the internal mapping and supplies only the appropriate identifier per client/sector according to policy. Pairwise identifiers do not replace authorization; they solely reduce cross-service linkability.

### 6.3. Do Not Self-Hash Emails to Create Subjects

Hashing an email does not automatically produce a safe identifier because emails have low entropy and attackers can run dictionary lookups. When pseudonymous identifiers are needed, use random IDs or a designed keyed derivation mechanism with explicit key management and rotation.

Never place reversible or guessable information into a claim merely hashed and treat it as anonymous data.

### 6.4. Tenants and Subjects

In multi-tenant systems, a subject may hold different permissions per tenant. Include tenant context in a token only when needed by the resource server and verified at issuance time.

Never trust a client-asserted `sub` or `tenant_id`. The resource server must still verify that the target resource belongs to the tenant represented by the token.

## 7. Choosing Token Lifetimes Based on Data and Privilege Sensitivity

### 7.1. TTL Bounds Acceptance Time for a Snapshot

When tokens hold personal claims or mutable permissions, longer TTLs extend how long stale snapshots remain accepted. Short TTLs narrow the acceptance window for stale tokens, though they do not erase stored copies.

TTL should be based on claim sensitivity, impact of token theft, frequency of permission/state changes, availability of revocation or introspection, number of receiving resource servers, verification latency/fault-tolerance requirements, and actual business execution duration.

### 7.2. No Single TTL Fits Every Access Token

The following examples illustrate trade-offs, not prescribed standard values:

| Token Type / Context | TTL Direction | Rationale |
| --- | --- | --- |
| Access token for sensitive actions | Very short per business need | Narrow exposure window if compromised |
| General API access token | Short, balancing load and UX | Limit claim staleness |
| Internal service-to-service token | Short and bound to specific audience | Limit lateral movement |
| Async job token | Only long enough for execution step or freshly acquired | Avoid storing long-lived bearer tokens in queues |
| Refresh token | Longer-lived than access tokens, with rotation/revocation policy | Maintain sessions while controlling reuse |

Never extend TTLs merely to reduce refresh frequency. If long tokens are needed to keep the system running, re-examine caching, refresh flows, or authorization service availability.

### 7.3. Clock Skew Is Not a Token Extension Mechanism

A small clock skew allowance may be needed to accommodate clock differences between issuers and verifiers. Never use large leeway values to compensate for overly short lifetimes or unmanaged system clocks.

Clock skew is solely a time-validation tolerance; it does not alter when data was minted, make claims fresher, or purge tokens.

### 7.4. Token Lifetime Should Not Exceed Source Lifetime

If an access token is issued based on a session or time-limited delegation, policy should cap the new token to the remaining lifetime of the source credential and maximum session duration. Never allow downstream tokens to keep granting access after a delegation has expired by policy.

## 8. Access Tokens, Refresh Tokens, and Payload Volume

### 8.1. Access Tokens Carry Minimal Claims

Access tokens should carry only what resource servers need to verify and authorize access: issuer, subject identifier, audience, timestamps, token identifier, and required scope/permissions per profile.

Never pack a user's full profile into an access token simply because the token goes to every API.

### 8.2. Refresh Tokens Should Carry Even Less Data

A refresh token primarily represents authority to request new tokens. It does not need a user profile or full permissions. A high-entropy, random opaque refresh token with server-side state management generally minimizes personal data in credentials.

If using JWT refresh tokens, keep claims minimal: issuer, appropriate subject identifier, audience/client, lifetime, token ID, and necessary session/family reference. Rotation and reuse state still require policy enforcement.

### 8.3. Never Use Refresh Tokens as Access Tokens

Refresh tokens have their own purpose and audience. Resource servers must never accept refresh tokens as bearer access tokens merely because signatures verify. Separate token types, audiences, and validation policies to prevent confusion.

### 8.4. Token Exchange Can Reduce Data Replication

Instead of forwarding one claim-heavy user token across all services, token exchange can mint downstream tokens with an audience restricted to the receiving service, minimal scope for the operation, appropriate subject identifier, actor context needed for auditing, shorter lifetime, and no unneeded profile claims.

Token exchange does not delete the source token; it limits data and privileges inside the newly issued token.

## 9. Frequently Changing Claims and the Freshness Problem

### 9.1. Roles and Permissions in Tokens Can Go Stale

If a token contains `roles=["admin"]` and the user loses admin rights after issuance, the old token still carries that claim. A resource server verifies the signature successfully yet may act on outdated state.

For frequently changing or high-impact privileges, consider short TTLs, introspection or authorization lookups, session versions/authorization epochs, denylists or revocation events, and object-level permission checks at operation time.

### 9.2. Profile Data Should Not Be Used as Privileges

Claims like `department`, `email_verified`, `plan`, `country`, or `account_status` can be stale snapshots. Never treat them as access rights when policy requires up-to-date status.

For instance, `account_status=active` in a token does not prove the account remains active after issuance. For sensitive actions, check authoritative status or use version/revocation checks.

### 9.3. Versions or Epochs

An issuer can maintain a session version or authorization epoch. Tokens carry the version at issuance; resource servers compare against the current version from a trusted state source.

~~~text
Token:
  sub = user-42
  authz_epoch = 18

Current user/session state:
  authz_epoch = 19

Decision:
  token version is stale -> reject or re-evaluate
~~~

Version claims do not work automatically without storing current versions and enforcing comparison rules. If versions are cached, cache TTL also affects how long stale privileges stay accepted.

### 9.4. The `iat` Claim Does Not Prove Data Is Fresh

`iat` only indicates when the token was issued. It does not prove profile details or permissions have not changed since then. Define freshness rules per claim type and policy.

## 10. Revocation and Bounding Acceptance of Stale Data

### 10.1. Stateless JWTs Are Hard to Revoke Immediately

If resource servers only validate signatures and claims locally, an issued JWT typically remains valid until `exp` unless additional revocation state or policies exist.

Deleting a session at the identity provider does not automatically notify every resource server that a token was revoked. Clearly define the maximum window an outdated token can still be accepted.

### 10.2. Options

| Mechanism | How It Works | Trade-off |
| --- | --- | --- |
| Short-lived access token | Tokens expire quickly | Increases refresh frequency |
| Introspection | Resource queries authorization server for token status | Adds dependency and latency |
| Denylist by `jti` | Rejects revoked token IDs | Requires storing/propagating state and cleanup |
| Session/authz epoch | Compares token version with current version | Requires version lookup or caching |
| Revocation event | Publishes state changes to resource servers | Requires reliable event delivery and cache invalidation |

Multiple mechanisms can be combined. Select based on immediacy requirements, scale, and fault tolerance.

### 10.3. Denylists Also Have Retention

A denylist does not need to keep token IDs indefinitely once tokens expire and can no longer be accepted. Entry retention can match token expiration plus any required clock skew tolerance.

Store hashes or fingerprints of `jti` when appropriate, minimize accompanying data, and protect access. Never store raw JWTs in a denylist merely for lookup convenience.

### 10.4. Revocation Is Not Deletion

Revocation stops tokens from being accepted under policy. It does not erase tokens from browsers, logs, queues, backups, or receiving devices. Deletion requires dedicated workflows per storage location.

## 11. JWS, JWE, and Payload Privacy

### 11.1. JWS Signing Does Not Mean Encryption

JWS protects integrity and origin authenticity per verification algorithms/policies. Standard JWS payloads are Base64URL-encoded, not secretly encrypted. Any party holding the token can read its claims.

Never place secret data inside a JWS merely because the token is signed.

### 11.2. JWE Provides Confidentiality, Yet Does Not Remove Retention Risks

JWE encrypts content for recipients with matching keys. This restricts intermediaries lacking decryption keys from reading the payload.

However:

- Recipients can still decrypt and copy plaintext.
- Tokens can still be stored in logs or queues.
- Headers and metadata may still expose partial information depending on serialization/profile.
- Stolen tokens can still be used if an attacker can decrypt them or if exposed post-decryption.
- `exp` still does not delete ciphertext or plaintext copies.

JWE is a content confidentiality measure, not a data retention policy.

### 11.3. Encryption Does Not Replace Data Minimization

If a claim is unnecessary, encrypting it does not make collecting and distributing it necessary. Minimize data first, then apply appropriate signatures, encryption, and access controls to what remains.

### 11.4. Nested JWTs

A nested JWT can combine JWS and JWE—for example, signing content and then encrypting it. This can protect both integrity and confidentiality by design, yet adds complexity in key management, recipient handling, and error processing.

Nested JWTs are not a justification for embedding extra profile details or keeping tokens alive longer than needed.

## 12. Caches, Proxies, Gateways, and Intermediary Copies

### 12.1. Authorization Headers Can Traverse Many Layers

Access tokens in `Authorization: Bearer` headers may pass through clients, CDNs, reverse proxies, API gateways, service meshes, and multiple services. Every layer needs a credential-handling policy.

### 12.2. Do Not Arbitrarily Cache Responses Containing Tokens or Sensitive Data

For responses issuing tokens or authentication data, set appropriate cache headers—typically `Cache-Control: no-store` per contract and threat model. Prevent shared caches from storing token responses and serving them to other users.

Not every API response requires `no-store`; decide based on content and caching policy. Token endpoints, however, must strictly avoid credential caching.

### 12.3. Do Not Log Tokens

Disable or redact fields:

- `Authorization`.
- `Cookie` containing credentials.
- `Set-Cookie` containing tokens.
- Token endpoint request/response bodies.
- Query parameters containing credentials.

Redaction must apply at every layer: application loggers, gateways, reverse proxies, APMs, error trackers, and packet/debug tooling.

### 12.4. Claim Caching and Authorization Caching

If a service caches introspection results or user permissions, cache TTL creates a window where stale data continues to be used. Set TTLs according to sensitivity and tolerance for stale authorization.

Never cache personal data longer than needed merely to lower latency. Cache minimal identifiers or decisions with appropriate TTLs and invalidation.

## 13. Client and Device Storage

### 13.1. Browser Storage

Tokens in browsers may reside in cookies, memory, session storage, or local storage. Each option carries distinct security and lifecycle traits:

- HttpOnly cookies reduce direct JavaScript reading, yet are sent automatically and therefore require CSRF protection.
- Memory clears on reload/tab close, though same-origin malicious scripts can still use it during the session.
- Session storage is scoped to the browser tab/session and remains readable by same-origin JavaScript.
- Local storage persists longer and is readable by same-origin JavaScript; avoid using it for long-lived credentials without clear justification and threat modeling.

Choose storage based on architecture, XSS/CSRF threat models, and UX needs. Never treat client-side token deletion as a replacement for server-side revocation.

### 13.2. Mobile and Desktop

When apps must persist credentials across restarts, use platform-provided secure storage and limit retention duration. Never write tokens to config files, crash dumps, clipboards, notifications, analytics, or logs.

On logout, delete credentials from secure storage and call revocation endpoints if supported. Local deletion does not revoke previously exfiltrated token copies.

### 13.3. Device Backups and Synchronization

Some operating systems back up or sync application data. Determine whether credentials should be backed up, whether they may restore onto other devices, and deletion policies upon device revocation.

Never allow high-privilege tokens to sync through storage lacking equivalent protection.

## 14. Queues, Background Jobs, and Long-Lived Token Data

### 14.1. Do Not Put Long-Lived Bearer Tokens into Messages

Message queues can hold messages for hours or days, retry repeatedly, and archive dead-letter messages. If messages contain access tokens or refresh tokens, credentials can outlive expected token lifetimes and spread across systems.

Prefer messages carrying business references and minimal context:

~~~json
{
  "event_id": "evt-1001",
  "subject_ref": "subject-pairwise-42",
  "tenant_ref": "tenant-7",
  "resource_id": "order-900",
  "action": "reserve-inventory",
  "correlation_id": "trace-abc"
}
~~~

These fields still require origin authentication and policy checks; they are not credentials themselves.

### 14.2. Workers Obtain Authorization at Execution Time

When processing a message, a worker can authenticate with workload identity and obtain short-lived credentials for the exact audience and action. When user authority must be preserved, the authorization server must verify a delegation assertion or protected context per policy.

Never assume user permissions at job creation still hold at execution time. For sensitive operations, re-evaluate account, tenant, and permission state.

### 14.3. Dead-Letter Queues and Retry Storage

Dead-letter queues, retry topics, and failed-job stores are also data stores. Apply:

- Exclude raw JWTs or refresh tokens unless truly required.
- Encrypt queue data as required.
- Restrict retention and access permissions.
- Redact payloads in dashboards and logs.
- Maintain procedures to purge or handle expired messages.
- Never replay old messages while bypassing current authorization checks.

## 15. Data Deletion, Logout, and Privacy Requests

### 15.1. Deleting a Profile Does Not Automatically Delete Issued JWTs

When a user deletes an account or updates data:

- Tokens on devices may still hold old claims.
- Resource servers may keep accepting tokens until `exp`.
- Logs and telemetry may retain token or claim copies.
- Backups and queues may retain replicated data.

Therefore, deletion workflows must account for all systems that received copies and their respective retention policies.

### 15.2. Logout

Logout typically combines:

1. Clearing client-side cookies or credentials.
2. Revoking server-side refresh tokens/sessions.
3. Revoking or invalidating tokens via mechanisms supported by resource servers.
4. Clearing relevant caches/session state.
5. Avoiding logging tokens during the logout flow.

For stateless access JWTs, tokens may remain accepted until `exp` without revocation checks. A UI reporting logout success does not guarantee every token copy is invalidated.

### 15.3. Personal Data Deletion Requests

If a claim contains personal data and a user requests erasure, identify which tokens were issued and remain valid, whether related tokens/sessions can be revoked, whether logs contain claims or tokens, whether caches/queues/analytics/backups hold copies, what deletion or anonymization timelines apply under policy and law, and whether legal retention exemptions or audit requirements exist.

Never promise instant deletion of every copy if backup or log systems enforce different retention windows. Define and execute published lifecycles with auditable outcomes.

### 15.4. Bounded Retention and Purpose Limitation

For each dataset, define purpose, owner, storage location, duration, deletion conditions, and exceptions. When the purpose ends, data must be deleted, anonymized, or handled per policy.

Data minimization and storage limitation principles appear across many data-protection frameworks, though exact obligations depend on jurisdiction, data types, and organizational roles. Coordinate with privacy/legal teams when determining applicable requirements.

## 16. Design Strategies to Reduce Data Lifetime in JWTs

### 16.1. Small, Short-Lived Access Tokens

Issue access tokens containing only verification claims and necessary privileges, with short TTLs aligned to risk. Retrieve profile details from a profile service when needed.

### 16.2. Opaque References Instead of Large Data

Rather than embedding large permission lists or profiles, tokens can carry subject/reference IDs. Resource servers query authoritative authorization or data services for minimal decisions/data.

This pattern increases online dependencies, yet centralizes updates and deletion.

### 16.3. Per-Resource Token Exchange

Each service receives a token with its own audience and scope. Downstream tokens do not need to carry every claim from source tokens. Authorization servers issue only data required by the target resource.

### 16.4. Dynamic Claims Checked Outside Tokens

For frequently changing roles, account status, memberships, or permissions, use introspection, epochs/versions, or policy decision points. JWTs hold minimal identification; dynamic state is checked on demand.

### 16.5. Pseudonymous Subjects

Use identifiers that do not directly disclose email or name, scoped per client/resource where appropriate. Protect mapping tables and restrict cross-system linking.

### 16.6. Do Not Store Tokens in Telemetry

Redact credentials at gateways, services, APMs, and error trackers. Log securely processed token IDs/fingerprints when truly required for investigation, rather than raw tokens.

## 17. Retention-Aware JWT Issuance and Verification Workflow

### 17.1. Before Issuance

~~~text
function issueAccessToken(subject, resource, requestedScopes):
    policy = loadTokenPolicy(resource)
    require policy is valid

    permissions = evaluateCurrentPermissions(subject, resource)
    scopes = intersect(
        requestedScopes,
        permissions,
        policy.allowedScopes
    )

    claims = {
        iss: configuredIssuer,
        sub: minimalSubjectIdentifier(subject, resource),
        aud: resource,
        scope: scopes,
        iat: now,
        exp: now + policy.shortLifetime,
        jti: randomTokenIdentifier()
    }

    claims = removeUnnecessaryClaims(claims)
    assert noSecretsOrUnneededPersonalData(claims)

    token = signAccordingToApprovedProfile(claims)
    return token
~~~

The critical step is selecting claims before signing. Never mint tokens with full profiles expecting encryption or short lifetimes to fix over-exposure.

### 17.2. During Verification

~~~text
function authorize(token, resource, action):
    parsed = strictParse(token)
    require verifySignatureAndAllowedAlgorithm(parsed)
    require parsed.iss is trusted
    require resource in parsed.aud
    require now < parsed.exp
    require parsed.nbf is absent or now >= parsed.nbf

    require tokenProfileIsExpected(parsed)
    require requiredScope(parsed, action)

    if policy.requiresFreshAuthorization:
        require currentSessionOrAuthorizationState(parsed)

    require objectAndTenantPolicy(parsed.sub, resource, action)
    return ALLOW
~~~

Verifiers must validate signatures and claims before using data. If permissions or account status must be current at request time, check current state sources instead of trusting JWT snapshots.

### 17.3. Handling Changes to Claim Data

~~~text
onSensitiveAttributeChanged(subject):
    increment subject authorization/data version
    revoke affected refresh sessions when policy requires
    publish invalidation event
    clear relevant caches
    identify active tokens with stale claims
    rely on short exp or online state check to reject them
    apply log/cache/queue retention and deletion policy
~~~

Incrementing versions or revoking sessions is only part of the process. Resource servers must actually check versions/events or wait for tokens to expire within published limits.

## 18. Common Mistakes and Mitigations

| Mistake | Cause | Consequence | Mitigation |
| --- | --- | --- | --- |
| Putting full user profiles in JWTs | Wanting fewer API lookups | Personal data copied widely | Keep only subject and necessary claims |
| Using email as `sub` | Convenience for logs and lookups | Easy linking and identity exposure | Use appropriate subject identifiers |
| Thinking JWS encrypts payloads | Confusing signing with encryption | Any token holder reads claims | Use JWE only when confidentiality is genuinely needed, alongside minimization |
| Thinking JWE solves retention | Focusing only on ciphertext | Recipients still have plaintext and copies | Maintain separate lifecycle/retention policies |
| Long TTLs to cut refreshes | Prioritizing convenience | Stale claims and prolonged bearer exposure | Risk-based TTLs, optimize refresh flows |
| Treating `exp` as data deletion | Confusing validity with deletion | Tokens remain in logs/caches/backups | Manage storage retention separately |
| Unupdated roles in tokens | Stale snapshots | Revoked privileges remain usable | Short TTLs, epochs, or introspection |
| Logging Authorization headers | Default debugging | Leaks bearer tokens and claims | Redact across every layer |
| Queues holding refresh tokens | Letting workers reuse them | Credentials persist long and spread | Pass business references; workers acquire fresh tokens |
| Deleting client tokens only on logout | Ignoring server state | Stolen tokens remain usable | Revoke sessions/refresh tokens and bound access TTL |
| Treating email hashes as anonymous | Overlooking dictionary attacks | Emails can be recovered | Use random/pairwise IDs or keyed derivation |
| Unbounded denylists | Missing cleanup | Retains redundant token data | Retention aligned with `exp` and policy |
| Caching permissions too long | Optimizing latency | Stale privileges stay effective | Sensitivity-based TTLs/invalidation |
| Ignoring backups/telemetry | Focusing only on primary DB | Copies remain persistent | Inventory storage locations and retention |

## 19. Design and Operations Checklist

### 19.1. Claims and Data Minimization

- [ ] Every claim has a specific purpose and consumer.
- [ ] No passwords, secrets, private keys, or credentials are embedded.
- [ ] Personal profiles are omitted unless needed by the resource.
- [ ] Subject identifiers limit direct identity inference and cross-linking.
- [ ] Large ACLs or business lists are kept out of tokens.
- [ ] Dynamic claims have a freshness/revocation strategy.

### 19.2. Lifetime and Validity

- [ ] TTLs match data sensitivity, privileges, and threat model.
- [ ] Access tokens are short-lived as needed.
- [ ] Refresh tokens have rotation/revocation policies and minimal data.
- [ ] `exp`, `nbf`, and `iat` are validated with proper semantics.
- [ ] Clock skew is small, bounded, and monitored.
- [ ] Downstream tokens do not outlive delegation policies.

### 19.3. Storage and Propagation

- [ ] Never log raw JWTs, Authorization, Cookie, or Set-Cookie.
- [ ] Gateways, proxies, APMs, and error trackers apply redaction.
- [ ] Token endpoint responses are not stored by shared caches.
- [ ] Client storage matches XSS/CSRF threat models.
- [ ] Queues/jobs avoid storing long-lived bearer tokens unnecessarily.
- [ ] Claim/permission caches have appropriate TTLs and invalidation.
- [ ] Backups and archives have retention/deletion policies.

### 19.4. Revocation and Deletion

- [ ] Maximum acceptance window for stale tokens is explicitly defined.
- [ ] Revocation mechanisms match business requirements.
- [ ] Revocation is distinguished from deletion.
- [ ] Logout handles both client credentials and server sessions.
- [ ] Processes handle personal data updates and deletion requests.
- [ ] Logs, queues, caches, and backups are included in the data lifecycle.

## 20. Privacy and Retention Testing

### 20.1. Token Content Testing

- Decode test token payloads and verify no email, phone, address, or out-of-policy profile data exists.
- Verify no passwords, secrets, key material, or other credentials are present.
- Verify scopes and tenants contain only information required by the resource.
- Verify tokens do not contain ACLs or large business JSON structures.
- Verify subject identifiers do not leak direct identities beyond requirements.

### 20.2. Lifetime Testing

- Tokens are rejected after `exp` within configured clock skew.
- Tokens before `nbf` are rejected.
- Privilege or account status changes trigger freshness/revocation controls per policy.
- Caches stop serving claims after TTL expiry or mandatory invalidation.
- Exchanged tokens do not exceed permitted delegation lifetimes.

### 20.3. Leakage Testing

- Send requests through gateways and verify Authorization/Cookie headers do not appear in logs.
- Verify error trackers and APMs do not store raw tokens.
- Verify token endpoint responses carry appropriate cache directives.
- Verify queues, dead-letter queues, and retry stores do not hold unnecessary bearer tokens.
- Verify crash reports, debug dumps, and analytics contain no credentials.

### 20.4. Deletion and Revocation Testing

- Logout revokes refresh sessions per policy.
- Revoked tokens are rejected by revocation-aware resource servers.
- Valid stateless tokens have a clearly bounded maximum lifetime.
- Profile updates/deletions do not leave old tokens trusted indefinitely.
- Data deletion workflows identify associated logs, caches, queues, and backups.
- Denylist entries are purged once tokens can no longer be accepted.

## 21. Common Misconceptions

**"When a JWT expires, the data inside it is also deleted."** False. `exp` only limits token acceptance; copies may still persist on devices, logs, caches, or backups.

**"JWS is safe for personal data because the payload is signed."** False. Signatures do not encrypt payloads.

**"With JWE, any sensitive data can be put in the token."** False. Recipients still read and copy plaintext; data minimization remains necessary.

**"Shorter TTLs mean logs don't matter."** False. Token expiration does not delete logs containing tokens.

**"A recent `iat` means all claims are fresh."** False. `iat` is only issuance time; source data may have changed or synced improperly.

**"Hashed emails are anonymous data."** False. Emails can be brute-forced from small value spaces; hashing does not eliminate linkability.

**"Revoking a refresh token invalidates access JWTs immediately."** Not necessarily. Stateless resource servers may keep accepting access tokens until `exp`.

**"Putting full roles and ACLs in JWTs improves authorization."** Not necessarily. Large, dynamic, stale claims add risk; object-level authorization is still needed at resource servers.

**"Deleting tokens in the browser suffices for logout."** False. Stolen copies and server-side sessions still require handling.

## 22. Self-Check Questions

1. Distinguish token lifetime from data retention using the example of an expired token still sitting in logs.
2. Why are claims in a JWT considered a snapshot at issuance time?
3. What types of data should generally be kept out of access tokens?
4. Why does using email as `sub` increase data linkability?
5. What kind of risk do pairwise subject identifiers help mitigate?
6. Why is pseudonymization not synonymous with anonymization?
7. What factors should be weighed when choosing access-token TTL?
8. Why does `iat` not prove claims are still fresh?
9. How are stateless JWTs revoked and what are the limitations?
10. What does JWE protect, and what retention issues does it not solve?
11. Why should Authorization headers not be logged?
12. What retention risks do message queues and dead-letter queues introduce?
13. Which copies or states must logout handle?
14. How can you test that tokens contain only necessary claims?

## 23. Standards and References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), registered claims, NumericDate, and JWT structure.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS signatures and structure; JWS does not itself encrypt payloads.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516), JWT/JWE content encryption.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), secure practices for issuing and verifying JWTs.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068), access token profiles and related claims.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009), token revocation and implementation-dependent limits.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), querying token status at authorization servers.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html), broadly applicable bearer token and API protection.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), excluding or protecting sensitive data in logs.
- [GDPR — Regulation (EU) 2016/679, Article 5](https://eur-lex.europa.eu/eli/reg/2016/679/oj), data minimisation and storage limitation principles where GDPR applies.
