# Setting Recovery Criteria and Validating with Fault-Injection Experiments

Spring Cloud Config is an infrastructure service that many Spring Boot applications may need during startup or when refreshing configuration. If Config Server, the Git backend, Vault, Consul, ZooKeeper, or the message broker fails, the impact can cascade across many services at once. Therefore, high-availability (HA) design is not merely running multiple Config Server instances. Teams must define **tolerable disruption, how much configuration change can be lost or stale, and evidence proving the system recovers as committed**.

This article explains how to set RTO/RPO and SLOs for a configuration system, build a failure matrix, execute fault injection in an isolated environment, measure outcomes, and turn findings into runbooks. The goal is to verify the real behavior of the entire path from configuration source to Config Client, rather than simply checking whether a process is still running.

## 1. Defining Recovery Scope

A configuration request traverses multiple components:

```mermaid
flowchart LR
    A[Git / Vault / Consul / ZooKeeper] --> B[Config Server instances]
    B --> C[Load balancer / service discovery]
    C --> D[Config Client instances]
    D --> E[Spring Environment]
    E --> F[Beans / application]
    G[Message broker] -. refresh event .-> D
    H[Monitoring / alerting] -. observes .-> B
    H -. observes .-> D
```

A system can run multiple Config Servers and still be unavailable if the Git remote is a single point of failure, the load balancer goes down, or every client depends on a single DNS resolver. Conversely, Config Server might temporarily lose contact with Git yet still serve part of its requests from a local working copy, depending on repository state and the behavior of your Spring Cloud Config version.

Before setting targets, list every component in scope:

- **Config Server:** HTTP endpoints, instance count, health/readiness, and security configuration.
- **Configuration sources:** Git, Vault, Consul, ZooKeeper, JDBC, or composite repositories.
- **Access path:** DNS, load balancer, service discovery, network policies, and TLS.
- **Config Client:** startup imports, retries, refreshes, and handling when the server is unavailable.
- **Refresh distribution:** Spring Cloud Bus and broker if used by the system.
- **Supporting storage:** Git working copies, volumes, backups, keystores, and secret stores.
- **Observability:** logs, metrics, traces, alerts, and synthetic configuration requests.

## 2. Setting RTO and RPO for the Configuration Service

Both recovery targets must be defined with verifiable measurements.

### RTO — Recovery Time Objective

RTO is the maximum duration from when an incident begins (or is detected per an agreed convention) until the service recovers to its defined operational criteria.

For Config Server, do not define "recovered" merely as a Pod running or an HTTP port open. You can mark RTO completion when:

1. Representative configuration endpoints return successful responses.
2. Responses match the expected application, profile, label, and target revision.
3. Mandatory properties are present with valid values.
4. Test Config Clients can load configuration or refresh as targeted.
5. Readiness and alerts return to states permitting traffic.

Illustrative internal targets (examples only; adjust to business requirements):

| Incident | Illustrative Target RTO | Completion Criteria |
| --- | ---: | --- |
| Loss of one Config Server instance | 2 minutes | Load balancer routes to healthy instances; synthetic GET succeeds |
| Loss of one broker node | 5 minutes | Broker recovers; clients receive and process new refresh events |
| Git remote temporarily unreachable | 10 minutes | Fetch succeeds again and Config Server serves the approved revision |
| Loss of all Config Servers in one zone | 15 minutes | Backup zone serves correct configuration and clients can connect |

Do not treat these numbers as default Spring Cloud guarantees. RTO must reflect business impact, architecture, and drill results.

### RPO — Recovery Point Objective

RPO is the amount of data that can be lost, measured by time or recovery point. For Git-backed configuration systems, express RPO in terms of **approved, recoverable revisions**, not only timestamps.

For example, if the pipeline reported successfully releasing commit `abc123`, yet after an incident only `9f8e7d` can be recovered, and `abc123` contained approved configuration changes, the system missed its RPO target even after Config Server came back online.

For other configuration sources, define the corresponding recovery point:

- Git: pushed commits/tags and retrievable backups/replicas.
- Vault: recoverable secret versions or snapshots, per the active engine and policy.
- Consul/ZooKeeper: tested snapshots, backups, and KV/znode restore procedures.
- Database: recovery point per database transaction logs/backups.

With Config Server, also track **configuration staleness**: how far behind the target revision an instance is serving. RPO and staleness are related but distinct: a repository may lose zero commits while a client still has not loaded the new commit.

## 3. Defining SLIs/SLOs for the Entire Configuration Path

A useful SLO must be measurable from the client's perspective. Monitoring only CPU, memory, or Pod counts does not tell you whether applications can retrieve accurate configuration.

| SLI | How to Measure | Question Answered |
| --- | --- | --- |
| Configuration request success rate | Synthetic GET by application/profile/label | Can clients read configuration? |
| Request latency | Config API p50/p95/p99 | Is configuration returned quickly enough? |
| Revision served | `version` or source metadata when provided by backend | Are instances reading the target revision? |
| Configuration staleness | Time from approved revision to revision active on clients | How long does stale configuration persist? |
| Client startup success | Rate of clients starting with valid configuration | Do Config Server issues block rollouts? |
| Refresh completion | Clients receiving events and succeeding/failing refresh | Which instances received the change? |
| Recovery time | Time from fault injection until recovery criteria are met | What is the actual RTO? |

An example SLO might require 99.9% of synthetic configuration requests to succeed over a 30-day window and 95% of clients to reach the target revision within 5 minutes of release. Use this as a starting point for discussion; never commit to targets before measuring a baseline and understanding each dependency's recovery behavior.

For systems using multiple labels, test the exact labels. HTTP 200 for `main` does not prove tag `release-2026` or profile `prod` is also readable.

## 4. Defining Operating Modes When a Dependency Fails

Before injecting faults, decide how the system should behave in each scenario. Not every failure should yield the same response.

| Failed Component | Selectable Behavior | Trade-Off |
| --- | --- | --- |
| One Config Server instance | Load balancer evicts failed instance and routes requests elsewhere | Requires accurate health/readiness and spare capacity on remaining instances |
| All Config Servers | Running clients keep using loaded configuration; new clients may fail startup if import is mandatory | Continuity of running workloads differs from ability to start new workloads |
| Git remote | May read existing working copies in some scenarios; new fetches or fresh clones may fail | Never assume every version falls back to stale caches |
| Vault/secret store | Reject requests or use leases/caches per designed policy | Expired or revoked secrets can prevent clients from operating safely |
| Broker | Config API stays readable, yet refresh events do not propagate | Clients may continue running on an older revision |
| DNS/load balancer | Clients cannot locate the endpoint even while Config Server is alive | Must test both service discovery and direct connectivity paths |

Explicitly specify which states are `degraded` versus `unavailable`. For example, a Config Server serving from its local clone while unable to verify the newest revision should be classified as degraded, not fully healthy.

## 5. Designing HA for Config Server

A typical deployment runs multiple Config Server instances behind a load balancer or service discovery:

```mermaid
flowchart TB
    C1[Config Client group A] --> LB[Load balancer / Service]
    C2[Config Client group B] --> LB
    LB --> S1[Config Server 1]
    LB --> S2[Config Server 2]
    LB --> S3[Config Server 3]
    S1 --> G[Git / Vault / Consul]
    S2 --> G
    S3 --> G
```

Design principles:

- Deploy multiple instances across separate failure domains, avoiding placing all on one node or zone.
- Health/readiness must validate serving capability per operational definitions; an open HTTP port is not enough.
- Each instance needs spare capacity to absorb load when an instance is removed.
- Credentials, TLS trust, and backend configuration must be consistent across instances.
- With a Git backend, each instance should have its own working copy and be verified by revision. Never share one `basedir` across multiple processes without an explicitly supported locking/synchronization mechanism.
- Treat the load balancer, DNS, and service discovery as components that can fail independently.
- Maintain a rolling deployment process to upgrade Config Server without taking the endpoint down for all clients.

Running multiple Config Server instances does not automatically make Git/Vault/Consul HA. If every server still calls a single Git host or single secret store, that dependency becomes the single point of failure.

## 6. Designing Clients to Tolerate Disruptions

Config Clients usually fetch configuration at startup via Config Data import. If the import is mandatory, clients may fail to start when Config Server is unavailable. If the import uses `optional:`, clients can proceed using remaining local sources; use this only when the fallback has been verified safe.

Mandatory import example:

```yaml
spring:
  config:
    import: "configserver:https://config-server.internal:8888"
```

Optional import example:

```yaml
spring:
  config:
    import: "optional:configserver:https://config-server.internal:8888"
```

Choose policy based on property type:

- If missing a critical endpoint or credential could make the application send data to the wrong destination, prefer fail-fast.
- If remote configuration only supplies a banner or non-essential setting and a local fallback is safe, optional may fit.
- Retries need timeouts, backoff, and limits; infinite retries can stall rollouts or cause traffic spikes when the server recovers.
- Running applications can keep using loaded configuration, yet that does not guarantee every bean can refresh or new clients can start.

## 7. Fault-Injection Matrix for Spring Cloud Config

Fault injection is the deliberate introduction of a bounded failure to validate a recovery hypothesis. Start with small, reversible faults with narrow blast radii.

| Experiment | How to Inject Fault in Staging | What to Verify |
| --- | --- | --- |
| Loss of one Config Server Pod | Delete one Pod or stop a test instance | Load balancer shifts requests; requests keep succeeding; RTO meets target |
| Loss of all Config Servers | Scale test deployment to 0 in an isolated namespace | Running and new clients behave per optional/mandatory policy |
| Git remote unreachable | Block egress from test Config Server to Git | Outcome with existing vs. empty working copy; whether response has expected revision |
| Git serves new revision after recovery | Restore connectivity, add commit marker, and re-call endpoint | Server fetches new commit; `version`/marker advances to target revision |
| Broker disconnected | Stop broker or block connectivity for test client group | Whether Config API remains readable; whether refresh events process after recovery |
| One client offline during Bus event | Stop one consumer client while publishing event | Whether client misses the event; how catch-up refresh/rollout works when it returns |
| DNS or TLS error | Use invalid test hostname/certificate | Alerts, client errors, and recovery after restoring DNS/trust chain |
| Backend credentials expired/revoked | Use prepared test credentials | Error detected, accurate alerts fired, and new credentials applied |
| Invalid configuration | Push wrong type or missing required property to test branch | Validation blocks rollout; rollback to good revision works |
| Lost working copy | Use fresh temporary `basedir` and start instance while Git is offline | Whether server can clone; startup/readiness accurately reflects state |

Never run these operations in production without change management planning and proper approvals. Use dedicated namespaces, Git repositories, brokers, credentials, and test data.

## 8. Preparing Experiments and Capturing Baselines

Before injecting faults:

1. Choose an isolated staging environment closely matching production configuration.
2. Record versions of Spring Boot, Spring Cloud, Config Server, broker, and backends.
3. Pick a representative application/profile/label, such as `billing-api/prod/ha-test`.
4. Place a non-sensitive marker in configuration, such as `ha.test.revision: rev-a`.
5. Record the Git commit SHA or revision metadata of the configuration source.
6. Measure baseline: request success rate, p95 latency, startup time, and active client count.
7. Confirm dashboards, logs, alerts, and recovery commands work before starting.

Example Config Server baseline check:

```bash
curl -sS -o response.json \
  -w 'HTTP %{http_code} | Total %{time_total}s\n' \
  'https://config-server.staging.example/billing-api/prod/ha-test'
```

Inspect the response after stripping secrets, recording `name`, `profiles`, `label`, `version`, and the marker value. Never store full responses containing passwords/tokens in experiment artifacts or logs.

## 9. Procedure for Running a Fault-Injection Experiment

Every experiment needs an explicit hypothesis, scope, success signals, and stop conditions.

### Step 1: Write the hypothesis

Example: "If one Config Server instance stops, the load balancer shifts requests to a healthy instance within 2 minutes without losing the active configuration revision."

Hypotheses must be measurable. Avoid vague goals such as "the system keeps working fine."

### Step 2: Limit the blast radius

- Target only a single staging instance or dependency.
- Use non-sensitive credentials and test data.
- Never share brokers, Git repos, or namespaces with production.
- Notify environment owners and designate who has authority to abort the experiment.

### Step 3: Start measuring and inject the fault

Record the start timestamp, request IDs, affected Pod/instance, and how the fault is injected. Do not inject multiple faults simultaneously in initial experiments, as root causes become hard to isolate.

### Step 4: Observe during the test window

Measure HTTP status codes, latency, revision, readiness, client startups, refresh outcomes, broker consumer state, and alerts. Compare against defined RTO/RPO/SLOs.

### Step 5: Restore and verify

Remove the test `NetworkPolicy`, restore credentials, start the backend, or scale instances back up. Then re-run synthetic GETs and client startups/refreshes. Confirm the active revision matches the target—not just that endpoints return 200.

### Step 6: Document results

Record the hypothesis, fault, timeline, measurements, revisions, outcome, discrepancies, and action items. An experiment is valuable only when its results are reproducible and explainable.

## 10. Example Experiment: Loss of One Config Server Instance

**Hypothesis:** when one instance stops, the load balancer removes it from the pool and configuration requests continue succeeding through the remaining instance.

**Setup:** staging with two Config Server instances, health/readiness probes, a load balancer, and a test client. Both servers read the same Git repository and fixed label.

**Execution:**

1. Send continuous synthetic GETs to the configuration endpoint and record p95 latency/status.
2. Stop one test Pod, for example:

   ```bash
   kubectl delete pod <config-server-pod> -n <staging-namespace>
   ```

3. Keep sending requests through the load balancer throughout recovery.
4. Record when the Pod stopped, when the probe detected failure, and when requests stabilized again.
5. Check `version`/label and marker value in responses from the remaining instance.
6. Wait for Pod replacement and confirm the new instance becomes ready and reads the right repository.

**Pass criteria:**

- Requests resume succeeding within target RTO.
- No configuration returned from unexpected labels or revisions.
- Remaining instance has sufficient capacity without breaching error/latency SLOs.
- Alerts detect the failed instance and auto-resolve after recovery.

The command above is strictly for a designated staging namespace. Never run against production or shared namespaces without an approved change plan and accountable owner.

## 11. Example Experiment: Git Remote Disconnected

A Git outage requires at least two variants because working-copy state changes the outcome:

| Variant | State Before Disconnecting Git | Question |
| --- | --- | --- |
| A | Config Server already cloned repository and holds a valid revision | Can requests be served from the working copy while remote is offline? |
| B | New Config Server with empty `basedir` or no clone yet | Can the server clone and start while remote is offline? |

**Staging execution:**

1. Create a test Git repo with marker `rev-a`; start the server and confirm cloning succeeded.
2. Call the endpoint and record `version`/marker.
3. Block egress from the test Config Server to the Git host using a tightly scoped network policy.
4. Re-call the same endpoint inside the `refresh-rate` window and after refresh comes due.
5. Start a second instance with a fresh `basedir` while Git remains offline, observing startup/requests.
6. Restore Git connectivity, push marker `rev-b`, and confirm the server sees the new revision.

Do not generalize that Config Server always falls back to its local clone when fetch fails. Behavior depends on version, error type, and repository state; experiment results provide the evidence for your deployed version.

## 12. Example Experiment: Broker Outage

A broker outage does not necessarily stop the Config API from serving. It may simply halt refresh event distribution while the broker is unavailable.

**Hypothesis:** clients continue reading configuration directly from Config Server, though refresh events published while the broker is offline may miss some clients. After the broker recovers, the system reconciles revisions and sends catch-up refreshes.

Steps:

1. Record the running revision on three test clients.
2. Stop the broker or block connectivity for the test group.
3. Update the marker in Git and confirm Config Server returns the new revision.
4. Publish a Bus event while the broker is offline and record the producer response.
5. Restore the broker; inspect consumer logs and each client's revision.
6. Trigger catch-up refreshes or restart clients per runbook; verify all instances reach the target revision.

Distinguish outcomes clearly: broker received the message, consumer received the event, Config Client fetched configuration, and beans applied configuration are four distinct states. Never treat HTTP 200 from the event-publishing endpoint as proof that all clients updated.

## 13. Stop Conditions and Experiment Rollback

Every experiment must have stop conditions. Abort the experiment and recover immediately if:

- The fault escapes the chosen namespace or instance group.
- Synthetic request failures exceed the agreed abort threshold.
- Production clients or shared systems experience unexpected impact.
- Real secrets, personal data, or live credentials appear in logs/artifacts.
- The dependency cannot be restored within the experiment window.
- The accountable owner orders a halt.

Before running, prepare concrete recovery actions: remove test network policies, restore replica counts, start the broker, issue valid credentials, restore snapshots, or deploy a known configuration revision. Never start an experiment without the permissions and ability to execute recovery steps.

## 14. Reading Results and Determining Actual RTO/RPO

After the experiment, calculate metrics from the timeline:

- **Detection time:** from fault injection until alerts/probes detect the issue.
- **Failover time:** from detection until requests flow through healthy instances.
- **Recovery time:** from fault injection until all recovery criteria are satisfied.
- **Configuration lag:** time or revision delta between target configuration and what clients actively use.
- **Data loss:** confirmed commits/secret versions unrecoverable after the incident.

Example results:

| Metric | Target | Measured | Verdict |
| --- | ---: | ---: | --- |
| RTO for losing one instance | 120 seconds | 38 seconds | Pass |
| Config API p95 during failover | 500 ms | 720 ms | Fail |
| Clients reaching target revision | 300 seconds | 410 seconds | Fail |
| Git RPO | Zero loss of confirmed commits | Zero commits lost | Pass |

An experiment can meet RTO while still violating latency SLOs or configuration staleness. Do not collapse all results into a single "pass" label; record every criterion and impact level.

## 15. Turning Findings into Architectural Improvements

After each experiment, categorize findings:

1. **Insufficient redundancy:** add instances or distribute across failure domains.
2. **Inaccurate health/readiness:** replace port checks with synthetic requests or policy-driven dependency checks.
3. **Single-point dependencies:** add HA for Git, Vault, Consul, ZooKeeper, broker, DNS, or load balancers.
4. **Unclear cache behavior:** define staleness limits, persistence, and working-copy recovery procedures.
5. **Fragile client startup:** tune retries, timeouts, optional/fail-fast, and local fallbacks.
6. **Incomplete refresh propagation:** add per-instance revision reconciliation, bounded retries, or catch-up rollouts.
7. **Lack of observability:** add metrics, alerts, correlation IDs, and synthetic checks.
8. **Incomplete runbooks:** document commands, owners, rollback conditions, and recovery verification evidence.

Every action item needs an owner, priority, due date, and a follow-up experiment to verify the fix works.

## 16. Sample Recovery Runbook

When Config Server is unavailable:

1. Determine scope: a single instance, an entire service, one zone, or the configuration backend.
2. Check load balancer/service discovery and readiness of each instance.
3. Check Git/Vault/Consul/ZooKeeper, broker, DNS, TLS, and relevant credentials.
4. Compare response `version`, label, and marker against the target revision.
5. If one instance failed, remove it from the pool and recover/replace per deployment policy.
6. If the backend failed, restore connectivity or switch to a backup backend per runbook; never leave stale configuration running indefinitely without review.
7. If clients missed refreshes, reconcile per instance and dispatch catch-up refreshes or roll out again.
8. Verify synthetic GETs, client startup/refresh, readiness, latency, and revisions.
9. Record the timeline, root cause, lost/stale data, and action items.

Runbooks must explicitly specify endpoints, dashboards, namespaces, service names, required permissions, and who is authorized to run each action. Never embed credentials or secrets directly in runbook documents.

## 17. Drill Cadence and Change Governance

HA is not proven by a single passing test. Maintain a drill schedule matching system criticality:

- After topology changes to Config Server, load balancers, or service discovery.
- After changes to the Git backend, Vault, Consul, ZooKeeper, or broker.
- After upgrading Spring Boot/Spring Cloud or changing retry/health configurations.
- Periodically each quarter or per internal control requirements.
- After severe incidents to verify remediations.

Every drill needs a change record, owner, scope, time window, stop conditions, rollback plan, and documented results. Increase complexity incrementally: start with single-instance loss before testing backend outages, network partitions, or compound failures in a dedicated environment.

## 18. Recovery Criteria Checklist

- [ ] Enumerated all Config Server, backend, broker, network, client, and storage dependencies.
- [ ] Defined RTO per incident class along with measurement start/end conditions.
- [ ] Defined RPO in terms of recoverable revisions/secret versions.
- [ ] Set SLOs for request success, latency, client startup, refresh completion, and staleness.
- [ ] Specified degraded-mode behavior when Git/Vault/broker/Config Server is unavailable.
- [ ] Defined local fallback, cache age limits, and conditions for rejecting stale configuration.
- [ ] Executed at least one Config Server redundancy/failover experiment.
- [ ] Tested Git outages with both populated and empty working copies.
- [ ] Tested broker outages and verified which clients missed refresh events.
- [ ] Dashboards, alerts, synthetic requests, and revision tracking are in place.
- [ ] Defined blast radius, stop conditions, and rollback before every experiment.
- [ ] Recorded timeline, measurements, verdict, owners, and action items.
- [ ] Repeated experiments after improvements to confirm RTO/RPO targets are met.

## 19. References

- [Spring Cloud Config Reference](https://docs.spring.io/spring-cloud-config/reference/): Config Server, Config Client, Git backend, health indicators, and operational options.
- [Spring Boot Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html): health, readiness, liveness, and observability endpoints.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): distinguishing liveness, readiness, and startup states.
- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): setting SLIs/SLOs and reliability governance.
- [Principles of Chaos Engineering](https://principlesofchaos.org/): principles for hypothesis testing in distributed systems.

Setting RTO/RPO and SLOs turns HA goals into measurable criteria. Fault injection reveals how the system actually reacts when a component fails, while revision readbacks and per-client checks prove configuration recovered accurately. Combining scoped experiments, telemetry, stop conditions, and runbooks helps teams turn assumptions about Spring Cloud Config availability into repeatable operational evidence.
