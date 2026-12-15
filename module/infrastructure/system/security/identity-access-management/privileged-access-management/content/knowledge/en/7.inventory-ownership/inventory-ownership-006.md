# Associated Credential

In a Privileged Access Management (PAM) inventory, knowing an account exists is not enough to safely manage its usage. You must know which authentication factor the account uses, where credentials are stored or managed, which services consume them, and who is accountable when rotation or revocation is required.

**Associated credential** in this lesson refers to a credential linked to a defined identity, resource, or usage purpose in the inventory. Depending on the product, fields or objects bearing this name may be implemented differently; what matters is accurately representing relationships and lifecycles rather than merely recording a credential name string.

In the **Inventory and ownership** chapter, this linkage supports managing administrative accounts, service accounts, and sensitive infrastructure identities across inventory, least-privilege granting, JIT/JEA, vault storage where appropriate, rotation, monitoring, and audit evidence collection.

## 1. Distinguishing Identity, Credential, and Privileges

Three concepts often appear together yet serve distinct roles:

| Concept | Question to Answer | Example |
| --- | --- | --- |
| Identity or principal | Who is the system authenticating? | Admin account, service account, service principal, workload identity |
| Credential | Which authentication proof or mechanism is used? | Password, SSH key, certificate with private key usage capability, API key, token |
| Privileges | After authentication, what can the identity do and where? | Restart service, read data, manage policies within a specific scope |

Linking a credential to an account does not automatically grant new privileges to that account. Conversely, a credential for a powerful identity still carries high impact even if the inventory record displays only a simple name.

A user may log into PAM with an individual identity, get approved for a task, and have PAM use the target account's credential to execute the task. The requester, executing identity, and used credential must remain separate to preserve full traceability.

### 1.1. What Data Counts as a Credential

| Type | Components to Manage | Key Distinction |
| --- | --- | --- |
| Account password | Secret and active version at appropriate management location | Username is not the password |
| SSH key | Private key or key-usage mechanism; relationship to accepted public keys | Having only the public key is insufficient to authenticate as the private key holder |
| Authentication certificate | Certificate, certified identity, and where private key operations occur | A public certificate does not mean the private key may be exported |
| API key or client secret | Secret material, key identifier, and usage conditions | Client ID is usually an identifier, not a substitute for client secret |
| Access token or refresh token | Token type, issuer, audience, lifetime, and revocation mechanism | The two token types have different lifecycles and usage capabilities |
| Federated identity or short-lived credential | Trust relationship, issuer, and issuance conditions | Does not necessarily involve a long-lived secret stored in a vault |

Some keys are held in an HSM or hardware mechanism and cannot be exported. Inventory should reference the key and permission to use it, without requiring copying key material just to complete a record.

For workloads using platform-managed identities, the inventory goal is knowing how the workload receives and uses authentication info. Do not create extra static passwords solely because an inventory template has a credential field.

## 2. Modeling Association Relationships

A simple model can be expressed as follows:

```text
Operator --requests task via--> PAM
PAM or workload --uses--> Credential
Credential --authenticates--> Principal
Principal --holds privileges on--> Target resource
Credential --managed at--> Vault / issuing platform / key protection hardware
Owner --accountable for--> Principal and credential usage lifecycle
```

These are distinct relationship types. Someone permitted to request an administrative session is not implicitly permitted to view the target account's password. Someone managing metadata is likewise not implicitly allowed to decrypt secrets or alter principal privileges.

### 2.1. Many-to-Many Relationships

One principal may hold multiple credentials: two API keys during rotation overlap, multiple certificates, or multiple SSH keys. One credential may also be used by multiple consumers, such as two application instances and a scheduled job.

Model separately:

- Which principal the credential authenticates.
- Which resources or services accept the credential.
- Which workloads, applications, or tools actually consume the credential.
- Where the authentication material is managed and its versions.
- Dependent relationships needing updates when the credential changes.

Two servers with identically named local accounts can still be two distinct principals. Do not join credentials solely by username or service name. Appropriate source identifiers, environments, tenants/domains, or target hosts are required.

Multiple accounts accidentally sharing the same password also do not turn them into a single valid shared identity. That is a secret-reuse issue requiring separate evaluation, not a reason to merge inventory records by secret value.

### 2.2. Account Authentication Credentials vs. Management Support Credentials

A PAM workflow may require one credential to log into the target account, another identity to change passwords, or a recovery account when out of sync. These links must explicitly state their purpose.

Do not treat credentials used for rotation or recovery as credentials of the target account itself. They may belong to different principals with stronger privileges. Privilege scopes, owners, and dependencies of each principal must be inventoried.

If every credential depends on a single support account, that account becomes a high-impact single point. Reverse management relationships or circular dependencies must also be identified to prevent losing rotation capability when a credential expires.

## 3. Metadata to Include in Inventory

Inventory records should store linkage and governance metadata; secret material is protected by appropriate dedicated mechanisms.

| Information Category | Suggested Content | Purpose |
| --- | --- | --- |
| Identifier | Internal credential ID, source ID, credential type | Distinguish objects and cross-check across systems |
| Principal | Account ID, tenant/domain, identity type | Identify whom the credential authenticates |
| Scope | Accepting resources, environment, application | Avoid misusing across production and other environments |
| Purpose | Login, runtime, deployment, rotation, or recovery | Distinguish roles of related credentials |
| Management location | Secret reference, key handle, or identity issuer | Locate the exact management store without copying secrets |
| Version | Version ID or corresponding key metadata when available | Trace transition phases |
| Consumers | Workloads, instances, scheduled jobs, operational tools | Assess dependencies and rotation impact |
| Ownership | Accountable owner, operations team, backup contact | Know who decides and who executes |
| Lifecycle | State, expiration, last verified or rotated timestamp | Detect overdue items or incomplete transitions |
| Controls | Retrieval policies, approvals, PAM sessions, and related logs | Control usage and retain evidence |

A logical reference to a secret and a version reference serve different purposes. A consumer may fetch the version marked current or be pinned to a specific version. Inventory must reflect actual usage, because updating the current version in a vault does not guarantee consumers switch over.

Never use passwords, tokens, private keys, or copied ciphertext as identifier fields. Also do not generate password hashes to match credentials in inventory: doing so creates additional sensitive data and introduces offline guessing risks.

## 4. Assigning Ownership to Credential Links

Ownership must reflect real accountability, not merely an email address filled into a form.

| Role | Primary Responsibility |
| --- | --- |
| Identity or service owner | Confirms need to exist, usage scope, and retirement decisions |
| Consuming workload owner | Identifies consumers, secret delivery methods, updates, and post-change verification |
| PAM or vault operations team | Manages storage, issuance, rotation, and evidence per authorization |
| Target system owner | Confirms authentication methods, privileges, and credential invalidation capability |
| Policy governance unit | Defines usage conditions, exceptions, reviews, and separation of duties |

An organization may combine some roles, while keeping clear who decides, who executes, and who verifies. Do not default the record creator into becoming the long-term owner.

Assigning an owner in inventory does not automatically grant secret retrieval access. When owners or operations teams change, vault access, target admin rights, and session request permissions must be reviewed through separate workflows.

For service accounts, maintain an operations team contact and a way to reach the on-call person. When a custodian changes roles, ownership must be handed over without losing history or application dependencies.

If an owner has not yet been confirmed, record a pending-verification status and prioritize by impact. Do not unilaterally delete a running service's credentials solely because the owner field is blank.

## 5. Verifying Whether an Association Is Accurate

A link based solely on a secret name resembling an account name has low confidence. Cross-check multiple sources:

1. **Identity:** which principal the credential was issued or configured for, in which tenant/domain or system.
2. **Authentication target:** which resource or service accepts the credential and via what mechanism.
3. **Management location:** whether the reference points to the right object, environment, and version.
4. **Consumers:** which workloads reference the credential, and whether caching or version pinning exists.
5. **Ownership:** whether the owner confirmed the purpose and dependencies.
6. **Validity:** whether status at the issuer or authentication target matches inventory.

Evidence can be gathered from vault metadata, application reference configs, deployment manifests, pipelines, workload identities, and authorized usage logs. Secret values do not need to be copied into discovery datasets.

If live authentication verification is needed, perform it within authorized scope using minimal operations capable of identifying the exact principal without altering business state. Do not infer a credential holds administrative rights solely because authentication succeeds; post-authentication privileges must be evaluated separately.

### 5.1. Recording Confidence and Missing Data

Distinguish states such as confirmed, inferred from configuration, and unverified. A consumer absent from logs may not have executed during the observation window, or logs may lack full coverage.

Removing a credential from one instance's config also does not prove the entire system stopped using it. Other instances, scheduled jobs, old deployments, or recovery tools may still hold references.

A "last rotated" timestamp is only meaningful when you know which action it reflects. A pipeline updating metadata does not prove the password changed at the target or all consumers received the new version.

### 5.2. Example Association Metadata

The YAML snippet below illustrates an internal model. All identifiers are examples and not the schema of any specific PAM product.

```yaml
credential_id: cred-payments-db-prod-01
principal_ref: principal-svc-payments-db-prod
authentication_method: password
purpose: application-runtime
environment: production
target_ref: database-payments-prod
storage_ref:
  type: vault
  secret_id: secret-payments-db-prod
  version_mode: current
owner_team_ref: team-payments-platform
consumers:
  - workload_ref: payments-api
    delivery_mode: runtime-secret-reference
  - workload_ref: payments-nightly-job
    delivery_mode: deployment-secret-reference
lifecycle_state: active
association_state: confirmed
```

The record contains no passwords. Two consumers receive credentials differently; switching versions may require two separate update workflows. Reference IDs must point to objects with concrete details controlled in the actual inventory.

In a model using short-lived workload identities, records may reference the issuer and issuance policy instead of a vault-style `storage_ref`. Do not insert dummy values into secret fields merely to force all identity types into the same shape.

## 6. Rotating by Dependency Graph

Associated credentials help answer the critical question before rotation: which principals, resources, and consumers will changing this credential affect?

### 6.1. Preparation

Before changing, confirm the owner, authentication method, target update mechanism, all known consumers, scheduled job runtimes, and application health-check capabilities.

Determine whether the target supports multiple simultaneous credentials or only one active credential. Some systems allow overlapping old and new keys during transitions; others immediately invalidate the old credential for new logins as soon as the password changes.

Do not apply a universal order such as "always update vault first" or "always update target first" across all backends. The sequence must fit target capabilities, consumer secret delivery, and out-of-sync recovery plans.

### 6.2. Applying and Switching Consumers

A general flow may include:

1. Create a change plan and record the active credential and version.
2. Create or update the credential via the mechanism supported by the target system.
3. Update the management and distribution store according to the designed sequence.
4. Switch each consumer to the new version, controlling caches, connections, and processes.
5. Verify identity, connectivity, and required business functionality.
6. Revoke the old credential once transition conditions are met.
7. Verify the old credential is no longer accepted for the revoked purpose and update evidence.

These steps may require different coordination across backends. If target and vault lack a shared transaction, maintain transition states, reconciliation mechanisms, and handling when one side succeeds while the other fails.

### 6.3. Do Not Equate Secret Change with Rotation Completion

If an application holds credentials in memory or connection pools, updating the vault does not automatically make it pick up the new secret. A nightly job might only fail on its next run.

Similarly, an already authenticated connection may persist after a password change. For SSH keys, removing a public key from accepted keys does not automatically close open sessions. Revoking tokens or other credentials must likewise rely on actual platform mechanics.

Completion criteria should include consumers switched, valid operations verified, old credentials invalidated as required, and remaining sessions or tokens handled or explicitly managed.

If rollback is needed, do not assume a revoked or potentially compromised old credential can be restored. Issuing another credential, updating consumers again, and continuing reconciliation may be necessary. Decisions must balance service recovery against current security posture.

## 7. Linking to Least Privilege, JIT, and JEA

Permission to view metadata, permission to use a credential, and permission to read secret values should be distinguished. Someone may be allowed to request a service restart without knowing the service account password.

For PAM-brokered sessions, bind the credential to the exact approved principal, resource, and task. Do not allow a test-environment credential to be switched over to production due to matching account names or application tags.

JIT limits how long privileges may be used, while JEA limits actions. If a user can view a long-lived secret during a JIT window, window expiration does not make the user forget the secret or automatically invalidate the secret on the target.

Therefore, determine separately:

- Whether users receive the secret value or PAM executes the task using the credential on their behalf.
- Whether the credential can be used directly outside the managed access path.
- Whether target-side lifetimes and revocation capabilities match access requirements.
- Whether created sessions or tokens outlive JIT grant expiration.

For short-lived tokens, creating manual inventory records per issued token is unnecessary. Instead, manage the issuer, identity, audience, issuance policy, and log correlation mechanisms appropriately. Token values never need to appear in inventory for traceability.

Refresh tokens or credentials used to mint other tokens are critical dependencies. Revoking the issuer does not guarantee all already-issued tokens lose validity immediately; check lifetimes and corresponding evaluation or revocation mechanisms.

## 8. Tracking Association and Revocation States

Inventory states should reflect verification levels rather than operator intent alone. Internal states can be defined such as:

| Illustrative State | Meaning |
| --- | --- |
| Discovered | Evidence of credential or reference exists, insufficient linkage info |
| Association confirmed | Verified principal, purpose, management location, and owner within known scope |
| In use | Active or used per evidence at observation time |
| Transitioning | Versions or consumers currently undergoing rotation |
| Pending revocation verification | Decision to retire exists, insufficient target-side evidence |
| Revocation verified | Invalidation confirmed per defined mechanism and scope |
| End of lifecycle | No longer needed; dependencies, revocation, and records handled |

These are not universal standard states; entry, exit, and evidence criteria must be defined for each state during implementation.

### 8.1. Deleting a Reference Is Not Credential Revocation

Deleting an inventory record does not expire a cloud key or database password. Deleting a secret from a vault also does not necessarily disable authentication material on the target system.

Retirement workflows must identify where the credential is accepted, valid distributions, consumers, sessions, and derived auth material. Transition to revoked only with evidence matching the target mechanism's contract.

If the target system is no longer reachable to verify, maintain an explicit unverified or residual-risk state. Do not treat loss of connectivity as proof that the credential no longer works.

### 8.2. Handling Suspected Compromise

When a credential is suspected compromised, associated credentials quickly identify affected principals, privileges, resources, and consumers. Join this info with logs to evaluate sessions or tokens already created.

The handling sequence may differ from scheduled rotation: incident severity may demand immediate invalidation despite disruption. Authorized parties must decide based on impact, response plans, and recoverability. Inventory supplies the dependency map and evidence for that decision.

Do not merely generate a new secret and forget the old valid one. At the same time, avoid deleting needed evidence when updating links or ending sessions.

## 9. Example: One Credential, Three Consumers

Suppose principal `svc-payment-db` is used to write payment data. The corresponding credential is managed in the vault and consumed by three consumers:

- Two API instances receive the secret at startup.
- One nightly reconciliation job receives the secret from deployment configuration.

If inventory only lists the two API instances, operations may update them successfully, revoke the old password, and assume rotation is complete. The nightly job could later fail because it still uses the old version.

A fuller association record must describe all three consumers, how each receives secrets, whether restarts or redeployments are needed, verification timestamps, and corresponding owners.

Change workflows must consider database capabilities:

- If overlapping transition periods are supported, bound the overlap window and verify invalidation of the old credential.
- If only one active password is allowed, design an update sequence and coordination plan suited to the applications.

Do not extend old credentials indefinitely waiting for a rare job to run. Authorized safe verification checks, scheduled verification, or suitable change windows can be used. While evidence is incomplete, status must reflect an incomplete transition.

If the service owner changes mid-process, the handover must include the plan, per-consumer states, active versions, and revocation decisions. Changing a contact email is insufficient to transfer operational accountability.

## 10. Usage and Change Evidence

For auditing and incident response, correlate events using credential ID or suitable correlation identifiers, never secret values.

A useful evidence chain includes:

- Which user or workload requested credential usage, and via which mechanism.
- Target principal, resource, and approved purpose.
- Credential ID, version, or key identifier appropriate to the mechanism.
- Access decision, timestamp, outcome, and PAM session reference if applicable.
- Who approved, executed, and verified rotation or revocation.
- Update state of each consumer and target-side verification outcomes.

Do not enable debug logging that could capture tokens, passwords, or private keys just to troubleshoot association issues. Internal paths, secret names, and resource structures must also be restricted on a need-to-know basis.

Retain change history for owner, principal, management location, and usage purpose. If a reference switches to a different secret or principal, detect and re-evaluate the association rather than treating it as a routine display-name update.

## 11. Verification and Review Criteria

When building inventory workflows, use the following scenarios to verify how the model behaves. These are implementation test suggestions, not outcomes of a specific system.

| Scenario | Requirement to Meet |
| --- | --- |
| Two identically named accounts in two environments | Do not mismatch principals or secrets |
| One principal with multiple valid keys | Track each credential and usage purpose |
| One secret referenced by multiple workloads | Represent consumers and update procedures |
| Consumer pinned to old version | Do not conclude transitioned solely because current version changed |
| Non-exportable private key exists | Use references and usage rights; never require copying the key |
| Workload uses federation or short-lived tokens | Do not create unnecessary static secrets |
| Owner changes roles | Perform handover and review related administrative privileges |
| Secret deleted while backend still accepts credential | Do not mark revocation complete |
| Collector lacks consumer or target data | Represent limitations and pending-verification state |
| Consumers switched but old sessions persist | Evaluate remaining access per revocation requirements |

Periodic reviews should focus on unconfirmed associations, credentials without valid owners, unknown consumers, old versions still in use, overdue exceptions, and evidence freshness. When calculating coverage rates, clarify whether the denominator is known credentials or the entire discovered scope.

A well-managed associated credential links authentication material to the right identity, target, consumers, management location, and accountability. Those exact relationships enable PAM to perform verifiable rotation and revocation while preventing an inventory reference field from hiding credentials still active outside the workflow.
