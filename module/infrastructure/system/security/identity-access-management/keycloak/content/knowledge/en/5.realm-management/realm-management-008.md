# Realm Keys, Lifespan Policies, and Shared Configurations

A realm contains more than just users and clients. It also holds configurations that many applications rely on together: protocol keys, token lifespans, session limits, account action timeouts, and login policies. A change here can simultaneously impact many flows even though it is made on a single admin screen.

This lesson focuses on realm cryptographic keys and the lifespan categories that must be distinguished. It also explains how to manage shared settings safely so web apps, mobile apps, APIs, and federated identity systems consume Keycloak consistently.

## 1. A Realm Centralizes an Identity Contract

Clients in the same realm can trust the same issuer, share SSO policies, and receive tokens under realm settings. Resource servers, in turn, rely on properties such as public keys, issuer, audience, and expirations to decide whether to accept tokens.

```mermaid
flowchart TB
    Realm[workforce Realm]
    Keys[Keys and protocol algorithms]
    Time[Token, session, and action lifespans]
    Shared[Login, SMTP, events, and shared settings]
    Web[Web Application]
    Mobile[Mobile Application]
    API[Resource API]
    Realm --> Keys
    Realm --> Time
    Realm --> Shared
    Keys --> Web
    Keys --> Mobile
    Keys --> API
    Time --> Web
    Time --> Mobile
    Time --> API
    Shared --> Web
    Shared --> Mobile
```

Not every client must share identical values. Some capabilities support per-client or per-flow overrides. However, every exception must be explicitly defined; do not assume a local option overrides the entire realm policy.

## 2. "Realm Keys" Are Cryptographic Keys, Distinct from Disabling a Realm

In key management context, realm keys are cryptographic material and provider configurations supporting operations such as signing, verification, or other protocol-supported functions.

They differ from:

- User passwords.
- Client secrets used to authenticate a client.
- Database connection credentials.
- Email sending secrets.
- Enabling or disabling a realm's operational status.

These secret types have separate lifecycles and usage scopes. Rotating a client secret does not rotate the realm's token-signing key; rotating signing keys does not change user passwords.

If the goal is to suspend a realm, that is a separate operational action requiring its own assessment. In particular, disabling a realm does not guarantee all APIs performing local JWT validation immediately reject previously issued, unexpired tokens.

## 3. Role of Signing Keys and Public Keys

For asymmetrically signed tokens, Keycloak holds the private key to sign, while relying parties use the corresponding public key to verify.

```text
Private key:
    Generates signatures within the token-issuing server scope

Public key:
    Enables clients or APIs to verify signatures

Valid signature:
    Proves content has not been altered under a trusted key
    yet still requires validating issuer, audience, timestamps, and permissions
```

Public keys are not client secrets. Resource servers do not need a realm's private key to verify access tokens.

Keycloak can support multiple key providers and algorithms depending on version, protocol, and configuration. Not every key serves the same purpose, and not every key material is published in JWKS. Secret keys used for symmetric mechanisms must remain confidential within their usage scope.

### 3.1. Do Not Assume Tokens Are Encrypted

Signing and encryption serve different purposes. A signed JWT typically still has a payload readable by whoever holds the token. Never put sensitive data in claims assuming a signature makes the content confidential.

If the system needs to encrypt a message or token type, design that explicitly per protocol capabilities and supported configurations.

### 3.2. Different Realms and Key Configuration

Realms maintain key configurations within their own scopes. However, do not infer that every deployment automatically generates wholly independent key material solely from having two realms; administrators can configure providers or key sources in different ways.

In isolation designs, inventory actual key sources, access permissions, and cross-impact potential rather than relying solely on realm names.

## 4. JWKS and `kid` Connect the Token Issuer to APIs

The realm's OIDC discovery exposes `jwks_uri`. This endpoint publishes public keys suitable for verification by relying parties.

Example issuer:

```text
https://identity.example.com/realms/workforce
```

Corresponding discovery URL:

```text
https://identity.example.com/realms/workforce/.well-known/openid-configuration
```

A JWT might contain an illustrative header:

```json
{
  "alg": "RS256",
  "kid": "realm-key-generation-02",
  "typ": "JWT"
}
```

This is a structural example. Actual algorithms must follow chosen settings and the algorithm allowlist accepted by the verifier.

- `kid` helps select the right key from the trusted key set.
- `alg` must never allow a token to arbitrarily dictate an unexpected algorithm.
- The key set must be retrieved from the configured trusted issuer.
- Never fetch a key URL arbitrarily from an unverified token and treat keys there as trustworthy.

APIs typically cache JWKS. Therefore, key rotation involves both Keycloak and the key-refresh behavior of relying parties.

## 5. Understanding Key Provider Status and Priority

Under realm key provider management, properties such as enabled, active, and priority may exist depending on provider type and version.

Architecturally:

| Property or Status | Question to Answer |
|---|---|
| Enabled | Can the provider's key material still be used by supported functions? |
| Active | Is the provider allowed to participate in issuing with that key? |
| Priority | When multiple suitable providers exist, which source does the system prefer? |
| Passive or equivalent state | Can the key still serve verification without being chosen for new issuance? |

Verify the actual behavior of the provider in use. When multiple algorithms or key uses exist, do not state that a realm has strictly one active key for all operations.

When rotating keys, it is critical to separate two decisions:

```text
Stop signing new messages with the old key
    differs from
Stop accepting any messages still using the old key
```

These two decisions may need to occur at different times.

## 6. Key Rotation with an Overlap Period

Consider a routine scheduled rotation not caused by key compromise. Deleting the old key immediately upon creating a new one can prevent valid tokens already issued with the old key from verifying where key lookups are needed.

A rotation workflow may include:

1. Inventory which message or token types actually use the old key.
2. Determine the longest remaining meaningful lifespan and how verifiers cache keys.
3. Create or provision the new key via a supported provider.
4. Select the new key for issuance according to designed algorithm and priority.
5. Issue a new token, inspect `kid`, and verify from the application or API side.
6. Keep the old key in a verification-capable state during the overlap window.
7. Verify both old and new tokens behave according to policy.
8. Remove the old key only after relevant dependencies have cleared.

An initial planning estimate for keeping old-key verification active is:

```text
Time of last issuance with old key
+ Longest lifespan of objects still needing verification with that key
+ Clock skew tolerance and required transition margin
```

This is a planning model, not an exhaustive formula for every provider and protocol. Account for all token types, action tokens, or messages signed by that key, plus federated system behavior.

### 6.1. APIs Must Tolerate Key Rotation

Verify that relying parties:

- Cache keys strictly per issuer.
- Refresh JWKS when encountering a new key via bounded mechanisms.
- Do not refresh endlessly upon encountering attacker-crafted `kid` values.
- Do not bypass verification if the key endpoint is temporarily unavailable.
- Have timeouts and observable key-refresh failure logging.

A successful key provider change in the Admin Console does not prove every API has picked up the new key.

### 6.2. Handling Key Compromise Differs from Routine Rotation

If a private key is compromised, continuing to trust the old key just to avoid disruption could allow attackers to forge credentials. Incident response must evaluate revoking trust at relying parties, clearing caches, impact on existing tokens, and credential recovery.

Removing a key from JWKS does not guarantee APIs holding cached copies immediately stop trusting it. A response plan must coordinate both issuing and verifying sides.

When restoring backups, also prevent an incident-retired key from returning as an active signing key without evaluation.

## 7. Time Layers That Must Be Distinguished

A system has multiple logical clocks. They are not different names for a single lifespan.

| Layer | Role | What Is Typically Needed Upon Expiration? |
|---|---|---|
| Access token | Limits how long a token can be used at APIs | Obtain a new token via an allowed flow |
| SSO user session | Maintains user login context in Keycloak | May require re-authentication |
| Client session | Bounds session association with a client per policy | Re-establish client association per flow |
| Refresh token and session policy | Allows requesting new tokens while valid | Cannot refresh under same grant once conditions expire |
| Authentication session | Holds in-progress login flow state | Restart or proceed per flow |
| Authorization code | Temporary proof for token exchange | Initiate a new authorization request |
| Action token | Permits an action like email verification per policy | Re-initiate action if allowed |
| Offline session / offline token | Supports long-lived background access lifecycle | Governed by corresponding offline limits and workflows |

Do not extend every timeout simply because users complain about having to log in again. First identify which exact layer expired.

## 8. Idle Timeout and Maximum Lifespan

**Idle timeout** limits the period of inactivity tolerated before a session expires. **Maximum lifespan** sets an overall ceiling on the session per policy.

Hypothetical example:

```text
SSO idle: 30 minutes
SSO max: 8 hours
```

A user idle long enough can lose their session before the 8-hour mark. Conversely, continuous activity does not automatically extend a session past the 8-hour ceiling.

Control background application activity when measuring idle timeouts. If a client periodically refreshes tokens, "the user didn't click anything" may not equate to an inactive session from the server's perspective.

### 8.1. Client Lifespans Can Be Stricter

A sensitive client may need stricter lifespans or authentication requirements within supported capabilities. Do not assume a client lifespan can extend indefinitely beyond all realm SSO limits.

When documentation describes blank, zero, or special values, confirm whether that means inherit or disable for that exact field and version. Do not assume zero means the same thing across every numeric field.

### 8.2. Remember Me Has Its Own Policy

If Remember Me is enabled, check its corresponding idle and max lifespans. A remembered cookie does not replace server-side session state, nor does it turn access tokens into non-expiring tokens.

Similarly, offline access is not an alternate way to enable Remember Me. It serves separate needs and permission scopes.

## 9. Access Tokens, Refresh, and Revocation

Access tokens have finite lifespans to bound how long leaked proof remains usable. However, APIs verifying JWTs locally generally do not query Keycloak on every request.

Therefore:

- Changing roles does not rewrite claims inside already-issued access tokens.
- Ending a session does not guarantee all APIs learn of the change instantaneously.
- Disabling a realm does not invalidate signatures on old tokens.
- Rotating keys should not be used as a routine tool to revoke a single user's access.

Revocation requirements must translate into concrete design: token lifespans, introspection if used, state caching, business-layer checks, and how sessions are handled.

### 9.1. Not Before and Revocation State

Keycloak may offer mechanisms to set validity cutoffs or revocation state within supported scopes. These mechanisms take effect only where actually checked and enforced.

An API verifying only signature, issuer, audience, and embedded token timestamps will not automatically know about a new server-side cutoff unless it receives or queries that policy.

Therefore, verify behavior across the full verification path. Do not treat setting a value in the admin UI as proof that all access tokens are blocked at every resource.

### 9.2. Refresh Has Its Own Conditions

Refresh capability depends on token type, client, session, and configured policies such as token rotation or reuse limits. Do not reuse an old refresh token repeatedly in tests if policy allows only appropriate single-use transactions.

Applications must coordinate concurrent refreshes and handle invalid sessions gracefully. An expired access token does not mean every case can be refreshed.

## 10. Authorization Codes and Action Tokens Should Be Purposefully Short

An authorization code is temporary proof within one transaction, not a long-lived credential. It is exchanged under constraints such as client, redirect URI, and PKCE where applicable.

If a code expires, start a new transaction. Never extend code lifespans to hours just to work around a broken callback or a token exchange step sending the wrong verifier.

Action tokens, such as email verification links, have different purposes and lifespans. Allow enough time for users to receive mail without extending lifespans arbitrarily.

Lifespans for login flows, interactive steps, and email links may be configured in separate fields. Read the exact meaning of the field being edited; do not confuse time allowed to finish a login screen with validity of all account recovery links.

## 11. An Illustrative Lifespan Set for Discussion

Suppose an internal system uses locally verified JWTs and needs to limit the blast radius of a leaked token. A hypothetical set of values could be:

| Component | Illustrative Value | What to Evaluate |
|---|---|---|
| Access token | 5 minutes | Refresh load and validity window of old tokens |
| SSO idle | 30 minutes | Background activity and return-to-app experience |
| SSO max | 8 hours | Re-authentication policy within a workday |
| Client session idle for sensitive app | 15 minutes | Interaction with SSO and application behavior |
| Authorization code | Short window sufficient for code exchange | Actual latency and transaction checks |
| Email action link | Based on task and mail delivery path | Mail delay, link exposure risk, and resend capability |

These numbers are not fixed recommendations for every system. They serve as inputs for testing and discussion against business requirements.

Measure login and refresh load at expected scale. Shortening access token lifespan reduces how long old tokens remain accepted by APIs, yet can increase interaction frequency with Keycloak. Do not tune values based solely on a single lab account.

## 12. Shared Configurations Need Owners

Beyond keys and lifespans, a realm holds wide-impact configuration groups:

| Group | Impacts to Control |
|---|---|
| Login and registration | Accepted identifiers, account creation or recovery paths |
| Authentication flows and MFA | Required steps and conditions for change |
| SMTP and action emails | Notification delivery and account recovery paths |
| Identity providers and federation | Identity sources and trust level of imported data |
| Default roles, composite roles, and groups | Permissions indirectly granted to many users |
| Shared client scopes and mappers | Which claims enter tokens across many clients |
| Locales and themes | UI and messages across multiple flows |
| Events and login defenses | Error detection, investigation, and abuse prevention |

Changing a shared mapper can alter token size or content across many clients. Changing an authentication flow can impact users unrelated to the application a team is currently testing.

Configuration owners must know dependent clients and follow appropriate notification or verification steps within the organization's change process.

## 13. Safe and Auditable Change Procedure

For a realm-level change:

1. Define the behavioral goal, such as reducing how long old tokens remain usable.
2. List affected clients, users, and protocols.
3. Record pre-change settings without exposing secrets.
4. Test in a representative environment with both new and existing sessions.
5. Observe from the client and resource server sides, not just Keycloak's UI.
6. Apply via approved operational procedures.
7. Monitor errors, latency, refreshes, and user support signals.
8. Prepare rollback matching the nature of the change.

Not every change is reversible by unchecking a box. Compromised keys should not be re-trusted just to reduce errors, and deleted data or sessions may require different recovery steps.

### 13.1. Lab Key Rotation Exercise

On a test-only realm:

- Obtain a token under the current key and note `kid` without publishing the token.
- Add a new key via a supported provider and algorithm.
- Switch new issuance to the new key while keeping verification for the old key as planned.
- Obtain a new token and verify the API accepts both sets properly during the valid window.
- Observe JWKS refreshes and any unknown-key errors.
- End the overlap period according to the designed schedule.

This test demonstrates that the signing key and verification key set are two states that must be coordinated.

### 13.2. Session Lifespan Exercise

Use short yet observable values in the lab, then verify:

- Access token expires while the session remains alive.
- Client obtains a new token while conditions remain valid.
- Session hits idle timeout when no keepalive activity occurs.
- Session hits max lifespan despite ongoing interaction.
- API handles old tokens according to the chosen verification model.

Restore intentional lab values after the exercise. Do not leave few-second test timeouts as an accidental group-wide configuration.

## 14. Final Verification Matrix

| Check | Expected Result |
|---|---|
| New token after key rotation | Uses intended signing key |
| Old still-valid token during overlap | Handled properly per policy and verification setup |
| API encounters unknown `kid` | Bounded refresh or rejection; never skips signature check |
| Expired token | Rejected outside allowed clock skew |
| Refresh after session becomes invalid | Cannot bypass session limits per policy |
| Client with lifespan override | Applies within proper scope and relation to realm limits |
| Expired action link | Cannot continue as an active link |
| Realm disabled or revocation state changed | API behaves per designed enforcement mechanism |
| Shared mapper or flow changed | Dependent clients have been tested |
| Backup restored after key change | Does not accidentally re-enable untrusted key state |

Realm management requires viewing keys, lifespans, and policies as a multi-party contract. Knowing who issues, who verifies, what state persists, and what settings are shared enables operators to modify systems with clear impact boundaries and concrete verification evidence.