# Classifying Secrets by Owner, Purpose, and Environment

## Scope and Objectives

CI/CD pipelines often need credentials to fetch private dependencies, read repositories, write artifacts, sign builds, access the cloud, or deploy software. These credentials may exist as tokens, passwords, private keys, certificates, webhook secrets, connection strings, or service-issued authentication credentials. If all secrets are stored together, named ambiguously, or granted to multiple workflows at once, an organization struggles to determine who is responsible, which jobs genuinely need permissions, and which environments are allowed to use them.

This lesson belongs to the **DEVSECOPS_PIPELINE_SECURITY** module and focuses on **classifying secrets by owner, purpose, and environment**. Classification is the foundational step for deciding where a secret is stored, who approves access, how it is provisioned to workloads, its lifetime, review cadence, and revocation procedure. Labeling a secret only has value when the label is tied to enforced policy and audit evidence.

After studying this lesson, learners will be able to:

- Identify the types of secrets used in a CI/CD pipeline.
- Classify sensitivity levels based on permissions, blast radius, and impact of exposure.
- Identify the business owner, technical owner, custodian, and consuming workloads.
- Bind each secret to a specific purpose and the minimum required permissions.
- Separate secrets by environment and trust boundary.
- Build an inventory and metadata without containing secret values.
- Design rules for storage, provisioning, rotation, review, and revocation.
- Verify that workflows only receive the right secret in the right context.

## 1. Why Classify Secrets?

### 1.1. Secrets Are Assets That Grant Access

A secret typically represents permission to perform actions on another system. For example:

- A package registry read token allows downloading private dependencies.
- A registry write token allows publishing artifacts.
- Cloud credentials can create or modify infrastructure resources.
- A private signing key can sign artifacts or metadata.
- An SSH deploy key can access a repository.
- A database password can read or modify data.
- A webhook signing secret helps verify the source sending events.
- Certificates and private keys can authenticate workloads or protect connections.

Therefore, secret classification must examine the actions it permits. Two strings of the same length or format can carry vastly different risks: a read-only token for a test repository's metadata has a small scope; a production release signing key can impact the trust of the entire supply chain.

### 1.2. Consequences of Not Classifying

When secrets lack clear metadata and owners, the following issues commonly arise:

- Not knowing which workflows still use a secret.
- Sharing a single credential across build, publish, and deploy.
- Placing production secrets at the organization scope even though only one job needs them.
- Testing workflows from untrusted pull requests can access credentials.
- Inability to identify who must approve granting or expanding permissions.
- Not knowing when to rotate or when the credential expires.
- Old secrets retaining permissions after an integration is retired.
- Inability to quickly determine which resources are affected during an incident.

Classification turns an opaque secret value into an asset with a clear owner, purpose, scope, lifecycle, and policy.

### 1.3. Distinguishing Secrets from Regular Configuration

Not every environment variable is a secret. Values such as environment names, build modes, public URLs, or check thresholds can be regular configuration. They still require integrity checks, but do not necessarily need to be stored in a secret manager.

A value should be treated as a secret when it can:

- Authenticate or represent a principal.
- Grant access to non-public resources.
- Decrypt data or establish a secure channel.
- Sign or verify content using a private key.
- Alter system state through granted permissions.
- Expose information that the organization needs to protect.

If you are unsure whether a field is a secret, evaluate its ability to access, spoof, decrypt, or alter resources. Do not log sensitive data just to determine its type.

## 2. Required Classification Dimensions

Do not classify solely by secret name or storage location. Each secret must be described across multiple interrelated dimensions.

### 2.1. Sensitivity Level

Sensitivity level reflects the consequences if a secret is exposed, misused, or loses control. A four-tier model can be used:

| Level | Description | Example |
|---|---|---|
| S1 – Restricted | Narrow-scope credentials, development environment, low privileges, and easy to revoke | Token to read a test package |
| S2 – Sensitive | Credentials accessing data or writing non-production resources with notable impact | Staging registry write token, test service credentials |
| S3 – Highly Sensitive | Production credentials or permissions for deploying, releasing, or accessing critical data | Production deploy credential, database credential with write permissions |
| S4 – Critical | Root keys, broadly trusted signing keys, broad administrative privileges, or special recovery credentials | Root signing key, organization administrator credential, break-glass secret |

This is a reference scale. Organizations must adapt the names and criteria to match their data policy, IAM, and actual impact.

A secret is ranked according to the highest reasonable consequence it can cause. Do not downgrade a level just because the credential is rarely used. A production signing key remains S4 if it can sign broadly trusted artifacts, even if used only once per month during a release.

### 2.2. Owner

Every secret needs an owner responsible for its reason for existence and continued use. The owner does not necessarily need to know the secret value; they must be accountable for the business need and permission decisions.

Distinguish the roles:

- **Business owner:** confirms the business purpose, risk level, and whether the secret is still needed.
- **Technical owner:** understands the workload, configuration, access scope, and replacement procedure.
- **Custodian:** manages the secret in the secret manager, HSM, or storage system.
- **Approver:** approves granting permissions or changes according to policy.
- **Consumer/workload owner:** responsible for the job or service receiving the secret.
- **Security/IAM owner:** defines standards, reviews exceptions, and monitors permissions.

One person may wear multiple hats in small teams, but for S3/S4 secrets there should be separation of duties and a backup owner. Do not tie critical secrets to a single individual.

### 2.3. Intended Purpose

The purpose must describe a specific action, not just list a project name. For example:

- Read packages from a private registry.
- Publish artifacts to a release namespace.
- Post check statuses to a repository.
- Sign digests of verified artifacts.
- Deploy a service to staging.
- Deploy a service to production after approval.
- Authenticate webhooks from a specific registry.

Do not reuse one secret for multiple purposes just because workflows belong to the same product. If a token needs to both read dependencies and publish packages, consider splitting it into two credentials with separate permissions.

### 2.4. Environment

The environment indicates where a credential is permitted to be used:

- Local development.
- Development or sandbox.
- Test/QA.
- Staging/pre-production.
- Production.
- Disaster recovery or break-glass.

Environment names must map to actual resources and trust boundaries. A secret labeled production but stored at the all-repositories scope is not automatically isolated from test jobs. Policy must control where it is stored, which principals can read it, and runtime conditions.

### 2.5. Resource and Permission Scope

Specify what the secret can access:

- Which repository or organization.
- Which package or registry namespace.
- Which cloud project, subscription, or account.
- Which cluster, namespace, or service.
- Which database or schema.
- Which APIs and actions.

Do not use a "read-only" label if the credential can actually read secrets, customer data, or sensitive metadata. Document permissions by specific API/action and resource.

### 2.6. Lifetime and Lifecycle

Metadata should state:

- Creation or issuance date.
- Token/certificate expiration if applicable.
- Most recent rotation date.
- Review cycle.
- Expiration date or re-evaluation date.
- Current consumers using it.
- Revocation and post-revocation verification procedure.

Static credentials without an expiration need a rotation cycle and an approved justification. Leaving the expiration field blank effectively means the secret exists indefinitely without oversight.

## 3. Classification by Secret Type

### 3.1. Tokens and API Credentials

Includes access tokens, refresh tokens, personal access tokens, installation tokens, API keys, and service-issued credentials.

Document:

- The principal the token represents.
- Issuer or issuing system.
- Audience if applicable.
- Scope and resource owner.
- Lifetime and revocability.
- Consuming workload/workflow.
- Purpose and environment.
- Rotation procedure.

A short-lived job token is still a secret during its validity window. Do not write tokens to logs, outputs, or artifacts just because they will expire automatically.

### 3.2. Passwords and Connection Strings

Includes database passwords, service accounts, registry credentials, and connection strings containing authentication details.

Classify by the privileges of the target account:

- Read-only test data.
- Write staging data.
- Access production data.
- Administer databases or resources.

Connection strings may contain username, password, host, database, and connection parameters. Do not store the full string in documentation or logs. If the system supports it, separate secret references from endpoint configuration so permissions and rotation can be controlled independently.

### 3.3. Private Keys and Signing Keys

SSH private keys, artifact signing keys, TLS certificate keys, and encryption keys carry impact depending on how they are used.

Specifically distinguish:

- Read-only repository SSH deploy keys.
- SSH keys with write permissions.
- Client certificate private keys.
- Artifact or provenance signing keys.
- Root or intermediate keys of a trust system.
- Data or backup encryption keys.

Release signing keys can impact consumer trust. Prefer HSM/KMS or managed signing services, restrict private key exportability, and only allow workloads to sign digests that have passed policy.

### 3.4. Certificates and Authentication Material

Public certificates are generally not secrets; the accompanying private key is the secret. However, certificates may still require integrity protection and lifecycle management.

The inventory must distinguish:

- Certificate/public chain.
- Private key.
- Passphrase protecting the private key.
- Certificate signing request.
- Trust bundle or root CA.
- Validity period and renewal procedure.

Do not place private keys in the same public store as certificates. Track expiration dates and alert early enough to avoid pipeline or service disruption.

### 3.5. Webhook Secrets and Shared Secrets

Webhook secrets are used to verify request signatures. Each integration should have its own secret or isolated scope when supported by the platform.

Specify:

- Webhook source.
- Receiving endpoint.
- Verifying consumer.
- Signature algorithm/policy.
- Two-sided rotation method.
- Replay protection and deduplication mechanisms.

Do not use the same shared secret across multiple unrelated services. When one endpoint or consumer is compromised, the revocation blast radius is smaller if each integration has its own secret.

### 3.6. Bootstrap, Recovery, and Break-Glass Credentials

Some credentials are used only for system initialization, recovery, or incident handling. They may carry very high privileges and do not appear in normal workflows.

These credentials require:

- A senior owner and a dedicated approver.
- Justification for existence and conditions of use.
- Storage in a specially protected system.
- Multi-party access control where appropriate.
- Auditing of every access and use.
- Rotation after use.
- Periodic testing that the recovery mechanism still works.

Do not place break-glass credentials in shared runner environment variables. Separate them from normal pipeline identities and only grant access under incident procedures.

## 4. Defining Ownership and Accountability

### 4.1. Every Secret Must Have a Clear Owner

Each secret requires at least one technical owner and one owner accountable for the business need. For sensitive secrets, a backup owner is needed to avoid reliance on a single individual.

The owner must confirm:

- Which system or process the secret serves.
- Which consumers need to read it.
- Whether current permissions match the need.
- Which environments are permitted to use it.
- Whether it can be replaced with short-lived credentials or workload identity.
- Who approves permission changes.
- Who is responsible for rotation and revocation.
- When the system is retired, who confirms decommissioning.

If an owner cannot be identified, do not treat the secret as a fully managed asset. Place it on a list for investigation, impact assessment, and access restriction under governance procedures.

### 4.2. Separating Owner, Custodian, and Consumer

These roles serve different objectives:

| Role | Responsibilities | Should Not Have Default Permission To |
|---|---|---|
| Owner | Confirm purpose, scope, environment, and continued need | Read the secret value |
| Custodian | Storage, rotation, backup, and revocation | Unilaterally expand business permissions |
| Consumer owner | Ensure the workload uses the secret at the right step | Administer the entire secret manager |
| Approver | Approve permissions or exceptions | Personally use the approved credential |
| Security/IAM | Define standards, inspect, and audit | Routinely access secret values |

Separating duties reduces the risk of one person requesting, self-granting, using, and self-validating their own permissions.

### 4.3. Handling Owner Changes

When an owner changes teams or leaves the organization:

1. Identify the person or team taking over handover.
2. Verify that the purpose and consumers still exist.
3. Audit secret manager access permissions.
4. Consider rotation if continuous control cannot be proven.
5. Update inventory and alert channels.
6. Revoke the former owner's permissions once no longer needed.

Do not keep a secret simply because a handover recipient has not been found yet. An ownerless secret must be evaluated as a lingering risk.

## 5. Binding Secrets to Purpose and Least Privilege

### 5.1. Each Secret Should Have One Clear Purpose

A credential used for multiple actions increases the blast radius. For example, a token that both reads and writes packages could be exposed in a test job and later used to replace release artifacts.

Prefer separating:

- Registry read token for dependency resolution jobs.
- Registry write token for publish jobs.
- Signing identity for signing services.
- Staging deploy identity for staging.
- Production deploy identity for production.
- SCM read token for checkout when the platform requires a separate credential.

Separating by function allows revoking or replacing one credential without disrupting every stage.

### 5.2. Scoping Permissions by Action

Describe permissions across these dimensions:

- Read/list.
- Create/write.
- Update/replace.
- Delete.
- Sign/attest.
- Deploy/activate.
- Admin/manage permissions.

Do not lump permissions into generic labels like "CI access" or "release access". A secret with permission to publish artifacts does not necessarily need permission to delete packages or administer the registry.

### 5.3. Binding Callers and Workloads

Only the exact intended workload should be allowed to receive the secret. When supported by the platform, policy should constrain:

- Repository or project.
- Workflow identity or path.
- Branch/ref.
- Event type.
- Environment.
- Audience.
- Service account or workload principal.
- Token lifetime.

Do not grant a secret to every job in a repository if only one release job needs it. Do not allow pull requests from forks to receive secrets with write or production access.

### 5.4. Preferring Workload Identity for Cloud Permissions

OIDC/workload identity can allow a job to obtain short-lived credentials without storing long-lived cloud keys. However, trust policies must restrict issuer, audience, subject, repository, workflow, and environment.

Do not merely check whether the token has a valid signature. A token from an unauthorized workflow can still be cryptographically valid. The target system must verify claims and trust conditions before issuing a role.

If static secrets must be used, document the justification, scope, lifetime, rotation owner, and migration plan.

## 6. Classifying and Separating Secrets by Environment

### 6.1. Each Environment Has Its Own Boundary

Credentials for development, test, staging, and production should not be shared. Separating by environment prevents a low-trust job from affecting critical systems.

| Environment | Typical Purpose | Secret Principle |
|---|---|---|
| Local development | Development on personal machines | Use personal or sandbox credentials; avoid copying production secrets |
| Development | Early integration | Narrow permissions, synthetic or non-critical data |
| Test/QA | Functional and security testing | Dedicated credentials, rotatable frequently |
| Staging | Near-production verification | Separated from production, granted only to trusted workflows |
| Production | Live operations | Least privilege, approvals, audit, and short lifetime |
| Recovery | Incident recovery | Stored separately, multi-party control, and special audit |

An environment name alone does not create isolation. Corresponding resources, principals, secret scopes, runners, and policies are required.

### 6.2. Do Not Copy Production Secrets Down to Lower Environments

Copying production passwords or private keys to staging to "mirror production" creates additional copies that can be exposed. If equivalent data is needed, use separate credentials and synthetic or anonymized data.

If a service only works when using the same credential across multiple environments, review the identity design. Create separate principals per environment or use federation mechanisms to keep permissions independent.

### 6.3. Conditional Provisioning of Production Secrets

Production secrets should only be granted when:

- The workflow originates from a trusted source.
- Code and configuration changes have passed review.
- The job runs on an appropriate runner.
- Environment protections and approvals have been satisfied.
- Artifact digests and provenance are valid.
- The principal has deploy permissions on the target resource.
- The credential exists only for the duration needed.

Do not pass production secrets into pull request testing workflows. If deployment logic needs testing, use staging credentials and test resources.

### 6.4. Separating Staging and Production Even Under the Same Provider

Two environments may reside in the same cloud account or registry, yet still require separate roles, namespaces, projects, or resource policies. If a staging credential can write to a production namespace, the environment label does not protect the resource.

Verify effective permissions at the target system. Use separate accounts/projects/subscriptions if appropriate for the architecture and risk level.

### 6.5. Preview Environments and Pull Requests from Forks

Preview environments are often created from branches or pull requests with varying trust levels. Do not grant production secrets or shared credentials to preview environments.

Options include:

- Dedicated sandbox credentials.
- Test data.
- Ephemeral resources.
- Read-only permissions or permissions restricted by namespace.
- Isolated, self-destructing runners.
- TTLs on preview secrets and resources.

If a workflow receives code from a fork, treat the code and configuration as untrusted until review and policy conditions are met. Do not allow events from forks to inherit repository secrets.

## 7. Building a Secret Inventory and Metadata

### 7.1. Metadata Must Suffice for Governance Without Exposing Values

An inventory does not store secret values. It stores information to locate owners, consumers, policies, and lifecycles.

Recommended fields:

| Field | Meaning |
|---|---|
| Secret ID | Identifier containing no secret value |
| Classification | Sensitivity level S1–S4 |
| Owner | Accountable team |
| Custodian | Team managing storage |
| Purpose | Specific business action |
| Environment | Local/dev/test/staging/prod/recovery |
| Principal | Permitted workload or service account |
| Resource scope | Repository, registry, project, or service |
| Permission | Read, write, sign, deploy, or other privileges |
| Storage reference | Path/ID in the secret manager |
| Created/rotated | Creation date and most recent rotation |
| Expiration/review | Expiration date or review date |
| Consumer | Consuming workflow/job/service |
| Status | Active, pending review, deprecated, revoked |
| Revoke procedure | How to revoke and verify |

Do not place tokens, passwords, private keys, or values usable for authentication into descriptions, tags, or custom metadata fields.

### 7.2. Classification Manifest Example

The following example contains only metadata and hypothetical secret references. It contains no secret values:

```yaml
secrets:
  - id: registry-publish-prod
    classification: S3
    owner: team-release-engineering
    custodian: platform-secrets
    purpose: publish-approved-release-artifacts
    environment: production
    principal: release-workflow
    resource_scope:
      registry: packages-prod
      namespace: service-a
    permissions:
      - packages:write
    storage_reference: vault://ci/production/registry-publish
    consumer:
      repository: org/service-a
      workflow: release.yml
      job: publish
    rotation:
      method: short-lived-token
      review_interval_days: 90
    status: active

  - id: registry-read-test
    classification: S1
    owner: team-build-platform
    custodian: platform-secrets
    purpose: resolve-private-test-dependencies
    environment: test
    principal: test-build-workflow
    resource_scope:
      registry: packages-test
      namespace: shared-dependencies
    permissions:
      - packages:read
    storage_reference: vault://ci/test/registry-read
    consumer:
      repository: org/service-a
      workflow: verify.yml
      job: dependency-install
    rotation:
      method: managed
      review_interval_days: 180
    status: active
```

The names, teams, paths, and values in the example are illustrative only. Map them to actual secret managers, IAM, and workflows. A manifest is governance data; enforcement policies must still verify identity and permissions at runtime.

### 7.3. Naming Secrets by Convention

Names should convey purpose and scope without revealing values or sensitive details. One convention could be:

`<system>_<purpose>_<environment>_<scope>`

Examples:

- `REGISTRY_READ_TEST_SHARED`
- `ARTIFACT_PUBLISH_PROD_SERVICE_A`
- `DEPLOY_STAGING_SERVICE_A`
- `WEBHOOK_VERIFY_REGISTRY_X`

Avoid ambiguous names like `TOKEN`, `PASSWORD`, `SECRET1`, or `PROD_KEY`. Do not include personal usernames, passwords, account numbers, or secret data in names.

Naming conventions only aid identification. Do not infer permissions solely from names; check metadata and actual policies.

### 7.4. Checking Inventory Completeness

Periodically find secrets that:

- Have no owner.
- Have no purpose.
- Have an undefined environment.
- Have no consumer.
- Have no review date.
- Have broader permissions than described.
- Are expired yet still referenced.
- Have no remaining consumers yet are still active.
- Have multiple duplicates for the same purpose.
- Are shared between staging and production.

Each record missing metadata needs an assignee and a completion deadline. Do not automatically delete critical secrets simply because inventory information is incomplete; verify consumers and impact before revoking.

## 8. Storage and Provisioning by Classification

### 8.1. Choosing Storage Appropriate to Sensitivity Level

| Level | Appropriate Storage and Controls |
|---|---|
| S1 | CI platform secret manager or narrow-scope vault with audit and rotation |
| S2 | Centralized secret manager, workload-based permissions, managed audit and rotation |
| S3 | Vault/KMS or secret manager with environment-based policies, approvals, and short-lived credentials |
| S4 | HSM/KMS or dedicated key management system, multi-party control, special audit, and recovery procedures |

This is reference guidance; choose solutions based on platform requirements and threat model. Do not store S3/S4 secrets in repository config files, images, artifacts, or shared runner-level variables.

### 8.2. Storage Scope

Secrets may exist at the level of:

- Organization.
- Repository/project.
- Environment.
- Job/workload.
- Secret manager path or namespace.

Choose the narrowest scope that meets the need. A production secret used only in one deployment job should not be granted to every workflow in the organization.

If the platform only offers broad scopes, apply additional policies at the secret manager or broker to restrict principals and context.

### 8.3. Just-in-Time Provisioning

Prefer provisioning secrets close to the time of use:

- The job receives the credential immediately before the privileged operation.
- Tokens have short lifetimes and specific audiences.
- Secrets are not injected into unrelated jobs.
- Credentials are revoked or expire upon completion.
- Do not pass secrets through normal outputs between jobs.
- Runners are cleaned or destroyed after high-privilege jobs.

Provisioning a secret at the start of a pipeline and letting it persist across many steps increases exposure time and the number of processes able to read it.

### 8.4. Passing Secrets into Processes

When the platform requires passing secrets into environment variables or files:

- Provision only to the step that needs them.
- Do not print the environment or command lines containing values.
- Restrict file read permissions and lifetime.
- Delete temporary files during cleanup.
- Do not write secrets to caches or shared workspaces.
- Do not allow unnecessary child processes to inherit credentials.
- Use masking as a log risk-reduction layer, not as the primary protection mechanism.

A malicious process in the same job can read environment variables or secret files. Therefore, only grant secrets to jobs running code and actions trusted to an appropriate degree.

### 8.5. Masking Does Not Replace Access Control

CI platforms can mask registered values in logs, but masking has limits. Secrets can be encoded, split, transformed, or sent over the network. Do not rely on masking to permit untrusted code to access secrets.

The primary control is withholding secrets when unnecessary, limiting permissions, isolating runners, and monitoring access behavior.

## 9. Managing Rotation, Expiration, and Revocation

### 9.1. Risk-Based Rotation Cycles

No single cycle fits every secret. Decide based on:

- Sensitivity level.
- Credential lifetimes supported by the provider.
- Permissions and resource scope.
- Exposure detection capability.
- Usage frequency.
- Automated re-issuance capability.
- Impact if rotation fails.

Short-lived tokens issued automatically may not require periodic manual rotation processes like static private keys. Signing keys or recovery credentials require dedicated, controlled, and tested procedures.

### 9.2. Standard Rotation Procedure

1. Identify the secret, owner, consumers, and scope.
2. Generate a new credential via an approved issuing system.
3. Update the secret manager or reference according to procedure.
4. Run a connectivity check with least privilege.
5. Confirm consumers are using the new credential.
6. Revoke the old credential.
7. Verify the old credential no longer works.
8. Update metadata, rotation date, and audit records.

For systems supporting overlap, two credentials may be maintained during a short transition window. Define when the overlap ends and do not leave the old credential active indefinitely.

### 9.3. Emergency Rotation on Suspected Exposure

When a secret may have been exposed, prioritize preventing further use:

- Revoke or disable the credential at the target system.
- Stop jobs and runners that may still hold the credential.
- Rotate dependent credentials if at risk.
- Inspect audit logs from the possible time of exposure.
- Identify affected resources, artifacts, and environments.
- Issue a replacement credential with a narrow scope.
- Verify the old credential is rejected.
- Preserve evidence and update the inventory.

Do not delay revocation just to finish a graceful rotation if the credential shows signs of abuse. Follow the incident response runbook and prioritize limiting the blast radius.

### 9.4. Handling Expired or Unused Secrets

An expired secret that is still referenced can disrupt pipelines. A secret with no remaining consumers that stays active creates lingering risk.

Monitor:

- Pre-expiration alerts.
- Consumers that have not migrated to the new version.
- Unused secret references.
- Revoked credentials still appearing in configurations.
- Secrets with permissions but no activity for a long period.
- Owners failing to confirm during review cycles.

Before deleting, verify there are no remaining consumers, backups, or dependent workflows. After decommissioning, revoke permissions at the issuing system, remove references, and retain audit records per retention policy.

## 10. Monitoring and Auditing Secret Usage

### 10.1. Events to Record

Record metadata about:

- Principal/workload requesting the secret.
- Secret ID or version ID, without recording the secret value.
- Repository, workflow, job, and run ID.
- Environment and resource scope.
- Timestamps of issuance, read, rotation, or revocation.
- Allow/deny decision and policy version.
- Approver and exception justification.
- Request/correlation ID.
- Usage outcome where safely observable.

Do not write access tokens, passwords, private keys, or secret contents into logs. If a specific credential must be correlated, use an identifier or fingerprint that cannot be used to authenticate.

### 10.2. Anomaly Signals

- A secret read by a workflow or repository not listed in the inventory.
- A production secret requested from a pull request or untrusted runner.
- Sudden spikes in read frequency.
- Credentials used outside expected execution windows.
- Secrets accessed from unfamiliar regions, hosts, or principals.
- A deploy key used for writing when its purpose is checkout only.
- An S4 secret accessed without approval or audit.
- An old credential continuing to be used after rotation.
- One secret having multiple consumers not approved by the owner.

Alerts must contain enough metadata to identify the owner and consumer without disclosing secret values.

### 10.3. Access Recertification

During each review cycle, the owner confirms:

- The secret still serves its declared purpose.
- Consumers and environments remain accurate.
- Scope remains minimal.
- The credential is valid and has appropriate rotation.
- There are no unnecessary duplicates.
- Auditing and alerting are active.
- Whether it can be replaced with short-lived tokens or workload identity.
- Decommission plan if no longer used.

The review outcome must be a decision: retain, reduce permissions, migrate, rotate, suspend, or revoke. Record the reviewer, review date, and evidence.

## 11. Verifying Classification and Access Policies

### 11.1. Risk – Control – Evidence Matrix

| Risk | Control | Verification Method | Passing Evidence |
|---|---|---|---|
| Secret lacks an owner | Inventory mandates an owner | Search for records missing an owner | Has an owner or a revocation plan |
| Secret used for wrong purpose | Purpose and consumer allowlist | Attempt request from another workload | Request is denied |
| Production secret used in staging | Secret separation and environment policy | Attempt to read production secret from staging job | Credential is not received |
| One token used for multiple functions | Credentials separated by purpose | Cross-check scopes and API calls | Each credential has narrow permissions |
| Secret granted to untrusted pull request | Triggers and trust conditions | Run PR from fork in sandbox | Job does not receive secret |
| Secret stored at overly broad scope | Repository/environment scoping | Test out-of-scope principal | Access is denied |
| Old secret remains valid | Rotation and revocation | Test old credential after cutover | Target system rejects it |
| S4 secret accessed without control | HSM/KMS, approval, and audit | Attempt access without approval | No permission to use |
| Inventory contains secret values | Metadata-only policy | Scan manifests and documentation | No secret values present |
| Credential has no consumers | Recertification and decommission | Reconcile inventory with workflows | Revoked or confirmed by owner |

### 11.2. Checking Classification Consistency

Select a sample of secrets at each level and verify:

- Sensitivity level accurately reflects permissions and impact.
- Owner and custodian exist.
- Purpose describes a specific action.
- Environment matches actual resources.
- Consumer matches running workflows/jobs.
- Permissions and scope do not exceed need.
- Storage reference points to an approved store.
- Expiration, rotation, and review dates are valid.
- Audit can trace access events.
- No duplicates exist outside the inventory.

If a secret serves multiple purposes or environments, consider splitting it into multiple credentials rather than attaching multiple labels to one shared value.

### 11.3. Negative Testing in Sandbox

Execute test cases:

- Development job requests a production secret.
- Pull request workflow from a fork requests a registry write credential.
- Staging service account requests production deploy permissions.
- Principal outside the inventory reads a secret.
- Revoked secret is reused.
- Job without approval accesses a signing key.
- Secret reference points to a different environment.
- Workload requests a secret outside its declared purpose.

Passing results are no credential issued, no side effects created, and an audit event recorded. Use dummy secrets or test credentials; do not attempt to read or expose production secret values.

## 12. Common Mistakes

**Classifying solely by name or storage location.** A secret at the repository scope can still have broad production permissions. Evaluate effective permissions and actual resources.

**Using one credential for multiple purposes.** Shared tokens increase the blast radius and are hard to revoke selectively. Split by action and workload.

**Sharing secrets between staging and production.** Low-trust jobs can affect critical environments. Create separate credentials and verify at the target system.

**Failing to assign an owner.** No one is accountable for rotation or deciding whether the secret is still needed. Assign business and technical owners with backups.

**Putting secret values in the inventory.** Governance documentation becomes a second credential store. Store only IDs, metadata, and secret references.

**Assuming masking protects secrets.** Malicious code can encode or exfiltrate data through other channels. Do not grant secrets to untrusted jobs.

**Granting secrets at the organization level for convenience.** Many repositories may receive unneeded permissions. Choose narrow scopes and workload-based policies.

**Not separating read and write tokens.** A dependency-install job may gain publish permissions. Create separate credentials by purpose.

**Not rotating when owners change.** Old privileges may remain on machines or external systems. Hand over, review, and rotate per policy.

**Deleting a secret from the vault but forgetting to revoke at the target.** The credential may still work if copied. Revoke at the issuing system and verify post-revocation.

**Not checking consumers after rotation.** Workflows may continue using the old version or break. Verify cutover and test the old credential.

**Treating expiration dates as a complete lifecycle.** Credentials can be abused before expiration. Require audits, permission reviews, and immediate revocation procedures when risk signs appear.

## 13. Self-Check List

Before introducing a secret into a pipeline or continuing to maintain it, confirm:

- [ ] The secret is classified by sensitivity level and exposure impact.
- [ ] Appropriate business owner, technical owner, and custodian exist.
- [ ] Purpose describes a specific action.
- [ ] Environment and resource scope are clearly defined.
- [ ] Principals/workloads allowed to read the secret are listed.
- [ ] Permissions are only sufficient for the required action.
- [ ] Credentials are separated by purpose when needed.
- [ ] Development, test, staging, and production use separate credentials.
- [ ] Untrusted pull requests do not receive sensitive secrets.
- [ ] S3/S4 secrets have approvals, auditing, and appropriate storage.
- [ ] Inventory contains only metadata and references, not secret values.
- [ ] Secrets are stored in an appropriate secret manager, vault, or HSM/KMS.
- [ ] Credentials are provisioned just-in-time and only to jobs that need them.
- [ ] Expiration, rotation, review date, and revoke procedure exist.
- [ ] Audit records principal, consumer, environment, and secret ID.
- [ ] Alerts exist for anomalous access and ownerless secrets.
- [ ] Out-of-purpose/out-of-environment access has been tested in a sandbox.
- [ ] After rotation, consumers use the new credential and the old credential is rejected.
- [ ] Unused secrets have been revoked at the target system.
- [ ] An incident response procedure exists for compromised credentials.

## Conclusion

Classifying secrets by owner, purpose, and environment helps organizations know why each credential exists, who is accountable, which workloads are permitted to use it, and the impact if exposed. Sensitivity levels guide storage and approval tiers; purpose constrains actions; environment and resource scope constrain reach; owners and custodians maintain the lifecycle; and auditing, rotation, and revocation ensure permissions do not outlive their need. When metadata is managed without storing secret values, and policies are verified at runtime, pipelines can deliver the right secret to the right workload in the right environment with a controllable blast radius.
