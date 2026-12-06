# Risks of disruption, data loss, security, and performance

A deployment can finish technically yet still cause incidents for users. The new version may start successfully yet fail to receive traffic, process data incorrectly, leak sensitive information, or slow the system down until it cannot meet demand. Therefore, evaluating a release requires examining impact throughout the entire transition from the running version to the new version.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this topic places risk identification across the entire deployment lifecycle: from artifacts, configuration, and target environments to health checks, traffic orchestration, and post-release verification. The four risk categories to watch are **service disruption**, **data loss or corruption**, **security breaches**, and **performance degradation**. They can occur independently, yet often interrelate and amplify one another.

## 1. Identifying the four risk categories

### Service disruption

Disruption occurs when users cannot use part or all of a system's functionality during deployment. Outages can last a few seconds, affect a subset of users, or bring the service down completely.

Common causes include:

- The new version fails to start due to missing environment variables, misconfiguration, insufficient permissions, or incompatibility with the target environment.
- Readiness checks fail, preventing instances from receiving traffic; misconfigured liveness checks can cause instances to restart repeatedly.
- Old instances are terminated before new instances are ready, or the system lacks enough capacity while two versions run concurrently.
- In-flight connections close abruptly because instance replacement lacks an adequate draining period.
- Routers, load balancers, DNS, or service discovery send traffic to the wrong destination.
- Dependent services such as databases, queues, or authentication services are unavailable when the new version starts operating.

Disruption is not measured solely by whether servers are running. A service can still return HTTP 200 while a critical feature is broken—for instance, users can log in but cannot complete checkout. Therefore, process health checks must be combined with functional checks and synthetic transactions simulating real behavior.

### Data loss and data corruption

Data risks encompass two distinct situations:

- **Data loss:** written data is deleted, overwritten, never persisted, or unrecoverable.
- **Data corruption (inconsistency):** data still exists but is no longer accurate, is inconsistent across components, or fails to reflect a single valid business state.

Risks commonly emerge during database schema changes, storage migrations, backfill jobs, message format updates, or running multiple application versions simultaneously. For instance, a new version renames a column while old instances still read from it. Dropping the column in the same release causes old instances to fail during a rolling deployment.

Other causes include:

- Migrations run against the wrong environment, in the wrong order, or affect more records than intended.
- Data update jobs run multiple times, lack idempotent handling, or abort mid-run without safe resume mechanisms.
- Two versions update the same record under different rules, causing overwrites or lost updates.
- Queues get re-consumed after recovery, creating duplicate records or repeating a business operation.
- Volumes, buckets, or storage paths are misconfigured; new instances write to ephemeral storage instead of persistent storage.
- Backups are incomplete, stale, or never restoration-tested.

Having backups does not equal having recovery capability. Teams must verify which data is backed up, the most recent recoverable point, recovery duration, and the procedure to bring the application back to a consistent state. Two useful metrics are **RPO (Recovery Point Objective)**, the maximum acceptable data loss measured in time, and **RTO (Recovery Time Objective)**, the target time to restore service.

### Security risks

Deployments modify components that have access to data, networks, and infrastructure. A misconfiguration can expand the attack surface even when application code introduces no new vulnerabilities.

Situations requiring attention:

- Secrets, tokens, or private keys embedded into source code, images, artifacts, logs, or error messages.
- Deployment accounts holding broader permissions than necessary, or new workload permissions not scoped to their duties.
- Admin ports, debug endpoints, internal services, or repositories accidentally exposed publicly.
- Base images and dependency libraries containing known vulnerabilities, or artifacts lacking traceable provenance.
- TLS settings, certificates, network policies, or authentication rules missing or altered unintentionally.
- Deployment workflows allowing unauthorized actors to modify artifacts, alter production configuration, or bypass required approvals.

Security risks affect confidentiality, integrity, and availability alike. For example, a leaked credential can lead to unauthorized access and data tampering; attackers deleting data or exhausting resources can also cause service disruption.

### Performance degradation

A new version may operate stably yet run slower, consume more CPU or memory, generate more queries, or grow queues rapidly. Under heavier load, performance degradation can escalate into errors and outages.

Common causes:

- Cold caches after replacing instances, hitting databases or downstream services with a sudden traffic spike.
- Query, schema, or execution plan changes increasing data access latency.
- CPU, memory, connection pool, or worker limits poorly tuned for the new version.
- Autoscaling reacting slower than traffic growth.
- A change increasing downstream service calls or triggering excessive retries.
- Uneven traffic distribution overloading some instances while others sit idle.
- Migration or backfill jobs competing for resources with user-facing transactions.

Do not rely solely on average response time. Averages can mask a small group of very slow requests. Percentiles such as **p95** and **p99**, error rates, throughput, resource utilization, and queue depth reveal issues much more clearly. Compare these metrics against pre-deployment baselines and defined service level objectives (SLOs).

## 2. Understanding how risks amplify one another

One change can trigger multiple types of incidents. For instance, a migration holding a table lock too long slows down queries. The application times out and automatically retries; the extra requests exhaust the connection pool, error rates surge, and the service may go down. If the deployment team sees only application errors without watching migrations and database resources, the root cause is hard to identify.

The diagram below illustrates a potential incident cascade:

~~~mermaid
flowchart TD
    A["Schema change or migration"] --> B["Queries blocked or slowed"]
    B --> C["Latency and timeouts rise"]
    C --> D["Application retries more"]
    D --> E["Connection pool and resources saturated"]
    E --> F["Error rate spikes, service disrupted"]
    A --> G["Old and new versions incompatible"]
    G --> F
    F --> H["Application rollback"]
    H --> I["Schema remains in new state"]
    I --> J["Old version keeps failing if incompatible"]
~~~

Relationships to evaluate before releasing:

| Change or condition | Cascading risks that may arise |
| --- | --- |
| Misconfigured endpoint or credential | Startup failure, connection errors, retries, and disruption |
| Table-locking migration or overly fast backfill | Latency spike, connection exhaustion, throughput drop |
| Two versions incompatible on schema or messages | Processing errors, data corruption, difficult rollback |
| Overly broad workload permissions | Unauthorized access, data leak, or tampering |
| Cold cache and low headroom | Load surges into dependencies, performance degradation |

Accordingly, risk assessment must look at direct causes, cascading effects, and whether issues can be detected before users are impacted.

## 3. Assessing risk levels before deployment

One practical approach is rating each risk by **likelihood** and **impact**. A low, medium, and high matrix helps prioritize mitigation. This is a discussion aid; scores do not replace understanding architecture, data, and business logic.

| Risk category | Assessment question | Impacts to consider | Detection signals |
| --- | --- | --- | --- |
| Disruption | If new instances fail to become ready, are enough instances left serving? | Users cannot access features or transactions are interrupted | Readiness failures, rising error rates, failed probes, traffic not reaching instances |
| Data | What data could a migration lose, overwrite, or corrupt? To what point can we recover? | Lost transactions, inconsistent data, wrong reports, or unrecoverable state | Record count mismatches, constraint errors, duplicates, reconciliation discrepancies |
| Security | Are new artifacts, secrets, permissions, and endpoints controlled? | Information leaks, unauthorized access, data modification or deletion | Scan alerts, unusual permissions, denied access, or suspicious access logs |
| Performance | Does the new version consume more resources or create higher dependency load? | Increased latency, reduced throughput, higher cost, or overload | Rising p95/p99, high CPU/memory, pool exhaustion, growing queue backlog |

When prioritizing, also weigh blast radius, detection time, reversibility, and dependencies on other systems. A change with low failure probability that could cause irreversible data loss still warrants high priority.

Each major risk should have:

1. A description of causes and affected components.
2. Impact on users, data, and business operations.
3. Preventive measures and monitoring signals.
4. Rollout stop thresholds or incident trigger conditions.
5. An assigned owner and a verified recovery plan.

## 4. Mitigating risk across the release lifecycle

### Before deployment

- **Define change scope:** list affected services, databases, queues, storage, network rules, secrets, and dependencies. Identify critical functions and user segments affected if an incident occurs.
- **Check compatibility:** ensure old and new versions can coexist during rollout. Check compatibility across APIs, schemas, message formats, configuration, and protocols between components.
- **Prepare data:** review migration plans, data volume, lock duration, safe rerunnability, and outcome reconciliation. Take appropriate backups and run restoration tests.
- **Check security:** scan artifacts and dependencies, manage secrets through approved mechanisms, restrict permissions by least privilege, and review endpoints and network rules.
- **Check capacity:** run tests appropriate for expected load; configure resource limits, connection pools, and autoscaling thresholds. Record baselines for latency, error rate, and resource usage.
- **Prepare observability and recovery:** identify dashboards, alerts, on-call responders, rollout stop criteria, rollback or roll-forward plans, and incident communication channels.

### During deployment

- Deploy to small groups or a slice of traffic first to limit blast radius.
- Bring new instances into service only after readiness checks and required functional checks pass.
- Monitor application, infrastructure, database, queue, and dependency metrics together.
- Compare errors, p95/p99 latency, throughput, and resource usage against baselines; watch sustained upward trends rather than a single sample.
- Halt rollout expansion when defined thresholds are reached, data shows signs of corruption, or security issues are detected.
- Ensure old instances drain properly so in-flight requests have time to finish and connections close safely.

Rolling, canary, and blue-green strategies reduce risk, yet do not automatically guarantee zero-downtime deployments. Outcomes still depend on headroom capacity, health check design, cross-version compatibility, and traffic shifting mechanics.

### After deployment

- Run smoke tests and verify critical business flows with appropriate test data or transactions.
- Reconcile data before and after migration; check for missing, duplicate, or mis-stated records and stuck jobs.
- Confirm secrets, access permissions, certificates, endpoints, and network policies are in the intended state.
- Watch SLOs, p95/p99, error rates, throughput, resources, and backlogs long enough to observe live traffic.
- Inspect logs and alerts for bugs surfacing only under traffic or background jobs.
- Remove old versions, old columns, compatibility config, or temporary resources only after confirming nothing still depends on them.

## 5. Choosing the right recovery approach

**Rollback** returns the application or configuration to a previous version. This works well when the new version causes bugs and the old version remains compatible with current data and infrastructure states.

**Roll-forward** fixes the bug with a newer version or change. This approach is often suitable when data changes have been applied and cannot be safely reversed, or when the old version is no longer compatible.

Never assume an application rollback restores the entire system. A deployment may have altered schemas, written data in a new format, published messages to queues, or updated external resources. Before rolling back, determine:

- Can the old version read and write the current data state?
- Did the migration perform destructive or irreversible data transformations?
- Do writes need to pause, queues need handling, or transactions need reconciliation?
- If restoring from backup is necessary, how will data created after the backup timestamp be handled?
- Who authorizes rollback, who verifies the outcome, and what criteria allow reopening traffic?

For database changes, a safer deployment pattern is **expand–migrate–contract**:

1. **Expand:** add new structures compatibly with the old application, such as adding new columns or tables without removing active structures.
2. **Migrate:** deploy an application able to work with both old and new structures; convert data in batches safely resumable and reconciled.
3. **Contract:** only after confirming all instances and jobs have moved to the new structure, remove the old structure in a separate release.

This creates a window for versions to coexist and makes application rollbacks more predictable. Even so, it still requires a data handling plan, migration load testing, and real compatibility verification.

## 6. Example: schema change for an ordering service

Suppose the ordering service moves status information from a **status** column to an **order_state** column. During a rolling deployment, some new instances are running while old instances still serve requests.

If the migration drops **status** immediately upon adding **order_state**, old instances will fail when reading or writing orders. Rolling back the image to the previous version also fails to resolve it because the column required by the old version has been deleted. If the new application simultaneously writes data under different rules, orders can end up in inconsistent states.

A more cautious sequence:

1. Add **order_state** while keeping **status**, ensuring the new schema still supports the old application version.
2. Deploy an application version compatible with both columns. Clearly define which column is the source of truth at each stage and how synchronization works.
3. Convert historical records in small batches; track progress, errors, and job rerunnability.
4. Reconcile order counts and states, testing creation, update, cancellation, and refund flows.
5. After all old instances are gone and data has stabilized, deploy a step stopping usage of **status**.
6. Drop **status** only in a later release once confirmed no queries, jobs, or reports depend on it.

This example shows a release plan must cover the ordering of both application and data changes. Checking that a new image starts up is not enough to declare a deployment safe.

## 7. Pre-closure release checklist

- [ ] Critical functions pass both health checks and business checks.
- [ ] Traffic shifted properly; old instances drained and stopped as planned.
- [ ] No signs of data loss, duplication, or inconsistency after migration.
- [ ] Backups and recovery plans meet defined RPO and RTO.
- [ ] Secrets, permissions, endpoints, and network configuration verified.
- [ ] Latency p95/p99, error rates, throughput, CPU, memory, and backlog within acceptable thresholds.
- [ ] Alerts, logs, and dashboards show no unexplained abnormal trends.
- [ ] Decision to proceed, roll back, or roll forward recorded with an assigned owner.

## Conclusion

A safe release must simultaneously protect service availability, data integrity, system security, and performance. Deployment teams must anticipate how changes affect concurrently running components, set clear observability signals and stop thresholds, and verify outcomes after shifting traffic. When data plans and recovery procedures are prepared alongside artifacts and configuration, incidents can be caught early and contained within controllable bounds.
