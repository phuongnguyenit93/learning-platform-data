# Rotating Client Secrets: Credential Rotation Procedures for OAuth Clients

## 1. Context and Objectives

In OAuth 2.0, a confidential client must prove its identity when calling the token endpoint or another protected endpoint. Authentication may use **client_secret**, a private-key signature (**private_key_jwt**), a TLS certificate (mTLS), or another workload identity mechanism. Client credentials can leak through configuration, CI/CD, logs, backups, developer machines, or a compromised workload. Organizations therefore need a **rotate client secrets** procedure: replacing the active credential with a new credential, updating dependent components, and disabling the old credential at a controlled time.

Credential rotation is a security lifecycle operational activity. Its goal is to reduce the window during which a leaked credential remains usable, limit blast radius, maintain service authentication availability, and produce audit evidence. Changing a secret string in a single configuration file is only a small part; if other replicas, workers, pipelines, or environments still use the old credential, rotation is not complete.

This lesson belongs to the **Operations** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects to the security token trust model and lifecycle, distinguishing JWT vs. opaque tokens, access vs. refresh tokens, OAuth 2.0/OIDC, issuer, claims, scope, audience, storage, revocation, and protection against token theft or replay.

After this lesson, learners can:

1. Distinguish client secrets, access tokens, refresh tokens, private keys, and mTLS certificates.
2. Plan credential rotation using an overlap model to minimize downtime.
3. Update secrets safely across secret managers, CI/CD, workloads, and authorization servers.
4. Verify the new credential works before revoking the old credential.
5. Handle rollback, emergency rotation, multiple replicas, and leaked credentials.
6. Establish auditing, alerting, and testing to prove rotation completion.

## 2. Which Credentials Need Rotation?

Not every token is a client secret. Classify the target object accurately to choose the right procedure:

| Credential | Purpose | Where Does Rotation Typically Happen? |
| --- | --- | --- |
| **OAuth client secret** | Confidential client authenticates to the authorization server | Authorization server issues a new secret; secret manager and client application are updated. |
| **Private key for private_key_jwt** | Client signs a client assertion sent to the token endpoint | Generate a new key pair, register the new public key/JWK, deploy the new private key, then remove the old public key. |
| **mTLS certificate** | Authenticates the client via TLS certificate and can bind access tokens to the certificate | CA/PKI, trust store, client certificate, and authorization server are updated in phases. |
| **Workload identity/federation** | Proves workload identity via trusted environment/infrastructure | Rotate trust configuration, signing keys, or platform credentials per provider mechanisms. |
| **Access token** | Calls resource servers with granted audience/scope | Typically allowed to expire or revoked per policy; not a client secret. |
| **Refresh token** | Requests a new access token | Rotation/reuse detection or revocation per grant/session; does not replace rotating client credentials. |

**Client secret rotation does not equal token rotation.** Changing a client secret does not automatically revoke all issued access tokens. Conversely, revoking a refresh token does not eliminate an old client secret. These are two separate lifecycles that may need coordination during an incident.

### 2.1. How Do Client Secrets and Tokens Relate?

A confidential client can use a client secret to authenticate to the authorization server when requesting an access token:

~~~mermaid
sequenceDiagram
    autonumber
    participant App as OAuth Client
    participant AS as Authorization Server
    participant API as Resource Server

    App->>AS: client authentication + grant request
    AS->>AS: Verify client credential and policy
    AS-->>App: access token (granted audience/scope)
    App->>API: Authorization: Bearer access token
    API->>API: Verify access token and permissions
    API-->>App: Resource response
~~~

The secret only authenticates the client to the authorization server in that leg. The resource server typically verifies the access token and does not receive the application's client secret. Do not send a client secret in a Bearer header, embed secrets into JWT claims, or forward secrets downstream.

## 3. When Is Rotation Needed?

Rotation should have a periodic schedule based on organizational policy and risk level, while also supporting emergency triggers. Typical situations include:

- Credential age reaches policy limits.
- Personnel with access to the secret leave the team or change roles.
- The credential appears in logs, repositories, artifacts, tickets, screenshots, or chat.
- A host/runner/container may have been compromised.
- A vendor, auditor, or incident response requires replacing the credential.
- Changes to algorithms, key sizes, CAs, trust configuration, or client authentication standards.
- Narrowing permissions or splitting credentials shared across multiple applications.

Do not rely solely on scheduled rotation while ignoring secret-leak detection. A credential can be stolen immediately after rotation; access controls, anomaly monitoring, scope limits, and emergency revocation capability are still required.

### 3.1. Define Policy Before Operating

Each credential type should define:

| Attribute | Question to Answer |
| --- | --- |
| Owner | Which team/service is responsible? |
| Client identity | Which client ID/registration uses the credential? |
| Environment | Do dev, test, staging, and production have separate credentials? |
| Credential type | Client secret, private key, certificate, or workload identity? |
| Expiration | Is there a mandatory expiration? Who receives pre-expiry alerts? |
| Rotation interval | Which policy/risk determines the cadence? |
| Overlap support | Does the authorization server allow two valid credentials simultaneously? |
| Rollback | Within what window can the prior credential be restored, and when must it be revoked immediately? |
| Revocation | Who is authorized to disable the old credential? |
| Evidence | Which logs, tickets, change IDs, health checks, and test results prove completion? |

Do not record secret values in the inventory. Store only metadata such as secret reference/version, an appropriate non-reversible fingerprint, creation/expiration dates, owner, and state.

## 4. Zero-Disruption Rotation Principles

Safe procedures usually use **overlap**: the new credential is created and deployed before the old credential is disabled. During the overlap window, the authorization server accepts both credentials for the same client, or accepts both keys/certificates per trust configuration. After verifying all workloads use the new credential, the operator revokes the old credential.

Not all authorization servers support multiple simultaneous client secrets. If only one secret is allowed at a time, use a separate staged credential/client registration mechanism or a controlled maintenance window; do not assume overlap can be enabled if the provider does not support it.

### 4.1. Two-Phase Rotation Flow

~~~mermaid
flowchart TD
    A[Inventory credentials and owners] --> B[Create new credential]
    B --> C[Register/allow new credential at AS]
    C --> D[Store new secret version in secret manager]
    D --> E[Deploy/reload each workload]
    E --> F[Health check and verify token request]
    F --> G{All instances using new credential?}
    G -->|No| H[Keep old credential, troubleshoot rollout]
    H --> E
    G -->|Yes| I[Disable/revoke old credential]
    I --> J[Verify old credential is rejected]
    J --> K[Close change and store evidence]
~~~

Two main phases:

1. **Addition and transition phase:** create the new credential, allow it at the authorization server, distribute via secret manager, update all consumers, and verify operation.
2. **Revocation phase:** confirm no legitimate workloads still use the old credential, disable/revoke the old credential, verify rejection behavior, and update the inventory.

A critical rule is never to revoke the old credential based on a single health check. Identify all consumers, including scheduled jobs, infrequently run workers, autoscaling templates, pipelines, and standby environments.

## 5. Detailed Operational Procedure

### Step 1: Inventory and Determine Blast Radius

Locate all consumers of the credential:

- Main applications, background workers, cron jobs, queue consumers.
- All replicas/pods/VMs and autoscaling groups.
- Build/deploy pipelines, migration jobs, and automation.
- Secret references in each environment and region.
- Configuration copies, backups, images, or artifacts that might hold the old credential.
- Authorization server/client registration, key store, certificate store, and trust policy.

Identify client ID, owner, granted scopes, audience/resource, grant types, endpoints used, call frequency, and dependencies. Credentials shared across multiple services enlarge the blast radius; if feasible, separate client registrations/secrets per workload before or during a planned change.

### Step 2: Check Overlap Capability and Prepare Rollback

Before creating the new credential, verify what the authorization server supports:

- Multiple active client secrets simultaneously or only one secret.
- Multiple public keys/JWKs registered at the same time.
- Multiple certificates/trust anchors during transition.
- Configuration propagation time across all nodes.
- Mechanism to disable/revoke a specific credential.
- Audit events and how to query which credential authenticated.

Prepare rollback before deploying. Rollback can revert workloads to the old secret version during overlap, but the old credential cannot be used after it is revoked. For secret-leak incidents, do not roll back to a leaked credential; address the root cause and use a different new credential.

### Step 3: Generate the New Credential

Generate the secret using the authorization server's credential management feature or an approved secret manager. Use entropy/length recommended by the provider; do not hand-craft secrets from timestamps, plain UUIDs, service names, or guessable passwords.

For private keys, generate a new key pair inside an HSM/KMS if supported. Keep the private key inside the protected boundary whenever possible; register only the public key with the authorization server. For mTLS, request a new certificate from a trusted CA and verify SAN/subject, EKU, validity, chain, and client registration.

### Step 4: Register the New Credential at the Authorization Server

Ensure the new credential is bound to the correct client ID and current policy. Do not inadvertently grant the client broader scopes, different audiences, or extra grant types just to make rotation easier.

Verify:

- Client ID does not change unexpectedly.
- Allowed grant types remain unchanged.
- Scopes/resources/audiences are not expanded.
- Client authentication method is properly configured.
- The old credential remains active during the approved overlap window.
- Configuration has propagated across authorization server nodes.

### Step 5: Store and Distribute the New Secret

Store the new secret in the secret manager under a distinct version. Workloads should only have read access to the exact secret references they need. Use controlled version/alias switching, such as pointing a **current** alias to the new version after creation and validation.

Do not send secrets via email/chat, paste them into tickets, commit them to repositories, or bake them into Docker images or build artifacts. Pipelines should fetch secrets at runtime using workload identity or an appropriate credential broker.

### Step 6: Roll Out to Workloads

Deploy/reload instance groups using a canary or rolling update strategy. For each instance:

1. Read the new secret version from the secret manager.
2. Initialize the OAuth client with the new credential.
3. Call the token endpoint over TLS and authenticate the client.
4. Confirm a valid token response without logging the credential.
5. Execute a safe business health check using an access token with the right audience/scope.
6. Record the active version reference and rollout status.

Do not expose secrets or tokens on health endpoints. Expose only non-sensitive metadata such as **credential_version**, **last_successful_authentication_at**, **client_id**, or authentication status.

### Step 7: Confirm No Consumers Still Use the Old Credential

Combine multiple sources of evidence:

- Rollout status across all replicas, workers, and schedulers.
- Secret access audit logs from the secret manager.
- Authorization server authentication events with credential/key identifier if supported.
- Error metrics for **invalid_client**/client authentication.
- Periodic jobs observed running at least once or with a verified test plan.
- Inventory check confirming no config/automation still references the old version.

Do not rely solely on "no requests using the old secret seen for a few minutes" if daily or weekly jobs exist. Cross-check run schedules and the consumer inventory.

### Step 8: Revoke the Old Credential

Disable or revoke the old credential at the authorization server/PKI. For client secrets, use the provider's revoke/rotate feature. For **private_key_jwt**, remove the old public JWK from client registration after overlap ends. For mTLS, remove the old certificate from trust configuration or client registration once no consumers remain.

Revocation must include state verification. If the provider supports it, verify the old credential can no longer authenticate the client. Do not merely delete the secret from the secret manager; the authorization server may still accept the old credential if it has not been disabled.

### Step 9: Verify and Close the Change

Run verification tests:

- New credential authenticates successfully.
- New tokens are issued with expected scopes/audience.
- Resource servers accept valid access tokens.
- Old credential is rejected after revocation.
- All workloads remain healthy after old credential revocation.
- No secrets/tokens are exposed in logs, traces, or artifacts.

Record change ID, start/end timestamps, credential version/reference, owner, workload scope, verification results, incidents, and approver. Never include secret values in evidence.

## 6. Strategies by Credential Type

### 6.1. Rotating OAuth Client Secrets

If the authorization server supports two active secrets:

1. Create a new secret for the same client ID.
2. Store the new secret in a separate version.
3. Update client workloads via rolling deployment.
4. Observe successful authentication with the new secret.
5. Disable the old secret.
6. Verify the old secret can no longer obtain new tokens.

If the server supports only one active secret, changing the secret can immediately break all instances holding the old value. Options include:

- Using a temporary second client registration with equivalent policy and migrating consumers on a schedule; or
- Performing a maintenance window with coordinated consumer stop/sync; or
- Adopting a client authentication mechanism with better key overlap support in the long-term architecture.

Any temporary client registration must have restricted scope, audience, grant types, expiration, and owner; never leave secondary clients behind after rotation finishes.

### 6.2. Rotating `private_key_jwt`

With `private_key_jwt`, the client builds a client assertion and signs it with its private key; the authorization server verifies it with the registered public key/JWK. Typical rotation:

1. Generate a new key pair in KMS/HSM.
2. Register the new public JWK with a distinct `kid`.
3. Keep the old public key during overlap.
4. Deploy the new private key to the client.
5. Verify assertions include `iss`, `sub`, `aud`, `exp`, and `jti` per profile and are signed by the new key.
6. Confirm all instances use the new key.
7. Remove the old public JWK from client registration and retire the old private key.

A client assertion typically has a very short lifetime and is a JWT used solely to authenticate the client; it is not an access token. Do not reuse old client assertions, and do not log full assertions.

### 6.3. Rotating mTLS Certificates

For OAuth mTLS client authentication:

- Issue a new certificate from a trusted CA.
- Update trust chains and registration to accept the new certificate during overlap.
- Deploy the new certificate/private key to workloads.
- Verify TLS handshake, client identity, SAN/subject mapping, and token endpoint calls.
- Verify token-bound certificates if access tokens are certificate-bound.
- Revoke the old certificate and update CRL/OCSP or trust configuration per PKI.

If using certificate-bound access tokens (RFC 8705), the resource server may compare the request's certificate against the binding in the token. Rotating a workload's certificate can affect already-issued access tokens; verify system semantics and request fresh tokens after switching certificates if required.

### 6.4. Workload Identity and Federation

If the platform issues short-lived identities for workloads (managed identity, SPIFFE/SVID, or federation), applications typically do not need to hold a static client secret. Rotation centers on trust relationships, signing keys, issuer allowlists, audiences, and credential lifetimes. Procedures are still required if a platform trust anchor or key is compromised.

Do not call every credential a "secret" and apply a single generic swap command. Each mechanism has distinct trust anchors, rollover procedures, and verification checks.

## 7. Zero-Downtime Rollout and Multiple Instances

A service may run dozens of replicas across multiple zones. Partial updates where only some instances adopt the new secret can cause intermittent authentication errors behind a load balancer.

~~~mermaid
flowchart TD
    S[Secret version v2 created] --> A[Authorization Server accepts v1 and v2]
    A --> P1[Canary instance reads v2]
    P1 --> H1{Token request succeeds?}
    H1 -->|No| R[Keep v1, halt rollout, investigate]
    H1 -->|Yes| P2[Rolling update remaining instances]
    P2 --> H2{All consumers using v2?}
    H2 -->|No| W[Check remaining workers/jobs/replicas]
    W --> P2
    H2 -->|Yes| D[Disable v1]
    D --> V[Verify v1 rejected and service healthy]
~~~

### 7.1. Credential States to Observe

| State | Meaning | Action |
| --- | --- | --- |
| CREATED | New credential generated | Not yet considered ready for workloads. |
| REGISTERED | Authorization server accepts the new credential | Safe to begin rollout. |
| DEPLOYING | Consumers are being updated | Track each replica/worker. |
| ACTIVE_NEW | Consumers have authenticated with the new credential | Continue verifying coverage. |
| OLD_DISABLED | Old credential has been disabled | Run negative tests and check service health. |
| VERIFIED | Rotation has complete evidence | Close change and update inventory. |
| FAILED/ROLLBACK | Error requires halting or reverting within overlap | Do not revoke old credential if rollback is valid and no secret leak occurred. |

State names are suggested for internal runbooks, not standard OAuth states.

### 7.2. Handling Un-updated Instances

If a replica still uses the old secret:

- Determine whether it is an active serving instance, an idle worker, or a partitioned node.
- Do not disable the old secret before knowing the impact; if rotating due to a leak, prioritize containment per incident policy.
- Cordon/drain or terminate the stale instance per rollout procedures.
- Check image, environment, mounted secrets, caches, and whether the process reloads the new version.
- After disabling the old credential, continue monitoring for `invalid_client` and authentication failures.

Never allow an infrequently run worker to retain the old credential indefinitely just because no traffic is currently visible.

## 8. Rollback and Emergency Rotation

### 8.1. Rollback During Scheduled Rotation

If the new credential fails due to misconfiguration:

1. Halt the rollout.
2. Keep the old credential active if it has not been compromised and policy permits.
3. Revert workloads to the verified old version.
4. Investigate root cause: wrong secret, wrong client ID, wrong auth method, slow propagation, broken certificate chain, or changed permissions.
5. Fix and regenerate a new credential; never reuse a secret that was accidentally exposed.

Rollback must be time-bounded. If the old credential has expired or is suspected compromised, do not extend it merely to preserve availability; transition to another approved credential option.

### 8.2. Emergency Rotation on Compromise

During an incident, priorities differ from scheduled rotation:

1. Identify the client, credential version, environment, and potential exposure scope.
2. Create a replacement credential over a secure channel if feasible.
3. Update the authorization server and trusted workloads.
4. **Revoke the compromised credential as soon as possible** per incident policy; controlled disruption is acceptable to stop abuse.
5. Inspect logs/audits for anomalous client authentication, token issuance, and API access.
6. Consider revoking associated refresh tokens/grants and access tokens if signs of abuse exist.
7. Remove/rotate copies in CI, repos, artifacts, images, backups, and storage systems per procedure.
8. Monitor post-incident and preserve evidence.

Do not wait out a normal overlap cycle if an attacker is actively using the credential. Overlap in an emergency exists only if necessary for rapid cutover and approved by the incident commander.

## 9. Impact on Access Tokens and Refresh Tokens

Rotating a client secret primarily replaces the credential used to authenticate the OAuth client. It does not inherently:

- Change signatures of already-issued JWT access tokens.
- Revoke all old access tokens.
- Revoke all user refresh tokens.
- Clear user OIDC sessions.
- Alter audiences or scopes of existing tokens.

If a client credential is suspected compromised and an attacker may have requested tokens:

1. Revoke the compromised client credential.
2. Inspect token endpoint audit logs to identify anomalous token issuances.
3. Revoke associated refresh tokens/grants or client authorizations as supported by the authorization server.
4. Assess issued access tokens: opaque introspection, denylist, short token lifetimes, or grant/session state mechanisms.
5. Monitor resource servers and investigate suspicious requests.

Offline-verified JWTs may continue to be accepted until `exp` without additional revocation controls. Therefore, never report "secret revoked so all tokens are immediately invalid" without verifying every layer.

## 10. Secure Application Configuration Examples

### 10.1. Fetching Secrets from a Secret Manager

Do not hardcode credentials in source code:

~~~yaml
security:
  oauth2:
    client:
      registration:
        inventory-worker:
          client-id: orders-inventory-worker
          client-secret: "<injected-secret-reference>"
          authorization-grant-type: client_credentials
~~~

Values here are illustrative placeholders. In production, prefer a secret manager or workload identity to obtain short-lived credentials; ensure environment variables, process dumps, and diagnostic endpoints do not leak values.

### 10.2. Reloading Secrets by Version

Pseudocode:

~~~java
public final class OAuthClientCredentialProvider {
    private final SecretManager secretManager;
    private final AtomicReference<ClientCredential> current =
        new AtomicReference<>();

    public void reload(String secretReference, String version) {
        char[] secret = secretManager.read(secretReference, version);
        ClientCredential candidate =
            ClientCredential.fromSecret(secret, version);

        // Validate structure and perform a safe token request before
        // switching the active reference.
        verifyClientAuthentication(candidate);
        current.set(candidate);
        candidate.clearTemporaryCopies();
    }

    public ClientCredential current() {
        return current.get();
    }
}
~~~

This is illustrative pseudocode, not a production implementation. Java `String` values cannot be reliably wiped from immutable memory; `char[]` also only reduces lifetime if all copies are managed carefully. Use secret manager/KMS SDKs, avoid unnecessary credential copies, and never expose them via `toString()`, debuggers, heap dumps, or exceptions.

In real systems, design atomic switching and client connection pool lifecycles carefully. Do not mutate credentials inside an object shared across threads without thread safety; do not abort in-flight token requests mid-way. Verify the new credential before switching the active reference.

### 10.3. Never Log Secrets or Assertions

Safe logger example:

~~~java
log.info(
    "OAuth client credential reloaded: clientId={}, version={}, status={}",
    clientId,
    credentialVersion,
    "VERIFIED"
);
~~~

Never log:

~~~java
// WRONG: never log credentials or tokens.
log.info("Using client secret {}", clientSecret);
log.debug("Client assertion {}", signedClientAssertion);
log.debug("Token response {}", tokenResponse);
~~~

Application loggers are not the only place requiring scrubbing. HTTP wire logging, reverse proxies, APM, tracing, exception handlers, CI output, and secret-manager audit logs must also be properly configured.

## 11. Auditing and Monitoring Rotation

An auditable rotation should emit structured events:

| Event | Recommended Metadata Fields |
| --- | --- |
| `client_credential.created` | Client ID, credential version/reference, credential type, actor/operator, timestamp. |
| `client_credential.registered` | Authorization server/client registration, key ID/certificate fingerprint if appropriate, policy version. |
| `client_credential.deployed` | Workload ID, environment, deployment version, secret version reference. |
| `client_authentication.succeeded` | Client ID, auth method, credential/key identifier if server provides it, timestamp, correlation ID. |
| `client_authentication.failed` | Client ID, reason code, source workload, timestamp; never log credential. |
| `client_credential.revoked` | Credential version/reference, actor, timestamp, and outcome. |
| `client_credential.rotation.completed` | Change ID, consumer coverage, verification result, and approver. |

Never log raw secrets, private keys, client assertions, access tokens, refresh tokens, or Authorization headers. For private keys, store a fingerprint/key ID rather than key content. For certificates, serial/fingerprint and issuer may be stored per policy.

### 11.1. Metrics and Alerts

Track:

- Client authentication success/failure counts by client ID and auth method.
- `invalid_client` error rate during rollout.
- Count of workloads still referencing the old secret version.
- Credential age and remaining time until expiry.
- Last successful authentication timestamp using the new credential version.
- Attempts to use the old credential after revocation.
- Propagation status of client registration/JWKS/trust store updates.

Never include secrets, tokens, or personal data in metric labels. Use normalized client IDs, workload IDs, and version references.

## 12. Test Matrix for Client Secret Rotation

| ID | Scenario | Check | Expected Result |
| --- | --- | --- | --- |
| ROT-001 | New credential created | Secret manager has new version, correct read permissions | Only authorized workloads can read the new version. |
| ROT-002 | New credential registered | Client authentication with new secret | Authorization server accepts per configuration. |
| ROT-003 | Old credential during overlap | Authenticate with old secret before cutover | Succeeds within the approved overlap window. |
| ROT-004 | Canary uses new secret | One instance makes a token request | Succeeds; access token has expected scope/audience. |
| ROT-005 | Rolling deployment | Update all replicas | No instances running the old version after completion. |
| ROT-006 | Infrequent worker | Trigger test job/scheduler | Worker reads new version and authenticates successfully. |
| ROT-007 | Old credential revoked | Disable/revoke old secret | Authorization server no longer accepts old secret. |
| ROT-008 | Negative test after revoke | Attempt client authentication with old secret | Rejected; no access token issued. |
| ROT-009 | New secret remains active | Token request after old secret is revoked | Succeeds; service remains healthy. |
| ROT-010 | Wrong client ID | Use new secret with a different client registration | Rejected. |
| ROT-011 | Wrong secret | One character of credential altered | `invalid_client` or contract error; no token issued. |
| ROT-012 | Secret manager unavailable | Workload cannot fetch new version | Old secret not logged; fail-safe per policy and alert fires. |
| ROT-013 | Stale secret version | Instance reads cached old version | Detected via version/metrics; rotation not reported complete. |
| ROT-014 | Multi-node authorization server | Register/revoke across different nodes | All nodes apply state within propagation SLO. |
| ROT-015 | Rollback during overlap | New credential fails before old is revoked | Workloads revert to valid old version; change marked rolled back. |
| ROT-016 | Rollback after revoke | Old secret already disabled | Do not assume old secret works; issue a new replacement credential. |
| ROT-017 | Scope/audience regression | New token issued after rotation | Not broader than pre-rotation policy absent a separate change. |
| ROT-018 | Private key rollover | New public JWK registered, client signs with new key | Assertion valid with new `kid`; old key removed after overlap. |
| ROT-019 | mTLS certificate rollover | New client certificate trusted | TLS/client auth and token binding work per policy. |
| ROT-020 | Log hygiene | Inspect app logs, proxy, APM, CI artifacts | No secrets, private keys, assertions, or raw tokens. |
| ROT-021 | Old credential retried | Post-revoke request uses old credential | Rejected and generates appropriate audit/alert. |
| ROT-022 | Autoscaling | New instance launches post-rotation | Instance reads current version, not a secret baked into an image. |
| ROT-023 | Multi-region | Consumers in standby region switch to new secret | No region retains old credential beyond overlap. |
| ROT-024 | Unrun scheduled job | Inspect config and run safe test trigger | No remaining references to old version; no scheduled consumer missed. |

## 13. Common Operational Pitfalls

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Revoking old secret before rollout finishes | Multiple replicas fail simultaneously with `invalid_client` | Use overlap and verify consumer coverage before revoking. |
| Updating only the primary deployment | Cron/workers/secondary regions still use old secret | Inventory all consumers, not just web pods. |
| Assuming deleting secret from vault revokes it | Authorization server may still accept old credential | Disable/revoke at the client authentication authority. |
| Sharing one secret across multiple clients | One leak impacts multiple systems | Separate credentials per workload/environment. |
| Copying secret into images | Old images still hold credentials and can be pulled | Fetch secrets at runtime, rebuild/retire old artifacts per policy. |
| No rollback plan | Failed rotation causes prolonged outage | Define overlap, rollback path, and point of no return. |
| Rolling back to a leaked secret | Attackers continue authenticating | Incident rotation must revoke compromised credentials, never restore them. |
| Failing to check scope/audience | Rotation accidentally yields broader client permissions | Compare before/after policies and test token claims. |
| Logging client assertions/token responses | Credentials and tokens leak into logs | Scrub across app, HTTP client, proxy, and APM. |
| Not monitoring old nodes | Old secret continues being used silently | Version telemetry and post-revoke negative tests. |
| Rotating keys while forgetting old/new public JWKS | Client assertion verification fails | Overlap public keys and roll out by `kid`. |
| Rotating certificates while forgetting trust store | TLS handshake or token binding fails | Verify CA chain and certificate binding end-to-end. |

## 14. Runbook Checklist: Before, During, and After Rotation

### Before Rotation

- [ ] Identify client ID, credential type, owner, environment, and all consumers.
- [ ] Verify current scopes, audience, grant types, and auth method.
- [ ] Confirm whether the authorization server supports overlap or requires staged client registration.
- [ ] Determine credential lifetime, job schedules, and propagation delay.
- [ ] Prepare new secret version, change ID, rollback plan, and accountable owner.
- [ ] Verify production credentials are not used in test environments.

### During Rotation

- [ ] Generate the new credential through a trusted channel.
- [ ] Register the new credential without expanding permissions.
- [ ] Store the credential in the secret manager and restrict access permissions.
- [ ] Roll out canary, then rolling update across consumers.
- [ ] Verify token requests and health checks using the new credential.
- [ ] Monitor `invalid_client`, stale replicas, and unrun jobs.
- [ ] Keep the old credential active only for the approved overlap window.

### After Rotation

- [ ] Confirm all consumers are using the new version.
- [ ] Revoke/disable the old credential at the authorization server or PKI.
- [ ] Test that the old credential is rejected and the new credential still works.
- [ ] Verify token scopes/audiences did not change unexpectedly.
- [ ] Inspect logs/traces/CI artifacts to confirm no credentials are present.
- [ ] Update inventory, expiry, owner, audit evidence, and change record.
- [ ] Set alerts for the next rotation and handle old credential copies per retention policy.

## 15. Conclusion and References

Client secret rotation is a controlled process spanning the authorization server, secret manager, application, and all dependent workloads. The standard approach to minimize downtime is generating a new credential, enabling overlap, rolling out in batches, verifying all consumers, and only then revoking the old credential. If the system does not support multiple active credentials, use a staged registration strategy or maintenance window; do not assume all OAuth providers have identical capabilities.

Client credentials must be distinguished from access tokens and refresh tokens. Changing a client secret does not automatically revoke issued tokens; during a credential compromise incident, investigate token issuance and evaluate revoking related grants/access tokens. Rotation is complete only when the old credential is disabled at the authentication authority, all consumers use the new credential, and verification evidence exists.

Relevant standards and references:

- **RFC 6749 — OAuth 2.0 Authorization Framework:** client authentication, token endpoint, and grants.
- **RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol:** OAuth client metadata registration, depending on system support.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking access/refresh tokens; distinct from disabling client credentials.
- **RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants:** client assertions and `private_key_jwt`.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and certificate-bound tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommendations for protecting credentials and tokens in OAuth deployments.
- **OWASP Secrets Management Cheat Sheet:** inventory, access control, rotation, auditing, and secret lifecycle management.
