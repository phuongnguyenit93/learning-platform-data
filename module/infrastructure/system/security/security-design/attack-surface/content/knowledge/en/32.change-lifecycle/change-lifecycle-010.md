# Revoking credentials in the change lifecycle

> Chapter: Change and lifecycle  
> Topic: Revoke credential

## Learning objectives

After this lesson, learners can:

- Explain what a credential is, and distinguish revocation, rotation, expiration, and identity disablement.
- Identify change events that must trigger credential revocation.
- Identify all related credentials, principals, login sessions, tokens, and dependencies.
- Plan safe revocation, including issuing replacement credentials, migrating workloads, and disabling old credentials.
- Respond urgently when credentials are exposed or show signs of abuse.
- Verify revocation effectiveness across issuing systems, caches, sessions, replicas, and running workloads.
- Retain evidence, update inventory, and close changes following lifecycle procedures.

## 1. Credentials and credential revocation

A credential is information or an artifact used to authenticate a principal or prove access rights in a system. Credentials may be passwords, API keys, access tokens, refresh tokens, SSH keys, private keys, client certificates, database passwords, cloud access keys, signing keys, or secrets used between workloads.

Credential revocation is the action of rendering a credential no longer accepted for authentication or authorization. Once revocation succeeds, new requests using that credential must be rejected by the system's mechanisms. For credentials that have spawned other sessions or tokens, revoking derived artifacts and active sessions must also be evaluated.

Revocation is part of the change lifecycle because credentials can become invalid or unnecessary when:

- Personnel leave the organization or change roles.
- A vendor, partner, or service account relationship ends.
- An application, service, server, or environment is retired.
- A credential is exposed, copied, or shows signs of unauthorized use.
- Access permissions, scope, or trust boundaries change.
- A credential is replaced during scheduled rotation.
- A contract, certificate, signing key, or temporary access expires.

Credentials that outlive their required use create an unnecessary access path. Timely revocation reduces the attack surface, limits impersonation, and prevents old permissions from continuing to be used after a change.

## 2. Distinguishing revocation, rotation, expiration, and disablement

These operations are related but carry distinct meanings.

| Concept | Meaning | Example |
|---|---|---|
| Revoke | Make the current credential no longer accepted | Revoke an exposed API key |
| Rotate | Replace a credential with a new one, then remove the old credential | Issue a new secret for a database service |
| Expire | Credential automatically loses validity after a defined time or duration | Access token lives for 15 minutes |
| Disable identity | Prevent a principal from logging in or using permissions per system policy | Disable an employee account |
| Terminate session | Cancel an existing authenticated session | Revoke a session cookie |
| Remove authorization | Remove permissions granted to a principal | Remove role binding from a service account |

Disabling an account does not always revoke previously issued API tokens. Deleting an API key from a secret manager does not invalidate the key if the target system still accepts it. Changing a password does not guarantee existing login sessions have been terminated.

Therefore, a revocation plan must identify the exact mechanism in each system: credential issuer, identity provider, resource server, session store, gateway, cache, and workloads consuming the credential.

## 3. Credential types and revocation mechanisms

| Credential type | Common revocation mechanism | Points to check |
|---|---|---|
| User password | Reset password, lock account, or disable login | Sessions, tokens, and fallback login methods |
| API key | Disable/delete key at issuing system | Replicas, caches, applications, and key usage logs |
| OAuth access token | Token introspection, denylist, or short lifetime | Whether resource servers check token state |
| OAuth refresh token | Revoke token/family and terminate grant | Access tokens already issued from the refresh token |
| Session cookie | Delete server-side session, rotate session ID, or revoke session family | Multiple devices, session stores, and caches |
| SSH public key | Remove key from authorized_keys or centralized management | Bastions, automation, distributed authorized_keys |
| TLS/client certificate | Revoke certificate via CA, CRL, or OCSP; remove trust | OCSP cache, trust stores, and update intervals |
| Cloud access key | Disable/delete access key in IAM | Temporary sessions already assumed and workload caches |
| Database credential | Change password, revoke login or role | Connection pools and open connections |
| Signing/encryption key | Stop trusting, rotate key, update verifiers or key policies | Signed artifacts, legacy data, and transition workflow |
| Service account token | Revoke/rotate token or change identity binding | Pods, jobs, workloads, and issued tokens |
| Personal access token | Revoke token in management system | Automation, Git remotes, CI/CD, and integrations |

Not all platforms support instant revocation. Some access tokens are self-contained JWTs verified offline by resource servers; they may remain valid until expiration without introspection or a denylist. Some temporary cloud sessions persist until expiry even after the root access key is disabled. Understand each mechanism's limits before declaring revocation complete.

## 4. Change events that trigger revocation

Credential revocation must be tied to change, HR, asset, and incident response processes.

### Personnel and partner changes

- Employees depart, switch teams, or change job scope.
- Contractor or partner accounts reach contract end.
- Temporary access expires.
- Shared accounts are replaced by individual or workload identities.
- Indicators show credentials shared outside permitted scope.

When personnel depart, identify primary accounts, admin accounts, SSH keys, personal tokens, sessions, trusted devices, and credentials stored in developer tools.

### System and service changes

- A service or application is retired.
- Workloads move to a new identity provider or secret manager.
- Databases, APIs, or endpoints change authentication mechanisms.
- Dev/test environments are separated from production.
- Access permissions or trust boundaries are narrowed.
- Pipelines, runners, hosts, or devices are replaced.
- Vendors change or terminate integrations.

### Security events

- Secrets appear in repositories, images, logs, tickets, or build artifacts.
- Anomalous logins or access from unexpected locations or devices occur.
- Endpoints or servers storing credentials are compromised.
- Credentials are mistakenly sent to unauthorized recipients.
- Malware or secret-exfiltration behavior is detected.
- Indicators of exploitation target the token-issuing system.

In suspected exposure situations, do not wait for the normal rotation schedule. Execute the incident response workflow and revoke according to urgency.

## 5. Credential inventory and dependency relationships

Safe revocation is impossible without knowing which credentials exist, who owns them, and which components consume them. Organizations should maintain credential metadata inventory without storing plaintext secret values.

Minimum fields:

| Field | Content |
|---|---|
| Credential ID | Internal identifier or issuer-assigned ID |
| Credential type | API key, certificate, token, SSH key, password, etc. |
| Principal | User, service account, workload identity, or client |
| Issuer | System creating and managing the credential |
| Consumer | Application, job, host, pipeline, or integration using it |
| Scope/permissions | Permissions and resources the credential can access |
| Environment | Dev, test, staging, production |
| Owner | Accountable team |
| Created/last used | Creation timestamp and most recent usage |
| Expiration | Expiration timestamp or validity duration |
| Dependencies | Secret store, cache, connection pool, replica, session |
| Revocation method | API or procedure used to revoke |
| Rotation/review date | Rotation and review schedule |
| Status | Active, staged, revoked, expired, exception |

Inventories should keep metadata such as certificate fingerprints or key IDs, never actual private keys, passwords, or tokens. Logs and tickets should contain only IDs or masked identifiers, never credential values.

For shared credentials, identify each consumer before making changes. If a key is used by multiple services, abrupt revocation can cause wide outages. This is also a signal to separate credentials per workload in the next change.

## 6. Controlled revocation workflow

For routine changes, apply a planned workflow to minimize service disruption risk.

### Step 1: Identify rationale and scope

Document the triggering event, credential to revoke, principal, consumers, environment, permissions, resources, and owner. Determine whether this is a scheduled change, architectural change, offboarding, or security incident.

### Step 2: Verify ownership and dependencies

Cross-check inventory, secret managers, application configs, pipelines, audit logs, and owner confirmations. Find every place the credential is used, including periodic jobs, failover, backups, and DR environments.

Do not search by printing full secrets to terminals or logs. Use secret IDs, key IDs, fingerprints, config variable names, and metadata.

### Step 3: Assess impact

Identify requests, jobs, integrations, or users potentially affected. Assess ability to issue new credentials, propagation times, session lifetimes, and rollback capability.

### Step 4: Prepare replacement credentials if needed

Create a new credential with least privilege, appropriate lifetime, and clear owner. Store it in an approved secret manager or provisioning mechanism. Never send secrets via chat, unencrypted email, or tickets.

### Step 5: Migrate consumers to the new credential

Update applications, workloads, pipelines, connection pools, and integrations. For multi-replica systems, deploy in batches or rolling updates. Verify consumers authenticate successfully using the new credential.

### Step 6: Revoke the old credential

Disable or revoke at the issuer; remove from distribution points and active configs; revoke derived sessions or tokens as needed. If a denylist or token introspection mechanism exists, update it per procedure.

### Step 7: Verify

Attempt authentication with the old credential within an approved test scope and method. Results must show the old credential is rejected. Verify the new credential works and workloads no longer use the old credential.

### Step 8: Monitor and close the change

Monitor authentication errors, retries, failed jobs, alerts, and audit logs. Update inventory, tickets, dependency diagrams, and credential status. Close the change when evidence is complete.

## 7. Emergency revocation when credentials are exposed

When evidence shows a credential is exposed or actively abused, prioritize blocking unauthorized access. Do not delay revocation merely to preserve routine transition workflows.

Response workflow:

1. Record the event, credential ID, principal, issuer, and related systems.
2. Assess permissions and resources the credential can access.
3. Revoke or disable the credential at the issuer using prepared response permissions.
4. Revoke derived sessions, refresh tokens, certificates, or tokens per platform capabilities.
5. Block or restrict additional access paths if needed, such as disabling the principal or isolating workloads.
6. Rotate other secrets that may have been exposed from the same source.
7. Inspect audit logs to identify anomalous usage and impact scope.
8. Issue new credentials after verifying consumers and a clean environment.
9. Monitor usage of the old credential and confirm requests are rejected.
10. Retain evidence, root cause, and recurrence-prevention actions.

If a credential holds very broad permissions, consider temporarily disabling the principal or narrowing permissions before finishing the investigation. Decisions must weigh service disruption impact against the danger of the credential remaining active.

Do not delete logs or traces of an exposed credential. Preserve evidence per incident response procedures. Never record actual secret values in incident reports.

## 8. Revoking tokens, sessions, and derived credentials

A root credential may issue many other artifacts. Revoking the root credential does not necessarily invalidate all those artifacts.

### OAuth access tokens and refresh tokens

- Revoke refresh tokens or token families to prevent issuing new access tokens.
- Check whether resource servers support introspection or denylists.
- For self-validating JWTs, consider expiration time, key rotation, and additional revocation controls.
- If tokens have broad scope or suspected abuse, revoking the related grant or session may be necessary.
- Verify applications do not keep using cached tokens.

Short-lived access tokens reduce the window in which an exposed token can be used. However, refresh tokens can preserve access much longer unless properly protected and revoked.

### Session cookies

Delete server-side sessions, revoke all sessions for the principal, or increment session version to invalidate old sessions. Clearing browser cookies is insufficient if the server still accepts the old session ID.

### Cloud temporary credentials

Disabling long-lived access keys does not necessarily cancel already-issued temporary sessions. Check session lifetime, trust policies, session revocation, or deny policies per platform capabilities. For high-privilege roles, prefer mechanisms that stop old sessions from continuing access and inspect audit logs.

### SSH keys and certificates

Remove public keys from all authentication points, including bastions, authorized_keys, automation, and centralized management systems. For certificates, update revocation status at the CA and verify verifiers check CRL/OCSP or timely trust updates.

## 9. Revoking API keys and workload secrets

API keys are often stored in secret managers and distributed to multiple consumers. Revocation requires coordination between the issuer and consumers.

Recommended workflow:

- Identify key ID, principal, scope, and endpoints accepting the key.
- List consumers via inventory, configs, and logs.
- Create a new key with minimal scope if the service must remain operational.
- Update the secret version in the secret manager.
- Deploy consumers to read the new secret; confirm all replicas updated.
- Disable the old key at the API provider.
- Verify requests using the old key are rejected.
- Remove old copies from controllable configs, pipeline variables, files, and caches.
- Monitor failed requests and authentication logs post-change.

For systems supporting two active keys simultaneously, a short overlap window can support migration. Overlap duration must be bounded and documented. Once complete, disable the old key immediately; never leave two keys active indefinitely, as that increases the number of abusable credentials.

## 10. Revoking database credentials and open connections

Changing a database password does not always terminate already-authenticated connections. Connection pools may hold open sessions and continue running queries with granted permissions.

When revoking:

1. Identify database roles, principals, clients, and connection pools using the credential.
2. Create a new credential or role if operations must continue.
3. Update the secret manager and deploy consumers.
4. Revoke login or change the old credential.
5. Terminate existing sessions per policy and appropriate admin privileges.
6. Verify connection pools reconnect using the new credential.
7. Check logs to ensure the old credential is no longer accepted.

If a database role is shared across services, consider separating roles per workload. Do not terminate all production connections without understanding impact; use rolling updates or maintenance windows when incident severity allows. For exposed credentials under active abuse, execute urgent containment per incident response.

## 11. Revoking certificates and cryptographic keys

Certificates and keys may protect TLS, client authentication, artifact signing, or data encryption. Revocation must distinguish certificates, private keys, CA trust, and previously created data.

For certificates:

- Identify serial number, issuer, subject, SANs, validity period, and consumers.
- Issue a replacement certificate if the service must continue.
- Revoke the certificate at the CA with an appropriate reason code.
- Update CRL or OCSP and verify verifiers actually check revocation status.
- Remove the certificate from trust stores, gateways, load balancers, and workloads where no longer needed.
- Monitor handshake errors and connections still using the old certificate.

For signing keys, identify which verifiers trust which keys, which artifacts are already signed, and how to transition to the new key. For encryption keys, never delete keys still needed to decrypt existing data. Distinguish stopping use for new encryption, revoking usage rights, disabling keys, and destroying keys per key management workflows.

Irreversible destruction of encryption keys can render data permanently undecryptable. This is a high-impact change requiring confirmation of backups, retention, legal obligations, and recovery plans before execution.

## 12. Automating revocation in the change lifecycle

Automation reduces orphaned credentials and shortens response time. However, workflows must have trusted event sources, least-privilege execution rights, audit logs, and error handling.

Common triggers:

- HR/offboarding emits an account termination event.
- Service catalog marks a service retired.
- IAM system detects temporary access expiration.
- Secret manager detects overdue credentials or rotation schedules.
- Incident response confirms secret exposure.
- CMDB or cloud events indicate an asset was replaced.
- Owner approves principal or permission-scope changes.

An automated workflow might look like:

```mermaid
flowchart TD
    A["Change event"] --> B["Identify principal and credentials"]
    B --> C["Reconcile owner, consumers, scope"]
    C --> D{"Urgent?"}
    D -- "Yes" --> E["Disable / revoke immediately"]
    D -- "No" --> F["Issue replacement credential"]
    F --> G["Migrate consumers and test"]
    G --> H["Revoke old credential"]
    E --> I["Revoke derived sessions/tokens"]
    H --> I
    I --> J["Test rejection and inspect logs"]
    J --> K["Update inventory, close change"]
```

Never allow an event lacking clear identifiers to automatically delete credentials in bulk. If mapping is uncertain, route to a verification state or approval workflow. Emergency actions require controlled, logged break-glass permissions.

## 13. Verifying revocation

A revocation API returning success proves only that the issuer received the request. You must verify that resource servers and consumers actually reject the old credential.

Verification matrix:

| Check | How to perform | Expected outcome |
|---|---|---|
| Issuer status | Look up credential ID at issuer | Revoked/disabled |
| Authentication | Send controlled test request with old credential | Rejected |
| Replacement | Use new credential from representative consumer | Succeeds within new scope |
| Session | Check old session | Canceled or invalidated per policy |
| Refresh token | Attempt refresh with old token | Rejected |
| Cache | Inspect gateway, secret cache, and replicas | No longer using old credential |
| Runtime | Inspect processes, pods, jobs, and connection pools | Switched to new credential |
| Audit | Search for credential usage post-revocation | No valid use; old requests logged as rejected |
| Dependencies | Check backups, DR, and integrations | No consumers remain dependent on old credential |

Test old credentials only in approved environments and scopes. Never put real tokens into command histories, tickets, or logs. Use a test client capable of masking credential values and record only HTTP status, request ID, and timestamp.

For self-contained JWTs, sending a test request to the resource server is necessary to verify actual behavior. Checking token signatures or issuer status alone does not prove all resource servers have stopped accepting that token.

## 14. Propagation delay and revocation limits

Revocation may not be instantaneous due to caches, replication, session stores, gateways, or independent verifiers.

Factors to measure:

- Time for the issuer to update state.
- Time for replicas to receive changes.
- Cache or session TTLs.
- Remaining token lifetime.
- CRL/OCSP synchronization intervals.
- Rolling restart or workload update times.
- Long-lived connections and connection pools.
- Offline verifiers or those not checking revocation status.

Set propagation targets by credential type and risk level. High-privilege or exposed credentials require faster revocation mechanisms. For long-lived tokens, consider shortening lifetimes, introspection, or architectural denylists.

If a platform does not support immediate revocation, apply additional mitigations such as disabling the principal, narrowing policies, blocking access paths, rotating signing keys per plan, or isolating workloads. Document the remaining exposure window and accountable owner.

## 15. Rollback, continuity, and avoiding lockouts

Revoking credentials can disrupt services if dependencies are missed. Change plans must balance continuity with preventing old credentials from continuing to operate.

For planned changes:

- Create replacement credentials before disabling old credentials.
- Verify new permissions are no broader than required.
- Update consumers or replicas incrementally.
- Confirm health checks, jobs, and integrations.
- Revoke old credentials after cutover.
- Monitor and retain recovery capability via new credentials or re-issuance processes.

Never roll back by re-enabling a credential that was exposed or revoked for security reasons. If the new credential causes errors, issue another replacement credential, fix configs, or recover workloads safely. For credentials suspected of compromise, prioritize containment over continuity and coordinate with the incident commander/owner.

For offboarding, ensure controlled backup administrative accounts exist to avoid locking out the organization. Emergency accounts must have owners, MFA, monitoring, and periodic testing.

## 16. Evidence management and audit trails

Revocation evidence must suffice for others to verify the action occurred and its actual effect.

Record:

- Change/incident ID and revocation rationale.
- Credential ID or fingerprint, never the actual secret.
- Principal, issuer, consumers, and owner.
- Request timestamp, issuer confirmation timestamp, and resource-server verification timestamp.
- API/actions executed and results.
- Replacement credential and new permission scope.
- Derived sessions/tokens handled.
- Test results for old and new credentials.
- Consumers, replicas, or caches inspected.
- Exceptions, propagation delay, and residual risk.
- Implementer, approver, and verifier.

Logs must be tamper-protected with need-to-know access controls. Never log plaintext passwords, access tokens, refresh tokens, private keys, or secrets. Use credential IDs, key IDs, or fingerprints for correlation.

## 17. Tracking metrics

Metrics help evaluate credential lifecycle management effectiveness:

- Number of active credentials without an owner.
- Number of credentials with no valid usage within the review window.
- Percentage of credentials with explicit expiration or review schedules.
- Median time from offboarding event to completed revocation.
- Time from secret exposure detection to rejection at issuer and resource servers.
- Percentage of consumers migrated to new credentials before old ones are revoked in planned changes.
- Number of unhandled derived sessions/tokens post-revocation.
- Number of requests continuing to use old credentials post-revocation.
- Number of overdue exceptions.
- Percentage of changes with complete verification evidence and audit trails.
- Percentage of services using dedicated per-workload credentials instead of shared keys.

Do not measure only the count of deleted credentials. Revocation can still be ineffective if secrets remain active at another issuer, derived tokens stay valid, or consumers continue using old copies.

## 18. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Deleting secret from vault without revoking at issuer | Credential still accepted by target systems | Revoke/disable at the authentication source |
| Disabling user while leaving sessions active | Old sessions keep working | Revoke sessions and derived tokens |
| Changing password without closing connections | Connection pools keep using authenticated sessions | Revoke roles/sessions and check pools |
| Rotating without revoking old key | Both credentials stay active indefinitely | Set overlap window and verify revocation |
| Missing consumers | Dependent jobs or services break | Use inventory, logs, and owner confirmation |
| Revoking certificate when verifier skips status checks | Old certificate still accepted | Check CRL/OCSP, trust stores, and caches |
| Logging secret value in tickets | Creates extra exposed credential copies | Use ID/fingerprint and redact data |
| Revoking root token while forgetting refresh tokens | New tokens keep getting issued | Revoke grant or token family |
| Reusing exposed credential for rollback | Restores attacker access path | Issue new credential and recover safely |
| Failing to verify propagation | Some replicas still accept old credentials | Check every verifier, region, and cache |
| Failing to update inventory | Orphaned credentials reappear | Update lifecycle and owner post-change |

## 19. Execution checklist

### Before revocation

- [ ] Identify change event and revocation rationale.
- [ ] Identify credential ID, principal, issuer, scope, and environment.
- [ ] List all consumers, sessions, derived tokens, caches, and replicas.
- [ ] Identify owner and approver.
- [ ] Assess urgency and continuity impact.
- [ ] Prepare replacement credential if the system must stay operational.
- [ ] Determine revocation mechanism and propagation delay.

### During revocation

- [ ] Update consumers to the new credential per plan.
- [ ] Verify consumers operate with the new credential.
- [ ] Revoke/disable the old credential at the issuer.
- [ ] Revoke related sessions, refresh tokens, or certificates.
- [ ] Remove old credential copies from configs and secret stores per procedure.
- [ ] Do not log secret values in logs or tickets.

### After revocation

- [ ] Test that the old credential is rejected.
- [ ] Verify the new credential holds only required scope.
- [ ] Check caches, replicas, workloads, and open connections.
- [ ] Review audit logs after the revocation timestamp.
- [ ] Update inventory and lifecycle status.
- [ ] Record evidence, exceptions, and residual risk.
- [ ] Close change/incident when completion criteria are met.

## 20. Practical exercises

**Exercise 1: Build a credential inventory**

Select a service in a test environment. List credential ID, issuer, principal, scope, consumers, owner, expiration, and revocation method. Do not include secret values in the document.

**Exercise 2: Plan API key rotation and revocation**

Simulate an API key used by three replicas. Design steps to issue a new key, update each replica, verify operation, revoke the old key, and test that requests with the old key are rejected.

**Exercise 3: Token and session revocation**

Describe an OAuth flow involving access tokens, refresh tokens, and session cookies. Identify which components must be revoked, limitations of self-contained JWTs, and how to verify resource servers stop accepting old tokens.

**Exercise 4: Handle an exposed secret**

Simulate a test secret committed into a repository. Write the sequence for containment, revocation, log inspection, rotating related secrets, removing the secret from builds, and verifying no consumers use the old credential.

**Exercise 5: Close a change with evidence**

Create a verification checklist for a certificate or database credential. Record issuer response, old/new auth test results, propagation time, audit logs, and inventory status.

**Completion criteria**

Learners complete the lesson when they can identify all credentials and dependencies, select the right revocation mechanism, maintain operations with replacement credentials where appropriate, handle derived tokens/sessions, prove old credentials are rejected, and preserve an audit trail.

## Glossary

- **Credential:** Artifact or information used to authenticate a principal.
- **Issuer:** System that issues and manages credentials.
- **Principal:** Identity requesting access.
- **Revocation:** Action making a credential no longer accepted.
- **Rotation:** Replacing a current credential with a new one and removing the old one.
- **Access token:** Token used to access a resource server.
- **Refresh token:** Token used to request new access tokens.
- **Session revocation:** Canceling an authenticated session so the old session is no longer accepted.
- **CRL:** Certificate Revocation List, a list of revoked certificates.
- **OCSP:** Online Certificate Status Protocol, a mechanism to query certificate status.
- **Propagation delay:** Time required for a status change to reach verifying components.
- **Break-glass access:** Controlled, monitored, and logged emergency access.

Credential revocation is complete only when the issuing system has invalidated the artifact, derived sessions or tokens are handled per policy, consumers no longer use the old copy, and testing confirms requests with the old credential are rejected. Embedding these steps into the change lifecycle helps organizations eliminate unneeded access and preserve traceability during incidents.
