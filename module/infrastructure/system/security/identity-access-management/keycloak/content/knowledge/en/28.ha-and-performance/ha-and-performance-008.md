# Scalability of Databases, LDAP, and External IdPs

Increasing the number of Keycloak instances expands only part of the identity path's capacity. If each instance keeps opening additional connections, LDAP queries, or requests to an identity provider that is already near its limit, scaling out can overload dependencies faster.

To scale in a controlled way, you must know which dependencies each flow type calls, call counts, resource hold times, and behavior when dependencies slow down. System capacity is determined by the entire processing path, not just the CPU of Keycloak nodes.

This lesson is part of the **HA and Performance** chapter, focusing on databases, user federation via LDAP, and identity brokering to external IdPs. The content applies to OIDC/SAML integrations and background services, independent of application language or framework.

## 1. Each Flow Creates a Different Load Profile

Not every request to Keycloak has the same cost.

| Activity Group | Potentially Prominent Dependencies | What to Distinguish |
|---|---|---|
| Local login | Database, cache, credential processing | Cost of password verification and account status checks |
| LDAP login | LDAP, database/cache per federation configuration | Profile reads and credential checks are distinct steps |
| Login via IdP | IdP endpoints/keys, callbacks, local data | Browser interactions differ from server-to-server requests |
| Client credentials | Client authentication, database/cache, token signing | No user credential input behavior |
| Refresh token | Session/client state and token policy | Does not call LDAP/IdP again by default like a fresh login |
| User sync | LDAP and local data writes | Batch load differs from interactive traffic |
| Administration | Database, cache invalidation, operation-specific providers | Can generate heavy load even at low request counts |

Measure the flows actually in use. A benchmark measuring only machine-to-machine tokens does not prove peak-hour LDAP login capacity.

### Look Also at What Bypasses Dependencies

A valid SSO session can let users enter applications without repeating every login step with an IdP. Caches can also reduce certain reads.

However, do not infer that a user profile cache hit eliminates password checks against LDAP. Each data type and authentication step has its own behavior per provider/configuration.

## 2. Load Amplification Model

For a dependency `D`, plan using:

```text
Q_D = sum over each flow i of (L_i × A_i,D)
```

Where:

- `L_i`: execution rate of flow type `i` per second.
- `A_i,D`: average actual operations reaching dependency `D` per flow, including measured cache and retry effects.
- `Q_D`: expected load on the dependency, in the same operation units.

Do not take a single overall cache hit ratio and multiply it across every step. An attribute read may be cached while a credential verification operation must still hit the source.

For example, peak hour has 100 LDAP logins/second. If measurements show each login produces an average of 1.6 LDAP operations in that profile, expected load is 160 operations/second, before uncounted synchronization activities.

`A_i,D` can change when errors appear. Retries, mass cache misses, or new nodes starting up can drive dependency load higher than steady state.

## 3. When Dependencies Slow Down, Waiting Tasks Grow

In a steady system, you can use an average relationship to visualize:

```text
Average waiting/in-progress operations ≈ operation rate × average duration
```

If 80 LDAP operations/second take 0.2 seconds on average, that group alone holds about 16 concurrent operations in the average model. If latency climbs to 2 seconds while arrival rate holds steady, the corresponding figure jumps to around 160.

This is not an immediate pool size to provision. It shows why a slow dependency can exhaust connections, workers, or queues even before user volume grows.

Observe p95/p99, bursts, concurrency limits, and error load as well. Averages can hide long timeout waves that cause major impact.

## 4. Database: Capacity Is More Than Connection Count

Keycloak's database handles configuration data, users, and persisted state depending on version/configuration. Adding connections does not automatically increase CPU, I/O, locks, or transaction throughput.

Groups to measure:

- Transaction rates and latency of representative operations.
- Connection acquisition wait time and connection hold duration.
- CPU, memory, I/O, and storage latency.
- Locks, long-running transactions, and slow queries.
- Table/index sizes and necessary maintenance work.
- Load from sessions, events, sync, or admin tasks per configuration.

A database with plenty of free disk space can already be saturated on I/O or locks. A pool with idle connections likewise does not prove database processing times are healthy.

### Cluster-Wide Pool Total

```text
C_total = N_max_nodes × P_per_node
        + C_ops_jobs
        + C_other_apps
        + C_reserve
```

Account for maximum node counts during rollouts/autoscaling, not just normal replica counts. If nodes start simultaneously and open many connections, the database can hit a burst before serving extra users.

### Increasing Pool Size Can Worsen Latency

When a database is already saturated, adding connections can increase resource contention and internal queuing. Determine whether connections are scarce because the pool is too small or because each connection is held too long due to slow dependencies/transactions.

Change one targeted variable at a time and re-measure on a real profile, avoiding raising pool, retries, and replicas at once without knowing cause and effect.

## 5. Scale the Database in Supported Ways

Approaches can include scaling appropriate resources, tuning database configuration/maintenance, and reducing unnecessary load via supported Keycloak mechanisms.

Do not arbitrarily add read replicas to connection lists and split Keycloak reads/writes unless that topology is supported and verified. Identity data consistency matters more than a seemingly simple query split.

Also do not manually alter schemas or add/drop indexes in production from a generic tip. Check actual queries, the version's schema, and proper operational/upgrade workflows.

### Load Sources Adjustable at the Usage Layer

- Clients requesting new tokens too frequently even though current tokens remain usable by design.
- Sync jobs scheduled to collide with peak hours.
- Unbounded admin tasks or bulk imports.
- Overly broad event/data retention policies relative to actual needs.
- Caches or new replicas causing concentrated read waves.

Do not cut load by dropping auditing or extending tokens unconditionally. Every change must preserve security goals and investigability.

## 6. LDAP: Reading Profiles Differs from Verifying Credentials

In user federation, Keycloak can look up users, attributes, groups, and check credentials according to how the provider is configured.

Separately identify:

- Whether users are imported locally or accessed under another model.
- Which attributes come from LDAP and when they update.
- Where credentials are verified.
- Which mappers generate additional queries.
- What cache, sync, and update mode policies mean.

Importing user info does not mean passwords were copied from LDAP into Keycloak. A profile cache is not a password store replacing the directory.

### Optimize Queries Around Data and Mappers

A group or attribute mapper can multiply queries per login. Directory structure, filters, search scope, and LDAP-side indexes strongly impact latency.

Measure actual LDAP operations in representative scenarios: users with many groups, new users, cold cache, and nonexistent accounts. Testing only with a simple account can underestimate load.

Collaborate with the directory team to review filters/indexes and server-side limits. Do not broaden bind privileges or directory-wide search scopes just to avoid understanding a slow query.

## 7. LDAP Pools, Timeouts, and HA

If the configuration/provider supports connection pooling, verify limits, connection reuse, idle timeouts, and stale connection handling. Option names and applicability depend on version/provider.

Points to clarify:

- Total LDAP connections across all Keycloak instances.
- Connection limits per bind account or source IP.
- Connect timeouts and read timeouts.
- TLS, certificates, and directory endpoint validation.
- Endpoint selection behavior when a directory server fails.
- Directory DNS/load balancer/replication per supported topology.

Multiple LDAP replicas do not automatically mean every request can hit any replica regardless of replication lag or directory policy.

### Do Not Create Weak Authentication Paths When LDAP Fails

A timeout error must never silently turn into skipping credential checks or falling back to an undesigned local method. If an alternative method exists, it must be an explicitly evaluated authentication relationship with proper permissions and auditing.

Test valid users, wrong passwords, locked accounts, and unresponsive providers. Responses must preserve security semantics, not just return a successful HTTP code.

## 8. LDAP Caching and Sync Have Trade-Offs

Caching can reduce some reads while creating a stale-data window. Know which data types are cached and the actual invalidation/expiration mechanics.

| Change in LDAP | Question to Verify |
|---|---|
| Account locked | How soon and through which step does Keycloak learn of the change? |
| Source group/permission changed | When do mappers/caches/sync reflect it? |
| Password changed | Which authentication step uses the authoritative source? |
| Attribute edited | How do cache/import and edit modes handle it? |
| Account deleted | How are local accounts/active sessions handled? |

Do not set very long cache lifetimes just to boost benchmarks without evaluating permission revocation speed.

### Batch Synchronization

Full sync or changed-user sync can create heavy LDAP load and database writes. Schedule outside peak hours where appropriate, bound scope/batches within supported capabilities, and monitor impact.

When a sync run fails, know how far it progressed and how to re-run it. Do not infinitely retry full syncs while the directory/database is already slow.

A sync job also does not replace credential checks or guarantee every change is immediately reflected in already-issued tokens.

## 9. External Identity Providers: Browser Path and Server Path

With identity brokering, part of the flow sends the user to the IdP via browser; another part can involve server-to-server requests, such as exchanging a code for tokens, fetching user info, or loading keys per protocol/configuration.

Measure separately:

- Time users spend interacting with the IdP, including MFA if applicable.
- Latency of each server request to the IdP.
- DNS, TLS, egress proxies, and connection reuse.
- IdP quotas/rate limits.
- Callback behavior when users or providers are slow.
- Key and metadata updates/caching per supported mechanisms.

Do not take the entire time a user spends entering MFA to infer a Keycloak HTTP connection stays open that whole time. At the same time, do not neglect timeouts on requests actively awaiting IdP responses.

## 10. Quotas, Egress, and Burst Load on IdPs

Multiple instances can share a single quota per tenant, client, or source IP. After scale-out, node count grows while the IdP's quota stays unchanged.

A shared NAT/egress IP can also concentrate connection limits or rate limits. Know the actual quota scope, not just what appears per node.

Scenarios prone to bursts:

- Class starts and many users log in simultaneously.
- Multiple nodes start with cold metadata/key caches.
- Sessions expire simultaneously.
- An IdP recovers from an outage and clients retry together.
- Automation or tests repeatedly using invalid accounts.

Coordinate schedules, concurrency limits, and retries within supported capabilities. Do not create multiple clients/credentials just to bypass provider limits without evaluating trust relationships and permissions.

### IdP Failure Is Not a Reason to Skip Verification

Do not accept an unverified identity assertion or use unbound callback data just to keep logins working. If a backup IdP exists, identity linking and authentication policies must be explicitly designed to avoid linking the wrong account.

## 11. Timeouts, Retries, and Concurrency Limits

### Budgeted Timeouts

Define the maximum duration for a request/phase, then allocate appropriately across DNS, connect, TLS, and response using available mechanisms. Multiple sequential steps can push totals past external proxy timeouts.

If an external proxy gives up early while Keycloak keeps holding resources waiting on a slow dependency for a long time, the system can accumulate work nobody is waiting for anymore.

### Bounded Retries

Retries only help for appropriate errors and operations. Authorization codes, refresh token rotation, or state-mutating operations may be unsafe to repeat blindly when it is unknown whether the prior attempt succeeded.

Enforce explicit attempt counts/conditions, proper spacing, and avoid all nodes retrying in lockstep. Factor retries into dependency load, not just baseline traffic.

### Concurrency Limits and Resource Isolation

When one dependency group slows down, prevent it from consuming all resources serving other flows. Measures can include limiting requests, connections, queues, or isolating workloads per platform/product capabilities.

Do not assume Keycloak has a universal option to build arbitrary circuit breakers or queues per IdP. Implement only through product/platform-supported mechanisms and test that protocol semantics remain intact.

## 12. Autoscaling Must Account for Dependencies

Low Keycloak CPU does not mean the system lacks nodes. Requests may be waiting on LDAP or an IdP, while the bottleneck sits externally.

```mermaid
flowchart LR
    LOAD[Load increases] --> KC[Add Keycloak instances]
    KC --> CONN[More pools and concurrent requests]
    CONN --> DEP[Database / LDAP / IdP]
    DEP --> SLOW[Latency rises past capacity]
    SLOW --> WAIT[Queued tasks and retries rise]
    WAIT --> DEP
```

Such a feedback loop can worsen an outage. Scaling policies must consider latency, errors, queues, and dependency signals, not just CPU or request counts.

Cap maximum replicas and total connections against measured capacity. When a dependency is the bottleneck, reduce amplification, throttle load, or scale the dependency appropriately rather than merely adding nodes.

## 13. Designing Capacity Tests

Tests should include separate profiles:

1. Local login with critical credential/flow types.
2. LDAP login with representative users and groups.
3. Logins through each critical external IdP.
4. Refresh/client credentials in realistic proportions.
5. Sync or admin load that can overlap user traffic.

Each profile must test warm cache, cold cache, gradual ramp, and reasonable bursts. For shared IdPs/LDAP, coordinate authorized scope and quotas before generating heavy load.

### Testing Slow Dependencies

Do not measure only when everything is healthy. Test controlled fault scenarios:

| Scenario | What to Observe |
|---|---|
| Increased database latency | Pool waits, request latency, locks, and retries |
| Unresponsive LDAP endpoint | Timeouts, failover to alternate endpoints, and held resources |
| LDAP returning large payloads/many groups | Operation counts and mapper cost |
| IdP rate limits | Response handling, retries, and user-facing errors |
| DNS/TLS failures | Distinguish connection errors from authentication rejections |
| Sync overlapping peak hours | Impact on logins and database writes |
| Multiple nodes starting together | Pool bursts, cache misses, and discovery/keys |
| Dependency recovery | No retry storms, resources return to normal |

Record both success rates and authentication correctness. A system that runs faster because it skipped locked-account checks is not a valid optimization result.

## 14. Metrics Suite for Decision Making

Correlate measurement layers:

| Layer | Useful Indicators/Evidence |
|---|---|
| Keycloak | Latency/error rates by flow group and client/realm at appropriate granularity |
| Database | Pool waits, connection hold duration, latency, locks, CPU/I/O |
| LDAP | Operation rate, latency, connection count, errors by type, and quotas |
| IdP | Server-to-server latency, rate limits, token/userinfo/key errors per integration |
| Egress | DNS, TLS, NAT/connection limits, packet loss, and bandwidth |
| Platform | CPU/memory, restarts, throttling, queues, and replica count |

Do not put usernames, tokens, passwords, or full sensitive URLs into metric labels. It both leaks data and creates excessive cardinality.

Correlation IDs and selective logs can link a flow to a dependency error. Do not turn on full request/response body logging containing credentials just to find a slow spot.

## 15. Evidence-Based Diagnostics

### Slow Login, Low Keycloak CPU

Check LDAP/IdP/database wait times and pools. Adding nodes may simply stack more waiting operations onto the same dependency.

### Database Slows Down After Adding Replicas

Compare total connections, startup bursts, and resource contention. Determine whether concurrency grew beyond database capacity.

### High Cache Hit Rate Yet Heavy LDAP Load Remains

Caches may serve only certain attributes while credential validation or mappers still hit the directory. Measure by operation type rather than concluding from an aggregate hit ratio.

### External IdP Fails Only at Peak Hours

Check tenant/client/IP quotas, shared egress, and retries. Browser/MFA latency must also be separated from server-to-server request latency.

### Login Works Yet Sync Chokes the System

Assess sync batching, schedule, scope, and permissions/resources. Do not assume a "background" job cannot affect interactive requests.

### Dependency Recovered Yet System Remains Slow

Check dead connections, residual queues, ongoing retries, and nodes in restart loops. Measure recovery until the entire chain returns to steady state.

## 16. Learning Platform Example

A platform has three user groups: local accounts, staff logging in via LDAP, and partners logging in via an IdP. Before classes begin, logins spike; an LDAP sync job also runs at the same time.

Initially, the operations team doubled instance counts. Per-node CPU dropped, yet database and LDAP saw more connections while staff logins stayed slow.

Measurements revealed:

- LDAP logins issued more queries than expected due to group mappers.
- Full sync added directory read and database write load.
- Total pool after scale-out exceeded the database budget.
- Timed-out requests were retried across multiple layers.

The tested remediation plan included rescheduling sync appropriately, optimizing queries/mappers with the directory team, adjusting total pools, and bounding retries per flow. Afterward, the team re-tested both normal load and slow LDAP to confirm resources were not held indefinitely.

For the partner IdP, the team maintained a separate profile and quota rather than extrapolating capacity from LDAP results. Each login path had SLOs and limits documented against its actual dependencies.

## 17. Scalability Assessment Completion Criteria

A scaling plan has sufficient basis when:

- Flow mix and operation counts per dependency have been measured.
- Pools and total connections align with maximum replicas plus operational load.
- The database is evaluated on latency/I/O/locks, not connection counts alone.
- LDAP caching/sync has explicit stale-data and credential-validation trade-offs.
- IdP quotas, egress, and server-to-server requests have been verified.
- Timeouts/retries/concurrency limits preserve authentication semantics.
- Autoscaling does not amplify external bottlenecks.
- Evidence covers slow dependencies, failures, and recovery, not just fair-weather benchmarks.

Keycloak's scalability depends on the downstream work generated by each flow. Reducing unnecessary work, bounding concurrency appropriately, and scaling the actual bottleneck yield a much steadier identity path than simply increasing instance counts.