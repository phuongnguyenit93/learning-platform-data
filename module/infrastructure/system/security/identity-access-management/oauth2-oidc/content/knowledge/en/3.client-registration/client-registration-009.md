# Rotating Client Credentials and Handling Compromise

In OAuth 2.0 and OpenID Connect (OIDC), a **client credential** is the information or proof an application uses to prove its own identity to the Authorization Server (AS). A credential may be a `client_secret`, a private key used for signing, a TLS certificate, or another client authentication mechanism supported by the AS. If a credential is exposed, another party can impersonate the client, request tokens, or maintain unintended access.

Credential management therefore requires a clear lifecycle: secure generation and registration, storing in the right place, restricting access, rotating periodically or on events, revoking old credentials, and handling incidents when compromise is suspected. With OAuth/OIDC, this must tie into client configuration, tokens, login sessions, and permissions at the resource server.

The scope of this lesson covers general principles for web, SPA, mobile, and service applications. One key point to remember: **public clients cannot keep long-term client secrets**. A `client_secret` embedded in a browser application or mobile installation package cannot be made secret through encryption or code obfuscation. Those clients must use appropriate mechanisms such as Authorization Code + PKCE and protect tokens according to the platform's threat model.

## 1. What Is a Client Credential?

In OAuth 2.0, `client_id` identifies the client registered with the AS. This value is usually not a secret. **Client authentication** is the step proving the client sending a request actually possesses the corresponding credential, when the client type and requested flow require authentication.

Several common credentials and methods:

| Type | How it works | Management characteristics |
|---|---|---|
| `client_secret` | Client and AS share a secret string; client uses it per registered authentication method | Must be generated randomly, sufficiently strong, stored on the trusted side, and replaced when expired or exposed |
| Private key used with `private_key_jwt` | Client signs a JWT assertion with a private key; AS verifies signature using registered public key | Keep private key in a suitable key vault/HSM; publish and rotate public keys securely |
| mTLS certificate | Client proves control of the private key matching the TLS certificate upon connection | Track certificate expiration, trust chain, renewal, and overlap period during certificate replacement |
| Hardware key or credential | Key protected by hardware or centralized signing service | Control permission to call the signing service, audit, and follow platform key replacement procedures |
| No client secret (public client) | Client does not authenticate with a long-term shared secret | Use PKCE for Authorization Code Flow; protect tokens, redirect URIs, and sign-in transactions |

Not every AS supports every method. When registering a client, agree on the token endpoint authentication method, credential format, algorithm, public keys or certificates, lifetime, and replacement procedure. The client must not arbitrarily switch how it sends credentials compared to the registered configuration.

### Confidential Clients and Public Clients

**Confidential clients** have an execution environment sufficiently controlled by the organization to keep credentials secret, such as a web application backend or background service. The client can authenticate at the token endpoint using `client_secret`, `private_key_jwt`, or mTLS depending on AS capabilities.

**Public clients** run in an environment users can inspect or control, such as SPAs running in browsers and mobile apps distributed to user devices. Source code, installation packages, or locally stored data can be inspected; hence a secret embedded in the client can be extracted. `client_id` is still used to identify the app but does not prove secrecy. Public clients use Authorization Code + PKCE, strictly registered redirect URIs, and appropriate token protections.

## 2. Credential Lifecycle

The credential lifecycle begins at creation and ends when the credential is revoked, expires, or is no longer trusted. Every credential needs an owner, purpose, client ID, environment, storage location, creation timestamp, expiration timestamp, and revocation procedure.

A lifecycle can be organized as follows:

1. **Client registration:** define owner, client type, redirect URIs, grant/response types, scopes, and client authentication method.
2. **Credential generation:** generate secrets or keys using a cryptographically secure random generator/trusted key source; avoid guessable passwords or hardcoded source values.
3. **Distribution:** transfer credentials over a secure channel to the right authorized person or workload; restrict re-display after creation.
4. **Storage:** use an appropriate secret manager, key management system, or HSM; grant least-privilege read/sign access and log access.
5. **Usage:** send credentials only to the right endpoint over TLS; never put them in URLs, logs, telemetry, or error payloads.
6. **Rotation:** issue a new credential, update the client, verify operation, and then disable the old credential.
7. **Revocation and destruction:** delete or disable the old credential, remove unneeded copies, and update inventory.

Each environment such as development, staging, and production should have separate client registrations and credentials. Sharing one secret across multiple applications or environments allows an incident in one place to impact the entire system and makes revocation harder.

## 3. Securely Creating, Storing, and Using Credentials

### Generating Strong Credentials

For `client_secret`, use a cryptographically secure random number generator and length meeting AS requirements. Do not derive secrets from application names, dates, UUIDs not generated for security purposes, or predictable strings. For asymmetric keys, select algorithms and key sizes meeting current standards and AS capabilities; prefer generating and keeping private keys inside a secure key vault when possible.

Do not set identical credentials for multiple clients. Each client and environment needs its own credential so it can be revoked independently. `client_id` does not need hiding, but must not be confused with an authentication credential.

### Storage and Distribution

- Store secrets and private keys in an access-controlled secret manager, vault, or HSM; do not commit to Git, sample config files, container images, or build artifacts.
- Grant access permissions by workload and role; avoid shared accounts with read permission to all secrets.
- Restrict displaying secrets after creation; when re-issuance is needed, use a protected delivery channel and verify the recipient.
- Never send secrets via email, chat, tickets, or ordinary URLs. If an organization is forced to use an exchange channel, enforce protection mechanisms and explicit deletion deadlines.
- For automated systems, prefer workload identity or short-lived secret retrieval mechanisms rather than embedding static credentials in pipelines.
- Control copies and backups: encrypt, restrict access personnel, monitor retrieval, and delete per retention policies.

Environment variables may be convenient on some deployment platforms but are not automatically secure secret vaults. Consider exposure risks via process dumps, diagnostic logs, crash reports, or host administrative access. Prefer direct secret manager integration when supported by the platform.

### Using Credentials in the Right Place

Client authentication credentials are sent only to the AS or designated credential management system. Never send `client_secret` to a resource server as if it were an access token; never place secrets in query strings; never write credentials to request/response logs. When a client needs to call an API, it sends the access token intended for the API, typically in the `Authorization: Bearer` header, and the API verifies the token per the agreed contract.

For `private_key_jwt`, the private key is used only to sign assertions on the client side; the AS verifies with the matching public key. For mTLS, the client uses the certificate and private key per TLS connection settings. Credential protection must cover key usage permissions, not just file read permissions: a service might not be able to export a key yet still be abused to sign if permission to call the signing service is overly broad.

## 4. Periodic Credential Rotation

Credential rotation is replacing an active credential with a new one on a planned schedule. The goal is to limit how long a credential can be abused, reduce risks from old copies, and prove the system can swap credentials without service disruption.

Rotation policy must consider credential type, sensitivity level, whether the AS supports multiple concurrent credentials, deployment duration, and maximum time for all instances to update. There is no single cadence suited to every system; organizations must set lifetimes based on risk, internal standards, and operational capability.

### Rotation Procedure with an Overlap Period

For systems allowing old and new credentials simultaneously, the following procedure can be used:

1. Generate a new credential and register it with the AS while the old credential remains valid.
2. Distribute the new credential via the secret manager or trusted channel to authorized workloads.
3. Update instances or service groups incrementally; avoid putting secrets into logs or deployment commands that save history.
4. Verify the client can authenticate and complete token requests using the new credential. Monitor authentication errors and traffic during the transition.
5. Confirm all instances use the new credential; check whether background jobs, standby deployments, and recovery workflows still reference the old credential.
6. Revoke or delete the old credential at the AS and storage vault; confirm it is no longer accepted.
7. Update inventory, next rotation deadline, and operational evidence.

```mermaid
flowchart TD
    A[Old credential active] --> B[Generate and register new credential]
    B --> C[Distribute new credential securely]
    C --> D[Update workloads]
    D --> E{Auth with new credential succeeds?}
    E -- Not yet --> F[Investigate error and keep old credential within safe window]
    F --> D
    E -- Yes --> G[Confirm all instances and jobs updated]
    G --> H[Revoke old credential]
    H --> I[Verify old credential rejected and update inventory]
```

The overlap period must be time-bounded. Keeping the old credential active indefinitely for convenient rollback defeats the risk reduction of rotation. If the AS permits only one secret at a time, coordinate change ordering and deployment windows; a maintenance window or pre-prepared alternative authentication method may be needed.

### Rotating `client_secret`

If the AS supports multiple concurrent secrets, create a new secret, update the secret manager, migrate all instances to the new secret, verify token requests succeed, and then revoke the old secret. If the AS supports only one secret, understand exactly when the new secret takes effect and deploy synchronously so old instances do not suffer authentication failures. Do not assume every provider supports an overlap period.

### Rotating Signing Keys with `private_key_jwt`

The client uses a private key to sign JWT assertions sent to the token endpoint; the AS needs the corresponding public key for verification. A safe procedure typically includes:

1. Generate a new key pair in a trusted key vault.
2. Register or publish the new public key via an AS-supported mechanism, such as JWKS; attach a distinct key identifier (`kid`).
3. Wait for the AS to discover the new key and verify assertions signed by that key.
4. Switch the client to sign with the new key; monitor authentication failures and address instances still using the old key.
5. After the transition window ends and all old assertions have expired, remove the old public key from the AS trust configuration.
6. Destroy or archive the old private key per key management policy, and investigate if compromise is suspected.

Do not remove the old public key too early while valid assertions signed by it remain in flight; nor retain the old public key longer than needed. If the private key is compromised, treat rotation as an emergency incident and evaluate assertions/tokens generated during the exposure window.

### Rotating mTLS Certificates

With mTLS, coordinate certificate renewal, private keys, CA chains, and trust configuration at the AS. New certificates can be deployed in parallel if supported by the AS and infrastructure. Verify the client certificate is accepted by the AS, update instances, then remove the old certificate and revoke per PKI procedures if needed. Monitor both leaf certificate expiration and intermediate/root CA expiration; an unexpired certificate can still lose trust if its CA is revoked or trust configuration changes.

## 5. When Should Credentials Be Rotated?

Scheduled rotation reduces exposure duration but does not replace event-driven rotation. Evaluate immediate credential replacement upon any of the following indicators:

- A secret, private key, or certificate appears in a repository, artifact, log, ticket, chat, or URL outside authorized boundaries.
- Personnel or workloads with credential access leave their role, lose permissions, or change responsibilities.
- Anomalous access alerts occur on the secret manager, signing system, or token endpoint.
- Credentials were shared with the wrong person, sent to the wrong environment, or shared across clients outside the design.
- A device, server, pipeline, or repository with credential access is compromised.
- A credential expires, nears expiration, no longer meets standards, or uses an algorithm assessed as weak.
- The AS, PKI provider, or organization mandates changing authentication methods or revoking keys/certificates.

Not every sign-in error proves credential compromise. Before mass replacement, identify the client, authentication method, timestamp, and scope of errors. However, once there is evidence a credential appeared in an untrusted location, prioritize containment and revocation per incident procedures before completing root cause analysis.

## 6. Detecting Compromised Credentials

Early detection relies on combining secret vault controls, AS monitoring, and source code/pipeline scanning.

### Technical Indicators

- Multiple failed token requests from unfamiliar IPs, network zones, devices, or workloads.
- A client suddenly generates tokens at unusual frequencies, times, or locations.
- Scopes, grants, audiences, or request types shift abnormally compared to the client's baseline behavior.
- Token requests appear outside deployment schedules, outside operational windows, or after a credential was supposed to be rotated.
- Secret manager or signing service accesses from principals outside the expected workload.
- An old credential continues to be used after scheduled revocation.

These indicators are investigative signals, not standalone proof. For instance, IP changes can stem from NAT or cloud infrastructure; token rate spikes can result from legitimate load. Cross-check AS logs, workload logs, deployment changes, secret vault access permissions, and token issuance timestamps.

### Preventive Controls and Monitoring

- Enable auditing for creation, reading, updating, rotation, and revocation of secrets/keys.
- Monitor client authentication failures, token issuance, scopes, audiences, and client registration changes.
- Scan for secrets in repositories and pipelines prior to merge or release; treat findings as incidents if an active secret is detected.
- Alert when credentials near expiration or are used near/after revocation time.
- Bind credentials to specific owners and workloads so investigations can scope impact quickly.
- Limit access token lifetimes and granted permissions to reduce impact if tokens are stolen.

Logs must carry sufficient detail for investigation without containing credential or token values. Log client ID, authentication type, timestamp, result, key identifier (`kid`), and transaction ID; sanitize sensitive data from URLs and headers before writing.

## 7. Incident Response Process When a Credential Is Compromised

When compromise is detected or reasonably suspected, follow the organization's approved incident response process. Initial goals are stopping continued credential use, scoping impact, and restoring operations with new credentials.

### Step 1: Confirm and Classify

Record detection time, alert source, client ID, environment, credential type, and potentially affected systems. Distinguish scenarios:

- Confidential client `client_secret` or private key exposed.
- mTLS certificate/key exposed or distrusted.
- Access token or refresh token exposed.
- Secret embedded in a public client extracted.
- Client registration, redirect URI, or authentication method altered without authorization.

These scenarios require different revocation measures. Do not confuse a public `client_id` with an exposed secret; merely knowing client ID does not enable client authentication.

### Step 2: Contain and Restrict Usage

Immediately limit the ability to abuse the credential. Depending on the system, pause the workload, block suspicious traffic sources, disable the authentication method, lock the client, or narrow scopes. Weigh operational impact on running services and prioritize protecting sensitive data/resources.

If a credential was exposed in a repository or log, remove unnecessary copies and restrict further access. However, deleting a string from a new commit or clearing visible logs does not invalidate the old credential; it must be revoked or replaced where authentication occurs.

### Step 3: Revoke or Disable the Compromised Credential

Execute at the AS, key management system, or PKI:

- Revoke the old `client_secret` or disable the compromised authentication method.
- Remove the old public key from the AS trusted key set when the corresponding private key is exposed; handle active assertions per policy.
- Revoke the mTLS certificate and update trust if the certificate/private key is compromised.
- Temporarily disable the client registration if an individual credential cannot be isolated or there are signs of full client takeover.
- Revoke refresh tokens and associated grants when unauthorized usage is possible.

If credentials cannot be revoked independently, disabling the entire client and redeploying after verifying configuration may be necessary. Do not wait for the scheduled rotation window when evidence of credential exposure exists.

### Step 4: Evaluate Potentially Affected Tokens and Sessions

Revoking a client credential does not automatically invalidate all previously issued access tokens. Determine when tokens were issued, for which audience, with which scopes, and how APIs verify tokens.

- **Self-contained JWTs:** if APIs only verify signatures and claims locally, access tokens may still be accepted until `exp` even after the credential is revoked. Consider short lifetimes, denylists, introspection, or state-checking mechanisms when rapid invalidation is required.
- **Opaque tokens:** APIs can call the introspection endpoint to check state; cache TTLs must align with revocation requirements.
- **Refresh tokens:** revoke refresh tokens or token families to stop new access token issuance. With rotation, investigate reuse of old refresh tokens.
- **Application and IdP sessions:** clear or terminate affected sessions per policy. Clearing an application session does not necessarily revoke tokens, and revoking tokens does not necessarily clear all session cookies.

If access token or refresh token exposure is suspected, address those tokens directly; merely rotating the client secret may not suffice. If a client credential was exposed, inspect tokens an attacker may have obtained and APIs called using those tokens.

### Step 5: Generate and Deploy Replacement Credentials

Generate new credentials via a trusted process with the same or narrower permissions and scope. Distribute to legitimate workloads, update configuration, verify client authentication and API operations. For signing keys or certificates, confirm the AS has picked up the new public key/certificate before shifting full traffic.

Never reuse a compromised secret or merely tweak a few characters. Never send new credentials over the same channel that was compromised. If the pipeline or secret manager was breached, restore trust in the credential delivery system before issuing replacement credentials.

### Step 6: Investigate and Recover

Review AS logs, token issuance, API access, secret manager audits, pipelines, and client registration changes during the potential exposure window. Determine:

- Where the credential was exposed, since when, and which people or workloads could access it.
- Whether anomalous tokens were issued, which scopes/audiences were used, and which APIs/resources were accessed.
- Whether refresh tokens, application sessions, or other clients were affected due to shared credentials.
- Whether the old credential is rejected across all endpoints/instances.
- Whether data owners, operations teams, incident response teams, or stakeholders must be notified per policy.

Restore full service only after compromised access paths are eliminated, new credentials operate cleanly, old credentials are rejected, and enhanced monitoring is in place.

### Step 7: Post-Incident Review and Prevention

Document the timeline, scope, root cause, revocation actions, affected tokens/sessions, impact, and recovery decisions. Update secret manager access controls, credential lifetimes, alerts, deployment guides, and response playbooks. If a credential was exposed due to a shared system, separate credentials per client and environment to limit future impact.

## 8. Incident Handling Diagram

```mermaid
flowchart TD
    A[Detect or suspect credential compromise] --> B[Classify credential, client, and scope]
    B --> C[Contain exposure source and restrict usage]
    C --> D[Revoke credential or client key at AS/PKI]
    D --> E[Evaluate access tokens, refresh tokens, and sessions]
    E --> F[Generate new credential and deploy securely]
    F --> G[Verify new credential works]
    G --> H[Confirm old credential is rejected]
    H --> I[Investigate access, recover, and update defenses]
```

In real incidents, steps may run in parallel across IAM, operations, security, and service owners. Clear coordination, an action log, and explicit decisions are needed to avoid multiple teams modifying credentials or client registrations simultaneously and losing control.

## 9. Scenarios Requiring Different Handling

### `client_secret` Committed to a Repository

Suppose a production secret appears in an internal or public repository. Deleting the file or rewriting commits is insufficient because the secret may already have been cloned, cached, or downloaded. Actions required:

1. Identify client ID, environment, commit timestamp, and repository access scope.
2. Revoke the secret at the AS or replace it with a new secret via a controlled workflow.
3. Audit token issuance and API access during the potential exposure window.
4. Purge the secret from history/release artifacts per repository governance procedures, while also reviewing copies and logs.
5. Move the secret to a secret manager, add secret scanning, and block pipeline releases when credentials are detected.

### Private Key Signing Client Assertions Stolen

If the private key used for `private_key_jwt` is stolen, an attacker can sign assertions impersonating the client as long as the AS still trusts that public key. Remove the corresponding public key from trust configuration, issue a new key pair, update `kid`, and inspect assertions and tokens generated during the exposure window. Also assess access controls on the key vault or signing service to determine whether other keys face the same risk.

### mTLS Certificate Nearing Expiration or Compromised

If merely nearing expiration, schedule renewal and overlap deployment to avoid downtime. If the private key is exposed or the certificate is revoked, invalidate the old certificate and update trust per PKI procedures; waiting for certificate expiration is insufficient.

### Secret Embedded in an SPA or Mobile App

If a `client_secret` was embedded in JavaScript code or an application package, treat it as extractable. Revoke the secret from the AS and reconfigure the client as a public client if appropriate. Use Authorization Code + PKCE, validate redirect URIs, protect tokens, and consider a BFF for web applications. Do not issue a new secret and embed it again in the next build; that only repeats the same architectural flaw.

### Refresh Token Compromised

An exposed refresh token allows another party to request new access tokens until the token is revoked or expires per policy. Revoke the token or token family, investigate rotation/reuse, verify the associated client/device, and require re-authentication when necessary. Also evaluate access tokens issued from that refresh token; they may remain valid until expiration if APIs do not perform online state checks.

## 10. Post-Rotation or Post-Revocation Verification

After every credential rotation or incident response, verify both the new credential and the old credential:

| Check | Expected outcome |
|---|---|
| Client authenticates with new credential | Succeeds at the right token endpoint and registered method |
| Requests with old credential | Rejected by the AS after revocation time |
| Scope and audience of new tokens | Include only necessary permissions and resources |
| API verifies access token | Valid issuer, audience, signature/introspection, lifetime, and permissions |
| Old refresh tokens or revoked token families | Cannot continue obtaining new tokens |
| Instances, jobs, and environments | All use the right environment's credential; no remaining references to old credential |
| Secret manager and audit | Proper access rights, change logs present, and clear owner |
| Post-change monitoring | No unexplained authentication errors or anomalous traffic |

Do not test by pasting real credentials into tickets, chats, or history-saving commands. Use test environments, check status via approved administrative tools, and display only sanitized outputs.

## 11. Design Principles to Reduce Blast Radius Upon Credential Compromise

- **One client, one dedicated credential:** avoid sharing secrets across services or environments.
- **Least privilege:** scopes, audiences, and API permissions meet only actual needs.
- **Bounded lifetimes:** set appropriate credential, token, and session lifetimes; alert prior to expiration.
- **Zero-downtime rotation:** rehearse rotation procedures periodically, manage overlap periods, and know how to roll back safely.
- **Revocable:** know the endpoints, admin permissions, and owners capable of disabling credentials, refresh tokens, clients, or sessions.
- **Keep secrets inside the right boundary:** confidential clients keep credentials on the trusted side; public clients contain no secrets.
- **Observable:** audit credential reads and changes, token issuance, and API access without logging secret values.
- **Separate tokens from client credentials:** secrets authenticate clients at the AS; access tokens authorize API calls; refresh tokens obtain new tokens. Each requires its own lifecycle and revocation approach.

## 12. Reference Standards to Consult

- **OAuth 2.0 – RFC 6749:** defines clients, client authentication, token endpoint, and grants.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** describes mTLS client authentication and certificate-bound tokens.
- **JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants – RFC 7523:** describes using JWT assertions for client authentication and authorization grants.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** modern OAuth security recommendations.
- **OpenID Connect Core 1.0:** describes OIDC clients, tokens, and authentication result verification.

Support for multiple secrets, key rotation, introspection, revocation, and disabling clients depends on the AS and deployment infrastructure. Before operating in production, verify exact provider behavior, rehearse procedures in non-production environments, and explicitly document responsible owners and incident response timelines.
