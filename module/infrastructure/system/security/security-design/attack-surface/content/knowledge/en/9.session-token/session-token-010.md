# Token Revocation

Tokens help applications and services prove granted access without asking users to resend passwords on every request. However, access rights should not persist indefinitely merely because a token was validly issued. When a user logs out, an employee leaves the organization, a device is lost, a refresh token is stolen, or an application is compromised, the organization needs a way to make credentials no longer acceptable.

**Token revocation** is the process of invalidating a token or related credential scope before its natural expiration time, so resource servers and authentication components stop accepting that access. Revocation can apply to a single token, a group of tokens belonging to a session, all sessions of a user, a client, a device, a tenant, or a trust relationship.

Token revocation is an essential part of managing the session and identity attack surface. If a stolen token remains accepted after a user logs out or an account is locked, an attacker can continue calling APIs without knowing the password. Therefore, systems must clearly define which tokens are issued, who owns them, what permissions are granted, how long they last, where they are verified, and how revocation propagates.

## 1. Tokens and Access State

A token is structured data or an identifier string used to represent a permission, identity, or authentication state. Tokens may be issued by an authorization server, identity provider, or internal service.

Common token types:

| Type | Purpose | Points to Note |
|---|---|---|
| Access token | Allows a client to call resource servers within granted scope | Must restrict audience, scope, lifetime, and verification method |
| Refresh token | Obtains new access tokens without immediate user re-authentication | Longer lifecycle; requires strict storage, rotation, and revocation |
| ID Token | Supplies authentication claims to clients in OIDC | Intended for clients verifying login; not meant by default for calling APIs |
| Session cookie | References an application-managed login session | Application-side session revocation is separate from OAuth token revocation |
| API key | Credential identifying an application or consumer | Requires owner, scope, rotation, and revocation management like other credentials |
| Workload token | Grants permissions to services, jobs, or workloads | Requires binding subject, audience, lifetime, and workload privileges |

Not all tokens carry the same semantics. Revoking an access token does not necessarily revoke the refresh token that minted it; revoking a refresh token also does not automatically invalidate already-issued access tokens immediately unless resource servers check centralized state or revocation lists.

### 1.1. Access Tokens and Refresh Tokens

Access tokens typically have shorter lifetimes and are sent to APIs or resource servers. They may be opaque strings or signed JWTs. Resource servers must verify token type, issuer, audience, lifetime, and required permissions.

Refresh tokens are sent to the authorization server to request new access tokens. Because a refresh token can mint multiple access tokens over a long period, it usually carries higher value and requires strict protection. If a refresh token is exposed, an attacker can continue obtaining new tokens until it is revoked, expires, or is invalidated by policy.

### 1.2. Opaque Tokens and JWTs

An **opaque token** is a value carrying no self-verifiable information on the resource server side. Servers typically need to look up state or call token introspection at the authorization server.

A **JWT** is a structured token signed or protected using cryptographic mechanisms. Resource servers can verify signatures and claims without querying state on every request. However, a valid signature proves only that the token was issued and unaltered; it does not prove the token has not been revoked.

This difference directly shapes revocation strategy:

- Opaque tokens can be invalidated in a central state store and detected via introspection.
- Self-verifying JWTs normally remain valid until expiration unless resource servers have supplemental state-checking mechanisms.
- JWTs can be paired with denylists, token versions, introspection, or short access token lifetimes to shrink the window during which stolen tokens remain usable.

## 2. Why is Token Revocation Needed?

Tokens must be revocable when access is no longer appropriate or credentials risk exposure.

Common scenarios:

1. User logs out of an application or terminates a session on a device.
2. Employee leaves the organization, transfers departments, or has their account locked.
3. Device is lost, stolen, or falls out of security policy compliance.
4. Access token, refresh token, API key, or secret is exposed.
5. Signs of anomalous logins, account takeover, or unauthorized token use appear.
6. Client or integrated application is compromised.
7. Permissions of a user, workload, or partner change.
8. An application version or federation relationship is decommissioned.
9. Signing keys, certificates, or trust configurations require emergency replacement.
10. Tenant or organization is suspended or terminated.

Revocation shrinks the window of credential abuse and limits incident impact. Without a clear process, an organization might lock an account at the IdP while issued tokens continue to be accepted by APIs.

## 3. Revocation Scope

Before revoking, determine the scope to invalidate. Revoking too narrowly can leave exposed credentials active; revoking too broadly can disrupt many users or services.

| Scope | Example | When Appropriate |
|---|---|---|
| Single access token | Specific token exposed | Token can be uniquely identified and resource servers support state checks |
| Single refresh token | Token used to mint access tokens exposed | Prevent minting additional access tokens from that credential |
| Token family | Chain of rotated refresh tokens | Reuse or compromise detected within the same family |
| Single session | User logs out of one browser | Terminate session on one device |
| All user sessions | Account compromised or employee departs | Revoke all sessions of the subject |
| Single client / application | Client secret or credential exposed | Block client from continuing to obtain tokens |
| Single device | Device lost or non-compliant | Revoke rights tied to the device |
| Single workload | Job or service account compromised | Block specific workload from receiving or using credentials |
| Single tenant | Tenant suspended or terminated | Prevent access within that organization's scope |
| Single issuer / signing key | IdP or signing key compromised | Emergency measure with broad impact |

Each mechanism must clearly define the revoked target, the responsible executing system, and the time required for the new state to take effect everywhere.

## 4. Token Revocation Mechanisms

No single mechanism fits every architecture. Systems can combine multiple approaches to balance revocation latency, performance, availability, and complexity.

### 4.1. OAuth Token Revocation Endpoint

OAuth 2.0 Token Revocation per RFC 7009 defines an endpoint for clients to request that an authorization server revoke a token. The client sends the token and optionally a `token_type_hint` specifying the token type.

Points to manage:

- Endpoint must be called only over a properly protected channel, typically HTTPS.
- Clients must be authenticated per authorization server policy.
- Authorization server must verify the token falls within the scope the client is allowed to revoke.
- Refresh token revocation must be supported; access token revocation support depends on authorization server capability and policy.
- When a refresh token belongs to a family, the system should define whether to revoke the entire family or related credentials.
- Clients should not assume a token is invalidated at every resource server the instant the endpoint returns success.

Per RFC 7009, a success response may be returned even if the token is already invalid or unrecognized, avoiding turning the endpoint into an oracle leaking token existence. Clients must still handle client authentication errors, bad requests, and server errors per contract.

### 4.2. Token Introspection

OAuth Token Introspection per RFC 7662 allows resource servers to query the authorization server regarding token status. Results typically include an `active` attribute along with info like scope, client, subject, audience, and lifetimes per policy.

If a token is revoked, the authorization server can return an inactive status. Resource servers must:

- Call introspection at a trusted endpoint.
- Authenticate the resource server to the authorization server.
- Verify audience, scope, and subject match the API.
- Handle errors or timeouts according to an evaluated fail-closed/fail-open policy.
- Consider caching results while capping cache durations to avoid accepting revoked tokens for too long.

Introspection suits opaque tokens and can also be used in JWT architectures when centralized status checking is desired. In return, it adds network dependency and load on the authorization server.

### 4.3. Denylist / Revocation List

For self-verifying JWTs, resource servers can check a token ID or token fingerprint against a revocation list before accepting it.

A common design:

- Each JWT includes a unique identifier claim such as `jti`.
- Upon revocation, the system writes the `jti` or token hash to a denylist store.
- Resource servers check the denylist after verifying signature and claims.
- Denylist entries only need to persist until token expiration plus allowed clock skew.
- Services share the same state source or a reliable synchronization mechanism.

Do not store raw bearer tokens in denylists or logs. If using hashes, standardize normalization and hashing algorithms; if using `jti`, ensure `jti` is unique and cannot be arbitrarily chosen by clients in accepted tokens.

### 4.4. Token Version or Security Stamp

A system can store a token version or security stamp in the user profile. Issued tokens carry the current version; when revoking all user tokens is necessary, the system increments the version or rotates the stamp. Resource servers compare the token claim against the current value.

This works well for subject-wide revocation yet requires resource servers to read current state or maintain short-TTL caches. Checking a JWT purely locally without comparing versions means incrementing the database version has no effect on already-issued tokens.

### 4.5. Session Registry

Applications can manage sessions server-side using session IDs or session records. Upon logout, admin revocation, or account locking, the application marks the session inactive.

A session registry enables per-device or per-session revocation, yet requires protecting the session store, synchronizing across nodes, and managing caches. If a cookie holds only a self-verifying JWT without referencing server state, deleting a session record does not automatically invalidate that JWT.

### 4.6. Short Access Token Lifetimes

One risk-reduction approach is issuing short-lived access tokens alongside protected refresh tokens to fetch new tokens. Once the refresh token is revoked, attackers cannot keep obtaining new access tokens.

This measure does not invalidate existing tokens immediately. While an access token remains unexpired, resource servers may continue accepting it until expiry unless supplemental revocation mechanisms exist.

### 4.7. Key Rotation and Key Revocation

Rotating signing keys may be necessary when a key is exposed or reaches a scheduled rotation cycle. However, merely issuing tokens with a new key does not automatically invalidate JWTs signed with the old key if resource servers still trust the old key.

When emergency key revocation is required, determine:

- Affected key IDs or certificates.
- Which issuers, audiences, applications, and tokens were signed by that key.
- Which resource servers cache JWKS or metadata.
- Timing for removing the old key from trust stores.
- How to handle remaining valid tokens signed by the old key.
- Impact on unrelated clients and workloads.

Key revocation can disrupt large batches of tokens, so use it when aligned with compromise scope and paired with a plan to propagate updated trust state to all verifiers.

## 5. Revoking Refresh Tokens and Token Families

Refresh tokens typically live longer and can generate many access tokens. Revoking only the current access token allows a still-valid refresh token to mint a new one immediately.

### 5.1. Refresh Token Rotation

With refresh token rotation, each successful refresh causes the authorization server to issue a new refresh token and invalidate the old token. The client must safely replace the old token with the new one.

General flow:

~~~mermaid
sequenceDiagram
  participant C as Client
  participant AS as Authorization Server
  participant RS as Resource Server
  C->>AS: Refresh token R1
  AS->>AS: Verify R1 and family state
  AS-->>C: Access token A2 + refresh token R2
  Note over AS: R1 marked as used
  C->>RS: API request with A2
  RS->>RS: Verify token and permissions
  RS-->>C: API response
~~~

Rotation lowers the value of an old token once consumed. If a previously replaced refresh token reappears, it may indicate the token was copied or the client is malfunctioning.

### 5.2. Reuse Detection

The authorization server can detect an old refresh token being reused after rotation. Depending on design, the server can revoke the entire token family to block both legitimate clients and attackers holding copies.

Account for concurrent requests or network retries causing a client to resend an already-used token. Clients should update tokens atomically, handle refresh errors cleanly, and avoid multiple processes refreshing the same family without coordination.

### 5.3. Token Family Revocation

A token family links the current refresh token to its predecessors in the same chain. When compromise is detected, revoking the family blocks all subsequent refreshes from that chain.

The inventory or state store should record family relationships, subject, client, session/device, issuance time, status, and revocation reason. Never store raw token values.

## 6. Revoking by User, Session, Device, and Client

A sound management process should support multiple scopes:

### 6.1. Single-Session Logout

When a user chooses to log out on one device:

1. Identify the session or token family tied to that device.
2. Invalidate the session in the application.
3. Revoke the corresponding refresh token or family.
4. Clear client-side cookies or credentials.
5. If an access token remains valid without state checking, clearly document its remaining usable window.
6. Log the logout event without storing tokens.

Logging out of one application does not necessarily log the user out of the IdP or all other applications. SSO logout and API token revocation are related yet distinct flows.

### 6.2. Revoking All User Sessions

When an account is compromised or an employee departs, the system can:

- Mark the user inactive or no longer permitted to log in.
- Increment the security stamp/token version or set a revoke-all state.
- Revoke the user's refresh tokens and session registry entries.
- Invalidate federated sessions or require reauthentication.
- Revoke additional credentials owned by the user.
- Require resource servers to check user or session status when processing tokens.

If access tokens lack state checking, wait for expiration or apply supplemental controls like denylists or introspection.

### 6.3. Per-Device Revocation

A device may hold multiple sessions or tokens. Maintain managed device identifiers, compliance statuses, and relationships across device, user, client, and token family. When a device is lost, revoke all linked sessions and require re-authentication on remaining valid devices.

Do not rely solely on User-Agent or IP addresses to uniquely identify a device; they can change or be shared.

### 6.4. Client or Workload Revocation

If a client secret, API key, or workload credential is exposed, revoke the corresponding credential, halt issuing new tokens, and evaluate already-issued access tokens. For workloads, check roles, service accounts, trust policies, and resources accessed by the workload.

## 7. Revocation Flow from Request to Resource Server

A revocation architecture should specify which component holds state and how state propagates to every token verifier.

~~~mermaid
flowchart LR
  actor["User / Admin / Incident response"] --> request["Revocation request"]
  request --> authz["Authorization server"]
  authz --> state["Revocation state / token family"]
  state --> event["Revocation event"]
  event --> api1["Resource server A"]
  event --> api2["Resource server B"]
  event --> session["Session service"]
  api1 --> decision["Reject revoked token"]
  api2 --> decision
  session --> decision
~~~

The flow needs correlation IDs and evidence confirming revocation reached critical components. A success response from the authorization server proves only that the request was processed there; it does not prove every cache, gateway, and resource server received the updated state.

## 8. Revocation Latency and Distributed Consistency

In multi-region or multi-resource-server systems, revocation state may not appear everywhere simultaneously.

Sources of latency:

- Events or messages delayed, lost, or processed out of order.
- Introspection or denylist caches with unexpired TTLs.
- Stale cached JWKS or metadata.
- Unsynchronized database replicas.
- Resource servers offline or unable to reach the authorization server.
- Tokens verified locally without state lookups.

### 8.1. Defining Revocation Targets

Define clear targets, such as:

- Maximum time until a revoked token is no longer accepted.
- Maximum time until a user's sessions are locked across applications.
- Time for revoke events to propagate to all regions.
- Behavior when state-checking services are unavailable.

Targets depend on data sensitivity and impact if a token continues to be used.

### 8.2. Caching and Validity Windows

Caching introspection results reduces load and request latency, yet longer caches delay revocation effectiveness. Set TTLs commensurate with risk, limit caching for sensitive tokens, and invalidate caches upon receiving revoke events.

For denylists, resource servers must check sufficiently fresh data and never ignore connection errors in ways that inadvertently allow revoked tokens. Local caches with short TTLs can be used if acceptable and paired with event synchronization.

### 8.3. Fail-Open and Fail-Closed

If a resource server cannot check status:

- **Fail-closed:** reject requests when status cannot be verified. Higher security, yet can cause outages if the authorization server or state store fails.
- **Fail-open:** continue accepting tokens if signatures and claims are valid. Increases availability, yet may allow revoked tokens to remain active.

Decisions must depend on API sensitivity, data type, and disruption tolerance. Some systems apply different behaviors per route or scope rather than one rule for the entire API.

### 8.4. Clock Skew and Lifetimes

JWTs typically carry `exp` and optionally `nbf`. Verifiers may allow a small clock skew margin to handle clock drift. This margin must be bounded because it affects how long tokens stay accepted and how long denylist records must be retained.

## 9. Revocation Event Processing Workflow

A revocation workflow should be consistent from request receipt to outcome verification.

### Step 1: Identify Reason and Requester

Distinguish normal logout, permission change, locked account, lost device, exposed credential, or security incident. Verify the requester has authority to perform the action.

### Step 2: Determine Credential Scope

Locate involved users, sessions, token families, clients, devices, tenants, issuers, and resource servers. Prefer internal identifiers; never ask users to send raw tokens via email or tickets.

### Step 3: Prevent Issuing New Credentials

Revoke refresh tokens, disable clients or workloads, lock accounts, or update trust policies as needed. Revoking only an access token while its refresh token stays active allows a new token to be minted immediately.

### Step 4: Record Revocation State

Write token ID, token family, session ID, or subject version to the appropriate state store. Record reason, actor, timestamp, and correlation ID. Never store raw bearer tokens.

### Step 5: Distribute State

Emit events to resource servers, gateways, session services, caches, and regions. Events need identifiers, versions, or sequences so consumers handle duplicates safely without overwriting newer state with older state.

### Step 6: Verify Effectiveness

Check state at critical resource servers, test a request using a revoked test credential in an authorized environment, and confirm rejection per policy.

### Step 7: Handle Client and User

Clear credentials from devices or applications, require re-login if needed, notify owners, and assist restoring legitimate sessions.

### Step 8: Preserve Evidence and Close Request

Record request time, completion times per component, impact scope, exceptions, and verifier. If latency exceeded targets, open a finding for remediation.

## 10. Protecting Tokens on the Client Side

Revocation mitigates damage after credential exposure. Reduce the likelihood of token theft in the first place.

### 10.1. Web Applications

- For session cookies, set appropriate `Secure`, `HttpOnly`, and `SameSite`.
- If cookies are sent automatically by browsers, evaluate and implement CSRF protection for state-changing actions.
- Avoid storing long-lived refresh tokens where JavaScript can read them if safer options exist.
- Consider Backend for Frontend (BFF) to keep tokens server-side and issue session cookies to browsers.
- Keep tokens out of URLs, as URLs appear in history, logs, and referrers.
- Never log tokens to console, analytics, or crash reports.

### 10.2. Mobile and Desktop Applications

- Use the platform's secure credential storage.
- Minimize tokens in memory and avoid writing to unprotected files/logs.
- Use PKCE for appropriate authorization code flows.
- Handle logout and revocation when devices are lost or accounts are locked.
- Optionally bind sessions to devices or require re-authentication for sensitive actions.

### 10.3. Workloads and Service-to-Service

- Prefer short-lived credentials and workload identities over long-lived static secrets.
- Restrict token audience, scope, and permissions.
- Never embed tokens into images, source code, or committed configuration.
- Use secret managers and rotation mechanisms.
- Revoke tokens, service accounts, or trusts when workloads are decommissioned.

## 11. Binding Tokens to Recipients or Clients

Bearer tokens can be used by anyone possessing the token. Therefore, if copied, an attacker can replay it during its validity window.

Mechanisms binding tokens to clients or keys:

- **Mutual TLS (mTLS):** resource servers verify client certificates and can bind access tokens to the corresponding certificate.
- **DPoP:** clients prove possession of a private key when using tokens on supported requests.
- **Sender-constrained tokens:** tokens are accepted only when requests include proof of possessing the bound key or certificate.

These mechanisms lower the value of an isolated stolen token, yet do not replace revocation. If the device or private key is compromised, revoke the binding, credentials, and related tokens.

## 12. Session Logout and Token Revocation

Users often assume a Logout button ends all access rights. In practice, distinguish:

- Application logout: deletes or invalidates that application's session.
- IdP logout: ends the login session at the identity provider.
- OAuth token revocation: asks the authorization server to revoke tokens.
- OIDC logout: notifies or ends RP/OP sessions per supported mechanisms.
- Refresh token revocation: prevents requesting new access tokens.
- Access token revocation: causes resource servers to stop accepting current tokens if supported.

A single logout button may need to execute multiple steps depending on architecture. If a JWT access token remains valid and APIs do not check state, browser logout only clears client-side tokens; stolen copies can still be used until expiration.

## 13. Inventory for Tokens and Revocation Mechanisms

Organizations need visibility into what tokens exist, who issues them, who uses them, where they are verified, and how they are revoked.

### 13.1. Recommended Fields

| Field | Purpose |
|---|---|
| Token class | Access, refresh, ID, session, workload, or API key |
| Issuer | Issuing system |
| Subject / owner | User, client, or workload |
| Client ID | Application issued the token |
| Audience | Authorized resource server |
| Scope / permissions | Granted permissions |
| Token format | Opaque or JWT |
| Token identifier | `jti`, token handle, or reference hash; never store raw tokens |
| Session / family ID | Links token to session or refresh chain |
| Issued at / expiry | Issuance and expiration timestamps |
| Storage location | System holding token or reference state |
| Validation method | Local JWT validation, introspection, or session lookup |
| Revocation method | RFC 7009, denylist, family revoke, version, or session registry |
| Propagation target | Gateways, APIs, regions, caches, and session services |
| Owner | Responsible team |
| Review / evidence | Review date and test results |

### 13.2. Sample Token Policy Record

Illustrative YAML policy containing no token values:

~~~yaml
token_class: refresh_token
issuer: authorization-service
client_id: customer-portal
subject_type: user
storage: server_side_token_store
rotation: enabled
reuse_detection: enabled
revocation:
  scope: token_family
  endpoint: oauth_revocation
  on_reuse: revoke_family
access_token:
  format: jwt
  lifetime_minutes: 10
  validation: signature_and_claims
  revocation_check: denylist
owner: identity-platform-team
status: active
~~~

The example illustrates how to describe policy. Actual lifetimes and mechanisms must be grounded in threat models, operational capabilities, and business requirements.

## 14. Testing Token Revocation

Testing must demonstrate that revoked tokens are no longer accepted within target timeframes and refresh tokens cannot mint new credentials.

### 14.1. Test Matrix

| Category | Scenario | Expected Result |
|---|---|---|
| Single token | Revoke a specific token | Token rejected per policy |
| Refresh token | Revoke refresh token | Cannot obtain new access tokens |
| Token family | Revoke family | Tokens in family cannot continue refreshing |
| Reuse detection | Reuse rotated refresh token | Reuse detected and family handled per policy |
| User-wide | Revoke all user sessions | Related sessions and refresh tokens invalidated |
| Client-wide | Client credential exposed | Client cannot obtain tokens using old credentials |
| Device | Revoke device | Device-bound tokens/sessions invalidated |
| JWT denylist | Use JWT with revoked `jti` | Resource server rejects |
| Introspection | Introspect revoked token | Status `inactive` |
| Cache | Revoke event emitted while cache valid | Cache invalidated or expires within target |
| Multi-region | Revoke from one region | Other regions receive state within SLA |
| Logout | User logs out | Sessions and tokens handled per logout contract |
| Failure mode | Introspection or revoke store unavailable | Fail-open/closed matches policy |
| Expiry | Expired token | Rejected even without revoke record |

### 14.2. Measuring Revocation Time

Record at least these milestones:

- Time revocation request is received.
- Time authorization server updates state.
- Time event is emitted.
- Time each resource server receives the event.
- Time tokens begin being rejected in each region.

Compute actual revocation latency and compare against SLAs. Checking solely that the revocation endpoint returns HTTP success is insufficient.

### 14.3. Non-Disruptive Testing

Execute with test tokens, users, clients, and tenants. Never use production tokens or revoke real credentials without approval and a recovery plan.

## 15. Monitoring and Responding to Exposed Tokens

When a token shows signs of exposure, act quickly yet within scope:

1. Identify token type, issuer, subject, client, audience, scope, and lifetime.
2. Locate related sessions or token families.
3. Revoke refresh tokens and credentials capable of minting new tokens.
4. Revoke access tokens or add token IDs to denylists if supported.
5. Revoke sessions and credentials on involved clients or devices.
6. Inspect resource server logs for activity after suspected exposure time.
7. Assess data and actions accessible by the token.
8. If client secrets or signing keys were exposed, assess broader impact and rotate/revoke.
9. Detect new tokens or sessions spawned from the compromised credential.
10. Confirm revocation state across regions and preserve evidence.

### 15.1. Logs and Data to Retain

Record:

- Token ID or reference hash.
- Subject, client ID, issuer, and audience.
- Scopes or permission groups in loggable form.
- Issuance, expiration, and revocation timestamps.
- Actor requesting revocation and reason.
- Related token family/session/device.
- Distribution status to resource servers.
- Post-revocation rejected request outcomes.

Never log raw bearer tokens, refresh tokens, authorization codes, private keys, or client secrets. When investigating an exposed token, use identifiers or securely generated hashes.

### 15.2. Metrics to Track

- Median and high-percentile latency to revoke tokens across all regions.
- Percentage of revoke events processed successfully.
- Count of tokens or sessions remaining active after user lock.
- Count of detected refresh token reuse events.
- Count of client credentials or signing keys requiring emergency revocation.
- Percentage of resource servers enforcing proper status checks.
- Introspection and denylist lookup error counts.
- Count and duration of fail-open exceptions.

## 16. Common Mistakes

- **Assuming JWTs can be revoked automatically:** valid signatures continue to be accepted until expiry without state checks.
- **Revoking only access tokens:** valid refresh tokens can mint new tokens.
- **Deleting tokens only on the client:** stolen copies can still be used.
- **Confusing logout with system-wide revocation:** IdP sessions, app sessions, and API tokens have separate lifecycles.
- **Caching state too long:** resource servers keep accepting revoked tokens.
- **Failing to synchronize across regions:** one API rejects while another still accepts.
- **Ignoring refresh token reuse:** old tokens are reused while the family remains active.
- **Storing raw tokens in logs or tickets:** creates extra places exposing credentials.
- **Using key rotation as per-token revocation:** changing keys has broad blast radius yet does not invalidate tokens while the old key remains trusted.
- **Skipping verification at resource servers:** relying solely on the authorization server response.
- **Leaving fail-open/fail-closed undefined:** actual behavior during revoke-store outages may differ from expectations.
- **Lacking an owner for revocation:** unclear accountability during emergency revocation.

## 17. Design and Operations Checklist

Before deploying token mechanisms to production, check:

- [ ] Token types, issuers, audiences, subjects, and permissions are clearly defined.
- [ ] Access tokens and refresh tokens have separate lifecycles.
- [ ] Revocation mechanisms suit opaque tokens or JWTs.
- [ ] Refresh tokens are stored securely with rotation considered.
- [ ] Reuse detection and token-family revocation policies exist.
- [ ] Revocation supports token, session, user, client, device, or workload scopes as needed.
- [ ] Resource servers know how to check status and handle caches.
- [ ] Revocation time targets are defined and measured.
- [ ] Revoke events propagate reliably to all regions.
- [ ] Fail-open/fail-closed behavior is decided per risk.
- [ ] Logout handles sessions and credentials per contract.
- [ ] Tokens do not appear in URLs, logs, analytics, or tickets.
- [ ] Clients and workloads store credentials in appropriate vaults.
- [ ] Response procedures exist for exposed tokens, client secrets, or signing keys.
- [ ] Actual revocation testing is performed at resource servers.
- [ ] Inventory lists owners, revocation methods, evidence, and review dates.

## 18. Practical Example: Revoking a Suspected Exposed Refresh Token

Suppose the system detects an account's refresh token being used from an unusual client or location. The workflow can include:

1. Identify subject, client ID, session ID, and token family using safe metadata.
2. Cross-check logs to confirm signs of copied tokens or concurrent use.
3. Revoke the current refresh token or entire family depending on incident confidence.
4. Block the client from using old credentials to mint new tokens.
5. Add related access tokens to the denylist or check centralized state if supported.
6. Emit revoke events to gateways and resource servers.
7. Revoke the involved device's session and require user re-authentication on valid devices.
8. Audit requests made with the token after the suspected exposure timestamp.
9. Confirm the token is rejected across all regions within target time.
10. Document root cause, scope, actions, owner, and completion evidence.

If the system uses only long-lived self-verifying JWTs, revoking the refresh token alone does not block already-issued access tokens. In that case, apply supplemental state checks or wait for access token expiry while enforcing other mitigations.

## 19. Self-Check

1. How does token revocation differ from token expiration?
2. Why does revoking a refresh token not necessarily invalidate an active JWT access token immediately?
3. How do revocation options differ between opaque tokens and JWTs?
4. How do token families and refresh token rotation help detect reuse?
5. Why can introspection caching delay revocation effectiveness?
6. When a user is locked, which sessions and credentials must be handled?
7. Why must revocation status be verified directly at resource servers?

Token revocation terminates access rights before tokens expire, yet effectiveness depends on how tokens are verified and how revocation state is distributed. A sound design manages access tokens, refresh tokens, and sessions separately; supports scoped revocation; protects tokens on clients; measures latency across all resource servers; and maintains incident response procedures for exposed credentials. When inventories, owners, and evidence are maintained, organizations can bound both the duration and scope of token abuse.
