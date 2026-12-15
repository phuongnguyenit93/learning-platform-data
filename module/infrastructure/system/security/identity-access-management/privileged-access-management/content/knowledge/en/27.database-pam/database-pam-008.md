# Database credential rotation

## Lesson objectives

In the Database PAM chapter of the Privileged Access Management (PAM) module, **database credential rotation** is the process of replacing authentication proof used to access a database, transitioning consumers to the new value, and handling the old value according to a verifiable plan.

Changing one password in the database does not finish the job. Values in the vault, application configuration, connection pools, background jobs, and active sessions may all be in different states.

This lesson focuses on database account passwords while distinguishing them from short-lived tokens, certificates, role privileges, and data encryption keys. PostgreSQL is used for several technical examples; other database management systems and secret management services may have different semantics.

After this lesson, you can:

- Inventory credentials and the components consuming them.
- Choose between single-account, dual-identity, or dynamic credential rotation.
- Design a workflow with versioning, testing, and failure reconciliation.
- Integrate rotation with applications and connection pools.
- Distinguish credential rotation, privilege revocation, and session termination.
- Collect sufficient evidence without writing secrets into logs.

Diagrams, state machines, and pseudocode are design models. They are not built-in product configurations and are not automatically implemented simply by appearing in documentation.

## 1. What does rotation change?

A credential can be described by:

```text
Credential = (
  principal,
  authentication_method,
  secret_or_proof,
  target,
  version,
  validity
)
```

For example, principal is an application login, authentication_method is password, target is a database instance, and version is the version identifier in the vault.

Distinguish:

| Task | What changes |
|---|---|
| Password rotation | Password value or verifier used for authentication |
| Token renewal or new token issuance | Access proof and expiration per token mechanism |
| Certificate rotation | Certificate, private key, or associated trust chain |
| Role or grant revocation | Authority to perform actions |
| Session termination | Ability to keep using an existing connection |
| Data encryption key rotation | Cryptographic material protecting data |

Tasks may need coordination, but do not substitute for one another.

A new credential can still carry overly broad privileges. An invalidated old credential also does not make already-copied data confidential again.

### Database passwords differ from operating system passwords

PostgreSQL manages database passwords separately from operating system user passwords. Authentication methods and verifier storage must be compatible with the client in use. [PostgreSQL: Password Authentication](https://www.postgresql.org/docs/current/auth-password.html)

Therefore, changing a secret named "database password" in a config store does not prove the database accepted that value. Verification must occur at the actual target system.

## 2. Identify the goal before choosing a rotation approach

There are at least three distinct scenarios.

### Scheduled rotation

The goal is replacing credentials per organizational policy, reducing how long a single value lives, and maintaining operability.

A controlled transition window may exist if the strategy supports it. That window needs bounds and evidence rather than turning into keeping multiple old credentials indefinitely.

### Rotation after suspected credential exposure

The top priority is blocking unauthorized use. Examine live sessions, exercised privileges, other credentials that may have been read, and changes creating persistent privileges.

Do not revert to a suspected-compromised password just to get the application working quickly again.

### Rotation due to authentication mechanism or platform changes

For example, changing password storage methods, swapping drivers, or altering vault integration. One successful test with an administrative client does not prove all legacy applications are compatible.

Test the exact authentication paths of consumers, including the proxies, pools, and endpoints they actually use.

### No single schedule fits every account

Rotation schedules should be based on policy, sensitivity, automation capability, and operational characteristics of each credential type. What matters is clear criteria and detecting incomplete rotations rather than merely logging that a schedule ran.

Replication, backup, migration, and runtime accounts have different dependencies. Do not lump all of them into one workflow without verification.

## 3. Inventorying credentials and consumers

Before changing a value, know who is using it.

| Consumer group | Dependencies to inspect |
|---|---|
| Web or API services | How secrets are read, cached, pooled, and rolled out |
| Background jobs | Run times, lifetimes, and credential retrieval method |
| Schedulers or batch | May not start during short observation windows |
| Migration runners | Special privileges and owner activation paths |
| Backup or recovery | Task credentials and usability during an incident |
| Monitoring | Monitoring connections may be dedicated or unintentionally shared |
| BI or support tools | Local configs and credentials stored outside the vault |
| Proxies or connection brokers | Client-side and database-side identities may differ |
| Replication or data integration | Long-lived connections and impact when forced to reconnect |

A governance record should contain:

```text
credential_id
principal_id
database_target_id
authentication_method
secret_store_reference
current_version_reference
owner_team
consumer_set
rotation_strategy
retirement_deadline
session_handling_policy
last_verified_rotation
recovery_runbook_reference
```

Do not store real secrets in the catalog. Use controlled references.

### Shared accounts make rotation harder

If five applications share one login, a single change can affect all five. It is also difficult to tell which consumer has not updated and who used an exposed value.

Separating identities by function and required boundaries reduces blast radius. However, the lifecycles of those new identities must be managed; creating more logins without owners also increases stale privilege buildup.

### Secret read permissions also need least privilege

Do not allow every workload to read a secret directory containing runtime, migration, and rotation-controller accounts together.

A consumer only needs permission to read its own function's credential. The orchestrator needs separate privileges to manage versions and execute changes, with explicit target restrictions.

## 4. Three primary strategies

### 4.1. Rotating password for a single account

The principal stays the same while the authentication value changes. The hard part is coordinating when the database and consumers switch to the new value.

A connection pool holding already-authenticated connections may keep serving while attempts to open new connections fail. Thus, health checks relying on existing connections easily create false conclusions.

### 4.2. Alternating two identities

There are two logins, such as app_a and app_b. The system prepares the identity not currently serving as primary target, verifies privileges and connections, then switches consumers.

A privilege-separation model might look like:

```text
app_a ----+
         |
         +--> runtime_permission_role --> exact data privileges needed
         |
app_b ----+

schema_owner: separate principal, neither app_a nor app_b
```

The goal is keeping business privileges stable while swapping login identities. However, check actual equivalence: RLS, session settings, mappings, quotas, and username-dependent logic can create discrepancies.

### 4.3. Issuing dynamic credentials

A secret management service can create credentials per lease or per job. Consumers receive a time-bound identity and handle renewal or replacement via that mechanism.

HashiCorp Vault distinguishes dynamic roles and static roles; a static role maps to a database username, whereas a dynamic role serves credential issuance per configuration. Specific capabilities depend on the plugin and database. [HashiCorp Vault: Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases)

Dynamic credentials still require narrow privileges, session handling, revocation-failure handling, and object cleanup. Do not treat a TTL inside the lease management system as proof that all access capabilities vanished instantaneously.

### Comparison by operational requirement

| Criterion | Single account | Dual identity | Dynamic credentials |
|---|---|---|---|
| Fixed principal count | Few | Usually a managed pair | Can generate many principals per lease |
| Transition window | Needs tight coordination | Can have controlled overlap | Follows issuance and replacement lifecycle |
| Privilege check | Principal stays same | Must prevent privilege drift between pair | Must control templates and per-grant privileges |
| Revocation | Old value and sessions | Old identity, old value, and sessions | Lease, principal, and sessions per capability |
| Risk of leftover access | Consumer retains old value | Old identity remains usable | Principal or lease fails to clean up |

Cells describe design goals, not guarantees that all products share identical capabilities.

### Provider success differs from retiring old credentials

AWS Secrets Manager offers single user and alternating users strategies. Under alternating users, both credentials can remain valid after rotation by service design. [AWS Secrets Manager: Rotation Strategies](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotation-strategy.html)

Therefore, do not claim "rotation succeeded so the old password definitely no longer works." If the plan requires eliminating old credentials past a deadline, a supported and verified retirement strategy or step is needed.

Do not manually edit secondary accounts of a provider-managed mechanism without understanding the impact on the next rotation cycle.

## 5. State model for a single rotation

The model below is a proposed orchestration design for this lesson:

```text
PLANNED
   |
   v
CANDIDATE_STORED
   |
   v
TARGET_UPDATED
   |
   v
CANDIDATE_VERIFIED
   |
   v
PUBLISHED
   |
   v
CONSUMERS_SWITCHING
   |
   v
SWITCH_VERIFIED
   |
   v
RETIREMENT_VERIFIED
```

Exception states may exist:

```text
TARGET_STATE_UNKNOWN
PUBLISH_PENDING
CONSUMER_PENDING
RETIREMENT_PENDING
RECOVERY_REQUIRED
```

Do not collapse all states into a single rotated=true flag.

### Separate three types of evidence

1. Database accepts the candidate credential on a new connection.
2. Consumers use the published version along real operational paths.
3. Old credential or identity is handled per retirement objectives.

One successful login test proves only the first point within the test path. It does not prove the other two.

### Versioning and operation identifiers

A rotation needs stable identifiers:

```text
rotation_id
target_id
principal_id
candidate_version_id
expected_current_version_id
configuration_revision
controller_owner
started_at
deadline
```

Retries must continue the same candidate or reconcile existing state, rather than generating a fresh random password on every retry call.

AWS Secrets Manager also separates steps to create, set at target, test, and finish a version. This is a product example showing secret creation differs from rotation completion. [AWS Secrets Manager: Lambda Rotation Functions](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotate-secrets_lambda-functions.html)

Do not treat one product's version labels as mandatory state names across all systems.

## 6. Reconcilable rotation workflow

### Step 1: Verify target and authority

Verify principal, endpoint, database, and credential type from authoritative data.

Do not let secret contents editable by others redirect the rotation agent to an out-of-scope host or user. The agent can become a component abused to send credentials or perform administration on the wrong target.

Rotation agent privileges must be restricted by function. If database capabilities force broad privileges, document the blast radius and protect the agent commensurately.

### Step 2: Generate and store candidate safely

Generate the value using the system's appropriate generator. Store the candidate under a pending version or equivalent state that normal consumers do not automatically fetch as current.

Verify character set, length limits, and driver transmission handling. Do not truncate or alter values using inconsistent rules between vault and database.

A stored candidate enables recovery after process interruption. Do not write it to logs as a "backup copy."

### Step 3: Apply change at database

Apply the candidate to the right principal via an allowed plugin or API.

If a timeout occurs, state may be unknown: the database may have changed while the agent received no response. Do not conclude total failure solely from a network error.

Use a journal and a fresh verification connection to determine state, with bounded retries that avoid triggering account lockouts.

### Step 4: Verify candidate

Open a fresh connection via the real authentication path. Verify exact endpoint, database, and principal, then run a safe check reflecting required privileges.

SELECT 1 proves only that a session can run a trivial expression. It does not prove privilege to read business tables, write data, or use the right schema.

If write operations must be checked, use test data or mechanisms designed for that purpose. Do not generate real business transactions merely to prove a credential works.

### Step 5: Publish version

Switch the current reference only after strategy conditions are met. Publishing must check expected current to prevent an older rotation from overwriting a newer one.

Comparing versions in a local database does not automatically lock external APIs. Use conditional updates in the secret store if available, appropriate serialization, and post-change reconciliation.

### Step 6: Transition consumers

Consumers fetch the new version, establish new connections, and confirm operability. Track slow, offline, or scheduled-only consumers.

If a job has not run during the observation window, do not report "all consumers switched" merely because no errors were seen from it.

### Step 7: Retirement and verification

According to the chosen plan, handle login capability for old credentials, old identities, and old sessions. Mark unverified parts explicitly rather than closing the workflow prematurely.

Store secret-free evidence: version ID, principal, test reference, consumer revision, timestamps, and outcomes.

## 7. Connection pool: where rotation easily looks complete

A connection pool typically holds already-authenticated connections. Updating the secret value an application reads does not make every pooled connection re-authenticate.

Distinguish:

```text
Secret version in vault
    differs from
Credential pool uses to open new connections
    differs from
Existing connections inside pool
```

In AWS Secrets Manager single-user rotation, open database connections are not dropped simply because rotation occurs. [AWS Secrets Manager: Single User Rotation](https://docs.aws.amazon.com/secretsmanager/latest/userguide/rotation-strategy.html)

For other systems, verify concrete behavior rather than assuming a password change terminates all sessions.

### Four points to check in applications

1. Is the secret read once at startup or refreshed?
2. When a new version is read, does configuration for opening new connections update?
3. How are old connections drained, closed, or age-limited?
4. How are in-flight transactions handled?

A setPassword API or environment variable update should not be assumed a universal guarantee across all libraries. Read and verify the exact mechanism of the driver, pool, and application configuration.

### Generational pool replacement model

A design can create a new pool from the published version, verify it, and then switch connection borrowing. Pseudocode:

```text
function onCredentialVersionObserved(versionId):
    descriptor = loadTrustedCredentialDescriptor(versionId)
    require descriptor.targetId == configuredTargetId
    require descriptor.principal in approvedPrincipalSet

    expectedGeneration = poolRegistry.currentGeneration()
    candidatePool = buildPoolForVersion(descriptor)

    probeFreshAuthenticationAndRequiredAccess(candidatePool)

    switched = poolRegistry.compareAndSwitch(
        expectedGeneration,
        candidatePool,
        descriptor.versionId
    )

    if not switched:
        closePool(candidatePool)
        reconcileLatestVersion()
        return

    previousPool = poolRegistry.previousGeneration()
    stopNewBorrows(previousPool)
    drainWithinPolicy(previousPool)
    recordVersionMetadataOnly(descriptor.versionId)
```

Functions describe responsibilities, not built-in APIs of JDBC or a specific pool.

Generation comparison prevents a late event for an older version from replacing a newer pool. It does not replace database privilege and credential state checks.

### Resource limits during transition

Two coexisting pools can raise connection counts. Plans must account for total caps, connection creation rates, authentication load, and instance counts.

Do not let all instances simultaneously open full max pools the moment a secret changes. Orchestrate in waves or apply appropriate rate limits.

If a long transaction does not finish before the drain deadline, have a clear policy. Do not blindly kill all connections just to zero out a metric.

### Readiness must use the right evidence

A health endpoint returning success from the old pool does not prove the new version works.

Track the generation or version ID each consumer is using and have an appropriate fresh-connection probe. Do not emit password values or password hashes into metrics to identify versions; use version identifiers provided by the management system.

## 8. Rotation orchestration pseudocode

A controller can operate by operation identifier:

```text
function rotate(rotationId):
    operation = loadApprovedRotationPlan(rotationId)
    require operation.target in allowedTargets
    require operation.principal in managedPrincipals(operation.target)

    lease = acquireControllerLease(operation.id)
    journal = loadOrCreateJournal(operation.id)

    candidate = loadOrCreateCandidateVersion(
        operationId = operation.id,
        expectedCurrent = operation.expectedCurrentVersion,
        secretReference = operation.secretReference
    )

    assertCandidateMatchesTrustedTarget(candidate, operation)

    reconcileTargetCredential(
        operationId = operation.id,
        candidate = candidate,
        strategy = operation.strategy
    )

    verification = verifyUsingFreshConnection(candidate, operation.testPlan)
    require verification.satisfiesRequiredChecks

    publishCandidateIfExpectedCurrentMatches(candidate, operation)

    observeConsumerTransition(operation)
    applyRetirementPlan(operation)
    reconcileEvidenceAndRemainingExceptions(operation)
```

A controller lease is an orchestration mechanism, not a guarantee that an old controller's in-flight API call was canceled. When contention or lease expiration occurs, assess conditional updates, fencing, and reconciliation at target systems.

### Keep the same candidate on retry

If the first attempt switched the database to candidate-V2 yet lost the response, the next attempt should not generate candidate-V3 and proceed without knowing where V2 stands.

Keep the journal and candidate under the same operation ID, checking state before picking the next step.

### Separate testing and publishing

A valid yet unpublished candidate is a recoverable state. A published value not yet accepted by the database can cause widespread consumer failures.

In a single-account strategy, skew between database and secret store still must be designed for and bounded. No automatic distributed transaction spans both systems merely because both are called inside one function.

### Avoid testing the wrong principal or wrong target

Do not test with a different administrative credential and conclude the application's candidate works.

Endpoints in metadata must be verified against managed targets. If the application goes through a proxy, verify both the path the application actually uses and required database-side authentication. A successful connection via another mechanism does not prove the tested password was accepted.

## 9. Recovering from out-of-sync states

| Scenario | What to determine | Planned handling direction |
|---|---|---|
| Candidate stored, database unchanged | Does candidate match operation and target? | Continue exact candidate or abort per observed state |
| Database updated, publish incomplete | Does candidate open new connections? | Recover publish step under control; do not generate another value |
| Publish succeeded, one consumer not switched | Which version is consumer using and can it still reconnect? | Coordinate update, alert, and manage deadline |
| Password change API timed out | Did database apply it or not? | Reconcile via journal and safe probe |
| Two competing rotations | Which version is the valid current target? | Block overwrites from old operation and clean up extra objects |
| Vault unreachable | What leases or valid sessions do consumers still have? | Follow cache, expiration, and recovery policy |
| Failover to another endpoint | Authentication state at new target and application path | Verify rather than relying solely on old primary results |
| Retirement failed | Which credentials, identities, or sessions remain usable? | Keep pending status and handle per risk level |

This table illustrates design reasoning, not a substitute for product-specific runbooks.

### Why pointing the vault back to the previous version can break the system

In a single-password-per-login strategy, the database may have already accepted the new value and rejected the previous one. Switching current in the vault back to the old value does not restore database state.

If choosing rollback, reconcile database, vault, and consumer states together. Do not just "flip the label back."

For a credential compromise incident, the old value may no longer be permitted for reuse. A recovery path using a different new credential or appropriate rescue mechanism is needed.

### Do not turn retries into an authentication storm

Repeated authentication failures can cause load, trigger account lockouts, or obscure root cause.

Cap attempt counts, use appropriate backoff, and refresh secrets only with cause. Do not let every failed user request call the vault continuously.

Nor should applications try every historical secret version automatically. That prolongs old value usage and complicates reconciliation.

## 10. Old credentials and old sessions are distinct objects

A retirement plan must explicitly state:

- Can the old credential still open new connections?
- Does the old principal still have another authentication method?
- Until when do already-authenticated sessions remain alive?
- Which other privileges or credentials might have been created during that time?

An old-credential test failing due to a blocked network path does not prove the old password was disabled. Identify which layer returned the error and test on the appropriate path.

### Password expiration is not expiration of all access

In PostgreSQL, VALID UNTIL limits password validity, not overall role lifetime; it does not apply identically to non-password authentication methods. [PostgreSQL: CREATE ROLE](https://www.postgresql.org/docs/current/sql-createrole.html)

Therefore, do not use a password expiration attribute as proof that all certificates, identity federations, or existing sessions have ended.

### Permission to change passwords is not all administrative privileges

PostgreSQL provides ALTER ROLE to manage role attributes, including passwords; execution authority depends on change type and calling role. [PostgreSQL: ALTER ROLE](https://www.postgresql.org/docs/current/sql-alterrole.html)

Rotation agents must be designed around actual privileges supported by the database management system. Do not grant superuser by default simply because an agent "needs to change passwords."

If an integration requires a strong identity, separate it from runtime, protect its usage path, and define blast radius on compromise.

### Session termination needs a safe plan

Before terminating sessions, verify principal, target, and connection timestamp. Client-set application name is only supporting context, not the sole trusted basis.

Examine transactions, locks, and running tasks. Terminating sessions can carry operational impact, while rotating credentials does not undo committed changes.

During intrusion response, blocking access may be more urgent than graceful draining. Decisions must follow incident plans and real evidence rather than waiting for the next scheduled rotation.

## 11. PostgreSQL examples without putting passwords in scripts

### Changing password in interactive practice

psql has a \password meta-command to prompt for values, avoiding placing plaintext passwords into command history from typing SQL directly containing secrets. [PostgreSQL: psql](https://www.postgresql.org/docs/current/app-psql.html)

Example in a lab session:

```text
\password lab_app_a
```

The command requires appropriate privileges. In automated systems, use plugins or secret-passing mechanisms designed for the environment rather than embedding passwords in shell strings.

Do not record video, terminal logs, or copy entered values into tickets as evidence. Evidence consists of operation ID, principal, version, and check results.

### Verify identity on a fresh connection

After opening an actual new connection in a test environment:

```sql
SELECT
    current_database() AS database_name,
    session_user AS authenticated_role,
    current_user AS execution_role,
    pg_backend_pid() AS backend_pid;
```

Compare against intended target and principal. If middleware uses a different database-side account, interpret results according to that architecture.

### Observe related sessions

An illustrative query, with appropriate observation privileges:

```sql
SELECT
    datname,
    usename,
    application_name,
    pid,
    backend_start,
    state,
    xact_start
FROM pg_catalog.pg_stat_activity
WHERE datname = 'lab_app'
  AND usename IN ('lab_app_a', 'lab_app_b')
ORDER BY usename, backend_start;
```

pg_stat_activity provides session info such as login user, backend start time, and state. Observation privileges govern visible data. [PostgreSQL: Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html)

Exclude query text from reports unless needed. It can contain sensitive data.

### Limitations of observing username

In single-account rotation, connections using the old password from before the change and new connections may display the same username.

Username does not reveal which secret version a session used. Link with pool generation, connection timestamp, and consumer evidence. Do not try to infer versions by writing secrets into application_name.

With dual identities, usernames provide partial differentiation, yet proxies, SET ROLE, and active mapping models must still be checked.

## 12. Accounts controlling rotation must also be managed

The agent typically needs an authentication path to rotate credentials of other accounts. If that path falls out of sync, subsequent rotations can fail even while runtime continues working.

Inventory separately:

```text
Consumer database credentials
Rotation agent credential
Credential for agent to access secret store
Key or identity used to decrypt secrets
Target configuration and permission to edit config
```

Do not lump everything into one secret that the same job modifies without coordination.

Vault notes that database administrative credentials inside engine configurations must use corresponding rotation mechanisms; do not manage that same credential as an ordinary static role in a way that invalidates engine configuration. [HashiCorp Vault: Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases)

The design lesson is clearly defining which party is the source of management for each credential and how components receive new values. Do not let two independent controllers modify the same principal without ownership and reconciliation.

### Scope protection for the agent

- Permit only registered targets and principals.
- Separate secret-reading permissions from policy- or config-editing permissions.
- Protect agent artifacts, images, and configuration.
- Do not log secrets when debugging errors.
- Maintain tested recovery paths.
- Store evidence of who edits config or triggers rotation.

A compromised agent can widen impact across many credentials it manages. This scope must be evaluated as a dedicated privilege group.

## 13. Audit evidence and completion criteria

A workflow should not store only last_rotated_at.

| Evidence | What it proves |
|---|---|
| Rotation ID and plan | Why and within what scope it executed |
| Candidate version ID | Which candidate was managed |
| Target update result | How the database change step was observed |
| Fresh connection test | Over which path and principal the credential was tested |
| Publish result | Which version was published and which it replaced |
| Consumer acknowledgement | Which consumers switched and what remains unverified |
| Retirement result | How far old values, principals, and sessions were handled |
| Exceptions | What remains incomplete and who owns it |

Passwords or verifiers need not be stored in the record. Secret version IDs and protected references suffice for linkage.

### Completion per defined objective

If the goal is merely switching consumers to the new version under an alternating mechanism with overlap, status must state that exact scope.

If the goal is eliminating old credential usage past a deadline, retirement must not be marked successful while logins still succeed or sessions remain unhandled per policy.

A clear report can separate:

```text
CREDENTIAL_SWITCH=VERIFIED
OLD_AUTHENTICATION=DISABLED_VERIFIED
OLD_SESSIONS=HANDLED_PER_POLICY
CONSUMER_EXCEPTIONS=NONE
```

If any line cannot be proven, keep pending status or constrain conclusions. Do not treat a schedule running without errors as substitute evidence.

### Useful metrics

- Age of current version versus policy.
- Rotations awaiting publish or consumer transition.
- Number of consumers not yet confirming transition.
- Authentication errors after a publication.
- Time from switch to verified retirement.
- Number of old credentials or principals remaining valid outside plan.
- Failed rotation agents or lease revocations.

Metrics must measure real state, not just scheduler database update timestamps.

## 14. Scenario: green health check yet restarts break service

### Context

Payment API reads its password once on startup. Its pool holds long-lived connections. The rotation system updates the database password and vault successfully.

The service health check uses an existing connection and keeps returning green. Later, an instance restarts and reads the secret from a stale configuration cache. It cannot open connections.

### Cause

Three distinct states existed:

1. Database accepted the new value.
2. Vault published the new version.
3. Consumers had not necessarily updated how new connections open.

Existing connections masked the fact that consumers were unready to reconnect.

### Design fixes

- Track version or generation inside consumers.
- Verify new connections before and after switching.
- Design appropriate refresh or rollout flows.
- Reconcile both new instances and active running instances.
- Manage caches and observable deadlines.
- Do not conclude all consumers switched solely from aggregate health checks.

If handling a password exposure incident, do not restore the old password to "turn service green." Use recovery paths with permitted credentials and fix why consumers lagged.

## 15. Practice lab in a test environment

Use a separate database, dummy data, and credentials managed by the lab environment. Do not use production secrets to test rotation.

### Step 1: Build inventory

Pick one runtime login and at least two dummy consumers, such as a pooled service and a scheduled job.

Document secret reading method, caching, data privileges, existing sessions, and retirement criteria.

### Step 2: Choose strategy

Select single-account, dual-identity, or dynamic credentials. Record real capabilities of the database and secret management tool.

If using dual identities, check privileges and application semantics of both. Do not clone once and forget to update when ACLs change.

### Step 3: Separate states

Simulate steps for storing candidate, updating target, testing, publishing, switching consumers, and retirement.

Do not store candidates in an unprotected file for lab convenience. Use the environment's secret mechanism.

### Step 4: Test scenarios

| Scenario | Expected result |
|---|---|
| New credential opens new connection to right target | Succeeds when privileges and auth mechanism match |
| Health check borrows old connection | Not used as sole proof for new version |
| Consumer restarts after switch | Retrieves permitted version and connects cleanly |
| Scheduled job has not run yet | Marked unverified, not assumed switched |
| Candidate targets wrong principal or endpoint | Rotation blocked before impact |
| Password change API times out | Reconcile; do not generate new candidate blindly |
| Database changed yet publish failed | Recover from journal and operation's exact candidate |
| Delayed event for old version arrives | Does not overwrite newer pool configuration |
| Two rotations target same principal | Serialized or contention handled per design |
| Vault temporarily unavailable | Cache, lease, and recovery behave per policy |
| Consumer uses different auth method | Not mistaken as proof password was accepted |
| Old credential attempted post-retirement | Denied at exact verification layer |
| Old sessions remain alive | Handled or tracked per separate policy |
| Dual logins have diverging privileges | Check detects mismatch before switch |
| Connection running transaction during drain | Not blindly killed outside plan |
| Failover to permitted target | Re-verify authentication paths and consumers |
| Vault version rolled back while database changed | Process detects state divergence |
| Search lab logs | Contains reconciliation metadata, no passwords or tokens |

### Step 5: Finalize documentation

Documentation should include consumer diagram, state machine, fresh-connection evidence, pool transition results, one simulated failure, and how retirement was verified.

Where real integration is absent, separate modeled parts from verified parts. Do not call a rotation diagram proof that old credentials lost validity.

## 16. Mistakes to avoid

**Only updating the value in the vault.** Database and consumers must transition per strategy with target verification.

**Only changing the password at the database.** Consumers holding old values can fail on reconnect.

**Treating a green health check as complete.** Old connections may stay healthy while new connections fail.

**Generating a different password on every retry.** Keep operation ID, candidate, and journal for reconciliation.

**Rolling back by flipping a label.** Consider database state, consumer state, and whether the old value may even be reused.

**Keeping dual logins without checking privileges.** ACLs, session settings, and identity logic can drift apart.

**Treating TTL or password expiry as stopping all sessions.** Fresh authentication, leases, roles, and sessions are separate objects requiring control.

**Letting multiple controllers manage the same principal.** Ownership, versioning, and overwrite protection are needed.

**Logging secrets for easier debugging.** Use version IDs, operation IDs, and check results.

**Treating rotation as full compromise response.** Investigate sessions, used privileges, other credentials, and persistent changes that may have been created.

Database credential rotation succeeds when changes are traceable from candidate through database, consumers, and retirement within defined scope. PAM manages identities, vaults, and authority; application design together with fresh-session verification determines whether transitions work cleanly and eliminate risk from old values.
