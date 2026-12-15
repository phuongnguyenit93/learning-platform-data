# Incident Response for Token Compromise

## 1. Objectives and Scope

Tokens are credentials that carry access authority. When an access token, refresh token, client secret, or private key leaks, an attacker can act under the identity of a legitimate user or workload. Initial signs may include anomalous API requests, a refresh token used from an unfamiliar source, or a client suddenly requesting far more access tokens than usual.

Response must answer four questions:

1. **Which credential leaked?** Access token, refresh token, client secret, private key, mTLS certificate, DPoP key, ID token, session cookie, or the Authorization Server's (AS) JWT signing key?
2. **Who and what scope is affected?** Subject, client/workload, tenant, issuer, audience, scope, resources, and remaining token validity window.
3. **How do we block continued use?** Revoke tokens/grants, disable credentials, block token IDs, rotate keys, isolate workloads, or update policies.
4. **How do we prove recovery?** Confirm old credentials are rejected, new tokens work with proper permissions, resource servers have received revocation state, and audits show no further unauthorized access.

Not all token compromises share the same remediation. Revoking a bearer access token differs from rotating the AS signing key; revoking a refresh token differs from disabling a client secret. Targeting the wrong object can leave attackers active or trigger a wide outage.

This lesson presents an incident response runbook for token compromise in OAuth 2.0/OIDC, covering detection, triage, scoping, revocation, credential rotation, evidence preservation, recovery, and exercises.

## 2. Classifying Credentials and Impact Severity

| Compromised Type | What Can Attackers Do? | Priority Action |
| --- | --- | --- |
| **Bearer access token** | Call resource servers within active audience/scope | Revoke token if supported; denylist token ID/fingerprint or block by state; audit requests executed |
| **Refresh token** | Mint new access tokens within grant/client limits | Revoke refresh token or token family/grant; force re-auth/re-authorization as needed |
| **Client secret** | Impersonate client to request new access tokens | Disable/rotate secret, lock down client, audit tokens issued with that credential |
| **Private key for `private_key_jwt`** | Sign client assertions to authenticate to the AS | Revoke corresponding public key/client credential, register new key, investigate assertions/issuances |
| **mTLS certificate or private key** | Impersonate workload/client; use certificate-bound tokens if key is held | Revoke certificate, update trust/CRL/OCSP per architecture, replace keys, assess bound tokens |
| **DPoP private key** | Produce proofs-of-possession for tokens bound to that key | Revoke/replace bound tokens, invalidate key, inspect proof replay |
| **AS signing private key** | Forge JWTs trusted by many resource servers | Severe wide-impact incident: pull key from trust, issue new key, coordinate resource servers, assess affected JWTs |
| **ID token** | Spoof authentication result to OIDC clients if misused or session remains active | Handle login session and client per OIDC; never treat ID tokens as API access tokens |
| **Session cookie** | Hijack browser login session | Revoke session, execute logout/back-channel logout as supported, rotate related credentials, check refresh tokens |
| **Opaque token** | Access resource servers while AS/introspection still reports active | Revoke at AS, inspect introspection/caches and state propagation |

Distinguishing an **OAuth client's private key** from the **AS's token-signing key** is especially critical. A leaked `private_key_jwt` key lets attackers impersonate the client at the token endpoint. A leaked AS JWT signing key lets attackers mint forged tokens accepted by every resource server trusting that issuer. Their blast radius and severity differ dramatically.

## 3. Incident Handling Principles

- **Prioritize halting active abuse:** if attackers are actively calling APIs or executing transactions, isolate the source and revoke related access immediately per approved playbooks.
- **Scope by credential and audience:** revoke the exact tokens/clients/grants/tenants; do not take down an entire issuer without cause.
- **Preserve evidence safely:** retain metadata, request IDs, token fingerprints, token IDs, issuers, audiences, clients, subjects, scopes, and timestamps. Never copy verbatim tokens into tickets, chat, or logs.
- **Do not trust a JWT merely because it decodes:** any claims used in investigations must come from verified tokens or trusted issuance logs.
- **Separate token revocation from credential rotation:** revoking an access token does not invalidate an old client secret; rotating a client secret does not necessarily invalidate already-issued access tokens.
- **Audit already-issued tokens:** after a credential leaks, attackers may have minted tokens before the credential was disabled.
- **Verify execution:** never close an incident merely because a revocation endpoint returned HTTP 200; verify resource servers actually reject the compromised credentials.
- **Narrow privileges during response:** until full scope is confirmed, temporarily restrict audiences/scopes or disable involved workloads based on risk.

## 4. Phased Response Workflow

```mermaid
flowchart TD
    A[Alert / indicator detected] --> B[Triage and classify credential]
    B --> C[Scope subject, client, tenant, audience]
    C --> D[Containment: revoke / disable / isolate]
    D --> E[Eradication: remove leak source and rotate credentials]
    E --> F[Recovery: issue new tokens, verify policy]
    F --> G[Monitor and verify propagation]
    G --> H[Post-incident review]
    D --> I[Preserve evidence]
    I --> E
```

Phases can run in parallel during severe incidents. Evidence preservation must never delay blocking an attacker causing active harm.

| Phase | Objective | Required Output |
| --- | --- | --- |
| **Prepare** | Ready revocation permissions, AS/owner contacts, runbooks, and telemetry | Ability to act fast; clear authority |
| **Detect** | Identify token compromise signals | Alert and initial timeline |
| **Triage** | Classify credential type and scope | Incident scope, severity, owner |
| **Contain** | Stop use of compromised tokens/credentials | Old tokens rejected or workload isolated |
| **Eradicate** | Eliminate leak source; rotate secrets/keys/certs | Clean new credentials; root cause addressed |
| **Recover** | Restore API flows with least privilege | Valid new tokens; business flows working |
| **Monitor** | Watch for replay, issuance, and anomalous requests | Zero abuse signs across watch window |
| **Learn** | Capture lessons and strengthen controls | Action items, owners, and due dates |

## 5. Detection and Signal Collection

### 5.1. Signal Sources

Signals can originate from the AS, API Gateway, resource servers, secret managers, CI/CD, endpoint security, or observability tooling:

- An access token used from an unseen IP, ASN, geography, or workload.
- A service account calling an audience/resource outside normal behavior.
- Sudden spikes in token requests, refresh requests, `invalid_client`, `invalid_grant`, or `invalid_token`.
- The same bearer token appearing simultaneously in architecturally impossible locations.
- An old refresh token reused after rotation.
- A client requesting unusually broad scopes or a new audience.
- Identical token IDs showing replay patterns across requests; distinguish benign retries.
- Secret scanning spotting client secrets/private keys in repositories, artifacts, or logs.
- KMS/HSM logging anomalous signing or decryption activity.
- Resource servers receiving JWTs with unrecognized key identifiers or bad signatures claiming a trusted issuer.
- Users reporting unfamiliar devices, apps, or actions they never performed.

Any single signal does not always prove compromise. NAT, proxies, autoscaling, or retries can shift IPs and request rates. Correlate multiple signals across identity, audience, scope, tenant, and business behavior before concluding.

### 5.2. Metadata to Record

| Metadata | Purpose | Note |
| --- | --- | --- |
| `iss` | Identify issuing source | Trust values only after verification |
| `sub` | Identify principal | May be user or service |
| `client_id` / actor | Identify client/workload | Distinguish subject and actor |
| `aud` | Identify target resource | Helps scope affected APIs |
| `scope` / permission | Assess abusable privileges | Record verified scopes |
| `jti` | Track specific token when supported | Does not replace signature/token verification |
| `tenant_id` | Scope tenant impact | Verified canonical tenant |
| `iat`, `exp`, `nbf` | Establish validity window | Never rely on unverified claims |
| Request/trace ID | Trace request chain | Not a credential |
| Token fingerprint | Correlate events without storing raw tokens | Use HMAC/internal key if needed |
| Credential/key version | Identify secret or key generation | Never log secret/key values |

Never log `Authorization` headers, raw JWTs, refresh tokens, client assertions, or private keys. If a system accidentally logged a token, that log itself becomes a credential exposure: restrict access, apply retention/containment, and assess whether the token was exploited.

## 6. Triage and Blast Radius Assessment

### 6.1. First 15-Minute Questions

1. When did the alert fire? How much earlier might compromise have occurred?
2. What credential type is involved and where is it stored?
3. Is the credential still valid? Can it mint new tokens or call APIs right now?
4. Which subjects, clients, or tenants are impacted?
5. Which audiences and scopes does the token carry? Does it hold write, delete, financial, admin, or sensitive data access?
6. Is it a bearer token or bound via DPoP/mTLS?
7. Are there signs an attacker already used the token, refresh token, or client credential?
8. Which resource servers accept this token, issuer, or client?
9. Can we revoke the specific grant/token/client, or must we rotate broader keys?
10. Who are the incident commander, AS owner, service owner, and security contact?

### 6.2. Risk-Based Severity Tiers

| Level | Example | Response |
| --- | --- | --- |
| **Critical** | AS signing private key leaked; admin/financial token abused; attacker holds broad access | Activate incident commander, isolate and revoke immediately, coordinate all resource servers |
| **High** | Refresh token/user session or production client credential leaked; able to mint new tokens | Disable/revoke credential or grant, audit token issuance and request history |
| **Medium** | Single narrow-scope access token leaked, no abuse observed, short TTL | Revoke/denylist token, review audience and resource access, monitor |
| **Low / suspected** | Test secret or mock token found in docs with no production access | Verify environment, scrub from storage, and document per policy |

This table is a classification guide; final severity depends on data impact, privilege breadth, spreadability, notification duties, and active attacker activity.

### 6.3. Mapping Blast Radius

List every place the credential could be used:

- Token issuer and token endpoint.
- Audiences/resource servers, API Gateways, and downstream services.
- Involved tenants, users, and client/service accounts.
- Accessible scopes/roles and resources.
- Copies of credentials in secret managers, CI variables, container images, repositories, artifacts, logs, and backups.
- Access tokens/refresh tokens issued during the compromise window.
- KMS/HSM key usage, signing events, and certificate trust chains.

Do not search by `client_id` alone; one client may span multiple credential versions, audiences, and tenant contexts.

## 7. Containment for Bearer Access Tokens

If only a single bearer access token leaked:

1. Identify the verified token's issuer, subject/client, audience, and scopes.
2. Gather `jti` or safe fingerprint along with related requests.
3. Call the RFC 7009 revocation endpoint if the AS supports that token type and the client is authorized to revoke.
4. If APIs validate JWTs offline, activate a denylist or revocation state by token ID/fingerprint/grant/session and emit events to resource servers.
5. If using opaque tokens, verify introspection returns `active=false` and old positive caches invalidate.
6. Terminate active sessions/requests if necessary, and audit what data was read or mutated.
7. Issue new tokens only once the principal/client and workload are clean; restrict new tokens to minimal audience/scope.

Example denylist entry:

```json
{
  "issuer": "https://auth.example.test",
  "token_id": "jti-7f31",
  "revoked_at": "2026-11-23T10:05:00Z",
  "expires_at": "2026-11-23T10:15:00Z",
  "reason": "suspected_token_theft"
}
```

This is illustrative metadata containing no token. Namespace denylist keys by issuer to avoid token ID collisions across issuers. Resource servers look up token IDs only after verifying the token and retain entries only until expiration or per policy.

**Critical limitation:** RFC 7009 HTTP 200 indicates the AS processed the request per endpoint semantics; it does not prove all resource servers have stopped accepting offline JWTs. If APIs do not check revocation state, JWT access tokens may remain accepted until `exp`. Verify directly at critical resource servers.

## 8. Containment for Refresh Tokens and Consents/Grants

Because refresh tokens can mint fresh access tokens, they typically take higher priority than a short-TTL access token.

Procedure:

- Identify grant/session/token family, subject, client, tenant, and allowed resources/scopes.
- Revoke the refresh token or entire token family/grant per AS capabilities.
- If rotation reuse detection fired, confirm the associated family is disabled per policy.
- Reject new refreshes on revoked grants; monitor refresh attempts after revocation time.
- If compromise involves consent, mark the grant revoked and audit actor/reason/time.
- Revoke related access tokens or apply denylists/introspection/event propagation as needed.
- Require the user to re-authenticate/re-authorize after the device, session, or client is cleaned.
- Never auto-restore old grants merely because the user logs back in; scopes/resources must be re-approved under current flows.

With refresh token rotation, an attacker may already hold the newer token while the system only sees the older one. Inspect family/reuse history, timestamps of each refresh, and client instances. Never reuse old refresh tokens post-rotation; prevent concurrent workers from exchanging the same token simultaneously.

## 9. Containment for Client Secrets, Private Keys, and Workload Identities

### 9.1. Leaked Client Secret

A leaked client secret lets attackers mint new tokens with the client's registered permissions.

- Disable the client or exposed credential version if immediate halt of token issuance is needed.
- Issue a new secret via the secret manager; deploy to workloads through controlled rollout.
- Confirm the updated client obtains tokens with expected audience/scope and the old secret is rejected.
- Audit AS logs for tokens issued by that client during the exposure window.
- Revoke affected tokens/grants per policy; never assume rotating a secret revokes old access tokens.
- Hunt for copies of the secret in Git history, CI logs, build artifacts, container layers, crash dumps, and observability platforms.
- Scrub/rotate secrets everywhere exposed while preserving necessary incident evidence.

Never share one secret across multiple services or environments. If multiple workloads share an old secret, rotating breaks them; map dependencies and prioritize containment by active abuse level.

### 9.2. Private Key for `private_key_jwt`

If an OAuth client's private key leaks, attackers can sign client assertions to authenticate to the AS. Required steps:

1. Disable or remove the corresponding public key from client registration per AS workflow.
2. Register a new public key and deploy a newly generated private key from KMS/HSM where appropriate.
3. Verify assertion issuer, subject, audience, expiry, token ID, and replay detection at the AS.
4. Audit token endpoint logs and access tokens issued to that client.
5. Revoke related credentials/tokens per policy.

Changing a client's private key is not rotating the AS's JWT access-token signing key. Both key sets have different purposes and blast radii.

### 9.3. Leaked Workload Identity or mTLS Certificate

If a workload credential is compromised, isolate the workload/pod/VM, revoke the certificate or federation trust, verify allowed federation subjects/audiences, and issue fresh credentials from a trusted platform. For mTLS-bound tokens, APIs must check certificate bindings; for workload identities, the AS must stop trusting assertions from the compromised workload/subject.

Do not merely delete a certificate file inside a container if the private key persists in volumes, images, nodes, or backups. Confirm the old certificate is no longer trusted at AS/resource servers and no workloads still depend on it.

## 10. When the AS Signing Key Is Compromised

This scenario carries the largest blast radius. If the private signing key for JWT access tokens leaks, attackers can forge tokens with any trusted issuer, audience, subject, and scope, bounded only by the system's supplemental checks.

Emergency runbook:

1. Escalate to Critical severity and notify AS owners, security leads, and resource server owners.
2. Identify key identifier, algorithm, key version, suspected exposure window, and all tokens/issuers using that key.
3. Halt signing with the leaked key; lock down KMS/HSM and audit signing operations.
4. Remove the key from JWKS/trust configurations per procedure; publish a new key and switch new token signing to it.
5. Force resource servers to refresh JWKS/caches and verify they no longer accept signatures from the compromised key.
6. If verifiers cache the old key, execute emergency invalidation/restarts/policy actions per platform design.
7. Identify JWTs potentially forged during the exposure window; audit accepted requests and resource mutations.
8. Consider requiring extra state checks, denylists, or temporarily pausing select APIs until all verifiers update.
9. Rotate keys inside KMS/HSM and investigate private key access paths; never just strip the public key from JWKS while ignoring verifier caches.
10. Monitor for tokens presenting the old key identifier and anomalous requests post-containment.

**Never use signing-key rotation as the default response for a single leaked access token.** It invalidates legitimate tokens widely, impacts many APIs, and triggers broad disruption. Execute it only when the signing key itself is compromised or response policy mandates it.

## 11. DPoP, mTLS, and ID Tokens

### 11.1. DPoP-Bound Access Tokens

DPoP binds an access token to a public key; the client proves possession of the private key per request. If the DPoP private key leaks, attackers can craft valid proofs for tokens bound to that key.

- Identify affected tokens and client/key thumbprints.
- Revoke the tokens or grants and stop trusting the leaked key.
- Delete/rotate the key in secure storage and issue tokens bound to a new key.
- Validate token ID, HTTP method/URI, issued-at, nonce, and replay caches per RFC 9449.
- Do not consider DPoP protective if resource servers ignore proofs or allow proof reuse across requests.

### 11.2. mTLS-Bound Access Tokens

If a certificate/private key leaks, attackers can impersonate the client wherever that certificate is trusted. Revoke the certificate, update trust stores/OCSP/CRL or active PKI controls, replace keys, and evaluate certificate-bound tokens. Verify proxies/TLS termination neither strip client certificate evidence nor let backends trust unauthenticated headers.

### 11.3. ID Tokens and OIDC Sessions

ID tokens are issued to OIDC clients, typically with the client ID as audience; they are not API access tokens. If an ID token or session cookie leaks, handle the login session, refresh tokens, logout/back-channel logout, and session store per OP/client capabilities. Never let APIs accept ID tokens as Bearer access tokens merely because the same issuer signed them.

Logout does not automatically revoke every access token. Check session, grant, refresh token, and access token state separately.

## 12. Preserving Evidence and Investigating Unauthorized Activity

### 12.1. Evidence to Retain

- Original alert, detection timestamp, alert recipients, and timeline.
- AS token issuance/revocation logs, client auth failures, and refresh/reuse events.
- API Gateway/resource server request metadata, status codes, routes, verified audiences, and scopes.
- Verified token ID/fingerprint, issuer, subject/client, tenant, issued-at, and expiry.
- KMS/HSM audits, certificate lifecycles, secret manager access, and CI/CD deployment history.
- IAM/client registration edits, JWKS/key versions, and policy versions.
- Event propagation logs: which consumers received revocations, which versions applied, and propagation latency.
- Resources read/modified, transaction IDs, and related business audit records.

Do not collect verbatim tokens solely for investigation. If a sample token is strictly needed to reproduce a bug, store it in an encrypted evidence vault with restricted access, expiration, and approval; prefer synthetic or test-reproduced tokens in isolated environments.

### 12.2. Scoping Unauthorized Actions

Search requests post-suspicion across dimensions:

- Subject/client/actor and tenant.
- Audience/resource, scope, and HTTP method.
- IP/network/workload identity and location shifts.
- Token ID or fingerprint, key identifier, and issuance timestamp.
- Data reads, exports, user creations, permission changes, writes/deletes, or financial transactions.
- Downstream service calls and async queues/events spawned by those actions.

If a token triggered asynchronous events or jobs, revoking the token does not cancel already-enqueued work. Investigate downstream events, consumers, transactions, and mutated data; execute business rollback or compensation where permitted.

### 12.3. Chain of Custody

For formal investigations, record collector, source, timestamp, artifact hashes, and every handoff. Keep originals read-only if required; analyze copies. Separate evidence-read permissions from AS operations to reduce the chance a compromised admin account erases tracks.

## 13. Recovery: Restoring Service Without Reopening Vulnerabilities

After containment and eradication:

1. Deploy new credentials/keys via secret manager/KMS/HSM or workload identity.
2. Verify client registration, grants, issuer, audience, scopes, and tenant policy.
3. Obtain fresh access tokens via valid flows; verify token type and lifetime.
4. Call test resource servers with the new token and verify access stays within expected bounds.
5. Retry old credentials to confirm rejection.
6. Confirm all resource servers, Gateways, introspection caches, denylists, and JWKS caches have updated.
7. Re-enable workloads incrementally; monitor token issuance, refreshes, 401/403s, and API health.
8. Review granted permissions; tighten scopes/audiences if the client held broader access than necessary.
9. Confirm old secrets/keys have been purged from repositories, CI, images, logs, and related stores.
10. Close the incident only once owners confirm controls hold and evidence is recorded.

Never recover by disabling issuer/audience validation, bypassing mTLS/DPoP, accepting expired tokens, or handing out unmanaged temporary admin credentials. If break-glass access is required, use time-bound, approved, audited break-glass mechanisms and revoke afterward.

## 14. Communication, Ownership, and Status Updates

| Role | Responsibility |
| --- | --- |
| **Incident commander** | Sets severity, prioritizes containment, assigns tasks, and communicates status |
| **Identity/AS owner** | Revokes grants/tokens, disables clients, rotates secrets/keys, and provides issuance evidence |
| **Resource server owner** | Updates denylist/introspection/JWKS caches and verifies old tokens fail |
| **Service/workload owner** | Isolates workloads, removes leak source, deploys new credentials |
| **Security/SOC** | Analyzes abuse indicators, blast radius, evidence, and threat hunting |
| **Data/business owner** | Evaluates impacted data/transactions, decides rollbacks or business notifications |
| **Audit/compliance contact** | Ensures retention, chain of custody, and policy-mandated reporting |

Status updates should distinguish:

- **Detected:** signal observed, compromise unconfirmed.
- **Confirmed:** credential leak or unauthorized use verified.
- **Contained:** affected credentials/workloads blocked under current controls.
- **Eradicated:** leak source and old credentials removed/rotated.
- **Recovering:** restoring services and validating new tokens.
- **Monitoring:** system operational; watching for recurrence.
- **Closed:** owners and incident commander sign off on closure criteria.

Never report "fully revoked" simply after calling the AS. State explicitly which resource servers verified rejection, which remain unconfirmed, and what residual risk window remains.

## 15. Quick-Action Runbook

| Step | Action | Completion Evidence |
| --- | --- | --- |
| 1 | Open incident, record timestamps and owner | Incident ID, severity, commander |
| 2 | Classify leaked credential/token | Token type, issuer, subject/client, key version |
| 3 | Scope audience/scope/tenant and resource servers | Blast radius list |
| 4 | Isolate workload or disable credential if attacker active | Client/workload blocked |
| 5 | Revoke access/refresh tokens or grants per AS capability | AS response and grant/token state |
| 6 | Emit denylist/revocation events, invalidate caches | Consumer ack/version and propagation latency |
| 7 | Rotate appropriate secret/key/cert | New credential version deployed |
| 8 | Audit token issuance and API actions | Timeline, request metadata, affected resources |
| 9 | Mint new token and verify audience/scope | Successful test with new credential |
| 10 | Retry old credential and monitor | Old token rejected at all critical APIs |
| 11 | Restore workloads in stages | Health/authorization checks pass |
| 12 | Post-incident review and action items | Owners, deadlines, control improvements |

Incident example: `billing-service`'s secret appears in CI logs. Remediation goes beyond deleting the log line. Restrict log access, rotate the secret at the AS, deploy the new secret, audit token issuances by `billing-prod`, assess tokens issued for `api://ledger`, revoke/denylist relevant tokens per policy, inspect anomalous ledger entries, and confirm the old secret can no longer mint tokens.

## 16. Common Response Mistakes

| Mistake | Why Dangerous? | Correct Handling |
| --- | --- | --- |
| Only deleting token from log/repository | Attackers may already have copied the token/secret | Revoke/rotate credentials and hunt for copies |
| Only changing client secret | Previously issued access tokens may stay valid | Audit and revoke/denylist issued tokens |
| Revoking refresh token without checking access tokens | Offline JWTs may keep working | Check revocation state, introspection, denylists, or TTLs |
| Calling RFC 7009 and closing incident | Resource servers may cache stale state | Verify every resource server and propagation SLA |
| Rotating AS signing key for every access token leak | Causes widespread outage | Rotate signing keys only when the key itself is compromised |
| Trusting unverified token IDs | Attackers can forge token IDs | Verify signature/issuer/audience before denylist lookup |
| Pasting raw tokens in chat/tickets | Creates additional credential copies | Use fingerprints/metadata; vault only if strictly necessary |
| Retrying token requests infinitely | Overloads AS and hides config bugs | Use backoff, circuit breakers, and retry caps |
| Checking only the Gateway | Requests might bypass directly to backends | Verify resource servers and bypass paths |
| Ignoring already-queued jobs/events | Attackers' side effects continue post-revoke | Audit downstream events, consumers, and transactions |
| Restarting services before rotating leak source | Old credentials continue leaking/being used | Eradicate before recovering |
| Failing to distinguish users and service principals | Risks mis-scoped revocation or missed workloads | Track subject, actor, client, and tenant separately |

## 17. Testing and Incident Response Drills

A runbook has value only if its actions execute cleanly in real environments. Drills must use dedicated test tokens/credentials and never mint production tokens to simulate incidents.

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T1 | Bearer access token marked compromised | Revoked/denylisted and resource servers reject old token |
| T2 | Opaque token revoked | Introspection returns inactive; old cache invalidated within SLA |
| T3 | Refresh token leaked | Grant/family revoked; old refresh token cannot obtain new tokens |
| T4 | Old refresh token replayed post-rotation | Reuse detection triggers and handles family per policy |
| T5 | Client secret leaked | Old secret rejected; new secret mints properly scoped tokens |
| T6 | `private_key_jwt` private key leaked | Old public key removed from client trust; new assertion succeeds |
| T7 | mTLS certificate leaked | Old cert revoked and old binding rejected |
| T8 | DPoP private key leaked | Related tokens/keys revoked/rotated; old proof rejected |
| T9 | Simulated AS signing key compromise | Verifiers stop trusting old key via emergency flow |
| T10 | Unexpired yet revoked JWT | API rejects within published SLA window |
| T11 | Duplicate revocation event | Consumer handles idempotently |
| T12 | Out-of-order revocation event | Older version does not roll back newer state |
| T13 | Resource server offline during revocation | Replays/reconciles upon reconnect before serving sensitive traffic |
| T14 | Attacker calls wrong audience | Wrong-audience API rejects token |
| T15 | Over-broad token scope | Policy restricts or revokes the grant |
| T16 | Workload isolated with queued jobs remaining | Jobs checked/held/canceled per policy |
| T17 | Raw token appears in test logs | Detection alerts and log access restricted |
| T18 | New secret deployed to partial replicas | Health checks catch version mismatch before closing incident |
| T19 | Resource server reached bypassing Gateway | Backend still enforces validation/authorization or network policy blocks |
| T20 | Incident closure | Evidence confirms old token rejected, new token properly scoped, propagation and monitoring green |

Measure key metrics:

- Time from alert to credential classification.
- Time from confirmed compromise to containment.
- Time from AS revocation until final resource server enforcement.
- Percentage of resource servers confirming old token rejection.
- Count of access/refresh tokens issued during the compromise window.
- Count of unauthorized requests and impacted resources.
- Time to rotate credentials and restore workloads.
- Rate of logs/telemetry caught holding sensitive credentials.

Set SLAs based on business risk and architecture. A 30-second propagation target is only an example; measure and prove it through drills under load while brokers, AS, or resource servers experience faults.

## 18. Post-Incident: Eliminating Root Causes

Post-incident reviews must identify how the credential leaked: code commit, CI logs, overly broad secret manager permissions, container images, developer workstations, browser storage, telemetry, support bundles, or workload compromise.

Typical action items:

- Migrate static secrets to workload identities, private-key assertions, or mTLS where infrastructure supports it.
- Shorten access token TTLs and narrow scopes/audiences under least privilege.
- Enable refresh-token rotation/reuse detection for appropriate flows.
- Add introspection, denylists, revocation events, and propagation SLA telemetry.
- Redact Authorization headers and token endpoint responses in logs/traces.
- Enable secret scanning across repositories, CI, and artifacts.
- Restrict secret manager/KMS/HSM read access and audit key usage.
- Harden JWKS/key rotation and enforce key IDs, issuers, and audiences at all resource servers.
- Improve workload/tenant isolation and per-client/grant revocation granularity.
- Update runbooks, contact rosters, emergency revocation permissions, and drill cadence.

Every action item needs an owner, deadline, acceptance criteria, and verification evidence.

## 19. Takeaways and References

**A token compromise is both a credential and an access-rights incident.** Classify the exact leaked token/key type, map blast radius across issuer, subject/client, tenant, audience, and scope, block old credentials, rotate the right secrets, verify propagation, and confirm all resource servers reject affected tokens. Sending a revocation request does not mean the incident is contained.

Relevant standards and guides:

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens at the AS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying token state at resource servers.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access/refresh tokens, rotation, and replay mitigation.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token risks and usage.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying JWTs, issuers, audiences, and algorithms.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token validation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client certificates and token binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and replay protection.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): organizing incident response operations.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storing, rotating, and protecting secrets.
