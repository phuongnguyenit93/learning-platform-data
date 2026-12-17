# Credential Lifetime and Revocability

Credentials allow humans or workloads to prove identity and access resources. In a CI/CD pipeline, credentials may include access tokens, personal access tokens (PATs), SSH keys, app keys, signing keys, service passwords, webhook secrets, certificates, or tokens issued by the platform for a job. Each type has a different validity duration and revocation mechanism. If credentials outlive their need, are shared across multiple jobs, or cannot be revoked quickly, a single exposure can turn into prolonged unauthorized access to repositories, registries, cloud accounts, or production environments.

Credential lifecycle management must answer four questions: who or which workload is the credential issued to; how long does it need to exist; how can it be replaced without disruption; and how can we prove the old credential has lost validity everywhere it could be used? Expiration dates are only one layer of defense. A short-lived credential is still dangerous if its permissions are overly broad; a credential revoked in the originating system may still be accepted by caches, active sessions, or services that have not refreshed state.

In pipeline protection, the goal is to issue credentials just in time, with exact scope, automatic expiration when no longer needed, and revocability when tasks finish or incidents occur. Processes must cover both credentials issued by the CI/CD platform and credentials for external systems accessed by jobs.

## 1. Distinguishing lifetime, expiration, rotation, and revocation

These concepts are related but do not replace one another:

| Concept | Meaning | Example |
|---|---|---|
| Lifetime | Duration a credential is permitted to be used | Workload token valid for a few minutes |
| Expiration | Point in time when a credential automatically becomes invalid under verification logic | Certificate or token passing its `exp` timestamp |
| Rotation | Replacing a current credential with a new one through a controlled process | Creating a new key, updating services, then disabling the old key |
| Revocation | Actively making a credential no longer accepted before or after its expiration | Revoking a PAT, deleting a deploy key, or revoking a certificate |
| Disable | Blocking an identity or credential from operating via system controls | Locking a machine account or disabling an app installation |
| Deauthorization | Removing access rights granted to an application or workload | Revoking an OAuth grant or uninstalling application permissions |

Expiration is typically checked when a credential is presented. Revocation requires systems to recognize that a credential is no longer permitted—such as via a revocation list, introspection, key state, deleting registered public keys, or disabling the principal. Some self-contained token types carry identity claims and do not query central state on every request; in such cases, revocation may not take immediate effect if consuming systems do not check status or support a denylist.

Rotation is the process of replacing a credential, whereas revocation is the action of invalidating the old credential. A rotation is complete only when the new credential works properly and the old credential has been disabled or expired as planned. Generating a new key while leaving the old key active indefinitely is not a complete rotation.

## 2. Inventorying credentials by purpose and permissions

You cannot manage lifetimes without knowing which credentials exist and where they are used. Maintain a centralized inventory linking each credential to its identity, task, resources, and owner.

| Inventory field | Information to record |
|---|---|
| Credential ID | Identifier or reference name; never record the secret value |
| Credential type | Token, PAT, SSH key, app key, signing key, certificate, password, or webhook secret |
| Identity | User, service account, application, runner, or workload |
| Purpose | Specific automated task requiring the credential |
| Owner | Team holding business and technical accountability |
| Issuer/source | System issuing the credential or holding the registered public key |
| Consumer | Job, service, runner, registry, cloud role, or environment using it |
| Scope and permissions | Repository, API, resource, read/write/sign/deploy actions |
| Issued at | Creation date or latest issuance timestamp |
| Expires at | Expiration or mandatory review deadline |
| Rotation mechanism | Automated, scheduled, event-driven, or controlled manual |
| Revocation mechanism | API, console, key deletion, denylist, identity disable, or provider workflow |
| Dependencies | Secret store, pipeline, cache, runner, deployment controller, and downstream services |
| Evidence | Audit events, last used timestamp, revocation test results |

Never store token values, private keys, or passwords in the inventory. Store fingerprints, key IDs, version IDs, or identifiers provided by the secret manager for correlation without exposing secrets.

The inventory should update automatically when credentials are created, replaced, revoked, or re-scoped. For credentials that cannot be discovered automatically, require registration before use. Credentials lacking an owner, purpose, or identifiable usage location must be treated as security debt requiring investigation and remediation.

## 3. Selecting lifetimes based on risk and operational need

There is no single lifetime suitable for every credential. Lifetimes should be as short as possible while still supporting the task and operational resilience. When selecting a TTL (time to live), consider:

- Sensitivity of the resources accessed by the credential.
- Effective permissions: read-only versus source write, artifact signing, publishing, or deploying.
- Trust level of the workload and runner.
- Ability to issue new credentials automatically.
- Revocability and propagation time of revocation state.
- Job duration, retries, and incident handling window.
- Impact if the credential is exposed immediately after issuance.
- Compatibility requirements of the target system.

A practical rule is that a credential should live only as long as required for the task plus a justified operational buffer. Short check jobs rarely need tokens valid for multiple days. Long deployment jobs may need credentials that last long enough to finish rollouts, but should use controlled renewal or per-session re-issuance rather than an unbounded long-lived key.

| Credential type | Lifetime management approach |
|---|---|
| Platform-issued CI token | Use the platform's short default TTL; do not copy or save for reuse outside the job |
| OIDC workload token | Issue only when the job needs it; constrain audience, subject, and lifetime |
| Cloud STS/session credential | Issue by role and task; TTL sufficient for the job, renewable per session if policy permits |
| PAT | Choose the shortest supported lifetime; restrict repositories and permissions; set a review date |
| SSH deploy key | Dedicated per repository/task; manage as a long-lived credential, rotate, and audit usage |
| App private key | Strictly protected; used to mint short-lived installation tokens; maintain a key rotation plan |
| Signing key | Follow key policy and signing system; prefer KMS/HSM or signing service with per-workload permissions |
| Webhook secret | Rotate per policy and upon suspected exposure; support a transition window for old/new secrets |
| Certificate | Follow certificate validity and automated renewal capability; monitor ahead of expiration |
| Service password | Avoid if workload identity is available; if mandatory, set expiration and test rotation |

Short lifetimes shrink the window of abuse after exposure, but they do not automatically reduce permissions or prevent actions while the token remains valid. Combine short TTLs with narrow scopes, isolated runners, auditing, and network restrictions to reduce both the likelihood of abuse and the blast radius.

## 4. Preferring short-lived credentials and workload identities

Short-lived credentials are issued for a single session or task and then automatically expire. This mechanism fits pipelines well because each job can usually prove its identity to the CI/CD platform or identity provider.

A typical flow:

~~~mermaid
sequenceDiagram
    participant J as CI Job
    participant I as Identity Provider
    participant S as Secret or Cloud Service
    J->>I: Request token using workload identity
    I->>I: Verify issuer, subject, audience, and policy
    I-->>J: Issue short-lived credential
    J->>S: Access resource within scope
    S-->>J: Task result
    J->>J: Terminate and destroy environment
    Note over J,S: Credential expires per TTL
~~~

Key controls:

- Verify that the token issuer comes from a trusted CI/CD platform.
- Constrain audience so the token can only be used for the intended service.
- Constrain subject or equivalent conditions by organization, repository, workflow, ref, and environment.
- Do not allow every repository or every branch to assume a sensitive role.
- Grant permissions at the required resource and action level.
- Request tokens only when the job needs to perform the operation; do not issue them at the start of the workflow prematurely.
- Do not store tokens in artifacts, caches, or cross-job outputs.
- Use separate credentials for publishing and deploying; do not share the build job's session.
- Monitor token issuance and usage via identity provider and target system logs.

OIDC does not mean every job is trustworthy. The identity provider only validates configured claims and conditions; if the trust policy is overly broad, untrusted workloads can still obtain credentials. Test failure cases—wrong repository, wrong branch, wrong workflow, or wrong environment—to prove token issuance is denied.

## 5. Managing long-lived credentials when they cannot yet be replaced

Some legacy systems or external services support only PATs, SSH keys, API keys, or static passwords. When migrating to short-lived credentials is not yet possible, mitigate risk with compensating controls:

- Document the technical justification why the long-lived credential remains necessary.
- Bind the credential to a single identity and specific purpose.
- Restrict scope, repository, IP/network path, or resources where supported by the system.
- Store in a secret manager with access controls and auditing.
- Do not expose the credential to jobs processing untrusted code.
- Set an expiration date or mandatory review date.
- Rotate on a schedule and whenever owners, runners, or providers change.
- Monitor for anomalous usage, access locations, and actions outside intended purpose.
- Prepare replacement credentials and tested revocation procedures.
- Plan to decommission static credentials once services support modern mechanisms.

Long-lived credentials must not become the default simply because they are easy to configure. When unavoidable, risks and compensating controls must be documented, assigned an owner, and reviewed periodically.

## 6. Rotating credentials without disruption

Safe rotation requires managing both the issuing side and all consumers. A hasty process can cause running jobs to fail, services to lose connectivity, or old credentials to keep working unexpectedly.

Reference workflow:

1. **Discover dependencies:** identify every job, runner, service, secret store, and system using the credential.
2. **Check replaceability:** confirm consumers support multiple concurrent keys or zero-downtime update mechanisms.
3. **Create new credential:** generate a new key/token with the same or narrower required scope; avoid privilege expansion during rotation.
4. **Store new version:** update the secret manager or secret distribution system, recording version ID and timestamp.
5. **Migrate consumers:** roll out updates in batches, restart, or refresh sessions as required.
6. **Verify operation:** confirm legitimate tasks succeed with the new credential and logs no longer show consumers using the old one.
7. **Revoke old credential:** disable the old key/token at the issuer or resource server.
8. **Verify revocation:** test access with the old credential to confirm denial; verify consumers and logs.
9. **Update inventory:** record rotation timestamp, executor, new version, and evidence.
10. **Monitor post-change:** watch for authentication errors and anomalous activity over an appropriate observation window.

For systems supporting two simultaneous credentials, use a brief overlap period: the new credential is activated, consumers switch to the new credential, and then the old credential is revoked. Overlap windows must have a deadline and exit condition; never leave two keys active indefinitely.

For systems allowing only one key, schedule a maintenance window or use a provider-supported transition mechanism. Do not delete the old key before verifying the replacement path, unless the old key is compromised and leaving it active poses a greater risk. During an incident, prioritize containment and accept controlled disruption if necessary.

## 7. Revoking credentials and disabling access

Revocation must be designed before a credential is issued. Each credential type requires a state management location and a clear execution procedure.

| Credential type | Typical revocation action | Evidence to verify |
|---|---|---|
| PAT | Revoke or disable token at the account/provider | API calls using old token are rejected |
| SSH/deploy key | Remove public key or deploy key from repository/service | Connections using old private key fail |
| App private key | Revoke or delete key in app settings; replace key at consumers | Cannot mint new tokens with old key |
| Installation/OAuth token | Uninstall app, revoke grant or token via provider API | App permissions are no longer accepted |
| OIDC/STS credential | Expire session, update trust policy, disable role or principal | No new sessions issued; old sessions expire within bounds |
| Webhook secret | Rotate verification secret and remove old secret | Payloads signed with old secret are rejected after transition window |
| Certificate | Revoke certificate, update trust store or denylist per system | Old certificate is rejected at verification points |
| Signing key | Disable key/version or stop signing authorization; update verification policy | Cannot create new signatures with old key; key state recorded |
| Service password | Change password, lock account, or disable principal | Sign-in with old password is rejected |

Revoking a credential does not necessarily mean deleting the identity. If a service account must continue existing, you can keep the principal while removing specific credentials or permissions. Conversely, if the identity is no longer used, disable the principal and inspect any other credentials attached to it.

Do not merely delete the secret from CI/CD. If the token remains valid at the target API, anyone who obtained it can continue using it externally. Revocation must occur where the credential is verified or at the issuing system capable of invalidating it.

## 8. Understanding revocation latency and limitations

A successful revoke call in a management system does not guarantee every active request is blocked immediately. Distributed systems may cache state, verify JWTs locally, or maintain already-established sessions.

Common sources of latency:

- Self-contained tokens verified by signature and claims without querying the issuer.
- Resource servers caching token state, keys, or policies.
- Sessions established prior to revocation remaining valid.
- Runners holding tokens in environment variables or active processes.
- Secret manager updated, but consumers have not loaded the new version.
- Certificate revocation information not yet distributed, or verification endpoints not checking revocation status.
- Downstream services holding credential caches or connection pools.
- Running jobs continuing operations if authorization was checked only at startup.

Therefore, each credential type needs a revocation objective and a verification method. For example, an organization may target disabling a PAT within minutes, but must verify how quickly the platform and API actually enforce revocation state. Never promise instant revocation if the technical mechanism does not guarantee it.

Measures to reduce latency:

- Use short TTLs to bound the maximum age of self-contained tokens.
- Use introspection or centralized state checks where appropriate.
- Reduce status cache lifetimes and support invalidation.
- Revoke refresh tokens to prevent new session creation.
- Terminate running jobs and destroy runners holding credentials.
- Disable principals or roles when all new sessions must be blocked.
- Revoke permissions at the resource server and inspect open sessions.
- Block network paths or isolate services during containment if full revocation is not yet complete.

When evaluating, distinguish **unable to issue new credentials**, **unable to authenticate new requests**, and **active sessions terminated**. These are three different outcomes and may require separate actions.

## 9. Responding when a credential is exposed or suspected of abuse

When a credential shows signs of exposure, response speed is critical. Maintain runbooks per credential type and designate who is authorized to perform emergency revocation.

Reference sequence:

1. **Determine scope:** credential type, ID/version, principal, permissions, affected resources, and consumers.
2. **Preserve evidence:** save audits, authentication logs, workflow runs, runner metadata, and discovery timestamp. Never copy secret values into tickets or logs.
3. **Block usage:** revoke tokens/keys, disable principals or roles, revoke grants, and terminate sessions as supported by the system.
4. **Isolate workloads:** stop jobs, destroy runners, or isolate networks if the credential may be used from a compromised environment.
5. **Inspect activity:** query logs from issuers, resource servers, repositories, registries, and cloud providers for anomalous actions.
6. **Assess impact:** identify read data, written changes, published artifacts, and deployed environments.
7. **Replace credential:** issue a new credential with minimal scope after addressing the root cause of exposure.
8. **Restore service:** update consumers, test valid tasks, and restore pipelines in a safe sequence.
9. **Verify no residual access:** test the old credential, check for copies, and inspect active sessions.
10. **Document and improve:** update inventory, root cause, revocation timing, and preventive controls.

If immediate revocation is not possible, reduce permissions or block network paths to the resource server while remediating. Temporary measures require an owner and an expiration. Never leave a suspected compromised credential active merely because the replacement credential is not yet ready.

Never include token values or private keys in incident reports. Use IDs, fingerprints, or version IDs for reference. If a secret appeared in a repository, log, or artifact, address related copies and history; deleting the current line does not invalidate the old credential.

## 10. Managing secret versions and distribution to consumers

Secret managers typically store multiple secret versions. Establish clear conventions for active, staged, and revoked versions.

Reference states:

| State | Meaning | Permitted for consumer use? |
|---|---|---|
| Pending | Created but not yet deployed | No |
| Active | Valid version currently in use | Yes |
| Staged | New version distributed for testing | Designated consumers only |
| Retiring | Transitioning off an old version | Only during an approved overlap window |
| Revoked | Disabled | No |
| Destroyed | Secret deleted per policy | No |

Consumers should fetch secrets via workload identity and read only their permitted secret/version. Avoid binding every job to a "latest" alias if version changes could unexpectedly swap credentials mid-run. When dynamic aliases are used, control who can move the alias, audit changes, and support rolling back distributed versions on error.

After a secret is updated, verify that consumers have loaded the new version. Some services read secrets only at startup; others refresh dynamically. Understand actual behavior to plan restarts or reloads. If a consumer holds credentials in memory, deleting a secret from the store does not automatically purge the copy actively used by the process.

Never log secret values when checking versions. Compare version IDs or safe fingerprints, and run an authentication probe against the resource server to prove the consumer is using the new credential.

## 11. Handling credentials across pipeline layers

Credentials in CI/CD appear across multiple layers, so revocation must account for the dependency chain.

| Layer | Common credentials | Lifecycle controls |
|---|---|---|
| Repository | PAT, deploy key, app installation token | Repository-scoped, expiration, audit, revoke |
| CI control plane | Workflow token, runner registration token, app credential | Short TTL, job permissions, key rotation, and runner revocation |
| Runner | Cloud token, runtime secret, SSH key | Per-job issuance, no workspace persistence, destroy runner after run |
| Dependency registry | Registry token, package publish credential | Read-only for builds, separate write for publish, package-scoped |
| Signing service | KMS/HSM key, signing identity | Per-workload policy, key versioning, signing audit, and disable |
| Artifact registry | Push/pull token, robot account | Separate pull/push, repository-scoped, expiration, and revoke |
| Cloud/environment | STS session, deployment identity, certificate | OIDC, environment-scoped role, TTL, and approval |
| Webhook/integration | Webhook secret, OAuth token | Signature verification, rotate, revoke grants, and monitor events |

Distinguish credentials used to authenticate a runner from credentials received by a job during execution. Revoking a runner registration token does not necessarily revoke cloud tokens previously issued to jobs. Similarly, deleting an app installation does not automatically terminate all downstream sessions or credentials if the target system does not check installation state.

Every access path should have a map: issuer, consumer, resource, permissions, lifetime, cache locations, and revocation actions. This map enables incident response across the full path rather than merely swapping a secret in one spot.

## 12. Automating expiration, rotation, and revocation

Manual processes are easily missed as repositories, runners, and services grow. Automate predictable steps:

- Issue short-lived credentials when a job needs them, never ahead of time.
- Enforce mandatory expirations when creating long-lived credentials.
- Alert ahead of expiration with enough lead time for consumers to migrate.
- Open remediation tickets when credentials lack an owner or are overdue for review.
- Rotate supported static keys on a schedule.
- Revoke credentials when integrations are uninstalled or tasks are decommissioned.
- Detect tokens unused for extended periods and require confirmation of ongoing need.
- Automatically halt jobs or disable credentials when risky events are detected per policy.
- Audit creation, distribution, usage, rotation, and revocation.
- Periodically test that revocation workflows still function.

Automation must include safeguards. For example, do not automatically revoke a production key solely based on a "recently unused" signal if logs could be incomplete or a consumer runs infrequently. Instead, alert, verify dependencies, and execute revocation through an approved process. For confirmed compromised credentials, pre-authorized emergency revocation policies can be used.

Protect the privileges of the automated credential management system itself. A rotation bot with organization-wide secret administration privileges is a high-value asset; limit its scope, audit it, and separate administrative privileges from secret consumption privileges.

## 13. Designing rotation schedules and transition windows

Rotation schedules should be based on credential type and risk. Do not set a single cycle for all keys, nor extend lifetimes simply because replacement processes are not yet automated.

Factors determining schedules:

- Whether the credential can be re-issued automatically or must be created manually.
- Whether the system supports multiple simultaneous keys or only one key.
- Whether all consumers using the key can be identified.
- Consumer deployment and service restart duration.
- Maximum cache or session lifetime.
- Impact if the new key fails or the old key is revoked prematurely.
- Emergency revocation capability if exposure is suspected.

A rotation plan should state:

- Timestamp to create the new credential.
- Maximum duration for consumers to migrate.
- Criteria confirming no consumers remain on the old key.
- Timestamp to revoke the old key.
- Post-revocation monitoring duration.
- Rollback conditions or recovery options.
- Authorized decision-maker in case of failures or incident risk.

Never extend overlap windows indefinitely. If a consumer fails to migrate on time, identify the root cause and make a controlled decision: fix the consumer, grant a time-bounded approved extension, or block the legacy task. Every extension must be recorded as a risk exception.

## 14. Measuring credential lifecycle management effectiveness

Metrics you can use to evaluate effectiveness:

- Percentage of credentials with a documented owner, purpose, scope, and expiration date.
- Number of long-lived credentials lacking justification or overdue for review.
- Percentage of workloads using short-lived tokens or workload identities.
- Number of PATs, SSH keys, or app keys with unknown consumers.
- Percentage of credentials rotated on schedule.
- Mean time from exposure detection to revocation at the issuer.
- Time from revocation until resource servers reject the old credential.
- Percentage of consumers migrated to new secret versions.
- Number of old credentials still in use past the transition deadline.
- Percentage of revocation procedures successfully tested.
- Number of open and overdue overlap or extension exceptions.

Measure both issuer-side processing time and the time until all consumers stop accepting the old credential. A dashboard showing only that a revoke API call succeeded can hide active sessions or caches still working. Conduct periodic tests on safe-scoped test credentials to measure actual effectiveness.

Metrics must not create perverse incentives. For example, a high percentage of credentials with expiration dates is meaningless if all credentials have multi-year lifetimes; frequent rotation does not prove security if old keys are left unrevoked. Evaluate quality based on permissions, lifetimes, detection capability, revocation time, and evidence from consuming systems.

## 15. Example: revoking an exposed deployment credential

Suppose a deployment token with permissions to update production is discovered in a job's logs. The token is stored in a secret manager and used by multiple deployment workflows.

**Initial assessment**

- Identify token ID/version, principal, scope, environment, and lifetime.
- Identify workflows, runners, and services that could have received the token.
- Inspect job logs, cloud audit logs, and the deployment controller for usage.
- Preserve related logs and metadata; do not copy the token value into tickets.

**Containment**

- Revoke the token at the issuer or disable the role/principal if needed.
- Stop running jobs that may hold the token and destroy suspected compromised runners.
- If old sessions could still remain active, terminate sessions or block network access paths to target resources.
- Pause automated deployments within the affected scope until a new identity is ready.

**Recovery**

- Create dedicated deployment identities per environment, preferring OIDC and short-lived credentials.
- Restrict trust policies by repository, workflow, ref, and environment.
- Grant permissions only for the specific resources requiring deployment; do not reuse a token with full cloud account privileges.
- Update workflows, test staging, and verify production approvals.
- Run a legitimate task test and verify the old credential is rejected.

**Verification and closure**

- Check authentication and deployment logs after the revocation timestamp.
- Confirm no consumers are using the old secret version.
- Audit production artifacts and configurations that might have been altered.
- Update inventory, revocation timing, and session termination timing.
- Document root cause and add controls preventing secrets from appearing in logs.

This example demonstrates that revocation is a sequence of actions across issuer, consumer, runner, and target resource. Simply deleting the token from the secret manager does not prove the token has lost validity.

## 16. Common mistakes

- **Using long-lived credentials for short jobs:** increases the window of potential abuse if a token is exposed.
- **Setting expiration without revocation:** fails to address credentials exposed prior to expiration.
- **Rotating while keeping old keys active:** creates multiple valid credentials and expands attack surface.
- **Revoking in the secret manager but not at the issuer:** the old token can still be used directly.
- **Ignoring sessions and caches:** active requests or running jobs continue using the credential after revocation.
- **Sharing one key across multiple consumers:** makes blast radius assessment and selective revocation difficult.
- **Not inventorying dependencies:** replacing credentials breaks jobs or leaves consumers on old keys.
- **Overlap windows with no end date:** old credentials remain active because migration is delayed.
- **Logging credential values for debugging:** creates extra secret copies and increases exposure risk.
- **Assuming short-lived tokens are always safe:** ignores token scope and permissions during their active lifetime.
- **Never testing revocation:** leaves you unaware whether resource servers actually reject old credentials.
- **Uncontrolled automated revocation:** can disrupt systems if dependencies have not been verified.

## 17. Criteria for completing a credential lifecycle loop

A credential can be considered fully managed when:

1. It has a clear identifier, type, issuer, consumer, purpose, and owner.
2. Scope and permissions are restricted by task and resource.
3. Lifetime matches need, prioritizing short-lived issuance per session or job.
4. The credential is stored and distributed through appropriately protected mechanisms.
5. Clear rotation procedures, transition windows, and revocation conditions exist.
6. Revocation occurs at the issuer or authoritative verification system.
7. Sessions, caches, runners, and downstream consumers are accounted for during revocation.
8. Evidence exists that the old credential is rejected after revocation.
9. Audits record issuance, usage, modification, rotation, and revocation without exposing secret values.
10. Exposure response runbooks exist and are tested periodically.
11. Exceptions for long-lived credentials or overlaps have owners, justifications, and expiration dates.
12. The inventory is updated after every lifecycle change.

If consumers or revocation mechanisms are not yet identified, log the gap and restrict usage permissions until verification is complete. Never mark a credential as revoked based solely on deleting its copy from the pipeline.

## 18. Frameworks and reference documents

The following documents support designing and operating credential lifecycles:

- **NIST SP 800-57, Recommendation for Key Management:** principles for cryptographic key lifecycle management.
- **NIST SP 800-63B, Digital Identity Guidelines – Authentication and Authenticator Management:** guidance for managing authenticators and authentication.
- **NIST SP 800-53 Rev. 5:** controls for account management, authentication, authorization, auditing, and revocation.
- **OWASP Secrets Management Cheat Sheet:** guidance on storing, provisioning, rotating, and revoking secrets.
- **OWASP Key Management Cheat Sheet:** cryptographic key management practices.
- **OAuth 2.0 Token Revocation (RFC 7009):** protocol for revoking OAuth tokens.
- **OAuth 2.0 Token Introspection (RFC 7662):** mechanism for checking token status at an authorization server.
- **OpenID Connect Core:** claims and authentication mechanisms based on OpenID Connect.
- **SLSA and CI/CD platform documentation:** guidance on using workload identities and securing the build supply chain.

Standards and platforms exhibit differing revocation behaviors. Check current documentation for both the issuer and resource server, then test using safely scoped credentials. The objective is to know precisely where a credential remains valid, how long it takes to be blocked, and whether that can be proven via audit logs.
