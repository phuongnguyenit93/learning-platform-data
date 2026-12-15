# Key Rotation with Issued Token Lifetimes

## Objectives and Scope

In the **Keys and Secrets** chapter, this lesson addresses a critical operational decision: after Keycloak starts signing with a new key, how long must the old key be kept so users and services continue operating?

After this lesson, you can:

- Distinguish when to stop using the old key for signing from when to stop accepting its signatures.
- Calculate the transition window from the lifetimes of issued artifacts rather than looking only at current access token configuration.
- Build a key-transition procedure for realms, JWT-verifying APIs, and applications holding refresh tokens or offline tokens.
- Choose different responses for routine rotation versus private key compromise incidents.

Examples use Keycloak as a centralized identity management platform for a learning portal, a course API, and a reporting job. Principles apply across languages, gateways, and OIDC libraries, independent of any specific application framework. The primary scope is **asymmetric realm signing keys for OIDC**. Rotating HTTPS certificates, rotating client secrets, changing encryption keys, and migrating signing algorithms require corresponding plans rather than sharing a single action.

## 1. Signed Tokens Do Not Automatically Change When Keys Change

Suppose a realm uses key pair `K1`:

- The private key signs tokens and must be protected in Keycloak's key management infrastructure.
- The public key lets recipients verify signatures.
- An issued token is a fixed data string. Changing realm configuration does not rewrite the signature or timestamps inside that string.

At 10:00, the operations team switches to `K2`. New tokens use `K2`, but an access token issued at 09:59 still carries a `K1` signature. If the API still trusts public key `K1` and the token passes remaining checks, the token can continue to be accepted until its validity period expires.

This creates two independent decisions:

| Decision | Meaning | What must be proven |
|---|---|---|
| Stop signing with `K1` | Do not create additional new artifacts depending on the old key | All relevant nodes and issuance flows have switched keys |
| Stop trusting `K1` | Do not allow artifacts carrying the old signature to continue verifying under policy | Valid artifacts to preserve have expired, been replaced, or been proactively invalidated |

In Keycloak, passive keys still serve verification; actively selected keys serve signing. Selection also depends on a provider matching the algorithm and usage. You can add a new provider with higher priority and keep the old provider in a passive state. **Turning off `Active` differs from turning off `Enabled` or deleting the provider**: verification capability must be retained during the transition phase. Refer to the sections on keys and key rotation in the [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/#_realm_keys).

```mermaid
flowchart LR
    A[Before switch: signing with K1] --> B[Switch: signing with K2]
    B --> C[Keep K1 to verify old artifacts]
    C --> D[Transition exit criteria met]
    D --> E[Stop trusting K1 and remove per procedure]
```

An API that has cached public key `K1` may still verify tokens after the provider is deleted from Keycloak. Therefore, state at the issuing server and trust state across all verifiers must be evaluated separately.

## 2. Timestamps That Must Be Read Correctly

### 2.1. Token Age, Token Lifetime, and Session Lifetime

Abbreviated payload example:

```json
{
  "iss": "https://sso.example.org/realms/learning",
  "aud": "course-api",
  "iat": 1796007600,
  "exp": 1796007900
}
```

This is illustrative data, not a validly signed token. The difference `exp - iat` equals 300 seconds. These NumericDate values are in seconds since the Unix epoch, not milliseconds.

- `iat` indicates the time of issuance.
- `exp` sets the expiration boundary for accepting the token.
- `nbf`, if present, sets the boundary before which the token must not be accepted.
- Clock skew or leeway is a small tolerance configured by the verifier to handle clock drift; it requires an explicit bound.

Definitions of these claims and time tolerances are in [RFC 7519, Section 4.1](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1).

Access token lifetime is not identical to SSO session lifetime. An active session may allow obtaining new tokens, but it does not shift `exp` on an old access token. Conversely, an unexpired access token does not prove the session at Keycloak is still active. Local JWT verifiers need an additional mechanism if they must know session state changes immediately.

### 2.2. Reducing Lifespan Configuration Does Not Shorten Old Tokens

Scenario:

1. On Monday, a client is issued an access token with a 60-minute lifetime.
2. On Tuesday at 10:00, an administrator lowers lifespan to 5 minutes and switches signing keys.
3. A token already issued at 09:59 with `exp` at 10:59 still carries that expiration timestamp.

You must not conclude the old key can be deleted at 10:05. You must consider tokens actually issued prior to the change, including per-client overrides and flows with different lifetimes.

If the goal is to shorten the existence window before a routine rotation, reduce lifespan early enough, wait for old long-lived tokens to drain completely, and only then use the new lifetime in calculations. Record both the time of the configuration change and the time the old window closes.

### 2.3. No Single Lifespan Number Represents Every Artifact

A realm manages many types of signed artifacts and many consumers. The inventory table below helps ask the right questions before choosing when to remove a key.

| Artifact or flow | What to inspect? | Consequence for key removal |
|---|---|---|
| User access tokens | Actual lifetimes by client, flow, configuration, and issued token generation | Keep verification until tokens to be preserved lose validity |
| Service account access tokens | Is there a separate client with a longer lifespan? | Do not use only web application numbers for calculations |
| ID tokens | When does the application inspect the token, and is it retained for any valid subsequent flow? | Calculate per protocol usage; do not use ID tokens as API bearer tokens |
| Refresh tokens | Until when can old tokens still be sent to Keycloak, and are newly returned tokens stored properly? | Waiting only for access token expiration can break the next refresh |
| Offline tokens | Are there applications that refresh only every few days or weeks? | Must have a dedicated plan for renewal, expiration, or revocation |
| Cookies and related login state | After how long might inactive users return? | Re-authentication may be required if the old key is removed before artifacts update |
| Action tokens, emailed links, or extension flows | Which artifacts actually depend on the rotating provider and what are their lifetimes? | Inventory by deployment configuration; do not assume all links share the same key |
| SAML integrations sharing key infrastructure | How do SPs obtain trusted certificates and update metadata? | Needs a separate SAML trust plan; do not extrapolate from OIDC test results |

This table is an inventory framework for your system. Not every artifact type uses the same algorithm or the same provider in every configuration.

## 3. Calculating the Transition Window from Last Signing

### 3.1. Baseline Formula for a Set of Bounded-Lifetime Tokens

Let:

- `T_last_old`: the last time a valid component still issued a token using the old key.
- `L_max`: the maximum lifetime of the old token set you commit to continuing to serve.
- `S_max`: the maximum expiration skew tolerance allowed across verifiers in that scope.
- `M`: an explained operational margin, accounting for switching and measurement uncertainty.

A conservative planning lower bound is:

```text
T_retire >= T_last_old + L_max + S_max + M
```

If actual expiration timestamps can be fully determined, a tighter condition is:

```text
T_retire > max(exp of preserved K1 tokens) + S_max + M
```

This is a **planning model**, not an automatic Keycloak configuration formula. It applies only to the identified artifact set with appropriate time bounds. If it does not yet cover refresh tokens, offline tokens, cookies, or other integrations, the result is not yet the milestone to delete the provider realm-wide.

`M` does not replace verifying cluster synchronization. If a node is still signing with `K1` past the expected milestone, update `T_last_old` and find the root cause; adding an arbitrary wait does not solve that bug.

### 3.2. Multi-Client Example

Suppose the values below have been inventoried, not taken as product defaults:

| Component | Maximum access token lifetime |
|---|---:|
| Student portal | 5 minutes |
| Admin application | 10 minutes |
| Report export service | 20 minutes |

Key switch is performed at 10:00. Observing issuance flows through the load balancer, the last token using `K1` appears at 10:02. The APIs' maximum expiration skew tolerance is 60 seconds. Operations allocates an extra 2-minute margin to execute and reconcile measurements.

```text
T_last_old = 10:02
L_max      = 20 minutes
S_max      = 1 minute
M          = 2 minutes
T_retire   = after 10:25, for the inventoried access token set
```

If an application's refresh token can still be submitted the next day, **10:25 only closes the access token window**, which is not enough to conclude the old key can be deleted. The runbook must state the scope of each milestone.

### 3.3. Do Not Mechanically Add JWKS Cache to Token Lifetime

Suppose an API caches JWKS for 30 minutes and access tokens live 5 minutes. You cannot conclude from that that tokens must stay valid for 35 minutes. The cache stores **keys**, whereas `exp` bounds the **token**. A proper verifier still rejects an expired token even while the key remains in cache.

Caching interacts in two different directions:

1. **When introducing a new key:** an API lacking `K2` may reject new tokens until it fetches updated JWKS.
2. **When withdrawing an old key:** an API still caching `K1` may still trust old signatures, even though the JWKS source no longer publishes that key.

Therefore, two separate budgets must be managed: new-key propagation time to ensure availability, and trust-withdrawal time to meet security goals. Do not use simple TTL addition in place of these two goals.

Similarly, a token held in a queue does not gain extra lifetime simply because it arrives at the recipient late. If work is authenticated after a token expires, the job design must include a mechanism to fetch fresh credentials or an appropriate authorization model. Do not solve it by stretching clock skew to hours.

## 4. Refresh Tokens and Offline Tokens Are Easy to Miss

An application can stop calling APIs for several days and then return to the token endpoint. Having no remaining active old access tokens does not mean there are no dependencies on the old key.

During rotation, refresh calls create new tokens with the currently selected key. For offline tokens, applications need to refresh before removing the old key to update artifacts. Keycloak documentation also notes that inactive users may have to re-authenticate after the old key is removed. See [Keycloak: Rotating keys](https://www.keycloak.org/docs/latest/server_admin/#_realm_keys).

For an application kept logged in long-term, inspect the entire token path:

```text
Old token in secret store
    -> sent to token endpoint
    -> receives new token
    -> stored safely as replacement
    -> subsequent call reads the updated version properly
```

Success at the token endpoint call step is insufficient if the application forgets to persist the new refresh token. Where multiple workers share a token set, a consistent update mechanism is also needed; a slow worker must not overwrite the new token with the old one. Refresh token reuse policy is a separate concern that should be tested alongside this process.

There are three options for application groups that may sleep for a very long time:

| Handling approach | When appropriate | What must be documented |
|---|---|---|
| Keep the old key longer | Security policy permits; login continuity must be preserved | Specific deadline and owner responsible for tracking |
| Proactively refresh tokens during transition window | Application can run a refresh task and persist results safely | Evidence of success per application, including across restarts |
| Terminate sessions or revoke per plan | Acceptable for users or services to re-authenticate | Scope of disruption and how access is re-issued |

Do not build an infinite refresh loop merely to extend every session indefinitely. Refresh tasks must align with session policy, user permissions, and offline access intent. If a token group cannot be proven replaced, it must remain on the unresolved dependencies list.

## 5. JWKS, `kid`, and Recipient Validation

### 5.1. Selecting the Right Key Before Verification

Example JWT header:

```json
{
  "alg": "RS256",
  "kid": "realm-signing-k2",
  "typ": "JWT"
}
```

`kid` helps match a key within a JWK Set. It is not proof that the token is trustworthy; the header is still unverified input at the key selection step. A JWK Set can contain multiple keys simultaneously to support transitions. Definitions of `kid` and key-set formats are in [RFC 7517](https://www.rfc-editor.org/rfc/rfc7517.html#section-4.5).

A design rule for an API can be expressed in pseudocode:

```text
verify_request(token):
    issuer_config = trusted_configuration_for_this_route()
    header = parse_bounded_header(token)

    require header.alg is allowed by issuer_config
    key = find_compatible_key(issuer_config.jwks_cache, header.kid, header.alg)

    if key is missing:
        refresh_jwks_with_timeout_and_rate_limit(issuer_config)
        key = find_compatible_key(issuer_config.jwks_cache, header.kid, header.alg)

    require key exists
    claims = verify_signature_with_library(token, key, issuer_config.allowed_algorithms)
    validate_issuer_audience_time_and_token_purpose(claims, issuer_config)
    apply_authorization_policy(claims)
```

This is a control model, not code replacing a cryptographic library. Algorithm, issuer, audience, and context-appropriate token type must all be enforced; a valid signature alone is not enough to grant access. These checks are emphasized in [RFC 8725, Section 3](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

In multi-tenant systems, `kid` must not be used as a global key identifier. Caches must be partitioned by configured trusted issuer. Two realms may use identical `kid` values without sharing authority to issue tokens for an API.

### 5.2. New Keys Must Reach the Verifiers

One verifier may re-fetch JWKS upon encountering an unknown `kid`; another only updates periodically or reads a static key from configuration. Do not assume every gateway and library behaves the same way. Propagating new keys via `jwks_uri` and retaining transition keys are described in [OpenID Connect Core, Section 10.1.1](https://openid.net/specs/openid-connect-core-1_0.html#RotateSigKeys).

Confirm across each recipient group:

- Whether `jwks_uri` is obtained from trusted issuer discovery or managed via equivalent configuration.
- TLS is verified; never fetch arbitrary URLs self-declared by a token.
- When encountering an unknown key, reloads have timeouts, rate limits, and protection against concurrent duplicate fetches.
- Network errors do not lead to skipping signature checks or accepting tokens based on payload alone.
- If only a static PEM is configured, there is a configuration rollout process supporting transition prior to switching keys.

You can stage the new key before signing if the provider and deployment process allow publishing it for verification before selecting it for signing. You must observe the new `kid` in actual JWKS and confirm recipients have loaded it; creating a provider record in the UI alone is not proof of completed preparation.

### 5.3. Observing Endpoints Without Collecting Sensitive Tokens

Bash example using common tools, with an issuer predetermined by the operator:

```bash
ISSUER='https://sso.example.org/realms/learning'

curl --fail --silent --show-error \
  "$ISSUER/.well-known/openid-configuration" \
  | jq '{issuer, jwks_uri}'

curl --fail --silent --show-error \
  "$ISSUER/protocol/openid-connect/certs" \
  | jq '.keys[] | {kid, kty, use, alg}'
```

In the example, `/certs` is the OIDC endpoint of the illustrative realm. For real clients, use `jwks_uri` retrieved from issuer-verified discovery. The output lists only public key metadata. Do not place private keys, client secrets, refresh tokens, or full access tokens into logs to prove rotation.

These commands verify the key publication source; they do not yet prove all APIs have refreshed caches or enforced the right audience. They must be combined with testing actual requests across supported access paths.

## 6. Routine Key Rotation Runbook

Screen names and provider capabilities must be checked against the deployed Keycloak version. The procedure below describes exit criteria rather than treating a button click as completing rotation system-wide.

### Step 1: Lock Scope and Window

1. Identify the realm, current signing algorithm, and affected clients.
2. Inventory issued lifespans, client overrides, refresh/offline access, and infrequent users.
3. List involved APIs, gateways, OIDC apps, and SAML integrations; document how each updates trust.
4. Define how `T_last_old` will be observed, who approves the removal milestone, and who handles authentication errors.
5. Test the full cycle in an environment with representative configuration, including the client with the longest-lived tokens.

For multiple realms, plan windows per issuer. Completing realm A does not prove realm B rotated keys or that B's caches updated.

### Step 2: Prepare the New Key and Recipients

In **Realm settings → Keys → Providers**, create or load a new provider matching policy. For routine rotations, keep the same algorithm to separate compatibility variables from key-lifecycle variables.

If pre-publishing, verify the new key appears with the right usage in JWKS and recipients can fetch it. For static-key recipients, roll out configuration trusting both old and new keys beforehand. Never send private keys to APIs; APIs need only public material to verify.

Check key storage infrastructure, access permissions, backups, and the ability to reuse valid configuration if the operation fails. Do not export private keys into temporary files merely for switching convenience.

### Step 3: Switch Signing to the New Key

Adjust providers so the new key is selected for the algorithm and usage being rotated. Put the old provider into a state where it is not used for signing yet remains available for verification during the transition window.

After switching, obtain tokens through representative flows and record only necessary facts such as issuer, `kid`, flow type, timestamp, and outcome. For multi-node clusters, verify paths across load balancers and relevant deployment regions. One new token carrying `K2` proves only that a single issuance switched successfully.

If issuance with `K1` still occurs, `T_last_old` cannot be finalized yet. Locate the configuration or distribution state causing the delay, halt removal preparations, and recalculate the schedule from real evidence.

### Step 4: Maintain the Parallel Phase

During this phase:

- Valid tokens issued with `K1` continue working within the committed scope.
- New tokens using `K2` are accepted by recipients.
- Applications refresh successfully and persist returned tokens properly.
- Offline access groups complete planned renewal or enter scheduled access termination.
- Error metrics show no spikes by issuer, client, or `kid`.

Do not force everyone to log out merely to make a routine rotation easier to monitor, unless that is an approved decision in the plan. Conversely, do not retain the old key indefinitely merely for lack of metrics on one application.

### Step 5: Remove the Old Key with Sufficient Evidence

Proceed to disable or delete the old provider only after confirming:

1. No new issuance uses the old key.
2. Expiration windows for preserved tokens have elapsed, including allowed skew.
3. Long-lived dependencies have been renewed, expired, or revoked; re-authentication impacts are accepted.
4. Static-key recipients and other integrations have completed trust updates.
5. Post-removal observation evidence and an appropriate recovery plan are in place.

Disabling first and deleting later in stages can be helpful for change management if the environment permits. Regardless of approach, understand that removing from JWKS and removing from recipient caches are two distinct events.

After removal, update key inventory and backup retention policy. A backup copy containing an old private key remains sensitive material, even when the provider is no longer present in the running realm.

## 7. Verification Matrix for a Rotation

Prepare scoped test data in a controlled environment. Recorded data uses test identifiers and `kid`; do not store full bearer tokens in general observability systems.

| Test | During transition window | After planned completion |
|---|---|---|
| Unexpired `K1` access token | Target API accepts if all other conditions pass | No valid `K1` tokens remain in the preserved scope |
| Unexpired `K2` access token | Target API accepts | Continues accepting |
| Expired token | Rejected outside allowed tolerance | Rejected |
| Validly signed token with wrong audience | Rejected | Rejected |
| Token from another realm | Rejected if that issuer is not trusted for the API | Rejected under same policy |
| Token with nonexistent `kid` | Bounded reload if designed, then rejected | Does not cause unbounded JWKS reload loops |
| Refresh with valid old token | Succeeds per session policy and receives new token | Continues succeeding only if retention or renewal plan ensured it |
| Offline token of infrequent app | Test refresh and storage, then restart app to re-test | Works with updated artifact or re-authenticates per plan |
| An API temporarily loses JWKS connectivity | Behavior matches cache policy and still enforces cryptography | Does not silently accept unverified signatures |

Distinguish `unknown kid`, bad signature, expired token, wrong issuer/audience, and business authorization errors. Lumping all failures into one 401 metric obscures root cause. In operational logs, safe fingerprints or correlation IDs may be logged; avoid logging unnecessary personal claims.

## 8. When a Private Key Is Compromised: The Goal Shifts to Revoking Trust

Routine rotation prioritizes preserving valid artifacts within a controlled window. If private key `K1` is compromised, continuing to trust `K1` signatures allows an attacker to forge tokens. Waiting for old valid tokens to expire does not eliminate forgery: an attacker can set arbitrary claims and timestamps on tokens signed with the stolen key.

Incident response must coordinate:

1. Stop new issuance with the compromised key, put a safe new key into service, and close the leak vector.
2. Remove compromised material from trust sources, while actively making APIs/gateways stop trusting that `kid` under the matching issuer or refreshing caches via verified mechanisms.
3. Apply session/token revocation measures at Keycloak per incident scope; confirm which verifiers actually enforce revocation or not-before policies.
4. Accept disruption or require re-authentication as needed to terminate use of the compromised key.
5. Verify issuance, refresh, and API access paths before closing the response.

An API verifying JWTs entirely locally does not automatically know an administrator just logged a user out or changed policy at Keycloak. Similarly, removing `K1` from JWKS does not purge its copy from caches everywhere. Revocation effectiveness must be tested at the exact components making acceptance decisions.

If a library continues using cached keys during network errors, that policy must be evaluated in the incident context. When emergency trust withdrawal is needed, mechanisms blocking the compromised key must take precedence over availability mechanisms using stale cache.

Never roll back to a compromised key to restore logins. If a routine operation only hits compatibility issues while the old key remains safe, rolling back signing to the old key can be considered according to plan. In that case, `K2` must still be retained to verify tokens already issued with `K2`, and both windows recalculated. Rolling back signing does not make already-issued `K2` tokens disappear.

## 9. Common Design Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Switch keys then immediately delete old key | Unexpired tokens fail and refreshes may break | Separate the signing-switch milestone from the trust-withdrawal milestone |
| Read only the realm Access Token Lifespan | Misses client overrides and long-lived artifacts | Inventory by flow, client, and actually issued lifetimes |
| Treat clicking Save as last signing time | A node or region still creates old-key tokens | Observe issuance across deployment paths before locking the milestone |
| Assume lowering lifespan applies retroactively | Removes key earlier than old `exp` timestamps | Wait for pre-change token generations to expire |
| Pin a single public key in an API | New tokens are rejected after rotation | Use JWKS with transition support or manage trusted key sets |
| Add JWKS TTL to token TTL to extend validity | Confuses key cache time with token usage authority | Validate `exp` independently and manage cache as a trust-distribution constraint |
| Disable signature checks on unknown `kid` | Permits unauthenticated tokens | Bounded reload; if key is still missing, reject |
| Delete provider and assume system-wide revocation | APIs with caches still trust old key | Verify cache updates or block trust at recipients |
| Keep old key forever for offline tokens | Increases exposure of sensitive material; prevents closing the change | Set transition deadlines and handle each dependency group |
| Rotate keys while changing algorithms broadly | Hard to separate lifecycle errors from compatibility errors | Test and coordinate algorithm changes as a separate change |

## 10. Applied Exercise

A realm has three client groups:

- Portal: 5-minute access token, daily active users.
- Batch: 30-minute access token, runs hourly.
- Archive: uses offline tokens, may run only every 21 days.

Operations switches to `K2` at 14:00. The last observed `K1` issuance is at 14:03. Maximum API expiration skew tolerance is 90 seconds; the agreed operational margin is 2 minutes.

**Task:** determine the end of the access token window, explain why that is not enough to remove the provider, and propose how to handle the Archive group.

**Analysis approach:**

```text
Access token window:
14:03 + 30 minutes + 1 minute 30 seconds + 2 minutes
= after 14:36:30
```

This milestone covers only the access tokens in the assumptions. Refresh lifetimes of Portal and Batch plus other realm artifacts must still be determined. For Archive, you can run a verified offline token refresh before the removal deadline, keep the old key until an accepted deadline, or revoke old grants and re-issue when the job runs. The output must state who owns Archive and what evidence permits closing the rotation.

A useful completion record can be written as:

```text
Realm/issuer: learning / configured issuer
Old -> new key: K1 fingerprint -> K2 fingerprint
Last issuance with old key: verified timestamp
Access token window end: timestamp and calculation assumptions
Refresh/offline/cookie/other integrations: status of each dependency
Recipients with updated trust: list and evidence
Old key removal time: actual
Post-removal results: issuance, refresh, API access, errors by kid
Owner and change reference: per organizational process
```

The target competency is being able to explain **why the old key must still exist** and **what evidence allows stopping trust in it**. A rotation schedule with dates and times that lacks token inventory, caching mechanics, and session dependencies is still insufficient to guarantee continuity of logins and access.
