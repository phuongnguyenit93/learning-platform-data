# Database console proxy

## 1. What is a database console proxy?

A database console proxy is an intermediary point for interactive access to a database. Users pass through a console or access gateway, are authenticated and authorized, and the system establishes a connection to the database within the granted scope.

The console may be a web interface or an access-provisioning flow for SQL tools on the user's machine. The proxy may understand the database protocol, terminate the connection and open a backend connection, or merely forward data. Actual architecture determines what the system can see and control.

In PAM, typical objectives are:

- Tie database access to individual identity.
- Grant privileges for the right purpose and within an appropriate duration.
- Limit distribution of administrative credentials to users.
- Control connection targets.
- Record sufficient activity for reconciliation.
- Revoke privileges and handle sessions when work concludes.

These objectives are design requirements, not default features of every proxy.

A TCP tunnel that sees only connections does not automatically become a per-SQL-statement controller. Nor does a connection pooler automatically provide MFA, approvals, or JIT merely by sitting between client and database.

After this lesson, you can identify control boundaries of a database console proxy, design identity and credential mapping, and verify both usage and privilege termination.

## 2. Distinguish intermediary types

| Component type | Typical capability | Additional checks needed for PAM use |
|---|---|---|
| Bastion or tunnel | Creates network path to database | Database identity, privilege scope, level of SQL capture |
| Database protocol proxy | Processes part of connection protocol | Supported query, authentication, and encryption modes |
| Web SQL console | Receives user actions and calls database | Backend privileges, sessions, data export, and browser protection |
| Connection pooler | Reuses database-side connections | How each user's context is preserved or isolated |
| Credential broker | Issues credentials for client use | Direct access paths and ability to revoke open sessions |
| Privileged access gateway | Orchestrates identity, approval, and sessions | Actual database integration depth and bypass paths |

A product may combine multiple types. What matters is accurately describing the features configured and tested.

### Example observation boundary

If TLS is established directly from the client to the database and the proxy only forwards bytes, the proxy has no plaintext SQL content to inspect. If the proxy terminates TLS, it becomes a processing point for sensitive data and credentials.

The two choices create different responsibilities. Design must specify which point verifies identity, which point enforces privileges, and which point retains evidence.

## 3. Privileged access flow

An illustrative flow includes:

~~~mermaid
sequenceDiagram
    participant U as User
    participant G as Access gateway
    participant P as Session proxy
    participant V as Vault or credential broker
    participant D as Database
    participant A as Evidence system

    U->>G: Request access tied to task and target
    G->>G: Authenticate, check authorization, and approve
    G->>P: Permit opening scoped and time-bound session
    P->>V: Obtain backend credential or identity
    V-->>P: Scoped access proof
    P->>D: Connect to approved target
    D-->>P: Authentication result and database privileges
    P-->>U: Permitted console or usage channel
    P->>A: Session and operation events per actual capability
    G->>P: Expiration or revocation
    P->>D: Handle backend session per policy
    P->>A: Termination evidence and exceptions
~~~

This is a conceptual architecture. It does not require every deployment to have each component separately.

### Three privilege boundaries

1. Permission to enter the gateway and request access.
2. Permission to use the proxy to reach a specific database.
3. Permission to perform operations inside the database.

Being allowed to open the Orders console does not mean being permitted to read all schemas or create new users. Privileges inside the database still must be designed per task.

## 4. Declaring targets via managed identifiers

A good request should select a registered resource, such as orders-reporting-prod, rather than letting users type arbitrary hosts, ports, and backend accounts.

A resource record may contain:

- Database instance or cluster.
- Environment and owner.
- Relevant engine and version.
- Endpoint along with server verification mechanism.
- Permitted databases or catalogs.
- Grantable roles or identities.
- Data scope.
- Logging configuration and revocation plan.
- Direct access paths still permitted.

If the gateway accepts arbitrary addresses, it can become a path to out-of-scope targets or cause credentials to be sent to untrusted hosts. Targets must be validated server-side and mapping configurations protected.

### Binding approvals to target and action

The request:

> Need to view masked Orders production data to verify a reporting bug, solely within task SUPPORT-EX-024.

Is more useful than:

> Need to open SQL console.

Approvals must bind subject, resource, role, purpose, duration, and conditions. If switching to another instance or a stronger role, do not reuse the "approved" mark for the new set of inputs without re-evaluating.

## 5. Identity at the gateway and identity at the database

### 5.1. Individual identity at the front

Each person should authenticate with an attributable identity. Shared console accounts make it hard to determine who opened and used a session.

A privileged session may require:

- Risk-appropriate authentication.
- Re-authentication when starting sensitive tasks.
- Personnel and group status checks.
- Independent approval if required.
- Request ID and justification.
- Effective time window.
- Specific scope.

MFA alone does not replace database privilege checks. Someone strongly authenticated may still not be allowed to modify data.

### 5.2. Backend identity models

| Model | Potential advantages | Responsibilities to address |
|---|---|---|
| Dedicated database account per person | Database has directly distinguishable identities | Provisioning, privileges, and revocation per person |
| Dedicated identity or credential per session | Correlates well with a single access lease | Creation, termination, reconciliation, and artifact cleanup |
| Intermediate identity then controlled role switch | Separates login from task role | Protect role-switching capability and session context |
| Shared backend account | Compatible with some legacy systems | Proxy mapping evidence, credential scope, and misattribution risk |

No single model solves all of PAM by itself. Selection depends on engine, proxy, and operational capability.

If the database sees only the same backend account for everyone, a trustworthy evidence chain at the proxy is required. Do not describe the database as having direct personal identities in that case.

### 5.3. PostgreSQL example: checking session identity

In an authorized test session:

~~~sql
SELECT
    session_user,
    current_user,
    current_database(),
    pg_backend_pid();
~~~

PostgreSQL distinguishes session identity and execution context; these functions assist observing the current database and backend. [PostgreSQL: Session Information Functions](https://www.postgresql.org/docs/current/functions-info.html).

If the system uses role switching, current_user can differ from session_user. Role-switching privilege must be managed; SET ROLE is a privilege context change governed by rules, not an arbitrary audit label. [PostgreSQL: SET ROLE](https://www.postgresql.org/docs/current/sql-set-role.html).

Query output is an observation point. It does not prove who is at the front of the console if the database account is shared.

## 6. Backend credentials and protecting both connection hops

### 6.1. Proxy should not hand out long-lived administrative credentials to users

A design goal is allowing users to use a controlled session without directly holding broad backend secrets.

Options include:

- Dedicated credentials per person or session.
- Short-lived credentials issued by a supported mechanism.
- Platform-appropriate certificates or identity federation.
- Vault-stored credentials with restricted retrieval permissions.

In each case, define issuance source, duration, privileges, consumers, and invalidation capability.

A credential inside a vault can still be too broad. If the proxy retrieves the same administrative account for every task, backend privileges do not achieve least privilege merely because the user does not see the password.

### 6.2. Separate proxy administrative credentials from task connection credentials

A component that creates temporary users may need different administrative privileges than a user's SQL session.

Do not place the same powerful provisioning credential into every connection pool. Separate responsibilities, restrict scope, and protect paths invoking administrative operations.

If an actor controlling the proxy can extract all credentials, the proxy is a high-privilege point. Manage who can modify its configuration, code, plugins, image sources, secret store, and evidence destination.

### 6.3. Protect both client–proxy and proxy–database

Encrypting one hop does not prove the other hop is secure. Verify the right server at each hop using the mechanism in use.

With libpq, verify-full mode checks the trust chain and hostname, whereas encryption alone does not equal endpoint identity verification. [PostgreSQL: SSL Support](https://www.postgresql.org/docs/current/libpq-ssl.html).

Applied to architecture:

- Clients must reach the exact trusted proxy.
- The proxy must connect to the exact registered database.
- Trust stores and certificates need owners and lifecycles.
- Do not accept a successful connection after disabling TLS verification as proof that configuration is correct.

## 7. Database privileges remain an important boundary

A proxy can help select roles, inspect queries, or orchestrate sessions. However, privileges inside the engine must protect data right at the point of execution.

### Separation by need

| Need | Privilege design to consider |
|---|---|
| Investigate reporting bug | Read only appropriate dataset or view |
| Verify operational status | Read needed metadata, do not read all business data by default |
| Fix a data error | Specific repair task, with approval and outcome evidence |
| Migration | Separate identity and task window |
| Manage users or roles | Separate privilege, not bundled into support console |
| Audit | Read evidence within scope, cannot alter evidence itself |

The role name "read-only" does not fully describe risk. A reader can still access sensitive data or export data outward if scope is overly broad.

Object ownership, privileges via other roles, granted functions, and mechanisms executing under strong identities must also be examined in the specific engine.

### Control by SQL label is insufficient

A rule permitting any string starting with SELECT does not fully describe SQL semantics, functions, nested statements, or effects of invoked objects.

If the proxy has a query parser, know:

- Which engines and dialects are supported.
- Which query paths are parsed.
- How parameters and prepared statements are handled.
- Behavior on unrecognized content.
- Whether any invocation path bypasses the parser.
- Whether database privileges maintain boundaries when filters lack semantic depth.

A JEA task can be packaged into an approved operation rather than offering an open SQL console. Packaging still requires controlling parameters, target objects, and execution code privileges.

## 8. How deeply does the proxy understand the protocol?

PostgreSQL has multiple protocol flows, including simple query, extended query, and COPY. SQL control systems must examine the exact paths clients use. [PostgreSQL: Frontend/Backend Message Flow](https://www.postgresql.org/docs/current/protocol-flow.html).

From there, build a capability matrix:

| Usage path | Must confirm |
|---|---|
| Web SQL console | Which gateway executes and audits which statements? |
| Native client | Same controls or merely creating a tunnel? |
| Prepared statement | Can parse/prepare, parameters, and execution be linked? |
| Multi-statement query | Does policy apply per statement or to whole request? |
| Import or export | Where does data go, who is permitted, and what evidence exists? |
| Metadata browser | Does discovery access schemas beyond need? |
| Query cancellation | Controls the right request and right backend? |
| Reconnect | Must lease and identity be re-verified? |

Do not include an untested feature in control commitments simply because the UI shows a similar option.

If only the web gateway is controlled while the same credential can be used through another tunnel, document that limitation and address remaining paths.

## 9. Pooling and per-user context

Connection pooling can mean a logical session at the console does not correspond one-to-one with a connection at the database.

Specifically, PgBouncer distinguishes session pooling and transaction pooling; in transaction pooling, server-side connections can be returned to the pool when a transaction ends, and features relying on session state have compatibility limits. [PgBouncer: Features](https://www.pgbouncer.org/features.html).

Do not assume every proxy works identically. However, whenever pooling exists, PAM design must answer:

- Are connections separated by database user or shared?
- Can one logical session use multiple backends?
- Can one backend serve multiple people sequentially?
- How are roles, session settings, and transaction states handled?
- Can a specific task be canceled without impacting other users?
- How does evidence link each request to a backend over time?

### Risk from leftover state

If the system uses the same backend account and changes roles or parameters to represent users, returning the connection to the pool must ensure appropriate state cleanup before another user uses it.

An unverified reset rule set can cause context or privilege leakage. If a pooling mode does not support the needed session model, change the design rather than assuming all SET commands will persist properly.

### Do not use backend PID as a unique identifier

A console session can map across multiple backends, and process identifiers also depend on instance and timestamp.

You need logical session IDs, database instances, and time-series correlation data. When terminating a backend, verify it still belongs to the target session to avoid acting on the wrong user after connection reuse.

## 10. JIT: managing privileges and active sessions

An access lease should bind to person, purpose, resource, role, and duration. A lease is not just a countdown timer in the UI.

Distinguish the milestones:

1. User is permitted to request access.
2. Request has been approved.
3. Session is opened.
4. Backend credential is issued or fetched from store.
5. Database connection is established.
6. Database privileges remain valid.
7. Console closes or loses connection.
8. Backend and reconnect capability are handled.

These milestones can diverge. Design must specify what happens on expiration while an open transaction or long-running query is active.

### Illustrative state model

~~~text
REQUESTED
    -> APPROVED
    -> OPENING
    -> ACTIVE
    -> REVOKING
    -> CLOSED_VERIFIED
~~~

Cases requiring dedicated handling:

~~~text
OPENING_FAILED
    -> clean up half-created credentials or connections

REVOKING_INCOMPLETE
    -> block new issuance
    -> continue reconciling backends
    -> record exception with owner
~~~

Do not transition state to CLOSED_VERIFIED merely because the browser tab disappeared.

### Timing and authentication conditions

Someone with a long SSO session may be granted a shorter database lease. Database lease expiration should not automatically reopen via the remaining SSO cookie if the request requires re-approval.

If a user is extended, record an authorized extension with explicit scope and duration. Do not allow automatic retries to silently create an unintended new lease.

For background or always-on application access, use a dedicated workload identity model rather than simulating a human console session.

## 11. Session termination: closing the console does not ensure closing the database

The revocation plan must pinpoint exact targets to handle:

- Gateway login session.
- Database access lease.
- Client-to-proxy connection.
- Proxy-to-database connection.
- Backend credentials or privileges.
- Existing queries and transactions.
- Asynchronous tasks or credentials created during the session.
- Other direct access paths.

### Canceling a query and terminating a session are two different actions

In PostgreSQL, pg_cancel_backend requests canceling the running query, while pg_terminate_backend handles the backend session. These are administrative functions with different permission checks and impacts. [PostgreSQL: Server Signaling Functions](https://www.postgresql.org/docs/current/functions-admin.html).

Therefore, a "cancel on expiration" design is insufficient to prove the user cannot continue sending new queries over the still-open connection.

This lesson does not ask you to run session-termination commands on a real system. Operational runbooks must select the right backend and assess transaction impact before executing.

### Credential rotation does not replace session verification

Changing credentials to block subsequent logins and handling already-authenticated connections are two things requiring separate verification.

When the proxy holds a pool, a closed frontend may not mean the backend closed. The backend may be reused for another session if architecture allows. Understand that before applying a policy to "kill all backends of the user."

With a shared backend account, an overly broad revocation action can disrupt people or applications unrelated to the incident.

### Transactions at session termination

Runbooks must specify:

- At which point accepting new statements is blocked.
- Whether valid transactions are allowed to finish or must be interrupted.
- Which actions committed and which did not.
- How connections dropped mid-send or mid-response are handled.
- How inconclusive states are detected.
- Conditions for rollback or compensation.

A committed operation is not undone just because the console closed afterward. When a client loses response right at commit time, do not automatically retry write operations without evaluating duplicate execution risk.

## 12. Reconciling sessions at the database

In PostgreSQL, pg_stat_activity provides data on backends and active state, including connection details, timestamps, and transaction state per observation permissions. It is not a complete audit history store. [PostgreSQL: Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html).

A session controller can use an appropriate observation source to answer:

- Which backends belong to the lease being handled?
- When did the backend start and on which instance?
- Is it running a query or idle?
- Is there an open transaction?
- Does the backend still exist after termination steps?
- Has the connection moved to someone else via the pool?

Collect only necessary information. Query text or operational metadata can contain sensitive data; system-wide observation privileges are also privileges requiring control.

### Correlation IDs must be trustworthy

The proxy can attach correlation IDs to session metadata or use dedicated identifiers. However, do not trust a client-declared label as user evidence.

For instance, PostgreSQL allows applications to set application_name and supports logging it in appropriate log outputs. Thus, this field helps correlation but should not be the sole basis proving individual identity. [PostgreSQL: Error Reporting and Logging](https://www.postgresql.org/docs/current/runtime-config-logging.html).

Link labels with a protected server-side record: who opened the session, under which privilege decision, which backend was allocated, and during which interval.

If the proxy cannot produce a reliable link to the database, document the attribution limitation rather than treating an application_name holding a person's name as sufficient.

## 13. Audit: distinguish sent, executed, and outcome

A session can have multiple evidence layers:

| Layer | Can prove | Does not by itself prove |
|---|---|---|
| Gateway login log | Subject authenticated into gateway | Which database was accessed |
| Session open log | Lease and chosen target | Effective privileges inside database |
| SQL request log | Statements or operations sent through observation point | Database executed and committed successfully |
| Database audit | Activity per engine audit mechanism | Who is at the console if backend account is shared without linkage |
| Console output capture | Content user received via captured path | All data that went through other paths |
| Termination log | Cleanup steps requested | All residual backends and credentials lost validity |

Capture capability depends on product, protocol, and configuration. Do not advertise "recording all database activity" when only command history of a web interface exists.

### Information to link

- Verified individual identity.
- Request and approval IDs.
- Resource and environment.
- Selected role and actual database principal.
- Logical session ID.
- Connections or backends over time.
- Operations, timestamps, and outcomes.
- Transaction state when needed to prove impact.
- Termination method and exceptions.

If an outcome is unconfirmed, status must reflect that. A request accepted by the proxy does not mean changes were saved to the database.

### Protecting evidence

SQL session users should not be able to freely edit logs of that same session. Proxy administrators, database administrators, and audit readers may need separate responsibility boundaries.

Protect all of:

- Collection enable/disable configuration.
- Log export destinations.
- Record deletion and modification permissions.
- Audit data protection keys.
- Retention periods and read permissions.
- How collection interruptions are recorded.

Using a high-privilege proxy does not replace controls over who can modify the proxy itself.

## 14. Queries, results, and data exports can all be sensitive

Consoles make data easier to reach, so read privileges and export capabilities must be analyzed together.

A read-only user can still download large amounts of data if scope permits. Blocking an Export button does not prove data cannot be copied via query results or native clients.

### Design questions

- Which tables, views, and columns can the user view?
- Should sensitive data be masked or separated?
- Are there row, size, or query duration limits?
- Where do those limits reside: UI, proxy, or engine?
- Does the user have another execution path bypassing UI limits?
- Where are export files stored, who can read them, and when are they deleted?
- Does console cache retain results after the lease expires?
- Do SQL logs contain literals, parameters, or business content?
- Are recording readers authorized to view data equivalent to the original user?

These questions are evaluation requirements, not assertions that a product already includes all controls.

### Choose capture depth by need

Capturing full results verbatim can create an additional sensitive data store. Storing only hashes is also insufficient to prove what content a user saw.

Define the objective: operation tracing, change confirmation, or exfiltration investigation. From there, choose appropriate metadata, SQL, parameters, or results and protect them accordingly.

Do not store passwords, tokens, or backend credentials in URLs, query logs, or error messages. SQL strings containing sensitive data also need handling policies, not just fields named "password."

## 15. Preventing bypass paths

A controlled console protects only flows passing through it. Reconcile other paths to the same database:

- Direct endpoints.
- VPNs, bastions, and other tunnels.
- Administrator workstations.
- Runners and automation jobs.
- Credentials in application configuration.
- Backup or migration tools.
- Replicas and data copies.
- Platform or cloud service administrative interfaces.

Not every path must be eliminated. However, every path needs an owner, purpose, identity, and corresponding controls.

### Combine network and database authentication

If the requirement is interactive console access only through the proxy, restrict network paths and appropriate credential acceptance mechanisms. Hiding passwords in the UI is insufficient if the same credential is distributed elsewhere.

Protect allowlist configuration, endpoints, and proxy identity. If users can freely change targets or obtain backend credentials, they may no longer be bound by front-end leases.

### Break-glass needs a clear path

When the proxy is unavailable, emergency access may be needed. This path needs:

- Conditions and authority for use.
- Attributable identity.
- Scope and duration.
- Separate evidence.
- Post-event reconciliation of operations and credentials.

Do not let a shared administrative account become the daily workflow because the standard gateway is inconvenient.

## 16. Availability and partial failures

The proxy becomes a dependency for database access. Design must know what happens when a component fails.

| Failing component | Decision needed |
|---|---|
| Identity source | Can new sessions open when the subject cannot be verified? |
| Approval service | Which requests can continue under still-valid decisions? |
| Vault or broker | Is there another approved mechanism to fetch valid credentials? |
| Evidence writer | Is there a protected, bounded buffer and alerting signal? |
| Proxy worker | Who tracks and handles backends opened by that worker? |
| Database failover | Do new sessions reach the right target and re-undergo privilege checks? |
| Time source | How are lease durations evaluated? |
| Client network | Are there residual backends or transactions to reconcile? |

Mandatory checks should not be bypassed by default to keep every request moving. If the organization permits availability exceptions, scope and authority must be defined.

### Cleanup needs durable ownership

If session state is held only in the memory of one proxy worker, worker crashes can lose cleanup information.

A design may need a lease state store, worker identifiers, reconcilers, and idempotent termination operations.

When retrying, ensure the target connection still belongs to the old lease. Do not send termination operations based on an old PID without checking current context.

### Failover behavior must be tested

Users should not automatically switch to a broader database or role when reconnecting. Failover targets must belong to the same access contract or undergo re-evaluation.

At the same time, an existing web session must not be treated as permission to open new backend connections indefinitely.

## 17. Illustrative access record

The following sample is an orchestration record, not configuration of a specific proxy product:

~~~yaml
database_console_access:
  request_reference: SUPPORT-EX-024
  user_reference: "<verified personal identity>"
  accountable_owner: team-orders

  target:
    resource_reference: orders-reporting-training
    database: orders
    environment: training
    endpoint_reference: "<registered target>"

  authorization:
    task: inspect-masked-order-report
    database_role_reference: orders-report-reader
    direct_backend_credential_disclosure: forbidden
    approval_reference: APPROVAL-EX-024

  session:
    logical_session_reference: DBSESSION-EX-024
    starts_at: "<timestamp with time zone>"
    ends_at: "<timestamp with time zone>"
    reconnect_requires_active_lease: true
    backend_identity_mode: "<actual mechanism>"
    pooling_mode_reference: "<actual configuration>"

  data_access:
    object_scope_reference: "<approved object set>"
    export_policy_reference: "<enforced export rules>"
    result_retention_reference: "<result lifecycle>"

  evidence:
    proxy_event_reference: EVID-PROXY-EX-024
    database_event_reference: EVID-DB-EX-024
    correlation_mapping_reference: MAP-EX-024
    raw_credential_logging: forbidden

  termination:
    procedure_reference: CLOSE-EX-024
    backend_verification_required: true
    residual_access_review_required: true
~~~

A field in the record does not by itself create enforcement. For example, reconnect_requires_active_lease must be enforced on connection-opening paths, while backend_verification_required needs an observation source with sufficient privileges and proper scope.

## 18. Real-world scenario: console closes yet query persists

### Context

Mai is permitted to view masked Orders data for a short access window. The console uses a proxy with pooling. Upon expiration, the UI logs Mai out.

Operations still sees a related backend active. Database logs record the same shared account used by multiple people, so it is unclear whether that backend still belongs to Mai or has already been reused by the pool.

### What cannot yet be concluded

- Tab closing does not prove the backend ended.
- Same database username does not prove same person.
- A previously linked PID does not prove it still belongs to the same lease.
- An SQL statement in logs does not confirm the transaction committed.
- Lease expiration does not prove the backend credential cannot still be used via another path.

### How to investigate

The team reconciles logical session IDs, instance, backend timestamps, pool mappings, and request records. They identify which task the connection currently belongs to before acting.

If mapping sources are insufficient, the record must note the attribution limitation. Do not terminate all backends of a shared account merely to achieve a clean UI state.

### Design improvements

- Bind leases to each connection open or reuse.
- Separate identities or connections along appropriate boundaries.
- Log mappings per transaction or request if the pooling mode requires it.
- Define behavior on expiration while a transaction is open.
- Provide a backend reconciler after frontend closure.
- Record incomplete cleanup status and accountable owner.
- Test so other sessions are unaffected.

The desired result is a conclusion backed by evidence of both privileges and database state, not just a "session expired" screen notice.

## 19. Pre-production test matrix

| Test case | Expected result |
|---|---|
| Unauthorized user requests opening Orders | Denied |
| Authorized user without required approval | Privileged session does not open |
| Right person, resource, and role | Session opens within scope |
| Change resource after approval | Re-evaluated or denied per policy |
| Read approved view | Succeeds |
| Read out-of-scope object | Denied at appropriate enforcement layer |
| Switch to administrative role beyond need | Denied |
| Use native client | Subject to declared contract and capture |
| Prepared statement or export | Handled per verified capabilities |
| Direct path outside proxy | Does not bypass interactive access policy |
| Backend credential rotated | New sessions use right credential; old sessions handled separately |
| Lease expires while idle | Accepts no new tasks past limit; backend handled properly |
| Lease expires while transaction open | Executes per evaluated policy |
| Proxy worker stops | Does not lose cleanup ownership |
| Pool reuses backend | No context leakage or killing wrong user |
| Audit source interrupted | Follows behavior and alerts per policy |
| Terminate session | Evidence covers frontend, privileges, and scoped backends |
| Lost response after write operation | Does not assume failure and retry without control |

Test in authorized environments and scopes. Privilege tests should use synthetic data and low-impact operations. Real production data need not be accessed to prove a restriction is configured.

## 20. Common mistakes

### Equating a tunnel with SQL control

A tunnel can manage connection paths yet lack the ability to understand individual database operations.

### Using an administrative backend account for everyone

Hiding passwords does not shrink account scope. Task-based privileges and proper mapping evidence are required.

### Restricting only in the UI

APIs, native clients, or other access paths may not undergo the same conditions.

### Trusting application_name as individual identity

A correlation label must accompany verification sources and protected mappings.

### Capturing all results to "ensure enough audit"

Recording can create a new sensitive data store. Clear goals, scope, and lifecycle are needed.

### Blocking the Export button and thinking data extraction is blocked

Query results and other clients are also paths to move data outward.

### Changing password and reporting all sessions ended

Check already-authenticated connections and privileges on other paths according to the actual engine.

### Only canceling queries on expiration

Cancel does not mean ending the ability to send subsequent queries.

### Killing backends using stale info

In pooling architectures, this can impact sessions not targeted for revocation.

### Ignoring transaction state

Connection loss, query cancellation, and rollback or commit are distinct outcomes requiring reconciliation.

## 21. Practice exercise

Design a console for a support team to view masked Orders reporting data in a test environment.

Requirements:

- Individual identity at the front.
- Approval tied to resource, role, and duration.
- Users do not receive administrative backend credentials.
- Only approved objects may be read.
- Able to explain who did what across the proxy–database chain.
- Expiration must have a plan for handling connections and transactions.
- Bypass paths and worker failures are tested.

Deliverables to produce:

1. Diagram of authentication, authorization, and capture points.
2. Description of frontend and backend identities.
3. Resource profile with endpoint verification mechanism.
4. Role and data scope matrix.
5. Lease, reconnect, and termination policy.
6. Pooling, correlation, and context-reset analysis.
7. Test matrix for success, denial, and revocation cases.
8. Audit template without credentials.
9. Plan to protect query results and export files.
10. Break-glass plan with post-use reconciliation conditions.

A passing design identifies where each requirement is enforced. If the proxy logs only connection metadata, accurately describe that limitation and supplement with database-side evidence where needed.

## 22. Self-check questions

**Is a console with MFA sufficient to ensure users only read necessary data?**

No. Database privileges, data scope, and controls over actual usage paths are also needed.

**Why separate frontend and backend identities?**

Because the database may see only an intermediate account; accountability requires trustworthy mapping back to the human user.

**Is a connection pooler automatically a PAM gateway?**

No. Appropriate identity, authorization decision, lifecycle, and evidence mechanisms must exist.

**If a proxy does not terminate TLS, can it automatically inspect plaintext SQL?**

Not by default. Observation capability depends on encryption termination points and actual architecture.

**What does closing a console tab prove?**

It may prove only that the frontend closed. Leases, backends, and credentials must be reconciled separately.

**Does an SQL request logged by the proxy prove data changed?**

Not yet. Execution result and transaction state or goal-appropriate evidence are needed.

**Why should PID not be used as the sole reconciliation key?**

Because instance, timestamp, and connection reuse by pools must be considered.

**What determines that a session has fully terminated?**

Criteria covering frontend, privileges, credentials, backends, and residual access are all verified within the defined contract scope.
