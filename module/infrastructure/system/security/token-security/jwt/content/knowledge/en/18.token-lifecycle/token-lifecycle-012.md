# Incident Response Runbook for Compromised Access or Refresh Tokens

> **Chapter:** Token Lifecycle  
> **Scope:** Security – JSON Web Token (JWT), part of module `SECURITY_TOKEN_SECURITY_JWT`. Applies to systems using access tokens, refresh tokens, and OAuth 2.0 in general, independent of programming language or framework.

## 1. Why Is a Dedicated Response Workflow Necessary?

Access tokens and refresh tokens are credentials that enable their holder to act on behalf of a subject or client. When a token leaks, an attacker can use it within its granted permissions and remaining lifetime.

Severity depends on the token type:

- **Access token:** typically sent to resource servers to access APIs. If it is a self-contained JWT, resource servers can verify it locally without calling the authorization server on each request.
- **Refresh token:** sent to the authorization server to mint new access tokens. It usually lives longer and can sustain access even after the current access token expires.
- **Token family/session:** a chain of refresh tokens linked via rotation or a shared session. Compromising one token may indicate the entire session chain is compromised.
- **Signing key or client credential:** not user tokens themselves, yet exposing them can affect far more tokens or clients.

You cannot simply delete a token from its leak location and declare the incident closed. Copies may already have been harvested, synchronized, or exercised prior to discovery. Containment, revocation, investigation, recovery, and verification must be coordinated.

**Incident response objectives:**

1. Stop unauthorized continued use of the credential.
2. Revoke the right scope without missing related credentials.
3. Preserve necessary evidence without spreading secrets further.
4. Restore legitimate access for users and clients.
5. Verify the root cause of the leak has been remediated.

## 2. Classify the Credential Before Taking Action

Different token types require different revocation actions. Start by identifying the exact leaked credential and its role.

| Credential | Purpose | Exposure Risk | Primary Action |
|---|---|---|---|
| JWT access token | Call resource servers | Holder can call APIs per scope/audience until expiration or block | Revoke `jti`/session/user state, introspection, or equivalent stateful check |
| Opaque access token | Call resource servers | Can be used as a bearer token while active | Revoke at authorization server or introspection state |
| Refresh token | Obtain new access tokens | Sustains access and mints new access tokens | Revoke refresh token, token family, or authorization grant |
| Authorization code | Complete authorization flow | Can be exchanged for tokens if unexpired and unused | Block redemption, inspect PKCE/state, revoke related session/grant |
| Session cookie | Maintain login session | Enables browser session hijacking | Revoke session and rotate session credentials |
| Client secret/private key | Authenticate confidential client | Enables client impersonation or token minting under client permissions | Disable/rotate client credential; audit tokens issued to that client |
| Private signing key | Sign JWTs | Enables minting forged JWTs that verify as issuer tokens | Stop trusting key, rotate, and purge trust caches across all resource servers |

Before revoking, identify which of the following the token belongs to:

- Issuer.
- Subject or client.
- Audience/resource servers.
- Scopes/roles.
- Issuance and expiration timestamps.
- Session or token family.
- Sender constraints such as mTLS or DPoP, if any.

Trust claims only after verifying the token inside a trusted investigative environment. For an unverified token, `iss`, `sub`, `aud`, and `jti` inside it are merely sender-supplied data.

## 3. Indicators of Token Leakage or Abuse

Incidents can be surfaced by users, monitoring systems, or third parties.

### 3.1. User and Operational Indicators

- Users report requests or transactions they did not initiate.
- Tokens appear in URLs, browser history, screenshots, tickets, chats, or logs.
- Refresh tokens are used from unusual devices, network addresses, or locations.
- An older refresh token is reused after rotation already minted a newer one.
- Access tokens are used outside normal time windows or behavioral patterns.
- APIs receive requests carrying the same token from unrelated origins.
- Tokens are discovered in repositories, build artifacts, backups, or telemetry systems.
- Third parties notify that credential data was accessed.

### 3.2. Telemetry Indicators

Monitor signals such as:

| Signal | What to Examine |
|---|---|
| Same `jti` appearing from distinct clients/networks | Token may have been copied or shared without authorization. |
| Refresh token reuse post-rotation | Possible replay or two parties using a superseded token. |
| Sudden spike in requests with sensitive scopes | Possible privilege abuse using a leaked token. |
| Login/refresh from a new device | Legitimate activity or session hijack indicator. |
| Token used after user logout | Check revocation propagation and caching. |
| Multiple verification errors preceding a successful request | Possible probing of tokens, key IDs, or validation settings. |
| Token used from hosts absent from client inventory | Check credential leakage and client identity. |

Never conclude a token was stolen solely from a single changed IP address. NAT, VPNs, roaming, and mobile networks legitimately change IPs. Correlate multiple signals, privilege levels, and behavior.

### 3.3. Recording Timestamps

Incident records should capture at least:

- Discovery timestamp.
- Estimated leak start timestamp.
- Token issuance and expiration timestamps.
- Last known legitimate use timestamp.
- Timestamp when revocation was requested and when all resource servers confirmed enforcement.
- A consistent timezone—prefer UTC across logs and timelines.

Discovery time is rarely when exposure actually began.

## 4. Response Principles

### 4.1. Contain First, Investigate in Parallel

If reasonable evidence shows a token could still be used, prioritize blocking abuse. Never delay revocation just to finish root-cause analysis.

Still, preserve non-secret metadata and evidence before related records are rotated or purged. Record fingerprints, issuer, verified subject, `jti`, audience, scopes, timestamps, and correlation IDs rather than pasting raw tokens into incident tickets.

### 4.2. Revoke the Narrowest Scope That Safely Protects

Choose the right blast radius:

- Single token: revoke by `jti`.
- Single session/device: revoke session or `sid`.
- Single subject: disable account or bump security/token version.
- Token family/grant: revoke the refresh token family or authorization grant.
- Single client: disable client or rotate client credentials.
- Single signing key: remove key from trust sets when the key itself is compromised.
- Entire tenant/system: use only when impact genuinely spans that scope.

Too narrow leaves related tokens active; too broad disrupts unaffected services and users. Base scope on evidence and the threat model.

### 4.3. Do Not Spread Tokens During Handling

- Never paste raw tokens into chat, email, tickets, or reports.
- Never send tokens to support staff "to check."
- Never capture tokens in command history or shell transcripts.
- Never take screenshots displaying tokens.
- Never pass tokens via query strings into internal tools.
- Never manually replay suspected leaked tokens against production APIs.

To reference a token, use verified `jti`, or an HMAC fingerprint computed with a key dedicated to incident correlation. Never treat hashes/fingerprints as proof of token validity.

## 5. Overall Response Workflow

~~~mermaid
flowchart TD
    A["Detect or receive report of leaked token"] --> B["Classify credential and scope"]
    B --> C["Assess usability exposure"]
    C --> D["Contain: revoke/block/disable per scope"]
    D --> E["Propagate revocation state to resource servers"]
    E --> F["Verify old tokens are rejected"]
    F --> G["Investigate logs and leak vector"]
    G --> H["Remediate leak vector and related credentials"]
    H --> I["Re-issue credentials and restore access"]
    I --> J["Monitor, audit, and close incident"]
~~~

Steps can run concurrently when needed. For instance, operations revokes tokens while security preserves logs and app teams patch the code logging tokens into URLs.

## 6. Responding to a Compromised Access Token

### 6.1. Assessing Usability

Gather verified metadata:

- `iss`, `sub`, `aud`, `jti`.
- `iat`, `nbf`, `exp`.
- Scopes/roles and API sensitivity.
- Session ID or token version if included by the profile.
- Recipient client and issuance source.
- Whether the token is sender-constrained or a pure bearer token.

Assess whether the token remains unexpired, whether its audience grants access to critical resources, and whether evidence shows unauthorized use.

### 6.2. Blocking Specific Tokens

Because self-contained JWT access tokens verify locally at resource servers, servers will not learn of revocation without a stateful mechanism.

Options:

- Add `(iss, jti)` to a denylist.
- Revoke the session ID if session-bound.
- Increment the subject's token/security version to invalidate all older tokens.
- Disable the account/client if incident scope warrants it.
- Use introspection or centralized active-status checks where supported by resource servers.
- Wait for `exp` only when risk allows and early revocation is unnecessary.

Denylists must take effect across all resource servers accepting the token. Updating only one instance does not achieve system-wide containment.

### 6.3. Evaluate the Issuing Refresh Token

When an access token leaks, assess whether the refresh token/session that minted it remains safe.

- If only the access token leaked from an isolated log line, revoking just that access token while keeping the session may suffice absent signs of broader compromise.
- If the refresh token, session cookie, or device also leaked, revoke the entire session/token family.
- If refresh token reuse or suspicious activity appears, assume broader compromise and audit all tokens issued in that session.

### 6.4. Restricting Privileges During Investigation

If you cannot pinpoint exactly which tokens leaked, temporarily:

- Disable involved subjects or clients.
- Temporarily block high-risk scopes/actions.
- Require re-authentication or MFA.
- Shorten new token lifetimes.
- Increase monitoring on sensitive endpoints.

Temporary controls need explicit owners and review dates so they do not harden into permanent privilege changes.

## 7. Responding to a Compromised Refresh Token

Refresh tokens carry elevated risk because they mint new access tokens. A leaked refresh token can sustain prolonged access, especially without rotation, sender constraints, or reuse detection.

### 7.1. Revoking Refresh Tokens

- Call the token revocation endpoint or equivalent revocation action at the authorization server.
- Identify the associated authorization grant and token family.
- Revoke replacement refresh tokens in the same family if rotated.
- Per policy, revoke access tokens issued under the same grant.
- Block the refresh token from minting further access tokens.
- Require user re-authentication if the session can no longer be trusted.

RFC 7009 defines OAuth 2.0 Token Revocation. When revoking a refresh token, authorization servers are recommended to also revoke access tokens based on the same grant. Still, this does not ensure offline-verifying JWT resource servers immediately learn the new state. State propagation or active access-token blocking remains necessary.

### 7.2. Rotation and Reuse Detection

Under refresh token rotation:

1. Client submits the current refresh token.
2. Authorization server issues a new refresh token.
3. The old refresh token is invalidated.
4. If the old token is submitted again, it signals cloning or improper concurrent client use.
5. The authorization server can revoke the token family and require re-authentication.

When reuse is detected, never merely reject the old token while keeping the chain issuing new ones. Identify the affected family/session and invalidate active tokens in that family per policy.

Also guard against false positives from concurrent client refreshes, post-timeout retries, and race conditions. Clients and authorization servers must adhere to the rotation protocol, serialize refresh calls, and determine request outcomes accurately before retrying.

### 7.3. If a Refresh Token Leaked Without Observed Reuse

Absence of reuse events does not prove nobody stole the token. An attacker may not have used it yet, or may have used it during an unlogged gap.

If unauthorized parties could have accessed the token, revoke the token/family per scope, audit issued access tokens, and close the leak vector.

## 8. Distinguishing Token Leaks From Signing Key or Client Credential Leaks

This boundary is vital for choosing the right response.

| Incident | Primary Action | What Not to Do |
|---|---|---|
| Single access token leaked | Revoke token/session/subject per scope | Rotate signing keys if the key itself did not leak |
| Single refresh token leaked | Revoke token family/grant and evaluate related access tokens | Simply wait for the refresh token to expire |
| Client secret leaked | Disable or rotate client credential; audit tokens acquired by the client | Revoke only one observed access token while the client remains impersonated |
| Private signing key leaked | Stop signing with key, drop from trust sets, rotate, and purge caches | Simply add a few `jti` values to a denylist while still trusting the key |
| Recipient JWE encryption key leaked | Replace key, assess exposed ciphertexts/plaintexts, rotate key distribution | Treat it as a single-token incident |
| Session cookie leaked | Revoke session and related credentials | Only delete the browser cookie without server-side revocation |

### 8.1. When a Private Signing Key Leaks

If a private signing key is compromised, attackers can forge valid JWT signatures under that key. You must:

1. Stop signing new tokens with the compromised key.
2. Remove the key from resource servers' trusted key sets or mark it revoked.
3. Mint a new key and distribute the public key through trusted channels.
4. Purge or refresh JWKS/trust caches across all resource servers.
5. Determine the window during which the key may have been abused.
6. Investigate forged tokens and actions performed.
7. Force re-authentication / grant revocation as needed.

Removing a key from JWKS alone leaves resource servers with cached old keys still accepting forged tokens until caches expire.

### 8.2. When Client Credentials Leak

If a confidential client secret or private key leaks, attackers can impersonate the client to request tokens. Disable or rotate the credential, inspect grant/client permissions, and audit tokens issued to that client over the exposure window.

Rotating a client secret does not automatically invalidate already issued access tokens. Resource servers still require revocation mechanisms or expiration per policy.

## 9. Preserving Evidence and Investigating

### 9.1. Store Metadata, Never Duplicate Secrets

Incident records should capture:

- Incident ID and correlation ID.
- Affected credential type.
- Verified issuer, subject/client, and audience.
- `jti` or session/token-family identifier if present.
- `iat`, `exp`, discovery time, and revocation time.
- Scopes/roles and involved resource servers.
- Detection source and leak location.
- Revocation and propagation outcomes.
- Suspicious requests and business impact.

Never place raw access tokens, refresh tokens, authorization codes, session cookies, private keys, or CEKs inside routine tickets or investigative logs.

### 9.2. Token Fingerprinting

To correlate a token across systems safely, generate an HMAC fingerprint using a key dedicated to logging/incident response.

- Protect and separate the HMAC key from signing/encryption keys.
- Fingerprints never replace signatures or introspection.
- Never use token hashes as authorization keys without threat analysis.
- Restrict access to fingerprints and the HMAC key.
- Never emit high-cardinality metric labels from fingerprints.

### 9.3. Tracing the Leak Vector

Check potential credential-capture locations:

- URLs, browser history, referrers, and redirects.
- Reverse proxies, CDNs, WAFs, API gateways, and access logs.
- Application debug logs, exceptions, and audit records.
- APM tools, traces, analytics, crash reports, and session replays.
- Repositories, CI artifacts, build outputs, and support bundles.
- Browser extensions, clipboards, lost devices, or malware.
- Message brokers, queues, caches, database snapshots, and backups.
- Emails, chats, tickets, or shared documents.

Preserve necessary evidence per incident and legal rules. Simultaneously restrict access to files holding tokens, halt new captures, and redact/expire copies per policy once retention ends.

### 9.4. Determining Actions Taken With the Token

Do not stop at finding successful authentication entries. Identify:

- Which resources were accessed.
- What read, write, export, or permission mutations occurred.
- Whether data was downloaded or altered.
- Whether new refresh tokens or sessions were created.
- Whether emails, MFA, passwords, payment destinations, or client configs changed.
- Whether signs of persistence or ongoing token issuance exist.

If business impact occurred, escalate the incident under organizational response procedures.

## 10. Propagating Revocation to All Resource Servers

### 10.1. Why Revoking Only at the Authorization Server Is Not Enough

Self-contained JWT access tokens can be verified locally. Unless resource servers query introspection or check denylists/sessions/versions, they will not automatically learn of revocations at the authorization server.

Define propagation paths clearly:

- Shared denylist or session state.
- Token/security versions.
- Introspection.
- Invalidation events and cache purges.
- Signing key revocation / JWKS refreshes if a key was compromised.

### 10.2. Confirming Propagation

Never declare revocation complete merely because the revoke API returned success.

Verify:

1. Authorization server persisted revoked state.
2. Events or state updates propagated.
3. All regions/clusters/resource servers received the update.
4. Old caches expired or were purged.
5. Old tokens are rejected at every protected endpoint.
6. New tokens are minted only after verifying subject/session status.
7. Monitoring shows zero ongoing acceptance of old tokens.

Timestamp each step to measure revocation propagation time.

### 10.3. Fail-Open and Fail-Closed

When the revocation store or introspection is unreachable:

- Sensitive endpoints such as permission changes, payments, or data exports should generally fail-closed if required state cannot be checked.
- Low-risk endpoints may use a different availability policy, documenting that the revocation window may widen.
- Never let individual resource servers choose inconsistent fallbacks.
- Enforce bounded timeouts and retries; never retry infinitely or silently skip state checks.

## 11. Recovery and Re-Issuing Credentials

Once contained, ensure legitimate users can resume using services safely.

### 11.1. Re-Authentication

Depending on compromise severity:

- Require re-login.
- Require MFA or step-up authentication.
- Inspect new devices and sessions.
- Require password changes if login credentials may have leaked.
- Revoke other sessions if exact scope cannot be determined.
- Verify contact details and account recovery methods.

Do not force password resets for every token leak if there is no evidence the password itself was affected—but always revoke compromised sessions/tokens.

### 11.2. Issuing Fresh Access and Refresh Tokens

- Issue only after verifying current account/client status and permissions.
- Issue least-privilege scopes.
- Use lifetimes aligned with risk level.
- Bind tokens to sessions/clients per profile.
- Consider sender-constrained tokens where supported to reduce copied bearer replay.
- Ensure new refresh tokens belong to a fresh token family/session if the old family was revoked.
- Never reuse tokens or token families flagged as compromised.

### 11.3. Post-Recovery Monitoring

Monitor for a period defined by the incident owner:

- Requests carrying old tokens.
- Refresh token reuse.
- Anomalous logins or MFA events.
- Activity from unfamiliar devices or clients.
- Traffic to sensitive endpoints.
- Propagation failures or stale caches.
- Credentials reappearing in logs/traces after fixes.

## 12. Scenario Playbooks

### 12.1. Access Token Leaked in Logs

1. Restrict log access and stop the logging pipeline from capturing tokens.
2. Safely identify token/subject/audience/scope and expiration.
3. Revoke `jti`/session/user state per scope.
4. Confirm all resource servers observe revocation state.
5. Audit requests using the token after the leak timestamp.
6. Redact or expire copies in logs/archives per policy.
7. Patch loggers, proxy/APM redaction, and add regression tests.

### 12.2. Refresh Token Leaked in Browser or Device

1. Revoke the refresh token and related token family/grant.
2. Revoke affected session/device state.
3. Evaluate access tokens minted from that family.
4. Check for refresh reuse and recent token issuances.
5. Require user re-authentication on a trusted device.
6. Clear the leak source and inspect browser sync, extensions, or telemetry if relevant.
7. Monitor for reuse or anomalous logins.

### 12.3. Refresh Token Reuse Detected

1. Record the token reuse event and tie it to its token family.
2. Revoke active refresh tokens in the family per rotation policy.
3. Evaluate revoking access tokens minted by that family.
4. Block further refreshes and enforce re-authentication.
5. Check client concurrency, retries, and races to separate genuine replay from implementation bugs.
6. Investigate device/session metadata and when the old token was used.
7. Document findings and adjust rotation handling if needed.

### 12.4. Private Signing Key Compromised

1. Halt signing with the compromised key.
2. Remove the key from resource servers' trust sets.
3. Purge JWKS/trust caches and confirm updates across every region.
4. Mint a new key and distribute the public key over trusted channels.
5. Audit all JWTs signed during the key-compromise window.
6. Revoke related sessions/grants/tokens as warranted.
7. Investigate forged tokens and executed actions.

## 13. Response Orchestration Pseudocode

The pseudocode below illustrates a conceptual orchestration flow. Status names and operations depend on the specific system; this is not a library API.

~~~text
function respond_to_token_compromise(incident, services):
    credential = classify_credential(incident.evidence)
    scope = determine_affected_scope(credential, incident)

    preserve_safe_evidence(
        incident_id = incident.id,
        metadata = verified_token_metadata(incident),
        correlation_ids = incident.correlation_ids
    )

    stop_leak_source(incident.source)

    if credential.type == "ACCESS_TOKEN":
        revoke_access_token_or_session(scope)
        invalidate_resource_server_state(scope)

    else if credential.type == "REFRESH_TOKEN":
        revoke_refresh_token_family_or_grant(scope)
        revoke_related_access_tokens_if_supported(scope)
        require_reauthentication(scope.subject)

    else if credential.type == "CLIENT_CREDENTIAL":
        disable_or_rotate_client_credential(scope.client)
        review_tokens_issued_to_client(scope.client)

    else if credential.type == "SIGNING_KEY":
        stop_signing_with_key(scope.key_id)
        remove_key_from_trust_sets(scope.key_id)
        purge_jwks_and_validation_caches(scope.key_id)
        rotate_signing_key()

    verify_old_credentials_are_rejected(scope, services)
    investigate_misuse_and_data_access(incident)
    remediate_leak_source(incident.source)
    restore_access_with_new_credentials(scope)
    monitor_for_replay_and_residual_use(scope)

    return incident_status_and_audit_record()
~~~

In production systems, revocation actions must be idempotent, audited, deadline-bounded, and confirmed. Never mark an incident contained merely because a revocation request was dispatched; verify state reached enforcing components.

## 14. Incident Response Test Matrix

| Case | Expected Result |
|---|---|
| Unexpired access JWT with revoked `jti`. | Resource server rejects token. |
| Access JWT revoked, yet one region holds stale cache. | Test detects propagation gap; revocation not considered complete. |
| Refresh token revoked. | Authorization server refuses to mint new access tokens from it. |
| Old refresh token reused post-rotation. | Token family handled per reuse policy; re-authentication required if needed. |
| Refresh token revoked while old access JWT unexpired. | Access token blocked only if resource server checks revocation/status; never assume refresh revocation blocks offline JWTs. |
| Single session revoked. | Tokens bound to that session rejected; other sessions unaffected if narrow scope intended. |
| User token version incremented. | Tokens with older versions rejected across all version-checking resource servers. |
| Client secret rotated. | Client using old credentials cannot obtain new tokens; existing tokens evaluated separately. |
| Signing key revoked. | Resource servers stop accepting tokens signed by that key once trust caches update. |
| JWKS cache unpurged. | Test catches old tokens still verifying and flags incomplete containment. |
| Token leaked in access logs. | Raw tokens redacted/expired per policy; investigative logs keep only safe metadata. |
| Token leaked in APM traces. | Collectors and archives audited; new traces no longer capture tokens. |
| Token used from anomalous client. | SIEM/monitoring raises alert and records correlation metadata. |
| Revocation store down on sensitive endpoint. | Policy-compliant fail-closed behavior enforced. |
| User re-logs in post-incident. | Fresh credentials issued under current permissions; old token family stays revoked. |

## 15. Incident Closure Checklist

- [ ] Identified leaked credential type and privilege scope.
- [ ] Identified issuer, subject/client, audience, session/token family, and lifetimes.
- [ ] Halted the leak vector so no further copies are generated.
- [ ] Revoked the right token/session/grant/client/key per scope.
- [ ] Handled refresh token family and reuse if applicable.
- [ ] Evaluated access tokens minted from compromised refresh tokens.
- [ ] Confirmed revocation propagation across all resource servers/regions.
- [ ] Audited JWKS/trust caches if a key was compromised.
- [ ] Investigated unauthorized actions and data impact.
- [ ] Preserved necessary evidence without storing raw tokens.
- [ ] Remediated logs, URLs, browsers, proxies, APM, or leak vectors.
- [ ] Re-issued credentials under current permissions with proper authentication.
- [ ] Established post-incident monitoring and ownership.
- [ ] Documented timeline, decisions, exceptions, and lessons learned.

## 16. Self-Check Questions

1. Why does a leaked refresh token often cause longer-lasting impact than an access token?
2. Does revoking a refresh token automatically invalidate all previously issued JWT access tokens?
3. When should you revoke a `jti`, a session, a token family, or an entire signing key?
4. Why can refresh token reuse post-rotation indicate compromise?
5. What measures prevent false positives when clients refresh concurrently or retry after timeouts?
6. Why do self-contained JWTs need extra mechanisms for resource servers to know a token was revoked?
7. When is a token leak actually a client credential or signing key compromise?
8. What metadata can safely go into an incident ticket without duplicating bearer secrets?
9. Why is revocation considered complete only after all resource servers enforce the updated state?
10. What must be verified before re-issuing access tokens and refresh tokens?

## 17. References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): claims such as issuer, subject, audience, expiration, and JWT ID.
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): endpoint for revoking access and refresh tokens, and effects on related tokens in an authorization grant.
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): resource servers checking active token status.
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): refresh token protection, rotation, sender-constrained tokens, and refresh token reuse detection (§4.14).
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): binding access/refresh tokens to client keys to curb stolen-token usage.
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): JWT access token profile and resource server verification requirements.
