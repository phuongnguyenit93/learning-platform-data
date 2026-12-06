# Coordinating Certificate, Signing Key, and Connection Credential Updates

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, a release may need to simultaneously update TLS certificates, token or message signing keys, and connection credentials for databases, brokers, or external services. These components have dependencies: clients must trust the new certificate before the server switches to it; verifiers must know the new public key before the signer issues tokens with the new private key; applications must receive the new credential and establish successful connections before the old credential is revoked.

If updated out of order, the system can enter a half-migrated state: new services use a certificate that old clients distrust, new tokens fail verification on some Pods, or connection pools retain the old credential after the secret changed. Multi-region deployments and Rolling Updates complicate matters because multiple versions can coexist during the transition.

This lesson presents how to plan rotations around dependencies, execute an overlap phase, switch signers/servers/clients in a controlled manner, refresh connection pools, verify per region, and preserve rollback options. The overarching principle is **expand acceptance of the new material first, switch the issuer/consumer second, and revoke the old material only when no legitimate consumers still need it**. The exception is when a key or certificate is compromised; in that case, emergency revocation may have to prioritize blocking risk even if it causes disruption.

## 1. Why must updates be coordinated?

A production application typically relies on multiple types of configuration and secrets:

| Component | Issuer / Provider | Consumer | Risk if changed out of sync |
|---|---|---|---|
| TLS server certificate | CA or certificate issuance system | Browsers, API clients, gateways, other services | Clients reject handshakes due to untrusted chain, SAN, or CA |
| mTLS client certificate | Internal CA or PKI | API gateways, service meshes, target servers | Service-to-service connections are rejected |
| Signing key | Token issuer, webhook signer, event producer | APIs, gateways, workers, verifying partners | New tokens/messages are rejected by old verifiers |
| Encryption key | KMS or secret manager | Services decrypting cookies, payloads, stored data | Old data cannot be decrypted or new data fails to read |
| Database credential | Secret manager or IAM | Applications and connection pools | New connections fail after the old credential is revoked |
| Broker credential | Identity provider/secret manager | Producers, consumers, connectors | Some workers fail to publish/consume |
| Connection endpoint/config | Platform or service discovery | Applications, proxies, workers | Connections go to the wrong host, port, database, tenant, or region |
| Trust bundle/JWKS | CA or key publisher | TLS clients, token verifiers | Some instances hold stale caches/trust stores and behave inconsistently |

A successful rotation must simultaneously guarantee value correctness, application timing, configuration version, and each consumer's reload capability. Updating a Secret object or file on disk alone does not prove the application is using the new value.

## 2. Mapping dependencies before making changes

Before updating, determine who generates, distributes, reads, and verifies each piece of data. For example, with TLS:

1. The CA issues the certificate and chain.
2. The secret manager stores the private key along with the certificate.
3. The Deployment mounts the secret into Pods.
4. The TLS server reads the file and loads the certificate into the listener.
5. Load balancers or clients verify the chain, hostname, and validity period.

If TLS terminates at the CDN, cloud load balancer, ingress, and service mesh, each tier may hold its own certificate. List every termination point; changing the certificate on ingress does not automatically update certificates on the load balancer or upstream mTLS.

With signing keys:

1. KMS/HSM or the secret manager holds the private key.
2. The issuer uses the private key to sign tokens/events.
3. The public key is distributed via JWKS or a trust store.
4. Verifiers cache the public key and check `kid`, signature, issuer, audience, and expiration.

With database credentials:

1. The database/IAM creates a new principal or credential.
2. The secret manager stores the new version.
3. The application receives the new config.
4. Connection pools open new connections using the new credential.
5. Health checks and queries verify operation.
6. The old credential is revoked once no connections or consumers need it.

Document the dependency map with owners, environments, regions, secret/config versions, consumers, and verification steps. Do not put secret values in diagrams or tickets; reference only secret IDs/versions.

## 3. General rotation process: Expand – Switch – Contract

A common workflow consists of three phases:

### 3.1. Expand: broaden acceptance

- Distribute the new CA certificate, public signing key, or credential to the consumers that need it.
- Update verifiers to accept both old and new keys/certificates during overlap.
- Prepare the new configuration as an immutable version; verify access permissions and format.
- Test on staging or a representative group of instances.
- Do not revoke old material yet, and do not switch all producers/servers to the new value yet.

### 3.2. Switch: transition the issuer or connection

- Switch the TLS server to the new certificate after clients trust the new CA/chain.
- Switch the signer to the new private key after verifiers receive the corresponding public key.
- Switch applications to the new credential/endpoint and verify connection pools establish connections cleanly.
- Roll out by batch/region/cohort; monitor handshakes, token validation, and connection errors.
- Keep the old compatibility path open for the defined rollback window.

### 3.3. Contract: revoke and clean up old values

- Remove the old trust anchor/key/credential only after valid lifetimes expire and all consumers have migrated.
- Verify no tokens, certificates, connections, or workers still need the old material.
- Revoke permissions, delete old secret versions per policy, and record the audit.
- Close the rotation after dashboards and live checks confirm stability.

Do not execute Contract immediately after a single new Pod reports Ready. Clients, regions, background workers, and external partners may update more slowly.

```mermaid
flowchart TD
    A[Inventory dependencies and owners] --> B[Issue new secret/config version]
    B --> C[Distribute new trust/key/credential to consumers]
    C --> D[Verify consumers accept old and new]
    D --> E[Canary switch server/signer/client to new value]
    E --> F{Handshakes, verification, and connections stable?}
    F -->|No| G[Hold / roll back switch if still safe]
    F -->|Yes| H[Roll out remaining regions and consumers]
    H --> I[Monitor through overlap window]
    I --> J{Any consumers still using old value?}
    J -->|Yes| K[Investigate, do not revoke yet]
    J -->|No| L[Revoke and contract old value]
```

## 4. Updating TLS certificates

### 4.1. Components to verify

A TLS certificate is more than a single file. Verify:

- Leaf certificate, intermediate chain, and root CA trusted by clients.
- SAN (Subject Alternative Name) includes the actual hostnames/service names.
- `NotBefore` and `NotAfter`, accounting for clock skew across machines.
- Extended Key Usage and Key Usage matching server/client roles.
- Private key matches the public key in the certificate.
- SNI, hostname verification, and algorithms supported by client/server.
- For mTLS, both client certificates and server trust stores.
- TLS termination across CDN, load balancer, ingress, service mesh, and application.

A certificate can have a valid signature yet still be rejected if the SAN is wrong, the chain lacks an intermediate, validity has not started, or the client distrusts the root CA.

### 4.2. Order for replacing CA/trust bundles and leaf certificates

When migrating to a new CA, typically distribute a trust bundle containing both the old CA and new CA to verifiers first. Once all verifiers trust the new CA, issue and deploy leaf certificates signed by that CA.

Reference sequence:

1. Verify the new CA, chain, and fingerprint over a trusted channel.
2. Update trust bundles on clients, gateways, service meshes, and workers to trust both old/new CAs.
3. Confirm each consumer has loaded the new trust bundle; do not just check the mounted file.
4. Issue a new leaf certificate for one test endpoint/region.
5. Check handshakes, hostnames, chains, and mTLS from representative client groups.
6. Deploy the new certificate to remaining endpoints in batches.
7. After the overlap window and once no old certificates remain in use, remove the old CA/certificate per policy.

If only replacing a leaf certificate while keeping the same CA, changing the trust bundle may not be needed; still verify chain, SAN, private key, and server/client reload behavior.

### 4.3. Zero-downtime certificate reload

Applications may read certificates at startup and hold them in memory. When the secret file changes, processes do not automatically load the new certificate unless a reload mechanism exists.

Common approaches:

- Reload TLS configuration via signal or a protected admin endpoint.
- Use a library that watches files and swaps certificate contexts safely.
- Restart/roll out Pods in batches with graceful connection draining.
- Let the proxy/ingress manage certificates and reload via platform mechanisms.

During reload, avoid abruptly dropping active TLS connections. New certificates normally apply to new handshakes; established connections may continue using the old session/TLS context depending on the implementation. Monitor new handshakes and old connections until drained.

### 4.4. Pre-switch and post-switch checks

Before switch:

- Certificate validity is long enough for rollout and rollback.
- SAN/hostname, chain, EKU, and private key match.
- Consumers already trust the new issuer.
- Test endpoint completes handshakes from representative clients/regions.

After switch:

- Monitor TLS handshake failures, unknown CA, hostname mismatch, expired/not-yet-valid, and mTLS rejections.
- Verify the certificate fingerprint/serial/issuer actually served by the endpoint.
- Confirm all load balancers, ingresses, and service meshes have switched.
- Ensure no old endpoints unexpectedly receive traffic.

## 5. Updating signing keys and verification keys

Signing keys commonly sign JWTs, webhooks, artifact metadata, or events. In an asymmetric model, the private key stays solely with the signer while the public key is distributed to verifiers. This lets you deploy the new public key before the issuer starts signing with the new private key.

### 5.1. Signing key rotation sequence

1. Generate a new key pair in KMS/HSM or the key management system.
2. Publish the new public key with a new `kid` via JWKS/trust store.
3. Wait for verifiers and caches to pick up the new public key; verify from all regions.
4. Test that verifiers accept tokens signed with the old key and test tokens signed with the new key.
5. Switch the issuer to sign with the new private key, setting the corresponding `kid`.
6. Continue keeping the old public key to verify still-valid old tokens.
7. Wait for token TTL, refresh/rotation windows, clock skew, and cache propagation per policy.
8. Remove the old public key from the JWKS/trust store and revoke/delete the old private key per procedure.

Do not remove the old public key immediately after the signer switches to the new key. Tokens issued with the old key can stay valid throughout their TTL; verifiers need the old public key to verify them.

### 5.2. `kid`, JWKS caching, and multiple verifier versions

Verifiers typically cache JWKS. Some instances may not have refreshed when the new key is added. Verify:

- JWKS contains both old and new keys during the overlap window.
- `kid` is unique, stable, and maps to the correct public key.
- Cache refresh/TTL is short enough for rotation without creating request storms.
- On encountering an unknown `kid`, verifiers can refresh JWKS within reasonable rate limits before rejecting.
- All regions, gateways, workers, and services enforce the same issuer/audience policy.
- Weak algorithms or arbitrary algorithms taken from token headers are never accepted.

Do not bypass signature, issuer, audience, expiry, or `nbf` checks to work around rotation errors. If verifiers do not know the new key yet, pause signer expansion or restore public key distribution.

### 5.3. Encryption keys differ from signing keys

Encryption keys require the ability to decrypt data previously encrypted with the old key. The typical pattern is:

- Overlap phase: decrypt with old and new keys; encrypt with the old key or gradually shift to the new key as planned.
- Switch phase: encrypt new data with the new key; keep the old key to decrypt old data.
- Re-encryption phase: read old data, decrypt with the old key, then re-encrypt with the new key, with checkpoints and verification.
- Contract phase: remove the old key only once no ciphertext requires it and backups/retention have been handled.

If the old key is deleted before data is re-encrypted or retention expires, data may become permanently undecryptable. For suspected compromised keys, balance the risk of continued use against losing decryption capability; decisions must follow incident/security runbooks.

## 6. Updating connection details and credentials

Connection details typically include endpoint, port, database/schema, username, password/token, TLS mode, CA bundle, pool size, and timeouts. These values can be released as a versioned configuration to prevent applications from receiving half-old and half-new values.

### 6.1. Database credential rotation

If the database supports multiple principals, create a new credential while the old credential remains valid:

1. Create a new user/role with least-privilege permissions equivalent to application needs.
2. Store the new credential in the secret manager and verify secret read permissions.
3. Update a test group of Pods to open new connections using the new credential.
4. Check permitted read/write queries, TLS, transactions, and pool health.
5. Roll out the new credential to all consumers/regions.
6. Drain/recycle old connection pools; open connections may remain authenticated with the old credential until closed.
7. Confirm no connections/sessions remain using the old principal.
8. Revoke the old credential and monitor authentication failures.

If the platform allows only one credential at a time, use database/IAM-supported rotation mechanisms or a controlled cutover window. Do not change a password and expect existing connection pools to update themselves; already-open connections and new connections behave differently.

### 6.2. Connection pools and long-lived connections

Applications may hold connections to databases or brokers for hours. Changing a secret on the filesystem does not re-authenticate existing connections.

Check:

- Can the pool reload credentials and create new connections?
- Is there a `maxLifetime`/connection age to phase out old connections gradually?
- Can pools drain in batches without exhausting capacity?
- Are in-flight transactions allowed to finish before connections close?
- Do retries on auth failures use backoff and limits?
- Can health checks verify new connections using the new credential?

Do not close all pools simultaneously across all Pods if the database lacks capacity for a reconnect storm. Roll out in batches, cap connection creation rates, and monitor connection counts.

### 6.3. Changing database/broker endpoints or CAs

If changing hostname, port, cluster, or CA, update client trust/config before switching endpoints. With brokers, producers and consumers may maintain long-lived connections; perform controlled reconnects, verify consumer groups/offsets/leases, and avoid duplicate message processing.

If changing both endpoint and credential, package them into a consistent config revision. Never let a Pod pair the new host with the old credential or CA if that combination is invalid.

## 7. Versioning secrets/configs and atomic updates

A common hazard occurs when an application watches updated secret files but reads them at different times. For example, the new certificate is mounted while the private key is still the old version, or a new username is paired with an old password.

Manage a group of related settings as a single revision/bundle:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-connection-config-v7
data:
  DB_HOST: db-primary.internal
  DB_PORT: "5432"
  DB_NAME: checkout
  DB_TLS_MODE: verify-full
---
apiVersion: v1
kind: Secret
metadata:
  name: checkout-db-credential-v7
type: Opaque
stringData:
  username: app_checkout_v7
  password: REPLACE_WITH_SECRET_MANAGER_REFERENCE
```

This example only illustrates the structure; in production, credentials should be provisioned and synced from a secret manager or proper identity mechanism. Do not commit real passwords to Git, ConfigMaps, images, or logs.

Deployments can reference specific revisions for traceable rollouts. When switching revisions, new Pods read synchronized configs/secrets of the same version. After verification, keep the old revision during the rollback window per policy; do not delete it immediately.

### 7.1. Kubernetes Secrets and reload behavior

- Volume-mounted Secrets can be updated after a delay; the application must still re-read files or reload contexts.
- Secrets consumed via environment variables do not change automatically in running processes; Pods usually require a restart/rollout to receive new values.
- Mounting via `subPath` does not receive Secret updates via standard projected volume mechanisms; understand your workload's mount type.
- A changed file does not guarantee the application adopted the new value; verify non-sensitive fingerprints/versions or perform test connections.
- Do not print secret contents to logs for verification. Use secret version IDs, certificate serials/fingerprints, or normalized principal names.

### 7.2. Application-level atomicity

If a certificate and private key form a pair, the application should load both into a new TLS context and atomically swap the active context. If validation fails, keep the old context and report an error; never replace half of a live configuration.

Similarly, connection bundles should validate host, database, TLS mode, and credential before creating a new pool. Shift traffic to the new pool only after a test connection succeeds; then drain the old pool.

## 8. Coordinating order across multiple change types

When a release changes certificates, signing keys, and database credentials simultaneously, sequence them by dependency instead of changing everything at once.

| Change | Prepare first | Switch | Revoke old value only when |
|---|---|---|---|
| CA/trust bundle | Distribute new CA to verifiers | Switch endpoints to new leaf certificates | No legitimate endpoints/clients need the old CA |
| TLS server certificate | Clients trust new chain; key/cert pair checked | Reload listeners or roll out endpoints | New handshakes are stable and old connections drained |
| Signing key | New public key present on all verifiers | Issuer signs tokens/events with new key | Old tokens expired/revoked and verifier caches updated |
| Encryption key | Consumers can decrypt both old/new keys | Encrypt new data with new key; re-encrypt old data | No ciphertexts/backups need the old key |
| DB credential | New user has permissions and secret distributed | Pods open new connections; pools transition gradually | No connections or workloads use the old principal |
| Broker credential | Producers/consumers granted new permissions | Reconnect and verify publish/consume | No sessions/connections use the old credential |
| Endpoint/CA bundle | DNS, routes, firewall, and trust ready | Switch config by revision | No clients need the old endpoint and rollback window closed |

When changes depend on one another, write the exact sequence in the runbook. For instance: update trust bundles before certificates; update public keys before signers; create new DB principals before swapping pools; revoke old credentials only after old connections drain.

## 9. Multi-version and multi-region rollouts

During Rolling Update, some Pods may still use the old secret revision while new Pods receive the new revision. This is safe only if both sides are compatible during overlap.

In multi-region deployments, regions may update secret caches, JWKS, trust bundles, or connection pools at different times. Do not switch signers/servers globally just because one region updated successfully.

Suggested sequence:

1. Choose a pilot region with good telemetry and rollback capability.
2. Distribute new trust/public keys/credentials to consumers in that region.
3. Verify all pilot verifiers/clients received the new values.
4. Switch one small endpoint or signer, monitoring handshakes/auth/connections.
5. Expand to subsequent regions at checkpoints.
6. Switch global issuers or credentials only once required consumers are ready.
7. Monitor workers, batch jobs, disaster recovery regions, and low-activity partners.
8. Revoke old values after the entire footprint clears the overlap window.

Pay special attention to DR/standby systems. A low-traffic region may not open connections frequently, so credential errors surface only during failover. Proactively test connectivity and verify keys/certificates in standby regions before revoking old material.

### 9.1. Coordinating rotation with deployment strategies

| Strategy | How updates are coordinated | Risks to control |
|---|---|---|
| Recreate | Prepare and test new trust/key/credential beforehand; stop old workload within a window, start new workload with a complete config revision | If new material is wrong, all capacity may fail to connect; pre-verify and prepare recovery paths |
| Rolling Update | Update in batches; new Pods use the new revision while old Pods run with the old revision | Both groups must be compatible during overlap; do not revoke old values while old Pods/workers remain |
| Blue-Green | Update and validate config in Green, verify trust/key/connections end-to-end before shifting traffic | Blue may not read tokens or data created by Green; keeping Blue does not automatically guarantee safe switch-back |
| Canary | Test new certificate/key/credential on a small cohort or region, verifying handshakes/auth/pools before expanding | Metrics must split by version/region; do not expand if only one consumer group received the new revision |

Across all four strategies, the actual secret/config revision and state of consumers—not Pod Ready or deployment rollout complete—govern whether to advance. Those statuses do not prove external clients, background workers, or DR regions have picked up new trust/keys/credentials.

## 10. Rollback when rotation fails

Rolling back config/secrets is not always straightforward. Before revoking old values, maintain an overlap window so you can switch back if errors arise.

| Failure | Possible actions to consider |
|---|---|
| Clients do not trust new CA yet | Keep old certificate, supplement trust bundle, and re-verify before switching |
| New leaf certificate has wrong SAN/chain | Switch endpoint back to valid old certificate if still safe; reissue new certificate |
| A verifier lacks the new public key | Halt signer switch or restore JWKS distribution; never bypass signature verification |
| New tokens already issued with new key | Keep new public key for verification; do not delete key merely because issuer rolled back |
| New DB pool cannot connect | Keep old credential if unrevoked; check permissions, host, TLS, and pool before retrying |
| Old credential already revoked | Provision a safe replacement credential or fix connectivity forward; never assume restoring the old secret restores permissions |
| New endpoint works in only one region | Keep traffic in verified region; do not shift global routes until regions pass |

If a key or credential is compromised, do not keep the old value solely for convenient rollback. That is an emergency rotation: prioritize revoking/containing compromise, then recover with new keys/credentials and accept potential re-authentication or reconnection.

### 10.1. Distinguishing normal rollback from emergency rotation

- **Scheduled rotation:** can run overlap; verifiers/clients accept old and new; switch in batches; revoke after verification.
- **Emergency rotation due to compromise:** must immediately curb attacker use of the secret; overlap may have to be shortened or eliminated; requires incident commander and security owner decisions on impact, reissuance, and recovery.

Do not use a scheduled rotation runbook for an exposed private key if doing so prolongs the window an attacker can use it. Conversely, do not execute an emergency revoke simply because one Pod has not reloaded a secret during normal rotation without assessing scope; fix distribution issues before revoking.

## 11. Testing and verification after each step

Do not just check that the secret manager reports a new version created. Verify end-to-end from actual consumers:

### 11.1. Certificates

- Handshakes succeed from representative clients/regions.
- Hostnames/SANs, chain, issuer, expiry, and mTLS identity are accurate.
- Endpoints actually serve the new certificate serial/fingerprint.
- No abnormal spike in handshake failures.
- TLS termination at every tier is updated.

### 11.2. Signing/encryption keys

- Tokens/messages signed with the new key are accepted by all verifiers.
- Old tokens still verify during the overlap window.
- `kid`, issuer, audience, algorithm, and expiry are checked properly.
- Data encrypted with the old key remains decryptable.
- New keys have audit logs and proper access controls; private keys are not distributed to verifiers.

### 11.3. Connection config/credentials

- New Pods open connections using the new credential.
- Test queries/transactions/produces/consumes succeed with required permissions.
- New pools are healthy; old connections drain in batches.
- No reconnect storms, auth failures, or connection exhaustion.
- Endpoints/CAs/hostnames are accurate across regions and DR sites.

## 12. Observing rotation

Dashboards should monitor both distribution progress and usage outcomes. Never place secret values into metric labels or logs.

| Signal | What to observe |
|---|---|
| Certificate expiry horizon | Days remaining until certificate expiration per endpoint/region |
| TLS handshake failures | Categorized by unknown CA, expired, hostname mismatch, bad certificate, protocol error |
| Certificate serial/fingerprint | Which endpoints still serve old vs. new certificates |
| JWKS refresh status | Whether verifiers received new keys, cache age, and refresh errors |
| Token validation failures by `kid` | Verification failure rates by key ID and service/region |
| Encryption/decryption failures | Whether any consumer fails to read old/new ciphertexts |
| DB authentication failures | Whether new connections succeed with the new credential |
| Connection pool age | Whether long-lived connections still use the old credential |
| Broker reconnect/auth failures | Whether producers/consumers switched credentials and endpoints |
| Config revision adoption | Percentage of Pods/workers running the right config/secret revision |
| Old credential usage | Whether old principals/keys/certificates are still used |

Track separately by service, version, region, environment, and consumer class. A global metric can hide a background worker that starts only once a day or a DR region that has never reconnected since rotation.

## 13. Practical example: updating TLS certificate and database credential for checkout API

Suppose `checkout-api` runs in three regions with four Pods per region. The team needs to replace the TLS certificate for the internal gateway and rotate the database credential. The old certificate has 20 days remaining; the old credential is scheduled for revocation after all pools switch over.

**Step 1 — Inventory and prepare.** Identify which gateways, ingresses, service meshes, API clients, database endpoints, pools, and workers use the old values. Create the new certificate and new database principal; store them in the secret manager under separate versions.

**Step 2 — Expand trust.** Distribute the new CA into client/gateway trust bundles if the CA changes. Verify fingerprints/chains and run test handshakes. If only replacing a leaf cert under the same CA, still check SAN, chain, and private key.

**Step 3 — Canary certificate.** Update one pilot gateway/region, reload the certificate, and verify handshakes from representative clients. Monitor for unknown CA, hostname mismatch, TLS alerts, and connection resets.

**Step 4 — Prepare database credential.** Grant least-privilege permissions to the new principal, update the secret revision, and deploy a test Pod. The Pod must establish new connections, run test read/write queries, and confirm pool health.

**Step 5 — Batch rollout.** Move batches of Pods in the pilot region to the new config revision. Each batch advances only when the certificate fingerprint and database principal match the expected versions, auth failures do not spike, and latency is stable. Then repeat across the remaining regions.

**Step 6 — Drain old connections.** Wait for in-flight transactions to finish, recycle pools via max lifetime or graceful reload mechanisms. Inspect connection catalogs/telemetry to confirm no sessions use the old principal.

**Step 7 — Contract.** Once all regions, workers, and DR sites have migrated, the overlap window ends, and no old connections remain, revoke the old credential. If the old CA or old certificate is no longer needed, retire it per policy and update the inventory.

**Step 8 — Close rotation.** Record the change ID, secret version ID, certificate serial/fingerprint, switch/revocation timestamps, test outcomes, and owner. Configure expiry alerts for the new certificate.

If a region fails to open new connections, retain the old credential in that region if unrevoked, halt expansion, and investigate permissions, DNS, firewall, TLS, and config revisions. Never revoke the old credential globally simply because most Pods switched cleanly.

## 14. Checklist for coordinating certificate, signing key, and connection updates

### Before rotation

- [ ] Inventory exists for certificates, signing/encryption keys, credentials, endpoints, and consumers.
- [ ] Owners, regions, environments, secret/config versions, and expiries are identified.
- [ ] Scheduled rotation is distinguished from emergency rotation due to compromise.
- [ ] Plan covers overlap, switch, contract, and rollback.
- [ ] Appropriate backups/restore or recovery paths exist; secrets are never copied into docs/logs.

### Trust and keys

- [ ] New CA/trust bundle is distributed before endpoints switch certificates.
- [ ] Certificates have matching SANs, chains, EKUs, validity, and private keys.
- [ ] TLS termination across CDN/LB/ingress/mesh/app is inventoried.
- [ ] Public signing keys/JWKS reach verifiers before signers switch keys.
- [ ] `kid` is unique; cache refresh and token TTL/clock skew are factored into overlap.
- [ ] Old encryption keys are retained until ciphertexts/backups needing them are handled.

### Connections and rollout

- [ ] New credentials have least-privilege permissions and are tested with real connections.
- [ ] Related configs/secrets are versioned and applied as a consistent bundle.
- [ ] Reload behavior is verified; env vars and mounted files have different lifecycles.
- [ ] Connection pools are recycled/drained in batches to avoid reconnect storms.
- [ ] Each region, worker, gateway, and DR site has been checked.
- [ ] Old credentials/keys/certificates are revoked only when no legitimate consumers need them.

### After rotation

- [ ] Monitor TLS handshake, token validation, decryption, and database/broker auth failures.
- [ ] Verify the fingerprints/serials, `kid`, principals, and config revisions actually in use.
- [ ] No unexpected connections or consumers remain on old material.
- [ ] Audit logs record creation, distribution, switch, revocation timestamps, and owners.
- [ ] Next expiry/rotation alerts are updated.

Coordinating updates to certificates, signing keys, and connection details is a problem of ordering and timing, not just changing secret values. Distribute new trust/read capabilities first, switch endpoints/signers/clients in batches, verify consumers actually use the new revision, and revoke old values only after the overlap window closes. When signs of compromise appear, switch to an emergency rotation process prioritizing containment and dedicated impact assessment.
