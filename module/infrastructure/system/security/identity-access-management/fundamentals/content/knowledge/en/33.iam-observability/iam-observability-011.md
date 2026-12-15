# Identity store health: monitoring identity store health in IAM

## 1. Identity store health is more than “still reachable”

An identity store holds identity data used by the IAM system, such as account identifiers, active status, user attributes, group memberships, or links to other identity sources.

Depending on architecture, this store may be a directory, an application database, an authentication provider's identity store, or a collection of multiple systems. Do not assume every identity store holds passwords, sessions, and all access permissions in one place.

Identity store health describes the store's ability to deliver accurate, sufficiently fresh data within acceptable time to the flows that depend on it. A successful network connection verifies only a tiny fraction of that requirement.

For example, An Binh's contract application can still read the directory, yet a replica has not received an account-lockout update. An offboarded employee may still appear active at one read endpoint. The store still responds quickly, yet the data serving security decisions does not meet requirements.

Conversely, data may be accurate while queries run so slowly that logins, authorization evaluations, or account provisioning time out. Therefore, observe availability, performance, correctness, and freshness simultaneously.

## 2. Placing the identity store in its dependency flow

An illustrative architecture:

~~~mermaid
flowchart LR
    A[Identity lifecycle source] --> B[Sync and provisioning flow]
    B --> C[Primary identity store]
    C --> D[Replica or read endpoint]
    D --> E[Auth and policy evaluation service]
    E --> F[Applications and resources]
    D --> G[Attribute or membership cache]
    G --> E
~~~

This diagram does not require every system to have all components. It helps frame the question: what data passes through where before affecting access?

Before building a dashboard, determine:

| Question | Why you need to know |
| --- | --- |
| Which source is authoritative for each attribute? | Avoid treating a replica as the final source of truth |
| Which flows read directly and which use caches? | Understand why apps keep working when the store fails |
| Which point receives account-lock or membership changes? | Locate propagation lag for security changes |
| Which replicas serve which regions or applications? | Prevent aggregation from hiding one failing region |
| Which components write and which are read-only? | Choose appropriate probes and operational permissions |
| When a dependency fails, how does each flow behave? | Understand impact on accessibility and access control |

Successful logins do not prove every identity store operation is healthy. Existing sessions, caches, or another identity provider may keep parts of the system working for users.

Similarly, login failures do not automatically prove the identity store is broken. Causes can also lie in client config, authentication factors, network, policy, or session creation.

## 3. Dimensions to observe

Observability can be divided into complementary dimensions:

| Health dimension | What to verify | Example signals |
| --- | --- | --- |
| Availability | Can required operations complete? | Error rate, timeouts, lost connections |
| Latency | Do results arrive in time for caller flows? | Latency distribution by operation |
| Resources and queues | Is the component nearing operational limits? | Connections, queues, memory, storage capacity |
| Data correctness | Do results match expected state? | Record checks, schema, membership verification |
| Freshness and convergence | How fast do changes reach where they are used? | Sync lag, backlog age, version probes |
| Operability and recovery | Can the system be maintained and restored? | Certificates, backups, recovery drill results |

Do not collapse everything into a single green light without stating conditions. A store may read well while failing writes; a replica may serve queries while being too stale; a service may be healthy in one region and unavailable in another.

If a composite status is needed, pair it with cause and scope. “Degraded because region A replica is lagging on updates” is far more useful than “health = 70”.

## 4. Distinguishing liveness, readiness, and functional checks

Three check types answer different questions:

| Check | Question | Limitation |
| --- | --- | --- |
| Liveness | Is the process alive per internal criteria? | Does not prove required data is accessible |
| Readiness | Should this instance receive expected traffic types? | Depends on what conditions are actually checked |
| Functional probe | Does a representative operation return expected results? | Covers only the chosen path and data |

A health endpoint returning HTTP success does not prove it checked the identity store. Know what that endpoint checks, which connection path it uses, and whether it hits a cache.

A functional probe can read a known synthetic record along the exact path a service uses. Expected results are not just “throws no error,” but also matching identifier, matching status, or matching check version.

However, reading one small record does not prove complex membership queries are healthy. Multiple probes representing key operation types may be needed, with controlled load and scope.

Probes should use dedicated identities with least privilege. Avoid using global admin accounts just to check whether a basic read succeeds.

If write checks are required, use only synthetic objects in a dedicated scope and defined procedure. Never modify real user attributes, grant sensitive permissions, or alter production memberships to check health.

Probes must also have timeouts, rate limits, and count limits. When a store is already overloaded, thousands of extra probes can worsen the situation.

## 5. Measuring operations instead of connectivity alone

An identity store can support multiple operations with distinct costs and meanings:

- Exact-identifier reads.
- Filtered searches.
- Reading memberships or group relationships.
- Verifying credentials if architecture uses that capability at the store.
- Creating, updating, disabling, or deleting records.
- Receiving and applying sync changes.

Separate latency and outcomes by meaningful operation groups. Large search queries should not obscure charts of simple point lookups.

Distinguish three outcome layers:

| Layer | Example |
| --- | --- |
| Connectivity and protocol | Connection failed, timeout, server error |
| Operation result | Found, not found, operation denied by client permissions |
| Business meaning | Does the returned record have the right account and status needed? |

“Not found” can be a completely valid outcome when looking up a non-existent identifier. Treat it as a correctness error only when there is evidence the record should exist within the checked scope and time.

An operation denied because the client lacks permission also does not mean the store lost availability. Track it separately to detect credential or service-permission configuration issues.

Retries can mask initial errors while increasing latency and load. Observe both application-level call outcomes and underlying store attempts, named clearly so the two units are not mixed.

## 6. Reading latency, errors, and saturation together

Average latency easily hides very slow queries. Percentiles like p95 or p99 reveal the tail of the distribution, provided operation scope and measurement method are stated clearly.

Distinguish:

- Client wait time to acquire a connection.
- Network send and receive time.
- Store-side processing time if a matching metric exists.
- Total application-side operation time, including retries if any.

A server-side query may be fast while the application remains slow waiting on a connection pool. Looking only at the server can send operations chasing the wrong place.

Do not report latency only for successful calls while ignoring timeouts. A clean p99 chart can coexist with a high failure rate. View latency and outcomes in the same context.

Resource signals often explain fluctuations:

| Signal | Investigation direction |
| --- | --- |
| Active connections near limit | Connection leaks, undersized pool, or rising client count |
| Pool wait time rising | Slow dependency or resource contention |
| Queues growing continuously | Arrival rate exceeds processing capacity |
| High CPU with slow search queries | Filters, indexes, or query load changed |
| Storage capacity nearly full | Risk of write errors, logging failures, or background job issues |
| Errors after a deployment | Connection config, schema, certificates, or query behavior changed |

These observations are starting points for investigation, not automatic conclusions. Correlate timing, scope, and deployment changes.

Do not average p99 values across multiple instances and call it the system-wide p99. For an overall percentile, use an aggregation method suited to the collected latency data format.

## 7. Data freshness and change propagation lag

In IAM, stale data can delay both granting legitimate access and blocking revoked access.

An account disablement can pass through milestones:

| Milestone | Illustrative timestamp |
| --- | --- |
| Lifecycle source confirms account must be disabled | 09:00:00 |
| Primary store records new state | 09:00:20 |
| Replica serving application reflects new state | 09:01:10 |
| Application enforcement point observes and applies change | 09:02:00 |

From these milestones:

~~~text
Source-to-primary store lag = 20 seconds

Primary-to-replica lag = 50 seconds

Source-to-observed enforcement lag = 120 seconds
~~~

These three quantities do not substitute for one another. Low replication lag does not prove the entire account-disablement process is complete.

The final milestone must also be defined carefully. An application refusing new sessions can differ from previously issued sessions or tokens ceasing to be accepted. Actual impact depends on session, cache, and policy-evaluation mechanics.

Timestamps across machines can drift. When using them to compute lag, understand time-sync quality and how skew is handled. In some systems, change versions or event processing offsets track ordering better, provided the system's supported mechanism is used.

Do not use a file's modified timestamp as a proxy for when security data became effective if those two milestones do not share the same meaning.

## 8. Healthy replication does not guarantee data accuracy at every read point

A replica can receive heartbeats yet fail to apply a batch of changes. A sync stream can keep running while an errored record is left behind.

Questions to ask include:

- How far has the replica received and how far has it applied?
- Are any changes failing or being skipped?
- What is the age of the oldest unprocessed change?
- Are delete or disable changes propagated completely?
- Does routing send applications to an overly stale read endpoint?
- After a disruption, did catch-up sync finish according to rules?

“Most recent event processed a few seconds ago” does not prove there is no old backlog. A pipeline can process new events while critical earlier events stay stuck elsewhere.

Similarly, an empty queue does not prove data is accurate if events were never emitted, were lost before the queue, or were dropped unprocessed.

To verify convergence, synthetic data with expected versions can be observed at each read endpoint. Know which replica the probe reads and whether caches sit in front of it.

For sensitive changes like privilege reductions or account locks, set freshness targets according to the impact of delay. Do not assume one target fits every attribute.

## 9. Caches and failover can mask outages

Caching typically reduces load and preserves performance, yet complicates health interpretation.

While cache still holds entries, most requests can succeed even when the store is unreachable. The outage surfaces only when cache expires, encounters new identities, or needs uncached data.

Also observe hit rate, miss rate, data age, and behavior when refreshes fail. A cache hit does not by itself prove the data is fresh enough for the current security decision.

Negative caching must also be accounted for: a cached “does not exist” result can keep a newly created account unrecognized for a period.

Failover must weigh availability against freshness of the fallback target. Switching to a fast-responding replica missing permission revocations can create an undesirable security state.

Do not assume that when the identity store fails, applications may skip account checks or widen permissions. Behavior during dependency failure must be designed upfront per flow, with clear scope, time bounds, and auditability.

Even choosing to deny access when data is insufficient must be understood operationally. The goal is enforcing defined policy under failure conditions, rather than improvising policy changes during an outage.

## 10. Write and sync flows in the identity lifecycle

Monitoring only reads misses problems in write flows.

For example, existing users can still sign in, yet new account creation is stuck. Or approved membership changes have not reached the target store. The system looks fine if dashboards only watch successful logins.

Useful signals for provisioning and update flows include:

| Signal | Meaning |
| --- | --- |
| Pending changes count | Volume of unfinished work |
| Oldest pending change age | Whether requests are piling up for long |
| Source-to-target duration | End-to-end latency for an update type |
| Errors by reason category | Schema, mapping, write permissions, or dependencies |
| Retry counts | Instability level and extra load |
| Records needing reconciliation | Gap between desired and actual state |

Separate change types: creations, attribute edits, privilege additions, privilege reductions, disablements, and deletions. The same lag can carry different impact across types.

After retries or catch-up runs, know whether operations created duplicate records or reapplied obsolete changes. Stable identifiers, idempotency rules, and reconciliation reduce these risks.

Do not equate “request sent to target” with “update completed.” Name measurement milestones strictly by the evidence actually obtained.

## 11. Data correctness and schema

A store can still return success while supplying unsuitable data for IAM.

Types of issues include:

- Identifiers mis-mapped or duplicated within a scope requiring uniqueness.
- Missing required attributes.
- Memberships not reflecting confirmed changes.
- Status values translated incorrectly between source and target.
- Schema changes breaking application search filters.
- Truncated or paginated results mistaken by the client as complete.
- A sync step overwriting attributes managed by another authoritative source.

You do not need to read all personal data to detect every issue. Combine schema checks, aggregate counts, synthetic data, and targeted reconciliation within authorized permissions.

When verifying memberships or attributes, understand store semantics: nested groups, search scopes, or derived rules can affect outcomes. Do not treat a simple read as all effective permissions.

Correctness checks need clear expected state. Without knowing what a valid record should look like, a discrepancy between two systems is merely a clue to explain, not proof of which system is wrong.

## 12. Protecting observability data and access paths

Observing identity stores often touches sensitive information about people and permissions. Collect enough to operate without turning observability into an uncontrolled copy of the identity store.

Metrics should use bounded dimensions, such as operation group, environment, read-endpoint role, and outcome group.

Illustrative naming example:

~~~text
iam_identity_store_operations_total{
    operation="lookup",
    outcome="timeout",
    environment="production",
    store_role="read_replica"
}

iam_identity_store_pending_changes

iam_identity_store_oldest_pending_change_age_seconds
~~~

Metric names must include definitions: whether counting client-side or server-side operations, where backlog age is measured, and what cases are excluded.

Do not put emails, personal identifiers, verbatim query filters, tokens, or credentials into metric labels. Diagnostic logs should also avoid recording full identity records or bind requests.

If detailed data is needed for investigation, use appropriate references in access-controlled audit logs. Being able to link records does not mean everyone viewing a dashboard has permission to view the corresponding identities.

Technical dependencies also need monitoring: expiring certificates, trust changes, DNS, system clocks, connector credentials, and network access permissions. A connection authentication failure caused by an expired service credential can make the store appear down even while serving other clients.

## 13. Backups and recoverability are part of operational health

“Backup succeeded” only says a job reported success by its own criteria. It does not prove data can be fully restored to serve critical IAM flows.

Know the latest backup timestamp, protected scope, ability to decrypt or access recovery data, and results of recovery drills.

Two targets usually need clarity: acceptable recovery time and acceptable data loss. Appropriate values depend on the store's role and the impact of missing or stale identity data.

Restoring an old snapshot can reintroduce disabled accounts or memberships revoked after the snapshot time. Therefore, technical restoration alone is not enough to return a store immediately to serving access.

Recovery procedures must account for reconciliation against authoritative sources, applying missing security updates, and verifying state before returning read endpoints to production traffic.

Drills should occur in controlled scopes to avoid restored old stores accidentally syncing or serving live authentication. Backup data and recovery credentials also require protection commensurate with the sensitivity of the primary store.

## 14. Example of reading a multi-signal dashboard

An Binh runs a probe reading known synthetic records via the service's lookup path. Within an observation window, 10,000 checks are classified:

| Outcome | Checks |
| --- | ---: |
| Returned expected result | 9,900 |
| Timeout | 70 |
| Unavailable error | 20 |
| Operation succeeded yet expected record missing | 10 |

Looking only at protocol-level completed operations, the team might compute:

~~~text
(9,900 + 10) / 10,000 = 99.1%
~~~

Yet the probe's expected-result success rate is:

~~~text
9,900 / 10,000 = 99.0%
~~~

These are two different measurements. The example assumes all probe records have clear expected states within the test scope; do not treat “not found” as an error for every real query.

Simultaneously, the dashboard shows p99 rising in one region, pending-change age increasing, and the sync source still sending heartbeats. The team does not conclude the pipeline is healthy merely from heartbeats.

They cross-check read endpoints and discover one replica lagging in applying changes. Next, they assess impact on account-disablement and membership updates at the exact applications using that replica.

The fact that most users can still sign in is treated as a blast-radius signal, not evidence that the incident is unimportant.

## 15. Impact-based alerting and investigation

Alerts should clearly state what is impacted and the first check step. Availability alerts can be separated from stale-data or unconverged-security-update alerts.

Situations warranting attention include:

- Critical operations exceeding error or latency targets within a defined window.
- Privilege-reduction or disablement changes stuck pending too long.
- Replicas serving traffic while failing freshness requirements.
- Backlog growing steadily or failed records left unhandled.
- Functional probes returning incorrect results.
- Observability sources stopping data emission.
- Certificates or connection credentials approaching action thresholds.
- Recoverability unverified within the defined operational cycle.

No single latency or lag threshold fits every store. Tie targets to operation types, dependent flows, and consequences of stale data.

An investigation sequence can include:

1. Determine scope: which regions, read endpoints, operations, and clients are affected.
2. Check telemetry quality to avoid mistaking missing data for zero errors.
3. Cross-check connectivity, operation outcomes, and data correctness.
4. Inspect pools, queues, resources, replication, and sync flows.
5. Correlate deployments, configuration, schema, and credential changes near onset time.
6. Assess impact on sign-in, provisioning, and access-revocation updates.
7. Execute defined recovery actions and re-verify on the live usage path.

Mass restarts, switching replicas, or relaxing security checks can each alter incident impact. Remediation actions must be grounded in root cause and data state, not just wanting a health indicator to turn green.

## 16. Scenarios to test measurements

| Scenario | What must be observable |
| --- | --- |
| Process running while store connection fails | Liveness distinguished from actual dependency |
| Cache still holds entries when store disconnects | Scope masked by cache is visible |
| Lookups fast while membership reads slow | Operation groups separated |
| Query finds no non-existent identifier | Valid result not auto-treated as store error |
| Probe misses known record | Correctness signal exists beyond protocol status |
| Replica readable yet lags on updates | Freshness signal present at that read endpoint |
| Heartbeat active while an old change is stuck | Backlog age and per-update-group errors visible |
| Retries climb after deployment | Extra load and end-to-end impact visible |
| Account locked at source | Defined propagation and enforcement milestones tracked |
| Old snapshot restored | Missing security updates verifiable |
| Collection system disrupted | Shows missing data instead of defaulting healthy |
| Inspect metric labels and logs | No credentials or excess identity data |

A healthy identity store serves IAM operations with meaningful data that is fresh enough for the decision being made. Observing along the data path helps operations teams understand not only whether the store answers, but whether identity state accurately supports authentication, authorization, and access termination.
