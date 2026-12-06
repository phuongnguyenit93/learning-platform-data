# Inspecting Expired Certificates, Tokens, or Credentials

An application continues running normally, then suddenly starts receiving HTTP 401s from a partner API. A group of pods cannot open new TLS connections after a client certificate expires. A worker runs fine for hours and abruptly fails to read from the secret manager because its credential lease was not renewed. Existing users keep working on active sessions while all new logins fail. Aggregate dashboards may stay green until sessions expire or connection pools recycle.

These symptoms often get lumped together as "token errors" or "certificate errors," yet their mechanisms differ sharply: **expiration, revocation, not-yet-valid timestamps, wrong issuer/audience, hostname mismatch, missing trust chain, clock skew, unsynchronized key rotation, changed permissions, or stale cached credentials**. Each requires a distinct verification and recovery path.

**Expired does not mean revoked; a valid token signature does not guarantee authorization; an unexpired certificate does not guarantee trust.** Responders must identify which identity is being presented, who issued it, its validity window, permission scope, which consumers still hold old versions, and which dependency is rejecting it. Never paste bearer tokens, private keys, passwords, or raw credentials into an incident bridge "for a quick check."

This lesson belongs to the **Application Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, building capabilities in detection, impact classification, Incident Command, investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvements, and drills. It focuses on **inspecting expired certificates, tokens, or credentials** across APIs, OAuth/OIDC, mTLS, service identities, secret managers, databases, and external integrations. Examples and timelines are hypothetical learning aids; production actions must follow organizational permissions, security policies, rotation runbooks, and emergency change rules.

> **Investigation Principle:** Verify **credential type, issuer, validity timestamps, scope, version, and consumers** using authorized metadata, audits, and telemetry. Never read, copy, log, decode publicly, or post secret values. Whenever compromise or unauthorized usage is suspected, activate Security Incident Response per policy rather than treating it purely as an availability outage.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish certificates, access tokens, refresh tokens, API keys, passwords, workload identities, secret leases, and signing keys.
2. Distinguish expired, revoked, not-yet-valid, invalid signature, wrong issuer/audience, hostname mismatch, untrusted chain, and permission denied.
3. Read X.509 metadata: Subject, SAN, Issuer, Serial, `notBefore`/`notAfter`, Key Usage, Extended Key Usage, and chain.
4. Analyze OAuth/OIDC token claims and lifecycles: `exp`, `nbf`, `iat`, `iss`, `aud`, `scope`, `kid`, JWKS, and refresh behavior.
5. Identify how clock skew, NTP health, TTL/lease renewal, and credential caches cause auth failures.
6. Investigate issuers, secret managers, workload identities, app runtimes, and rejecting dependencies.
7. Plan rotations with overlap or single-credential cutover strategies, controlling revocations, approvals, canaries, and rollbacks.
8. Organize Incident Command, protect evidence, communicate accurately, and verify recovery across new connections and token refreshes.
9. Improve expiry monitoring, consumer inventories, runbooks, alerts, and blameless drills.

## 1. Classifying Credentials and Auth Artifacts

| Type | Purpose | Metadata to Inspect | Key Risks |
| --- | --- | --- | --- |
| **X.509 certificate** | Proves server/client identity or signing authority. | Subject, SAN, issuer, serial, validity, EKU, chain. | Expiry, trust, hostname, key mismatch, revocation. |
| **Private key** | Proves certificate ownership or signs payloads. | Key reference/version, algorithm, rotation metadata. | Key leakage, cert/key mismatch, access permissions. |
| **Access token** | Grants resource access within scope/lifetime. | Issuer, audience, expiry, scope, key ID. | Expired, revoked, wrong audience, replay, over-privilege. |
| **Refresh token** | Obtains fresh access tokens per policy. | Expiry, rotation family/status, client binding. | Reuse detection, revocation, family invalidation. |
| **API key** | Identifies an app or client per provider policy. | Key ID/label, created/expiry/revoked timestamps, scope. | Key leakage, missed consumers on rotation, excess scope. |
| **Password / service credential** | Authenticates a user/service to DB or API. | Account status, password rotation time, policy. | Expiry, reset, lockouts, stale consumers. |
| **Workload identity** | Dynamically provisions workload identity. | Service account, issuer, audience, lease, IAM binding. | Token projection/renewal, IAM bindings, clocks. |
| **Secret lease** | Time-bounded dynamic credential from a secret store. | Lease ID, TTL, renewal status, role. | Lease expiry, failed renewal, revocation. |
| **Signing / encryption key** | Signs or encrypts tokens/data. | Key ID, algorithm, active/retiring state, version. | Key rotation skew leaving data unverifiable/unreadable. |

### Three Concepts Never to Conflate

- **Authentication:** which user or workload identity is verified?
- **Authorization:** what actions on which resources is that identity allowed to perform?
- **Trust/validation:** does the verifier trust the issuer, certificate chain, signature, and time constraints?

A token with a valid signature can still receive 403 for insufficient scope/role. An unexpired certificate can still fail because its CA is untrusted or its SAN mismatches. A valid password still fails if the account is locked or permissions changed.

## 2. Credential Lifecycle Map

~~~mermaid
flowchart TD
    A["Issuer / CA / Identity Provider / Secret Manager"] --> B["Issue credential version"]
    B --> C["Store and distribute securely"]
    C --> D["Workload / process / SDK loads credential"]
    D --> E["Cache, connection pool, token refresh"]
    E --> F["API / DB / peer validates identity"]
    F --> G["Authorization and business operation"]
    B -. "expiry / rotation / revoke metadata" .-> H["Audit and monitoring"]
    C -. "sync / permission / lease" .-> H
    D -. "loaded version / reload result" .-> H
    F -. "auth / TLS outcome" .-> H
    G --> I["Recovery verification"]
~~~

### Lifecycle Stages

1. **Issued:** issuer creates the certificate, token, key, or credential.
2. **Published:** metadata and public verification keys/chains are distributed.
3. **Stored:** secret or private key is stored in an approved store.
4. **Delivered:** authorized consumers retrieve the right version.
5. **Loaded:** process, SDK, or sidecar actually loads the credential.
6. **Used:** requests/connections present that credential.
7. **Accepted:** peer validates identity and enforces authorization.
8. **Renewed/rotated:** a new credential is issued and consumers switch over.
9. **Expired/revoked/retired:** old credential ceases to be accepted by time or policy.

**An issuer showing a new version does not prove every consumer loaded it.** A secret manager issuing a new lease does not prove connection pools switched to it. Pod Ready does not prove token refresh in one hour will pass.

## 3. Separating Expiry, Revocation, and Other Validation Failures

| State / Error | Meaning | Evidence to Check |
| --- | --- | --- |
| **Expired** | Current time passed `notAfter`/`exp`. | `notAfter`/`exp`, verifier clock, issuer metadata. |
| **Not yet valid** | Current time precedes `notBefore`/`nbf`. | Validity start, `iat`/`nbf`, clock skew. |
| **Revoked** | Issuer/admin invalidated it before natural expiry. | Revocation status, audit trail, token family/account state. |
| **Disabled / locked** | Account, API key, client, or service identity turned off. | Account status, policy/audit logs. |
| **Invalid signature** | Signature fails verification against expected key/algorithm. | `kid`, JWKS/key version, algorithm policy, token integrity. |
| **Wrong issuer** | Token/certificate issued by an untrusted issuer. | `iss`, cert issuer, verifier trust config. |
| **Wrong audience** | Credential intended for a different resource. | `aud`, resource identifier, client request params. |
| **Insufficient scope/role** | Valid identity lacks required permissions. | `scope`, claims, role mappings, authorization policy. |
| **Hostname/SAN mismatch** | Certificate does not match target hostname. | DNS name, SNI, SAN, endpoint config. |
| **Untrusted chain** | Chain does not terminate at a trusted root/anchor. | Intermediate/root CAs, trust stores, path validation. |
| **Key mismatch** | Private key does not match public key/certificate. | Key/cert version metadata and safe compatibility checks. |
| **Clock skew** | Clocks disagree between issuer and verifier. | NTP status, time offset, timestamp sources. |
| **Permission denied at secret source** | Workload cannot fetch the credential. | IAM/RBAC decisions, service identity, secret path. |
| **Provider unavailable** | Peer, issuer, or secret system unreachable. | Provider health, DNS/network, timeouts, rate limits. |

### Why Distinguishing Matters

If a token expired, refreshing or issuing a new one may solve it. If revoked due to compromise, refreshing within the same compromised family may remain blocked or unsafe. If an unexpired cert mismatches the hostname, reissue with the right SAN or fix routing—renewing as-is achieves nothing. If 403 stems from missing scopes, rotating secrets will not grant permissions.

## 4. Diagnosing Auth Failures by Symptom

HTTP status codes and TLS alerts are clues, not root causes.

| Symptom | Possibilities | What to Distinguish |
| --- | --- | --- |
| **401 Unauthorized** | Token/password/API key missing, wrong, expired, or unverified. | Issuer, signature, expiry, credential source, auth scheme. |
| **403 Forbidden** | Identity valid, yet permissions or policies deny action. | Scopes, roles, tenant policies, entitlements, resource ACLs. |
| **400 `invalid_grant`** | Refresh token or auth grant no longer valid. | Expiry, revocation, reuse detection, redirect/client binding. |
| **`invalid_client`** | Client authentication failed. | Client secret/key, client disabled, auth method. |
| **`invalid_audience`** | Token not scoped for receiving resource. | `aud`/resource ID and token request parameters. |
| **TLS certificate expired** | A certificate in the auth path passed `notAfter`. | Server cert, client cert, intermediate CA, trust store. |
| **Certificate unknown / untrusted** | Peer rejects chain/issuer or misses trust anchor. | CA bundle, intermediate chain, trust rotation. |
| **Hostname mismatch** | Target hostname missing from SAN. | SNI, DNS, endpoint, certificate identity. |
| **Handshake failure** | Protocol/cipher mismatch, client cert, trust, key, or policy. | TLS alerts/logs on both sides and TLS versions. |
| **`AccessDenied` from secret manager** | Workload cannot fetch credential. | IAM role, workload identity, path/version permissions. |
| **Connection refused / timeout** | Network, listener, or provider outage. | Never blame credentials before traffic reaches auth. |

### Do Not Rely on Status Codes Alone

A gateway may return 401 for an upstream TLS error; an SDK may map every refresh failure to "unauthorized"; a proxy may reject with 403 before requests ever hit the app. Identify **exactly which component rejected** via authorized traces/spans, gateway logs, and provider audits.

## 5. X.509 Certificates: Critical Fields

An X.509 certificate binds identity, issuer, public key, intended usage, and validity window.

| Field | Meaning | Investigation Question |
| --- | --- | --- |
| **Subject** | Identity described by the certificate. | Matches expected service/organization? |
| **Subject Alternative Name (SAN)** | DNS/IP/URI identities covered by the cert. | Does the target hostname/URI appear in SAN? |
| **Issuer** | CA or issuer signing the certificate. | Is this issuer trusted by the verifier's trust store? |
| **Serial Number** | Unique cert identifier assigned by the issuer. | Matches revocation records/audits? |
| **`notBefore`** | Validity start timestamp. | Has the cert's start time arrived? |
| **`notAfter`** | Validity expiration timestamp. | Enough runway left for rollout/connection refresh? |
| **Key Usage** | Basic cryptographic key constraints. | Allows `digitalSignature` / `keyEncipherment` as needed? |
| **Extended Key Usage (EKU)** | Purpose constraints like `serverAuth`/`clientAuth`. | Does the cert carry the right client/server usage? |
| **Basic Constraints** | CA vs. end-entity flag and path length limits. | Valid chain hierarchy? |
| **Authority/Subject Key Identifier** | Links certificates along a chain. | Does the intermediate match the signing key? |
| **Signature Algorithm** | Signing algorithm used by the issuer. | Permitted by current security policy? |
| **Public Key** | Public key bound to the identity. | Matches the consumer's private key? |

### Valid-Date Certificates Can Still Fail

- Target hostname missing from SAN.
- Client certificate missing `clientAuth` EKU.
- Missing or wrong intermediate CA.
- Stale trust store inside container/sidecar.
- Revoked certificate caught by revocation checks.
- Server serving an incomplete certificate chain.
- Incompatible TLS version, cipher suite, or signature algorithm.
- SNI sending a different hostname from the intended endpoint.
- New certificate mounted on disk while process TLS context never reloaded.

## 6. Checking Validity and Chains Without Exposing Private Keys

Use organization-approved tools to inspect public certificate metadata. The OpenSSL commands below inspect public certs/chains only; paths and hostnames are placeholders. Never pass private keys or secrets on command lines.

~~~bash
# Read public certificate metadata.
openssl x509 -in <certificate-file> -noout \
  -subject -issuer -serial -dates -ext subjectAltName \
  -ext extendedKeyUsage -ext keyUsage

# Verify chain against an approved CA bundle.
openssl verify -CAfile <trusted-ca-bundle> <certificate-file>

# Inspect TLS endpoint and hostname; sanitize output before sharing.
openssl s_client -connect <host>:443 -servername <host> \
  -verify_return_error -showcerts
~~~

### Notes on Reading Output

- `notAfter` close to current time flags imminent expiry; check timezone and system clock.
- A passing `openssl verify` proves validity against *your test trust bundle and parameters*—not that production apps use the same trust store or endpoint.
- `s_client` prints full certificate chains and server info; never paste raw output into broad chat/tickets.
- Always specify SNI (`-servername`) matching the production endpoint.
- Never pass insecure flags bypassing verification just to "test connectivity" as a mitigation.
- Never put private keys in CLI arguments, shell history, process listings, or logs.

### Server Certificates vs. Client Certificates

In one-way TLS, the client verifies the server certificate. In mTLS, the server also verifies the client certificate. Therefore "certificate expired" can refer to:
- the API provider's server cert;
- the client cert presented by the app;
- an intermediate or root CA in the chain;
- a sidecar/proxy or service-mesh cert;
- an expired CA inside a container/runtime trust store.

Identify **which peer is verifying which certificate** before rotating anything.

## 7. Chains, Trust Stores, SANs, SNI, and Revocation

### Chain Validation

A chain links the end-entity certificate through intermediate CAs to a trusted root anchor. Failures occur when:
- the server omits an intermediate CA;
- the client lacks the updated CA bundle;
- an intermediate expired or was revoked;
- a new root CA has not propagated everywhere;
- OS/container/runtime trust paths differ;
- the cert was signed by an untrusted CA.

### SAN and SNI

- **SAN** lists identities the certificate covers; hostnames must match per verification rules.
- **SNI** is the hostname sent in TLS `ClientHello` so servers select the right virtual host/certificate.
- DNS aliases, load balancers, and endpoint overrides can make the connected hostname differ from SAN expectations.
- Never fix mismatches by disabling hostname verification; fix endpoint, certificate, or routing to match true identity.

### Revocation

CAs or issuers can revoke certificates before `notAfter`. Checks may use CRLs or OCSP depending on architecture and policy. Inspect:
- serial number and issuer;
- revocation status from a trusted source;
- revocation timestamp and client cache/refresh state;
- network reachability to CRL/OCSP responders where required;
- runtime soft-fail vs. hard-fail semantics.

A client skipping revocation checks does not prove a certificate is unrevoked. Never switch to soft-fail or disable revocation checks to restore traffic without Security approval.

## 8. mTLS and Service-to-Service Identity

mTLS authenticates both sides of a TLS connection. Failures can lie in client certs, server certs, trust bundles, identity mappings, or proxies.

### Checkpoints

1. Which component opens the connection: app process, sidecar, gateway, or SDK?
2. Which client certificate version marker and expiry metadata are loaded?
3. What EKU, client identity, or issuer does the peer require?
4. Does the peer's trust bundle include the CA that signed the new cert?
5. Does the private key pair with the certificate and remain readable by the right process?
6. Did TLS contexts reload after file/cert updates?
7. Do connection pools retain older sessions/connections?
8. Did the mesh control plane push updated config/certs to every proxy?
9. Do any workloads/namespaces/regions use different service accounts or trust domains?

### Mixed-Version Symptoms

Some pods succeed on new connections while others fail TLS handshakes. Causes include mismatched cert versions, sidecars receiving secrets at different times, or one node holding an older trust bundle. Compare by **pod start time, cert serial/version label, mesh identity, region, and new handshake results**—without viewing private keys.

## 9. Tokens: Structure and Claims to Inspect

Access tokens may be JWTs or opaque tokens. Never assume every access token is a JWT or verifiable offline.

### Common JWT Claims

| Claim | Meaning | Potential Errors |
| --- | --- | --- |
| **`iss`** | Issuer that minted the token. | Issuer missing from trust config. |
| **`sub`** | Subject/identity represented by the token. | Mapping error or inactive subject. |
| **`aud`** | Intended receiving resource/API. | Audience mismatch. |
| **`exp`** | Expiration time (Unix seconds in JWT `NumericDate`). | Expired token or seconds/milliseconds bug. |
| **`nbf`** | Not-before validity start timestamp. | Token presented before valid window. |
| **`iat`** | Issued-at timestamp. | Clock skew or max-token-age policy. |
| **`jti`** | Unique token ID if issued. | Replay/revocation lookup failures. |
| **`scope`** | OAuth permission scopes. | Insufficient scope. |
| **`roles`/`groups`** | Roles/groups per issuer/app convention. | Role mapping or stale claim. |
| **`kid`** | Key ID in JWT header. | Matching key absent from JWKS or stale key cache. |

**JWT payloads are normally Base64URL-encoded, not encrypted.** Never paste real tokens into public web decoders or incident chat. When claims must be inspected, use approved internal redacted diagnostics with restricted access.

### Opaque Tokens

Opaque tokens carry no human-readable claims. Resource servers validate them via introspection endpoints or status caches/stores. Check:
- introspection endpoint availability and auth;
- active/expiry/revocation metadata;
- introspection cache TTL;
- issuer/client/resource bindings;
- rate limits and timeouts.

## 10. Expiry, `nbf`, `iat`, and Clock Skew

Tokens and certificates depend on synchronized time. If issuer and verifier clocks drift, valid credentials look expired or premature.

### Common Scenarios

- Container/node clock lags behind, placing `nbf` in the future.
- Node clock runs fast, making `exp` look expired prematurely.
- Certificate `notBefore` minted on a skewed CA clock.
- A worker sleeps past token TTL and wakes holding an expired token.
- Cron jobs reuse pre-fetched tokens past TTL.
- Custom code confuses milliseconds with seconds.
- Custom code mishandles UTC vs. local timezone conversions.

### Checking System Clocks

~~~bash
# Linux read-only time-sync status commands.
date -u
timedatectl status
chronyc tracking
chronyc sources -v
~~~

Exact commands depend on OS and NTP daemon; output may reveal internal hostnames/time servers. Never alter time services mid-incident without authorization and a plan. **Manually stepping clocks on production** breaks TLS, schedulers, databases, distributed leases, and event ordering.

### Clock Skew Allowance

Some verifiers permit small leeway around `exp`/`nbf`. Leeway must stay policy-bounded rather than arbitrarily stretching lifetimes. When clock skew is the cause, restore time synchronization instead of widening leeway globally.

## 11. OAuth/OIDC: Access Tokens, Refresh Tokens, and Sessions

Access tokens and refresh tokens serve distinct lifecycles:
- **Access token:** short-lived token sent to resource servers.
- **Refresh token:** obtains fresh access tokens under dedicated rotation/reuse/revocation rules.
- **ID token:** conveys authentication claims to the client in OIDC; not intended as a generic API access token.
- **Browser session cookie:** governed by expiry, idle timeout, absolute lifetime, and `SameSite`/`Secure`/`HttpOnly` attributes.
- **Client credentials:** authenticates an application/service rather than an end user.

### Common Refresh Failures

| Error | Possibilities | What to Check |
| --- | --- | --- |
| `invalid_grant` | Refresh token expired/revoked/reused or grant invalid. | Rotation family, session state, issuer policy. |
| `invalid_client` | Client secret/key expired/wrong or client disabled. | Client credential version, auth method, audits. |
| `invalid_scope` | Client requested unpermitted scope. | Registered scopes, consent/policy. |
| `unauthorized_client` | Client not permitted to use that grant type. | Client registration and flow policy. |
| Refresh succeeds, API returns 403 | New access token lacks role/scope or policy denies. | Claims, audience, authorization mapping. |
| Login works, background job fails | Browser session alive while service credential expired. | Separate service/worker identity. |

### Refresh Token Rotation and Reuse Detection

Many issuers mint a new refresh token on each refresh and invalidate the old one. If two concurrent threads refresh with the same old token:
1. Request 1 gets the new token and invalidates the old one;
2. Request 2 presents the invalidated old token;
3. Issuer treats it as reuse and revokes the entire token family.

Clients need singleflight/serialization, atomic token storage updates, and clean concurrency handling—never infinite retries with the same stale refresh token.

### Live Session Does Not Prove Valid Tokens

A browser tab may hold a valid cookie while its embedded access token expired; an offline mobile app may hold an old refresh token; a worker may hold an old long-lived auth context. Always verify **new token issuance, refreshes, and fresh API calls**.

## 12. API Keys, Passwords, and Service Credentials

Not all API keys or passwords carry explicit `exp` metadata. Systems enforce internal rotation dates, disabled flags, or provider-side policies.

### States to Separate

- **Expired:** provider rejects past a set date or TTL.
- **Revoked:** owner/security invalidated it early.
- **Rotated:** new credential issued; old one may or may not remain valid during overlap.
- **Disabled:** client, account, or service identity turned off.
- **Locked:** account locked by policy or repeated auth failures.
- **Permissions changed:** valid credential whose roles, scopes, or resource ACLs changed.
- **Rate limited:** auth passed while request volume hit quotas.

### Safe Inspection

- Use key IDs/labels, created/expiry/revoked timestamps, owners, and scopes.
- Confirm provider account/client status via the authorized owner.
- Align audit changes with error onset timestamps.
- Check the consumer inventory: APIs, workers, crons, integrations, regions, DR.
- Never ask anyone to send passwords/API keys into the incident bridge.
- Never test credentials by placing them in shell history or unprotected scripts.

### Password Expiry and Service Accounts

Some systems enforce password aging or account expiration. Where architecture and policy allow, migrate human-managed service passwords to workload identities or managed secret rotation. Never drop an on-call engineer's personal password into production as a temporary fix.

## 13. Secret Leases and Dynamic Credentials

Secret managers mint dynamic DB passwords, certs, or tokens with short TTLs. Consumers must renew or fetch fresh credentials prior to expiry.

### Failure Modes

- Lease renewal requests time out or hit 403.
- The workload identity token used to authenticate to the secret manager expires before the lease.
- Consumer fails to handle renewal callbacks.
- Secret source mints a new version while the app fails to reload.
- Connection pools keep using old passwords on new connections.
- Leases get revoked after role/policy edits.
- A worker pauses past TTL and wakes up holding an expired credential.
- Secret manager hits rate limits when the whole fleet restarts together.

### Questions to Answer

1. What are the lease TTL and renewal window?
2. What owns renewal: SDK, sidecar, controller, or application?
3. Are retries/backoff/jitter and renewal-failure alerts configured?
4. How does the process load updates: env, file, callback, or API?
5. Do connection pools recycle properly?
6. Does the provider accept new credentials before old ones expire/revoke?
7. Are all consumers and scheduled jobs inventoried?

### Do Not Confuse Leases with Cache TTLs

A lease grants time-limited authority to use a credential, carrying security implications upon expiry/revocation. Cache TTL merely bounds cached copy age. Never stretch leases or self-grant permissions outside policy to dodge an outage.

## 14. Signing Key and JWKS Rotation

JWT verifiers commonly fetch public signing keys from a JWKS endpoint. When an issuer rotates signing keys:
- new tokens carry a new header `kid`;
- JWKS publishes the new key while keeping the old public key during overlap;
- verifiers cache JWKS per TTL;
- some verifiers fail to refresh on encountering an unknown `kid`;
- the old key retires before the last token signed with it expires.

### Standard Safe Rotation Order

1. Publish the new public key to JWKS / trust stores.
2. Allow verifiers/consumers to fetch and cache the new key.
3. Begin signing new tokens with the new key.
4. Retain the old public key throughout an overlap covering active token lifetimes and propagation.
5. Monitor unknown `kid` errors, signature failures, and cache refreshes.
6. Retire the old key per policy once no valid tokens/consumers remain.
7. If a private signing key is compromised, follow Security Incident Response immediately; standard overlap windows may be unsafe.

**Never publish private signing keys in JWKS.** JWKS distributes public verification keys only. Caching JWKS too aggressively rejects valid new tokens; retaining compromised old keys preserves trust risk.

## 15. Expiry Observability and Telemetry

Detect impending failures **before credentials expire**, not after auth errors spike.

| Signal | Purpose |
| --- | --- |
| Certificate expiry horizon | Alert ahead of `notAfter` per policy thresholds. |
| Token refresh success/failure | Catch broken refresh flows before access tokens expire. |
| Secret lease remaining TTL | Track renewals and remaining runway. |
| Credential version / loaded marker | Compare source version against process-loaded version. |
| JWKS refresh / unknown `kid` | Catch signing-key propagation lag. |
| TLS handshake failures by peer | Pinpoint failing endpoints, identities, and regions. |
| 401/403 by issuer/audience/client | Separate auth validation from authorization denials. |
| Clock offset / NTP health | Catch `notBefore`/`exp` skew early. |
| Consumer inventory / last-seen | Spot workers, jobs, or regions still using old credentials. |
| Rotation audits | Correlate issue/activate/revoke with timelines. |

### Recommended Alerts

- Certificates approaching expiry per policy (e.g., 30/14/7/1-day horizons as examples).
- Rising token refresh failures or falling refresh success ratios.
- Failed secret lease renewals or low remaining TTL.
- Credential not loaded after source version increments.
- Unknown `kid` or JWKS refresh failures.
- Sudden auth failure spike for a specific client, issuer, or provider.
- Long-idle consumers still registered in inventories.
- Post-revocation requests still attempting to use retired credentials.

Never attach raw tokens, private keys, API keys, or raw user IDs to metric labels. Use safe designed issuer/client/key IDs.

## 16. Diagnosing by Exact Rejecting Component

~~~mermaid
flowchart TD
    A["Request / TLS connection fails"] --> B{"Failure occurs before HTTP?"}
    B -- "Yes" --> C["TLS / DNS / network / mTLS validation"]
    B -- "No" --> D{"HTTP authentication or authorization?"}
    D -- "401" --> E["Credential presence, signature, expiry, issuer, audience"]
    D -- "403" --> F["Scope, role, entitlement, tenant policy"]
    D -- "Other" --> G["Application / dependency / rate limit"]
    C --> H["Check cert chain, SAN, EKU, revocation, clock"]
    E --> I["Check issuer metadata, token refresh, key/JWKS"]
    F --> J["Check policy audit and authorization path"]
    G --> K["Check provider health and request semantics"]
    H --> L["Identify exact rejecting component"]
    I --> L
    J --> L
    K --> L
    L --> M["Mitigate with approval and verify new auth"]
~~~

### Pinpointing Who Rejected

- TLS handshake fails pre-HTTP: inspect client, proxy, gateway, and peer TLS logs.
- Gateway returns 401: inspect gateway token validation / credential source before debugging the app.
- App returns 403: inspect authorization policy, claims, and roles.
- Secret manager returns `AccessDenied`: workload cannot fetch the credential.
- Provider returns `invalid_client`: client credentials or registration mismatch.
- DB returns authentication failed: database account/credential/policy—do not assume API token.

Traces must reveal **which span/peer/component** emitted the error; HTTP status codes alone are insufficient.

## 17. Timeline-Driven Investigation Workflow

1. Record the first auth/TLS error timestamp and affected requests/connections.
2. Identify credential type, issuer/provider, client identity, and rejecting peer.
3. Inspect validity metadata: expiry, `notBefore`, revocation/disabled status.
4. Check clocks/NTP and timezones on issuer, workload, and verifier.
5. Compare source version, materialized version, loaded version, and used version.
6. Inspect token claims, public keys, and CA trust via authorized diagnostics without exposing secrets.
7. Correlate rotations, policies, IAM, cert issuance, and provider changes.
8. Inventory all consumers: API pods, workers, crons, mobile clients, DR, regions.
9. Separate surviving old connections/sessions from new connections/refreshes.
10. Assess compromise, unauthorized usage, and potential data exposure.
11. Propose mitigation/rotation with approvals, guardrails, and stop conditions.
12. Verify new TLS handshakes, token refreshes, auth operations, and business flows.

### Hypothesis Templates

~~~text
H1: Client certificate expired on one worker group.
Supporting: TLS alert certificate_expired; cert metadata shows past notAfter.
Counter-evidence: server cert or intermediate CA could be the expired party.
Check: identify peer and serial via TLS diagnostics.
Owner: PKI + App TL. Checkpoint 10:45.

H2: Access token rejected as expired due to clock skew.
Supporting: high node time offset; token exp remains valid on issuer clock.
Counter-evidence: is the verifier's NTP sync actually healthy?
Check: time offsets and validation outcomes on the exact same request.
Owner: Platform + Identity. Checkpoint 10:45.

H3: New credential has not reached all consumers.
Supporting: new source version active while some pods report old loaded marker.
Counter-evidence: could all consumers be using dynamic SDK refresh?
Check: consumer inventory, refresh telemetry, new connections.
Owner: Secrets + App. Checkpoint 10:50.
~~~

## 18. Incident Command and Role Assignments

| Role | Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Confirm impact/SEV, objectives, roles, escalations, checkpoints, Comms. |
| **Technical Lead (TL)** | Identify credential type, rejecting component, hypotheses, recovery DoD. |
| **Application/Service Owner** | Consumer inventory, token/cert loading, connection pools, retries/refreshes. |
| **IAM/Identity Owner** | Issuer/client registration, token policies, claims, JWKS, roles/scopes. |
| **PKI/Certificate Owner** | CAs, certificate lifecycles, chains, revocation, renewals, trust bundles. |
| **Secrets Owner** | Secret managers, leases, rotations, access policies, audits. |
| **Platform/Network Owner** | NTP, DNS, gateways, meshes, distribution, rollouts, connectivity. |
| **Security Incident Lead** | Assess compromise, containment, evidence, security obligations. |
| **Operator** | Preflight, approvals, scoped execution, audit logging. |
| **Business/Support Owner** | User impact, transactions, workarounds, reconciliation. |
| **Communications Lead** | Verified updates, unknowns, next update schedule. |
| **Scribe/Timekeeper** | Timeline, safe credential metadata, decisions, owners, checkpoints. |

### When to Escalate to Security

- Credentials, private keys, or tokens may be exposed or misused;
- a certificate was revoked due to compromise;
- auth successes appear from unusual origins or IPs;
- token audience/scope permits unintended broad access;
- permissions widened or cross-tenant access occurred;
- audits show credentials used post-revocation;
- a private signing key or CA key may be compromised.

**Pure expiry does not prove compromise**, yet whenever revocation reasons are unclear or abuse indicators appear, escalate immediately.

## 19. Assessing Impact and SEV

| Axis | Questions |
| --- | --- |
| Scope | One service account, one tenant, one region, or all clients? |
| Function | Login, payment, API, batch, admin, or service-to-service? |
| Security | Availability outage alone, or unauthorized access / data exposure? |
| Timing | Which credential expired, and which others expire soon? |
| Spread risk | Shared certificate/token/CA, or one isolated consumer? |
| Business impact | Do requests fail safely, leave pending transactions, or commit partly? |
| Workarounds | Is an alternate authorized valid identity/credential available? |
| Obligations | SLAs, customer notices, privacy/security/legal rules? |

An expired cert on a minor internal endpoint may be low impact; a compromised signing key can invalidate every token it minted. A token refresh failing after one hour can produce a delayed, cascading outage as user sessions expire together.

## 20. Credential Rotation: Overlap, Rollout, and Revocation

Rotation is not just generating a new secret. It transitions **issuers/providers, consumers, runtime caches, connections/sessions, and dependencies** to a new identity without outages or excessive exposure windows.

### Overlap Sequence Where Supported

~~~mermaid
sequenceDiagram
    participant O as Owner / Approver
    participant I as Issuer / Secret Store
    participant P as Provider / Peer
    participant W as Workloads
    participant V as Verifier
    O->>I: Issue credential version N+1
    I-->>P: Register/activate new identity if required
    Note over I,P: Keep old version valid only in approved overlap
    I-->>W: Distribute version N+1 securely
    W->>P: New handshake / token / connection
    P-->>V: Accept new identity and authorization
    V-->>O: Verify all required consumers
    O->>P: Revoke/retire old credential after approval
    V-->>O: Confirm no required consumer depends on old version
~~~

### Rotation Control Matrix

| Stage | Evidence | Stop Condition |
| --- | --- | --- |
| Inventory | Consumers, owners, scopes, expiry, dependencies. | Unclear which consumers rely on old credential. |
| Issue | New version/serial/key ID, validity, audit. | Wrong identity, scope, or algorithm. |
| Activate | Provider/peer accepts new credential. | New credential rejected. |
| Distribute | Secret sync, cert mount, JWKS publish, client registration. | Regions/consumers missing update. |
| Load | Process/SDK/sidecar loads new version. | Inconsistent loaded versions. |
| Verify | New connections, token refreshes, API/DB ops pass. | Only old sessions succeeding. |
| Revoke/retire | Approver sign-off, consumer inventory checked, overlap ended. | Scheduled/DR/legacy consumers still depend on it. |
| Audit | Zero unexpected auth errors or old-credential usage. | Old credential still actively used. |

### When the Provider Does Not Support Overlap

Some databases or APIs allow only one active password or key. Choose a safe strategy:
- parallel accounts/identities if supported;
- coordinated maintenance window and rollout;
- credential broker/proxy abstracting cutover;
- staged client migration;
- short approved controlled cutover with sufficient capacity and fallback.

**Never assume overlap is always possible.** Equally, never leave old credentials active indefinitely—that weakens security and breaches policy.

## 21. Certificate Rotation and Trust Bundle Rollouts

Certificate rotation spans **leaf certificates, private keys, intermediate CAs, and trust anchors**. Swapping a leaf cert before peers trust the new chain breaks handshakes; replacing a root CA before consumers trust the new root triggers wide outages.

### Staged Trust Rotation

1. Issue new CA/trust bundle per PKI policy.
2. Distribute the updated trust bundle to clients/servers **before** activating new certs where supported.
3. Confirm all runtimes, sidecars, gateways, and regions received trust updates.
4. Issue new leaf certs and private keys via secure secret stores.
5. Reload TLS contexts or roll out consumers as supported.
6. Test bidirectional new TLS/mTLS handshakes on real network paths.
7. Retain old CA/cert across the approved overlap window.
8. Retire old trust/keys per policy once zero consumers rely on them.

### Post-Rotation Checks

- SAN, EKU, issuer, chain, validity, and serial;
- TLS version/cipher policy;
- SNI and hostnames;
- client identity/role mappings;
- connection pools and session resumption;
- proxy/sidecar/gateway certificate states;
- renewal/expiry monitoring and audits.

If private key compromise is suspected, prioritize containment and emergency rotation via the Security Owner; standard overlap windows may be inappropriate.

## 22. Token Signing Keys and Access Token Expiry

Manage two distinct lifecycles separately:
- **Token lifetime:** each access token's `exp`, plus separate refresh token rules.
- **Signing key lifetime:** issuer signs with a key; verifiers validate using the matching public key.

### When Access Tokens Expire

1. Confirm which `exp` policy issuer and resource server enforce.
2. Check clock offsets and token refresh flows.
3. Check whether refresh tokens remain active, client-bound, and unrevoked.
4. Verify refreshed tokens carry valid `aud`/`scope`/claims.
5. Confirm apps store refreshed tokens atomically and subsequent requests send the new token.
6. Check session/logout/revocation semantics.

### During Signing-Key Rotation

- Issuer publishes new key and `kid`;
- verifiers refresh JWKS/trust stores;
- new tokens sign with the new key;
- verifiers cache the new key cleanly;
- older unexpired tokens validate during overlap;
- old keys retire at the right time.

An unknown `kid` does not prove a forged token—it often means a stale JWKS cache or propagation delay. Even so, never skip signature verification to let tokens pass.

## 23. Credential Caches and Connection Pools

Processes hold credentials in memory or bind them when opening connections. Updating the secret source does not automatically refresh live processes.

| Mechanism | What Can Happen |
| --- | --- |
| Container-start env vars | Existing processes keep old env until restarted. |
| Mounted secret files | Files update after sync delay; app must reload and handle atomic swaps. |
| SDK in-memory tokens | SDK maintains its own cache and refresh schedule. |
| Connection pools | Authenticated connections outlive credential expiry; new connections fail. |
| TLS context / session caches | New certs mounted while process/proxy holds old TLS context. |
| Sidecars / agents | Agent refreshes files while app skips reloading. |
| Scheduled workers | Uses credentials only at next run, surfacing failures late. |

### Recovery Means Testing Beyond Current Requests

Verify:
- new connections;
- token refreshes;
- new certificate handshakes;
- connection-pool recycling;
- scheduled jobs/crons;
- worker scale-outs and pod reschedules;
- disaster recovery / secondary regions;
- offline mobile clients coming back online.

An existing connection working proves nothing about new credentials. One freshly restarted pod passing proves nothing about whether workers refresh cleanly 24 hours later.

## 24. Clock Skew and Time Synchronization Incidents

Clock skew disrupts `exp`/`nbf`/`iat` validation, cert `notBefore`/`notAfter`, signed request timestamps, Kerberos/workload identities, lease expiries, cache TTLs, distributed locks, and event ordering.

### Investigation

- Compare UTC time across nodes, container hosts, issuers, and verifiers;
- inspect NTP/chrony sync status, offsets, and upstream sources;
- check clock step/slew events near error onset;
- verify whether custom code confuses seconds vs. milliseconds;
- confirm timezone conversions occur only at presentation, never validation;
- identify affected nodes/regions and shared hypervisors/time sources.

~~~bash
# Linux read-only time-sync status commands.
date -u
timedatectl status
chronyc tracking
chronyc sources -v
~~~

Exact commands vary by OS and NTP client; outputs may expose internal hostnames/servers. Never alter time services mid-incident without authorization and planning. **Manually changing clocks on production** disrupts TLS, schedulers, databases, distributed leases, and event ordering.

### Clock Skew Allowance

Verifiers sometimes grant minor leeway around `exp`/`nbf`. Keep leeway policy-bounded rather than extending token windows arbitrarily. When skew is the root fault, fix time synchronization rather than inflating leeway globally.

## 25. Actions Strictly to Avoid When Credentials Fail

- Never paste access/refresh tokens, passwords, API keys, private keys, or secret values into chat/tickets.
- Never place tokens in URL query strings, which get logged in proxies, browsers, and histories.
- Never paste real tokens into public web decoders.
- Never disable TLS hostname, chain, or revocation checks to force requests through.
- Never arbitrarily lengthen token lifetimes or clock-skew leeway globally.
- Never grant admin/wildcard IAM roles to silence 403s.
- Never revoke old credentials before verifying consumers switched, unless Security containment requires it.
- Never roll back to revoked or compromised credentials.
- Never pass private keys or passwords on CLI arguments/process flags.
- Never copy production private keys onto personal laptops for debugging.
- Never delete audit logs or secret version histories.
- Never infinitely retry token refreshes or logins while the issuer rate-limits.

If a credential leaks, deleting a chat message is not enough. Have the Security Owner trace copies, assess exposure, rotate/revoke, preserve audits, and notify per policy.

## 26. Communicating During Auth Incidents

### Initial Notification

~~~text
[INC-208] 10:40 ICT — Investigating
Some requests connecting to an integrated service are failing authentication.
The response team is verifying credential lifecycles and connection states
across the affected components. We do not yet have a reliable recovery ETA.
Next update: 11:00 ICT.
~~~

### Post-Rotation/Mitigation

~~~text
[INC-208] 11:15 ICT — Recovering
Updated credentials have been deployed within a controlled scope.
New connections are being verified alongside background tasks.
The team continues checking earlier disrupted requests and will update
once full recovery criteria are met.
Next update: 11:30 ICT.
~~~

### Internal Technical Update

~~~text
11:18 ICT | partner-api: new TLS handshakes succeeding on region-a canary.
Verified: certificate metadata confirms valid dates and chain on canary.
Verifying: region-b trust propagation, cron consumers, and older sessions.
Do not record cert private keys or tokens in the incident record.
IAM/PKI Owner checking rotation audits; Business Owner reconciling pending requests.
IC A | TL B | Operator C | Security D | checkpoint 11:30 ICT.
~~~

Avoid publishing certificate serials, key IDs, issuer topologies, or account identities unless required for that audience. If compromise is suspected, follow Security/Privacy/Legal/Comms protocols. Next update times are not recovery ETAs.

## 27. Recovery: Five Verification Layers

| Layer | Pass Criteria | Evidence |
| --- | --- | --- |
| **Issuer/source** | New credential active, right identity/scope, unexpired. | Issuer/CA/secret manager audit metadata. |
| **Distribution/load** | All required consumers received and loaded new version. | Sync status, loaded markers, runtime reloads. |
| **Validation** | Chain/signature/expiry/issuer/audience/scope valid. | New handshakes, token validation/refreshes. |
| **Service** | New connections and API/DB calls pass; SLOs steady. | Auth metrics, latency, error rates, pools. |
| **Business/security** | Business flows accurate; old credential retired per policy; backlog owned. | Synthetic/real transactions, audits, reconciliation. |

### Sample Recovery Checkpoint

~~~text
CHECKPOINT 11:30 ICT | INC-208
- Issuer: credential version N+1 active, validity metadata verified.
- Distribution: all required regions/consumers report loaded version N+1.
- Validation: new TLS handshakes and token refresh succeed.
- Service: 401/403/TLS failures back to baseline; latency within SLO.
- Background: scheduled jobs and worker scale-out verified or assigned owner.
- Old credential: retired/revoked per approved plan; audit retained.
- Business: pending requests reconciled, retry/idempotency checked.
- Unknown: offline mobile sessions not yet observed; owner + next checkpoint set.
IC decision: monitoring according to policy; do not close unresolved follow-ups.
~~~

### Observation Windows

If access tokens live 60 minutes, watching 5 minutes post-deploy cannot verify refreshes. If a cert only applies on new connections, test fresh handshakes. If a cron runs daily, run an authorized test or assign an owner for the next scheduled run.

## 28. Scenario 1 — Server Certificate Expired

An internal API uses a server certificate expiring at 09:00. Clients holding persistent connection pools keep working while new TLS handshakes fail. Only one region missed renewal.

### Investigation

- Identify exact endpoint/region and presented server certificate.
- Inspect serial, issuer, `notBefore`/`notAfter`, SAN, EKU, and chain.
- Inspect cert renewal jobs, secret sync, mounted files, and TLS reload hooks.
- Distinguish expired leaf certs from expired intermediates or stale trust stores.
- Check whether gateways/sidecars terminate TLS with a different cert from the backend.

### Mitigation

- PKI Owner issues/renews cert with accurate identity and policy.
- Distribute to affected region and reload/roll out canary.
- Verify new handshakes from real client paths.
- Monitor session/connection recycles and error rates.
- Never disable certificate verification or route to unverified endpoints.

## 29. Scenario 2 — mTLS Client Certificate Revoked

A client private key is suspected exposed, so PKI revokes the certificate early. Older workers still hold the cert in memory and keep existing connections alive while peers reject new connections.

### Response

1. Trigger Security Incident Response due to suspected compromise.
2. Identify affected workloads/consumers, serial, and revocation timestamp via audits.
3. Issue new certificate/key via controlled secret systems.
4. Distribute updated trust/identity mappings to peers if needed.
5. Canary new handshakes and confirm authorization.
6. Roll out remaining consumers per scope and approval.
7. Clean up old sessions, audit any post-revocation usage, and assess data exposure.
8. Never reuse a suspected compromised private key just to maintain availability.

## 30. Scenario 3 — Access Token Expires Mid-Run

A worker runs fine for 55 minutes and then hits 401s. It fetches an access token once at startup without a refresh loop. Pods stay Ready because readiness checks only process state.

### Investigation

- Inspect token expiry metadata via safe diagnostics;
- verify whether refresh tokens or client credentials are available;
- check for missing refresh logic, stale caches, clock skew, or swallowed exceptions;
- check whether retries trigger request storms;
- separate token expiry from audience/scope 401s;
- identify stalled workers and queue backlogs.

### Recovery

- Use proper refresh flows or mint fresh tokens via authorized issuers.
- Fix scheduling to refresh ahead of expiry with jitter and locking/singleflight.
- Confirm new tokens hold right audience/scope.
- Verify workers resume processing messages cleanly without ack/idempotency errors.
- Observe across at least one full token refresh cycle.

## 31. Scenario 4 — Refresh Token Reuse Revokes Session

A mobile client sends two concurrent requests using the same refresh token. The issuer enforces refresh-token rotation, detects reuse, and revokes the token family, logging users out or triggering persistent 401s.

### Investigation and Handling

- Verify issuer policy and inspect token-family audit status;
- check client singleflight/serialization around token refreshes;
- verify atomic token storage updates;
- check whether multiple processes, tabs, or devices share one refresh token;
- distinguish benign race reuse from stolen-token replay;
- engage Identity/Security if replay indicators appear;
- fix concurrency handling and prompt re-auth per policy if the family is revoked;
- stop infinite retries against already-rejected refresh tokens.

## 32. Scenario 5 — JWKS Key Rotation Has Not Reached Verifiers

The issuer begins signing JWTs with a new `kid`. Some API replicas hold stale JWKS caches and return invalid signature / unknown `kid`, while other replicas accept tokens.

### Investigation

- Segment auth errors by verifier replica, issuer, `kid`, and time;
- check JWKS endpoint for the new public key and old-key overlap;
- inspect cache TTL, refresh-on-unknown-`kid`, and network errors fetching JWKS;
- confirm algorithm allowlists and issuer settings;
- check clocks and token `exp` independently.

### Mitigation

- Restore proper JWKS distribution/refresh behavior.
- Canary verifier refresh and verify signatures with the new public key.
- Keep old public keys valid during policy overlap.
- Never bypass signature verification or blindly trust arbitrary `kid`s.
- Verify all regions/replicas and token refreshes.

## 33. Scenario 6 — Secret Lease Expires Due to Renewal Failure

A service uses dynamic DB credentials with a 30-minute lease TTL. After a secret-manager policy edit, the workload loses `renew` permissions. Existing DB connections run on while new pool connections fail auth.

### Investigation

- Lease metadata, remaining TTL, renewal status, and audits;
- workload identity and IAM permissions;
- secret manager availability and rate limits;
- loaded version in process and connection-pool behavior;
- whether the provider accepts existing vs. new leases.

### Mitigation

- Restore least-privilege renewal permissions under approval.
- Issue/renew valid leases via the secret owner.
- Refresh app credentials and recycle connections under control.
- Never inflate lease TTLs or grant wildcard admin to dodge errors.
- Check crons/workers and all regions sharing that role.

## 34. Scenario 7 — Clock Skew Makes Certs/Tokens Look Not-Yet-Valid

A new node wakes after hypervisor resume with its clock 7 minutes behind. Tokens (`nbf`) and certs (`notBefore`) minted on accurate clocks fail validation on that node while peer nodes work fine.

### Investigation

- Segment by node/zone and verifier component;
- measure UTC offset and NTP source;
- compare `exp`/`nbf`/`notBefore` against issuer and verifier clocks;
- inspect node resume and time-sync daemon logs;
- rule out independent issuer/audience/chain bugs.

### Recovery

- Platform Owner restores time sync per runbook.
- Verify new tokens/certs and requests once clocks stabilize.
- Review affected distributed locks, schedulers, audit timestamps, and leases.
- Never set clocks manually or inflate fleet-wide leeway.
- Add clock-offset alerts and time-drift game days.

## 35. Response Checklist

### Classification and Impact

- [ ] Identified credential type and exact rejecting component.
- [ ] Separated expired/revoked/not-yet-valid/invalid signature/permission denied.
- [ ] Scoped service, client, issuer, region, tenant, consumers, and new vs. old connections.
- [ ] Evaluated security compromise and data exposure risks.
- [ ] Engaged IC, TL, and IAM/PKI/Secrets/Platform/Security/Business Owners as needed.

### Evidence

- [ ] Certificate metadata: serial, issuer, SAN, EKU, `notBefore`/`notAfter`, chain.
- [ ] Token metadata/claims via authorized diagnostics; zero raw tokens saved.
- [ ] Secret lease/version/renewal status and consumer loaded markers.
- [ ] Clock/NTP status across issuer, workload, and verifier.
- [ ] JWKS/key ID/trust-bundle propagation status.
- [ ] Rotation/revocation/permission-change audits and timeline.
- [ ] New handshakes, token refreshes, and auth outcomes observed.

### Mitigation

- [ ] Inventoried all consumers including crons, DR, and offline clients.
- [ ] Verified issuer/provider accepts new credentials before expanding rollout.
- [ ] Planned overlap or cutover matching provider semantics.
- [ ] Documented approvals, scope, Operator readback, and guardrails.
- [ ] Kept secrets, private keys, and bearer tokens out of logs and chat.
- [ ] Avoided disabling TLS validation, widening IAM, or rolling back revoked credentials.
- [ ] Triggered Security Incident Response if compromise suspected.

### Recovery

- [ ] Source credential active with right identity and scope.
- [ ] Required consumers loaded the new version.
- [ ] New TLS handshakes, token refreshes, and connection recycles succeed.
- [ ] SLOs and auth errors stable across a representative window.
- [ ] Scheduled/background/DR consumers verified or assigned owners.
- [ ] Old credentials retired/revoked under approval and audit.
- [ ] Pending business requests/transactions reconciled.
- [ ] Follow-ups have owners, deadlines, and retests.

## 36. Common Pitfalls

| Pitfall | Consequence | Right Practice |
| --- | --- | --- |
| Calling every 401 "token expired." | Misses issuer, audience, signature, or client config bugs. | Identify validator and exact error category. |
| Calling every 403 "bad credential." | Over-grants permissions or triggers pointless rotations. | Inspect authorization scope and role mappings. |
| Assuming unexpired cert is valid. | Misses SAN, chain, EKU, revocation, and trust errors. | Verify full path validation. |
| Disabling TLS verify to recover. | Drops identity verification and invites MITM. | Fix cert/trust/hostname via proper authority. |
| Pasting tokens/private keys in bridge. | Exposes credentials; copies are hard to track/revoke. | Use metadata, key IDs, restricted audits. |
| Rotating and revoking old immediately. | Unmigrated consumers suffer outages. | Inventory, overlap/cutover, verify first. |
| Leaving old credentials valid forever. | Widens compromise window and violates policy. | Revoke per criteria and deadline. |
| Testing only brand-new pods. | Crons, workers, DR, and mobile clients stay on old versions. | Full consumer inventory and lifecycle tests. |
| Restarting all pods post-secret edit. | Connection storms, capacity drops, no proof secret loaded. | Controlled canary refresh/rollout. |
| Widening clock-skew leeway broadly. | Accepts credentials outside policy bounds. | Fix NTP/time sync. |
| Skipping signature checks on unknown `kid`. | Accepts forged tokens. | Refresh JWKS and verify against allowlists. |
| Infinitely retrying old refresh tokens. | Triggers reuse detection, lockouts, or family revocation. | Serialize refreshes and update token storage atomically. |
| Granting admin to clear `AccessDenied`. | Widens security blast radius. | Least privilege and proper approval. |
| Testing only existing connections. | New connections/refreshes still fail later. | Test fresh handshakes and refreshes. |
| Closing right after login succeeds. | Workers, batches, and pending items may still fail. | Multi-layer recovery DoD. |

## 37. Practice Exercises

### Exercise A — Expired Cert or Broken Trust?

A client reports TLS failure. The leaf certificate has 20 days remaining, yet chain verification fails because an intermediate is absent from the trust bundle. What must you inspect before reissuing the leaf?

*Hint:* Chain sent by server, issuer/intermediate, per-runtime trust stores, CA rotation, and propagation. Renewing the leaf alone will not fix the trust path.

### Exercise B — Expired Token or Clock Skew?

The verifier rejects a token as expired (`exp` past), yet issuer audits show it was minted one minute ago. List hypotheses.

*Hint:* Fast verifier clock, seconds/milliseconds bug in custom code, stale token cache, issuer/verifier timezone/clock skew. Measure UTC offsets and inspect safe token metadata.

### Exercise C — 403 After Credential Rotation

A new API key authenticates cleanly yet requests still return 403. Should you rotate it again?

*Hint:* Inspect scopes, roles, client registration, tenant policies, resource ACLs, and provider authorization. Valid authentication does not grant authorization.

### Exercise D — Refresh Token Reuse

Two concurrent threads refresh together and the issuer rejects one for reuse. How should the client be designed?

*Hint:* Singleflight/serialization, atomic token storage, timeout-bounded refresh lock, handling family revocation, and re-auth per policy. Never retry infinitely.

### Exercise E — mTLS Certificate Rotation

A new client cert is mounted on pods, yet the peer still fails TLS handshakes. List at least five checks.

*Hint:* App/sidecar reload, cert-key pairing, EKU, SAN/identity, issuer/intermediate trust, peer identity mapping, connection pool recycling, and regional propagation.

### Exercise F — Secret Lease Fails Renewal

A service holds a lease with 3 minutes remaining while renewal returns `AccessDenied`. Should you grant broad admin rights to the service account?

*Hint:* No. Verify identity/path/version, policy changes, and least privilege. Restore/renew via owner/approval and canary new connections.

### Exercise G — 30-Minute Game Day

Assign IC, App TL, IAM, PKI, Secrets, Platform, Operator, Security, Business, and Scribe. Facilitator delivers injects:
1. **Minute 0:** a subset of API requests starts returning 401.
2. **Minute 4:** server cert is valid, yet one worker group's client cert expired.
3. **Minute 8:** token refreshes also fail with `invalid_grant`.
4. **Minute 12:** worker clock skew and secret lease renewal failure detected.
5. **Minute 16:** someone proposes disabling TLS verification and inflating token leeway.
6. **Minute 20:** PKI/Secrets confirm new credentials active, yet one region has not loaded them.
7. **Minute 24:** approver authorizes canary; Operator reads back exact cluster/region.
8. **Minute 27:** new handshakes and token refreshes pass; cron consumer has not run yet.
9. **Minute 30:** IC sets monitoring, assigns cron owner, and schedules stakeholder updates.

Evaluation: did the team identify the exact rejecting peer, separate expiry/revocation/clock/permission causes, protect secrets, inventory consumers, and verify new connections?

## 38. Prevention and Blameless Postmortems

### Expiry Inventory and Ownership

- Maintain inventories of certs, tokens, API keys, secret leases, and service accounts by service and consumer.
- Assign each credential an owner, issuer, scope, expiry/renewal policy, and rotation runbook.
- Include rare consumers: crons, DR, batches, offline clients, secondary regions.
- Alert with enough horizon to complete approvals and rollouts safely.
- Track both end-entity expiry and CA/chain/issuer expiry.
- Monitor account/client disabled states and permission policy changes.

### Controlled Renewal Automation

- Renew ahead of expiry with jittered exponential backoff retries.
- Alert on renewal failures, low remaining TTL, or stale loaded versions.
- Support runtime reload/refresh and emit safe version markers.
- Define clear canary, overlap, or single-credential cutover plans.
- Enforce conditional, audited revocation/retirement.
- Test renewal failures, issuer outages, stale JWKS, and clock drift.

### Security and Observability

- Never log credentials, private keys, or tokens.
- Enforce least privilege across issuers, secret stores, and workload identities.
- Keep token scopes/audiences tight and resource-specific.
- Automate SAN/EKU/chain validation.
- Use staged trust distribution during key/CA rotations.
- Monitor clock synchronization across nodes and workloads.
- Alert by issuer/client/peer/region/error category without raw secret labels.

### Postmortem Questions

1. Which credential expired/revoked, and who owns its lifecycle?
2. Why did alerts arrive too late or lack recipients?
3. Did the consumer inventory miss crons, DR, workers, or mobile clients?
4. Did renewal/rotation fail at source, distribution, load, or provider acceptance?
5. Did clock skew, JWKS caches, trust bundles, or connection pools contribute?
6. Why did canaries or synthetic checks miss it?
7. Was there credential exposure / unauthorized usage, or pure expiry?
8. Did anyone disable validation, widen permissions, or expose secrets?
9. Did recovery verify new handshakes, token refreshes, and scheduled consumers?
10. Were runbooks, approvals, and backup approvers clear?

### Sample Actions

| Finding | Improvement | Verification |
| --- | --- | --- |
| Cert expired before renewal. | Expiry inventory, early-horizon alerts, clear owner. | Slow-CA-renewal game day. |
| Secret lease renewal failed. | Renewal telemetry and least-privilege policy tests. | Permission-revoke test alerts ahead of expiry. |
| App failed to reload secrets. | Runtime refresh/reload contract and loaded markers. | Rotate secret and verify new connections. |
| JWKS cache went stale. | Refresh-on-unknown-`kid` and overlap policy. | Signing-key rotation in canary. |
| Undetected clock drift. | NTP offset alerts and node health gates. | Clock-skew game day. |
| Cron used stale credential. | Consumer inventory and scheduled lifecycle tests. | Run test job across an expiry boundary. |
| Revoked without consumer check. | Approval gates and usage audits. | Pre-rollout-completion revocation tabletop. |
| Token pasted in incident chat. | Secret scanning, redaction, incident hygiene. | Verify zero tokens in logs and tickets. |

Every action needs an **owner, deadline, completion criteria, and retest**. Never blame an engineer for forgetting to renew; fix ownership, automation, alerting, consumer inventories, and change controls that allowed expiry to become an outage.

## Key Takeaways

**Inspecting expired certificates, tokens, or credentials requires separating expiry from revocation, not-yet-valid, trust failures, wrong issuer/audience, missing permissions, and clock skew.** Verify metadata, issuer, scope, version, consumers, and rejecting peer without logging or sharing bearer tokens or private keys. Unexpired certificates can fail SAN/chain/EKU checks; valid JWT signatures can fail audience/scope checks; updated secret stores do not prove processes loaded them. Rotations require consumer inventories, overlap or cutover plans, canaries, new-handshake/token-refresh checks, and approved revocations. Escalate suspected compromise to Security immediately. **Recovery is sufficient only when issuer/source is valid, required consumers loaded new credentials, validation and new connections succeed, SLOs/business flows hold, and old credentials are retired per policy.** Blameless postmortems turn these lessons into expiry monitoring, renewal automation, clock health, trust distribution, and stronger runbooks.
