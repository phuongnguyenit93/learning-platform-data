# Responding to Exposed Tokens, Secrets, or Signing Keys

## Lesson Objectives

After this lesson, learners can classify credential exposure incidents in OAuth 2.0/OpenID Connect (OIDC) systems; determine the blast radius of exposed access tokens, refresh tokens, ID tokens, session cookies, client secrets, DPoP keys, and private signing keys; prioritize isolating and revoking the right credential types; coordinate key replacement, JWKS refreshes, and session invalidation; preserve evidence; and execute controlled service recovery and post-incident reviews.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 for authorization from OpenID Connect for authentication, covers authorization codes, PKCE, scopes, access tokens, and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses across web, mobile, and service applications. This lesson covers protocol-level OAuth2/OIDC operations and incident response, independent of Java, Spring, or Spring Security.

## Why Classify Credentials Before Responding?

“Token exposure” is not a single uniform incident. An exposed access token can permit API calls within its audience, scope, and remaining lifetime. An exposed refresh token can mint new access tokens and prolong access. An exposed client secret lets an attacker impersonate a confidential client at the token endpoint. An exposed issuer private signing key undermines trust in every JWT signed with that key.

An imprecise response can prolong the incident or cause unnecessary outages. For example, deleting an access token from logs does not revoke copied refresh tokens; removing a public key from one JWKS replica does not ensure every verifier stops trusting it; rotating a client secret does not automatically invalidate already issued access tokens.

Upon detection, immediately answer four questions:

1. **What type of credential was exposed?** A user token, workload token, client credential, session cookie, or signing key?
2. **Who can use it?** One user, one client, one tenant, one API, or the entire issuer?
3. **Where and until when does the credential remain valid?** Token TTL, refresh grant, session store, JWKS caches, and which replicas still trust the key?
4. **Which actions block continued misuse?** Revoking tokens/grants, invalidating sessions, rotating secrets/keys, blocking a `kid`, revoking permissions, or isolating workloads?

Do not wait until every answer is complete before starting containment. Execute the least destructive risk-reduction steps right away while continuing investigation and expanding scope as evidence emerges.

## Classifying Exposed Artifacts

| Artifact Type | Potential Abuse | Scope to Assess |
|---|---|---|
| Authorization code | Can be exchanged for tokens if still valid and attacker satisfies constraints. | Client, redirect URI, PKCE verifier, code lifetime, and consumption state. |
| Access token | Calls resource servers wherever the token remains accepted. | Issuer, audience, scope, subject/actor, tenant, expiry, token binding, and accessed APIs. |
| Refresh token | Obtains fresh access tokens or extends grants per policy. | Token family, rotation, reuse detection, client, subject, consent, and device. |
| ID token | Authentication assertion containing claims; can be abused if a client accepts replays or misvalidates context. | Issuer, audience, `nonce`, expiry, RP sessions, and exposure location. |
| Session cookie | Enables hijacking an RP session without re-logging in. | Session store, cookie scope, device, user, and detection time. |
| Client secret | Lets an attacker authenticate as the confidential client. | Client ID, allowed grants, resources, tenant, secret version, and issued tokens. |
| OP private signing key | Enables forging arbitrary JWTs as the legitimate issuer. | `kid`, issuer, algorithm, token types, verifiers, JWKS caches, and exposure window. |
| DPoP private key | Enables minting proofs demonstrating possession for bound tokens. | Key thumbprint, `cnf` tokens, client/device, and unexpired bound tokens. |
| mTLS client private key/certificate | Enables impersonating a client or workload on certificate-bound connections. | Certificate identity, client registration, certificate chain, endpoints, and token bindings. |
| Recovery codes / MFA secrets | Can bypass or weaken step-up/secondary authentication. | Account, authentication factors, recovery state, and subsequent sessions. |

Classify based on the actual credential exposed, not just filenames or discovery locations. A single dump may expose multiple secret types simultaneously.

## Response Principles

### Protect Users and Systems First

Prioritize blocking unauthorized access, curbing attacker privileges, and safeguarding threatened data. If a workload is compromised, isolating the workload or cutting its permissions may matter more than rotating a secret alone.

### Revoke at the Right Scope

Revoke the exposed credential plus any derived credentials already issued. If a refresh token leaked, assess newly issued access tokens from that token family. If a signing key leaked, evaluate every JWT signed with that key during the exposure window.

### Preserve Evidence

Never wipe logs, pipeline artifacts, images, objects, or audit records solely to “scrub secrets.” Restrict access and preserve forensic copies under procedure while blocking further credential use.

### Keep Secrets Out of Incident Channels

Tickets, chat messages, emails, screenshots, and reports should reference fingerprints, token IDs, `kid`, client IDs, issuers, timestamps, and internal references. Never paste raw access tokens, refresh tokens, client secrets, or private keys into tickets.

### Distinguish Containment from Recovery

Containment stops ongoing misuse of exposed credentials. Recovery restores services and issues fresh trusted credentials. Never close an incident merely because a secret was rotated; verify the old credential is genuinely rejected everywhere.

## General Incident Response Workflow

```mermaid
flowchart TD
    A[Detect exposed credential] --> B[Classify credential and exposure source]
    B --> C[Assess scope, issuer, client, users, and APIs]
    C --> D[Containment: isolate, revoke, disable, or block]
    D --> E[Preserve logs and forensic evidence]
    E --> F[Rotate credentials/keys and update verifiers]
    F --> G[Verify old tokens/sessions are rejected]
    G --> H[Restore service and heighten monitoring]
    H --> I[Notify stakeholders, postmortem, and fix root cause]
```

Steps can proceed in parallel across teams—for instance, IAM revoking refresh tokens while platform isolates workloads and operations preserves logs. Assign an incident commander or coordinator to avoid conflicting changes.

## Phase 1: Detection and Triage

Detection sources include secret scanners, Git repository alerts, tokens found in logs, vendor notifications, anomalous API behavior, compromised endpoints, or user reports.

Record at minimum:

- Detection time and estimated exposure window.
- Credential type, issuer, client ID, tenant, `kid`, or key fingerprint if known.
- Exposure source: repository, CI/CD, logs, crash reports, browser storage, personal devices, backups, or workloads.
- Who had access to that source and whether it remains public.
- Whether the credential is still valid; if unknown, assume it is exploitable until proven otherwise.
- Potentially affected systems, users, APIs, and data.
- Containment actions already taken and their owners.

Never test or replay a leaked token against a real account just to “see if it still works” if doing so creates extra unauthorized access or alters evidence. Rely on authorization server state, audit logs, and approved testing scopes.

## Phase 2: Containment by Credential Type

### Exposed Access Token

Actions:

1. Identify issuer, subject/client, audience, scopes, expiry, and token binding from securely stored records.
2. Identify APIs that accepted the token and search audit logs for anomalous calls.
3. If the authorization server supports revoking that token, submit a revocation request to the proper endpoint with client authentication.
4. For self-contained JWT access tokens, verify whether resource servers check revocation/introspection, denylists, or revocation events, or only verify signatures and expiration.
5. Where needed, block the token/`jti`/session/grant at the gateway or resource server per design; scope denylists by issuer and token profile.
6. Revoke linked refresh tokens if an attacker could mint new tokens.
7. If scopes are broad or sensitive data was accessed, assess invalidating sessions and reissuing tokens for affected users/clients.

Calling the revocation endpoint may not make every resource server immediately reject an issued JWT. Self-contained tokens can remain accepted until `exp` unless APIs enforce live status checks or supplementary blocks. Verify actual behavior across every API.

### Exposed Refresh Token

Actions:

1. Identify subject, client, tenant, token family, and linked device/session.
2. Revoke the refresh token or grant per authorization server capabilities.
3. If rotation is enabled, check reuse detection logs and token exchanges occurring after exposure.
4. Consider revoking the entire token family if you cannot confirm which tokens remain uncompromised.
5. Assess recently issued access tokens and revoke/block them where supported.
6. Force users or workloads through a new authorization flow when necessary.
7. If leaked from a device, assess the device/session and wipe local credentials via device management controls.

Never delete a refresh token only from the app database while ignoring server-side state at the authorization server. If the server still honors the token, attackers can keep refreshing.

### Exposed Session Cookie or Session ID

Actions:

1. Invalidate the server-side session record; delete or mark the session ID revoked.
2. If sessions replicate across nodes, confirm invalidation propagates to every session store replica.
3. Clear cookies client-side when an interactive channel exists, without treating cookie deletion as sole containment.
4. Identify the owning account, its privileges, and any anomalous actions.
5. If account takeover is indicated, revoke refresh tokens/grants and require reauthentication per policy.
6. If a cookie signing or session encryption key leaked, assess all sessions/tokens protected by that key and rotate it under a separate plan.

Server-side session invalidation is the essential step. A copied cookie can always be replayed while the session store still treats that session ID as valid.

### Exposed Client Secret

Actions:

1. Identify client ID, secret version, environment, permitted grants, and accessible resources.
2. Generate a new credential via the secret manager or approved credential workflow.
3. Update workloads/clients to use the new credential and verify normal operation.
4. Disable the old secret at the authorization server; if overlap is supported, restrict it to a brief controlled transition window.
5. Audit token endpoint requests, client authentication events, and API calls during the exposure window.
6. Revoke linked grants/tokens if policy or evidence indicates attacker use of the client credential.
7. Scrub the secret from repositories, build artifacts, and logs under a cleanup workflow that preserves evidence; rotate any copies sharing the same origin.

Changing a client secret does not automatically revoke already issued access tokens. Assess existing tokens and grants separately.

### Exposed Issuer Private Signing Key

This is a broad-impact incident because an attacker can forge arbitrary JWTs carrying any issuer and claims accepted by verifiers.

Emergency actions:

1. Identify issuer, `kid`, algorithm, key fingerprint, exposure timestamp, and all environments using the key.
2. Isolate the signing source or disable the key in the HSM/KMS; audit key access, exports, and copies.
3. Generate a new key pair in the HSM/KMS or equivalent protected store; never reuse any compromised private key.
4. Publish the new public key via verified JWKS and coordinate verifier updates.
5. Stop signing with the old key and remove the compromised key from trusted key sets under the emergency plan.
6. Notify all dependent resource servers, OIDC clients, gateways, and integration partners.
7. Force-refresh JWKS caches, block the compromised `kid`, or apply emergency deny policies at verifiers.
8. Assess every JWT signed during the exposure window, not only tokens visibly misused.
9. Revoke sessions/grants and require reauthentication if forged tokens could have created sessions or granted access.
10. Regain full control over DNS, Discovery, JWKS, pipelines, and key management before restoring trust in the issuer.

Removing the old key from JWKS is necessary but often insufficient: verifiers may cache old public keys, pin static keys, or delay refreshes. Confirm each verifier cohort has stopped trusting the compromised key. Because mathematical signatures on JWTs signed with the leaked key remain valid, verifiers need explicit policies rejecting by key identity or incident status.

### Exposed DPoP or mTLS Private Key

If a DPoP private key leaks, an attacker can mint proofs for tokens bound to that public key. You must:

- Identify the key thumbprint and tokens holding matching `cnf.jkt`.
- Revoke linked tokens/grants or sessions per provider capabilities.
- Generate a fresh key pair in secure storage.
- Require a new authorization/token flow so tokens bind to the new key; never manually rewrite `cnf` claims.
- Identify affected devices/workloads and purge the old key from storage.

If an mTLS client private key or certificate leaks, revoke/disable the certificate per PKI and client registration, issue a replacement certificate, update trust stores, and audit tokens/client authentications made with the old certificate. If access tokens are sender-constrained to that certificate, verify resource servers immediately reject the revoked certificate.

## Phase 3: Preserving Evidence and Scoping Impact

After initial containment, preserve evidence to determine what the attacker accessed. Sources include:

- Authorization server audits: token issuance, refreshes, revocations, client authentications, and consent changes.
- Resource server/gateway logs: API requests, audiences, scopes, subject/client references, status codes, and timestamps.
- OIDC client logs: login callbacks, session creations, logouts, and token validation results.
- Secret/key management logs: reads, exports, signings, rotations, disablements, and policy edits.
- CI/CD and repositories: commits, builds, artifacts, deployments, secret scans, and actors.
- DNS, TLS, CDN, reverse proxy, and cloud audit logs: routing, certificate, origin, and access-control changes.
- Endpoint/identity telemetry: devices, workload identities, accounts, and administrative actions.

Focus on metadata and references. If an exact copy of the exposed credential must be retained for forensics, store it strictly in an encrypted evidence vault with tight access controls and retention bounds—never copy it into ordinary tickets or chat.

Scope the impact along these dimensions:

| Dimension | Questions |
|---|---|
| Timeline | When could exposure have started, and when was it rotated/revoked? |
| Identities | Which subjects, clients, workloads, tenants, or issuers are involved? |
| Privileges | Which scopes, roles, grants, resources, and audiences could be exercised? |
| Resources | Which APIs, records, tenants, data, or admin operations were accessed? |
| Exposure path | Did the credential appear in repos, logs, artifacts, devices, backups, or third parties? |
| Lateral movement | Could this credential obtain other tokens, secrets, or keys? |
| Persistence | Did an attacker register clients, redirect URIs, keys, sessions, consents, or secondary accounts? |

Never conclude “no unauthorized access occurred” solely because no logs were found. If auditing has blind spots, document those gaps and adopt conservative assumptions.

## Phase 4: Rotation and Recovery by Type

| Exposed Artifact | Primary Containment | Recovery |
|---|---|---|
| Authorization code | Cancel transaction / let code expire; secure callback and verifier. | Start a new authorization flow with fresh `state` and PKCE. |
| Access token | Revoke or block at resource servers/gateways; inspect API usage. | Issue a new token via a valid flow after verifying authorization. |
| Refresh token | Revoke token/family/grant and handle reuse. | Require authorization/reauthentication per policy. |
| Session cookie | Invalidate server-side session and linked cookies. | Establish a new session after required authentication. |
| Client secret | Disable old secret after controlled rollover. | Update new secret in secret manager and workloads. |
| OP signing key | Stop signing, remove compromised key, refresh verifiers, assess signed tokens. | Use new key, update JWKS, and verify all verifiers trust the new key set. |
| DPoP private key | Revoke tokens bound to old key and delete key from device/workload. | Generate new key and issue newly bound tokens. |
| mTLS private key/certificate | Revoke certificate and disable old client credentials. | Issue new certificate, update client and trust store. |

Never restore service by temporarily relaxing issuer, audience, scope, or signature verification. If safe verification is not yet restored, restrict or pause affected functionality.

## Verifying Old Credentials Are Truly Rejected

After revoking or rotating, verify rejection from the verifier/resource server side rather than trusting an admin UI alone:

- Old refresh tokens can no longer mint new tokens.
- Revoked access tokens are rejected per designed revocation/blocking controls; if self-contained JWTs remain unexpired, document precisely where they might still be accepted.
- Old session IDs/cookies no longer open RP sessions.
- Old client secrets fail authentication at the token endpoint.
- Compromised keys can no longer sign, and verifiers stop trusting them after cache refreshes.
- Old DPoP/mTLS keys no longer satisfy sender constraints on new tokens.
- No replicas, regions, offline verifiers, or integration partners retain old configs unnotified.

Verify using test accounts/test credentials or audit states rather than replaying real secrets in uncontrolled environments. Record timestamps, tested verifiers/endpoints, and pass/fail evidence.

## Handling Self-Contained Tokens and Verifier Caches

JWT access tokens are typically verified offline using public keys, so authorization server revocation may not propagate instantaneously to resource servers. Operational controls include:

- Short access token TTLs to bound usage windows.
- Introspection or centralized state checks where architecture demands.
- `jti` or token/session reference denylists for emergencies, with explicit TTLs and namespaces.
- Blocking keys by issuer + `kid` when a signing key is compromised.
- Gateway policies to reject affected tokens, issuers, or keys.
- Pushing revocation events or cache invalidations to verifiers.

Never use `kid` alone as a global blocklist key; `kid` is meaningful only within an issuer/JWKS scope. Never flush all JWKS caches without a plan to fetch valid replacement keys, as that can trigger broad verification outages.

## Stakeholder Notification and Coordination

OAuth/OIDC incidents often span Identity Providers, API teams, platform/DevOps, security operations, privacy/legal, customer support, and integration partners.

Notifications should specify:

- Affected issuers, clients, tenants, and resources.
- Exposed credential type and estimated exposure window.
- Actions taken: revoke, disable, rotate, block, invalidate.
- Which verifiers/partners must update or refresh caches.
- User impact: forced logouts, re-logins, MFA, or re-consent.
- How to validate new credentials and estimated completion time.
- Communication channels and incident coordinator.

Never include tokens, secrets, or private keys in notifications. When personal data is accessed or leaked, coordinate with privacy/legal teams to assess regulatory/contractual notification duties under applicable rules; never draw legal conclusions without complete facts.

## Heightened Post-Recovery Monitoring

Post-incident, monitor closely for:

- Refresh token reuse, anomalous refreshes, or token issuance spikes.
- Client authentication failures or attempts using old secrets/certificates.
- API requests from unusual IPs, devices, tenants, or workloads.
- Tokens with unexpected `iss`, `aud`, `kid`, scopes, or actor contexts.
- Unknown `kid`, invalid signatures, and unusual JWKS fetches.
- Logins/session creations immediately following session revocations.
- Unplanned changes to client registrations, redirect URIs, consents, grants, or signing keys.
- Access attempts using old credentials after revocation/rotation cutoffs.

Size the monitoring window to risk level and credential TTLs. Do not silence alerts prematurely simply because services look green.

## Example: Refresh Token Appearing in Logs

Operations discovers reverse proxy debug logs capturing query strings/bodies with refresh tokens. Logs were shipped to a centralized platform accessible to many teams.

Response workflow:

1. Fix or disable debug logging to stop recording new credentials; preserve relevant log slices in an access-restricted evidence store.
2. Identify issuers, clients, tenants, subjects, and the exact exposure timeframe without pasting tokens into tickets.
3. Instruct the authorization server to revoke affected refresh tokens or token families; inspect rotation/reuse events.
4. Assess access tokens minted from those refresh tokens during exposure and check API access.
5. Force affected sessions/users to reauthorize if required by policy.
6. Restrict log access, apply redaction, and check copies, exports, and backups under evidence/retention rules.
7. Scan for other pipelines with similar configs, fix logging pipelines, and add secret scanning.
8. Verify old refresh tokens are rejected and monitor post-incident for reuse.

Deleting logs from one dashboard does not eliminate copies in archives, exports, backups, or downstream systems. Map all replication paths and apply appropriate access controls or deletions while preserving needed evidence.

## Example: Exposed OP Private Signing Key

An issuer's private JWT signing key is discovered inside a widely downloadable build artifact. An attacker may have copied it before removal.

Response workflow:

1. Identify `kid`, key fingerprint, algorithm, issuer, and every token type signed by that key.
2. Quarantine the build artifact and lock down publishing access; preserve forensic evidence.
3. Disable the key in the HSM/KMS or signing service and halt token issuance under it.
4. Generate a fresh key inside the protected boundary and publish the new public key via trusted JWKS.
5. Coordinate all verifiers to refresh JWKS, block the old issuer/key identity, and confirm caches/replicas updated.
6. Assess forged tokens that could have been minted during exposure and inspect accepted sessions/API calls.
7. Revoke sessions/grants, enforce reauthentication, or block affected permissions.
8. Audit pipelines, images, backups, HSM/KMS access, and other private keys that may share exposure.
9. Restore normal trust only after Discovery/JWKS origins, key management, and all verifiers are verified clean.

Never merely delete the public key from JWKS and declare victory. Verifiers may retain cached keys, and forged tokens may have already established sessions or triggered irreversible actions.

## Common Incident Response Mistakes

| Mistake | Consequence | Correct Action |
|---|---|---|
| Only deleting tokens from logs | Attackers keep copies and continue using them. | Revoke/block credentials and investigate derived tokens. |
| Only rotating client secrets | Already issued access tokens may stay valid. | Assess and revoke linked tokens and grants separately. |
| Only clearing browser cookies | Server-side sessions may remain active. | Invalidate session stores and synchronize replicas. |
| Assuming JWT revocation is instant everywhere | Offline resource servers may still accept JWTs. | Verify revocation propagation, TTLs, denylists/introspection. |
| Removing JWKS key without refreshing verifiers | Stale key caches still verify forged tokens. | Coordinate cache invalidation and block keys across all verifiers. |
| Rotating keys without fixing the leak source | Attackers steal new keys or re-compromise signing. | Secure control planes, HSM/KMS, pipelines, and access first. |
| Retrying all token endpoint errors | Can cause duplicate calls, lockouts, or erratic state. | Classify errors, bound retries, and handle indeterminate timeouts properly. |
| Pasting secrets into incident tickets | Expands the set of users and systems exposed to secrets. | Use fingerprints/references and controlled evidence vaults. |
| Destroying evidence right on rotation | Loses ability to scope impact and root cause. | Preserve logs/artifacts under forensic procedures. |
| Recovering by disabling token verification | Opens the door to identity and privilege forgery. | Restrict features until the trust chain is restored. |

## Incident Response Checklist

- Have exposed tokens, secrets, cookies, or keys been accurately classified?
- Have issuer, tenant, client, subject, audience, scopes, and exposure window been identified?
- Has the leak source been stopped and compromised workloads/accounts/infrastructure isolated?
- Have old credentials been revoked or disabled at authoritative systems?
- Have tokens, grants, and sessions derived from the credential been assessed?
- If a signing key leaked, have keys been rotated and all verifiers/caches updated?
- Have logs, audits, artifacts, and evidence been preserved without spreading secrets further?
- Has actual rejection of old credentials been verified?
- Have dependent APIs, clients, partners, and ops teams been notified?
- Have data impact and notification obligations been evaluated with privacy/legal?
- Is heightened post-recovery monitoring active?
- Have root cause and preventive actions been documented?

## Self-Check

1. Why must you distinguish access tokens, refresh tokens, client secrets, and private signing keys before responding?
2. If a JWT access token leaks and resource servers verify offline only, how can revocation be constrained?
3. When a refresh token leaks, why evaluate the token family and previously issued access tokens?
4. Does rotating a client secret automatically invalidate old access tokens? Explain.
5. Why can a compromised private signing key affect every verifier trusting the issuer?
6. Why is deleting a key from JWKS insufficient if verifiers still cache old public keys?
7. When a DPoP private key leaks, how should tokens containing `cnf.jkt` be handled?
8. Which evidence should be preserved when credentials surface in CI/CD or logs?
9. Why must raw tokens and secrets never be pasted into incident tickets?
10. Which conditions must be verified before declaring a system safely recovered?

Responding to exposed tokens, secrets, or signing keys starts with classifying the credential and scoping the affected trust boundary. Revoke the right tokens/grants/sessions, rotate secrets or keys, update every verifier, and confirm old credentials are rejected—while preserving evidence, coordinating notifications, and heightening monitoring. Recovery is complete only once the leak vector is closed and dependent components stop trusting compromised credentials.
