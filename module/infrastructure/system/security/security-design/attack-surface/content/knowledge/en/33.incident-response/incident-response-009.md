# Rotate credential: rotating credentials in incident response

## 1. Learning objectives

After this lesson, you can:

- Explain credential rotation and its role in prevention, containment, and post-incident recovery.
- Recognize credential types that may be exposed or abused across applications, cloud, networks, and supply chains.
- Determine impact scope, ownership, usage locations, and effective permissions of suspected credentials.
- Sequence credential revocation and replacement to limit an attacker's continued access.
- Safely rotate passwords, API keys, tokens, secrets, SSH keys, certificates, and service identities.
- Verify old credentials are no longer accepted, new credentials work properly, and no risky copies remain.
- Document evidence, coordinate with relevant teams, and feed lessons back into secret lifecycle management.

## 2. What is credential rotation?

**Credential rotation** is the process of replacing an authentication credential with a new value, updating consuming systems, revoking or disabling the old value, and verifying access after the change.

Credentials can prove identity or grant a principal system access. Examples:

- User or administrative account passwords.
- API keys, access tokens, refresh tokens, and client secrets.
- Database passwords, service accounts, and workload identity credentials.
- SSH keys, certificate private keys, and machine certificates.
- JWT signing keys, SAML signing certificates, or encryption keys.
- Credentials for CI/CD runners, package registries, cloud service principals, and vendor accounts.
- Recovery codes, bootstrap secrets, and emergency credentials.

In incident response, credential rotation aims to cut off access an attacker may have acquired. Changing a secret value only works if all copies and old usage paths are addressed. If an API key exposed in a repository is still accepted at the gateway, or a refresh token remains valid, unauthorized access risk persists.

Credential rotation therefore encompasses searching, scoping, replacing, revoking, verifying, and monitoring. It is part of containment and recovery, and must coordinate with investigation so vital evidence is not lost.

### 2.1. Distinguishing rotation, revocation, and expiration

| Activity | Meaning | Example |
|---|---|---|
| Rotation | Issuing a new value and transitioning systems to use it | Generate new API key, update secret store, then disable old key |
| Revocation | Invalidating a credential or granted permission | Revoke refresh token, certificate, or API key |
| Expiration | Credential automatically becomes invalid after its lifetime | Short-lived access token expires |
| Disable / suspend | Temporarily halting usability of an identity or credential | Lock a suspect account during investigation |
| Re-issue | Re-issuing a credential after verifying principal and workflow | Reissue a machine certificate after replacing its private key |

These activities can be combined. In severe incidents, an organization may need to disable the old credential immediately before finishing issuing a new value. For services requiring continuity, the new credential may roll out in stages before revoking the old one once verified.

### 2.2. When is credential rotation required?

- Credentials committed or placed into repositories, logs, tickets, chat, or public artifacts.
- Personnel with privileged access leave the organization or change roles.
- Devices, endpoints, workloads, or vendors are compromised.
- Signs of anomalous logins or token usage from unfamiliar sources.
- Vendor reports a data breach, compromise, or requests credential replacement.
- Keys or certificates approach expiration or no longer meet policy.
- Legacy systems share a single secret across multiple services.
- After detecting persistence or lateral movement that may have exposed credentials.
- On periodic schedules based on policy and risk level.

Not every periodic rotation is incident response. However, when signs indicate compromise, affected credentials and any credentials potentially accessed must be included in the investigation scope.

## 3. Role of credentials in attack paths

Credentials often establish trust relationships among users, applications, services, and infrastructure. One exposed secret can open paths to many assets if shared or overly privileged.

### 3.1. Places credentials can appear

- Source code, configuration files, environment variables, and manifests.
- Container images, build artifacts, packages, and caches.
- CI/CD variables, runners, deployment agents, and package registries.
- Secret managers, vaults, KMS, and certificate issuance systems.
- Application logs, tracing, crash dumps, and telemetry.
- Databases, caches, message brokers, and backup jobs.
- Admin workstations, jump hosts, bastions, and remote access tools.
- Browser storage, mobile applications, and client configurations.
- SaaS integrations, webhooks, OAuth applications, and vendor accounts.
- Operational scripts, scheduled tasks, notebooks, and how-to documentation.

A credential can be copied across many systems. For example, a secret stored in a vault is read by a pipeline, injected into container environment variables, and printed in debug logs. Rotating only in the vault does not remove already-exposed copies.

### 3.2. Assessing effective permissions

For each credential, determine:

- Corresponding identity or principal.
- Accessible resources, APIs, tenants, and environments.
- Direct permissions and inherited permissions.
- Ability to impersonate roles, issue new credentials, or modify policies.
- Lifetime, audience, scope, and authentication conditions.
- Dependent workloads or users.
- Whether the credential is shared or embedded in artifacts.

Do not look solely at the credential name or directly attached role. A service principal may read other secrets, assume roles, or control pipelines, thereby opening further access paths.

### 3.3. Credentials and blast radius

**Blast radius** is the scope of assets and data potentially affected if a credential is abused. Prioritize credential handling by:

- Privilege level and ability to grant further permissions.
- Number of systems or tenants the credential accesses.
- Data sensitivity.
- Service exposure and Internet usability.
- Evidence that the credential was used unauthorizedly.
- Likelihood of copies or previously issued sessions existing.

A signing key or identity provider admin credential can carry wider impact than a regular application account password. Evaluate the ability to mint alternative credentials so attackers cannot retain access after the initial credential is revoked.

## 4. Activating the rotation workflow in incident response

### 4.1. Identifying triggers and urgency

Upon receiving notice of a potentially exposed credential, record:

- Detection source and timestamp.
- Credential type, identifier, and issuing system.
- Involved accounts, workloads, or applications.
- Signs of unauthorized usage and suspect timeframe.
- Potentially affected assets, data, and tenants.
- Current status: active, disabled, expired, or unknown.
- Accountable handler and incident communication channel.

Never put secret values into tickets, emails, or reports. Record only identifiers, fingerprints, secret versions, or secure storage references per policy.

### 4.2. Coordinating containment and evidence preservation

Before making changes, weigh investigative needs against threat severity. In some cases, logs and metadata must be captured to determine how the credential leaked. However, if the credential is actively used for unauthorized access or ongoing damage, containment must take priority per the incident commander's decision.

Coordinated actions:

- Preserve audit logs, sign-in logs, API usage, and network telemetry.
- Record credential identifier, issuance timestamp, and detection timestamp.
- Gather session, token, source IP, device, and principal details.
- Identify systems capable of continuing to issue new tokens or credentials.
- Isolate suspected endpoints or workloads if needed.
- Assign owners for each credential group and dependent service.
- Record who approved disabling, rotating, and revoking.

Do not delay revoking a dangerous credential solely to perfect paperwork. Essential information can be recorded prior to or alongside containment per playbook.

### 4.3. Choosing a handling approach

| Scenario | Priority action |
|---|---|
| Publicly exposed credential immediately usable | Disable or revoke rapidly; reissue via secure channel |
| Credential actively used unauthorizedly | Contain, revoke sessions and credential; investigate performed actions |
| Credential shared across multiple services | Identify dependencies, create separate credentials, and transition each consumer |
| Signing or encryption key showing compromise indicators | Trigger key compromise workflow, assess dependent data and tokens |
| Credential at risk with no usage evidence yet | Assess exposure, prioritize by permissions, and replace under control |
| Vendor credential | Coordinate via verified channel, revoke integration rights, and inspect shared data |

If credential scope cannot be precisely determined, expand investigation to secrets from the same source, principal, or access window.

## 5. Planning a safe rotation

### 5.1. Listing credentials and consumers

One credential may serve multiple consumers. Build a mapping table:

| Field | Content |
|---|---|
| Credential ID | Identifier or secret version |
| Credential type | Password, API key, token, SSH key, certificate, or signing key |
| Principal | User, service account, workload, or application |
| Issuer / provider | Issuing or managing system |
| Consumers | Consuming applications, jobs, pipelines, and services |
| Scope / privileges | Permissions and access scope |
| Storage locations | Vault, secret store, config, or deployment reference |
| Last used | Most recent usage if telemetry exists |
| Rotation method | How to generate and deploy the new value |
| Revocation method | How to invalidate the old value |
| Owner | Accountable team |
| Validation | How to verify new and old credentials |

Last-used data is only a signal. A monthly job or emergency account may not appear in recent logs yet still be a valid dependency.

### 5.2. Determining handling order

Prioritize by risk and dependency relationships. A common order:

1. Credentials with evidence of active abuse or broad administrative access.
2. Credentials managing identity providers, cloud control planes, vaults, or KMS.
3. Credentials capable of issuing or impersonating other credentials.
4. Credentials for CI/CD, registries, backups, and endpoint management tools.
5. Application, database, message broker, and integration service credentials.
6. User, device, and remaining accounts within incident scope.

Specific ordering may shift based on the attack path. If an exposed application credential allows reading administrative secrets, address that link immediately in the containment plan.

### 5.3. Selecting replacement strategy

Two common rollout patterns:

**Rapid cutover:** create or reissue credential, update consumers, disable old value within a short window. Appropriate when the credential is actively abused or services can switch immediately.

**Controlled overlap:** create new credential, allow both briefly, transition consumers one by one, verify, then revoke old credential. Appropriate for services needing continuity, only when the old value does not require urgent deactivation and overlap risk is accepted.

Do not use overlap if the old credential is actively exploited and keeping it alive permits continued unauthorized access. In that case, contain or migrate services to a new identity under emergency procedures.

### 5.4. Preparing rollback and fallback plans

Before changing, determine:

- Which consumers could fail if the new credential malfunctions?
- Can service be restored using another protected credential?
- Is re-enabling the old credential permitted?
- Is there a way to isolate the service while fixing configurations?
- Who holds authority to approve rollback?
- What are the stop conditions and overlap deadline?

If the old credential was compromised, never restore it just to roll back. Roll back application config or switch to a verified clean backup credential.

## 6. End-to-end rotation workflow

### 6.1. Phase 1 — Open change within incident

- Link rotation to the incident ID and related finding.
- Identify credential, principal, consumers, and scope.
- Assign executor and approver.
- Record start time, priority, and success criteria.
- Preserve required evidence and audit logs.
- Notify affected owners via verified response channels.

### 6.2. Phase 2 — Generate new credential safely

- Generate new value using a trusted issuing system.
- Prefer sufficiently strong random secrets, short-lived credentials, or workload identities where suitable.
- Restrict scope, audience, permissions, and lifetime.
- Bind credential to a specific principal and environment.
- Store directly in an approved secret manager or vault.
- Protect secret read and write permissions.
- Never display values in logs, terminal history, tickets, or chat.

If the system supports versioning, assign a distinct version to the new value so consumer adoption can be tracked.

### 6.3. Phase 3 — Update consumers

- Update secret references or configs to use the new version.
- Deploy by consumer or workload group.
- Reset connection pools or process caches as needed.
- Verify health checks, authentication, and business functionality.
- Monitor authentication errors, timeouts, and retries.
- Confirm all critical consumers shifted to the new credential.

Do not assume applications reload secrets immediately after updating the vault. Some runtimes read secrets only at startup, hold them in memory, or cache them in sidecars. Determine actual reload mechanics and propagation time.

### 6.4. Phase 4 — Revoke old credential

After consumers have shifted, or immediately per containment plan:

- Disable or revoke the old credential at the issuing system.
- Revoke related refresh tokens, sessions, or grants.
- Remove keys from allowlists and policies.
- Remove copies in secret stores, configs, CI/CD variables, and caches per procedure.
- Verify no legitimate consumer still requires the old value.
- Record revocation timestamp and provider confirmation.

For actively abused credentials, revocation may need to happen before transition finishes. Prepare operational mitigations to reduce impact on legitimate services.

### 6.5. Phase 5 — Verify and monitor

- Verify new credential authenticates from legitimate consumers.
- Verify old credential is rejected.
- Check whether previously issued tokens or sessions remain valid.
- Monitor authentication failures and anomalous activity.
- Inspect all environments, replicas, regions, and disaster recovery sites.
- Scan authorized storage locations for stale references.
- Update inventory, incident records, and rotation evidence.

### 6.6. Phase 6 — Close rotation

Mark complete only when:

- New credential is issued and stored properly.
- In-scope consumers are transitioned or handled by decision.
- Old credential is invalidated or covered by explicit exception rationale.
- Related sessions, tokens, grants, and copies are handled.
- Business functions and health checks meet requirements.
- Audit logs and evidence are saved.
- Owner and incident commander accept any remaining state.

## 7. Rotation by credential type

### 7.1. User and administrative account passwords

- Reset password through identity-verified workflow.
- Revoke active sessions and refresh tokens per identity provider capability.
- Check MFA factors, recovery codes, and recovery methods.
- Review devices or apps that may store passwords.
- Check recent logins, MFA fatigue, and account security changes.
- For privileged accounts, verify granted permissions and related break-glass accounts.
- Ensure users set new passwords over a secure channel.

Changing a password does not necessarily revoke all sessions. Some systems preserve cookies or tokens until expiry. Use dedicated session/token revocation features and verify platform behavior.

### 7.2. API keys and client secrets

- Identify key ID, owner, scope, and all consumers.
- Create new key with minimal permissions.
- Update secret references in vault and applications.
- Test requests from legitimate clients.
- Revoke old key at API gateway or provider.
- Check usage logs for the old key after revocation timestamp.
- Remove key from source, artifacts, CI/CD, and docs.
- If exposed, review API calls, accessed data, and modified resources.

Do not send new API keys via standard email or chat. Use a secret manager or authenticated, audited provisioning channels.

### 7.3. Access tokens and refresh tokens

Short-lived access tokens expire on their own, but that does not mean all issued tokens are immediately revoked. Determine:

- Whether tokens are opaque or self-contained JWTs.
- Lifetime, audience, scope, and issuer.
- Whether token introspection or revocation endpoints exist.
- Whether refresh tokens support rotation and reuse detection.
- Whether central sessions or grants can be revoked.
- Whether resource servers cache keys or token state.

When a refresh token is suspected, revoke the token family or related grant per identity provider capabilities. For issued JWTs, weigh remaining lifetime, denylists, key rotation, or policy versioning depending on architecture. Changing a signing key has wide impact and requires coordinating issuance, JWKS distribution, and validation.

### 7.4. SSH keys and server access credentials

- Identify public keys installed on user accounts, `authorized_keys`, bastions, and automation.
- Generate new key pairs on managed devices or systems.
- Update secret stores and agents using the keys.
- Remove old public keys from all servers, repository deploy keys, and management systems.
- Check authorized principals, certificate authorities, and SSH certificates if used.
- Revoke or replace SSH certificates per CA procedures.
- Review SSH, sudo, and post-login activity logs.

Do not merely delete the private key from the source machine. The old public key may remain trusted across many target hosts.

### 7.5. Machine certificates and private keys

- Identify certificate serial, thumbprint, SAN, issuer, and installed systems.
- Generate new private key inside a protected device or HSM.
- Request new certificate issuance and update bindings.
- Test TLS, mTLS, and trust chains.
- Revoke old certificate when required and update CRL/OCSP or trust stores per architecture.
- Verify no endpoint still uses the old private key.
- Preserve issuance logs and usage events.

If a CA or intermediate CA private key is compromised, do not treat it like an ordinary machine certificate. Activate PKI key compromise procedures, assess dependent certificate chains, and coordinate with relying parties.

### 7.6. Cloud credentials and workload identities

- Identify IAM users, access keys, service principals, managed identities, and role trusts.
- Locate active keys and last-used timestamps.
- Create replacement identities or credentials with minimal scope.
- Update workloads, deployments, functions, and automation.
- Revoke old access keys, sessions, or role trusts.
- Review policies allowing principals to mint new credentials.
- Check cloud audits for API calls, role assumptions, and resource modifications.

Prefer workload identities or short-lived credentials over long-lived access keys if the platform supports them. Never create a new broad administrative credential merely to replace an overly privileged old one.

### 7.7. Database, message broker, and service accounts

- Identify applications, jobs, and replicas using the account.
- Create new credentials or dedicated per-service principals.
- Update secret references and connection pools.
- Verify read/write permissions and schema access.
- Revoke old passwords or keys.
- Check backups, migrations, reports, and scheduled tasks.
- Verify consumers no longer use the old credential.

If the database supports multiple principals, create replacement accounts and migrate consumers individually. If only one shared account exists, plan changes to avoid downtime and afterward split identities by workload.

### 7.8. Signing keys, encryption keys, and KMS

Signing keys and encryption keys serve different roles:

- **Signing key:** authenticates origin or integrity of tokens, artifacts, or messages.
- **Encryption key:** protects data confidentiality.
- **KEK / wrapping key:** protects data keys or other keys.

When compromise is suspected:

- Identify purpose, key version, algorithm, and dependent data.
- Assess potential signature forgery, data decryption, or minting of new credentials.
- Create a new key version per KMS/HSM procedures.
- Update signers, verifiers, encryption clients, and key references.
- Determine data needing re-encryption or signatures needing re-verification.
- Revoke or disable the old key per plan.
- Preserve audit logs and restrict KMS administration rights.

Do not delete old keys before assessing historical data decryption or signature verification needs. If a key is compromised, preserving recovery capability must pair with controls blocking unauthorized use and formal sign-off by accountable leaders.

## 8. Revoking related sessions, tokens, and persistence

Rotating a credential does not guarantee an attacker loses access if they created secondary sessions, tokens, keys, or other access mechanisms.

Review:

- Web sessions and login cookies.
- Refresh tokens, OAuth grants, and device authorizations.
- SSH sessions and certificates.
- Secondary API keys or newly created credentials.
- Access keys in cloud accounts and role trusts.
- New accounts, group memberships, and unfamiliar MFA factors.
- Webhooks, app passwords, personal access tokens, and integration tokens.
- New scheduled tasks, services, runners, or workloads.
- Modified recovery methods and email/phone settings.

If a credential had permission to create other credentials, inspect every credential issued during the suspect timeframe. Revoke sessions or grants created by the compromised principal within the verified scope.

## 9. Protecting secrets during rotation

### 9.1. Generation and distribution channels

- Use approved secret managers, vaults, or provisioning systems.
- Restrict people and workloads permitted to read the new value.
- Never place secrets in command lines, shell history, or logs.
- Avoid storing secrets in temporary files, clipboards, or tickets.
- Use authenticated and audited channels when provisioning to third parties.
- Limit lifetime and read counts where supported by the platform.

### 9.2. Finding and eliminating copies

After replacing credentials, inspect authorized locations:

- Repositories and commit history.
- Build artifacts, container images, and packages.
- CI/CD variables, runner caches, and deployment logs.
- Config files, environment variables, and secret mounts.
- Logs, tracing, crash dumps, and backups.
- Scripts, notebooks, documentation, and ticketing systems.
- Workstations, bastions, and automation hosts.

If a credential was ever committed to a repository, deleting the file in a new commit does not remove the value from history. Revoke the credential first, then handle history and copies per source control management procedures.

### 9.3. Secret scanning and preventing recurrence

- Enable secret scanning on pull requests and repositories.
- Scan artifacts and images prior to release.
- Alert when credentials appear in logs or documents.
- Use pre-commit hooks or policy checks per platform capabilities.
- Restrict read access to repositories and artifacts.
- Use short-lived, dynamically issued credentials and workload identities where suitable.
- Record the leak source to fix secret creation, storage, and distribution workflows.

## 10. Verifying rotation

### 10.1. Verifying new credentials

- Legitimate consumers can authenticate.
- New permissions match scope and are no broader than needed.
- All regions, replicas, and environments are updated.
- Scheduled jobs, failover, and disaster recovery work.
- Authentication logs reflect expected principal and secret version.
- No new secret appears in unprotected logs or outputs.

### 10.2. Verifying old credentials

- Provider confirms the old credential is disabled or revoked.
- Test authentication with the old value in a safe test environment or use provider state to verify.
- Check previously issued tokens/sessions per revocation mechanics.
- Monitor requests attempting to use the old key ID or principal.
- Confirm no legitimate consumer still depends on the old credential.
- Verify copies in artifacts and secret stores have been handled.

Do not enter real credentials into command history or test docs merely to confirm rejection. Use management tooling, provider status, or safe test harnesses.

### 10.3. Post-rotation operational checks

Monitor:

- Authentication and authorization failure rates.
- Database, API, and broker connectivity.
- Refresh token, session, and certificate validation errors.
- Workload restarts or crashes due to unreadable secrets.
- API calls from old principals.
- New credentials used from unexpected sources.
- Administrative activity or subsequent credential creation.

Monitoring must span long enough to cover scheduled jobs and operational cycles. One successful health check immediately after change does not prove all consumers transitioned.

## 11. Coordination, notification, and handling disruption

### 11.1. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Incident commander | Decides priorities, containment, and risk acceptance |
| Security / SOC | Assesses abuse signs, preserves evidence, and monitors |
| IAM / PKI / Cloud team | Revokes and provisions credentials in management platforms |
| Application owner | Updates consumers, tests, and signs off business functionality |
| Platform / SRE | Coordinates rollouts, health checks, and rollbacks |
| Vendor / partner owner | Coordinates credential changes and verifies external integrations |
| Evidence custodian | Preserves evidence, audit trails, and decisions |

One person may cover multiple roles on small teams, but decisions and executors must be documented.

### 11.2. Secure communication

- Communicate change scope and timing to required owners.
- Use verified incident communication channels.
- Never send new secrets or old values in notifications.
- Provide secret references, versions, and retrieval instructions via vault.
- Clearly state required actions, deadlines, and support contacts.
- Notify vendors through verified contacts, not contact details that may be compromised.

### 11.3. Handling rotation failures

If the new credential fails:

1. Determine whether the fault lies in provisioning, permissions, secret references, networking, or consumers.
2. Check version and when the secret was loaded.
3. Check scope, audience, certificate chain, or policy.
4. Check connection pools, caches, and processes that did not reload.
5. Isolate failing consumers if risk exists of falling back to compromised credentials.
6. Use a clean backup credential or fix configuration per approval.
7. Never re-enable an exposed old credential.
8. Document impact, outage duration, and recovery method.

## 12. Real-world example: API key exposed in a pipeline

A deployment pipeline uses an API key with administrative rights over a group of services. The key appears in debug logs of a job and may have been viewed by unauthorized personnel.

The response team identifies:

- Key ID and related principal.
- Pipelines, repositories, and environments using the key.
- API permissions and resources the key can access.
- When the logs were generated and who had permission to view artifacts.
- API calls during the suspect window.

Handling plan:

1. Preserve logs, job metadata, and API audits.
2. Disable the old key per containment plan if unauthorized usage risk exists.
3. Create a new principal or key scoped solely to deploying necessary services.
4. Store the new key in secret manager and update pipeline references.
5. Run a test job with restricted rights and confirm deployment succeeds.
6. Revoke the old key at the API provider and verify revoked status.
7. Revoke sessions or tokens derived from the old principal if any.
8. Purge logs/artifacts containing the secret value per evidence retention workflows; restrict access before retention handling.
9. Check other repositories, runners, and pipelines using the same key.
10. Enable secret scanning and fix logging configuration so credentials are not logged.
11. Monitor API calls from the old key and new credential creation activities.
12. Close rotation once all consumers transitioned and verification evidence exists.

Expected outcome: the pipeline runs with a scoped principal, the old key is rejected, exposed copies are protected, and prior actions are evaluated.

## 13. Rotation metrics and records

### 13.1. Tracking metrics

| Metric | Meaning |
|---|---|
| Time to revoke | Time from confirming risk until the old credential is invalidated |
| Rotation completion time | Time to complete transitioning consumers to the new credential |
| Consumer coverage | Percentage of in-scope consumers identified and updated |
| Old credential rejection | Rate or verification status confirming old credential is invalid |
| Authentication error rate | Authentication error level after changes |
| Shared credential count | Number of credentials shared across multiple workloads |
| Secret exposure recurrence | Number of times secrets reappear in source, logs, or artifacts |
| Exception age | Duration an old credential remains under exception |
| Verification coverage | Percentage of rotations with verification evidence |

Track by credential type and criticality. Fast rotation that misses consumers creates a false sense of completion.

### 13.2. Rotation record

Document:

- Incident ID and Finding ID.
- Credential ID or secret version, without recording the secret value.
- Principal, issuer, and owner.
- Consumers and asset scope.
- Reason and timestamp of rotation.
- Issuance, rollout, and revocation timestamps.
- Executor, approver, and outcome.
- Verification of sessions/tokens and old credential.
- Errors or disruptions encountered.
- Exceptions, compensating controls, and expiration date.
- Audit and verification evidence.

## 14. Checklist for rotating credentials in incident response

- [ ] Identified source, timestamp, and suspicion level of compromise.
- [ ] Recorded credential identifier without storing secret value.
- [ ] Identified principal, scope, inherited permissions, and consumers.
- [ ] Linked credential to potentially affected assets and attack paths.
- [ ] Preserved required audit logs and evidence.
- [ ] Established containment decision and handling order.
- [ ] New credential generated via trusted system with least privilege.
- [ ] Consumers updated and tested.
- [ ] Old credential revoked or covered by approved exception.
- [ ] Related sessions, refresh tokens, grants, and secondary credentials reviewed.
- [ ] Copies in repositories, artifacts, logs, and caches handled.
- [ ] Regions, replicas, scheduled jobs, and DR environments checked.
- [ ] Old credential rejected and new credential functions properly.
- [ ] Post-rotation monitoring detects no ongoing unauthorized usage.
- [ ] Incident record and evidence updated.

## 15. Self-check exercises

**Exercise 1 — Shared secret**

An API key is used by three services and two pipelines. The key leaks in one pipeline's logs. Identify what information to collect and how to minimize disruption during rotation.

**Hint:** inventory consumers, effective permissions, usage logs, owners, and environments. If no abuse indicators exist and the incident commander approves, create a new key, transition consumers one by one, and revoke the old key on a short deadline. If actively abused, prioritize revocation and containment.

**Exercise 2 — Exposed refresh token**

An admin account's refresh token is suspected copied. Identify actions required beyond changing the password.

**Hint:** revoke the token family or grant, revoke sessions, check devices and MFA factors, review issued access tokens, audit API calls, and check account modifications or secondary credentials.

**Exercise 3 — Compromised signing key**

A token signing key shows signs of unauthorized access. Analyze the impact and design a key transition plan.

**Hint:** identify issuer, verifiers, token lifetime, JWKS cache, audience, and dependent systems. Issue new key, update signers/verifiers, revoke or block old key, handle already-issued tokens, and inspect potential forgery during the suspect window.

## 16. Conclusion

Credential rotation is a vital containment measure when credentials may have been exposed or abused. The process must scope impact and effective permissions, preserve evidence, sequence handling, provision new credentials securely, update every consumer, revoke old values, and address still-valid sessions or tokens. Verifying both new and old credentials, monitoring post-change activity, and reducing secret sharing cut off attacker access while maintaining business operations.
