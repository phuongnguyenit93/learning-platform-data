# Independent, Correlated, and Common-Cause Failures

A system is often designed with multiple replicas, multiple nodes, or multiple deployment zones so that one component can continue serving when another fails. This design increases reliability only when redundant components are not simultaneously affected by the same failure condition. If two replicas share one power source, one network path, one bad configuration, or both depend on a single authentication service, duplicating replicas may not provide the expected protection.

When building reliability models, three situations must be distinguished:

- **Independent failures:** one component failing does not change the probability of another component failing within the defined model and conditions.
- **Correlated failures:** failure states of components have a statistical relationship or operational dependency; when one component fails, the likelihood of another component also failing changes.
- **Common-cause failures:** a single common cause or event disables multiple components, often simultaneously or within the same timeframe.

Properly distinguishing these models helps evaluate the true value of redundancy, choose redundancy placement, design fault injection, and determine whether tests cover risks capable of taking down multiple protection layers simultaneously.

## 1. Why do failure models affect reliability conclusions?

Suppose a service has two instances running in parallel. The design assumes that if instance A stops, instance B still handles traffic. If failures of A and B are independent, the probability of both failing within a time window can be significantly smaller than the probability of one instance failing.

However, if both instances:

- run on the same physical host;
- reside in the same rack or availability zone;
- share a single load balancer;
- pull configuration from the same source that could publish a bad value;
- both connect to a single database;
- share an expiring certificate or secret;
- depend on the same control plane;
- are updated by the same buggy release;

then a single event can knock out both instances or render both unable to serve. An independent model will underestimate this risk.

A **failure model** describes the ways components or systems can fail, trigger conditions, relationships between events, and consequences for functionality. The model must state system scope, observation time, environmental assumptions, failure types, and recovery capability.

The goal is not to predict every possible incident exactly. The goal is to make explicit the assumptions used to design redundancy and produce test scenarios strong enough to verify those assumptions.

## 2. Independent failures

Two failure events A and B are considered independent in a probabilistic model if knowing A occurred does not change the probability of B occurring, and vice versa:

**P(B | A) = P(B)**

Equivalently, when probabilities are defined within the same scope and time window:

**P(A ∩ B) = P(A) × P(B)**

Independence is a modeling assumption, not an inherent property simply because two components have different names or run on two different machines. Architectural and empirical bases are required to justify this assumption.

### 2.1. Example of redundancy with independent failures

Suppose two identical instances serve a function in active-active mode. In a chosen observation window, the probability of one instance failing and becoming unable to serve is 1% (p = 0.01). Assume the failures of the two instances are independent and the system loses functionality only when both fail together.

The probability that both fail in that window is:

**P(A ∩ B) = 0.01 × 0.01 = 0.0001 = 0.01%**

In this simple example, the probability of losing both instances simultaneously is 0.01%. The result relies on assumptions: same time window, same definition of failure, equal failure probability per instance, and no common cause. This is not an actual availability commitment for a distributed system.

For a two-component series system, both must operate for the service to succeed. If failures are independent, system operating probability is the product of each component's operating probability. For two parallel redundant components, the system remains operational while at least one component operates; service loss probability is the probability that both fail simultaneously.

### 2.2. Conditions for an independence assumption to be reasonable

When evaluating whether two components are independent, examine:

- **Physical separation:** do they share servers, racks, power sources, switches, network links, or data centers?
- **Failure-zone separation:** could an availability zone outage impact both?
- **Dependency separation:** do both instances share databases, DNS, identity providers, message brokers, or external services?
- **Change separation:** can a release, feature flag, configuration, or operational action affect both simultaneously?
- **Data and access separation:** can a permission error, secret, certificate, or schema break both?
- **Load interaction:** when one instance stops, will traffic shifting to the remaining instance overload and break it too?

A pair of instances may have relatively independent hardware failures yet still have correlated software failures because both run the same binary. Independence must be evaluated per failure mode, not slapped as a single label onto the whole system.

### 2.3. Testing independence assumptions

A test scenario can stop one instance and verify the remaining instance continues serving. However, a single test like that does not prove two instances are independent across all failure types.

Failure classes should be tested separately:

1. Stop one instance's process.
2. Lose the host or node running that instance.
3. Lose a network link or deployment zone.
4. Apply an invalid configuration change within controlled scope.
5. Slow down or disconnect a shared dependency.
6. Shift load onto the remaining replica and monitor saturation.

After each test, document the impacted failure domain, remaining active components, user journey SLIs, and data state. If only a process is stopped while both instances share a database that has not been tested, conclusions apply only to process failure.

## 3. Correlated failures

Correlated failures occur when the likelihood of components failing together is interrelated. When A fails, the probability of B failing may be higher or lower than B's baseline probability. In reliability evaluation, the main concern is usually **positive correlation**: an event increases the likelihood of multiple components failing together.

One way to detect this is to compare:

- Probability of B failing under normal conditions: P(B).
- Probability of B failing given A has failed: P(B | A).

If P(B | A) is greater than P(B), an independence model does not fit the data or conditions under study. This alone does not prove a common cause; A may directly cause B to fail, or both may be affected by a third factor.

### 3.1. Sources of correlation

**Load and cascading overload**

One instance stops, shifting traffic to the remaining instance. The remaining instance sees rising CPU, memory, connection pool, and queue depth, and then loses capacity to serve too. The second failure is triggered by the first incident via load shifting.

**Shared dependencies**

Multiple services may share a dependency on a database, DNS, identity provider, message broker, or external API. When the dependency slows down, multiple services experience increased latency or timeouts together. An event can start at one dependency and spread to many components.

**Shared resources and limits**

Workloads in separate processes may still share CPU, memory, disk I/O, connection limits, or network bandwidth. One over-consuming workload can degrade another.

**Software and configuration changes**

A buggy release, misenabled feature flag, or inappropriate timeout configuration can affect many instances at once. Separating servers does not protect against the same logic defect.

**Cascading effect (cascading failure)**

A slow component causes requests to accumulate. Client or worker retries increase load. Queues grow, thread pools exhaust, dependencies overload, and dependent services continue timing out. An initial fault creates a linked chain of failures.

### 3.2. Distinguishing statistical correlation from causation

Two services failing within the same time window is insufficient to conclude one caused the other's failure. Both may have been affected by a power outage, DNS failure, or a shared change.

To analyze, combine:

- timeline with synchronized timestamps;
- topology and dependency graph;
- metrics segmented by failure domain;
- logs and distributed traces with correlation IDs;
- deployment history, configuration changes, and operational actions;
- data on load, network, resources, and platform health.

Example: Order API and Lookup API both see error spikes at 10:00. Traces show both call the identity provider and time out together. This supports the hypothesis of a shared dependency causing impact, though identity provider state, network, and other services must still be checked before concluding the root cause.

### 3.3. Testing correlated failures

Testing must reproduce conditions that increase simultaneous failure probability. Scenarios include:

- Stop one replica, then observe the remaining replica under shifted load.
- Increase latency on a shared dependency and measure impact across dependent services.
- Build backlog on a message broker and observe workers, database, and related APIs.
- Throttle network bandwidth or connection pools in a test environment.
- Perform a scoped configuration change to verify canary, rollback, and config distribution mechanisms.
- Test synchronized retries after dependency recovery to detect retry storms.

Do not simply inject two independent faults at the same time and call it correlation testing. A correlation scenario must have a hypothesis about the relationship between events—for example, failure A increases load on B, or dependency D causes both A and B to time out.

## 4. Common-cause failures

Common-cause failure (CCF) occurs when a single common cause or event disables multiple redundant components. This is a particularly important risk because it can defeat multiple redundancy layers simultaneously.

Examples:

- Power or cooling outage affecting multiple servers in the same facility.
- Failure of a shared switch, router, or network path isolating nodes.
- Failure of DNS, identity provider, certificate authority, or control plane taking down multiple services together.
- Shared secret or certificate expiring, being revoked, or misconfigured.
- A buggy release rolled out simultaneously across all replicas.
- An incompatible schema migration breaking multiple application versions together.
- An operational action accidentally deleting or altering a shared resource.
- A security or access permission error locking out shared data storage.
- A cloud zone or provider outage affecting multiple components in the same region.

### 4.1. Common cause vs. common mode

Two closely related terms are often used:

- **Common-cause failure** emphasizes a single shared cause producing multiple failures.
- **Common-mode failure** emphasizes multiple components failing in the same way or via the same mechanism.

A common cause can make components fail in the same mode. For example, a buggy release causes every replica to crash. However, components can also exhibit the same failure mode due to separate causes. During analysis, record separately the identified cause, the observed failure mode, and the scope of affected components.

### 4.2. Why is redundancy insufficient against CCF?

Two application replicas on two servers protect against single-server failure. Yet if both reside in the same availability zone, a zone-level outage can disable both.

Two database replicas in two regions may still share a single key management system. If the key becomes inaccessible, encrypted data cannot be read even though database replicas remain intact.

Two application clusters may run different versions yet share DNS or an identity provider. When that dependency fails, version diversity does not preserve functionality.

Therefore, **failure-domain isolation** must be designed: separating redundant components from points that can be impacted together, within acceptable risk and cost bounds. Separation can apply to zones, power, networks, admin accounts, control planes, dependencies, data, deployment pipelines, and operational permissions.

### 4.3. Simple probability model with a common-cause term

Suppose two instances each have an independent failure probability p within an observation window, absent a common-cause event. Let q be the probability of a common-cause event disabling both instances in that same window.

In a simple illustrative model, the probability the system loses both is:

**P(system down) = q + (1 − q) × p²**

This formula assumes:

- a common-cause event can disable both instances;
- absent a common cause, the two individual failures are independent;
- p represents each instance's individual failure probability conditional on no common cause;
- the same time window and definition of system down apply to all probabilities.

For example, p = 0.01 and q = 0.005:

- Ignoring common cause, p² = 0.0001, or 0.01%.
- Including q, the modeled outage probability is 0.005 + 0.995 × 0.0001 = 0.0050995, or roughly 0.51%.

In this example, the common-cause term makes the risk vastly larger than an estimate based solely on independence. The numbers only illustrate the impact of assumptions; do not guess q by intuition or use this formula as a complete model for a complex system.

### 4.4. Beta-factor model in CCF analysis

In reliability analysis of systems with multiple redundant components, a common modeling approach is the beta-factor model. The parameter β represents the fraction of a component's failure rate attributed to common causes in the chosen model.

An intuitive interpretation:

- Fraction (1 − β) of failure frequency is modeled as individual component failures.
- Fraction β is modeled as failure events capable of affecting redundant components simultaneously.

Beta-factor is a modeling assumption, not a universal constant. The value of β depends on system type, degree of separation, historical data, operational processes, and failure mode scope. For software systems, care is needed because design bugs, shared releases, and external dependencies may not fit a simple hardware model. If using beta-factor, state estimation methods and applicability limits clearly.

## 5. Mapping failure domains and dependencies

Before choosing test scenarios, list components and the failure domains that can affect them.

| Layer | Component examples | Failure domains to consider |
|---|---|---|
| Application | Process, container, VM, worker | Process, host, node, image, release |
| Infrastructure | Compute, storage, power, cooling | Rack, zone, region, provider |
| Network | NIC, switch, router, firewall, DNS | Subnet, network link, shared device, DNS zone |
| Data | Database, replica, cache, object storage | Cluster, storage backend, replication link, schema |
| Platform | Scheduler, orchestration, control plane | Control plane, management API, admission policy |
| Security and identity | IAM, identity provider, KMS, secrets, certificates | Account, tenant, key, issuer, shared credential |
| Operations | CI/CD, config service, feature flags, automation | Pipeline, admin permissions, rollout process, config source |
| External | Payment gateway, SaaS, partner API | Provider, connectivity route, quota, service region |

For each component, note:

- What does the component depend on to start up and serve requests?
- Which components depend on it?
- Are redundant components truly separated?
- A change or incident at which layer could affect them simultaneously?
- When one failure domain is lost, what serving paths remain?
- Are there degraded modes, caches, queues, retries, or failover mechanisms?
- Can data be reconciled and converge after switchover?

A dependency graph should represent both data relationships and control relationships. For instance, an application might read data from a database replica yet still need the control plane for configuration or an identity provider for authentication. Drawing only the primary request path can miss a dependency required for the system to operate.

## 6. Designing a test matrix by failure model

A test matrix helps avoid focusing too heavily on single-process faults while missing shared failure domains.

| Model | Hypothesis | Test scenario | Key evidence |
|---|---|---|---|
| Independent | One instance fails, the other continues serving | Stop one process or node | SLIs, traffic distribution, error rate, instance state |
| Zone-independent | One zone fails, remaining zone maintains functionality | Isolate a test zone as planned | Failover time, latency, data, RTO |
| Load-correlated | Losing one replica does not overload the remaining replica | Stop one replica while running representative load | CPU, memory, queues, latency, saturation |
| Dependency-correlated | Slow dependency does not collapse multiple services together | Inject latency/timeout into simulated dependency | Traces, retries, circuit breakers, per-service SLIs |
| Retry-correlated | Multiple client retries do not cause a secondary overload wave | Simulate transient error then recover dependency | Retry rate, backoff, queue depth, recovery curve |
| Config common-cause | Bad config is blocked or rolled back before hitting entire cluster | Roll out invalid canary config in test environment | Rollout scope, detection, rollback, affected replica count |
| Identity common-cause | Losing identity provider has appropriate degraded mode or recovery | Make simulated identity provider time out | Auth error rate, cache/token behavior, user SLIs |
| Data common-cause | Replicas do not all lose data or diverge when one backend fails | Simulate controlled replication/storage failure | Replication lag, transaction audit, reconciliation |
| Platform common-cause | Losing control plane does not immediately stop data plane if designed | Test control plane disruption scenario in appropriate environment | Continued serving ability, alerts, recovery operations |

Not every scenario needs to run in production. Tests that risk data loss, broad zone impact, or customer disruption require dedicated environments, operational approvals, and clear blast radius limits. This lesson focuses on how to model and verify; environment selection must be based on organizational risk levels and processes.

## 7. Example: two replicas with shared dependencies

Suppose the order service runs two replicas on two different nodes. Both call one database and one identity provider. The current design assumes replicas provide independent redundancy.

**Initial model**

- Replicas A and B run on two different nodes.
- Both nodes sit in the same zone.
- Both replicas share a database cluster.
- Both need the identity provider to authenticate requests.
- Timeout configs and secrets are distributed from the same config service.

If testing only stops replica A, replica B keeps serving and the test passes. However, that result proves only tolerance to a single process or node failure under test conditions.

**Additional hypotheses to test**

1. If the zone is isolated, does replica B still have network paths and resources to serve?
2. If the database slows down, do both replicas time out and retry together, causing overload?
3. If the identity provider stops responding, are previously authenticated requests handled under safe policy?
4. If the shared secret expires, do both replicas lose connectivity together?
5. If the config service publishes an overly short timeout, does canarying prevent rollout to all replicas?
6. If A stops, does B receiving all traffic stay within load limits and continue operating stably?

**Expected outcomes**

- A single process or node failure does not take down the entire function.
- Slow dependencies are bounded by timeouts, backoff retries, and appropriate circuit breakers.
- Loss of a shared dependency is detected and handled per defined degraded mode.
- Invalid configs or secrets are not propagated uncontrolled.
- After the dependency recovers, backlogs and retried requests are processed without causing new overload.
- Order data and payment states still satisfy business invariants.

This scenario shows that having two replicas addresses only part of the failure model. Reliability evaluation must consider every dependency and failure domain of the ordering journey.

## 8. Process for executing a failure-model test

Can be carried out in these steps:

1. **Select critical function:** define user journey, SLIs/SLOs, and data that must not be wrong.
2. **Draw system boundaries:** list services, nodes, zones, dependencies, control plane, data plane, and external providers.
3. **Identify failure modes:** process crash, network partition, timeout, overload, misconfiguration, data corruption, expired credentials, or dependency outage.
4. **Classify failure relationships:** assume independent, correlated, or common-cause; record rationale and uncertainty of assumptions.
5. **Formulate hypotheses:** describe what must keep working, which components are impacted, and measurable pass conditions.
6. **Establish baseline:** record load, latency, error rate, queues, resource usage, data state, and topology.
7. **Inject a controlled fault condition:** start with small scope, observe response, and expand only when safety conditions allow.
8. **Check propagation:** inspect whether redundant components, dependencies, and related services degrade together.
9. **Recover and reconcile:** remove the fault, verify backlogs, replication, data, and user journeys.
10. **Record evidence and update model:** mark hypotheses confirmed, refuted, or insufficient data; turn findings into design changes, alerts, or runbooks.

Each run should have an owner, scope limits, stop conditions, and recovery procedures. In particular, common-cause scenarios can impact many components at once; verify rollback mechanisms and operational communication channels beforehand.

## 9. Example test scenario specification

The example below tests the hypothesis that two replicas do not simultaneously lose functionality when a shared dependency becomes slow. The dependency is simulated in a test environment.

~~~yaml
scenario: shared-dependency-latency
objective: Verify replicas degrade safely when a shared dependency is slow
failure_model:
  type: correlated
  shared_dependency: identity-provider
hypothesis: >
  A timeout at the shared identity provider does not exhaust both
  application replicas or cause an uncontrolled retry storm.
preconditions:
  - Two application replicas are healthy
  - Identity provider is a test simulator
  - Baseline traffic and SLI are recorded
injection:
  target: identity-provider-simulator
  fault: latency-and-timeout
  duration: 3m
  scope: test-tenant
observations:
  - request_success_rate
  - authentication_error_rate
  - request_latency_p95
  - retry_rate
  - circuit_breaker_state
  - cpu_and_memory_per_replica
  - queue_depth
acceptance:
  - Retry attempts remain within the configured limit
  - Both replicas remain observable and recoverable
  - User-facing behavior follows the approved degraded-mode policy
  - No unauthorized request is accepted
  - Pending work completes or is safely reconciled after recovery
stop_conditions:
  - Error rate exceeds the test safety threshold
  - Both replicas become unhealthy
  - Test traffic affects unrelated tenants
recovery:
  - Remove injected latency and timeout
  - Verify identity provider health
  - Reconcile pending requests
  - Confirm both replicas and user journey are stable
evidence:
  - Metrics, logs, traces, timestamps, and test run identifier
~~~

This scenario uses a correlated failure model because both replicas share the identity provider. It does not prove every common cause has been tested. Other common causes such as DNS, network, secrets, control plane, or releases require separate scenarios.

## 10. Interpreting results and updating assumptions

After running the test, classify results:

- **Hypothesis confirmed:** observed behavior matches the model and pass criteria.
- **Hypothesis refuted:** redundant components or critical functions were affected beyond expectations.
- **Insufficient evidence:** test scope, data, or observability was insufficient to conclude.

If both replicas fail together after the shared dependency times out, determine the direct cause: retry storm, thread pool exhaustion, synchronized token refresh, inactive circuit breaker, or dependency blocking processing paths. Do not merely log "both replicas down"; connect timelines and traces to understand the propagation path.

If a test passes, record its exact limits: fault type, environment, load, topology, duration, iterations, and simulated dependencies. A successful process-stop test cannot serve as evidence of resilience to zone outages or configuration common causes.

Findings may lead to improvements:

- place replicas across different failure domains;
- remove unnecessary dependencies from critical paths;
- add timeouts, retry budgets, backoff, jitter, and circuit breakers;
- deploy configurations via canary with rollback;
- separate admin permissions or critical secret sources;
- add caching or controlled degraded modes;
- improve dependency observability and user-journey alerting;
- drill failover and data recovery against RTO/RPO.

## 11. Common misconceptions

- **Assuming two servers are independent:** they may share rack, zone, network, DNS, database, or control plane.
- **Assuming two simultaneous events have a common cause:** coincidence in time only shows co-occurrence; evidence of cause or dependency is needed.
- **Equating correlation with causation:** increased P(B | A) does not automatically prove A causes B; a third factor may exist.
- **Assuming independent failures never happen simultaneously:** two independent failures can still coincide; independence concerns conditional probability, not forbidding simultaneity.
- **Testing only process crashes:** missing zone, dependency, configuration, certificate, control plane, and data failures.
- **Injecting only isolated faults:** missing cascading failures when load shifts to remaining replicas or retries synchronize.
- **Assuming multi-version replicas are always safer:** different versions can mitigate some common bugs while creating compatibility, migration, and operational risks.
- **Skipping recovery checks:** the system may resume serving while data remains inconsistent or backlogs cannot drain.
- **Overgeneralizing results:** a single staging test does not prove all production failure domains are independent.

## 12. Failure-model evaluation checklist

- [ ] Identified user journeys and functions to preserve.
- [ ] Listed components, dependencies, and failure domains.
- [ ] Distinguished process, node, zone, region, dependency, configuration, and operational failures.
- [ ] Independence assumptions are backed by architecture or data.
- [ ] Identified component pairs or groups that can fail in a correlated way.
- [ ] Listed common causes capable of taking down multiple replicas.
- [ ] Reviewed shared network, storage, DNS, identity, secrets, control plane, and deployment pipeline.
- [ ] Have scenarios testing load shifting to remaining replicas.
- [ ] Have scenarios testing shared dependencies and retry/cascading failures.
- [ ] Defined stop conditions, impact scope, and recovery procedures.
- [ ] Observed SLIs, metrics, logs, traces, and data states.
- [ ] Verified failover, consistency, and user journeys after the fault ended.
- [ ] Conclusions explicitly state hypotheses, evidence, limitations, and improvement actions.

## 13. Key takeaways

Independent failure is a probabilistic assumption that one component failing does not alter the failure probability of another component within a defined model. Correlated failure indicates component failure states have a statistical relationship or operational dependency. Common-cause failure occurs when a single shared event or cause disables multiple redundant components.

Redundancy adds value only when replicas are protected against relevant failure modes. Therefore, reliability testing must go beyond stopping a single process: it must examine failure domains, dependencies, post-failover load, configuration, identity, network, control plane, and data. Every conclusion must be anchored to a hypothesis, test scope, and observable evidence.
