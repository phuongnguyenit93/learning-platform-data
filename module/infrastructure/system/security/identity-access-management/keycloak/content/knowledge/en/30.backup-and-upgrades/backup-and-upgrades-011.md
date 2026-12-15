# Verifying Login and Tokens After Recovery or Upgrade

Keycloak starting cleanly does not prove the identity system recovered accurately. Users might see the login page yet fail to exchange an authorization code for tokens. Tokens might bear valid signatures yet carry the wrong issuer, omit an API's audience, or retain permissions revoked before the incident.

After recovery or upgrade, verify login flows, token validity, and live application access decisions. This lesson builds a repeatable verification workflow for Keycloak covering OIDC, SAML, MFA, external identity sources, and related session states.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish process checks, protocol checks, and access-decision checks.
- Verify issuers, metadata, signing keys, and required claims per token type.
- Test fresh logins, pre-existing sessions, refresh, logout, and tokens issued prior to the recovery point.
- Catch errors in hostnames, proxies, JWKS caches, role mappings, client secrets, and clocks.
- Build negative tests proving the system still rejects unauthorized tokens or identities.
- Make evidence-based reopen decisions per realm and integration group.

## 2. Three Layers of Required Evidence

```mermaid
flowchart TD
    A[Keycloak started] --> B[Layer 1: endpoints and public config accurate]
    B --> C[Layer 2: login flows and tokens accurate]
    C --> D[Layer 3: apps allow or deny accurately]
    D --> E[Reconcile post-recovery security state]
    E --> F[Sufficient evidence to open tested scope]
```

| Layer | Example Evidence | What It Still Fails to Prove |
|---|---|---|
| Infrastructure and endpoints | HTTPS, readiness, issuer, and metadata accurate | Users can complete login and tokens hold right permissions |
| Protocol and tokens | Login succeeds; signatures and claims pass | Live APIs enforce authorization accurately |
| Access decisions | Authorized users succeed; unprivileged users denied | Other realms and integrations behave identically |

Never treat a passing health endpoint as an identity verification result. Nor treat a login-page screenshot or a decoded JWT payload as proof a token is valid.

The verification unit should be a concrete scenario—for example, "local MFA user logs into portal, calls profile-read API, and is denied admin action." That is far clearer than "login OK."

## 3. Lock Expected State Before Testing

### 3.1 Identify Milestone and Scope of Change

Record:

- Recovery or upgrade; source and target Keycloak versions.
- Database data point and recovery set used.
- Configuration, provider, and theme versions.
- Which signing keys, secrets, and certificates were kept, reissued, or rotated.
- Realms, clients, identity sources, and applications in scope.
- Which session types are expected to survive versus force re-login.
- Post-backup security changes requiring reconciliation.

After an in-place upgrade, data typically continues from pre-change state. After restoring an older backup, state steps backward in time. Those two cases require different expectations; never reuse one blanket verdict like "old sessions failed" across both without locked criteria.

### 3.2 Prepare Meaningful Test Identities

Include fixtures matching active usage groups:

| Fixture | Purpose |
|---|---|
| Active local user | Test credentials and baseline flow |
| MFA-enrolled user | Test additional authentication step |
| Non-admin user | Prove no unintended privilege escalation |
| Disabled or permission-revoked user | Catch restore resurrecting stale state |
| LDAP/AD user | Test federation and trust |
| External IdP user | Test brokering, callbacks, and account links |
| Confidential client or service account | Test client auth and machine-to-machine permissions |
| Public client with PKCE | Test browser flow per design |
| SAML client | Test metadata, signatures, and SAML trust |

Use test accounts with appropriate least privilege. Never casually test with real users' accounts or ask users to hand over passwords/MFA codes to operators.

Disabled accounts and revoked permissions need current-state evidence from an authoritative admin source. Looking solely at the restored old database risks treating reverted state as ground truth.

## 4. Verify Endpoints, Issuer, and Clocks

### 4.1 HTTPS and Public Addresses

From an access path matching applications, verify DNS, TLS certificates, trust chains, hostnames, and traversal through proxies or ingress. Testing strictly inside the cluster misses certificate or proxy-header errors on external routes.

Nodes serving one realm must present consistent public config. If issuer or redirect errors appear on only part of requests, compare nodes, versions, and effective configs.

Hostname shifts also impact redirect URIs, IdP callbacks, WebAuthn, and SAML metadata. Never update one URL in an app and assume all trust relationships updated too.

### 4.2 OIDC Metadata

For a configured trusted issuer, inspect the discovery document. Example path for an illustrative realm:

```http
GET https://id.example.test/realms/employees/.well-known/openid-configuration
```

Check at minimum:

- `issuer` matches what applications trust.
- `authorization_endpoint`, `token_endpoint`, and `jwks_uri` point to right endpoints.
- Additional endpoints and capabilities apps rely on, such as logout, also match.
- No internal hostnames, internal ports, or unexpected schemes appear.

In OIDC validation, issuer is an exact-match identifier. Never paper over mismatches by stripping paths, trailing slashes, or switching to "similar" domains. Fix proxy, hostname, and path configuration at the source.

Fetch discovery/JWKS only from preconfigured trusted issuers or endpoints. Never take an arbitrary token, read its `iss`, and blindly trust and fetch that URL. In multi-realm setups, accepted issuers must be explicitly governed.

### 4.3 Clocks and Time Synchronization

Keycloak, databases, reverse proxies, applications, and connected SAML systems must stay clock-synchronized per operational policy. Drift breaks token expiry, not-before checks, TOTP, and assertion validity windows.

Compare times in UTC or an agreed standard. Tokens use numeric timestamps while logs/reports may render local timezones. Never flag a token invalid merely from comparing a UTC epoch against un-converted local time.

Allow clock skew only within defined policy bounds. Expanding skew tolerances widely just to make tests pass weakens lifetime enforcement and masks root causes.

## 5. End-to-End OIDC Flow Verification

### 5.1 Walk Through Real Authorization Code Flow

For a client using authorization code flow, execute via the real app or a compatible test harness:

1. App initiates login request with registered redirect URI.
2. App binds request to browser session via client mechanics, including `state` validation per design.
3. For PKCE, generate code verifier and challenge; check allowed methods, typically S256 where PKCE is designed.
4. User completes password, MFA, or external IdP steps.
5. App receives code at right callback and verifies request correlation.
6. App exchanges code at token endpoint using configured client auth and PKCE.
7. App's validator checks ID token or access token according to role.
8. App establishes its session and calls protected APIs.

For confidential clients, use the registered auth method and keep credentials on authorized backends. Never place client secrets into browser JavaScript to get tests working.

An illustrative code exchange request for a public client using PKCE looks like:

```http
POST https://id.example.test/realms/employees/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&client_id=portal-public
&code=<new-authorization-code>
&redirect_uri=<exact-registered-callback>
&code_verifier=<verifier-from-the-original-request>
```

This is a protocol illustration with placeholders, not runnable credentials. Form values must be properly URL-encoded. Confidential clients add their configured client authentication.

### 5.2 Multi-Node Transition Testing

When running multiple nodes or right after a rolling upgrade, verify:

- Flow steps staying on one node via affinity.
- Flows crossing to another node where design permits.
- Initial serving node drained via graceful shutdown mid-session.
- Refreshes hitting a different node than the issuing node.

Do not force cross-node behavior violating supported topology. The aim is proving failover and load-distribution paths the system actually commits to handling.

Logging in once and luckily sticking to one healthy node misses config drift or state loss across nodes.

### 5.3 Negative Tests for Code Flow

In a controlled environment, verify:

- Unregistered redirect URIs are rejected.
- Reused codes cannot be exchanged again.
- Wrong code verifiers fail when PKCE is required.
- Uncorrelated callbacks do not establish valid login sessions.
- Clients disallowed from a flow cannot bypass restrictions via direct token-endpoint calls.

Never swap authorization code flow for password grant just to simplify test automation. Doing so skips redirects, PKCE, MFA, and real application interactions.

## 6. Verify Tokens with Real Validators

### 6.1 Decoding Is Not Verification

A JWT's header and payload can be split and decoded without keys. That only inspects structure. An attacker can equally forge payloads claiming admin roles.

Required evidence is the application's actual security library validating the token against trusted config. Never cobble together a few manual claim checks and call it full JWT validation.

Never paste production tokens into public JWT-decoding websites. Use controlled internal tools, redact data in reports, and avoid logging raw tokens.

### 6.2 Distinguish Token Types

| Type | Purpose | Primary Consumer |
|---|---|---|
| ID token | Convey user authentication event in OIDC | OIDC client receiving login outcome |
| Access token | Authorize resource calls per OAuth design | Resource server or API |
| Refresh token | Obtain fresh tokens per policy | Authorized refreshing client |
| SAML assertion | Convey authentication outcome or attributes per SAML | SAML service provider |

Never send an ID token to an API as an access token merely because both are JWTs. Never send refresh tokens in API Authorization headers. Validators must enforce exact token type matching endpoint and protocol.

Keycloak commonly issues JWT access tokens in typical setups, yet integrations may handle tokens differently. Choose local validation or introspection per actual design; never start by assuming every token string decodes as a JWT.

### 6.3 What to Check on JWTs

| Component | Verification Content |
|---|---|
| Signature | Matches trusted key and allowed algorithm |
| `iss` | Matches configured realm issuer |
| `aud` | Contains intended recipient resource |
| `exp` | Unexpired within clock and allowed skew |
| `nbf`, if present | Reached valid-from timestamp |
| Context and token type | Right token role per protocol and app policy |
| `sub` | Accurate subject ID, not inferred solely from username |
| Scopes, roles, relevant claims | Sufficient permissions for requested operation |
| Additional OIDC conditions | Nonce and flow/client-specific constraints |

For ID tokens, audience typically must include the OIDC client receiving the login result per protocol rules. If the initial request carried a nonce, the client must verify it matches that login attempt. Other OIDC rules must be enforced by compliant libraries per flow.

For access tokens calling APIs, expected audience is the designed target resource/API. Never assume `client_id` or `azp` substitutes for `aud`. Access token audience depends on issuance config, client scopes, and corresponding mappers.

Claims like `realm_access.roles` or `resource_access.<client>.roles` appear commonly in some Keycloak token layouts. Never assume they always exist or serve as the right authorization source for every client. Check the agreed token contract and live mappers.

### 6.4 Headers, Algorithms, and Keys

`kid` selects a key from the trusted keyset; it proves nothing by itself. Validators must restrict allowed algorithms and key types, rejecting unsigned tokens or unexpected algorithm switches requested by headers.

Some designs use `typ` headers to strengthen token-type separation. Never assume one arbitrary header value fits every Keycloak config; verify your system contract and validator behavior.

Conceptual validation flow:

```text
issuer_config = lookup_preconfigured_trusted_issuer(request_context)
validated_claims = trusted_token_validator.validate(
    token,
    issuer_config,
    expected_audience,
    allowed_algorithms,
    token_kind,
    time_policy
)
authorization_policy.evaluate(validated_claims, requested_action)
```

This is pseudocode. Signature and protocol checks must run inside vetted security libraries or products—never replaced by plain payload decoding.

## 7. JWKS and Keys After Recovery or Upgrade

### 7.1 Verify Newly Issued Keys

Obtain a fresh token via a valid flow, note its `kid` in the test environment, and verify the validator resolves the key from the trusted source. Cross-check algorithm, public key, and metadata against expected state.

Do not compare `kid` names alone. If misconfiguration binds the same ID to different key material, detect it via public key values or fingerprints computed by proper tools.

Public endpoints must never leak private key material. If private key fields or secrets ever appear in public metadata, halt reopening and treat it as a security incident.

### 7.2 Test Both Warm and Cold Caches

Applications often cache JWKS. After key rotation or restore, two instances of the same API can behave differently:

- An instance holding the old cached key still validates one token.
- A freshly started instance pulls new JWKS and misses the corresponding key.
- An unrefreshed instance fails to recognize a newly issued key.
- Divergent issuer configs cause instances to hold different keysets.

Test both warm-cache and cold-start paths in controlled setups. Confirm how validators refresh on unknown `kid` per design, with rate limits preventing forged tokens from triggering uncontrolled fetch storms.

Never fix errors by disabling signature verification, trusting keys embedded in tokens, or allowing arbitrary issuers. Fix keyset linkage, issuer config, metadata distribution, and cache policies.

### 7.3 Restored Keys Can Step Back in Time

If the database restores to before a key rotation, newer keys may disappear from restored state. Conversely, retired or revoked keys may reappear.

Separate two requirements:

1. Validating still-permitted legacy tokens.
2. Preventing reuse of keys or tokens deemed unsafe.

When recovering from key compromise, the goal is not making all old tokens pass again. The goal is preserving or re-establishing safe trust per incident response plans.

## 8. Sessions, Refresh Tokens, Logout, and Introspection

### 8.1 Fresh Login Alone Is Insufficient

A new login might succeed while active client refreshes fail or existing user sessions break. Build a time-based matrix:

| Group | Example | Pre-Locked Expectation |
|---|---|---|
| Pre-backup tokens | Unexpired access token issued before snapshot | Still accepted or requires re-auth per policy |
| Post-backup, pre-restore tokens | Token using keys or sessions absent from backup | Handling of missing state and forced re-login |
| Post-recovery tokens | New token issued by target state | Validates cleanly with current permissions |
| Old refresh/offline tokens | Tokens tied to durable sessions or active refresh flows | Continue per restored state or rejected |
| Old app sessions | Portal session cookie still present | App refreshes or re-authenticates properly when needed |

Not every group needs to keep working. Outcomes simply must match plan and be communicated to integrated apps.

In-flight codes or tokens at restore time may fail to continue. Error handling should guide users into restarting a clean flow rather than infinite loops or accepting orphaned session data.

### 8.2 Refresh Testing

Run cases matching active configuration:

1. Valid refresh before and after change.
2. Refresh after switching nodes or draining the initial node.
3. Refresh after logout or policy-driven session termination.
4. Refresh with expired token, wrong client, or invalidated session.
5. If refresh rotation or reuse detection is configured, verify exact policy enforcement.
6. For offline tokens, test separately since lifetimes and durable states differ from online sessions.

Never assume rotation rules, lifetimes, or reuse limits match across all realms and versions. Check configured policy and client contracts.

Post-restore, refresh-token tracking state can revert if stored inside restored data. Assess the risk of a consumed token appearing valid again and enforce revocation or re-login per plan.

### 8.3 Logout Does Not Instantly Invalidate Every Access Token

Distinguish:

- User session at Keycloak.
- Application's own local session.
- Refresh token and ability to mint new tokens.
- Access tokens validated locally by APIs.
- Front-channel or back-channel logout if used.

A validly signed, unexpired access token can still pass local API validation until expiry unless architecture adds status checks or revocation controls. Therefore, "logged out yet token still calls API" cannot be labeled right or wrong without knowing the system's commitments.

Tests must confirm designed behavior. If business requires near-instant revocation, prove enforcement at the API—not merely that the logout button succeeded.

### 8.4 Introspection

If applications use token introspection, verify:

- Endpoint and client authentication method are accurate.
- Client holds permission to introspect.
- Valid tokens reflect current active status.
- Policy-rejected tokens return expected inactive responses.
- App handles timeouts or connection errors fail-closed.
- Results still tie to required resources, claims, and permissions.

An `active` response does not replace full API authorization. Applications must still check audience, scopes, or permissions per contract.

Local JWT validation and introspection can yield different results when sessions or revocations change. Never compare both mechanisms as if they always ask the identical question at the exact same instant.

## 9. MFA, Federation, and IdP Linking

### 9.1 MFA

For MFA, test both successes and failures:

- Enrolled accounts still hit required challenges.
- Valid password without completing MFA never produces a fully authenticated session.
- Wrong MFA codes or responses are rejected.
- New credential enrollment works for permitted test accounts.
- Step-up authentication triggers still apply.
- Recovery codes or fallback paths, if active, preserve lifecycles and constraints.

TOTP depends on accurate clocks and secret material. Restored credentials fail if the new runtime's clock drifts. For WebAuthn, check origin, RP ID, and hostname policies; user devices/authenticators remain outside Keycloak's database backup.

Never swap in an MFA-exempt account and use that result to sign off the whole system.

### 9.2 LDAP/AD and User Federation

Verify connectivity, TLS/trust, bind credentials, read permissions, and mappers. Then verify semantics:

- Accurate users resolve.
- Required attributes and groups/roles map properly.
- Accounts locked at the source do not quietly work again.
- Latest password or status changes follow the federation model.
- Behavior during source outages matches policy.

Keycloak may restore stale records while the directory retains current state. Reconcile against the authoritative owner rather than rolling the directory backward to match Keycloak's backup.

### 9.3 Identity Brokering

For external IdPs, walk the full redirect, upstream auth, and callback loop. Verify client credentials, certificates/metadata, and protocol issuer/audience rules.

Verify stable subject matching and account linking. Matching emails or usernames alone are insufficient to link identities automatically. Bugs in first broker login flows or mappers can spawn duplicate accounts or mislink users after upgrades.

Test both previously linked users and first-time logins. Both groups often traverse different flow branches.

## 10. Verifying SAML After Changes

For SAML clients, verify at the live service provider or a configuration-matched test suite:

| Group | What to Verify |
|---|---|
| Metadata | Entity ID, login/logout endpoints, and trusted certificates accurate |
| Signatures | Responses/assertions signed and verified per configured policy |
| Audience | Assertion targets intended service provider |
| Destination and Recipient | Targets match active endpoints |
| Request binding | `InResponseTo` and correlation match active flow |
| Time window | Assertion sits within allowed finite clock skew |
| Subject and attributes | NameID, roles, and attributes map cleanly |
| Replay protection | Assertions cannot be replayed outside permitted rules |
| Logout | Implemented SLO meets committed scope |

Use vetted SAML libraries or products to verify structure and signatures rather than grepping XML for a signature tag.

After certificate rotation, verify both Keycloak metadata and service provider trust. Many SPs do not auto-refresh metadata; rotating Keycloak keys does not automatically update SP trust.

A successful SAML login using an admin account does not prove normal users' attribute mappings work. Maintain both allow and deny checks.

## 11. Negative Testing for Tokens and Permissions

Positive tests prove the system lets valid users in. Negative tests prove guardrails still hold.

| Controlled Test Case | Expected Outcome |
|---|---|
| Tampered payload without valid signature | Rejected |
| Expired token beyond allowed skew | Rejected |
| Token from untrusted realm issuer | Rejected |
| Token issued for different audience than target API | Rejected |
| ID token presented where access token required | Rejected per token contract |
| Token signed with disallowed algorithm | Rejected |
| User lacking role attempting admin operation | Denied |
| Currently locked user | Blocked from creating new logins per policy |
| Revoked old client secret | Rejected as current credential |
| Mismatched callback or code | Fails to create valid session |

Mint test tokens via test infrastructure or obtain valid tokens from a distinct test client/resource to test wrong-audience rejection. Never distribute production private keys just to forge test tokens.

Distinguish authentication failure from authorization failure. Many APIs return 401 for missing/invalid tokens and 403 for valid subjects lacking permissions; exact responses must match API contracts. Critically, neither data nor forbidden operations may execute.

Avoid meaningless negative tests: sending garbage bytes to an API and seeing rejection while a well-formed wrong-audience token still gets accepted. Each negative test must trigger the exact condition under verification.

## 12. Verify Security Actions Since Backup Were Not Undone

Consider this timeline:

```text
01:00  Database backup
01:30  Revoke payroll-admin role from a user
02:00  Incident
02:30  Restore database to 01:00
02:40  New login succeeds; token signature is valid
```

Without reapplying the 01:30 change, new tokens can carry `payroll-admin` from old data. Signature, issuer, and expiry checks all pass while the system grants wrong privileges.

Reconcile security-relevant changes since the recovery point, including:

- Account locks or deletions.
- Revoked roles, group changes, and admin privilege updates.
- Password changes or compromised-credential handling.
- Client secret or IdP credential rotations.
- Signing key rotations, retirements, or revocations.
- Redirect URI, authentication flow, or MFA policy updates.
- Incident-driven session terminations and token revocations.

Authoritative sources include audit trails, change history, or owning systems. Ensure needed audit logs were not solely inside the rolled-back database.

Never reopen service purely on passing smoke tests while critical security reconciliations remain open. For non-reverting upgrades, also verify changed behaviors or shifted defaults affecting policy.

## 13. Operational Workflow and Evidence Retention

### 13.1 Before Accepting User Traffic

1. Keep the environment access-controlled and block unintended side effects like live emails.
2. Verify versions, configs, hostnames, certificates, clocks, and metadata.
3. Verify signing keys, JWKS sources, and secret access rights.
4. Run representative fresh login flows.
5. Validate tokens at real app validators and call live APIs within test scope.
6. Run negative checks and restricted-account checks.
7. Test sessions, refresh, logout, and old tokens against expected matrix.
8. Reconcile post-backup security changes.
9. Reopen verified scope or hold unverified parts under maintenance.

If a tenant-specific realm has an untested SAML integration, explicitly scope reopening. Never report "entire system PASS" just because a local-user realm works.

### 13.2 After Opening Traffic

Monitor login errors, token endpoints, refreshes, issuer/audience failures, JWKS fetches, and external IdP connections. Slice by realm, client, node, and version if observability supports it.

Watch for client retry waves, re-logins from lost sessions, and delayed failures when caches expire. Immediate post-open checks may miss key bugs that surface only once applications refresh JWKS.

If errors emerge, halt traffic expansion or invoke the contingency plan. Never strip an application security check just to quiet dashboard errors.

### 13.3 Verification Report

Reports should capture:

| Field | Example Content |
|---|---|
| Verification run ID | Unique ID of restore/upgrade event |
| Scope | Tested realms, clients, flow types, and apps |
| Deployment state | Version and image digest |
| Recovery point | Backup or recovery set used |
| Expectations | Locked expectations per token/session group |
| Results | PASS/FAIL per scenario |
| Evidence | Event IDs, correlation IDs, timestamps, redacted errors |
| Limitations | Unverified flows or tenants |
| Decision | Open service, partial open, or hold in maintenance |
| Responsible owner | Approving role and decision timestamp |

Never put passwords, authorization codes, refresh tokens, client secrets, or raw tokens into reports. Use run IDs and correlation IDs to cross-reference secured logs. If sensitive artifacts must be preserved for forensics, use dedicated restricted storage with explicit retention limits.

## 14. Failure Symptoms and Triage Directions

| Symptom | Likely Root-Cause Areas to Check |
|---|---|
| Login page loads, callback fails | Hostname, proxy, redirect URI, cookies, request correlation |
| Code-to-token exchange fails | Expired/reused code, PKCE, redirect URI, client auth method |
| New token has unexpected issuer | Hostname/proxy config or app targeting wrong realm |
| API reports unknown `kid` | Key lost on restore, JWKS wrong issuer, stale cache |
| Signature valid, API rejects audience | Client scope, mapper, or audience contract |
| Only some API instances fail | Divergent JWKS caches, issuer/audience configs, or validator versions |
| Only refresh fails | Missing session, token lifecycle policy, rolled-back state, wrong token sent |
| TOTP MFA fails across the board | System clock, credentials, or MFA flow |
| WebAuthn fails after domain change | Origin, RP ID, credentials, authenticator policy |
| External LDAP/IdP fails, local users work | Truststore, integration credentials, network, callbacks, mappers |
| Users gain extra roles after restore | Roles/groups/policies reverted prior to revocation |
| SAML fails for a single SP | SP trust metadata/cert, audience, endpoints, SP metadata refresh |

This table aids initial isolation. Verify with logs and per-flow tests rather than blindly applying one fix to every error sharing a message.

## 15. Applied Exercise

Design a post-restore test suite for a system with two realms, an API consuming access tokens, an OIDC portal with MFA, and a SAML app. Before backup, all users worked; after backup, one account was locked, one role was revoked, and one client secret was rotated.

Prepare:

1. A matrix covering fresh logins, pre-backup tokens, post-backup tokens, and post-restore tokens.
2. Expected issuer, audience, keys, timestamps, and permissions per token group.
3. Scenarios testing both warm and cold JWKS caches.
4. Negative cases for invalid signatures, wrong audience, wrong realm, and missing permissions.
5. How to reconcile and reapply the three post-backup security actions.
6. Evidence to retain and criteria to reopen each realm.
7. How to detect post-cutover errors without logging tokens or secrets.

A passing design proves the system permits the right people, clients, and resources while continuing to reject invalid cases. That is real behavioral recovery—going far beyond Keycloak merely starting up again.
