# Handling Key Rotation, Disconnection, or Provider Retirement

An identity brokering configuration can run smoothly for months and then fail when the IdP rotates signing keys, a certificate expires, network connectivity drops, or a provider is retired. To users, all of these look identical: **unable to log in**. Yet safe remediation differs vastly across each case.

Key rotation requires a controlled transition period. Connectivity loss requires isolating the exact dependency without overloading systems. Retiring an IdP requires ensuring users have alternative access paths without losing links to existing account data and permissions.

This lesson belongs to the **Identity brokering** chapter of `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`. The content focuses on trust relationships, protocols, sessions, and high-availability Keycloak operations, independent of Java, Spring, or application technologies.

## 1. Identify the Exact Component Changing

"Certificate change" is too vague. Before acting, distinguish:

| Component | Purpose | Party Needing Update or Verification |
|---|---|---|
| Upstream token/assertion signing key | Proves origin and integrity of auth results | Keycloak needs matching public key to verify |
| Upstream endpoint TLS certificate | Protects HTTPS transport | Keycloak's outbound networking must trust cert chain and hostname |
| Broker client secret at OIDC IdP | Authenticates Keycloak at token endpoint per chosen method | Keycloak and app registration upstream |
| Keycloak key signing upstream requests | Authenticates requests or client assertions | Upstream must trust the broker's exact key |
| Decryption key at receiving side | Reads encrypted tokens/assertions | Receiver must retain needed private key during transition |
| Keycloak realm key signing app results | Trust relationship between apps and Keycloak | Clients/APIs validating Keycloak-issued results |

Rotating a realm key does not fix Keycloak failing to verify an external IdP's signatures. Rotating an OIDC secret is not the same operation as rotating a provider's asymmetric token-signing key.

Making this distinction identifies the right owner, configuration source, and test criteria.

## 2. Maintain a Dependency Profile per Provider

Each provider should have a minimal operational profile:

- Active realm and alias.
- Trusted Issuer or Entity ID.
- Relevant login, token, UserInfo, key, metadata, and logout endpoints.
- Key retrieval method: JWKS, SAML metadata, or statically configured keys/certificates.
- Accepted algorithms and verification policies.
- Client authentication mechanism and secret/key references.
- Certificate expiration dates, rotation schedule, and upstream contacts.
- Caching, timeout, and outbound connectivity behavior per deployed version.
- Dependent clients, organizations, tenants, and flows.
- User groups whose sole login path is this provider.
- Features using upstream tokens to call external APIs, if any.

Never store private keys or secrets in widely shared profiles. Profiles need reference names, owners, and config versions—not credential copies.

In multi-node setups, know which nodes reach which endpoints. One check from an admin workstation does not prove every Keycloak node shares identical DNS, trust stores, firewalls, and secret sources.

## 3. Planned OIDC Signing Key Rotation

### 3.1. JWKS Enables Publishing Multiple Keys

For asymmetric signature verification, upstream can publish a key set at `jwks_uri`. Tokens use `kid` to indicate the signing key. Rollover typically publishes the new key alongside the old key, starts signing with the new key, and keeps the old public key long enough for the transition window. [OpenID Connect Core: Rotation of Asymmetric Signing Keys](https://openid.net/specs/openid-connect-core-1_0.html#RotateSigKeys).

Lifecycle example:

```mermaid
flowchart LR
    A[Only key K1 in use] --> B[Publish K1 and K2]
    B --> C[Start signing with K2]
    C --> D[Retain K1 to verify valid legacy artifacts]
    D --> E[Remove K1 once transition conditions end]
```

This applies to normal rotation. If a private key was compromised, do not keep an acceptance window for the old key as in routine maintenance.

### 3.2. Coordination Steps

1. **Confirm change source.** Obtain schedules and details via authenticated administrative channels, never from a failed token or user-supplied URL.
2. **Verify current config.** Issuer, JWKS URL, algorithms, and verification checks must match the provider.
3. **Publish new key before switching signing.** Gives verifiers time to observe the new key set.
4. **Test tokens signed by new key in a representative environment.** Validate issuer, audience, timestamps, and algorithm—not just finding `kid`.
5. **Verify across all nodes.** Include nodes with warm caches and freshly started nodes with cold caches.
6. **Monitor after upstream switches signing.** Distinguish missing keys, bad signatures, and unreachable key endpoints.
7. **End the transition window.** Remove the old key once related artifacts no longer need acceptance per policy.

Retention duration for the old key must reflect artifact lifetimes actually accepted by verifiers, clock skew, config propagation, and caches. Avoid picking an arbitrary number like "keep one extra hour" for every provider.

### 3.3. Key Behavior in Keycloak

OIDC providers can use **Use JWKS URL** to fetch keys from a configured endpoint, or statically configured public keys. With static config, upstream key changes require corresponding updates in Keycloak. [OIDC Identity Provider Configuration](https://www.keycloak.org/docs/latest/server_admin/#_identity_broker_oidc).

If a design requires accepting multiple keys simultaneously and the active static mechanism cannot represent that window, alter the integration plan or key retrieval mechanism to a supported one. Never assume a single key input accepts arbitrary key-set formats.

`kid` only assists key selection; it is not trust evidence. Never pull keys from an arbitrary URL inside a token header to accept that token. Endpoints and issuers must derive from configured trust relationships.

Give new keys distinct key IDs per upstream capabilities. Swapping key material while reusing the exact same identifier interacts poorly with caches and complicates diagnostics.

## 4. Key Caching and Impact in a Keycloak Cluster

A node holding cached keys may behave differently from a newly started node. If JWKS experiences a brief outage, nodes holding matching keys can continue validating legitimate artifacts per active mechanics, while nodes needing the new key may fail.

Keycloak provides public-key storage configuration governing cache duration and minimum intervals between reloads. Reload throttling prevents requests carrying nonexistent `kid` values from turning into a request storm against the key endpoint. [All provider configuration: public-key-storage](https://www.keycloak.org/server/all-provider-config).

Verify:

| Scenario | What to Observe |
|---|---|
| Token uses cached key | Accurate verification without false assumptions about live endpoint reachability |
| Token uses new key | Key fetched via supported mechanism and signature verified |
| Burst of requests with unknown `kid` | Does not trigger uncontrolled reload traffic |
| JWKS fails with cold cache | Controlled failure without skipping verification |
| Nodes have differing cache states | Behavior converges as planned; failing nodes identifiable |
| Upstream returns wrong or empty key set | Never accepts tokens via arbitrary keys |

Do not treat tweaking a cache timeout as a universal fix. Setting reload intervals too low spikes load; setting them too high slows adoption of changes. Tune per provider traits and operational needs.

During incidents, do not restart the entire cluster as a first reflex just to "flush caches." That can force every node simultaneously to fetch keys from a struggling endpoint. Use supported administrative mechanisms and verify their effect in your deployed version.

## 5. SAML Certificate Rotation

### 5.1. Check the Exact Key Type

In SAML, know whether you are rotating the IdP's signing key, the broker's AuthnRequest signing key, or the assertion decryption key. They have different trust directions.

For instance, when the IdP rotates signing keys, Keycloak needs the updated verification certificate set. When Keycloak rotates decryption keys, the IdP must learn the new public key to encrypt for the right recipient; Keycloak may still need the old private key to decrypt in-flight artifacts during transition.

Never copy public signing key retention steps verbatim onto private decryption keys. Purpose and cutover completion criteria must be designed separately.

### 5.2. Dynamic Metadata and Static Configuration

In versions supporting those settings, SAML providers can fetch certificates from a metadata descriptor URL or use a **Validating X509 Certificates** list when not using dynamic sources. Refresh and caching capabilities depend on configuration, bindings, and version; check documentation for your running version. [Keycloak SAML Identity Provider Configuration](https://www.keycloak.org/docs/latest/server_admin/#_saml_v2_0_identity_providers).

Steps for normal signing key rollover:

1. Obtain new metadata or certificate via a trusted source.
2. Verify Entity ID, endpoints, and keys with the IdP owner.
3. Configure or publish the new key per supported mechanisms with an adequate overlap window.
4. Test responses/assertions signed with the new key.
5. Test every binding and flow the product actually uses.
6. Compare outcomes across cluster nodes and differing cache states.
7. Remove the old certificate once transition conditions end.

Do not blindly re-import entire metadata just to update a certificate if that action might simultaneously alter endpoints or entity IDs unintentionally. Diff changes before applying.

A new TLS certificate on the SSO webpage is not automatically a new assertion signing certificate. Nor should a signing certificate in metadata be assumed trusted as an HTTPS certificate through the same CA chain. SAML trust must be established per both parties' design.

## 6. Isolating Disconnections per Communication Point

An IdP has multiple endpoints and network paths. "The IdP opens in my browser" does not prove Keycloak can reach the token endpoint or key endpoint.

| Failure Point | Common Symptoms | Direction to Check |
|---|---|---|
| Authorization endpoint | Cannot redirect to external login page | Browser, public DNS, URL, upstream policy |
| Callback to Keycloak | User authenticates but fails returning | Redirect URI/ACS, public hostname, proxy, HTTPS |
| Token endpoint | Receives code yet OIDC broker fails | Outbound node connectivity, client auth, timeouts, quotas |
| JWKS or metadata | Key/verification failures post-rotation | Trusted endpoint, DNS, TLS, payload, and cache |
| UserInfo or profile API | Login missing data or fails fetching profile | Scopes, upstream token, quotas, and endpoint |
| Logout endpoint | Logout does not synchronize as intended | Protocol support, endpoints, per-layer sessions |
| Secret store | Only some nodes fail client auth | Access rights, secret versions, rotation timing |

Test connectivity using proper operational tools from the right network and node, without placing tokens or secrets into commands saved in shell history. HTTP returning bytes also does not prove full authentication protocol validity.

### 6.1. Bounded Timeouts and Retries

Timeouts prevent slow providers from holding resources indefinitely. However, retries are not always safe: an authorization code or single-use transaction may already have been consumed before a response dropped.

Define retry eligibility per request type, total time budgets, and behavior under uncertain outcomes. Never let browsers and backends retry infinitely together, amplifying a small glitch into massive traffic spikes.

If architecture adds circuit breakers or load shedding, document where they live and how they recover. Never assume all Keycloak providers include identical built-in mechanisms.

### 6.2. Fallback Methods Must Not Lower Policy

An account linked only to IdP A does not automatically have permission to log in via IdP B. Adding button B on an error page does not create account-linking proof either.

Fallback paths must be prepared beforehand: another already-verified login method, tightly controlled emergency admin accounts, or recovery flows carrying adequate assurance. Never issue mass temporary passwords or email-based auto-linking to ride out an upstream outage.

## 7. Impact Scope on Existing Sessions and Tokens

When upstream disconnects, distinguish:

- New logins requiring upstream.
- Existing Keycloak sessions.
- Application-local sessions.
- Already-issued Keycloak access tokens.
- Needs to refresh or call APIs with upstream tokens.

A Keycloak-signed access token may remain verifiable by APIs per its lifetime and policy while upstream is down. Conversely, a feature needing to call an upstream API can fail immediately. Session or token refresh behavior must be checked against actual config; do not assume every flow calls the IdP on every step.

This yields two consequences:

1. During routine availability outages, avoid forcefully logging everyone out solely because an endpoint blips if design does not require it.
2. During trust-loss incidents, merely halting new logins may not block active sessions created from a compromised source.

Operational runbooks need distinct decisions for availability incidents versus trust incidents and across resource tiers. Keeping valid sessions alive during upstream blips is a policy choice, not bypassing token verification.

## 8. When Signing Key Compromise Is Suspected

This is a security incident response, distinct from scheduled maintenance. If an upstream signing key is compromised, artifacts signed by it are no longer trustworthy, even if cryptographically valid.

A response workflow should consider:

1. Verify facts via trusted administrative channels and determine the exposure window.
2. Temporarily block authentication paths no longer meeting trust conditions if needed.
3. Update key sources or config to reject the compromised key per response plan.
4. Check caches across the whole cluster; removing a key from an endpoint does not guarantee all verifiers dropped cached copies.
5. Audit sessions, newly created users, broker links, credentials, and permissions created or altered during the window.
6. Revoke or restrict sessions/tokens per supported mechanisms and application policies.
7. Restore service with newly verified keys and config, and monitor closely.

Never roll back to a compromised key just to reduce login errors. Rollback only makes sense when the prior configuration still meets current trust requirements.

Remember Keycloak may have minted its own tokens after accepting an upstream result. Untrusting the upstream key does not retroactively fix already-issued Keycloak tokens. Independent token-verifying APIs must be factored into access-termination plans.

If only a client secret was exposed, analyze impact based on capabilities granted by that secret. Neither equate it automatically to compromising the IdP's global token-signing private key, nor ignore tokens or permissions obtainable via that secret.

## 9. Planned Provider Retirement

### 9.1. Inventory Before Disabling

Before the retirement date, identify:

- Accounts currently linked to the provider.
- Accounts whose sole login path is that provider.
- Tenants, organizations, and clients treating the provider as mandatory.
- Default redirectors, `kc_idp_hint`, login pages, and docs referencing the alias.
- Applications or jobs using stored upstream tokens.
- Retention needs for audit logs, profiles, and account history.

Do not delete users solely because a provider retires. Users still own business data, permissions, and other authentication methods requiring retention per policy.

### 9.2. Migrating Links While the Old Provider Still Works

The best time to migrate is while users can still prove account control via the old path. Journeys can include:

1. Authenticate the existing account via an accepted mechanism.
2. Have the user authenticate at the new provider.
3. Check for collisions and write the new link per policy.
4. Preserve the internal user ID when continuing the same account is intended.
5. Verify permissions and tenant context after logging in via the new path.
6. Confirm a valid recovery path exists before removing the old path.

Never swap the issuer on an existing provider and assume the new provider's subjects match the old subjects. Identical subject strings across two issuers can belong to two different people. Changing aliases or app registrations can also affect callbacks and links.

An identity migration plan needs authoritative matching keys or proof of control over both sides. Merging by email solely to shrink user counts opens account takeover paths.

### 9.3. Reversible Disablement Before Deletion

On the cutover date, prefer a controlled disablement phase before deleting configuration if policy permits. Simultaneously update all pointers directing users to the old provider.

Distinguish three actions:

| Action | Goal | What Must Not Be Assumed |
|---|---|---|
| Hide login button | UI adjustment | Provider is unreachable via other paths |
| Disable provider | Stops use per realm config | All already-issued sessions/tokens invalidate immediately |
| Delete configuration | Removes integration from config | Data and links fully restore simply by recreating the same name |

Before deletion, check behavior and recovery options for your exact deployed version. Never rely on assuming recreating a provider with the same alias restores all previous state.

### 9.4. Complete Decommissioning Externally

Once users and apps migrate, clean up old app/SP registrations, secrets, private keys, API grants, and upstream tokens per both parties' policies. If data must be retained, restrict access scope and document retention purpose.

Retiring integration inside Keycloak while leaving old app registrations and secrets active upstream leaves an unmanaged access relationship behind.

## 10. Sudden Provider Loss

When authentication at the old provider is no longer possible, migrating accounts is harder because one proof-of-control source is gone. Classify users into groups:

| Account Group | Handling to Evaluate |
|---|---|
| Has other accepted credentials or IdPs | Log in via remaining path, verify policies and link new provider |
| Has authoritative enterprise provisioning source | Controlled migration workflow, identifier matching, and approvals |
| Only had lost provider, retains valid recovery evidence | Route through risk-appropriate recovery process |
| Lacks sufficiently trustworthy evidence | Supplementary verification support; never link solely on self-asserted email |
| Privileged accounts | Stricter emergency procedures plus audit of rights, sessions, and changes |

The goal is preserving access for the legitimate owner—not getting every account logged in by any means. Support workflows must prevent attackers from exploiting an outage to attach a new identity to someone else's account.

## 11. Testing Changes and Incident Drills

| Test Case | Outcome to Verify |
|---|---|
| Publish new key before signing | Nodes fetch and use the right key via supported mechanisms |
| Sign with new key while old key remains published | Logins succeed across the entire cluster |
| Remove old key after transition window | Artifacts signed by retired key are no longer accepted per policy |
| Nonexistent `kid` | Rejected without causing infinite reload storms |
| JWKS outage with warm and cold caches | Differentiated behavior; never skips verification |
| New SAML cert across active bindings | Validated properly without relying solely on a single POST case |
| TLS wrong hostname or untrusted chain | Connection rejected with diagnostic trace |
| Slow or unresponsive token endpoint | Timeouts and retries do not trigger overload loops |
| One node cannot read new secret | Discrepancy caught instead of blaming random provider flakiness |
| Provider disabled | No unintended new routing; old sessions handled per policy |
| Switch to new issuer with colliding subject strings | Accounts never mis-bound by bare subject or email alone |
| Accounts with only old IdP | Pre-retirement plan or clear recovery process exists |
| Compromised key | Emergency playbook differs from routine rollover and covers issued sessions |
| Config rollback | Executed only if trust conditions remain satisfied without losing links |

Record version, configuration, fault injection point, cache state, handling node, and final evidence for each test. Never place tokens, assertions, secrets, or private keys into shared reports.

## 12. Operational Observability and Completion Criteria

Track failures per stage and provider instead of one generic "login failed" counter. Useful categories include: unreachable, TLS, client authentication, key fetch failure, signature, issuer/audience, timeout, and account linking.

Where possible, correlate events with transaction IDs and timestamps. Never use unbounded identifiers or untrusted `kid` values as high-cardinality metric labels.

A rotation or provider migration should conclude only when:

- Representative journeys succeed across all required nodes.
- Active configurations and accepted keys match the plan.
- Users previously reliant solely on the old login path are handled per policy.
- Default providers, hints, organizations, and docs reflect the new state.
- Old secrets, API permissions, and trust relationships are revoked on schedule.
- Sufficient audit trails exist to explain the change and respond to follow-on issues.

The exercise is to author two separate runbooks: one for scheduled OIDC signing key rotation and one for retiring an IdP in 30 days. For each runbook, document owners, start prerequisites, checkpoints, session/account plans, rollback criteria, and completion evidence. Then add a scenario where the old provider loses connectivity before cutover to inspect which assumptions must change.
