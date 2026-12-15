# Service credential rotation — Securely managing replacement of workload authentication secrets

> **Chapter:** Service authentication  
> **Topic:** Service credential rotation  
> **Scope:** Security Authentication Fundamentals — managing service/workload credential lifecycles, reducing the window during which leaked credentials can be abused, performing zero-downtime rotations, revoking old credentials, and auditing the entire process.

## Learning objectives

After this lesson, you can:

1. Distinguish service credentials from user credentials and identify the types of secrets/certificates/keys used by workloads.
2. Build an inventory with owner, purpose, scope, expiry, and dependencies for service credentials.
3. Design rotation policies based on sensitivity, exposure likelihood, revocability, and system constraints.
4. Execute rotation following the model of create new, deploy, verify, cut over, and revoke old credentials.
5. Use secret managers, KMS/HSM, workload identity, and short-lived credentials to reduce static secret management.
6. Implement dual-key/overlap windows safely and avoid keeping old credentials active indefinitely.
7. Handle rotations for API keys, client secrets, database passwords, certificates, signing keys, and machine identities.
8. Design rollbacks, emergency rotations, and incident response when credential compromise is suspected.
9. Monitor audits, detect anomalous credentials, and test rotation workflows.

## 1. What is a service credential?

A **service credential** is authentication proof used by a service, process, job, agent, or workload to prove its identity to another system. It enables machine-to-machine authentication without requiring human interaction on every request.

Examples:

- Service A uses a client secret to fetch an access token from an identity provider;
- A backend uses a database password to connect to PostgreSQL;
- A workload uses a private key and certificate for mTLS authentication;
- A CI runner uses a short-lived token to download artifacts;
- An agent uses an API key to call an external service;
- A service signs JWTs with a private key to prove issuer identity;
- A cluster workload receives credentials via a service account or workload identity.

Service credentials differ from user passwords in subject, usage pattern, and lifecycle. A single workload credential may be used automatically by hundreds of instances and reside in secret stores, pipelines, containers, config files, or environment variables. If that credential leaks, an attacker can impersonate the workload without compromising a human account.

### Common credential types

| Type | Examples | Risk upon exposure |
| --- | --- | --- |
| Shared secret | API key, client secret, database password | Anyone holding the secret can impersonate the client within granted scopes |
| Private key | RSA/ECDSA signing key, mTLS key | Forge signatures or certificate identities |
| Certificate | Client certificate, service certificate | Can authenticate workload while corresponding private key remains controlled |
| Access token | OAuth bearer token | Access resources within granted scope/audience and lifetime |
| Refresh token | Token exchanged for access tokens | Can prolong access unless properly revoked/rotated |
| Workload identity assertion | SPIFFE SVID or cloud identity token | Can be exchanged for privileges or tokens on trusted systems |
| SSH credential | SSH key/certificate | Access hosts, repositories, or automation accounts |

Public certificates are not secrets. The accompanying private key is the sensitive material. Likewise, key IDs, certificate serials, or credential references may be needed for audits, but must not be confused with secret values.

## 2. What is credential rotation and why is it needed?

**Credential rotation** is the process of replacing an active credential with a new one, deploying the new credential to legitimate consumers, verifying functionality, and revoking the old credential.

Rotation shrinks the window during which an attacker can exploit a copied credential. It also helps:

- Limit impact of secrets leaked in logs, images, backups, or repositories;
- Replace keys on cryptographic policy schedules;
- Eliminate credentials of retired services or changed owners;
- Handle personnel or vendor transitions with secret access;
- Migrate from static shared secrets to short-lived identities/tokens;
- Satisfy compliance requirements and demonstrate lifecycle controls;
- Reduce risks from untracked or ownerless credentials.

Rotation does not by itself remediate an already-compromised system. If an attacker already stole a private key, knows a password, or has read access to the secret manager, creating a new credential while leaving the attacker's access intact does not fix the root cause. Investigate the leak source, revoke related permissions, and check for persistence.

### How rotation differs from related operations

| Operation | Purpose |
| --- | --- |
| Rotation | Planned replacement of a current credential with a new credential |
| Renewal | Extending a certificate or credential per policy; may keep the same key or generate a new key |
| Revocation | Making a credential no longer accepted |
| Reissue | Issuing a replacement credential after loss/leak/damage |
| Re-enrollment | Re-registering a workload/credential into the trust system |
| Decommission | Retiring a service and revoking all associated credentials |

Certificate renewal does not necessarily imply private key rotation. If the key may have been exposed, generate a new key pair and revoke/reject the old key per procedure.

## 3. Threat model for service credentials

Service credentials can leak or be abused in many places:

- Source code, Git history, pull requests, issues, or packages;
- CI/CD variables, build logs, artifacts, and runners;
- Container images, layers, manifests, and Helm values;
- Config files, environment variables, and crash dumps;
- Secret managers, backups, snapshots, and exports;
- Compromised developer laptops or hosts;
- Logs, traces, APM, metric labels, and support bundles;
- Third-party vendors or SaaS integrations;
- Credentials copied between staging and production;
- Overly broad workload identity trust policies.

### Attacker objectives

1. Impersonate services to call APIs or obtain tokens;
2. Read data from databases, object storage, or message brokers;
3. Sign forged tokens/JWTs or artifacts;
4. Use certificates to establish mTLS with internal services;
5. Establish persistence via secondary credentials or extra keys;
6. Pivot from one workload to another;
7. Disable rotation, expose new secrets, or keep old credentials valid.

### Threat model questions

- Which principals can read the credential?
- What scopes, audiences, and network boundaries does it hold?
- Can an attacker use it from another environment?
- Can the credential be copied or exported?
- Can last-used timestamps and the service owner be determined?
- Can it be revoked immediately, or must it wait for expiry?
- Could rotation cause service downtime or trigger a rollback?

## 4. Inventory: knowing which credentials exist

You cannot rotate safely if you do not know which credentials are used where. The first step is building a queryable, maintainable inventory.

### Recommended fields

| Field | Content |
| --- | --- |
| `credential_id` | Reference ID, never the secret value |
| `credential_type` | API key, client secret, private key, certificate, token |
| `subject`/`workload` | Owning service or workload |
| `owner` | Accountable operations team |
| `consumer` | Services/clients using it |
| `purpose` | API, database, signing, mTLS, artifact access |
| `environment` | dev, test, staging, production |
| `scope`/`audience` | Permitted privileges and resources |
| `issued_at` / `expires_at` | Issuance and expiration timestamps |
| `last_used_at` | Most recent usage timestamp if supported |
| `storage_location` | Secret manager/KMS/HSM or issuing system |
| `rotation_policy` | Cadence, triggers, and approvals |
| `revocation_method` | How invalidation is performed |
| `status` | active, staged, retiring, revoked, expired |

Never put plaintext secrets in an inventory. Store only references to the secret manager or certificate registry.

### Discovering unmanaged credentials

Use secret scanning across repositories, CI, images, and artifacts; pull inventories from cloud IAM, certificate authorities, API gateways, and secret managers; cross-reference with service registries and network telemetry. Discovering a secret in code should trigger an incident/remediation to revoke it—never just delete the string in a new commit, as Git history or forks may still retain the old copy.

### Clear ownership

Every credential needs a team or accountable service role as owner, not solely an individual's name. When teams rename, vendor contracts end, or workloads decommission, update the inventory and evaluate credentials for revocation.

## 5. Classification and setting rotation policies

Not every credential needs the same schedule. Policies depend on sensitivity, lifetime, revocability, and usage patterns.

### Evaluation dimensions

- **Privilege:** does the credential have admin rights, write/delete access, or token-signing power?
- **Reachability:** is it usable from the Internet or only controlled workloads/networks?
- **Lifetime:** how long does the credential live, and can it be renewed?
- **Exposure:** does it pass through files, env vars, logs, CI, or developer workstations?
- **Revocability:** can it be revoked immediately and propagated to all verifiers?
- **Blast radius:** how many services/resources share the credential?
- **Dependency:** how many consumers are impacted during rotation?
- **Key strength/algorithm:** are the algorithm and key length still compliant?

### Illustrative policies

| Credential | Policy direction |
| --- | --- |
| Short-lived workload token | Auto-reissued on short TTL; manual rotation unnecessary |
| Vendor API key | Stored in secret manager, narrow scope, rotated by risk/vendor support |
| Database password | Rotation with overlap or role switch; track pools and connection lifecycles |
| OAuth client secret | Can keep two secrets active concurrently during overlap if supported by IdP |
| mTLS client certificate | Issue new cert, roll out trust/identity mapping, then revoke old cert |
| JWT signing key | Publish new public key first, sign with new key, keep old key to verify unexpired tokens, then retire |
| SSH key/certificate | Replace by owner, host scope, CA, and lifetime |

Specific cadences must be grounded in your threat model, organizational standards, issuer capabilities, and risk level. No single day count fits all credentials.

## 6. Reducing static secrets with workload identity

Sometimes the best rotation is reducing the number of static secrets to manage.

### Static credentials

A service stores a long-lived API key or client secret and sends it whenever authenticating. This is simple but creates high-value secrets that must be distributed and rotated manually or via automation.

### Workload identity

Workloads are identified from their execution environment and trust policy, then issued short-lived tokens/certificates. Examples:

- Cloud workload identity;
- Kubernetes service account federation;
- SPIFFE/SPIRE SVIDs;
- Short-lived mTLS certificates;
- OAuth client authentication via `private_key_jwt` or mTLS.

### Benefits

- Eliminates storing long-lived shared secrets in images or configs;
- Short-lived credentials limit abuse windows;
- Identities bind to namespace, service account, and workload attributes;
- Issuers can renew credentials automatically;
- Policies can constrain audience, scope, and trust domains.

### Limitations

Workload identity is not automatically safe if trust policies are overly broad, nodes/clusters are compromised, metadata endpoints are abused, or workloads can obtain another workload's identity. Verify issuer, subject, audience, attestation context, and workload permissions.

## 7. Credential storage and distribution

Secrets must be stored and distributed via management systems commensurate with their sensitivity.

### Secret managers

Secret managers offer encrypted storage, access policies, auditing, versioning, and usually APIs for runtime secret retrieval.

Principles:

- Never hard-code secrets in source or images;
- Grant access per workload identity, never via a shared master credential;
- Isolate secrets by environment and service;
- Separate read, write, rotate, and administer permissions;
- Audit every read, version change, and export;
- Maintain backups/recovery, protecting backups like the secret store itself;
- Avoid printing secrets to stdout, logs, or crash reports.

### KMS and HSM

KMS/HSMs can hold private keys or key encryption keys and expose signing/decryption operations without exporting the private key to the application. This reduces key-copying risks, though services still need proper authorization to invoke cryptographic operations.

### Are environment variables safe?

Environment variables are convenient for deployment, yet can leak via process inspection, diagnostic dumps, crash reports, debug endpoints, or accidental logging. If used, restrict process access, avoid dumping env vars, avoid passing secrets on command lines, and prefer runtime secret injection or platform-appropriate identity-based retrieval.

### Secret versions

Secret managers should support multiple versions and active/staged/retired states. Consumers must identify which version they use without logging the value. Version updates require propagation and verification that consumers have transitioned.

## 8. Standard rotation workflow

A safe rotation workflow typically follows these stages:

1. **Discover:** identify credential, owner, consumers, scopes, and dependencies;
2. **Prepare:** generate the new credential, store it in the secret manager, and set policies;
3. **Stage:** configure consumers/verifiers to accept the new credential without dropping the old one yet;
4. **Deploy:** roll out the updated config/secret version to each workload;
5. **Verify:** confirm workloads authenticate successfully with the new credential;
6. **Cut over:** switch all traffic or signing operations to the new credential;
7. **Observe:** monitor authentication errors, old credential usage, and straggling consumers;
8. **Revoke:** disable the old credential after confirming zero legitimate consumers remain;
9. **Audit:** record outcomes, timestamps, actors, policies, and exceptions;
10. **Clean up:** purge old secrets from storage/replicas per retention and incident policies.

### Key principles

- Create the new credential before revoking the old one when safe overlap is supported;
- Never treat rollout as done merely because the secret manager holds a new version;
- Verify every consumer has actually switched;
- Enforce a firm deadline on the overlap window;
- Revoke the old credential once consumers finish migrating;
- If the old credential is compromised, shorten or skip overlap per incident plan;
- Never log secret values to prove rotation succeeded.

### Lifecycle diagram

`````````mermaid
flowchart TD
    A["Inventory and identify owner/consumers"] --> B["Generate new credential"]
    B --> C["Store in secret manager/KMS"]
    C --> D["Allow consumers to accept new credential"]
    D --> E["Roll out across workloads"]
    E --> F["Verify authentication with new credential"]
    F --> G{"All consumers switched?"}
    G -- "No" --> H["Investigate failing or lagging consumers"]
    H --> E
    G -- "Yes" --> I["Complete cutover"]
    I --> J["Revoke old credential"]
    J --> K["Audit and purge old copies"]
`````````

## 9. Dual-key and overlap windows

Many systems need a window where both old and new credentials remain valid for zero-downtime rollouts. This is called an **overlap window** or dual-key rotation.

### How it works

- The issuer/provider creates a new key or secret;
- Verifiers/consumers are configured to accept both old and new versions;
- Workloads switch to using the new version;
- Telemetry confirms zero legitimate requests still use the old version;
- Operators revoke the old version;
- The system re-verifies that only the new credential is accepted.

### Risks of prolonged overlap

- Gives attackers extra time to exploit the old credential;
- Teams forget to revoke the old key;
- Uninventoried consumers continue relying on the old credential;
- Two active keys with equal permissions keep the blast radius unreduced;
- Rollback becomes an excuse to preserve old keys indefinitely.

### Setting bounds

An overlap window needs:

- Start time and expiry;
- Owner/approver;
- List of consumers;
- Cutover criteria;
- Usage threshold for the old credential;
- Plan for consumers failing to migrate;
- Trigger for early revocation upon compromise.

Never size overlap windows solely for convenience. They must be long enough for rollout and observation, yet shorter than the window an attacker could exploit the old credential.

### Not every credential supports dual-key

Some providers allow only one active API key or database password at a time. In such cases, create a second principal/role, deploy consumers in parallel and shift traffic, or use a proxy/credential broker to manage cutover. Never assume a provider supports two secrets just because your secret manager stores multiple versions.

## 10. Rotating API keys and vendor secrets

API keys are usually provider-issued shared secrets. Coordination is needed on both sides: issuer and consumer.

### Workflow

1. Identify key ID, account/service, scope, and consumers;
2. Verify whether the provider supports two active keys simultaneously;
3. Generate a new key in the correct account/project;
4. Save the new key in the secret manager as a distinct version;
5. Roll out consumers in batches;
6. Verify new requests authenticate with the new key;
7. Observe old-key usage via provider audits/metrics;
8. Revoke the old key;
9. Confirm requests with the old key are rejected;
10. Delete unnecessary copies and update inventory.

### Scope and blast radius

Avoid sharing one API key across multiple apps, environments, or services if the provider supports dedicated keys. Each key should carry minimal scope, quotas, restricted audience/resources, and a clear owner.

Production keys must never be copied to staging or developer laptops without explicit approved justification. Environment-specific keys contain impact if one environment is compromised.

### When the provider lacks overlap support

Create a second integration/account, migrate consumers to the new credential, and delete the old integration. If parallel creation is impossible, schedule a maintenance window or credential proxy for controlled cutover. Document accepted downtime/risk and prepare a rollback plan.

## 11. Rotating database passwords

Database credentials are often used by connection pools, workers, migration jobs, reporting services, and multiple deployments. Rotation must account for open connections and active transactions.

### Two-principal model

One pattern creates a new database principal with equivalent minimal privileges:

1. Create a new role/login;
2. Assign exact required grants and ownership;
3. Update the secret manager;
4. Roll out apps to open new connections with the new credential;
5. Verify connection pools have switched;
6. Drain old connections on schedule;
7. Revoke the old login;
8. Verify background jobs, migrations, and ops tools no longer use the old role.

### Connection pool considerations

Changing a password in the secret manager does not change passwords on already-authenticated connections. Open connections can continue operating until closed or terminated by the server. Therefore:

- Reload secrets without logging values;
- Spin up a new pool with the new credential;
- Route new requests to the new pool;
- Drain the old pool and wait for active transactions to finish;
- Close old connections;
- Revoke the old principal/password;
- Check all instances and jobs.

### Single-principal setups

If creating a second role is impossible, the database may allow only one active password. Rotation then requires a coordinated cutover: update the database password while rapidly rolling out consumer configs under tight control. This model risks downtime, so evaluate separate roles or identity-based database authentication.

### Never use superusers for applications

Application credentials should hold only the necessary privileges. Rotation must not preserve overly broad rights simply to avoid updating grants. Separate migration roles, runtime roles, and admin roles.

## 12. Rotating OAuth client secrets and machine-to-machine tokens

OAuth client secrets commonly authenticate confidential clients at token endpoints. Secret rotation must coordinate with the identity provider and consumers.

### When the provider supports multiple secrets

- Create a new client secret and save a secret version;
- Configure the client to use the new secret;
- Verify the client obtains tokens successfully;
- Monitor token issuance and client authentication failures;
- Revoke the old secret after the overlap window;
- Verify the old secret is rejected.

### When the provider supports only one secret

Create a new client registration, assign equivalent scoped permissions, roll out the client to the new registration, and disable the old registration. Validate redirect URIs, grants, audiences, scopes, consent, and monitoring before switching.

### Prefer methods without shared secrets

Where feasible, consider:

- `private_key_jwt` with signing keys managed in KMS/HSM;
- mTLS client authentication;
- Workload identity federation;
- Short-lived access tokens with minimal audience/scope.

Switching methods is itself a trust-configuration change; plan verifier and client rollouts, test rollbacks, and audit.

### Tokens do not rotate automatically with client secrets

Replacing a client secret does not necessarily revoke previously issued access tokens. Understand token lifetimes, refresh tokens, revocation endpoints, and IdP policies. If client compromise is suspected, evaluate active tokens/grants/sessions and revoke them as supported by the system.

## 13. Rotating certificates and mTLS identities

Certificate rotation touches CAs, trust stores, identity mappings, and private keys. Distinguish certificate renewal from key rotation.

### Certificate rotation workflow

1. Generate a new key pair in KMS/HSM or secure key storage;
2. Create a CSR with proper subject/SAN and identity;
3. Have the CA verify the request and issue the new certificate;
4. Update trust/identity mappings if needed;
5. Deploy the new certificate and private key to workloads;
6. Verify mTLS handshakes, SAN, EKU, issuer, chain, and policy;
7. Monitor traffic using the new certificate;
8. Revoke the old certificate or let it expire per policy;
9. Update the certificate inventory and audit logs.

### Trust bundle overlap

When replacing a CA or intermediate CA, verifiers may need to trust both old and new chains during migration. Publish the new trust anchor before workloads begin presenting new certificates. Once all clients/servers have migrated, remove the old CA from the trust bundle.

### Revocation

CRL and OCSP can introduce latency or availability dependencies. For internal workloads, architectures may use denylists/identity registries or short-lived certificates to shrink the compromise window. Always test actual verifier behavior when a certificate is revoked.

### Do not copy private keys casually

Prefer generating keys in place or inside KMS/HSM and allowing only authorized signing/handshake operations. If a private key must be exported for distribution, protect files, transit channels, backups, and read permissions; delete old copies per procedure after rotation.

## 14. Rotating JWT signing keys

Signing keys for JWTs or internal tokens typically serve many verifiers. Rotating out of order causes verifiers to reject valid new tokens or keep trusting tokens signed by a compromised key.

### Normal workflow

1. Generate a new key pair and new key ID;
2. Publish the new public key in JWKS or trust configuration;
3. Wait for verifiers to refresh/update their key sets;
4. Switch the issuer to sign with the new private key;
5. Monitor token verification and key selection;
6. Retain the old public key for at least the remaining lifetime of active tokens plus cache/clock skew per policy;
7. Once old tokens expire, retire the old public key;
8. Disable/delete the old private key per retention and recovery policy.

### When the old key is compromised

You cannot simply retain the old public key until token expiry if an attacker is minting forged tokens with that private key. Respond urgently:

- Stop signing with the old key;
- Publish key revocation status or strip it from trust sets per verifier capabilities;
- Revoke potentially affected tokens/sessions;
- Force JWKS/trust cache refreshes;
- Audit anomalous token issuances;
- Rotate to a fresh key in KMS/HSM;
- Track which verifiers have not updated yet.

Emergency rotation may disrupt authentication; prioritize asset protection and incident communication per organizational playbooks.

## 15. Automating rotation

Automation keeps rotations consistent, cuts manual toil, and prevents forgotten old credentials. However, automation requires a state machine, least privilege, error handling, and auditing.

### Components of a rotation controller

- **Scheduler/trigger:** schedules, expiry thresholds, policy events, or incidents;
- **Credential issuer:** generates new API keys, passwords, certificates, or tokens;
- **Secret manager:** stores new versions and enforces read permissions;
- **Deployment controller:** updates consumers/workloads;
- **Health verifier:** validates authentication and business health;
- **Revocation controller:** revokes old credentials;
- **Audit pipeline:** records actors, policies, version references, and results.

### Suggested state machine

`````````mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> ROTATION_REQUESTED: Schedule or trigger
    ROTATION_REQUESTED --> NEW_CREATED: Issuer creates new
    NEW_CREATED --> STAGED: Save version and policy
    STAGED --> ROLLING_OUT: Start rollout
    ROLLING_OUT --> VERIFYING: Consumers updated
    VERIFYING --> CUTOVER: Health checks pass
    VERIFYING --> ROLLBACK: Checks fail
    CUTOVER --> RETIRING_OLD: All consumers switched
    RETIRING_OLD --> REVOKED: Revoke old credential
    REVOKED --> ACTIVE: Rotation complete
    ROLLBACK --> ACTIVE: Restore safe configuration
    ROTATION_REQUESTED --> FAILED: Issuer error
    NEW_CREATED --> FAILED: Secret storage failed
    FAILED --> ACTIVE: Retry or manual intervention
`````````

Transitions must be strictly valid with explicit actors. Never let a scheduler mark `REVOKED` until confirming all consumers have switched.

### Idempotent automation

Rotation jobs may retry after timeouts or worker restarts. Each rotation needs an operation ID and durable state:

- Repeated operation IDs must not mint endless new credentials;
- If the issuer created a credential but the response dropped, the controller must reconcile by request reference;
- Never print secrets into job logs;
- Retries must not revoke active working credentials;
- Revocation runs only after cutover conditions are proven;
- Use locks/leases so two controllers never rotate the same credential concurrently.

### Permissions

A rotation controller should create/read/update/revoke only credentials within its assigned scope. Separate secret-reading rights from revocation rights if architecture permits. Administrative rights on a secret manager should never be granted to workloads just because they consume one secret.

## 16. Rollout, health checks, and rollback

Rotation can sever connectivity if new credentials have wrong scopes, wrong audiences, aren't published yet, or consumers fail to reload.

### Phased rollout

1. Canary one instance or non-critical consumer;
2. Verify authentication with the new credential;
3. Check business operations, latency, and error rates;
4. Expand in batches;
5. Monitor all consumers;
6. Complete cutover;
7. Revoke old credential.

### Health checks

Do not just verify the secret manager holds a new version. Confirm:

- Consumers retrieve the new secret via valid workload identity;
- The issuer/provider accepts the new credential;
- Scope/audience/roles are accurate and not overly broad;
- Database connection pools or TLS handshakes succeed;
- Issued tokens carry the expected issuer/audience;
- No spike in authentication failures;
- Zero legitimate requests still use the old credential;
- Background jobs, batches, and failover replicas have migrated.

### Rollback

Plan rollback before starting:

- Can you revert to the old credential within the overlap window?
- Who approves rollback?
- Is the old credential still safe or was it compromised?
- Can configuration roll back without putting old secrets into logs/artifacts?
- If the old credential was already revoked, must a fresh replacement credential be minted instead?

If rotation responds to a compromised credential, never roll back to the leaked secret. Roll back only deployment/configuration changes while keeping the compromised credential revoked.

## 17. Emergency rotation upon credential compromise

Emergency rotation differs from scheduled rotation. The goal is cutting attacker access as fast as possible while scoping blast radius.

### Triggers

- Secret appears in a public repository or uncontrolled log;
- Alert from secret scanning or provider;
- Private key lost or suspected exported;
- Credential used from unusual sources/devices;
- Staff/vendors with secret access depart the organization;
- Secret manager or CI runner compromised;
- Evidence of attacker using credentials to access resources.

### Response workflow

1. Identify credential reference, owner, scope, consumers, and exposure time;
2. Open an incident and assign an incident commander/owner;
3. Assess whether the attacker is actively using the credential or established persistence;
4. Generate a replacement credential in a controlled environment;
5. Update prioritized consumers by impact severity;
6. Revoke the old credential immediately where needed—skipping standard overlap for high-risk leaks;
7. Revoke tokens/sessions/grants minted with the compromised credential where possible;
8. Inspect audits across secret manager, IdP, API gateway, database, and workloads;
9. Hunt for secondary credentials, new accounts/service principals, or escalated permissions;
10. Verify services operate cleanly with the new credential;
11. Notify stakeholders and preserve evidence;
12. Perform root cause analysis and add controls to prevent recurrence.

### Minimizing downtime during immediate revocation

Use pre-staged, separately protected standby credentials, failover principals, workload identity, or a service broker. Never leave a shared standby credential unmonitored forever; it also requires an owner, scope, expiry, audit, and rotation policy.

## 18. Revocation and verifying old credentials no longer work

Rotation is complete only when the old credential is rejected by every relevant verifier.

### What to verify

- Provider/API gateway rejects old API keys;
- Database rejects old principals/passwords;
- Token endpoint rejects old client secrets;
- mTLS verifiers no longer trust old certificates/keys per policy;
- JWT verifiers retired old public keys on schedule or blocked compromised keys;
- SSH CAs/hosts reject old keys/certificates;
- Workload identity trust policies reject tokens for decommissioned subjects;
- Refresh tokens/sessions are revoked or expired as required.

### Revocation propagation

In distributed systems, revocation takes time due to caches, replicas, gateways, or offline verifiers. Inventories should track:

- Revocation timestamp at the issuer;
- Timestamp each verifier received the update;
- Cache TTLs and refresh behavior;
- Last-seen usage of the old credential;
- Negative test results confirming old credential rejection.

Never treat a `revoked` flag in a secret manager as proof that all resource servers reject the credential. Measure propagation latency and verify at enforcement points.

## 19. Auditing, monitoring, and detection

Rotations require audit trails answering who requested, who approved, which credential changed, which consumers migrated, and when the old credential was revoked.

### Suggested events

| Event | Suggested fields |
| --- | --- |
| `service.credential.inventory.updated` | Credential reference, owner, consumers, source |
| `service.credential.rotation.requested` | Operation ID, trigger, policy version, actor |
| `service.credential.created` | New reference, type, issuer, expiry |
| `service.credential.staged` | Secret version/reference, target consumers |
| `service.credential.rollout.started/completed` | Workload batch, deployment version, result |
| `service.credential.validation.failed` | Consumer, reason code, provider |
| `service.credential.cutover.completed` | New credential reference, consumer coverage |
| `service.credential.revoked` | Old reference, actor, issuer confirmation |
| `service.credential.rollback` | Operation ID, reason, approver |
| `service.credential.emergency_rotation` | Incident ID, scope, timeline |
| `service.credential.read` | Workload principal, secret reference, result |

Never write secret values, private keys, full tokens, or passwords into events. Use credential references, key IDs, certificate serials, version IDs, and reason codes.

### Operational metrics

- Credentials with explicit owners and expiries;
- Overdue credentials or those lacking rotation policies;
- Rotation successes/failures by credential type;
- Rotation duration and migrated consumer count;
- Actual overlap window vs. policy;
- Residual old-credential usage post-cutover;
- Revocation propagation latency;
- Unusual secret reads or reads by unexpected principals;
- Emergency rotation counts and root causes;
- Authentication failures following each rollout;
- Unused yet still-active credentials;
- Rotation job retries, lock contention, and orphaned credentials.

### Detection

Alert when:

- A credential is read by a workload outside inventory;
- Secrets are exported or accessed from unexpected environments;
- Old credentials continue being used post-cutover;
- A principal mints an anomalous number of credentials;
- Rotation is disabled or overlap windows are repeatedly extended;
- Private key operations spike unexpectedly;
- Certificates near expiry without owner response;
- Services keep using credentials of decommissioned workloads.

## 20. Design scenario: rotating payment service credentials

A payment service uses a static database password and OAuth client secret. Multiple replicas run across two clusters; connection pools hold long-lived connections. Secrets live in a secret manager, yet deployments read secrets only at startup.

### Flaws in the initial design

1. Operators overwrite the existing secret before rolling out replicas;
2. Old replicas retain active connection pools and the old client secret;
3. The provider allows only one client secret, so old replicas start throwing token errors;
4. Batch jobs in the secondary cluster were never inventoried;
5. No metric tracks last-used timestamps for the old secret;
6. Operators roll back the deployment, but the old secret is already revoked;
7. Debug logs print token endpoint responses containing sensitive details.

### Redesign

1. Inventory every replica, batch job, cluster, and consumer; assign owners to each credential.
2. Check whether the provider supports two client secrets or requires a new client registration.
3. Generate a new client secret and save as a separate version; never log values.
4. Roll out new clients in batches and verify token issuance/audience/scope.
5. For the database, create a new role with least-privilege grants, update the secret, and open a new connection pool.
6. Drain old pools once in-flight transactions complete.
7. Verify secondary clusters and batch jobs have migrated.
8. Monitor old secret/role usage and authentication errors.
9. Revoke old credentials once cutover conditions are met.
10. Send test requests with old credentials to verify provider/database rejection.
11. Log audits, update inventory, and delete old secret copies per policy.

### Expected outcomes

- Zero missed replicas or batch jobs;
- Consumers transition to new credentials before old ones are revoked;
- Old connection pools drain cleanly;
- Old credentials are genuinely rejected;
- Zero plaintext secrets in logs;
- Rotation is verifiable via events, references, and health checks.

## 21. Acceptance test suite

| Case | Test approach | Expected outcome |
| --- | --- | --- |
| Complete inventory | Reconcile credentials against workloads/providers | Owner, consumers, purpose, scope, and expiry present |
| Ownerless credential | Create an entry without an owner | Flagged and requires remediation |
| Secret scanning | Inject a test secret into a sample repo | Detected; revocation workflow triggered |
| Secret manager access | Workload A requests workload B's secret | Denied |
| Environment separation | Staging attempts to read production secret | Denied |
| Rotation creation | Trigger rotation operation | New credential created with right issuer/type |
| Dual-key overlap | Consumers use new credential during overlap | Both accepted per policy |
| Consumer rollout | Roll out one batch | Health checks confirm new credential |
| Lagging consumer | Keep one batch on old key | Cutover is not marked complete |
| Overlap expiry | Exceed overlap deadline | Escalates/alerts; never extends indefinitely |
| Old credential revocation | Revoke after cutover | Provider/verifier rejects old key |
| Old credential reuse | Send request with old key post-revoke | Authentication fails |
| API key scope | Call out-of-scope resource with new key | Denied |
| Database pool | Switch to new role | New pool works, old pool drains |
| Background job | Run job in secondary cluster post-rotation | Uses new credential |
| OAuth client | Fetch token with new secret | Token has expected audience/scope |
| Old OAuth secret | Fetch token with revoked secret | Token endpoint rejects |
| Certificate rotation | mTLS with new certificate | Handshake and identity mapping succeed |
| Old certificate | Present old certificate post-revoke/retire | Verifier rejects per policy |
| JWT signing rotation | Issuer signs with new key | Verifiers fetch new public key |
| JWT old key | Unexpired old-key token during planned rotation | Verifies per overlap policy; compromised key blocked urgently |
| KMS/HSM non-exportability | Attempt to export private key | Denied per key policy |
| Automation retry | Retry with same operation ID | Does not mint duplicate credentials |
| Concurrent rotation | Two controllers rotate same credential | Only one operation holds the lease/lock |
| Issuer timeout | Credential created but response dropped | Controller reconciles state without infinite creation |
| Rollout failure | Health checks fail | Halts rollout and executes safe rollback |
| Emergency rotation | Flag credential compromised | Revoked per incident policy without waiting for normal overlap |
| Revocation propagation | Check across multiple verifiers/nodes | Tracked by metrics and meets SLA/policy |
| Audit redaction | Inspect logs, traces, events | No secret values/private keys/raw tokens |
| Decommission | Remove workload from registry | Related credentials revoked and inventory closed |

Testing must span issuers, secret managers, deployment controllers, all consumers, verifiers, and enforcement points. Unit tests on a rotation function do not prove production consumers migrated or old credentials were revoked.

## 22. Service credential rotation implementation checklist

- **Inventory:** Do we have a list of credentials, owners, consumers, purposes, scopes, environments, and expiries?
- **Classification:** Are rotation policies grounded in privilege, exposure, lifetime, blast radius, and revocability?
- **Secret storage:** Are secrets in an appropriate secret manager/KMS/HSM, never hard-coded in source/images?
- **Workload identity:** Can static secrets be replaced by short-lived identities/tokens/certificates?
- **Least privilege:** Does each workload read only its own credentials with minimal scopes?
- **Preparation:** Are new credentials created and validated before cutover?
- **Overlap:** Do dual-key windows specify expiry, owner, consumer coverage, and revocation criteria?
- **Rollout:** Are all replicas, batch jobs, failovers, and relevant environments updated?
- **Health checks:** Are authentication, scope/audience, and business health verified?
- **Rollback:** Is there an appropriate plan that never rolls back to compromised credentials?
- **Revocation:** Are old credentials rejected at all verifiers, with propagation measured?
- **Database:** Are old connection pools drained and new roles granted least privilege?
- **Certificates:** Are key pairs, SANs, trust bundles, expiry, and revocation controlled?
- **Signing keys:** Are public keys published first, accounting for verifier caches and token lifetimes?
- **Automation:** Are state machine, idempotency, lock/lease, retries, and audits complete?
- **Emergency:** Is there an immediate rotation workflow for leaks and persistence hunting?
- **Monitoring:** Are alerts configured for anomalous secret reads, old-key usage, and rotation failures?
- **Audit/privacy:** Are plaintext secrets excluded, and do events capture reference, actor, policy, and timestamp?
- **Decommission:** Are credentials of retired workloads revoked?
- **Testing:** Have missed consumers, issuer timeouts, races, rollbacks, old credentials, and verifier caches been tested?

### Self-check questions

1. How do service credentials differ from user credentials in subject and lifecycle?
2. Why doesn't rotation resolve a compromise if an attacker still has read access to the secret manager?
3. Which inventory fields ensure no consumer is missed?
4. Overlap windows cut downtime, yet what additional risks do they introduce?
5. Why must database password rotation account for connection pools?
6. How does certificate renewal differ from private key rotation?
7. Why must JWT signing keys publish new public keys before the issuer starts signing with the new key?
8. When must emergency rotation skip normal overlap windows?
9. Why does a `revoked` state in a secret manager not prove every verifier rejects the credential?
10. What errors do idempotency and locks/leases prevent in rotation automation?

## Conclusion

**Service credential rotation is a controlled trust transition: mint a new credential, deploy it to every consumer, verify, cut over, and revoke the old credential.** Doing this safely requires accurate inventories, clear ownership, least-privilege scopes, secret managers/KMS/HSMs, and tailored policies for API keys, database passwords, client secrets, certificates, or signing keys. Overlap windows enable zero-downtime rollouts, yet require firm expiries and termination conditions. Automation needs state machines, idempotency, health checks, rollbacks, and auditing; emergency rotation must prioritize cutting attacker access and revoking associated tokens/sessions. Rotation is complete only when old credentials are rejected by all verifiers, all consumers have transitioned, and audit trails are verified.
