# Widespread Login or Token Issuance Outage

## 1. Response Objectives

When multiple applications simultaneously fail to log in or acquire tokens, Keycloak becomes a major disruption point for organizational operations. However, the fault may stem from DNS, certificates, proxies, databases, directories, a client configuration change, or retries from the applications themselves. Restarting the entire cluster before triaging can destroy evidence and increase load on already overloaded dependencies.

This lesson builds a workflow for identification, impact mitigation, isolation, and recovery during widespread outages. The content applies to the Keycloak platform generally, independent of integrated application languages or frameworks.

After this lesson, learners will be able to:

- Scope impact by realm, client, grant, network zone, and user group.
- Distinguish login failures, token issuance failures, and API-side token verification failures.
- Correctly interpret health checks, metrics, logs, and end-to-end test results.
- Mitigate retry storms, queues, and resource-contending jobs.
- Choose recovery measures based on root cause and verify before restoring full load.

No single set of timeouts, replica counts, or pool sizes fits every system. Decisions must be grounded in topology, version, dependency capacity, and measured baselines. Examples in this lesson are analytical models, not automatic production change commands.

## 2. Defining “Widespread” Accurately

Before assuming all of Keycloak is down, construct an impact matrix:

| Classification Dimension | Question |
| --- | --- |
| Realm | All realms or a single realm? |
| Client | All applications or a recently modified client group? |
| Flow | New logins, refreshes, client credentials, or token exchange? |
| Users | Local users, LDAP, brokered users, or a specific account group? |
| Location | All network zones, one datacenter, or one ISP? |
| Node | All replicas or specific nodes? |
| Timing | Continuous, periodic, or only at peak load? |
| Access path | Public URL, internal backend, or a specific ingress? |

Different triage outcomes carry different meanings:

- Local users log in while LDAP users fail: focus on federation and related dependencies.
- Client credentials work while Authorization Code fails at callback: insufficient basis to conclude the entire token service is down.
- Token endpoint issues successfully while APIs return `401`: check issuer, audience, signatures, JWKS, and API configuration.
- Only newly deployed clients receive `invalid_client`: inspect credentials and application settings before restarting Keycloak.
- Errors across multiple clients/realms accompanied by rising database latency: a shared dependency is more likely.

Scope must be updated as new evidence arrives. Do not let an initial incident label constrain investigation.

## 3. Dividing the Flow into Observable Stages

```mermaid
flowchart LR
    U[Users or clients] --> D[DNS and TLS]
    D --> P[Proxy / WAF / Load balancer]
    P --> K[Keycloak]
    K --> B[Database]
    K --> C[Cluster and caches]
    K --> L[LDAP / IdP / SMTP when flow requires]
    K --> T[Token or assertion]
    T --> A[Application / API verification]
```

Typical checkpoints:

```text
Discovery
    -> authorization request
        -> user auth and MFA/required actions
            -> callback
                -> token request
                    -> app creates session
                        -> API accepts token
```

Refresh and client credentials take shorter paths yet still depend on shared components. A successful discovery probe only proves that endpoint responds; it does not prove all login stages or grants complete.

OIDC endpoints and metadata are published per realm by Keycloak. Cross-check actual endpoints against the environment's issuer and context path. [Keycloak OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers)

## 4. Initial Response and Stabilizing the System

Immediate actions during a significant outage:

1. Assign an incident coordinator and operational communication channel.
2. Record impact start time, known scope, and most recent changes.
3. Freeze unnecessary deployments/configuration changes to reduce churn.
4. Preserve logs, metrics, and node states before making major changes.
5. Identify still-usable administrative and observability paths.
6. Shed non-essential load or anomalous retries if backed by evidence.
7. Use a small probe set to verify and track results.

If there are indicators of an attack or unauthorized change, open a parallel security investigation branch. Do not assume every traffic spike is an attack; a client rollout or synchronized refresh schedule can produce similar symptoms.

Do not relax MFA, signature checks, audience checks, or TLS merely to turn dashboards green. Restoring availability must preserve identity constraints; a “accept any token when Keycloak fails” mode can turn an outage into loss of access control.

## 5. Collecting a Minimal Evidence Set

| Evidence | Purpose |
| --- | --- |
| Timestamps with timezone | Correlate across log sources |
| Realm, client, and grant | Distinguish protocol branches |
| Endpoint and HTTP method | Pinpoint failing stage |
| HTTP status and sanitized OAuth error code | Classify responses |
| Proxy upstream status, timeouts, and duration | Determine whether proxy or backend emitted the error |
| Node/replica and version | Spot divergence or deployment changes |
| Request load, latency, and queued request count | Detect overload |
| Database and related dependencies | Locate shared bottlenecks |
| Recent changes | Form testable hypotheses |

You do not need to collect access tokens, refresh tokens, authorization codes, client secrets, or user passwords for an initial dataset. When sharing HAR/trace files, strip sensitive queries, headers, and bodies; blurring a password box in a screenshot does not sanitize the full trace.

Read errors at their true source. A `502` from a proxy, a client-side timeout, and JSON `invalid_grant` from the token endpoint are distinct evidence even though users all see “login failed.”

## 6. Reading Health Checks for Their Intended Purpose

### 6.1. Startup, Liveness, and Readiness

Keycloak exposes health endpoints when enabled, including `/health/started`, `/health/live`, `/health/ready`, and aggregate `/health`. The default management port in current guidance is `9000`, though deployments may change port, path, and TLS. [Keycloak health checks](https://www.keycloak.org/observability/health)

| Check Type | Core Question |
| --- | --- |
| Startup | Has the process reached startup state per the probe? |
| Liveness | Is the process alive per check criteria? |
| Readiness | Should this instance receive new requests? |
| End-to-end test | Can a specific business flow complete? |

Do not use failed readiness as a reason to restart every instance in a tight loop. A slow database can make multiple nodes unready; restarting them simultaneously does not heal the database and adds connection storms/cold caches.

An open port also does not prove the server has finished initializing. Check readiness and initialization status rather than relying solely on TCP probes.

### 6.2. Read-Only Check Example

From an authorized internal monitoring source, using the environment's exact URL and TLS:

```bash
curl --head --fail --max-time 5 \
  'https://keycloak-management.internal:9000/health/ready'
```

This is an example, not a mandatory default URL. Keycloak containers may not bundle HTTP tools; run probes from an appropriate monitoring environment rather than installing extra tools into live incident containers.

Do not expose management endpoints publicly just to make checking more convenient. Maintain network policies and mTLS/TLS authentication per design.

### 6.3. Green Health Does Not Cover All Dependencies

Check which actual checks are listed in the response and enabled in your version's configuration. An `UP` status does not automatically prove LDAP, SMTP, external IdPs, and all flows/clients work.

Dedicated synthetic transactions are needed for critical flows. Per-node health and login success rate are complementary perspectives, not substitutes.

## 7. Classifying HTTP and OAuth Errors

| Symptom | Initial Investigation Path |
| --- | --- |
| DNS resolution failure | DNS records, resolvers, domain changes, and network scope |
| TLS handshake/certificate error | Certificate expiration, chain, hostname, trust, and TLS termination |
| `502`/`504` from proxy | Upstream reachability, timeouts, and backend health |
| `503` | Node not ready, overload/load shedding, or intermediary component |
| `429` | Rate limiting at the layer emitting the response |
| `invalid_client` | Client ID, realm, client authentication, and credentials |
| `unauthorized_client` | Grant/flow disallowed by configuration |
| `invalid_grant` | Code/refresh, PKCE, session, lifetime, and transaction replay |
| Redirect loop | Hostname, callback, cookies, proxy, or application session |
| Token issued but rejected by API | Token verification and issuer/audience/key/permission contract at the API |

Do not treat all `4xx` responses as infrastructure errors, nor exclude all `4xx` from impact assessment. A bad config pushed across hundreds of clients can generate mass `invalid_client` errors; users remain disrupted even though the HTTP server is serving responses.

Track platform technical errors alongside user-journey completion rates. Classifying errors informs action selection rather than lowering severity by changing statistical denominators.

## 8. Isolating Root Causes by Component Group

### 8.1. DNS, TLS, Proxy, and Hostname

Test from multiple representative locations and compare frontend URLs against backend paths. An internal URL responding does not prove the public path works; a failure exclusive to the public internet may lie in front of Keycloak.

Check certificate changes, forwarding headers, context paths, routing, and WAFs. Proxies must handle TLS termination and trusted forwarding headers properly. Do not disable certificate verification or trust arbitrary external headers as a quick fix. [Keycloak reverse proxy](https://www.keycloak.org/server/reverseproxy)

If requests never reach Keycloak, prioritize layers in front of it. If the proxy times out while the backend finishes late, inspect latency/queues and whether clients retried.

### 8.2. Database

The database is a shared dependency for user, client, realm, and state data depending on deployment mode. Inspect latency, connection errors, active/waiting connection counts, transactions/locks, resources, and primary/failover status.

Ask concrete questions:

- Is Keycloak unable to open connections, or opening them while queries run slowly?
- Did the database endpoint, TLS, or credentials change?
- Are backup, migration, reporting, or sync jobs competing for resources?
- Were connection limits hit when scaling up replicas?
- Did database failover finish and are consumers hitting the right endpoint?

Pool configuration must fit database capacity, not just each Keycloak node's capacity. [Keycloak database configuration](https://www.keycloak.org/server/db)

A way to verify the connection budget:

```text
Replica count × pool limit per replica
+ connections from other jobs
+ operational headroom
<= designed database connection budget
```

This is a capacity check, not a replacement for live active-connection metrics. Scaling out more Keycloak nodes can worsen database contention if the bottleneck sits there.

### 8.3. Cluster, Caches, and Sessions

If errors vary by node or occur mid-login, inspect cluster membership, inter-node connectivity, deployment config, and your version's session-storage model.

Keycloak uses caching and state layers in multi-node setups; how databases/caches are used depends on features and version. Do not change transports, session modes, or switch to development configurations as ad-hoc experiments mid-incident. [Keycloak distributed caches](https://www.keycloak.org/server/caching)

Before clearing caches or restarting widely, determine where state lives and the impact on authentication sessions, user sessions, action tokens, and database load. Cold caches can force an already weakened dependency to serve far more reads.

### 8.4. LDAP, External IdPs, SMTP, and Auth Factors

Compare a local test user against a user from the affected source. Inspect latency, TLS, bind/authentication, limits, and errors at that source.

SMTP typically affects email-requiring flows like verification/reset rather than all token issuance. LDAP or brokering may affect specific user groups. Isolating by source prevents impacting an entire realm when only one dependency fails.

Do not automatically switch users to local passwords or strip MFA to “route around” a dependency unless that emergency model is pre-designed. Emergency options must preserve clear identity, permissions, and auditing.

### 8.5. Configuration or Version Changes

Correlate failure onset with deployments, configuration imports, client secret rotations, flow bindings, keys/certificates, TTL changes, or policies.

If old and new nodes run concurrently, confirm compatibility within that version's rolling-update rules. Do not assume all combinations within the same major version are safe.

Rolling back binaries after a database migration may be unsupported. Read the upgrading guide and assess schema/state/backups before choosing rollback. [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html)

## 9. Identifying and Stopping Retry Storms

### 9.1. Logical Load Differs from Request Rate

Suppose there are 1,000 logical operations per second averaging four attempts each. The system must process roughly 4,000 requests per second, before accounting for multiple layers retrying simultaneously or secondary flows.

```text
Actual traffic
≈ logical operations × average attempt count
```

If clients, gateways, and downstream services each retry independently, attempts amplify far beyond expectations. Long timeouts hold old requests open while new ones arrive.

Indicators:

- Request rate climbs after latency rises, without matching user growth.
- Repeated identical requests from the same client within short intervals.
- Synchronized refreshes on a schedule or immediately after an application restart wave.
- Backend continues working on requests whose clients already timed out.

### 9.2. Retries by Operation and Error Type

| Scenario | Principle |
| --- | --- |
| Recognized transient error | May retry boundedly with backoff and jitter per policy |
| `invalid_client`/`unauthorized_client` | Fix configuration; retrying identical data usually fails |
| Authorization code sent with unknown result | Do not blindly retry since codes are single-use |
| Refresh token rotation | Account for whether the old token was consumed and response lost |
| User flows | Avoid infinite redirect/login loops |
| Overload | Reduce offered load; immediate retries only elevate load further |

Enabling retries is not harmless. Bound total attempts, duration, and which layer owns retries. For single-use artifacts, design proper transaction recovery instead of treating every POST as idempotent.

### 9.3. Mitigating Impact

You can throttle non-essential background jobs, apply scoped rate limits, stop clients from retrying configuration errors, and stagger refresh timings per supported design.

Do not reduce error counts by forging tokens, extending expired-token acceptance, or dropping required API state checks. An API continuing to serve valid locally verified tokens under its existing contract differs from altering policy to accept invalid tokens.

## 10. Load Shedding and Queuing

Keycloak provides `http-max-queued-requests` to cap waiting requests; excess requests receive `503` per current guidance. The load-balancing layer also needs matching protection. [Load shedding in production configuration](https://www.keycloak.org/server/configuration-production)

Limits must be chosen from measured latency and throughput. Very deep queues add no processing capacity; they can cause most requests to time out before being served.

Simple analytical example:

```text
If one node steadily handles ~200 requests/second,
1,000 queued requests already represent ~5 seconds of backlog,
before per-request service variance and load spikes.
```

This is an estimate to understand queuing, not a recommended config value. Traffic mixes vary in cost.

Failing fast under excess load can help systems recover better than queuing indefinitely. Still, `503` from load shedding remains user impact; monitor rejection rates and reduce the cause of overload rather than merely shrinking the queue.

## 11. Metrics and Observability Supporting Decisions

Keycloak exposes metrics on the management interface when enabled. Metric names, labels, and histograms must be verified for your version rather than copying old dashboards and assuming queries remain valid. [Keycloak metrics configuration](https://www.keycloak.org/observability/configuration-metrics)

Useful signal groups:

| Group | What to Inspect |
| --- | --- |
| Journeys | How many new logins, refreshes, and machine tokens complete? |
| HTTP | Request rate, status codes, latency per endpoint and node |
| Resources | CPU, memory, container limits, and restart counts |
| Database | Connections, pool wait time, latency, and errors |
| Cluster/cache | Membership, inter-node errors, cache misses/evictions per topology |
| Dependencies | LDAP/IdP/SMTP latency, timeouts, and errors |
| Clients | Error rates by client/grant while avoiding excessive label cardinality or data leaks |
| Recovery | Offered load, queues, and success rate as traffic returns |

Do not look solely at CPU. A node with low CPU waiting on database or LDAP can still cause user timeouts. High CPU also does not reveal root cause if retries are multiplying load several-fold.

During incidents, increase logging targetedly and temporarily. Cluster-wide TRACE under heavy load adds overhead and risks leaking data. Retain correlation IDs and sanitized metadata instead of credentials.

## 12. Selecting Recovery Actions from Evidence

| Proven Root Cause | Action to Evaluate | What Must Be Verified |
| --- | --- | --- |
| Bad proxy/routing post-change | Fix or roll back scoped network configuration | Public path, TLS, callbacks, and upstreams are correct |
| One faulty/drifted replica | Drain node, fix, and reintroduce in phases | Remaining nodes handle load and fixed node passes readiness/flows |
| Overloaded database | Cut non-essential load; resolve queries/locks/capacity with DB team | Pool and latency recover without triggering a connection storm |
| Slow LDAP/IdP | Cap retries, address dependency, and communicate affected user scope | Logins from that source resume |
| Widespread wrong client credentials | Fix secret references/effective configs | All client replicas load updated data |
| Retry-driven overload | Restrict retries, apply backoff/jitter, and load-shed properly | Offered load and queues drop sustainably |
| Faulty flow/policy change | Restore verified configuration | MFA/required actions were not inadvertently dropped |
| Failed upgrade | Execute supported recovery/rollback per DB state | Schema, data, sessions, and clients are compatible |

Change one primary variable at a time when conditions allow and record before/after results. If emergency mitigation forces simultaneous measures, explicitly document that root-cause certainty is constrained.

Do not restart all nodes out of habit. When restarts are necessary, use a topology-appropriate plan preserving capacity, readiness, and sequence; wait for proof of node stability before continuing. Do not apply rolling restarts blindly when the database or shared configuration is broken.

## 13. Verifying Recovery Across Multiple Flows

### 13.1. Scoped Smoke Test Suite

| Test | What It Proves |
| --- | --- |
| Discovery from user vantage | DNS/TLS/public endpoints work |
| New login for local user | Basic browser flow and token exchange work |
| Login with MFA | Additional factor remains enforced |
| LDAP/broker user if used | Relevant identity dependencies recovered |
| Refresh from valid session | Session continuation operates per policy |
| Test client credentials | Machine-to-machine issuance works |
| API accepting new token | Issuance and consumer verification connect end-to-end |
| Appropriate logout | Sessions and redirect paths remain intact post-fix |
| Reject wrong credentials/tokens | Recovery did not weaken security checks |

Use test data and test accounts at low rates. Smoke tests are not load tests while a system is recovering.

### 13.2. Checking Across Nodes and Blast Radius

Sample across representative nodes/regions/realms/clients via real access paths. One successful login on an internal admin machine does not prove external internet users or clients in another region have recovered.

Observe across an interval matching the cycle that triggered the fault: refresh peaks, idle connections, sync schedules, or background jobs. Do not close an incident immediately after one green sample if initial symptoms were periodic.

### 13.3. Ramping Traffic Gradually

As traffic increases or jobs resume, watch queues, latency, errors, and the database. Define clear pause/shed thresholds if bad signs reappear.

Do not unleash every client into synchronized retries the moment service returns. Recovery itself can trigger a secondary spike if backlogs arrive all at once.

## 14. Rollback, Data, and Sessions

A configuration change can be rolled back separately, whereas an upgrade with database migrations needs a different procedure. Clarify whether you are rolling back artifacts, configuration, schema, or data.

Restoring a backup can lose legitimate changes made after the backup point, including credentials, roles, clients, and sessions depending on storage model. Assess RPO, integrity, and secrets rotated since that point; do not inadvertently reintroduce untrusted secrets/keys.

Across multiple sites/clusters, use only failover designs built and tested for that version/topology. Do not temporarily attach two clusters to shared data or alter cluster identity mid-incident just to “get a node running.”

Document sessions/transactions that may be unrecoverable and require users to restart. Guided fresh transactions under control are safer than repeating token requests with authorization codes of unknown state.

## 15. Communicating with Service Consumers

Operational updates must answer:

- Which flows and user/client groups are affected?
- What should users do or avoid doing to prevent infinite loops?
- Which applications need to dial back retries or pause jobs?
- What re-login impacts or feature limits do containment measures cause?
- Which states are verified and which scopes remain under investigation?

Never ask users to send passwords, OTPs, tokens, or full callback URLs containing codes for support. Provide an incident code or non-sensitive correlation ID.

Each update should convey meaningful changes: new scope, proven root cause, effective mitigation, or recovery milestones. Avoid changing remediation direction merely to show activity in status updates.

## 16. Timeline and Post-Incident Improvements

A useful timeline includes:

```text
T0: impact begins per evidence
T1: detection/alerting
T2: initial scope classification
T3: containment reduces impact
T4: evidence-backed root cause
T5: recovery measure takes effect
T6: smoke tests and representative scope pass
T7: traffic returns to stable baseline
```

Distinguish initiating causes from amplifying factors. For example, rising database latency was the trigger, whereas unbounded retries multiplying traffic fourfold prolonged the outage.

Improvement actions must be concrete:

| Gap | Verifiable Action |
| --- | --- |
| Liveness only | Add properly scoped readiness and synthetic transactions |
| No grant/client breakdown | Add observability with controlled cardinality and data hygiene |
| Unbounded retries | Enforce budgets/backoff and test transient vs. permanent errors |
| Shared DB pool unbudgeted | Size capacity by replica count and load-test |
| Failover untested | Conduct scoped drills with stop criteria |
| Schema rollback unclear | Document and test supported procedures |
| User impact unknown | Measure journey completion rates beyond HTTP availability |

Every action needs an owner, completion criteria, and verification check. “Increase replica count” is not a valid preventive fix if the bottleneck and load testing remain unaddressed.

## 17. Lab Exercise

In a test environment, select one of three scenarios: controlled slow database, one misconfigured replica, or aggressive client retries when the token endpoint returns transient errors. Do not use production data or traffic.

Steps:

1. Baseline login, refresh, and one machine-to-machine grant used in the lab.
2. Introduce a scoped, time-bounded fault, recording timestamps and stop criteria.
3. Classify impact by realm/client/grant/node rather than looking only at the login page.
4. Correlate health, metrics, proxy logs, and dependency evidence.
5. Select containment that preserves identity checks and bounds retries.
6. Execute a recovery measure matched to the proven cause.
7. Run smoke tests including MFA and wrong-credential rejection, then ramp load gradually.
8. Write the timeline, impact, root cause, and one verifiable preventive action.

The lab is complete when learners identify the failing stage, the evidence behind the chosen measure, and criteria permitting a recovery declaration. Results must state limitations—such as untested multi-site failover or external identity sources—rather than claiming the entire platform was tested.
