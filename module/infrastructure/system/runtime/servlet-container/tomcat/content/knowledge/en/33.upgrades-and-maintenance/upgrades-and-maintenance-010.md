# Canary Deployment, Observation, and Rollback Readiness When Operating Apache Tomcat

An Apache Tomcat upgrade or Java web application release is considered safe only when the operations team can roll out the new version incrementally, detect anomalies early, and restore the stable version within a defined time window. A deployed WAR or an open HTTP port alone does not prove the system is ready to take full traffic.

This lesson explains how to organize canary deployment, post-deployment observation, and rollback readiness for systems running Apache Tomcat. The process applies to Tomcat version upgrades, JDK changes, connector settings, shared libraries, and WAR releases. Each change requires a defined test scope, evaluation signals, stop criteria, and recovery plan established in advance.

## 1. Distinguishing Canary, Rolling, and Blue-Green

Canary deployment routes a new version to a small slice of traffic or a small group of instances before expanding. The goal is to catch failures under production conditions with a bounded blast radius.

Three common deployment strategies:

| Strategy | How It Works | When Appropriate | Control Points |
|---|---|---|---|
| Canary | Route one instance or a small percentage of traffic to the new version, then increase gradually | Load balancer, routing capability, and per-version metrics exist | Compare canary against stable group; maintain traffic caps and stop conditions |
| Rolling | Replace instances in the cluster one at a time while remaining instances keep serving | Multi-instance cluster with equivalent nodes and spare capacity | Remaining capacity, session compatibility, and drain time |
| Blue-green | Maintain two environment groups; shift traffic from old to new once the new group passes validation | Can run two groups concurrently and switch routes quickly | Data, config, session, resource sync, and parallel running cost |

Canary is a way to limit risk by traffic; rolling and blue-green are ways to organize instance or environment replacement. They can be combined—for example, standing up a new Tomcat group in blue-green style, shifting 1% of traffic to it as a canary, and gradually expanding.

Not every system needs percentage-based canary routing. A low-traffic internal service can canary on a single instance using synthetic tests and specially routed pilot users. What matters is that the new version can be verified independently and its blast radius stays controlled.

## 2. Pre-Release Preparation

### 2.1. Define Exactly What Is Changing

A release can span multiple components: JDK, Tomcat, WAR, libraries in `lib`, `server.xml` settings, TLS certificates, environment variables, datasources, or database schemas. Changing too many components simultaneously makes root-cause analysis harder when failures occur.

Create a release record containing at least:

- Current Tomcat, JDK, and application versions; corresponding target versions.
- WAR artifact or installation package, hash, and build source.
- Modified config files, environment variables, and JVM flags.
- Schema, data, or external configuration changes.
- First target instances or pilot user cohort.
- Owners responsible for deployment, monitoring, go/no-go decisions, and rollback execution.
- Minimum observation window, acceptance criteria, and stop triggers.
- Most recent stable version along with artifact/config locations and recovery instructions.

Artifacts must have immutable identifiers. Never overwrite a released WAR with different contents while reusing the same name or version. Record checksums to confirm the deployed file matches the tested file.

~~~bash
sha256sum app-2.4.0.war
~~~

On Windows, you can use:

~~~powershell
Get-FileHash .\app-2.4.0.war -Algorithm SHA256
~~~

### 2.2. Verify Tomcat and JDK Compatibility

Cross-reference the target Tomcat version with supported JDKs, Servlet/Jakarta Servlet versions, application libraries, and integrated components. Read the migration guide and changelog of the target version, especially for major version upgrades.

An important change is the boundary between Tomcat 9 and Tomcat 10: Tomcat 10 switches from the Java EE `javax.*` namespace to `jakarta.*` for corresponding APIs. Applications and dependent libraries must be converted or rebuilt accordingly. Never assume a WAR runs on a newer Tomcat simply because it ran on an older one.

Check further:

- `server.xml`, connectors, executors, realms, resources, valves, and hosts.
- TLS protocols, ciphers, keystores, truststores, and certificate configuration.
- Logging, JULI, Logback/Log4j, and application logging libraries.
- JDBC drivers, connection pools, JNDI resources, and libraries placed in `CATALINA_HOME/lib` or `CATALINA_BASE/lib`.
- JVM options, GC, heap, direct memory, system properties, and environment variables.
- Session persistence, sticky sessions, or session replication mechanisms.
- Health endpoints, reverse proxies, load balancers, firewalls, and management ports.

Default configurations can change between releases. Compare current settings against the target version's sample configuration and document which values are kept, altered, or removed. Do not copy an old `server.xml` verbatim to a new version without reviewing changed attributes and elements.

### 2.3. Establish a Pre-Deployment Baseline

A baseline captures the stable version under representative load. Collect it over a window long enough to reflect normal variance:

| Metric Group | Data to Record |
|---|---|
| Traffic | Requests/sec, requests per endpoint, request-type distribution |
| Latency | p50, p95, p99, per-endpoint response time |
| Reliability | HTTP 5xx, timeouts, application errors, request success rate |
| JVM | Heap after GC, Metaspace, thread count, CPU, GC pauses, and GC frequency |
| Tomcat | Busy threads, total threads, request count, error count, processing time |
| Dependencies | Connection pools, database latency, external service errors, queue depth |
| Infrastructure | CPU, RSS, container memory, network, disk, and resource limits |

Record both absolute counts and rates. For example, 5xx errors rising from 1 to 3 means something very different from rising from 100 to 300 when traffic also tripled. When comparing two groups, compute error rates over total requests and compare identical endpoint groups or request types.

Do not apply one blanket threshold to every application. Base targets on SLOs, baselines, real traffic, and recovery capability. For example, if normal p95 is 180 ms and the SLO allows up to 400 ms, the release team can set an alert threshold below the SLO limit to leave time to halt rollout.

### 2.4. Verify Rollback Capability Before Release

Rollback must be executable via a rehearsed procedure with old artifacts and configs ready. Before starting, verify:

- The stable version's WAR or image remains accessible.
- The old Tomcat and JDK packages, or old instances, remain ready.
- Old configuration is stored alongside the release version.
- Traffic can be shifted back to the old group or the old instance restarted.
- The database remains compatible with both old and new application versions during rollout.
- Sufficient capacity exists to carry load when one instance group is drained from the load balancer.
- Executors know the exact commands, paths, sequence, and post-rollback verification steps.

Having a backup alone does not equal having a rollback plan. Define expected recovery time, what data could be lost, which actions are irreversible, and how in-flight requests are handled.

## 3. Preparing the Tomcat Environment for Canary Deployment

### 3.1. Separate Binaries, Configuration, and Runtime Data

Tomcat supports separating `CATALINA_HOME` and `CATALINA_BASE`:

- `CATALINA_HOME` holds the Tomcat binaries.
- `CATALINA_BASE` holds an instance's configuration, applications, logs, temp directories, and runtime data.

This separation helps manage multiple instances or swap Tomcat binaries by version while keeping instance-specific configs. During an upgrade, install the new Tomcat version into a new `CATALINA_HOME` directory, then configure a reviewed `CATALINA_BASE` for that version.

Do not share the same `webapps`, `work`, `temp`, or log directories across two concurrently running instances. Each instance needs dedicated ports, PID, runtime directories, and writable resources. Never let two processes deploy or write into the same WAR/`docBase` location.

### 3.2. Prepare Two Independent Instance Groups

For example, the stable group and canary group can sit behind the same load balancer:

~~~text
                         +----------------------+
Client ---------------->| Load balancer / proxy |
                         +----------+-----------+
                                    |
                     +--------------+--------------+
                     |                             |
               Stable group                  Canary group
               Tomcat A, B                   Tomcat C
               WAR 2.3.5                     WAR 2.4.0
               Old JDK/Tomcat                New JDK/Tomcat
~~~

This topology lets you route requests to each group and compare metrics by version. With a single instance, use a production-like staging environment or a dedicated instance receiving pilot traffic.

Clearly define session handling. Sticky sessions may keep one user on the old group while another lands on the new group. If sessions are incompatible between versions, never route requests from the same session randomly across both groups. Use a dedicated pilot user group, drain old sessions, or design backward-compatible sessions.

### 3.3. Verify Readiness Before Receiving Traffic

A new instance enters the load balancer only after passing these steps:

1. JVM boots with the intended JDK, flags, and memory limits.
2. Tomcat starts without configuration, port-binding, or classloading errors.
3. Application completes deployment; no datasource, JNDI, listener, or servlet initialization errors remain.
4. Application health check reports ready.
5. Key business flows, database, and dependent services pass checks.
6. TLS, hostname, certificate chain, and reverse proxy connectivity pass checks.
7. Metrics, logs, and traces are tagged with instance, environment, and version identifiers.

Separate **liveness** and **readiness** if your platform supports both. Liveness answers whether the process is alive; readiness answers whether the instance qualifies to receive requests. A JVM may be alive while the application is still initializing or has lost database connectivity, in which case it must not take traffic.

## 4. Incremental Canary Rollout

### 4.1. Put One Instance into Canary

Start with a single instance or a small user cohort. Percentages like 1%, 5%, 10%, or 25% are only examples; pick percentages based on total traffic, instance count, risk level, and observability.

With reverse proxies supporting upstream groups, define separate stable and canary groups and tune weights. Exact syntax depends on Nginx, Apache HTTP Server, ingress controller, or load balancer in use. Never edit production configs directly without syntax validation and a prepared restoration path.

Each percentage increase needs an observation window. The window must be long enough to collect representative request samples, covering critical flows and relevant periodic tasks. For low-traffic systems, supplement data using synthetic tests or controlled manual verification.

### 4.2. Run Smoke Tests and Business Verification

Once the new instance is ready, quickly verify critical paths:

~~~bash
curl -fsS https://canary.example.internal/health/ready
curl -fsS https://canary.example.internal/api/version
~~~

These endpoints are illustrative; substitute your environment's actual addresses. Never treat HTTP 200 from Tomcat's default page as proof the application works properly.

Smoke tests should verify:

- Health endpoint and build/version reporting endpoint.
- Login, authentication, and authorization.
- One read flow and one write flow suited to the test environment.
- Upload/download if supported by the application.
- Sessions, cookies, redirects, and timeouts.
- JDBC/JNDI and external service connections.
- Background tasks, schedulers, or message consumers if launched with the application.
- TLS, headers, compression, and reverse proxy if within change scope.

For write operations, use test accounts and cleanable test data. Avoid running smoke tests that create real transactions, send real emails, or trigger irreversible actions without safeguards.

### 4.3. Ramp Traffic Through Decision Gates

An illustrative rollout can be divided into stages:

| Stage | Canary Traffic Share | Gate to Advance |
|---|---:|---|
| Startup | 0% | New instance starts; readiness and smoke tests pass |
| Small canary | 1–5% | No critical errors; metrics within defined thresholds |
| Expansion 1 | 10–25% | Sufficient request sample; p95/p99 and error rate do not degrade significantly |
| Expansion 2 | 50% | JVM, Tomcat, and dependencies stable across representative load cycle |
| Complete | 100% | Prior gates pass; capacity, sessions, and background tasks verified |

Percentages in this table are examples for traffic-splitting systems. Never advance solely because a fixed timer expired. If request volume is insufficient or peak hours have not occurred yet, hold the percentage and keep observing.

As traffic increases, check remaining capacity in the stable group. Removing too many instances from the old group can overload it and trigger a secondary outage even while the new group behaves well.

## 5. Observing During and After Deployment

### 5.1. Compare Canary Against Stable

Observe canary and stable over the same time window, under the same load conditions and request types. A cluster-wide aggregated dashboard can mask failures occurring only on the new version.

Attach labels such as `service`, `environment`, `version`, `instance`, `route`, and `deployment_id` to metrics, logs, or traces. Do not put sensitive user data into high-cardinality labels.

Key signals:

| Signal | Interpretation |
|---|---|
| HTTP 5xx rate | Sudden spike on canary can indicate application, config, or dependency errors |
| Timeouts and connection errors | Can stem from connectors, pools, TLS, DNS, database, or external services |
| p95/p99 latency | Detects slow requests even when average latency remains low |
| Request throughput | Unusual drop can signal rejected requests, misrouting, or exhausted thread pools |
| CPU and RSS | Compare at identical load; sharp increases may indicate CPU-heavy code or native memory growth |
| Heap after GC and GC pauses | Detects rising allocation rate, growing live set, or longer pauses |
| Busy threads and queues | Shows processing pressure, connector bottlenecks, or downstream stalls |
| Database pool | Check active, idle, pending, timeouts, and borrow wait times |
| Sessions and authentication | Detects lost sessions, repeated logins, or cookie compatibility errors |

Average latency can hide a slow tail of requests. Prioritize p95/p99, break down by endpoint, and check request distribution across groups.

### 5.2. Using Tomcat JMX and GC Logs

JMX exposes thread counts, request counts, processing time, and session data via Tomcat MBeans. For example, `ThreadPool` and `GlobalRequestProcessor` monitor connectors; the `Manager` MBean tracks per-context sessions. Exact MBean names depend on connector, host, context, and version.

GC logs compare collection frequency, pauses, and live heap between versions. If canary runs a different JDK or GC collector, note that region names and log formats may differ. Compare trends and request impact rather than just column headers.

Do not turn on heavy profiling tools across all instances simultaneously without assessing overhead. JFR, heap dumps, and class histograms are helpful for deep investigation, but should be targeted and bounded in time and storage.

### 5.3. Monitoring Logs and Traces

Logs must show which request failed, on which instance and version, using a correlation ID or trace ID to link events across proxy, Tomcat, and dependent services. Check for:

- Application initialization and deployment errors.
- Spikes in exceptions, especially classloading errors, `NoClassDefFoundError`, `NoSuchMethodError`, `LinkageError`, and config errors.
- Database connection errors, timeouts, TLS handshakes, and DNS failures.
- Warnings about lingering threads, unregistered JDBC drivers, or unclosed resources on undeploy.
- GC logs, memory allocation errors, thread creation errors, and log-writing errors.
- Rejected requests, session errors, redirect loops, and authentication failures.

Keep clocks synchronized across hosts to correlate logs. Ensure canary logs remain distinguishable from stable logs and are not overwritten on restart. Avoid relying solely on a `Server startup in ... ms` message; the application can still fail on business requests after Tomcat boots.

### 5.4. Watching for Delayed Effects

Some bugs surface only after minutes or hours:

- Memory leaks gradually increasing heap after GC.
- Thread or connection leaks exhausting pools over time.
- Session expirations or incompatibilities after prolonged user activity.
- Periodic schedulers, batch jobs, or cron tasks starting up.
- Cold caches increasing latency and database load after traffic shifts.
- Peak-hour traffic pushing CPU, GC, or queues over limits.
- Rapid log growth or disk exhaustion due to new config.

Observation windows should therefore span relevant business cycles. If waiting out a full cycle before broad rollout is impractical, explicitly assess residual risk and bound rollout exposure.

## 6. Defining Proceed, Pause, and Rollback Criteria

Before deploying, write explicit go/no-go criteria. Each criterion should specify measurement source, evaluation window, threshold, and decision maker.

Illustrative example:

| Signal | Proceed | Pause Rollout | Roll Back or Isolate Canary |
|---|---|---|---|
| HTTP 5xx | Comparable to baseline | Slight increase needing analysis | Exceeds agreed threshold or critical errors |
| p95/p99 | Within SLO target | Degrading trend | Breaches SLO continuously during evaluation window |
| CPU/RSS | Stable relative to load | Unexplained rapid rise | Hits resource limits or impacts host |
| GC | Stable pauses and live set | Unusual GC increase | Pauses cause disruption or live set grows unchecked |
| Dependencies | Normal pools and timeouts | Rising pending count or latency | Pool exhaustion, mass timeouts, or corrupted data |
| Business flows | Smoke tests and main flows pass | One secondary flow errors | Data corruption, severe auth bug, or loss of core function |

Never adopt illustrative numbers as default thresholds. Set concrete thresholds based on your service's SLO, baseline, and risk profile. A security bug, data loss, or incorrect transaction can trigger rollback even if overall error rates remain low.

When anomalies appear:

1. Stop increasing the canary percentage.
2. Determine whether the bug is isolated to canary or affects stable as well.
3. Protect the system by reducing or cutting canary traffic if needed.
4. Collect logs, metrics, and traces while evidence is still intact.
5. Decide whether to hotfix or roll back per the agreed runbook.

Never continue rollout just because a few test requests passed while overall metrics are degrading.

## 7. Preparing and Executing Rollback

### 7.1. Determine Rollback Scope

Rollback can involve different layers:

- **Application:** revert to the previous WAR or image.
- **Tomcat:** switch back to the prior Tomcat binary.
- **JDK:** revert to the previously verified runtime if the JDK change caused the issue.
- **Configuration:** restore `server.xml`, context, resources, environment variables, and JVM flags.
- **Traffic:** route traffic back to the stable group or disable canary routing.
- **Database:** handle compatible migrations under a separate data plan.

You do not always need to roll back every layer. If the bug lives solely in the WAR, swapping JDK or Tomcat can add risk. Use evidence to scope recovery, though for critical failures prioritize isolating the broken version to protect service availability.

### 7.2. Canary or Blue-Green Rollback Procedure

With two instance groups, the typical steps are:

1. Stop sending new traffic to the new group.
2. Shift traffic back to the stable group via prepared load balancer configuration.
3. Verify health checks and business flows on the old group.
4. Monitor error rate, latency, and dependencies after rerouting.
5. Drain in-flight requests on the new group; avoid dropping active connections abruptly if avoidable.
6. Isolate the new group for investigation, preserving required logs and artifacts.
7. Record the version, timestamp, reason, and person authorizing rollback.

If the old group was stopped, restart it with the preserved artifact, JDK, and configuration. Verify readiness before rejoining the load balancer.

### 7.3. Rollback Procedure for a Single Tomcat Instance

Without a standby group, keep the old release and old configuration in separate locations. Example directory layout:

~~~text
/opt/tomcat/
  releases/
    tomcat-10.1.x/
    tomcat-10.1.y/
  app-releases/
    app-2.3.5.war
    app-2.4.0.war
  config/
    release-2026-10/
    release-2026-11/
~~~

You can manage `CATALINA_HOME` or artifact paths through versioned deployment configuration. Before switching symlinks or config files, verify which paths the Tomcat process currently uses and how the service manager loads environment variables.

A controlled manual procedure:

1. Remove the instance from the load balancer or enable maintenance mode.
2. Wait for in-flight requests to finish within the configured drain timeout.
3. Stop Tomcat using the service manager or standard shutdown script.
4. Restore the saved WAR, binary, configuration, and JVM options.
5. Verify file permissions, ownership, ports, log, temp, and work directories.
6. Start Tomcat, wait for readiness, and run smoke tests.
7. Return the instance to service and monitor metrics.

Do not swap a WAR while Tomcat is actively using it or overwrite installation directories while the process runs unless your deployment pipeline guarantees consistency. For high-availability systems, build redundant instances or blue-green capacity rather than relying on a single-instance restart.

## 8. Database Migrations and Data During Rollback

Rolling back applications is easier than rolling back data. A new release may add columns, alter data types, change constraints, or write data in formats the old version cannot parse. Once data has been written in the new format, restoring only the old WAR can cause errors or misread data.

Prefer the **expand-and-contract** strategy:

1. **Expand:** add new schema elements compatibly with the old version—typically adding nullable columns, tables, or indexes without deleting old structures.
2. **Compatible deploy:** release application code capable of reading/writing compatibly during the transition.
3. **Migrate data:** backfill data in observable, safely rerunnable, checkpointed batches.
4. **Verify:** validate counts, integrity, and business outcomes.
5. **Contract:** drop old columns, tables, or legacy logic only after no old version needs them and a stability window has passed.

If the new version writes a format the old version cannot read, prepare a separate compatibility or data recovery plan. Never automatically execute down migrations during an application rollback. Dropping structures or reversing schemas can destroy data generated after deployment.

Before release, document:

- Which migrations ran and in what order.
- Whether migrations are safely rerunnable.
- Which application versions are compatible with the post-migration schema.
- How new data written during canary will be handled.
- When backup restoration is required and what data window could be affected.
- Who holds authority to approve irreversible data operations.

## 9. Sessions, Background Jobs, and Distributed State

Running two versions concurrently creates state-level compatibility requirements:

- **HTTP sessions:** both versions must understand the same session structure if users can switch groups. Otherwise use sticky sessions or isolate cohorts; test cookies, serialization, and session expiration.
- **Cache:** key or value schema changes must remain compatible during parallel operation. Use version prefixes and a controlled cache eviction plan if needed.
- **Message queues:** old and new consumers may read messages concurrently. Keep message schemas compatible and consumers idempotent to prevent duplicate processing.
- **Scheduled jobs:** if both groups start schedulers, a job can execute twice. Use leader election, distributed locks, or enable schedulers only on a designated group.
- **File and object storage:** prevent two versions from overwriting the same temporary files or sharing local mutable directories.
- **JNDI and connection pools:** verify each instance has dedicated resources, cap total database connections, and avoid overloading the database during parallel execution.

A canary succeeding on read requests does not prove background jobs are safe. Verify consumers, batch jobs, schedulers, and write flows as well.

## 10. Sample Runbook: Tomcat Upgrade and WAR Release

Suppose the current cluster runs Tomcat version A and application `app-2.3.5`. The plan introduces Tomcat version B and `app-2.4.0` into a canary group.

**Pre-deployment**

- Record checksums of the WAR, Tomcat distribution, JDK, and configuration.
- Review migration guides, Java compatibility, and application libraries.
- Confirm the database schema is compatible with both versions.
- Prepare a separate canary group with dedicated ports and `CATALINA_BASE`.
- Capture baselines for latency, errors, CPU, RSS, heap, GC, threads, and connection pools.
- Document go/no-go thresholds, decision makers, and rollback steps.

**Canary deployment**

- Install Tomcat B and target JDK into separate release directories.
- Review `server.xml`, contexts, JNDI resources, TLS, and JVM options.
- Deploy `app-2.4.0` WAR to canary.
- Start, inspect logs, and verify readiness, health, and smoke tests.
- Route a small percentage of traffic or a pilot user cohort to canary.
- Monitor canary and stable side by side; hold percentage if sample size is insufficient.

**Expand or halt**

- Increase traffic only after verification gates pass.
- If latency, errors, GC, or dependencies breach thresholds, halt rollout and isolate canary.
- If severe data or security failures occur, trigger the defined rollback procedure.
- Upon reaching 100%, keep monitoring across business cycles and retain the old group or old artifacts for the agreed rollback window.

**Post-deployment**

- Confirm all instances run the intended version.
- Confirm no legacy instances still receive unintended traffic.
- Verify sessions, schedulers, consumers, and connection pools.
- Archive before/after metrics, error logs, rollout decisions, and any runbook deviations.
- Clean up old artifacts, blue group, or rollback configs only after the approved retention window expires.

## 11. Pre-, During-, and Post-Deployment Checklist

### Pre-deployment

- [ ] Change scope and target versions identified.
- [ ] JDK, Tomcat, Servlet/Jakarta API, and library compatibility verified.
- [ ] Artifacts and configs versioned, checksummed, and backed up for recovery.
- [ ] Baselines and SLOs recorded.
- [ ] Database migrations compatible with both old and new versions.
- [ ] Plans in place for sessions, caches, queues, schedulers, and local storage.
- [ ] Health checks, smoke tests, metrics, logs, and traces ready.
- [ ] Proceed, pause, and rollback criteria agreed upon.
- [ ] Rollback runbook verified and owners assigned.

### During deployment

- [ ] Canary receives only the intended traffic share or cohort.
- [ ] New instances pass readiness and smoke tests.
- [ ] Canary metrics separated from stable metrics.
- [ ] Monitoring p95/p99, error rate, throughput, and dependencies.
- [ ] Monitoring CPU, RSS, heap after GC, GC pauses, threads, and connection pools.
- [ ] Not expanding traffic before sufficient data or while anomalies persist.
- [ ] Stable group retains enough capacity to take full load if rollback is needed.

### Post-deployment

- [ ] All instances run the intended artifact and configuration.
- [ ] No new errors in critical business flows.
- [ ] Sessions, background tasks, consumers, and schedulers operate properly.
- [ ] Metrics remain stable across a representative load cycle.
- [ ] Logs and release audit trail preserved.
- [ ] Old artifacts and configurations remain ready during the rollback window.
- [ ] Old resources cleaned up only after confirming rollback is no longer needed.

Canary deployment is valuable only when observations drive a clear decision: proceed, hold share to investigate, or roll back. For Tomcat, that decision must rest on application state, JVM, connectors, sessions, dependencies, and data. Preparing artifacts, configurations, traffic routing, and data compatibility in advance enables operations to recover cleanly whenever a new release falls short of production requirements.
