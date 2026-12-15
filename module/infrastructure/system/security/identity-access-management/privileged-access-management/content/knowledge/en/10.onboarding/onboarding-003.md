# Onboarding a Database

## Lesson Objectives

In the **Onboarding** chapter, onboarding a database into **Privileged Access Management (PAM)** is the process of bringing database accounts, credentials, and privileged usage paths under a management mechanism with ownership, policies, and evidence.

The scope includes administrative accounts, service accounts, deployment identities, and emergency access paths on sensitive data infrastructure. The outcome must support privilege inventory, least privilege, JIT/JEA where appropriate, secret storage in the vault, credential rotation, session monitoring, and incident response.

**Creating a record containing a password in the vault is not enough to consider a database onboarded.** You must prove the right account is managed, legitimate tasks continue working, usage paths are controlled, and credentials have a verified lifecycle.

After this lesson, you can:

- Define the targets and scope of a database onboarding effort.
- Distinguish administrative accounts, application accounts, deployment accounts, and emergency accounts.
- Prepare privileges, connectivity, dependencies, and recovery mechanisms before changes.
- Design credential storage, session controls, and rotation suited to the target system.
- Perform phased cutover and define acceptance criteria.
- Retain sufficient evidence to explain management state and investigate incidents.

## 1. What Does "Onboarding a Database" Actually Bring into PAM?

In this lesson, onboarding is not the operation of creating a new database. The objects brought under management are the identities and privileged paths associated with a database system.

A database may have multiple layers:

~~~text
Platform or host
        |
        v
Database instance or cluster
        |
        v
Database and data scope
        |
        v
Schemas, objects, and operations
~~~

Operating system administrative privileges, database service administrative privileges, and data permissions are different layers. Managing an account at one layer does not automatically cover the remaining layers.

Furthermore, identity models differ across database management systems:

- Some systems separate login identities from users within each database.
- A role may be a privilege set, a login principal, or behave differently depending on the platform.
- Authentication may be performed by the database or delegated to an external source.
- Credential change scope may reside at the account, instance, cluster, or identity source.

Therefore, you must map according to the actual model. Do not apply one generic SQL command sequence to every database engine.

### Boundaries to Specify Clearly

| Boundary | Example Questions |
| --- | --- |
| Target system | Is this a test environment or production? |
| Account scope | Which instance, database, or identity source does the account belong to? |
| Privilege scope | Does it have privileges on one schema, an entire database, or the entire platform? |
| Access path | Via broker, DBA tools, applications, or pipelines? |
| Credential lifecycle | Who changes it, where is it changed, and which parties receive the new version? |
| Evidence | Can the original identity be linked to activity on the target? |

## 2. Identifying Account Types Before Choosing Management Approaches

Do not use the same policy for every account.

| Group | Typical Need | Control Direction to Evaluate |
| --- | --- | --- |
| DBA account | Diagnostics, maintenance, administrative changes | Individual identity, approval, broker, task or time restrictions |
| Application account | Continuous connections to perform service functions | Narrow data privileges, controlled secret retrieval, dependency-aware rotation |
| Deployment account | Batch migrations or structural changes | Separated from runtime, restricted scope and time |
| Rotation account | Changing and verifying assigned credentials | Minimum privileges per connector and target system |
| Reconciliation or recovery account | Restoring state when credentials no longer match | Powerful privileges protected separately, controlled usage |
| Emergency account | Recovery when normal access paths are lost | Break-glass procedure, availability testing, post-use review |

An account used simultaneously by applications and operators creates difficulties for rotation, traceability, and revocation. The preferred option is separating by duty if the system and transition plan allow it.

Not every account connecting to a database needs high privileges. Onboarding must go hand in hand with needs assessment, avoiding legitimizing broad administrative rights simply because the account was placed in the vault.

## 3. Defining Responsibilities and Entry Conditions

An onboarding effort needs accountable people for both security and service operations.

| Role | Responsibility |
| --- | --- |
| Service owner | Confirms needs, dependencies, and impact on users |
| Database owner or DBA | Confirms principals, privileges, and target mechanisms |
| PAM/IAM team | Designs policies, vault, identities, and usage flows |
| Application team | Migrates credential retrieval, verifies runtime behavior |
| Platform or network team | Prepares network routes, endpoints, certificates, and recovery capability |
| Change approver | Confirms scope, timing, and residual risk |
| Verifier | Checks acceptance criteria and retains evidence |

Depending on scale, one person may hold multiple roles. Powerful operations such as modifying vault policies, using reset accounts, or changing administrative privileges require an appropriate level of independent control.

### Entry Conditions

Before changing credentials in production, at minimum identify:

1. The exact target system and account.
2. Owner and usage purpose.
3. Current privileges and privileges to retain.
4. Known dependencies along with inventory limitations.
5. How to update, verify, and handle credential failures.
6. Executor, timing, and stop criteria.
7. Suitable recovery access option.
8. How evidence is collected.

If missing information directly impacts recoverability or service continuity, keep the relevant part in a pending state. Do not change the password first and look for using applications afterward.

## 4. Surveying Architecture and Defining Scope

Describe the system sufficiently to avoid modifying the wrong principal or endpoint.

Information needed:

- Database engine and deployment topology.
- Instance, cluster, database, environment, and resource identifiers.
- Endpoints used by applications, DBAs, and the rotation engine.
- Authentication source: internal database, directory, platform, or other mechanism.
- Connection mechanism protecting transport and verifying the server.
- Node roles, access paths, and failover behavior.
- How accounts are stored and synchronized per actual design.
- Audit sources and session correlation capabilities.

### Clusters and Failover

One connection address may represent an entire cluster, while a physical node may change roles after failover. The PAM record must link to the right account and management mechanism within that topology.

Confirm:

- Which endpoint must credential change operations go to?
- Are operations allowed on read-only nodes?
- Are credentials or principals synchronized across nodes, and how?
- After failover, can the connector and broker still find the right target?
- Is there a risk of creating multiple independent PAM records managing the same principal?

Do not assume changing the password on every node is safe. Nor assume changing on one node always automatically propagates to the whole cluster.

### External Authentication

If the database uses an external identity source, the authority to change credentials may lie outside the database. Manage the right source while reviewing privileges mapped into the database.

When static database passwords are not used, PAM must still consider identity acquisition permissions, token or certificate lifecycles, target-side privileges, and traceability.

## 5. Inventorying Accounts, Privileges, and Access Paths

### 5.1. Accurate Identification

Do not use a standalone account name as a unique identifier. The same name can exist across multiple instances or environments while representing different principals.

The inventory should link:

~~~text
Identity source or system
        + instance/cluster/database scope
        + principal ID or native identifier
        + purpose and owner
~~~

If the platform lacks stable IDs, document the limitation and reconciliation rules.

### 5.2. Reviewing Effective Privileges

Evaluate direct privileges, roles, groups, inheritance, object ownership, conditions, and indirect administrative capabilities per the database engine's rules.

Key questions:

- Can the account create or modify other principals?
- Can it grant roles or alter authentication mechanisms?
- Can it modify auditing, backups, or sensitive configurations?
- Does it have privileges outside the database the application actually needs?
- Can it modify jobs or code running under a stronger identity?

Do not look only at a role name to conclude scope. A role named "operator" can still contain very powerful capabilities.

### 5.3. Identifying Current Usage Paths

Must find all of:

- DBA tools and interactive administrative sessions.
- Runtime applications and background workers.
- Scheduled jobs, reporting, synchronization, and maintenance tasks.
- Deployment or migration pipelines.
- Operational scripts and monitoring tools.
- Credentials issued or copied outside intended management paths.

Do not put secret values into the inventory record. Use protected references, version information, and distribution locations instead of copying passwords.

## 6. Application Dependencies Determine the Rotation Plan

For service accounts, understand how the application uses credentials.

| Question | Impact on Onboarding |
| --- | --- |
| Is the secret read at startup or on demand? | May require reloading or restarting after changes |
| Is there a connection pool? | Existing connections and new connections behave differently |
| Is there credential caching? | Old versions may continue existing outside the vault |
| Are there multiple application instances? | All parties must be transitioned and verified |
| Are there rarely run jobs? | Short observation windows may miss dependencies |
| Does the target support multiple concurrent credentials? | Determines whether phased transition is possible |
| How does the application handle auth errors? | Improper retries can cause load or account lockouts |

A successful connection test from a DBA machine does not prove the application will work after rotation.

Nor can you test only a connection pool holding old connections. There must be a way to confirm new connections use the exact new credential per the test plan.

### When Information Is Incomplete

You can proceed with independent parts such as confirming principals, designing policies, or preparing test environments. For unclear dependencies, clearly record the limitation and the accountable person to confirm before the corresponding cutover.

Do not treat "haven't seen any other application" as definitive proof no dependencies remain.

## 7. Designing the Target State with Least Privilege

Onboarding is the right time to separate needs that have been combined.

For example, an administrative account is serving application A, migrations, and DBAs. You can design:

| Identity or Role | Need | Desired Boundaries |
| --- | --- | --- |
| Application A runtime | Read/write data for function A | Only necessary data scope and actions |
| Deployment A | Approved structural changes | Per deployment batch, exact database and workflow |
| Operator | Diagnostics or maintenance | Traceable identity, appropriate tasks and duration |
| Emergency recovery | Recovery in defined scenarios | Activation conditions, separate protection, and post-use review |

This is a description of needs, not a SQL privilege list to be copied verbatim. Specific privileges must be mapped per the database engine.

### JIT and JEA

**JIT** restricts when or for how long privileges are active. Check provisioning, expiration, revocation, and session mechanisms at the target.

**JEA** restricts execution capabilities by task. A "run maintenance script" tool that allows arbitrary script editing can still create broad privileges.

Do not treat a request duration in PAM as proof that all privileges on the database have expired. Credentials, additionally granted roles, and existing sessions may have separate lifecycles.

## 8. Preparing Connectivity and PAM Component Permissions

The logical model typically includes:

~~~mermaid
flowchart TD
    Human[Operator] --> Access[PAM Portal and Policies]
    Access --> Broker[Broker or Approved Access Path]
    App[Application or Pipeline] --> SecretAPI[Identity-Based Credential Retrieval Path]
    SecretAPI --> Vault[Vault]
    Broker --> Vault
    Rotation[Rotation Engine] --> Vault
    Broker --> DB[Database]
    App --> DB
    Rotation --> DB
    Broker --> Audit[Protected Evidence]
    Rotation --> Audit
    DB --> Audit
~~~

Applications may retrieve credentials under control and then connect directly to the database by design. Not every application connection must pass through a human session broker.

### 8.1. Network Connectivity and Target Authentication

Test the connection paths of the broker, rotation engine, and application separately. One working path does not prove the others work.

Server authentication and transport protection must fit the protocol. Do not resolve connection errors by skipping target verification or opening broad access for all sources.

### 8.2. Rotation and Reconciliation Permissions

The connector may change credentials using the account's own password-change capability or another management identity, depending on target capabilities.

Clearly determine:

- Is the old credential needed to change it?
- What is the scope of the permission to reset other accounts?
- Can it be restricted only to assigned accounts?
- When states mismatch, who is permitted to perform reconciliation?
- What evidence records usage of powerful privileges?

Do not assume a single global administrative account shared across all connectors is required.

### 8.3. Compatibility Checks

Confirm the connector and session path support the authentication mechanism, credential type, password or certificate policy, cluster model, and target behavior.

Successfully opening a connection does not prove full support for rotation, revocation, or session monitoring.

## 9. Creating Records and Policies in PAM

A management record needs enough information to operate without guessing again:

- Principal and target system identifiers.
- Environment, scope, and usage purpose.
- Owner along with dependencies.
- Authentication mechanism and credential reference.
- Permitted usage method: retrieval, broker, or other mechanism.
- Who can request, approve, view secrets, or modify policies.
- Rotation, verification, and error-handling mechanisms.
- Session, evidence, and emergency access policies.

Permission to request a session does not necessarily include permission to view the password. Vault operational rights should also not automatically allow using every database account.

### Illustrative Profile

This is a **design description, not a runnable configuration for a specific product**. Do not put secret values into the profile.

~~~yaml
onboarding:
  reference: database-a-runtime-example
  owner: application-a-operations
  environment: production

target:
  service_reference: database-a
  principal_reference: application-a-runtime
  authentication_authority: target-database
  cluster_mapping: requires-confirmed-topology

access:
  requester: application-a-workload
  purpose: runtime-data-access
  scope: application-a-required-data
  human_secret_read: not-granted-by-this-policy

dependencies:
  - application-a-api
  - application-a-background-worker

credential_lifecycle:
  delivery: approved-secret-retrieval
  rotation_method: supported-target-connector
  uncertain_result: stop-and-reconcile
  acceptance:
    - new-target-authentication-verified
    - required-application-operations-verified
    - old-credential-handling-verified

evidence:
  record_secret_value: false
  correlation:
    - onboarding-reference
    - principal-reference
    - credential-version
    - rotation-operation
~~~

The intent in the profile must be cross-checked against effective permissions. A policy that does not grant secret reading does not prove the user is not granted that right from another policy.

## 10. Initial Credential Intake and Pilot Run

If using an existing credential, bring it into the vault through an approved channel and minimize creating additional copies.

After importing, verify:

1. Right account, right target, and right environment.
2. Credential can be used along the intended path.
3. Retrieval scope in the vault matches policy.
4. Logs contain no secret values.
5. Test operations cause no unplanned impact.

A credential previously shared widely does not become vault-only merely after import. The cutover plan must address those old copies and legacy usage paths.

### Targeted Pilot

There should be a test scope representative enough for the risks needing confirmation:

- Interactive access path if managing DBAs.
- Application tasks if managing runtime accounts.
- Rotation with the same authentication type and required dependencies.
- Behavior when privileges are missing, target is unavailable, or outcomes are unknown.

The test environment must reflect important characteristics. However, running well there does not replace checking production-specific configurations and dependencies.

## 11. Credential Rotation and Target-Side Verification

Rotation is a coordinated process, typically without an atomic transaction across the vault, database, and applications.

A conceptual model:

~~~text
Confirm current state and dependencies
                  |
                  v
Prepare new credential via protected mechanism
                  |
                  v
Apply change at the authoritative location
                  |
                  v
Verify authentication state at target
                  |
                  v
Transition or reload at dependencies
                  |
                  v
Verify legitimate tasks and handle old credential
~~~

The detailed sequence must follow system capabilities. Some places support multi-credential phases; others accept only one password. Do not copy the illustrative sequence as a default procedure on every database.

### Points That Must Be Distinguished

- Target has changed the credential.
- Vault has saved the right version.
- Application has received the new version.
- New connection authenticates successfully.
- Permitted tasks continue working.
- Old credential is no longer valid per objective.
- Old sessions have been handled per policy.

Changing a password does not guarantee every running session immediately terminates. Check database engine behavior and the session management plan.

### Verification Must Go Beyond "Can Log In"

An account may log in yet lack privileges for the actual job. Conversely, an existing connection may continue working, leading operators to think the new version is being used.

Acceptance criteria must cover fresh authentication and approved representative tasks. Testing methods must match impact levels; do not use destructive production data operations merely to test privileges.

## 12. Handling Errors and Unknown States

| Scenario | Risk | Handling Direction |
| --- | --- | --- |
| Connection lost after credential change request | Unknown whether target changed or not | Record unknown state, perform controlled reconciliation |
| Target changed but vault did not record | Secret consumers may receive old value | Protect operation state and verify version |
| Vault has new value but target did not accept | New connections fail | Do not report completion before verifying |
| One application has not reloaded | Outage in part of the service | Stop per criteria, handle dependency |
| Continuous retries with wrong credential | May lock account or cause load | Limit retries, classify errors, and alert |
| Failover changes active endpoint | Connector operates on wrong node or loses target | Check cluster mapping and actual state |
| Two orchestrators manage the same principal | Final credential does not match expectation | Enforce exclusive orchestration and idempotency controls |

Do not handle every error by trying to change the password again. Retries must know state, scope, and safe repeatability of the operation.

### Recovery Plan

The plan must clearly state when to stop, who decides, and how to bring the service back to a controlled operational state.

Depending on the situation, you may need to:

- Complete transitioning the application to the verified credential.
- Use protected reconciliation permissions to bring target and vault to a consistent state.
- Restore integration configuration or connection paths.
- Perform a new approved credential change.

Do not assume rollback always means restoring the old password. If the old credential is suspected of compromise, restoring it may restore an unauthorized access path.

Recovery accounts or paths must be prepared in advance; they should not sit behind the exact component needing recovery.

## 13. Cutover and Handling Legacy Access Paths

Cutover means migrating consumers to the approved model and addressing remaining remnants.

A plan can proceed in batches:

1. Confirm readiness criteria and transition batch scope.
2. Migrate users or workloads to the new path.
3. Check functionality and evidence.
4. Change or revoke old credentials per target mechanism.
5. Clean up old configurations, secret copies, and unneeded privileges.
6. Monitor for a period matching business job cycles.
7. Record exceptions and acceptance decisions.

### For Operators

If policy requires brokered sessions, determine how to restrict out-of-policy direct paths and protect approved emergency paths.

Do not just change the DBA tool icon and consider all access routed through PAM. Check identities, network routes, credentials, and privileges at the target.

### For Applications

Applications may continue connecting directly while retrieving credentials via the new mechanism. Check deployment configuration, secret retrieval permissions, caching, and behavior when the vault is temporarily unavailable.

Do not leave an old password copy in configuration as an indefinite fallback without an explicit decision.

### Emergent Privilege Paths

A privileged user may create new accounts or grants during their permitted window. Review auditing, inventory changes, and revoke capabilities created outside objectives.

Blocking new PAM requests does not automatically revoke every principal, credential, or session created earlier.

## 14. Session Monitoring and Audit Evidence

Databases have distinct characteristics: operations may pass through GUI tools, administrative protocols, drivers, or connection pools. PAM observability depends on access paths and integrations.

Determine accurately what currently exists:

- Request and grant decision evidence.
- Credential retrieval or usage events.
- Broker session metadata.
- Session recordings if supported by the solution.
- Database-side audit logs.
- Privilege, credential, and configuration change events.

Do not assume having a broker gives visibility into every query or data impact.

### Identity Correlation

Evidence must connect:

~~~text
Original identity
      |
      v
Request / decision in PAM
      |
      v
Target account and credential or auth mechanism
      |
      v
Connection session / task at database
      |
      v
Related results and changes
~~~

If multiple people use a shared account, logging only the database account name is insufficient to distinguish the actor. An appropriate correlation mechanism along the session path is needed.

For applications using connection pools and shared accounts, do not infer end users solely from the connection account. Tracing to business users requires corresponding application-layer mechanisms and correlated evidence.

### Protecting Evidence

Logs or session recordings may contain queries, result data, and sensitive information. Restrict viewers, exports, and retention lifecycles.

Do not record passwords, tokens, or private keys in evidence. Use credential IDs, versions, operation IDs, and verification results.

## 15. Layered Acceptance Criteria

An account should only be marked complete per agreed criteria, not on the feeling of "already stored the password."

| Layer | Example Criteria |
| --- | --- |
| Identity and ownership | Right principal, environment, owner, and purpose |
| Privileges | Needed scope confirmed; excess privileges have remediation decision |
| PAM access | Right identity used; out-of-scope identities restricted |
| Database functionality | Fresh authentication and legitimate tasks verified |
| Credential lifecycle | Rotation and error-state handling confirmed |
| Dependencies | In-scope parties migrated and tested |
| Legacy paths | Old credentials, configs, and privileges handled or have exceptions |
| Evidence | Connects request, target account, operations, and outcomes |
| Recovery | Paths and recovery responsibilities match scenarios |
| Handover | Operators know how to use and handle failures |

### Testing Allowances and Boundaries

Confirm both capabilities to retain and desired boundaries:

- Application performs its assigned function.
- Runtime account does not receive administrative privileges beyond its goal.
- Authorized users open the right sessions within scope.
- Out-of-scope identities cannot retrieve credentials via tested paths.
- Rotation does not break legitimate functionality and produces version evidence.
- Unresolved gaps are clearly represented.

Use privilege assessments, configuration checks, or appropriate environments to verify boundaries. There is no need to perform destructive actions to prove they are prohibited.

### Exceptions

If a job cannot yet be migrated, record the account, scope, reason, owner, risk, compensating controls, and review deadline.

Do not count an exception as completed control merely because someone accepted the risk. Reports must show verified parts and remaining gaps.

## 16. End-to-End Example: Application A on Production

### Current State

Application A and the DBA team share one broad-privilege account. The credential resides in application configuration and is known by several people. A scheduled background job also uses that account.

The goal is to separate needs, bring credentials under management, and keep the service operating.

### Transition Design

1. Confirm the account, authentication source, privileges, and endpoints.
2. Inventory known applications, workers, and jobs.
3. Design a runtime account with appropriate privileges.
4. Design a traceable, task-restricted DBA path.
5. Separate migration needs if currently shared.
6. Prepare vault records, policies, and the rotation engine.
7. Migrate each dependency, verify new connections and legitimate tasks.
8. Handle the old shared account along with related credentials and sessions.

Accounts used for maintenance work need different privileges from runtime; do not simply copy all old privileges onto every new account.

### Emerging Incident

The main application works after the change, but the background job fails on its next run.

Analysis shows the job only reads configuration at startup and still uses the old value. This is a gap in dependency migration, not proof that all accounts must be given back administrative rights or the old password.

The handling direction is to confirm the current credential, update or reload the job per procedure, test legitimate tasks, and supplement evidence. If temporary measures are needed to sustain service, record specific scope and expiration.

### Accepted Outcome

Acceptance can occur when:

- Runtime and operators use the exact identities per design.
- In-scope dependencies operate with the new mechanism.
- Runtime privileges are confirmed appropriate.
- Rotation and new connections are verified.
- Old shared account is handled or has a clear exception status.
- Evidence and operational handover recipients exist.

If any part is unsatisfied, report the corresponding status rather than marking the entire database fully controlled.

## 17. Post-Onboarding Operations

Onboarding is the transition into ongoing management.

Events that may require re-evaluation:

- Change of owner, operations team, or application.
- Adding databases, nodes, endpoints, or changing failover models.
- Changing identity sources, certificates, or authentication methods.
- Adding jobs, pipelines, or dependencies.
- Expanding roles or privileges.
- Rotation failure or suspected credential compromise.
- Upgrading connectors, brokers, or database engines.

### Monitoring

Useful metrics include number of accounts accepted within scope, accounts with remaining exceptions, rotation failures, age since last verification, and number of unmigrated usage paths.

The denominator must be clear: number of accounts assigned for onboarding differs from number of databases, roles, or sessions. Do not mix units to create misleading completion percentages.

### Restoring from Backup

Old vault backups may contain credentials that no longer match the database. Restoration must accompany key management, policies, target mappings, and state reconciliation.

Do not treat being able to decrypt a backup as proof every account is ready for use. Also check whether emergency paths work when some PAM dependencies or identity sources are down.

## 18. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Importing password then reporting completion | Unverified privileges, dependencies, and lifecycle | Accept per control layer |
| Using same account for DBA and runtime | Hard to trace, rotate, and revoke | Separate principals by duty |
| Only testing login | May lack task privileges or still use old connections | Test fresh authentication and needed functions |
| Changing credentials without knowing dependencies | Disrupts jobs or services | Inventory, migrate, and verify each party |
| Keeping old credential as indefinite fallback | Access path outside PAM persists | Manage exceptions and handle lifecycle |
| Every connector using global admin | Excessive blast radius | Restrict management identities and privileges |
| Disabling target checks to clear connection errors | May connect to wrong or untrusted target | Fix routing, endpoints, and trust relationships |
| Treating PAM expiration as session termination | Target privileges may continue | Check credential, role, and session lifecycles |
| Logging credentials in cutover logs | Creates additional secret exposure points | Use references and verification results |
| Restoring vault without target reconciliation | Vault and database versions may diverge | Maintain post-restore verification workflow |

## 19. Self-Assessment Exercise

A team imported a database administrative account into the vault, configured periodic password rotation, and required DBAs to access via a broker. The application and two jobs still use this account. The team tested with a connection session opened before rotation and concluded onboarding succeeded.

Answer:

1. Why does an existing connection not prove the new credential works?
2. Which needs should be separated from the shared administrative account?
3. What must be known about the application and jobs before the next rotation?
4. Does the broker itself prove SQL privileges have been restricted?
5. If the old credential is suspected of compromise, what must the recovery plan consider?
6. What evidence is still missing for acceptance?

### Analysis Hints

**Connections:** sessions or pools may continue operating per target behavior. Test fresh connections with the exact new version and legitimate tasks.

**Separation:** runtime, jobs, migrations, and DBAs may have different needs. Do not assume all need broad administrative rights.

**Dependencies:** need to know secret retrieval methods, caching, reloading, schedules, retries, and accountable testers.

**Broker:** controlling the session path does not replace database-side privileges. Monitoring and restriction capabilities must be confirmed by protocol and integration.

**Recovery:** avoid restoring a suspected compromised credential as a normal operational path. Consider targets, dependencies, sessions, and incident evidence.

**Acceptance:** still missing confirmation of principals, privileges, dependency migration, fresh connections, legacy path handling, rotation, auditing, and recoverability.

## 20. Key Takeaways

- Database onboarding means bringing accounts and privileged paths into a verified management cycle, not just storing passwords.
- Principal models, authentication sources, clusters, and privilege scopes must be determined per the target system.
- Separating accounts by duty enables least privilege, traceability, and rotation.
- Service accounts require planning for dependencies, caches, pools, and fresh connection testing.
- Rotation must handle unknown states; success in one component does not prove the entire transition completed.
- PAM permissions, credentials, roles, and database sessions have different lifecycles.
- Only accept what meets criteria; exceptions, legacy paths, and gaps must have owners and evidence.
