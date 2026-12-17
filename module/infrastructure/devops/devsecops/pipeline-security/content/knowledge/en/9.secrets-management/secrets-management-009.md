# Credential Rotation, Expiration, and Revocation

Credentials in CI/CD pipelines commonly grant access to repositories, registries, cloud platforms, signing services, databases, or deployment environments. An exposed token or key can continue to be used until it expires or is revoked. Consequently, secret management does not end at storing values in a secret manager: teams must know which credentials exist, who or which job uses them, when replacements are due, how to transition consumers to new values, and how to disable them rapidly during an incident.

Within **DEVSECOPS_PIPELINE_SECURITY**, rotation, expiration, and revocation are three related yet distinct operations. Rotation replaces an old credential with a new one on a planned basis; expiration limits how long a credential remains valid; revocation blocks a credential or permission early when it is no longer authorized or faces exposure risk. A sound process must verify that cutover completed, avoid release disruption, and ensure the old credential genuinely loses access.

## 1. Distinguishing Rotation, Expiration, and Revocation

| Operation | Purpose | When Performed? | Completion Evidence |
|---|---|---|---|
| Rotation | Replace current credential with a new value or key | On schedule, upon personnel/system changes, or per policy | Consumers use new credential; old credential is disabled |
| Expiration | Limit how long a credential is accepted | Per TTL, token/certificate expiry date, or policy | Expired credential is rejected; consumers renewed or switched to new credential |
| Revocation | Block a credential, token, certificate, or permission early | Upon suspected exposure, scope error, offboarding, or emergency change | Receiving services reject old credential and audit logs record decision |

These three operations do not substitute for one another. Deleting a secret from a CI secret store does not revoke copies already read by previous jobs. Waiting for a token to expire is not fast enough if the token has a long TTL or can be used across systems. Creating a new secret also does not finish rotation if consumers continue using the old value.

A credential is considered safely replaced when:

1. The new value is generated from a trusted source with properly scoped permissions.
2. Consumers are migrated to the new value and verified operational.
3. The old credential is disabled at the issuing or receiving system.
4. Copies, active sessions, and related permissions are reviewed.
5. Audit records show who or which workload performed it, when, and the outcome.

## 2. Building a Credential Inventory and Assigning Owners

Timely rotation is impossible if an organization does not know which credentials exist or which pipelines depend on them. Start with a centralized inventory carrying owners and consumer mappings.

Common credential types:

| Type | Pipeline Examples | Attributes to Track |
|---|---|---|
| Repository tokens | Tokens to read source, write releases, or manage webhooks | Owner, repository scope, permissions, creation date, expiry, and consumers |
| Registry credentials | Tokens to publish packages or container images | Registry/namespace, push/pull permissions, packages, and consuming jobs |
| Cloud credentials | Access keys, service principals, or workload roles | Account/project, role, resource scope, trust policy, and TTL |
| Application secrets | Database passwords, API keys, client secrets | Target service, environment, consumers, lifetime, and replacement method |
| Certificates | TLS client certificates, signing or auth certificates | Subject, issuer, serial, expiry date, private key owner, and trust chain |
| Signing keys | Keys signing packages, images, or artifacts | Key ID, algorithm, signing service, usage policy, and corresponding verification keys |
| Webhook secrets | Shared secrets authenticating webhooks | Sender, endpoint, multi-secret support, and update procedure |
| Temporary tokens | OIDC tokens or federated credentials | Issuer, audience, subject, TTL, and issued role |

Each record should include at least: unique ID, credential type, accountable owner, issuing system, receiving system, consumers/repositories/jobs, environment, permissions, creation date, expiration date or rotation schedule, revocation method, and links to handling procedures.

Never store raw secret values in the inventory. Inventories hold only metadata and secure references to secret managers or identity management systems. Inventory read access also requires control if metadata could reveal internal architecture, accounts, or access paths.

### 2.1. Dependency Mapping

One credential can be used by multiple workflows, runners, applications, or environments. Before changing it, identify:

- Which jobs fetch the secret and at which steps?
- Is the secret read directly from the CI platform or fetched via a secret manager?
- Do any scripts, actions, container images, or services store copies?
- Do connection pools, background processes, or sessions continue using the old credential?
- Was the credential embedded in artifacts, caches, logs, or configuration files?
- Does the receiving service support two concurrent credentials during transition?

Consumer–credential relationships must stay updated when workflows or applications change. Having only a secret list without consumer mappings risks breaking infrequently run tasks still relying on the old credential during rotation.

## 3. Designing Expiration Policies

Lifetimes should reflect sensitivity, replaceability, how the credential is used, and exposure impact. Avoid applying one blanket TTL to every credential type.

Principles:

- Prefer short-lived tokens issued per job over long-lived static keys.
- Constrain permissions and lifetimes independently; a short TTL does not compensate for overly broad permissions.
- Never create credentials without owners or renewal/revocation procedures.
- Alert sufficiently ahead of expiration so consumers can transition and test.
- Reject expired credentials on the receiving service side; do not rely solely on deleting secrets in CI.
- Use clock synchronization across runners and verification systems to prevent clock-skew errors.
- Maintain an emergency procedure when credentials must be revoked ahead of schedule.

For short-lived tokens, validity duration should suffice for the needed work without lasting far longer than the job duration. For certificates or signing keys, policies must account for trust-bundle distribution time, verification of historical artifact signatures, and consumer transition capacity.

### 3.1. Expiration Must Be Enforced by the Receiving Side

An expiration date field in an inventory or secret manager is mere metadata if the receiving service still accepts the credential. Authentication services must validate expiration, revocation status, and related policies.

For JWT/OIDC tokens, verify time claims such as `exp` and `nbf` while applying small policy-defined clock skew. For certificates, validate certificate validity periods, trust chains, and revocation status per system capabilities. For API keys or passwords lacking built-in expiry, manage lifecycles at the issuing system: generate new values, disable old values, and enforce lifetime policies at gateways or secret managers where possible.

Do not extend a static credential indefinitely just because one consumer has not been updated. If migration is not yet feasible, document an exception with owner, scope, compensating controls, and a clear end date.

## 4. Controlled Rotation Workflow

Planned rotation should execute as a verifiable, recoverable operational change. A general workflow includes:

1. **Prepare:** identify credential, owner, consumers, permissions, lifetime, target services, and change window.
2. **Generate:** create a new credential at the issuing system; grant proper scope and TTL; store directly in the secret manager.
3. **Distribute:** update secret references for consumers or identity federation configs; avoid sending values via tickets, chat, or logs.
4. **Cut over:** roll consumers onto the new credential by group or environment.
5. **Verify:** run real test operations, inspect audit logs, and confirm no consumers still use the old credential.
6. **Revoke old value:** disable/revoke at the issuing or receiving system; do not merely delete the copy in CI.
7. **Clean up:** remove unnecessary copies, old caches/configs, and update the inventory.
8. **Close change:** record operator, timestamp, outcome, new credential ID, and revocation evidence.

~~~mermaid
flowchart TD
    A["Inventory and consumers"] --> B["Generate new credential"]
    B --> C["Store in secret manager"]
    C --> D["Cut consumers over to new version"]
    D --> E{"Access check succeeds?"}
    E -->|No| F["Halt rollout / troubleshoot"]
    F --> D
    E -->|Yes| G["Confirm no consumers use old version"]
    G --> H["Revoke old credential"]
    H --> I["Verify rejection and update audit"]
~~~

### 4.1. Zero-Downtime Cutover

Some systems permit two credentials to be valid simultaneously for a short period. In such cases:

- Create the new credential while the old credential remains active.
- Update a canary consumer and test.
- Cut over remaining consumers in batches.
- Monitor authentication errors and old-credential usage.
- Revoke the old credential promptly once transition is confirmed.

The dual-validity window must be time-bounded and monitored. Never leave the old credential active indefinitely just to preserve rollback capability. If rollback is needed, roll consumers onto a newly generated dedicated credential rather than re-enabling one suspected of exposure.

Not every system supports two concurrent keys. For database passwords, webhook secrets, or certificates, check two-sided update capability, connection reloading, and propagation delays before choosing the sequence. If only one active value is supported, a maintenance window or coordinated cutover mechanism may be required.

### 4.2. Rotation Example Using a Secret Manager

The shell example below illustrates only how a consumer retrieves a secret by reference name from a secret manager. The `secret-manager` commands are placeholders for organizational tooling; never pass secret values in arguments or outputs.

~~~bash
# Retrieve credential by reference provisioned to the job.
# Tool should write value to a temporary file with restricted access,
# or deliver via a platform-supported secure channel.
umask 077
secret-manager read \
  --name "production/deployer/current" \
  --output-file "$RUNNER_TEMP/deployer-credential"

# Deploy process reads file from protected path.
./ci/deploy.sh --credential-file "$RUNNER_TEMP/deployer-credential"

# Delete temporary file after work completes.
trap 'rm -f "$RUNNER_TEMP/deployer-credential"' EXIT
~~~

This illustrates a reference flow, not a universal command for every platform. On Windows runners, use appropriate file/ACL mechanisms; on Linux, ensure proper file and workspace permissions. Handle cleanup in the runner's cleanup/finally block and remember that deleting files does not replace revoking credentials at the issuing system.

If a secret manager tool returns secrets via stdout, ensure stdout is never saved to logs. Avoid enabling shell tracing, debug dumps, echoing environment variables, or passing secrets in command-line arguments since these channels can expose values.

## 5. Rotation by Credential Type

### 5.1. API Keys and Registry Tokens

Create a new key with the exact required namespace and permissions. Update CI secret references or secret manager versions; verify appropriate pull/push operations; monitor registry audit logs; then disable the old key. If the registry supports project- or package-scoped tokens, never use an organization-wide token for a single pipeline.

For personal tokens, prefer replacing them with bot identities or workload identities. When a token owner leaves the organization or changes roles, review tokens they created and active consumers rather than merely locking the user account.

### 5.2. Cloud Access Keys and Workload Identities

If the cloud provider supports OIDC federation, migrate from static access keys to short-lived credentials. Constrain trust policies by issuer, audience, repository/project, branch/tag, workflow, and environment. Only jobs needing permissions should receive OIDC permissions.

If static access keys must remain, create a new key, apply narrow scope, update consumers, verify operation, and disable the old key. Monitor API calls post-rotation to detect lingering use of the old key. Never give the new key broader permissions just to avoid disruption.

### 5.3. Database Passwords and Application Secrets

Rotation can impact connection pools and long-running processes. Determine how applications reload secrets, whether restarts or connection draining are required, and whether the database supports multiple simultaneous credentials. Execute in staging first; verify new and old connections; revoke the old password once all consumers have transitioned.

For applications supporting versioned secrets, use an alias like `current` pointing to the active version while recording the specific version ID in audits. Never let an alias shift without recording which version consumers used.

### 5.4. Certificates and Private Keys

Certificate rotation requires coordination across issuers, trusting parties, and consumers. Generate a new key pair; request the certificate; distribute the chain or trust bundle; update services; verify handshakes; then revoke the old certificate when appropriate.

For TLS, an overlap period may be needed so parties trust the new chain concurrently. Track `notBefore`, `notAfter`, serial numbers, and revocation status. Never share private keys across multiple workloads when dedicated identities can be created.

### 5.5. Artifact Signing Keys

Signing keys carry high impact because signatures verify the origin and integrity of packages, images, or releases. Prefer signing services or HSM/KMS so private keys never appear in runner workspaces.

When rotating keys:

- Create a new key ID and update signing authorization policies.
- Verify consumers can trust the new public key or certificate.
- Record key ID, algorithm, signing timestamp, and artifact digest.
- Preserve verification capability for older artifacts per retention policies.
- Stop authorizing new signatures with the old key and revoke it if exposed.
- Do not remove the old public key from trust stores if prior valid releases still require verification; distinguish stopping new signing from distrusting historical signatures.

## 6. Emergency Revocation When a Credential Is Exposed

Upon signs of credential exposure, prioritize blocking continued usage. Response procedures must be prepared upfront and executable outside normal rotation schedules.

1. **Determine scope:** credential ID, owner, permissions, issuing system, consumers, resources, and possible time of exposure.
2. **Prevent further use:** revoke tokens/keys, disable service accounts or role bindings, block workload subjects, or tighten trust policies.
3. **Invalidate related sessions:** revoke sessions/refresh tokens if supported; stop jobs and runners that may hold the credential.
4. **Rotate dependent secrets:** if one credential could read other secrets, evaluate and replace credentials at risk of access.
5. **Investigate activity:** inspect CI, identity provider, cloud, registry, network, log, and artifact audits.
6. **Recover:** issue new credentials from a trusted source, update consumers, and verify legitimate operations.
7. **Monitor:** alert on usage of the old credential, anomalous token exchanges, or resource actions after the revocation timestamp.

If immediate revocation is blocked by dependent systems, document the risk decision, restrict network/resource access, disable sensitive functions, and set a short remediation deadline. Never treat deleting a secret from a repository or CI settings as complete containment.

## 7. Understanding Limitations of Token and Certificate Revocation

Revocation does not always take effect instantaneously across all components:

- **Self-contained JWTs:** services may verify signatures and lifetimes without calling the issuer every time. An issued JWT can remain usable until `exp` if services lack denylists or introspection.
- **Credentials after token exchange:** sessions/credentials must be revoked at the cloud provider or role permissions reduced; revoking an OIDC trust policy only blocks new exchanges and does not necessarily invalidate already-issued credentials.
- **Certificates:** require CRL/OCSP checks or updated trust stores; consumers may cache status.
- **API keys/passwords:** issuing systems must disable or delete old keys/passwords; check replicas, caches, and already-authenticated sessions.
- **Open connections:** databases or services may retain existing sessions after a password changes; terminate or drain sessions per policy.

Therefore, runbooks must state where to revoke, expected propagation time, how to verify rejection, and how to handle existing sessions. Short TTLs shrink the exposure window when instant revocation is unavailable.

## 8. Detecting Failed Rotations or Still-Active Old Credentials

Monitor indicators:

- Credentials nearing expiration with consumers yet to migrate.
- A consumer continuing to authenticate using an old key ID or secret version past revocation.
- A new credential carrying broader permissions than the old one or used from unexpected sources.
- Authentication error rates spiking after updating secret references.
- Jobs using secrets from unapproved versions or wrong environments.
- Tokens used after job completion or from unrelated runners.
- Certificates nearing expiry, un-updated chains, or handshake failures.
- Old signing keys continuing to generate signatures past retirement.

Alerts should specify credential ID, owner, consumer, environment, expiry date, and next action. Never put secret values in alert payloads. For old credentials, distinguish legitimate usage from lingering sessions versus suspicious new usage; use request IDs, principals, and timestamps to investigate.

## 9. Automation and Exception Control

Rotation can be automated when issuing systems, secret managers, and consumers support APIs or versioned secrets. Automation requires:

- Schedules or triggers driven by expiration dates and risk policies.
- Generating new credentials with predefined permissions.
- Updating secret versions or workload bindings.
- Testing connectivity and real actions via canary.
- Migrating consumers in batches and monitoring errors.
- Revoking old credentials once completion criteria are met.
- Recording audit events and updating the inventory.
- Bounded halt/rollback mechanisms if verification fails.

Do not revoke automatically solely because a new secret was generated. Require evidence that consumers switched to the new version and no legitimate traffic remains on the old version. For production operations or signing keys, human approval may be required before the final revocation step.

Exceptions must have an owner, justification, specific credential, permission scope, compensating controls, and expiration date. Alert on expiring exceptions and require approved renewals; never let exceptions become permanent configurations.

## 10. Testing Rotation and Revocation Procedures

A procedure is considered ready only after rehearsal. Testing should occur in environments without production impact before wide rollout.

Scenarios to verify:

1. Generate a new credential and migrate a canary consumer.
2. Consumer transitions to the new secret version without logging values.
3. Old credential is revoked and new requests using the old credential are rejected.
4. Previously issued tokens are handled properly per system TTLs and revocation mechanics.
5. Open sessions or connections are terminated/drained when required by policy.
6. Mid-job failure does not leave both new and old credentials in an ambiguous state.
7. Audit logs correlate changes with operator, job, credential ID, and outcome.
8. Service can recover with a new credential without re-enabling a compromised credential.

Measure time from detection to credential blocking, consumer cutover time, and verification time. These metrics assess response readiness rather than merely checking whether a rotation ticket was closed.

## 11. Credential Lifecycle Management Checklist

- [ ] A credential inventory exists with IDs, owners, consumers, permissions, and receiving systems.
- [ ] Raw secret values are never stored in inventories, tickets, chats, or logs.
- [ ] Credentials have expiration lifetimes or rotation schedules aligned with risk levels.
- [ ] Receiving services enforce expiration and revocation status.
- [ ] OIDC/workload identity and short-lived credentials are preferred where supported by platforms.
- [ ] Rotation creates a new value, updates consumers, verifies operation, and revokes the old value.
- [ ] Concurrent validity windows for two credentials are time-bounded and monitored.
- [ ] Dedicated procedures exist for API keys, cloud keys, database passwords, certificates, and signing keys.
- [ ] Emergency revocation can be executed and issued sessions/tokens handled.
- [ ] Logs confirm old credentials are rejected without recording secret values.
- [ ] Exceptions have owners, compensating controls, and end dates.
- [ ] Rotation/revocation procedures are rehearsed with measured handling times.

## Conclusion

Credential rotation, expiration, and revocation are lifecycle controls that must be enforced across pipelines and receiving systems. Rotation is complete only when consumers use the new credential and the old version is disabled; expiration must be checked at receiving services; revocation must account for existing tokens, sessions, certificates, and caches. Inventories with owners, consumer mappings, short-lived credentials, verified transition workflows, and audit logs help teams shrink exposure windows while keeping build, publish, and deploy operations reliable.
