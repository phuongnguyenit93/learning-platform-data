# Cloud Key Rotation

Cloud key rotation is the process of replacing authentication material used to access cloud services, migrating consumers to the new credential, and stopping acceptance of the old credential per the provider's mechanisms. In Privileged Access Management (PAM), this process helps manage access for administrative accounts, services, pipelines, and infrastructure operations tools.

Replacing a key is not merely generating a new string and updating a vault. You must know which principal owns the key, its effective permissions, which workloads use it, when they re-fetch credentials, and which tokens or sessions may persist after the old key is revoked.

This lesson uses "cloud key" in the sense of authentication credentials for cloud access. It is not identical to data encryption keys in KMS or HSM, SSH host keys, or server certificates. Those key types have distinct purposes and lifecycles.

## 1. Objectives and Scope

After this lesson, learners can:

- Classify cloud credentials and determine when long-lived key rotation is needed.
- Inventory owners, principals, permissions, and key consumers.
- Design A-to-B transition when the provider supports multiple active credentials simultaneously.
- Handle single-credential cases, lost responses during key creation, or new keys not yet reaching all consumers.
- Distinguish revoking the source key from revoking derived tokens, sessions, and permissions.
- Build evidence for creation, issuance, migration, and decommissioning of the old key.

Rotation limits how long an old key can continue being used, but it does not reduce the principal's privileges or erase data already accessed. Least privilege, environment separation, JIT, and workload controls must still be enforced separately.

## 2. What Can a Cloud Key Be?

| Credential Form | Typical Components | Points to Note |
|---|---|---|
| Access key for signing API requests | Key ID and corresponding secret | Key ID may be an identifier; secret must never enter logs or docs |
| Service identity private key | Private key, public key or certificate, and key ID | Provider must accept corresponding public material; private key must remain secret |
| Cloud application client secret | Client ID, secret, tenant, or related context | Secret typically requests tokens, distinct from tokens issued afterward |
| Credential bundle | File containing metadata and one or more secret fields | Entire bundle must be protected; do not treat all fields as public info |
| Temporary credentials or tokens | Token, session parameters, lifetime, and scope | May be issued from long-lived keys or workload identity; manage issuer and validity |
| Data keys in KMS | Data protection keys or DEK wrapping keys | Not the cloud-access rotation target focused on in this lesson |

Do not apply one playbook verbatim to all credential types. Disabling a registered private key, rotating a client secret, and revoking an access key may be distinct operations with different limits on key counts, validity windows, and recoverability.

When implementing, verify provider-supported operations for the exact principal and credential type. This lesson does not assume a universal key count limit or revocation API across all clouds.

### Identity and Permissions Do Not Change Automatically When Rotating Keys

If A and B belong to the same principal, B generally still operates within that principal's permission model, possibly with key-specific or auth-method conditions. Creating B does not turn an overly broad admin principal into a narrow one.

Check direct roles, inherited permissions, conditions, trust relationships, and privilege escalation paths. If the goal is reducing scope, separating principals or changing policies may be needed alongside rotation.

## 3. Evaluating Opportunities to Reduce Long-Lived Keys

Before maintaining a static key rotation cadence, evaluate workload identity, federation, or platform-managed identity mechanisms where suitable. These models can avoid distributing a long-lived secret to each application.

Moving to short-lived credentials still requires configuring exact issuer, subject, audience, tenant, and target permissions per supported mechanisms. Overly broad trust relationships can grant unintended workloads the same permissions.

| Scenario | Approach to Evaluate |
|---|---|
| Workload running inside cloud with suitable platform identity | Issue short-lived permissions via workload identity |
| External pipeline with provider-trusted identity proof | Federation or identity exchange under controlled configuration |
| Legacy application supporting only static keys | Store in vault, narrow issuance, and rotate with coordination |
| Human operations tools | Individual identities, time-bounded permissions, and proper PAM flows |
| Emergency or special admin identities | Separate runbooks and controlled usage conditions |

Do not keep static keys in new systems merely because they are easy to copy. Conversely, do not claim long-lived secrets are eliminated if a shared broad-privilege bootstrap key remains in use to request tokens.

## 4. Inventory Before Rotation

### 4.1. Key and Principal Profile

| Group | Required Information |
|---|---|
| Identity | Provider, tenant or platform account, principal ID, key ID if available |
| Owner | Service owning team, operational point of contact, and change approver |
| Environment | Production, staging, development, and resource boundaries |
| Permissions | Roles, policies, conditions, trust relationships, and delegation rights |
| Credential type | Access key, private key, client secret, or bundle |
| Lifecycle | Creation date, expiration, supported concurrent active credentials, current state |
| Authoritative source | Vault reference, version, issuance policy |
| Consumers | Applications, pipelines, agents, jobs, operator machines, and runtime environments |
| Dependencies | Caches, reloads, restarts, run schedules, tokens or sessions minted from key |
| Revocation | How to disable, delete, verify, and known limitations |

Do not place secret values or private keys into inventory tables. Use IDs, version references, and appropriate metadata.

Last-used indicators can aid discovery yet do not prove absolute absence of remaining consumers. Data may lag, omit certain usage paths, or miss infrequently run jobs.

### 4.2. Finding All Consumption Locations

Keys may reside in CI/CD secret stores, environment variables, config files, credential profiles, containers, backup tools, and operator workstations. Determine which location is authoritative, which must migrate, and which must be eliminated.

Inspect SDK or tool credential chains: the highest-priority value may come from an unexpected source. Updating the vault has no effect if the process still reads a higher-precedence stale environment variable.

Distinguish fetching credentials at startup from dynamic fetching, key caching from token caching, and short-lived processes from long-running workers. These differences dictate how consumer migration is verified.

### 4.3. Defining the Management Unit

A principal may appear in multiple configurations or target accounts via trust relationships. Do not build multiple independent rotation processes modifying one key set without coordination.

Conversely, do not merge distinct principals merely because display names match. Bind tenant or platform account, principal ID, and environment to avoid creating or deleting keys in the wrong place.

## 5. Assigning Permissions for the Rotation Service

A rotation service may need permissions to list key metadata, create credentials, change status, or revoke keys within a scope. This is powerful authority: if misused, it can create new access paths for an attacker.

Constrain by principal, platform account, environment, and conditions actually enforced by the provider. Do not assume all credential management APIs share identical resource-scoping capabilities.

Separate consumer issuance rights from key administration rights where appropriate. Workloads needing only to use a key should not be able to create additional keys or strip principal restrictions.

Inspect effective permissions of administrators as well: someone lacking secret read access who can edit vault policies to grant themselves access can still reach the secret. Likewise, permissions to edit cloud policies can alter the scope B receives after creation.

The identity used for rotation also needs its own lifecycle and recovery plan. Avoid circular dependencies where the job must use the exact key being revoked to complete every management step of its own.

## 6. Two-Credential Transition Model

If the provider supports A and B operating concurrently, execute in phases:

```mermaid
flowchart TD
    A[A currently in use] --> PRE[Inventory and check preconditions]
    PRE --> CREATE[Create B for exact principal]
    CREATE --> STORE[Store B securely in staged state]
    STORE --> VERIFY[Verify B and effective privileges]
    VERIFY --> PILOT[Migrate pilot consumer]
    PILOT --> ROLL[Migrate remaining consumers]
    ROLL --> CHECK[Confirm no remaining dependence on A]
    CHECK --> STOP[Stop accepting A per provider mechanism]
    STOP --> OBSERVE[Observe and handle related tokens or sessions]
    OBSERVE --> CLOSE[Delete or retire A per policy]
```

This diagram is a reference flow. Not every provider offers a reversible disabled state prior to deletion; where absent, design the appropriate revocation step.

### 6.1. Creating B and Ingesting the Secret

Bind the task to principal, tenant or platform account, and operation ID before creation. Check current state and provider limits to avoid creating unexpected extra keys.

Some systems display secrets or private material only once. Prepare a protected ingestion channel and store directly into the vault per procedure—never pass manually via chat, tickets, or unmanaged temporary files.

Creating a key at the provider and storing the secret in the vault are usually not an atomic transaction. If the provider created B but the process loses the secret before saving successfully, that value may be unrecoverable.

In that case, identify the new key via reliable evidence and metadata, handle the orphaned key per procedure, and only then recreate if appropriate. Do not arbitrarily delete a key merely because its creation timestamp sits near a failure.

### 6.2. Verifying B Before Broad Issuance

Test that B authenticates the right principal and environment, performs required actions, and does not exceed designed boundaries. Use minimal-impact tests within approved scope.

Do not rely on one command succeeding if the SDK might be picking up another credential or using a token cache. Tests must ensure the auth path truly uses B or a fresh token issued from B under the deployed model.

If config propagation lag exists, test across relevant endpoints and regions within the designed window. Do not assume key creation acknowledgment means every usage path is immediately ready.

### 6.3. Pilot and Consumer Updates

Choose a consumer representative of real usage. Verify fetching the right version, performing the task, and recording secret-free evidence.

After the pilot, migrate in small batches. Track which consumers updated, need reload or restart, cache old tokens, or lack a confirming run.

Do not mark all consumers migrated simply because the vault's `current` pointer points to B. A process holding A in memory or a pipeline using a separate copy may remain unaffected.

### 6.4. Revoking A

Proceed to this step only when mandatory consumers meet criteria and infrequent schedules, standby paths, DR environments, and related admin tasks are accounted for.

Revocation must occur where the key is accepted, not merely deleting A from the vault. If the provider supports disabling and observing before deletion, use that phase per policy.

Retain necessary metadata and audits after ceasing secret storage or issuance. Do not automatically re-enable A if an indeterminate error occurs; evaluate exposure possibility and real root cause.

## 7. When Two Keys Cannot Coexist

If the provider allows only one valid credential or rotation immediately invalidates the old key, an overlapping A-and-B sequence cannot be assumed. Maintenance windows, coordinated consumer updates, or an alternative auth model may be required.

Options to evaluate include:

- Pausing dependent tasks, replacing the credential, and updating consumers in a tested order.
- Controlled migration to a new principal granted equivalent permissions, if architecture and policy permit.
- Using a broker or different identity mechanism to reduce locations needing updates.
- Retaining current architectural limits while explicitly communicating downtime and recovery plans.

Creating a new principal is not merely rotating a key. Reconcile permissions, owners, trust relationships, resource policies, and accountability evidence. Do not grant temporary broad admin rights just to get the new flow working.

If no zero-disruption transition path exists, document it. An operational promise lacking enforcement mechanics makes cutover planning uncontrollable.

## 8. Old Keys and Issued Tokens Have Two Lifecycles

### 8.1. Revoking the Source Key Does Not Revoke All Derived Access

Long-lived keys can request temporary tokens, open sessions, or assume another role. Afterward, tokens or sessions may be validated by separate mechanisms.

Therefore, when disabling A, distinguish:

| Object | Questions to Verify |
|---|---|
| Key A | Does the provider still accept new auth or request signing with A? |
| Tokens issued from A | Do they stay valid until expiration; does the provider support revocation or related constraints? |
| Assumed sessions or roles | By what mechanism can they be ended, restricted, or awaited until expiry? |
| Principal permissions | Do they change independently of the key and how does that affect existing tokens? |
| Already-started tasks | Do they continue running after the key is no longer accepted? |

Handling depends on credential type, target API, and provider. Do not assume changing a client secret or deleting an access key immediately terminates all sessions. Nor assume every provider keeps tokens valid until expiry in all cases.

### 8.2. Proving Token Source Migration

Applications may keep running on cached tokens despite failing to update keys. To verify rotation, observe or test the fresh token issuance path with B using appropriate methods.

Do not force all production consumers to flush caches simultaneously just for testing if that causes outages. Use pilot consumers, representative test scopes, and approved refresh plans.

Keep evidence limits clear: business APIs may see only the token's principal or role, not the source key directly. Where needed, correlate token issuance, workload, and request evidence per provider capabilities.

### 8.3. Rotation Does Not Undo Prior Actions

If A was used to create other principals, add policies, read data, or create resources, revoking A does not undo those actions. Incident response must check remaining changes and access paths.

In PAM, blocking new secret issuance must accompany cloud permission management and privileged action monitoring, not just swapping auth material.

## 9. Coordination and Error Handling

### 9.1. One Task per Key Scope

Schedulers, manual operations, and incident workflows must coordinate so they do not create or delete keys competitively. Use operation IDs, durable state, and appropriate version checks.

If the same principal has multiple keys for different consumers, know which key belongs to which flow. Do not delete a key managed by another process simply because it does not appear in local config.

### 9.2. Retries Must Not Create a New Key Every Time

Lost responses when creating B have two possible outcomes: the provider did not create it, or created it without the client receiving full details. Before creating another, reconcile metadata and evidence via provider-supported mechanisms.

Finding a Key ID does not mean recovering the secret. If the secret appears only once and was not saved securely, the workflow must handle an orphaned credential rather than marking B ready.

Bound retries and classify errors: network, permissions, key-count limits, org policies, formatting, or resource state. Do not infinitely retry a permission error or self-escalate permissions to proceed.

### 9.3. State Table by Failure Point

| Situation | State to Reflect | Handling Approach |
|---|---|---|
| Creating B clearly failed | No new credential confirmed | Fix preconditions or halt per runbook |
| Creating B lost response | Unknown if B exists and secret received | Reconcile before creating another |
| B created but secret unsaved | Key may be orphaned | Restrict use, verify identity, and handle at provider |
| B saved but fails authentication | Not eligible for issuance | Check target, principal, config, and propagation lag |
| Partial consumer migration | Partial completion | Continue migrating or recover by scope; do not revoke A arbitrarily |
| A disabled but a consumer fails | Likely remaining A dependency or other error | Diagnose; do not blindly re-enable A regardless of risk |
| Revoking A lost response | Unknown acceptance state of A | Reconcile provider; do not treat sent command as success |
| A deleted while tokens remain valid | Source key ended; derived access needs ongoing management | Monitor and handle tokens or sessions per provider capabilities |

A generic `failed` state is insufficient if the system already made partial changes. Preserve progress, missing consumers, provider key state, and next steps.

### 9.4. Conditional Rollback

If A remains safe and valid, some cases allow moving consumers back to A within policy limits. Verify actual state; do not merely flip a vault reference and assume all workloads reverted.

If A was deleted, the same value usually cannot be restored. If A is suspected compromised, do not use it for rollback. A new key or another identity via controlled change processes may be needed.

Do not delete B merely because cutover is incomplete while some workloads already use B. Decisions must account for migrated parties and current token issuers.

## 10. Scheduled Rotation vs. Incident Rotation

With scheduled rotation, phased migration and full verification can take priority before revoking A. With suspected compromise, the risk of leaving A active may demand earlier action and accepting authorized disruption.

Incident workflows must specify who coordinates, restriction scope, service recovery methods, and preserved evidence. Do not wait for an infrequent scheduled job if an exposed key creates unacceptable risk.

At the same time, avoid indiscriminate mass revocation when a key serves critical systems without an impact assessment. Base actions on actual usage scope and permission models.

Post-incident, inspect new key creations, policy edits, added trust relationships, and unexpected privileged actions. Rotating a key while overlooking new access paths can leave attacker access intact.

## 11. Illustrative Policy and Audit

### 11.1. A Secret-Free Rotation Record

The following example is an educational data model, not a product import configuration:

```yaml
cloud_key_rotation:
  operation_id: rot-cloud-orders-007
  owner_group: platform-orders
  environment: production
  identity:
    provider_profile_ref: approved-cloud-provider-profile
    tenant_or_account_ref: production-platform-account
    principal_ref: orders-deployment-service
  credential:
    kind: access_key
    current_key_ref: provider-key-reference-a
    staged_secret_ref: vault-version-reference-b
  transition:
    model: overlapping_credentials_if_supported
    pilot_consumer_ref: ci-orders-production
    required_consumers_ref: orders-cloud-credential-consumers
    verification_profile_ref: fresh-authentication-and-scope-check
  retirement:
    provider_action_profile_ref: approved-key-revocation
    issued_session_review_ref: temporary-access-review
  evidence:
    change_ref: CHG-CLOUD-007
    audit_profile_ref: privileged-cloud-credential-lifecycle
```

Readiness must rest on actual actions and evidence. A `staged_secret_ref` does not prove B was accepted by the provider, and a `provider_action_profile_ref` does not prove A was revoked.

### 11.2. Events to Correlate

| Stage | Useful Evidence |
|---|---|
| Initiation | Owner, principal, tenant or account, reason, policy, and operation ID |
| Create B | Executing identity, non-secret key ID if available, timestamp, provider outcome |
| Store and issue | Vault version reference, receiving workloads, policy, and outcome |
| Verification | Check method, effective principal, scope, and outcome |
| Consumer migration | Consumer ID, version or profile, timestamp, and confirmation status |
| Revoke A | Key ID, action, observed outcome, error, or indeterminate state |
| Tokens and sessions | Assessment scope, lifetimes, handling actions, and remaining limits |
| Closure | Criteria met, exceptions, approver, and evidence references |

Do not log secret access keys, private keys, client secrets, bearer tokens, or full responses containing credentials. Key IDs are non-secret in many models yet may still be sensitive metadata requiring restricted access.

Provider request IDs and audit IDs can aid correlation. Do not assume a client-sent correlation header persists across every service.

If consumers use roles or multi-hop token exchange, record relevant identifiers per practical capability. Do not attribute every workload command directly to the application owner's human identity.

## 12. Scenario: Rotating the Orders Pipeline Key

The Orders deployment principal has key A shared by two pipelines and one backup job. The key resides in the vault, yet one pipeline keeps a copy in its own secret store. The provider in this scenario supports creating B to operate alongside A.

### Step 1: Lock Scope

The owner confirms tenant or platform account, principal, and permissions. The backup job is included in the plan rather than looking only at the two deployment pipelines.

The team documents that sharing a principal weakens accountability and evaluates a later separation plan. Current rotation does not solve that by itself.

### Step 2: Create and Verify B

B is created by an appropriately scoped management identity and saved to the vault over a protected channel. The team checks the exact principal and runs a minimal-impact action within approved scope.

The first check succeeds even though B was not loaded properly because the tool used a cached token. The team adjusts the check to verify a fresh authentication from B rather than treating old results as evidence.

### Step 3: Migrate Consumers

The first pipeline uses the new flow, the second pipeline updates its credential source priority, and the backup job is verified suitably for its schedule. The team confirms processes picked up the config and distinguishes old tokens from new issuances.

Merely switching the vault pointer is not used as the sole criterion. The copy of A in the separate secret store is handled per plan so the consumer does not revert to the old path.

### Step 4: Retire A and Assess Sessions

Once criteria pass, the team disables A using this scenario's provider mechanism and observes per plan. A previously issued token remains valid under active mechanisms, so records keep that explicit instead of concluding all access from A disappeared.

The team applies supported token handling or monitors through defined expiration while checking related activity. No fake promise of instant revocation is made when the platform does not provide it.

### Step 5: Close and Hand Over

A is deleted or retired per policy once applicable conditions pass. Metadata and audits are retained, temporary copies handled, and the owner informed of remaining limits.

Records hold references and outcomes only, never A or B. Migrating to workload identities and splitting principals are managed as separate scoped changes.

## 13. Acceptance Testing Matrix

Run tests within approved scope. Do not use destructive actions to prove a key has permissions or was revoked.

| Test Group | Pass Condition |
|---|---|
| Identity | B belongs to right provider, tenant or account, principal, and environment |
| Secret storage | Secret ingested intact and issued only to right consumers |
| Fresh auth | Test genuinely uses B or newly issued B privileges, unmasked by cache or other sources |
| Permissions | Needed operations permitted; out-of-design scope blocked |
| Consumers | Mandatory groups migrated, including infrequent jobs and relevant standby paths |
| Creation errors | Lost response does not lead to bulk un-reconciled key creation or deletion |
| Provider limits | Exceeded limits or missing overlap capability handled per plan |
| Concurrency | Manual, scheduled, and incident tasks do not collide uncontrollably |
| Revoke A | Provider outcome exists and safety confirmed per supported mechanism |
| Tokens and sessions | Remaining validity scope, revocation ability, and unhandled limits known |
| Rollback | Does not re-enable suspected-compromised key or delete new key while consumers depend on it |
| Audit and logs | Correlates steps without containing secrets or private material |

Deleting A from the vault is an issuance-management step, not a substitute for confirming cloud-side revocation. Conversely, deleting A at the provider does not automatically prove all issued tokens stopped working.

## 14. Metrics and Common Mistakes

Monitor keys lacking owners, nearing expiration, overdue under policy, staged keys unverified, unmigrated consumers, unrevoked old keys, and operations awaiting reconciliation.

Measure completion rates with clear criteria. Successfully creating B while A remains active indefinitely must not count as a completed rotation cycle.

| Mistake | Consequence | Mitigation |
|---|---|---|
| Confusing cloud access keys with KMS keys | Wrong objectives and workflows applied | Classify credential before designing |
| Creating B and keeping A forever | Increases access paths instead of retiring old key | Set criteria and owner for revocation step |
| Checking only last-used timestamp | Can miss infrequent consumers | Combine inventory, schedules, and controlled verification |
| Testing B with tool caching old token | Success does not prove B works | Verify credential source and fresh authentication |
| Creating another key on every retry | Orphaned keys, hitting limits, harder investigation | Reconcile same operation before creating more |
| Deleting source key and treating all sessions ended | Misses derived access | Manage token and session lifecycles separately |
| B shares overly broad principal | Rotation fails to reduce blast radius | Review policies, split identities, and limit resources |
| Rolling back to suspected-compromised key | Restores attacker access path | Use a controlled new approach |

## 15. Design Practice Exercise

Select a legacy workload using a long-lived key and a pipeline capable of federation:

1. Profile principal, owner, permissions, key, and all known consumers.
2. Identify which workloads can reduce or eliminate long-lived keys.
3. Diagram creating B, storing, verifying, piloting, migrating consumers, and revoking A.
4. Describe how to prove tests do not use another credential or cached token.
5. Handle the case where the provider created the key, the secret was not saved, and the response was lost.
6. Plan for when only one credential can be active, stating disruption conditions.
7. Distinguish revoking keys, tokens, sessions, and addressing prior actions.
8. Define completion evidence alongside metrics for lingering old keys.

A design passes when it proves consumers moved to the new authentication path, the old key was retired at the provider, and remaining access was identified. In PAM, cloud key rotation must manage authentication material, identities, and access permission lifecycles together.
