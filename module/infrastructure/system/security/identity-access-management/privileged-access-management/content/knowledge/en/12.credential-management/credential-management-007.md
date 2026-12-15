# Credential Dependency in Privileged Credential Management

## 1. What Is Credential Dependency?

**Credential dependency** is a dependency relationship related to issuing, storing, distributing, using, changing, or revoking a credential.

In Privileged Access Management (PAM), a credential rarely exists in isolation. A service account password may be used by three application instances, injected into configurations by a deployment tool, stored by version in a vault, and rotated at the target system by a connector.

For example:

~~~text
Database account
  → has a credential currently accepted by the target.

Application, reconciliation job, and backup tool
  → need that credential to operate.

Vault and deployment pipeline
  → participate in storing or distributing the credential.

Rotation connector
  → needs permissions and connectivity to change the credential.
~~~

If you only change the password and verify login from a test machine, the organization may miss other consumers. A month-end job or standby environment may discover the failure long after the change.

The goal of managing dependencies is knowing **who depends on which credential, through which mechanism, at what time, and what evidence confirms that state**. This forms the foundation for rotation, revocation, least privilege, recovery, and auditing.

## 2. Distinguishing Accounts, Credentials, Versions, and Consumers

| Object | Meaning | Logical example |
|---|---|---|
| Identity or account | Principal recognized by the target system | Payment service account |
| Credential | Means of proving identity | Password, key, or token |
| Credential version | A specific issuance or change | Credential version 12 |
| Managed object in vault | Record storing or referencing the credential | Service's secret object |
| Secret reference | How a consumer locates the object or version | Reference to the managed secret |
| Consumer | Component using the credential or reference | Instance, job, agent, or backup tool |
| Authentication source | Where credential acceptance is decided | Directory, database, or issuer |
| Distributor | Component delivering the credential to consumers | Agent, broker, pipeline, or mount mechanism |
| Lifecycle task | Component creating, changing, checking, or revoking | Rotation connector or revoke job |

One account can have multiple credentials. One credential can be used by multiple consumers. One consumer can also require multiple credentials to complete its work.

Do not equate the number of secret objects with the number of independent credentials. Two vault objects may represent the same centralized account or hold copies of the same underlying credential.

Also distinguish an **updated reference** from the **credential a process is actively using**. A consumer may read a reference once at startup, hold a copy in memory, or continue using previously authenticated connections.

## 3. Types of Dependencies to Manage

### 3.1. Usage Dependency

A consumer needs the credential to authenticate to a resource. This is the most visible direct relationship.

For example, a worker uses a database account to write processing results.

### 3.2. Retrieval and Distribution Dependency

A consumer needs another identity to call the vault, broker, or agent. A pipeline may need secret-reading permission to inject values into a runtime environment.

If the retrieval identity fails, the target credential may still be valid yet the application cannot fetch it. This is a different failure from the target rejecting the password.

### 3.3. Change and Recovery Dependency

A connector needs permission to change credentials or a reconciliation account to recover from desynchronization.

Connector credentials, reconciliation accounts, and connectivity paths also require owners, lifecycles, and privilege limits. They are not exempt from PAM merely because they serve the credential management system.

### 3.4. Configuration and Desired-State Dependency

A deployment tool or controller may maintain configurations containing secret references. If that source still holds an old reference, the next deployment can revert the consumer back to a broken state.

A healthy running configuration does not prove the desired-state configuration is correct.

### 3.5. Trust and Session Dependency

A consumer may need a trust chain, host key, or server verification data to connect securely. This is a related dependency, though not every trust object is a login credential.

Sessions or connection pools have a distinct lifecycle: they can continue operating after a credential has changed. Session dependencies must be documented to assess revocation and post-rotation verification.

| Relationship type | Question to answer |
|---|---|
| Credential usage | Which components authenticate using this credential? |
| Reading secret reference | Where does the consumer fetch information from? |
| Version caching | Which version is the process holding and until when? |
| Distribution | Which component updates the consumer? |
| Rotation or reconciliation | Who has permission to change the credential at the source? |
| Configuration management | Which source can overwrite references or copies? |
| Trust | What does the consumer rely on to verify the target? |
| Session | How long can old authentications persist? |

## 4. Representing Dependencies as a Graph

A graph can use nodes for accounts, credentials, references, consumers, and management components, with labeled relationship edges.

~~~mermaid
flowchart LR
    A["Production application"] -->|Reads reference| R["Secret reference"]
    J["Reconciliation job"] -->|Reads or receives credential| R
    B["Backup tool"] -->|Has copy via separate mechanism| V["Credential version"]
    R -->|Points to| V
    V -->|Accepted for| I["Account at authentication source"]
    A -->|Authenticates to work| T["Target resource"]
    J -->|Authenticates to work| T
    C["Rotation connector"] -->|Changes at source| I
    C -->|Updates managed object| R
    P["Deployment pipeline"] -->|Maintains secret-fetching config| A
    O["Service owner"] -.->|Accountable for| A
    O -.->|Accountable for| J
~~~

Arrow directions represent the labeled relationships, not rotation order. Planning changes requires understanding the mechanism of each edge, not blindly following diagram arrows.

### 4.1. Stable Identifiers

Use identifiers from authoritative management sources for accounts, credential objects, workloads, and targets. Display names, IPs, or paths can change or be reassigned.

For centralized accounts serving multiple targets, preserve the link to the true identity source. Do not model them as multiple independent local passwords merely because multiple endpoints exist.

### 4.2. Distinguishing Confirmed from Suspected Dependencies

A configuration string containing an account name is suggestive evidence, not proof that a consumer is actively using it.

Conversely, having no recent logins does not prove a consumer no longer needs it. It may be an infrequent job or standby environment.

Each relationship should carry evidence status, observation scope, and verification timestamp rather than a permanent `"known"` label.

### 4.3. Do Not Store Secrets to Identify Relationships

Use credential IDs, version IDs, and controlled references. Never use password values as graph keys or metric labels.

Also do not export simple password hashes into catalogs to compare copies. For low-entropy secrets, that data can assist offline attacks. Comparing secret material, if genuinely required, must use a specially designed and protected mechanism.

## 5. Minimum Dependency Record

An illustrative logical structure:

~~~yaml
credential_dependency:
  credential_id: credential-payment-database
  account_source_id: database-identity-source
  account_id: payment-service-account
  target_scope: approved-payment-database-scope
  owner_team: payment-platform

  consumers:
    - consumer_id: payment-api-production
      dependency_type: runtime-authentication
      acquisition_mode: managed-secret-reference
      refresh_behavior: startup-read
      update_method: coordinated-instance-replacement
      evidence_state: confirmed-for-recorded-scope
      verification_reference: verification-042

    - consumer_id: monthly-reconciliation-job
      dependency_type: scheduled-authentication
      acquisition_mode: deployment-injected-reference
      refresh_behavior: read-at-job-start
      evidence_state: requires-scheduled-path-validation

  lifecycle:
    rotation_owner: pam-operations
    consumer_change_owner: payment-platform
    recovery_reference: recovery-plan-017
    completeness_state: bounded-by-recorded-discovery-scope
~~~

This is not product-specific configuration. Values like `refresh_behavior` or `update_method` are descriptions verified in the scenario; they do not magically grant those capabilities to the application.

Real records should add:

- Environment and relevant instances or deployment groups.
- Secret retrieval point and permissions of the retrieving identity.
- Version or version-observation evidence.
- Caches, connection pools, and how new authentications are created.
- Activity schedule, including infrequent consumers.
- Standby or recovery dependencies.
- Success criteria, halt conditions, and error-handling responsibilities.
- Verification timestamp for each relationship.

Do not represent unknown with a value like `cache_ttl=0`. Not knowing cache duration is completely different from having verified that no caching occurs.

## 6. Discovering and Verifying Dependencies

### 6.1. Combining Multiple Evidence Sources

Consider sources fitting the authorized scope of a practical deployment:

| Evidence source | What it can show | Limits |
|---|---|---|
| Service and owner catalogs | Business need, accountability, environment | May be outdated |
| Configs and deployment templates | Distributed references or copies | Does not prove running processes use them |
| Scheduled job configs | Infrequent consumers | Inactive jobs may still exist |
| Vault or broker access logs | Who fetched the secret | One fetch may serve multiple uses |
| Target authentication logs | Principal, source, and usage timestamp | Shared accounts can obscure individual consumers |
| Agents or runtime state | Version and refresh behavior per capabilities | Observation scope may be incomplete |
| Backup and recovery records | Standby consumers or copies | Not always running to observe |

There is no need to collect secret values to prove relationships. Prefer correlatable metadata and references.

### 6.2. Verifying with Owners and Real Execution Paths

Clarify whether consumers need the credential at startup, per request, when opening new connections, or when running a specific job type.

A healthy service may simply be riding an old connection pool. Choose appropriate new-authentication tests that do not cause out-of-scope disruption.

### 6.3. Recording Discovery Scope

A report should state which environments, workload groups, timeframes, and execution paths were observed.

"No other consumers found within the inspected scope" is a different claim from "no other consumers exist anywhere."

If unverified regions remain, record the owner, impact, and handling plan. Do not delete unknowns just to make completion rates look nicer.

## 7. Impact Assessment and Least Privilege

### 7.1. Blast Radius Is Not Just Consumer Count

Impact depends on:

- Effective privileges of the account.
- Value and sensitivity of resources.
- Number of environments or targets sharing the credential.
- Ability to pivot to other privileges or make persistent changes.
- Remaining valid lifetime of the credential.
- Parties able to read or distribute the secret.
- Ability to revoke without disrupting essential services.
- Evidence quality and unknown portions.

A credential with only one consumer that holds infrastructure-wide administrative privileges still carries massive impact.

### 7.2. Dependencies Reveal Opportunities to Reduce Sharing

If unrelated functions share one account, evaluate splitting identities or roles based on need.

The goal is reducing impact upon credential compromise or consumer failure. Splitting must accompany owner, privilege, and lifecycle management; creating extra unmanaged accounts can merely shift difficulty elsewhere.

### 7.3. Separating Usage Rights from Management Rights

A consumer needing to authenticate to a target does not necessarily need rights to change credentials or read another consumer's secrets.

Someone handling dependencies may need JIT privileges for a maintenance task, without holding standing broad administrative rights. JEA limits must be enforced by roles, endpoints, or appropriate mechanisms at the relevant layer.

## 8. Dependency Chains and Bootstrap Cycles

### 8.1. A Consumer May Require Multiple Authentication Steps

~~~text
Workload needs database credential.
  → must call broker.
  → broker must verify workload identity.
  → broker or vault must use required keys and policies.
  → connector may need another identity to create target credentials.
~~~

Mapping consumers only to the final password can miss preconditions required to retrieve or recover the credential.

### 8.2. Dependency Cycles Can Break Recovery

Logical example:

~~~text
Vault needs a directory account to perform a function.
That account's credential exists only in the vault.
The path to retrieve recovery credentials requires the broken directory function.
~~~

Not every cycle in arrows is the same error. Distinguish daily usage, administration, startup, and recovery paths.

However, if a cycle lacks a usable starting point during recovery scenarios, the system may fail to self-recover.

### 8.3. Designing Starting Points and Recovery Paths

Platform workload identity mechanisms, scoped bootstrap credentials, or architecturally independent emergency procedures may be needed.

Define:

- Where initial identity assertions come from.
- Which material or privileges are required before the vault operates.
- Who has access during emergency situations.
- Which failure points the recovery path must be independent of.
- How lifecycle is managed after use.

Do not solve bootstrap cycles by placing a broad, ownerless, unrotated admin password in static configuration.

### 8.4. Graphs Help Detect Issues but Do Not Dictate Ordering Alone

Cycle analysis or connected-component grouping helps pinpoint areas needing investigation. However, a simple topological sort cannot serve as a universal runbook.

Edge types, concurrent credential support, session state, and consumer behavior determine execution steps. A trust dependency may require a different order than a password dependency.

## 9. Preparing Changes Based on Dependencies

Before rotation or revocation, prepare a concrete plan:

1. Identify the credential and actual authentication source.
2. List confirmed consumers alongside unverified areas.
3. Check permissions, owners, and actors able to write to the same object.
4. Determine target capability: multiple concurrent credentials or only one.
5. Define how each consumer refreshes, replaces, or reconnects.
6. Prepare appropriate recovery paths.
7. Select criteria to test new authentication and representative tasks.
8. Define halt, reconciliation, or fallback conditions.
9. Assign consumer-update tasks to accountable owners.
10. Prepare step-by-step evidence.

A plan saying "change the secret then tell teams to update" is insufficient when ordering can cause service outages.

### 9.1. Controlling Concurrent Writers

Actors may include rotation schedulers, pipelines, controllers, administrators, and auto-refresh mechanisms.

Control within the exact scope of the affected credential or account. If a scheduler keeps running while another team updates consumers, the credential may be changed yet again.

Do not pause all credential management out of scope just to simplify one change. If pausing tasks related to privilege or lease revocation, maintain accountability for tracking that portion.

### 9.2. Baselines Must Be Timestamped

Baselines can record references, versions, and observed consumer states without containing plaintext secrets.

Before execution, verify no changes invalidated the baseline. A map confirmed months ago is not sufficient basis for a current rotation.

## 10. Rotation When the Target Supports Multiple Concurrent Credentials

### 10.1. Conditions Must Be Verified

Parallel usage may come from multiple keys, multiple tokens, or other platform mechanisms. Do not assume every account supports two passwords simultaneously.

Know:

- Whether the new credential represents the same account or a different account.
- Whether the new credential's permissions match scope.
- Whether limits exist on credential count or overlap duration.
- How to identify which consumers have switched.
- How to revoke the old credential.
- How to handle sessions created by the old credential.

### 10.2. Reference Cutover Flow

~~~text
Prepare new credential
  → activate and verify at authoritative source
  → store or publish via authorized distribution mechanism
  → migrate each consumer
  → verify new authentication and representative functions
  → handle infrequent and standby consumers
  → revoke old credential per conditions
  → verify final state.
~~~

This is a logical sequence for an overlap-capable model. Exact ordering also depends on issuing and distribution mechanisms.

### 10.3. Limiting the Overlap Window

Keeping the old credential indefinitely to avoid errors defeats the purpose of rotation.

Set milestones, owners, escalation conditions, and handling for un-updated consumers. If extension is required, the decision must reflect residual risk and approved scope.

### 10.4. Splitting Accounts Is Not Always Equivalent to Adding Credentials

Creating a second account for cutover can change owners, permissions, quotas, application behavior, or target policies.

Verify thoroughly before retiring the old account. Do not assume creating a second account automatically resolves all dependencies.

## 11. Rotation When the Target Supports Only One Credential

### 11.1. A Transition Window Must Be Designed

If changing the password at the target immediately invalidates the old password for new logins, the vault and consumers may not update simultaneously.

No single simple order guarantees zero disruption:

~~~text
Change target first:
  Consumers still holding the old credential may fail.

Update consumers first:
  The new credential may not yet be accepted by the target.
~~~

Coordinate according to application capabilities, such as throttling new work intake, updating during change windows, controlled refreshes, or moving to another verified authentication model.

Do not claim zero downtime without supporting mechanisms and evidence.

### 11.2. Checkpointed Sequence

A model may include:

1. Prepare and verify scope data.
2. Put consumers into an appropriate operational state.
3. Apply change at the authentication source.
4. Update managed objects and references per design.
5. Refresh or switch consumers.
6. Test new connections.
7. Test representative tasks.
8. Verify remaining consumers and desired-state configs.
9. Restore normal operational cadence per criteria.

Each step must record what was verified and what may still be running. Operations are not a single cross-system atomic transaction.

### 11.3. Do Not Let Old Connections Mask Failures

During cutover, already authenticated connections may continue processing normally. Health dashboards may stay green while all new connections fail.

Criteria must include fresh authentication or platform-equivalent proof, along with visibility per consumer group.

Do not mass-restart solely to force new connections if doing so expands unplanned impact.

## 12. Refresh, Caching, and Connection Lifecycles

### 12.1. Different Update Models

| Consumer behavior | Impact when credential changes | What to verify |
|---|---|---|
| Read once at startup | Running processes may keep old value | Coordinated replacement or restart method |
| Scheduled refresh | Update latency exists | Time bounds and refresh-failure handling |
| Read on new connection | New connections may receive new version | Underlying cache mechanisms and read permissions |
| Agent distribution | Depends on agent and update path | Version delivered versus version used by consumer |
| Updated mount or file | File content may change without app re-reading | Actual reload behavior |
| Dynamic token or credential | Per-issuance lifecycle | Target TTL, renewal, revocation, and sessions |

Do not infer a refresh occurred merely because a secret object or file content changed.

### 12.2. Caching Can Exist at Multiple Layers

An update may traverse vaults, agents, libraries, applications, and connection pools.

Know which layer stores what data, its bounds, and how to invalidate it. An agent cache TTL does not prove the application is not holding the credential longer.

If data is unknown, record `unknown` and verify. Do not treat desired configuration as proof of runtime behavior.

### 12.3. Infrequent Jobs Need Dedicated Plans

A monthly job may not get an opportunity to authenticate with the new credential during normal monitoring windows.

An authorized representative test path may be needed at change time, or keep a scheduled verification task with clear owner and controls. Never run a full impactful business job solely to test a password.

### 12.4. Standby Environments Remain Dependencies

A standby site, recovery pipeline, or cold-boot config may hold old references or copies.

If un-updated, failures surface only during failover, precisely when operational capacity is constrained. Plans must state clearly whether these paths were checked.

## 13. Tracking Status per Consumer

### 13.1. Do Not Use One Summary Status to Hide Differences

You can track milestones:

~~~text
Relationship discovered.
Owner and need confirmed.
Update method verified.
Reference or distribution data updated.
Process received or refreshed.
New authentication tested.
Representative task meets criteria.
Old access handled within scope.
~~~

Milestones represent distinct pieces of evidence. Some models skip steps or alter ordering, yet they should not collapse into a single `"updated"` checkbox.

### 13.2. Distinguishing Desired vs. Observed Versions

Example:

~~~text
Consumer: payment-worker-group
Desired reference: managed-secret-current
Observed delivery version: version-13
Observed new-authentication evidence: pending
Existing connections: still-active
~~~

This record is not yet enough to state the consumer successfully uses the new credential. It indicates what needs verification next.

### 13.3. Aggregations Must Preserve Scope

"Verified every consumer on the list" does not prove discovery found every consumer.

Reports should separate:

- Progress across the known relationship set.
- Evidence quality and freshness.
- Uninspected areas.
- Exceptions or unowned dependencies.

Do not use a single percentage to replace all four information groups.

## 14. Partial Failures, Timeouts, and Recovery

### 14.1. Classifying Errors by Layer

| Observation | Potential causes to check |
|---|---|
| Cannot call vault | Network, trust, secret-fetching identity, or API permissions |
| Vault returns data, target rejects | Wrong version, wrong account, authentication source, or target state |
| One instance succeeds, another fails | Differing caches, configs, versions, or environments |
| Running app works, restart fails | Old connections masked bootstrap or new-credential errors |
| Scheduled job fails days after rotation | Infrequent dependency or un-updated copy |
| Config fixed, then breaks after deploy | Desired-state source or controller overwrote it |

Do not reset credentials based solely on an unclassified connection error. Server verification errors should not be "fixed" by disabling trust checks.

### 14.2. Timeout Does Not Prove Non-Change

The authentication source may have applied the new credential while the connector missed the response. The vault or consumers may sit on different versions.

Halt uncontrolled retries, retain the request reference, and reconcile before making further changes.

An `unknown` state is operational data requiring handling, not a value to auto-convert into success.

### 14.3. Choosing Rollback vs. Roll Forward by State

If the target and vault match yet a consumer has not updated, completing consumer migration may be better than resetting back to the old credential.

If the old credential is suspected of compromise, reusing it to recover may restore an intrusion path.

Choices must consider migrated consumers, parallel support, desired-state sources, and recovery paths. Restoring an old vault snapshot does not automatically roll back the target credential.

### 14.4. Closing Recovery

Verify the credential is valid, consumers meet operational criteria, permissions are right, tasks are no longer overwriting each other, and configs will not reintroduce old versions.

If unverified consumers remain, keep an owner and active handling status. Do not close merely because one endpoint came back online.

## 15. Dependencies in Revocation and Incident Response

### 15.1. Dependencies Determine Response Scope

When a credential is suspected compromised, know which targets and consumers may be affected. Scope includes not only where the secret is stored, but also where it can be used.

An account shared across apps, backups, and interactive admin makes revocation harder. Dependency maps aid response selection and service coordination, yet must never justify keeping a compromised credential active indefinitely.

### 15.2. Separating Action Layers

| Layer | Handling example | Limits to verify |
|---|---|---|
| Secret-fetching identity | Block workload or principal from calling vault | Already fetched copies may still work |
| Distribution policy | Stop new issuance or renewals | Does not change credential at target |
| Credential at source | Rotate, disable, or revoke | Enforceability depends on credential type |
| Consumer | Migrate to appropriate identity or credential | May require refresh or connection replacement |
| Grant | Remove temporary roles or privileges | Indirect privileges may persist |
| Session | Terminate related connections | Out-of-band sessions may exist |
| Persistent changes | Inspect newly created accounts, keys, or configs | Initial revocation does not reverse all activity |

Correlate actions with identifiers and timestamps. A `revoked` flag in the vault does not prove the target stopped accepting the credential.

### 15.3. Handling Unknown or Uncontrolled Consumers

If it is unknown who holds copies, assess based on where the credential can be used and existing evidence.

Narrowing privileges, changing credentials, restricting access paths, or switching mechanisms may be needed per response decisions. These changes must weigh service impact and recovery capability.

Do not turn "unknown which consumers still use it" into "the credential cannot be revoked." That is a risk and work item that must be governed.

### 15.4. Maps Must Be Updated Post-Incident

Removed consumers, blocked issuance paths, or credentials split into distinct identities must be reflected in the catalog.

Retain history so you know which dependencies existed at the time of an incident. Storing only current state loses the ability to explain the past.

## 16. Auditing and Evidence by Dependency

### 16.1. Evidence Chain

~~~text
Credential and authentication source
  → confirmed consumer relationships
  → scoped change plan
  → change at source
  → managed or distributed version
  → consumer receipt and usage
  → fresh authentication
  → representative functionality
  → old-material revocation and final state.
~~~

Not every deployment has the same log sources. What is needed is the ability to explain each claim within the bounds of real evidence.

### 16.2. Consumer Verification Event

A logical example:

~~~json
{
  "event_type": "consumer_authentication_verified",
  "change_reference": "credential-change-042",
  "credential_id": "credential-payment-database",
  "credential_version_reference": "version-13",
  "consumer_id": "payment-api-production",
  "consumer_scope": "recorded-instance-set",
  "target_id": "payment-database-production",
  "verification_method": "new-authentication-check",
  "evidence_reference": "verification-042",
  "outcome": "passed-for-defined-scope"
}
~~~

The example contains no secret values and is not a real execution result. Systems must record timestamps, executing principals or components, and method limitations.

If the credential version used by the consumer is not directly observed, do not assert `version-13` with certainty by assumption. Document the inference method or retain an unverified state.

### 16.3. Configuration Evidence Differs from Usage Evidence

- A reference in a template proves desired configuration was recorded.
- An agent reporting version receipt proves one distribution step.
- A successful process refresh proves process action within observation scope.
- A fresh authentication and representative task provide usage evidence at the target.

Do not use these levels interchangeably.

### 16.4. Protecting the Dependency Catalog

The graph can reveal system architecture, privileged accounts, and dependency points. Control permissions to view, edit, export, and preserve change history.

Editors must not arbitrarily mark a consumer removed to bypass rotation conditions. Significant changes need owners and appropriate evidence.

## 17. End-to-End Scenario: One Credential with Five Consumer Groups

### 17.1. Context

A service uses a technical account on a production database. Operations wants to rotate the credential and migrate all consumers to a managed distribution mechanism.

After discovery, five groups exist:

| Consumer | Current retrieval method | Critical behavior |
|---|---|---|
| Multi-instance API | Reference read at startup | Old processes do not auto-refresh |
| Background worker | Distributed by agent | Connection library may cache |
| Scheduled reconciliation job | Reads reference at job start | Inactive during deployment hours |
| Backup tool | Separate config copy | Requires integration and permission update |
| Standby environment | Deployment template | May carry old reference on cold start |

Consumers and identifiers are hypothetical to the scenario.

### 17.2. Spotting Issues Beyond Runtime State

The API is running normally, yet that does not prove it can use the new credential. The worker's agent updated, yet it is unknown whether the library invalidated its cache.

The scheduled job and standby environment generated no recent logins. Relying solely on peak-hour logs would miss them.

The backup tool holds a separate copy. Rotating in the vault does not automatically update that copy.

### 17.3. Planning

Assume the authentication source in this scenario supports only one credential for this account. The deployment team does not promise zero-disruption cutover without a supporting guarantee.

The plan defines:

1. Scope of each consumer group and owner.
2. How new tasks are controlled during the change window.
3. Update order at source, vault, and distribution mechanism.
4. How API instances are replaced.
5. How workers refresh and establish new connections.
6. Authorized test paths for the job and backup tool.
7. Updating standby templates.
8. Conditions for reconciliation or recovery upon failure.

Deployment tools are updated at the desired-state configuration source so subsequent deployments do not restore the old reference.

### 17.4. Tracking Partial Outcomes

After rotation, the API and worker pass fresh-authentication checks. Backup updated its reference but has not completed execution-path verification. The reconciliation job lacks adequate evidence.

Accurate reporting is:

~~~text
API: verified within recorded instance scope.
Worker: verified new connection path per documented method.
Backup: distribution updated; usage verification pending.
Reconciliation job: execution-path verification incomplete.
Standby: template updated; bootstrap state requires scheduled check.
~~~

Do not report the entire rotation as dependency-complete solely because the main application is healthy.

### 17.5. If the Job Fails the Next Day

Inspect which reference the job actually fetched, read permissions, distributed version, caches, and authentication source.

If the job's pipeline is found still injecting an old copy, fix that exact source and verify within scope. Do not reset the shared credential back to the old value once other consumers have migrated without assessing impact.

The incident also indicates the map and discovery method need updating. A delayed failure can signal a missing dependency, not merely a bug isolated to the job.

## 18. Acceptance Criteria and Governance Metrics

### 18.1. Acceptance by Claim

| Claim | Required evidence |
|---|---|
| Scope inventoried | List of sources, environments, execution path types, and limits |
| Consumer still has need | Owner confirmation and appropriate evidence |
| Reference updated | Status at the right configuration or distribution source |
| Process received change | Evidence from runtime or update mechanism |
| New credential works | Fresh authentication at the right source via authorized method |
| Consumer operates | Representative task meets criteria |
| Old credential handled | Status at authentication source and related sessions |
| Config does not revert to old | Desired-state config source updated and verified |
| Recovery path remains usable | Evidence across defined scenarios |

Do not demand proving via brute-forcing old credentials if doing so could lock accounts or cause impact. Choose methods matching platform capabilities.

### 18.2. Open Conditions

If infrequent consumers remain untested, you may need a separate verification item with an owner, deadline, and controls.

Overall status must state clearly what passed and what has not. Exceptions must not be hidden inside a generic `success` label.

### 18.3. Useful Metrics

- Credentials with clear owner, authentication source, and privilege scope.
- Consumers with verified owners and update methods.
- Stale or un-evidenced relationships.
- Rotations with sufficient per-consumer verification within scope.
- Time from source change to fresh authentication per consumer group.
- Dependency failures appearing post-rotation.
- Copies or references outside managed mechanisms.
- Bootstrap cycles lacking clear recovery paths.
- Credentials shared across multiple functions or environments.
- Retired consumers still retaining permissions or secret references.

Metric denominators must be explicit. Update rate across known consumers does not prove coverage across all real consumers if discovery is incomplete.

## 19. Maintaining Dependencies Across the System Lifecycle

### 19.1. When Adding a New Consumer

New consumers must be registered with owner, business need, permissions, secret-retrieval method, and update method. Do not wait for a failed rotation to add them to the catalog.

If a new consumer uses a shared credential, assess impact on blast radius and revocation capability. A separate identity may be warranted rather than expanding sharing.

### 19.2. When Changing Architecture

Migrating environments, replacing agents, swapping connection libraries, or moving to a broker can alter refresh behavior.

A relationship keeping the same name whose underlying mechanism changed must be re-verified. Do not preserve old evidence as if all conditions remained unchanged.

### 19.3. When Changing Owners or Retiring a Service

Transfer accountability, review permissions, and determine which consumers actually remain active.

When offboarding, handle accounts, credentials, references, copies, jobs, grants, and standby paths within scope. Deleting a service name from a catalog does not invalidate its dependencies.

### 19.4. Detecting Drift

Drift may be an unregistered new consumer, a pipeline reintroducing a secret copy, expanded roles, or disabled refresh mechanisms.

Compare desired state with operational evidence, classify discrepancies, and update responsibly. Do not blindly delete unknown objects without understanding impact.

## 20. Common Pitfalls and Applied Exercise

### 20.1. Common Pitfalls

| Pitfall | Consequence | Remediation |
|---|---|---|
| Treating one secret object as one independent credential | Misses sharing of the same underlying account | Link to actual identity source and credential |
| Recording only the primary application | Misses jobs, backups, and standby | Multi-source discovery and explicit scope |
| Assuming reference change means consumer uses new secret | Caches or old processes keep using prior version | Verify runtime and fresh authentication |
| Assuming healthy service means rotation succeeded | Old connections mask errors | Test appropriate fresh authentication path |
| Assuming no recent logs means no dependency | Misses infrequent consumers | Verify schedules, owners, and recovery paths |
| Assuming target supports two credentials | Cutover plan cannot execute | Check actual source capabilities |
| Fixing runtime only, skipping templates | Next deploy reintroduces failure | Update desired-state configuration source |
| Retrying rotation after timeout without reconciling | Increases state divergence | Retain request reference and verify before retry |
| Reusing suspected compromised credential for rollback | Restores intrusion path | Choose recovery state based on risk and evidence |
| Deleting vault object to clear errors | Loses references and recovery capability | Handle dependencies before removal |
| Assuming credential change ends all sessions | Old access may remain | Manage sessions and grants separately |
| Using secrets or simple hashes as IDs | Creates additional data leak paths | Use controlled identifiers and metadata |
| Letting one completion percentage hide unknowns | Overstates evidence | Separate progress, freshness, scope, and exceptions |

### 20.2. Exercise

A team manages a technical account used by two applications, a month-end job, and a standby site. The vault rotated the credential successfully. Both applications are still running, so the team wants to close the change. The job has no logs this week; the standby template has not been checked. One application reads the secret only at startup, while the other uses a long-lived connection pool.

Analyze:

1. Why is running status insufficient to prove both applications use the new credential?
2. What else must be known about the job and standby site?
3. Which statuses should be separated in the report?
4. Which configuration sources must be controlled so the error does not return?
5. If the old credential is suspected of compromise, which layers must the revocation plan examine?
6. What evidence is sufficient to close each part within scope?

Analysis guide:

- Old processes or connections can continue even if new authentications will fail.
- You need owners, schedules, secret-retrieval methods, refresh behavior, and bootstrap paths for low-activity consumers.
- Separate reference updates, distribution, runtime receipt, fresh authentication, functionality, and old-access handling.
- Pipelines, templates, controllers, or config sources can reintroduce old references.
- Address secret-retrieval permissions, credential at source, consumers, grants, sessions, and related persistent changes.
- Closure criteria must tie to per-consumer evidence and keep unverified items explicit.

## 21. Key Takeaways

Credential dependency is the web of relationships linking identities, credentials, distribution mechanisms, consumers, and lifecycle tasks. Managing dependencies enables rotation and revocation based on actual scope rather than a bare list of secrets.

Credential changed, reference updated, process received, and fresh authentication succeeded are distinct outcomes. Each outcome requires corresponding evidence.

When evaluating a change, trace the credential from the authentication source through the vault, configs, caches, consumers, sessions, and recovery paths. Always state the verified scope, unknowns, and who owns the next step.
