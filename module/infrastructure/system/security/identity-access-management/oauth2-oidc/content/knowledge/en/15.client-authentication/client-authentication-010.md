# Monitoring errors and revoking compromised client credentials

In OAuth 2.0 and OpenID Connect (OIDC), a **client credential** is the information or key proving the identity of an OAuth client when it needs to authenticate to the Authorization Server (AS). A credential can be a client secret, a private key used for `private_key_jwt`, a TLS certificate used for mTLS, or another registered authentication mechanism. If a credential is exposed, an attacker can impersonate the client, request tokens using permissions granted to the client, or abuse stolen refresh tokens/grants within policy limits.

Therefore, systems need to monitor client authentication failures, detect signs of anomalous usage, manage credential lifecycles, and maintain emergency revocation/rotation procedures. Revoking a credential prevents subsequent client authentications with that credential, but it does not automatically guarantee that all previously issued access tokens lose validity immediately. Coordination with grant management, refresh tokens, token revocation, and Resource Servers is required to limit the window of impact.

This lesson falls within general OAuth 2.0/OIDC scope, applicable to web servers, SPAs, native apps, workloads, APIs, and services. The principles do not depend on Java, Spring, or any specific framework.

## 1. What is a client credential?

An OAuth client is an application requesting permission to access resources via the Authorization Server. For a **confidential client**, the AS can authenticate the client at the token endpoint using a registered credential. The credential proves that the client sending the request is that registered client; it does not prove an end user has authenticated, nor does it replace an access token.

Common credential/method types:

| Method | How the client proves itself | What needs protection |
| --- | --- | --- |
| `client_secret_basic` | Sends `client_id` and `client_secret` via HTTP Basic at the token endpoint. | Secret must be kept in a backend/secret manager; never embedded in publicly distributed apps. |
| `client_secret_post` | Sends the secret in the request body. | Easily leaked via body logging; use only when forced by AS/client compatibility and enforce strict redaction. |
| `private_key_jwt` | Client signs a JWT assertion with a private key; AS verifies using the registered public key. | Protect private key, manage `kid`, assertion lifetime, and replay prevention with `jti`. |
| mTLS (`tls_client_auth` or `self_signed_tls_client_auth`) | Client proves possession of the TLS certificate's private key over the connection. | Manage private keys, certificates, trust chains, expiration, and certificate revocation processes. |
| `none` | Client has no client authentication secret/key at the token endpoint. | Intended for public clients; must use safeguards like Authorization Code Flow with PKCE rather than pretending to protect via embedded app secrets. |

The AS may publish supported methods in metadata, such as `token_endpoint_auth_methods_supported`. Clients must use the exact registered method. Never automatically switch to a weaker method when authentication fails.

### 1.1. Client ID is not a secret

`client_id` is a client's identifier and regularly appears in authorization requests, logs, or app configs. It is not an authentication credential. Exposure of `client_id` by itself is not equivalent to exposing `client_secret` or a private key.

Nevertheless, a client ID remains useful data for analyzing activity and identifying targets. Never treat a client ID as a password or use it as proof that a request came from the legitimate client.

### 1.2. Public clients cannot keep long-lived secrets

Native apps, browser-based SPAs, and apps distributed to user devices generally cannot protect a shared secret safely. Secrets packaged in binaries, JavaScript, or client-side config files can be extracted. Such clients normally register with method `none`, use Authorization Code Flow with PKCE, and enforce secure redirect URIs/deep links.

Never create a shared `client_secret` and embed it into a mobile app or SPA assuming obfuscation will keep it secret. If a backend needs to hold credentials, place the credentials on the backend/BFF and have the public app call the backend under an appropriate protection mechanism.

## 2. Distinguishing client authentication failures from user authentication failures

An OIDC system has multiple authentication layers. Monitoring needs to distinguish errors at the token endpoint, authorization endpoint, Resource Server, and user session to avoid misdiagnosing root causes.

| Scenario | Layer where it occurs | Typical indicators | Initial handling |
| --- | --- | --- | --- |
| Wrong secret, mismatched key, or untrusted certificate | Client authentication at AS | `invalid_client` or TLS/authentication failure per implementation. | Check credential version, method, configuration, and request source. |
| Client not permitted to use grant/flow | Client policy at AS | May be `unauthorized_client` or equivalent error. | Check client registration and permitted grants. |
| Invalid, expired, or already-used authorization code/refresh token | Grant/token | `invalid_grant`. | Check transaction state, rotation, and signs of replay. |
| Unapproved or invalid scope | Permission request | `invalid_scope` or equivalent scope error. | Check registered/consented scopes. |
| Invalid access token at API | Resource Server | Typically `401` with `invalid_token` or matching response. | Check issuer, audience, signature, expiration, and token status. |
| Valid token with insufficient permissions | Resource Server | Typically `403` or `insufficient_scope`. | Check scopes, roles, and resource policies. |
| User enters wrong password/MFA fails | User authentication at OP | Failure inside login flow, not necessarily `invalid_client`. | Check sign-in policy and user account protection. |

Not every provider returns the same HTTP status or error body. Use protocol error codes and AS documentation, and avoid assuming every `401` means a wrong client secret. A valid client can still receive `invalid_grant` because a code or refresh token has expired.

## 3. Recording client authentication events securely

Logs are a vital data source for detecting exposed credentials, yet logs can also become a leak vector for credentials. Never log verbatim `Authorization` headers, client secrets, JWT assertions, access tokens, refresh tokens, ID tokens, cookies, or registration access tokens.

### 3.1. Fields to record

A client authentication event can record:

- UTC `timestamp` and request correlation ID.
- `client_id` and environment (`prod`, `staging`, `dev`).
- `token_endpoint_auth_method` or method used.
- `credential_version_id`, `kid`, or certificate serial number; these are version identifiers, not private keys/secrets.
- Endpoint, grant type, and outcome.
- Standardized error code, not the entire request body.
- Source IP, ASN, approximate geographic region, or workload identity if permitted by policy.
- User-agent/service name at the necessary level of detail.
- Gateway, AS, and workload request IDs for correlation.
- Frequency, failure counts, and tokens issued within a time window.

Collect network/device data only to the extent needed for security, adhering to privacy policies and retention limits. Never store excessive device fingerprints or unnecessary personal data.

### 3.2. Secret-free log example

```json
{
  "event": "oauth_client_authentication_failed",
  "timestamp": "2026-12-04T10:35:12Z",
  "request_id": "req-6c29f1",
  "client_id": "billing-worker",
  "environment": "production",
  "auth_method": "private_key_jwt",
  "credential_version_id": "signing-key-2026-02",
  "grant_type": "client_credentials",
  "error_code": "invalid_client",
  "source_network": "203.0.113.0/24",
  "result": "rejected"
}
```

The example contains no private keys, client assertions, secrets, tokens, or `Authorization` headers. The IP in the example is an illustrative documentation address.

### 3.3. Redaction at every layer

Redaction must be enforced at reverse proxies, API gateways, load balancers, application loggers, tracing agents, error reporting, APMs, and customer support systems. Redacting solely inside the application may be insufficient if a proxy logs the request before the application receives it.

Fields to filter or strip:

- `Authorization`, `Proxy-Authorization`, and session cookies.
- `client_secret`, `client_assertion`, `assertion`, and private key material.
- `access_token`, `refresh_token`, `id_token`, `token`, and `code`.
- `registration_access_token` or secrets used to manage dynamic client registration.
- Request/response bodies of token, revocation, introspection, and registration endpoints when credentials are present.

Never place tokens in URL query strings. If legacy systems must process URLs containing sensitive data, strip queries from access logs, analytics, `Referer`, and traces; prioritize moving to headers/bodies per protocol.

## 4. Monitoring signals and anomaly detection

An exposed credential can be used immediately, used after a delay, or probed only on certain endpoints. Do not rely on a single indicator. Combine failure rates, network sources, timing, grant types, credential versions, and token issuance volume for detection.

| Signal | Example | Possible meaning |
| --- | --- | --- |
| Spike in `invalid_client` | A client suffers hundreds of failures in minutes. | Misrotated secret, faulty rollout config, or attacker probing credentials. |
| Unusual new source | A client that normally runs only in cloud region A appears from another ASN/region. | Copied credential or unregistered new workload. |
| Multiple credential versions in a short window | A client alternates abnormally between old and new keys. | Broken rotation, inconsistent deployment, or old key reuse. |
| Spike in successful token issuance | Client Credentials issues tokens far above baseline. | Abused workload, retry loop, or hijacked credential. |
| Grant type shift | A client normally using `client_credentials` suddenly tries another grant. | Misconfiguration or behavior outside registered purpose. |
| JWT assertion errors | Invalid `iss`, `sub`, `aud`, `exp`, `jti`, or unknown `kid`. | Key mismatch, clock skew, replay, or unexpected private key usage. |
| Anomalous mTLS certificates | New serial/fingerprint or nearly expired certificate rejected. | Incomplete rotation, copied certificate, or wrong trust config. |
| Spike in revocation/introspection requests | Many requests to sensitive endpoints from unfamiliar sources. | Investigation activity, endpoint abuse, or integration bug. |

### 4.1. Establishing a baseline

A baseline should reflect how the client actually operates:

- Legitimate network sources, workload identities, regions, or deployment clusters.
- Active operating hours and batch/job schedules.
- Common grant types, scopes, audiences, and endpoints.
- Normal token issuance counts, refresh frequencies, and error rates.
- Deployed credential versions/`kid`/certificate serials.
- Approved release deployment windows and rotation schedules.

A baseline is not an immutable allowlist. Workloads can legitimately migrate or scale out; changes should be updated under control with an audit trail. Never automatically lock out a client solely because an IP changes if the architecture uses NAT, autoscaling, or dynamic egress gateways.

### 4.2. Distinguishing misconfigurations from attacks

A rollout can update most instances to a new secret while a few instances still use the old secret. The result is a spike in `invalid_client` even with no attacker present. Conversely, an attacker might use an exposed credential from a legitimate network source or during normal business hours.

During investigation, correlate deployment timestamps, config versions, credential version IDs, request sources, success counts, and client registration changes. Never log raw credentials to compare them; use registered version IDs or key IDs.

## 5. Operational metrics and alerts

Useful metrics include:

| Metric | Calculation | Suggested alert |
| --- | --- | --- |
| Client auth failure rate | Failed client authentications / total authentications by client and auth method. | Exceeds baseline within a time window. |
| `invalid_client` count | Count of `invalid_client` errors by client, source, and credential version. | Burst or never-before-seen source. |
| Token issuance rate | Tokens issued by client, grant type, and audience. | Abnormal surge or scopes/audiences differing from baseline. |
| Credential age | Elapsed time since secret/key/certificate was created or last rotated. | Credential exceeds lifecycle policy or approaches expiration. |
| Rotation completion | Percentage of instances using the new credential version. | Instances still using the old version past the rollout deadline. |
| Revocation latency | Time from revocation request until the system stops accepting the affected credential/token. | Exceeds defined response target. |
| Assertion replay detection | Count of duplicate `jti` values within the anti-replay window. | Any structurally valid replay or abnormal surge. |

Never apply one fixed threshold across all clients. A batch worker running once daily has a different profile from an API gateway serving thousands of requests per minute. Alerts should be segmented by client, environment, grant, and auth method.

### 5.1. Alert severity levels

- **Informational:** credential nearing expiration, rotation completed, approved configuration change.
- **Warning:** rising error rate, some instances still using old credentials, new request source without anomalous successes.
- **Critical:** confirmed credential exposure, successful authentication from an unauthorized source, exposed private key, refresh token family reuse, or anomalous token issuance.

Critical alerts require an on-call process and personnel authorized to disable clients/credentials. Never send secrets or tokens in tickets, chats, or alert notifications.

## 6. Lifecycle credential management

Client credentials need an explicit owner, purpose, environment, expiration, and change process. Avoid unowned secrets or credentials shared across multiple services.

A credential management record can include:

| Attribute | Example | Notes |
| --- | --- | --- |
| Client ID | `billing-worker` | Public identifier of the client. |
| Credential version | `secret-v4` | Non-sensitive version identifier. |
| Auth method | `client_secret_basic` | Must match AS configuration. |
| Owner | `billing-platform` | Team responsible for operations. |
| Environment | `production` | Never share credentials between prod and dev. |
| Created/expiry time | Creation date and rotation deadline | Alert prior to expiration. |
| Deployment scope | Permitted workloads/clusters | Restricts where the credential can be read. |
| Status | `ACTIVE`, `ROTATING`, `REVOKED` | Audited state transitions. |

### 6.1. Storage

- Use a secret manager, HSM, KMS, or managed credential vault suited to the credential type.
- Restrict read permissions by workload identity and least privilege.
- Separate dev, test, staging, and production environments.
- Never commit secrets to Git, container images, distributed config files, or pipeline logs.
- Never put private keys in environment variables or temp files if the platform offers safer mechanisms.
- Encrypt backups and control who can export/restore credentials.
- Audit read, create, rotate, disable, and revoke operations.

### 6.2. Least privilege for clients

How dangerous a leaked credential is depends on the client's permissions. Restrict grant types, scopes, audiences, redirect URIs, network sources, and administrative privileges to what is strictly necessary. Client Credentials should represent a specific workload/service rather than one client with system-wide admin rights for every job.

Isolate clients by service or trust boundary so one leaked credential does not compromise every workload. Never share secrets between production and non-production.

## 7. Rotating client secrets

Scheduled rotation reduces how long any single secret stays in use. Emergency rotation is used when secret compromise is suspected or confirmed. If the AS supports multiple valid secrets during a window, an overlap process can avoid downtime.

### 7.1. Rotation with overlap

1. Create a new secret at the AS or client management system via the supported mechanism.
2. Store the new secret in the secret manager under a new credential version ID.
3. Grant read permission for the new secret to authorized workloads.
4. Deploy workloads to read the new secret; monitor `invalid_client` rates and token issuance.
5. Confirm all instances use the new secret and no valid requests still use the old version.
6. Revoke the old secret at the AS.
7. Confirm the old secret is rejected and the new secret continues working.
8. Close the rotation, log an audit event, and update the inventory.

```mermaid
flowchart TD
    A[Credential v1 active] --> B[Create credential v2]
    B --> C[Store v2 in secret manager]
    C --> D[Roll out workloads using v2]
    D --> E{All instances switched?}
    E -- No --> F[Investigate old instances and config errors]
    F --> D
    E -- Yes --> G[Revoke v1 at Authorization Server]
    G --> H[Test v1 rejected, v2 succeeds]
    H --> I[Close rotation and record audit]
```

Not every AS supports two concurrent secrets. If only one secret is supported, plan cutover timing, synchronized rollout mechanisms, or a maintenance window. Never assume overlap is available.

### 7.2. Emergency rotation

If a credential is exposed, do not prolong an overlap window merely to avoid disruption. Prioritize blocking use of the old credential, creating a new credential from a trusted source, updating workloads, and revoking the exposed credential. If necessary, temporarily disable the client to halt new token issuance during investigation.

## 8. Key rotation for `private_key_jwt`

With `private_key_jwt`, the client signs client assertions with a private key. The AS verifies using the registered public key (typically via JWKS or registration metadata). When a private key is exposed, an attacker can sign assertions impersonating the client until the AS stops trusting the corresponding public key.

### 8.1. Managing `kid` and JWKS

- Each key has a unique `kid` within its key set and is tracked in inventory.
- Private keys reside only in an HSM/KMS or appropriate secret store; never publish private keys via JWKS.
- Public JWKs are published through a registered channel with integrity protection.
- Assertions use `iss` and `sub` matching client ID, `aud` matching the configured token endpoint/AS, short `exp`, and unique `jti`.
- The AS checks `jti` replay within an appropriate time window.
- Synchronize system clocks to avoid assertion errors caused by clock skew.

### 8.2. Planned rotation

1. Generate a new key pair in HSM/KMS.
2. Publish the new public key with a new `kid` via the agreed registration/JWKS mechanism.
3. Wait for the AS to ingest and trust the new public key, accounting for JWKS caching and propagation delay.
4. Switch workloads to sign with the new private key.
5. Monitor authentications with the new `kid` and assertion failures.
6. Remove the old public key from registration once certain no valid workloads still use it.
7. Destroy or archive the old private key per policy and investigative requirements.

### 8.3. When a private key is exposed

- Disable or remove the corresponding public JWK from the client configuration at the AS as soon as possible.
- If supported by the AS, disable the client or the `private_key_jwt` method during containment.
- Generate a fresh key pair from a clean HSM/KMS; never reuse the old private key.
- Update workloads, verify the new `kid`, and revoke the old key.
- Inspect assertion, token issuance, IP/ASN, audience, and grant logs over the exposure window.
- Evaluate issued tokens/grants and perform revocation or blocking at the Resource Server if needed.

Never merely delete the private key file from a repository and assume the incident is over. The old public key can remain trusted by the AS until removed/revoked on the client registration side.

## 9. Rotating mTLS certificates

With mTLS client authentication, the AS authenticates the client based on a TLS certificate and its relationship to the corresponding private key. Changing certificates requires updating both the client and trust/registration on the AS side.

### 9.1. Planned rotation

1. Issue a new certificate from a CA or self-signed process trusted by the AS.
2. Register the new certificate/public key per the configured mTLS method.
3. Deploy the new certificate and private key to authorized workloads.
4. Verify TLS handshake and client authentication succeed.
5. Monitor certificate serials/fingerprints in use.
6. Revoke or remove the old certificate once rollout completes.
7. Verify CRL/OCSP or the trust status mechanism used by the infrastructure.

### 9.2. When a certificate or private key is exposed

- Revoke the certificate at the CA or remove it from the AS's trust/registration.
- Block the exposed serial/fingerprint if the gateway/AS supports a denylist.
- Issue a new certificate and replace the private key; never merely renew an old certificate using the same compromised private key.
- Update workloads and verify the old certificate is no longer accepted.
- Evaluate whether the certificate was used in other systems; if shared, expand the response scope.

Revoking a certificate at a CA may not take effect immediately across all components if they cache status or skip revocation checks. Confirm how the AS/gateway refreshes trust and measure propagation time.

## 10. Incident response workflow when a client credential is exposed

When there are signs a credential has been exposed publicly, quickly triage the credential type, client, environment, and potentially impacted permissions. The following workflow serves as an operational framework; adapt it to AS capabilities and severity.

### Step 1: Confirm and scope

- Identify the client ID, environment, credential version, auth method, and owner.
- Identify whether the credential is a secret, private key, certificate, or registration access token.
- Identify where exposure occurred: repository, image, CI/CD logs, ticket, chat, artifact, public endpoint, or compromised host.
- Record discovery time, potential exposure window, and systems holding copies.
- Never copy the credential into tickets/chats to "verify" it; use version IDs, key IDs, or controlled evidence locations.

### Step 2: Containment

- If signs of active abuse exist, disable the affected client or credential at the AS as soon as possible.
- Revoke the old secret, remove the corresponding public key, or revoke the certificate depending on credential type.
- Block anomalous request sources at the gateway/WAF/network controls when supported by reliable evidence.
- Pause compromised workloads or isolate environments if the credential could have been extracted from runtime.
- If a client has multiple credentials, keep only verified clean credentials; never leave suspected credentials active for the sake of uptime.

### Step 3: Rotate to clean credentials

- Generate a new secret/key/certificate in a trusted management system.
- Update client registration and workloads.
- Use the new credential version ID/`kid`/serial to verify rollout.
- Test valid token requests and confirm the old credential is rejected.
- If service continuity is required, allow the new credential only after verifying deployment sources and access permissions.

### Step 4: Evaluate issued tokens and grants

- List tokens/grants issued to the client during the potential exposure window.
- Revoke related refresh tokens and grants if there is a basis to suspect abuse.
- Use token revocation/introspection or a Resource Server denylist if active access tokens must be blocked.
- Evaluate tokens by audience, scope, subject/workload, and accessed APIs.
- If the AS issues self-contained JWT access tokens and Resource Servers perform no state checks, determine the maximum remaining window during which old tokens remain accepted.

### Step 5: Investigate and recover

- Correlate logs across the token endpoint, gateway, AS, Resource Server, secret manager, CI/CD, and cloud audit trails.
- Look for credential usage from unfamiliar sources, spikes in token issuance, anomalous scopes/audiences, or unintended resource access.
- Check whether the credential was shared with other services; rotate any related copies.
- Restore workloads from clean artifacts/configs; close the intrusion vector used to steal the credential.
- Monitor closely post-recovery and configure alerts for the new credential version.

### Step 6: Close the incident

- Document the timeline, scope, containment actions, revocation results, and exact time the old credential stopped being accepted.
- Record impacted tokens/grants, accessed APIs, and data potentially read/modified.
- Update inventory, owners, rotation schedules, and runbooks.
- Review root causes: secret in Git, missing log redaction, overly broad secret manager permissions, shared credentials, or missing alerts.
- Implement improvements and re-test the revocation workflow.

```mermaid
flowchart TD
    A[Detect possible credential exposure] --> B[Classify client, credential, and scope]
    B --> C{Signs of ongoing abuse?}
    C -- Yes --> D[Disable client/credential and contain]
    C -- Unclear --> E[Rapid investigation with redacted logs]
    E --> D
    D --> F[Create clean credential and update workloads]
    F --> G[Test new credential, confirm old credential rejected]
    G --> H[Evaluate issued tokens, refresh tokens, and grants]
    H --> I[Revoke or block still-valid tokens when needed]
    I --> J[Investigate, recover, and monitor]
    J --> K[Update runbook and close incident]
```

## 11. Revoking credentials, clients, grants, and tokens

The following actions have different scopes of impact:

| Action | Primary impact | Do not assume |
| --- | --- | --- |
| Revoke client secret/key/certificate | That credential can no longer authenticate the client once the AS applies the change. | Previously issued access tokens automatically become invalid. |
| Disable client | Prevents the client from performing new actions per AS policy. | Every Resource Server immediately rejects old tokens if it does not check state. |
| Revoke refresh token | Prevents using the revoked refresh token to obtain new tokens. | Previously issued access tokens immediately become invalid. |
| Revoke grant/authorization | Revokes granted authorization within the scope supported by the AS. | Cached permissions on all systems update immediately without propagation. |
| Revoke access token | Requests the AS mark the token invalid per RFC 7009 and implementation. | Offline Resource Servers or local-only JWT verifiers know automatically. |
| Revoke certificate at CA | Marks the certificate untrusted under PKI. | Every TLS verifier updates status instantaneously. |

OAuth Token Revocation (RFC 7009) provides an endpoint for clients to request token revocation. Clients must use the published endpoint, HTTPS, and authenticate as required. How the AS handles related tokens, grants, or refresh token families can depend on the specification and implementation policy.

### 11.1. Tokens issued before credential exposure

Client credentials are typically used to obtain new tokens. Once a token is issued, Resource Servers verify the token via their own mechanisms. If an access token is a self-contained JWT and the Resource Server only verifies signatures/claims, revoking the client secret will not necessarily invalidate that token before `exp`.

Options to shrink the exposure window:

- Short-lived access tokens aligned with risk level.
- Token introspection so Resource Servers query token status at the AS.
- Denylists or session/grant state propagated to Resource Servers.
- Revoking refresh tokens/grants to prevent issuing new tokens.
- Blocking specific audiences/scopes or clients at the gateway/policy engine during severe incidents.

The choice depends on availability requirements, latency, AS connectivity, and how urgent immediate revocation is. Test actual propagation rather than relying solely on an API success message.

## 12. Dynamic Client Registration and administrative credentials

If the AS supports Dynamic Client Registration (DCR), a registration access token can allow reading or updating client registration metadata. This token can be just as dangerous as an administrative client credential and must be protected as a secret.

Never log registration access tokens or share them in tickets/chats. Restrict permissions and lifetimes within AS capabilities. When exposed, revoke or replace it via the provider's DCR mechanism, and audit changes to metadata, redirect URIs, JWKS URIs, and auth methods that occurred during the exposure window.

Never accept client registration changes based on an unauthenticated request. Every update to redirect URIs, JWKS, certificates, grant types, or credentials must be authenticated and audited.

## 13. Protecting client assertions and preventing replay

With `private_key_jwt`, the client assertion is a JWT used to authenticate the client at the token endpoint. The assertion typically contains these claims:

- `iss`: client ID.
- `sub`: client ID.
- `aud`: agreed Authorization Server/token endpoint per requirements.
- `exp`: short expiration.
- `iat`: issued-at timestamp.
- `jti`: unique identifier to detect replay.

The AS must verify the signature using the registered client key, check issuer/subject/audience/lifetime, and reject replayed `jti` values within an appropriate time window. Clients must synchronize clocks and never reuse assertions.

If logs contain full assertions, an attacker can harvest authentication data or material supporting replay within the validity window. Log `kid`, credential version, and verification result; never log full assertions.

## 14. Testing monitoring and revocation workflows

Testing should cover misconfiguration scenarios, expired credentials, simulated compromised credentials, and previously issued tokens. Run tests in a test environment with synthetic clients, secrets, keys, and data; never use real production credentials.

| # | Scenario | Expected result |
| --- | --- | --- |
| 1 | Client sends valid secret using registered auth method. | AS authenticates client and processes grant per policy. |
| 2 | Client sends wrong secret. | Request rejected; log contains `client_id`, auth method, and error code, without the secret. |
| 3 | Client uses unregistered auth method. | AS rejects; does not automatically fall back to a weaker method. |
| 4 | Client ID does not exist or credential mismatches. | AS returns protocol/implementation-appropriate error without leaking secrets. |
| 5 | `private_key_jwt` uses an unregistered `kid`. | Assertion rejected and event logged safely. |
| 6 | JWT assertion has wrong `aud` or `exp`. | AS rejects assertion; no token issued. |
| 7 | Assertion reuses a `jti`. | AS detects replay within anti-replay window and rejects. |
| 8 | mTLS uses an expired or untrusted certificate. | Handshake/client authentication fails; log records only appropriate serial/fingerprint. |
| 9 | Rotation with overlap, workloads switch to new credential. | All instances use new version; old credential revoked after confirmation. |
| 10 | Old credential revoked while one instance still uses it. | Instance receives errors; alert identifies old version and affected workload. |
| 11 | Simulated leaked secret used from a new source. | Anomaly alert triggers; containment runbook executes cleanly. |
| 12 | Client disabled after issuing a JWT access token. | Old token handled per RS policy; never assume automatic invalidation. |
| 13 | Refresh token/grant revoked. | Cannot continue obtaining new tokens via revoked credential/grant. |
| 14 | Logs/tracing capture token endpoint requests. | Secrets, assertions, tokens, and `Authorization` headers redacted at every layer. |
| 15 | Simulated leaked registration access token. | Token revoked/replaced and anomalous metadata changes audited. |

### 14.1. Testing revocation latency

Measure the time from executing a disable/revoke action until:

1. The AS rejects authentication with the old credential.
2. No valid workloads remain using the old credential version.
3. Related refresh tokens/grants can no longer issue new tokens.
4. Resource Servers reject access tokens that must be revoked, if the architecture commits to this.
5. Gateways, caches, JWKS, and trust stores have picked up the change.

Record actual latency per component. If Resource Servers verify JWTs offline only, the result may be that tokens remain accepted until expiration; that must be reflected in incident response objectives.

## 15. Common implementation mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Logging `client_secret` or assertions | Logs become a credential leak source. | Redact at proxy, gateway, app, tracing, and APM layers. |
| Sharing secrets across multiple clients | One leak can compromise multiple services. | Separate credentials by client, environment, and trust boundary. |
| Embedding secrets in SPAs/native apps | Secrets can be extracted from binaries or runtime. | Use public clients with PKCE; keep credentials on the backend if needed. |
| Not tracking credential versions | Unknown which workloads still use old secrets. | Manage version IDs, owners, status, and rollouts. |
| Rotating without revoking old secrets | Old secrets continue working if stolen. | Revoke and verify old credentials are rejected. |
| Only deleting the private key on the client | AS may still trust the old public key. | Remove/revoke public JWK at AS and evaluate issued tokens. |
| Only revoking the certificate at the CA | Components that cache or skip revocation checks may still trust it. | Update trust/registration and test propagation. |
| Revoking credentials and assuming old JWTs immediately fail | Offline Resource Servers may accept tokens until `exp`. | Use introspection, denylists, short-lived tokens, or state checks. |
| Alerting based solely on IP | High false positives with autoscaling/NAT and misses attackers in valid networks. | Combine multiple signals and workload-specific baselines. |
| Infinite retries on `invalid_client` | Generates heavy load and masks credential incidents. | Exponential backoff, retry limits, and alerting. |
| Lacking an owner/runbook | Incidents stall because no one has authority to revoke. | Assign owners, on-call staff, and test workflows regularly. |
| Weakly protecting client registration access tokens | Attackers can alter client configuration. | Store as admin credentials, restrict permissions, and audit. |

## 16. Operational checklist

**Inventory and storage**

- [ ] Every client has a clear owner, environment, auth method, and purpose.
- [ ] Credentials have a version ID, creation/expiration timestamps, and status.
- [ ] Secrets/private keys/certificates reside in protected vaults; never committed to source or images.
- [ ] Public clients contain no secrets presumed confidential.
- [ ] Credential read access follows least privilege and is audited.

**Monitoring**

- [ ] Record `client_id`, auth method, credential version/`kid`/serial, grant, result, and error code.
- [ ] Never log secrets, assertions, tokens, cookies, or `Authorization` headers.
- [ ] Redaction applies at gateways, proxies, applications, APM, tracing, and CI/CD.
- [ ] Baselines exist for network sources, grants, token issuance, and credential versions.
- [ ] Alert on spikes in `invalid_client`, new sources, anomalous token issuance, and assertion replay.
- [ ] Distinguish client authentication, grant, user, and Resource Server failures.

**Rotation and response**

- [ ] Rotation schedules and overlap procedures exist when supported by the AS.
- [ ] Post-rollout, confirm all instances use the new credential before revoking the old credential.
- [ ] Emergency procedures exist to disable clients/revoke compromised secrets, keys, or certificates.
- [ ] Evaluate refresh tokens, grants, and access tokens issued within the impact window.
- [ ] Measure propagation of revocation/disabling to the AS, gateway, and Resource Servers.
- [ ] Owners/on-call personnel have sufficient privileges to execute containment.
- [ ] Test runbooks in non-production environments and update after every drill.

Client authentication monitoring is effective when the system knows which client is using which credential version, from where, under which grant, and at what frequency. When a credential is exposed, block the old credential at the Authorization Server, deploy clean credentials, evaluate issued tokens/grants, and confirm Resource Servers genuinely stop accepting tokens requiring revocation. Never log secrets and never treat a successful revoke call as proof that every component has updated instantaneously.
