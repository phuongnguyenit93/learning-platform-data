# Onboarding an Account into the Vault

## 1. What Does Onboarding Mean in PAM?

Onboarding an account into the vault means bringing an account together with its credential management mechanism under the control scope of a Privileged Access Management (PAM) system. The vault protects the secret, controls who is allowed to use it, and supports credential verification and rotation according to integration capabilities. The onboarding process must also identify the owner, effective privileges on the target system, dependencies, and how to handle credential changes.

Creating a record and saving a new password only completes the storage part. An account is considered managed within the committed scope only when PAM can use the right credential for the right account, enforce access policies, perform approved lifecycle operations, and provide corresponding evidence. If the connector does not yet support rotation, that status must be clearly stated; do not label it as "automatically managed" merely because a password was imported.

In the PAM module, targets may include server administrative accounts, database administrative accounts, service identities, or privileged accounts on sensitive infrastructure. Onboarding helps transition from scattered credentials to controlled usage, combining least privilege, JIT/JEA, session monitoring, and traceability for auditing and incident response.

A typical scenario: a production reporting job is using the database account `svc-reporting-prod`, with the password stored in the configuration of multiple job runners. Putting the password into the vault without addressing copies and dependencies will not resolve the risk. If rotation is enabled immediately, the job may stop running. This lesson uses that scenario to clarify the required steps.

## 2. Distinguishing Accounts, Credentials, and Vault Records

These three objects have different lifecycles:

| Object | Example | What Needs to Be Managed |
|---|---|---|
| Account on the target system | Database account, local account, service principal | Identity ID, status, roles, and effective privileges |
| Credential or authentication method | Password, key pair, certificate, access key | Secret material, version, validity, replacement, and revocation |
| Record in the vault | Object referencing the account and secret versions | Metadata, access policy, verification mechanism, and rotation |

An account may have multiple simultaneously valid credentials, for example two keys used during a transition period. A vault record may also store older versions to support control processes; storing versions does not mean old credentials remain valid on the target system.

Conversely, deleting a secret from the vault does not automatically delete the account, change the password, terminate sessions, or revoke issued tokens. Each effect must have its own enforcement mechanism on the relevant system.

It is necessary to determine where the authority to change a credential resides. For a local account, that may be the host; for a domain account, it is the domain identity management system; for a credential shared across multiple places, the dependency scope may be broader than a single host. Avoid creating multiple independent rotation controllers for the same credential because they may continuously overwrite each other's results.

## 3. Architecture and Trust Boundaries

```mermaid
flowchart LR
    O[Account Owner / Operations Team] --> W[Onboarding Workflow]
    W --> V[Vault and Access Policies]
    V --> C[Connector / Management Agent]
    C --> T[Target System and Account]
    B[Session Broker] --> V
    S[Authenticated Workload] --> V
    B --> T
    S --> T
    W --> E[Evidence Store]
    V --> E
    C --> E
```

The connector is the component that understands the protocol and operations on the target platform: logging in to verify, changing passwords, generating replacement keys, or performing a supported operation. Not all connectors have the same capabilities; confirm the exact capabilities for the account type being brought under management.

The vault often needs an initial way to access in order to verify or change a credential. This is the bootstrap problem. You can use an existing credential handed over through a protected channel, a dedicated management identity, or a platform-supported delegation mechanism. Do not place bootstrap credentials in logs, tickets, command lines, or documentation guides. After completion, narrow or remove bootstrap privileges that are no longer needed.

Boundaries to pay attention to:

- **Between operators and the vault:** permission to create metadata does not necessarily include permission to view secrets, modify policies, or approve usage rights.
- **Between the vault and the connector:** protect the transport channel, service identity, secret access permissions, and connector configuration.
- **Between the connector and the target system:** verify the right host, certificate, or host key; being able to connect does not mean connecting to the right target.
- **Between the vault and consumers:** authenticate the workload or broker, restrict to the exact secret and task; do not use a single shared vault admin token for every application.
- **Between operational systems and evidence:** record sufficient results without putting secrets into recorded content.

The vault's root key store and recovery mechanism belong to the protection design of the vault itself. Do not treat importing a regular administrative account as a solution for decrypting or recovering the vault if the root key is lost.

## 4. Defining Scope and Ownership Before Importing

Every account must be tied to a specific usage purpose. A name like `admin` or `svc-prod` is not enough to decide access rights and rotation policies.

| Information | Questions to Answer |
|---|---|
| Identity | Which account, which identity system does it belong to, and what stable ID distinguishes it? |
| Resources | Which environment, tenant, host, or service cluster actually uses the account? |
| Owner | Which team holds business responsibility and which team holds technical responsibility? |
| Privileges | What privileges currently exist, which ones are actually needed, and which ones should be removed? |
| Usage pattern | Do administrators open sessions, or do workloads access via API, agent, or library? |
| Dependencies | Where do jobs, services, connection pools, scripts, or other systems keep the credential? |
| Lifecycle | Who is authorized to verify, rotate, reconcile synchronization, or disable the account? |
| Recovery | When access is lost, who handles it and via what independent administrative path? |

The account name must be accompanied by the authoritative domain, namespace, or resource. `admin` on two machines is not automatically the same identity. Conversely, the same domain account used across multiple machines should not be treated as multiple independent accounts that can change passwords separately.

There should be a reconciliation key to recognize existing records, based on account type, identity authority, and platform-appropriate account ID. Also account for an account being deleted and recreated with the same name: the same name does not guarantee the identity and privileges remain the same.

If the owner is not yet known or dependencies have not been identified, the account may be recorded under inventory per approved process, but not yet placed under automatic rotation. The incomplete status must be easily recognizable and have an assigned person responsible for resolving it.

## 5. Classifying Accounts and Credentials

Do not apply a single password-change workflow to every object. Classify before selecting connectors and policies.

| Type | Onboarding Approach to Consider | Common Pitfalls |
|---|---|---|
| Personal administrative account | Map to the exact user, control sessions and granted privileges | The vault does not automatically remove standing administrative privileges on the target |
| Shared administrative account | Authenticate users with their own identity before using the target account, link sessions to the actor | Target logs only show the shared account name, so evidence from PAM is required |
| Password-based service account | Inventory all consumers, secret retrieval method, and reload mechanism | Changing the password may cause services or jobs to stop working |
| SSH key | Protect the private key, manage trusted public keys and usage scope | Storing a new private key does not automatically remove old public keys from targets |
| API key or access key | Identify key privileges, ability to create new keys and revoke old keys | Old keys may remain valid after consumers switch to a new key |
| Short-lived certificate or credential | Manage identity, issuance policy, trust, and lifetime | Renewal, revocation, and session termination are different actions |
| Platform-managed credential account | Confirm the supported integration model | Do not manually extract or overwrite a secret that the platform is managing |

For workloads that can authenticate with a platform-backed identity and obtain short-lived credentials, the design should consider that model to reduce static secrets. However, onboarding still requires an owner, privilege scope, issuance policy, logging, and revocation capability. "Not storing static passwords" does not mean there is no longer an identity lifecycle to manage.

## 6. Technical Preflight and Dependencies

### 6.1. Checking Connectivity and Target Authenticity

The connector needs to reach the required management and authentication endpoints over an approved network path. Verify name resolution, ports, protocols, certificate or host key trust, and source access restrictions.

Do not disable certificate verification just to make a test succeed. If the hostname points to the wrong target or the connector connects to a node without authority to change credentials, the result can both cause desynchronization and expose secrets. For clusters or replicated services, understand where changes are written and replication latency before choosing a verification point.

### 6.2. Consumer Inventory

A simple dependency table may include:

| Consumer | How Is the Credential Currently Loaded? | What Needs to Be Done on Change? |
|---|---|---|
| Scheduled reporting job | Reads configuration when the process starts | Switch to retrieving the secret via an approved mechanism; test a new run |
| Continuously running service | Holds credential in memory or connection pool | Identify reload method, opening new connections, and handling old connections |
| Manual operational tool | User enters the password | Switch to brokered sessions or a controlled checkout workflow |
| Maintenance script | Reads a configuration file on the host | Replace how the secret is obtained and remove active copies no longer needed |

The inventory must be based on information confirmed by the system owner and appropriate evidence. Being able to log in with the account on one machine does not prove all consumers have been found. Tasks that run only at month-end or day-end are especially easy to miss.

### 6.3. Operational Conditions

Before the first credential change, agree on the change window, incident responders, functional testing methods, and stop conditions. Determine account lockout policies, limit authentication test attempts, and avoid having multiple connectors repeatedly fail verification concurrently.

The identity with permission to change or reset credentials also needs least privilege and separate management. If reconcile permission is needed to reset the password when the vault value is wrong, specify exactly which accounts it can reset; do not default to using a system-wide administrative account for every task.

Permissions can be separated for record creation, configuration approval, secret usage, rotation, and reconciliation. For sensitive accounts, an appropriate approval workflow prevents one person from both expanding secret-read permissions and using that permission themselves without oversight.

## 7. Importing Accounts and Credentials Under Controlled States

### 7.1. Preparing Metadata

Metadata must be sufficient for identification, policy enforcement, and operations. The following example only illustrates a data contract, not a configuration of a specific product, and contains no secrets:

```yaml
account_ref: acct-reporting-prod-01
identity_authority: db-cluster-reporting-prod
account_name: svc-reporting-prod
account_type: database-service
resource_ref: reporting-db-prod
owner_group: reporting-operations
environment: production
connector_profile: database-password-profile
credential_ref: vault-object-reference
consumer_groups:
  - reporting-jobs
access_policy_ref: workload-read-reporting-secret
rotation_policy_ref: service-account-with-maintenance-window
onboarding_state: IMPORTED_PENDING_VERIFICATION
```

`credential_ref` is an illustrative reference to the protected object; it is not the password value and does not grant access by itself. The calling identity must still be checked for permissions on that object. Environment, group, and resource IDs must be verified server-side when they participate in security decisions.

### 7.2. Secret Handover

Existing secrets must go through a protected import mechanism, limiting authorized personnel and avoiding unnecessary display. Do not put passwords in object names, request reasons, uncontrolled handover CSV files, or API logs. Bulk import tools must also protect temporary data and report errors in a way that does not expose secrets.

Initially, open only the permissions needed to verify and complete onboarding. Do not yet allow all consumers to use the newly imported record and do not enable scheduled rotation until conditions are met. States may follow this business flow:

```text
DISCOVERED
    -> OWNERSHIP_CONFIRMED
    -> IMPORTED_PENDING_VERIFICATION
    -> VERIFIED
    -> ROTATION_VALIDATED
    -> MANAGED
```

This flow is a reference model to distinguish completion levels. If a platform only supports storing and issuing secrets without supporting rotation, a state or exception is needed to clearly state the limitation instead of skipping the step and reporting full management.

### 7.3. Preventing Duplicate Imports and Accidental Overwrites

When receiving the same onboarding request again, the system should return the already-created record or perform a controlled update by reconciliation key. Do not create a new vault account merely because the previous task lost its response. Do not overwrite the credential of an active record without verifying it is truly the same identity and management scope.

## 8. Verifying Imported Credentials

Verification has at least three layers:

1. **Vault:** the management identity can access the right record according to policy, with appropriate logging.
2. **Target system:** the connector uses the stored credential version to authenticate the right account at the authoritative location.
3. **Intended task:** a minimal, authorized test proving the required privilege works without making out-of-scope changes.

A harmless status-read command may suffice for a diagnostic account; a service account requires a functional test tied to its workload. A login test alone does not prove least privilege. Effective privileges still need to be reviewed using the target system's mechanisms.

Verification must follow the path PAM will actually use. If an operator logs in using a credential from their memory while the connector uses a different version in the vault, a manual test does not prove the vault record is right.

When authentication fails, distinguish among network error, wrong target, locked account, missing login privilege, and credential mismatch. Limit retry attempts according to the account lockout policy. Do not immediately jump to resetting the password without identifying the cause and having approved remediation permissions.

## 9. First Credential Rotation

The first rotation both tests the management mechanism and helps eliminate credential values that were distributed prior to PAM onboarding. However, it is an operationally impactful change and must take place when dependencies, execution permissions, and recovery plans are ready.

### 9.1. Distinguishing Verify, Rotate, and Reconcile

| Operation | Purpose | Key Conditions |
|---|---|---|
| Verify | Check whether the credential in the vault still works with the target | Right endpoint, attempt limits, no secret exposure |
| Rotate | Replace the credential according to the defined lifecycle | Permission to change, consumer handling, and verification of the new version |
| Reconcile | Restore synchronization when the vault and target no longer match | Authorized management path, root cause diagnosis, and evidence |

Some platforms allow an account to change its own password using the current value; resetting via a management identity has different privileges and impact levels. Confirm which operation the connector performs, which account types it supports, and whether it affects expiration status or requires a password change at next login.

Do not use reconcile as an infinite reset loop to mask configuration errors. Cases where another system continuously changes the credential must be resolved by unifying lifecycle authority, rather than letting two controllers compete.

### 9.2. When the Platform Allows Two Simultaneously Valid Credentials

Disruption can be reduced by creating a replacement credential with the same required scope, storing it under control, verifying it, migrating consumers, and revoking the old credential after verifying the transition. The overlap window must be bounded; do not let the old credential remain indefinitely while waiting for an ownerless consumer.

For example, a platform allows two active access keys. The process must check the key count limit, privileges of the new key, that all consumers have migrated, ability to revoke the old key, and impact on derived sessions or tokens. Disabling a key does not necessarily terminate all previously issued sessions immediately.

This is a capability of the target platform, not a default property of every password, key, or account. Do not assume two credentials can be applied in parallel if the platform only accepts one value at a time.

### 9.3. When Only One Password Is Active

For a service account with a single password, changes must be coordinated according to the actual capabilities of the connector and application. The following conceptual sequence illustrates control points:

1. Place a management lock on the account, generate an operation ID, and check the current state to prevent two concurrent rotations.
2. Prepare consumers: pause jobs or put systems into appropriate maintenance mode; determine how secrets are reloaded and new connections opened.
3. Generate a new value per target policy and store it in a protected pending state with recovery capability per the vault's mechanism. Do not yet publish this as the active credential.
4. Request the target system to set the new credential using an authorized operation.
5. Verify the new credential from the source stored in the vault, via the appropriate authentication point. Record the result with the operation ID and version ID, without recording the value.
6. Complete the active version transition per the connector mechanism, synchronize consumers or make consumers reload the right version, then run a functional test using a new connection.
7. Resume jobs, verify operation, and handle old credential copies per policy; confirm the next rotation schedule only after all criteria are met.

This is not an algorithm replacing product integration documentation. A connector may use a different sequence and staging mechanism, but the design must explain how recoverable credentials are preserved, pending states are tracked, and confirmation occurs before reporting success.

There is no natural atomic transaction spanning the vault, the target system, and all consumers. If the target changed the password but the response was lost, the outcome is **unknown**, not definitely failed. Reconcile state by operation ID and perform bounded verification. Do not repeatedly generate new passwords or try multiple values to the point of locking out the account.

If the system only stores the new value after changing the target and then encounters a save error, the information needed for access may be lost. Therefore, the management mechanism must have pre-designed recoverability for this failure window. Pending secrets must still be strictly protected; do not use uncontrolled temporary files as a fallback.

### 9.4. Recovery on Failure

When the new credential is valid but consumers are not yet working, you can fix secret loading and complete the transition instead of immediately reverting to the old value. If the credential must be reset via an independent management path, that operation must be authorized, store the right version, and re-verify all affected parts.

Recovery does not mean always restoring the old password. If the old value is suspected of compromise or violated policy, a new controlled credential is required. In all cases, keep the onboarding state incomplete until the vault, target, and consumers have been reconciled. A re-enabled job schedule alone is not enough to prove the change succeeded.

## 10. Transitioning Usage Paths to PAM

### 10.1. Administrators

Users must authenticate with their individual identity and, when policy requires, have MFA or approval before accessing the target account. The broker can retrieve the credential from the vault and open a session without displaying the password. Evidence must link the actual user, shared account, resource, and session.

If business needs require secret checkout, define who can view it, duration, reason, and appropriate post-use credential replacement. Checking in via the UI does not prove the user forgot or deleted their copy of the password. Security impact depends on rotation, revocation, and controls on the target.

### 10.2. Workloads

An application or job needs a bootstrap identity to authenticate to the vault. That identity should only read the exact objects needed and must not by default have permission to list all secrets, modify policies, or rotate other accounts.

Do not move a database password into the vault and then place a long-lived vault admin token in the same old configuration file. Choose a workload authentication mechanism appropriate for the platform, limit permissions, manage lifetimes, and plan how to replace the bootstrap identity. Do not let secrets appear in process arguments, debug logs, or error messages.

Consumers must have deterministic behavior when secrets change or the vault is unavailable: how to reload, allowed cache duration, limits on stored data, and how to handle expired credentials. If caching is used, revocation limits and update latency must be understood. Do not treat a single secret read as permission to use the credential indefinitely.

### 10.3. Least Privilege and JIT/JEA

Permission to read a secret in the vault and account privileges on the target are two different layers. Only allowing a workload to read a password does not make the database account read-only. Roles, object permissions, and administrative rights must be reviewed on the target system itself.

If the system supports JIT, standing privileges can be reduced using time-bound credentials or roles tied to tasks. If applying JEA, command or action restrictions must be enforced by the platform's appropriate mechanism or session control point. Do not infer these restrictions from the name of a vault policy.

Session or credential expiration must be enforced where actual privileges can be blocked. An expired PAM grant whose password remains valid and usable directly does not guarantee access has ended.

## 11. Implementation Example for a Production Reporting Account

Assume `svc-reporting-prod` has read permission on a reporting dataset and is used by two job runners. The target platform only has one active password; jobs can be paused during a change window. The operations team has confirmed both consumers and how they open connections.

| Phase | Action | Evidence to Capture |
|---|---|---|
| Inventory | Identify account, privileges, two job runners, and owner | Dependency list confirmed by the system owner |
| Preparation | Select connector, verify right target and credential change permissions | Connection test, trust, and management permission scope results |
| Import | Create protected secret record, without enabling scheduled rotation yet | Account reference, policy, and import event containing no secret |
| Verification | Use imported version to connect via connector | Authentication of right account, minimal permitted query |
| Consumer migration | Configure both jobs to fetch secret via restricted workload identity | Evidence each job only reads the exact granted object |
| First rotation | Stop jobs, replace credential with recoverable workflow, load new version | Operation ID, credential version, verification and transition results |
| Functional test | Test-run both jobs using new connections | Correct job output, not merely that the process is still running |
| Handover | Remove old active copies within control scope, set schedule and alerts | Acceptance checklist, responsible owner, and check schedule |

A job succeeding on an existing connection does not prove the new password works because many systems do not re-authenticate on every statement. A new connection must be created via the application's mechanism to test the authentication path after rotation.

If a job runs only at month-end, an owner-approved test or a time-bound verification plan is needed; do not wait until the real run to find out it kept the old password. Copies in backup stores must be handled per protection and retention policy; do not delete backup data simply because the secret was moved to the vault.

## 12. Failure Scenarios to Distinguish

| Symptom | Possibilities to Check | Handling in the Onboarding Process |
|---|---|---|
| Vault stores the record but connector cannot log in | Wrong password, wrong account, wrong target, locked account, or no login privilege | Keep unverified state; diagnose before retrying or resetting |
| Authenticates successfully but cannot change credential | Connector lacks privilege, wrong operation, or unsupported account type | Confirm capabilities and delegation scope; do not escalate to broad admin rights by default |
| Target accepts change but vault does not report completion | Lost response, state-write failure, or interrupted process | Reconcile operation ID, pending version, and target state; avoid overlapping rotations |
| Rotation succeeds but service fails | Consumer retains old copy, has not reloaded, or new connection fails | Verify each consumer, handle reload, and functionally test with new connection |
| Credential changed outside PAM workflow | Another administrator, another automation system, or security incident | Alert on drift, verify cause, and reconcile per granted authority |
| Two records manage the same account | Duplicate import or misidentified identity scope | Stop competing rotation mechanisms, reconcile, and unify a single lifecycle authority |
| Account locked during verification | Repeated failed attempts from connector or un-updated consumer | Stop the failing attempt source, fix dependencies, then unlock per approved workflow |
| Owner not found | Missing metadata or organizational change | Do not expand usage rights; assign responsibility and resolution deadline |

Onboarding failures must leave an honest status. Do not report "managed" while a consumer remains unmigrated or when verification only succeeded using a credential outside the vault. If an exception is accepted, document the scope, residual risk, approver, and review deadline.

## 13. Acceptance Criteria

The following checklist can be used to hand over an onboarded account:

- [ ] Identified the exact account, authoritative management location, resource, and environment; checked for potential duplicate records.
- [ ] Business owner, technical point of contact, and list of consumers within management scope exist.
- [ ] Effective privileges on the target have been evaluated against needs; excessive privileges have a clear remediation plan.
- [ ] Secret was imported via a protected channel, with no secret values in metadata or evidence.
- [ ] Permissions to create, use, view secret, rotate, and reconcile are granted according to required roles.
- [ ] Connector verified the right target and successfully used the credential from the vault for an approved test.
- [ ] Rotation capability has been tested within supported scope, or an exception clearly states what is not yet managed.
- [ ] All consumers have been tested per plan, including new connections after credential change.
- [ ] There is a way to identify unknown outcomes, reconcile partial failures, and recover without arbitrary secret guessing.
- [ ] Normal usage paths go through the designed PAM mechanism; exception paths are inventoried and controlled.
- [ ] Unnecessary active copies have been removed or disabled per permissions and policy; old credentials handled appropriately for the credential type.
- [ ] Check schedule, alerts, incident contacts, and operational documentation have been handed over.

Unmet items must be tied to an owner and a deadline. For account types not supporting automatic rotation, the acceptance scope must explicitly state controlled storage and issuance, along with a manual change procedure or approved exception. Do not use the same label to mask differences in control levels.

## 14. Evidence and Post-Onboarding Monitoring

Evidence should allow tracing from an account to import events, verifications, credential changes, secret reads or credential issuances, and consumers. For accounts used in administrative sessions, also link the user identity, approval request if any, and session ID.

Useful fields include account reference, resource ID, operation ID, operation type, actor identity, credential version ID, server-side timestamp, outcome, and reason code. For policy changes, retain history of who changed what and the scope of change. Version IDs help reconcile without recording secret values.

The evidence store must be access-controlled and protected from unauthorized modification or deletion by design. Logs may contain sensitive metadata, so read permissions and retention periods must also be managed. Not logging passwords is insufficient if connector error messages or traces still expose that value.

After handover, monitor signals such as last successful verification, last successful rotation, consecutive failures, overdue credentials, unconfirmed dependencies, and out-of-band drift. Set thresholds based on risk and usage frequency; there is no single fixed rotation cycle suitable for every account.

When a potential credential exposure is detected, response actions must affect the target system and derived privileges that need handling: replace or revoke the credential, inspect related sessions and tokens, update consumers, verify recovery, and preserve evidence. Merely locking read access on the vault record will not invalidate a copy extracted earlier.

Ownership or usage scope may change after onboarding. Re-evaluate when consumers change, connectors change, platforms upgrade, or authentication methods change. When an account is no longer needed, transition to the decommissioning process and handle privileges on the target; do not merely delete the record to make the vault list look tidy.

## 15. Design Exercise

Design an onboarding profile for `svc-reporting-prod` without using real credentials. Output may be tables and diagrams in a learning environment:

1. Identify the account identity, credential management system, required read privileges, owner, and two consumers.
2. Specify which identities are permitted to create records, verify, rotate, reconcile, and use the secret; explain the scope of each permission.
3. Describe a test proving the secret in the vault can log in to the right target and a test proving each job works with a new connection.
4. Draw the first rotation flow, stating where the pending credential is protected, when the target is updated, consumer updates, and acceptance points.
5. Handle the case where the target changed the password but the response was lost. State the retained status, reconciliation method, and actions that must not be blindly repeated.
6. List the evidence to retain and the data that must not be written to logs.

Self-check your design against three scenarios: a missed consumer, an out-of-band reset outside PAM, and a duplicate imported vault record. In each scenario, specify how to detect it, who is responsible, and how to bring the vault, target account, and consumers back to a verified state.

The result must demonstrate both secret protection and the ability to use and change credentials in operations. That is the basis for handing over the account into PAM management with a clear control scope.
